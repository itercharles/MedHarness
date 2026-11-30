"""build soup, run against a real DHF with nothing mocked.

Every existing test mocked `api.list_items` with dicts keyed "uid". Items carry
"id" and always have. So `build soup` — nine parsers, multi-ecosystem, the
headline of v0.11.0 — raised `KeyError: 'uid'` on every real project, in seven
places, while its suite passed.

No mocks here. That is the whole point: the defect lived exactly in the gap
between the shape the tests supplied and the shape production produces.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.store import open_store
from medharness.cli import main as mh_main
from medharness.results import SoupReport
from dhfkit.tests.fixtures import bare_dhf


@pytest.fixture
def project(tmp_path: Path) -> Path:
    dhf = tmp_path / "DHF"
    bare_dhf(dhf)
    (tmp_path / "requirements.txt").write_text("flask==3.0.0\nnumpy==1.26.0\n")
    return tmp_path


def _sync(project: Path, *extra: str) -> dict:
    r = CliRunner().invoke(mh_main, [
        "--dhf", str(project / "DHF"), "build", "soup",
        "--dependency-file", str(project / "requirements.txt"), *extra,
    ])
    assert "Traceback" not in (r.stderr or ""), r.stderr[-500:]
    assert r.exit_code == 0, (r.exit_code, r.output, r.stderr)
    report = SoupReport.model_validate_json(r.stdout.splitlines()[0])      # what interface.md declares
    assert report.passed is True and report.summary.startswith("OK build soup: ") and "not shipped" in report.summary
    assert "orphan" not in r.stderr
    return json.loads(r.stdout.splitlines()[0])


class TestItRunsAtAll:
    @pytest.mark.dhf_links("SRS-068")
    @pytest.mark.dhf_testing("T1")
    def test_writing_creates_items(self, project: Path) -> None:
        result = _sync(project)
        assert result["errors"] == []
        assert len(result["created"]) == 2
        assert all(i.startswith("SOUP-") for i in result["created"]), \
            result["created"]

    @pytest.mark.dhf_links("SRS-068")
    @pytest.mark.dhf_testing("T2")
    def test_a_second_run_matches_instead_of_duplicating(self, project: Path) -> None:
        """The path that read item["uid"] and crashed on every existing item."""
        _sync(project)
        again = _sync(project)
        assert again["created"] == []
        assert again["packages_found"] == 2

    def test_a_drifted_version_is_reported(self, project: Path) -> None:
        _sync(project)
        (project / "requirements.txt").write_text("flask==3.1.0\nnumpy==1.26.0\n")
        result = _sync(project)
        assert {e["name"] for e in result["updated"]} == {"flask"}

    @pytest.mark.dhf_links("SRS-068")
    @pytest.mark.dhf_testing("T3")
    def test_a_drifted_version_is_written_to_its_item(self, project: Path) -> None:
        _sync(project)
        (project / "requirements.txt").write_text("flask==3.1.0\nnumpy==1.26.0\n")
        result = _sync(project)
        flask = next(it for it in open_store(project / "DHF").list_items("SOUP") if it["name"] == "flask")
        assert [e["id"] for e in result["updated"]] == [flask["id"]]
        assert flask["version"] == "3.1.0"

    @pytest.mark.dhf_links("SRS-068")
    @pytest.mark.dhf_testing("T4")
    def test_an_item_no_longer_in_the_manifest_is_not_shipped(self, project: Path) -> None:
        _sync(project)
        (project / "requirements.txt").write_text("flask==3.0.0\n")
        result = _sync(project)
        assert [o["name"] for o in result["not_shipped"]] == ["numpy"]
        assert "id" in result["not_shipped"][0]
