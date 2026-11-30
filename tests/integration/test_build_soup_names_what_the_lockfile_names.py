"""`build soup` registers the packages a lockfile lists under the names it gives them.

An npm scoped package (`@types/node`) was registered as `node`, so its vulnerability lookup and
its purl named another package altogether. A uv lockfile lists the project itself, which is the
software being built and not SOUP. A failed update of a SOUP item crashed on a key the item
does not have, instead of saying which item failed.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from dhfkit.tests.fixtures import bare_dhf
from dhfkit.store import open_store
from medharness.cli import main
from medharness.results import SoupReport
from medharness.services.envelope import has_subject


@pytest.fixture
def project(tmp_path: Path) -> Path:
    bare_dhf(tmp_path / "DHF")
    return tmp_path


def _soup(project: Path, *args: str):
    result = CliRunner().invoke(main, ["--dhf", str(project / "DHF"), "build", "soup", *args])
    answer = json.loads(result.stdout.splitlines()[0])
    SoupReport.model_validate(answer)
    assert answer["passed"] == (result.exit_code == 0) and answer["summary"].strip()
    assert all(has_subject(e) for e in answer["errors"]), answer["errors"]
    return result, answer


def _registered(project: Path, answer: dict) -> list[str]:
    store = open_store(project / "DHF")
    return sorted(store.get_item(uid)["name"] for uid in answer["created"])


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T4")
def test_a_scoped_npm_package_keeps_its_scope(project: Path) -> None:
    (project / "package-lock.json").write_text(json.dumps({"lockfileVersion": 3, "packages": {
        "": {"name": "app"},
        "node_modules/@types/node": {"version": "20.1.0"},
        "node_modules/express": {"version": "4.18.2"},
        "node_modules/express/node_modules/@babel/core": {"version": "7.0.0"},
    }}))

    result, answer = _soup(project)

    assert result.exit_code == 0, answer["errors"]
    assert _registered(project, answer) == ["@babel/core", "@types/node", "express"]


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T5")
def test_the_project_a_uv_lockfile_lists_is_not_soup(project: Path) -> None:
    (project / "uv.lock").write_text(
        'version = 1\n\n'
        '[[package]]\nname = "myapp"\nversion = "1.0.0"\nsource = { editable = "." }\n\n'
        '[[package]]\nname = "requests"\nversion = "2.31.0"\nsource = { registry = "https://pypi.org/simple" }\n'
    )

    result, answer = _soup(project)

    assert result.exit_code == 0, answer["errors"]
    assert _registered(project, answer) == ["requests"]


@pytest.mark.dhf_links("SRS-070")
@pytest.mark.dhf_testing("T2")
def test_a_failed_update_names_the_item_instead_of_crashing(project: Path) -> None:
    (project / "requirements.txt").write_text("requests==2.31.0\n")
    _soup(project)
    (project / "requirements.txt").write_text("requests==2.32.0\n")

    with patch("dhfkit.item_store.ItemStore.update_item", side_effect=ValueError("refused")):
        result, answer = _soup(project)

    assert result.exit_code == 1
    assert any(e.startswith("SOUP-") and "could not be updated" in e and "refused" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-070")
@pytest.mark.dhf_testing("T3")
def test_a_malformed_source_in_soup_sources_is_an_error_not_a_traceback(project: Path) -> None:
    (project / "DHF" / "config" / "soup-sources.yaml").write_text("sources:\n  - just a string\n")

    result, answer = _soup(project)

    assert result.exit_code == 1
    assert any("must be a mapping" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-070")
@pytest.mark.dhf_testing("T1")
def test_a_package_at_two_versions_is_checked_at_both(project: Path) -> None:
    """The second version was dropped, so a vulnerable copy in one manifest passed unnoticed."""
    (project / "be").mkdir()
    (project / "fe").mkdir()
    (project / "be" / "requirements.txt").write_text("requests==2.33.0\n")
    (project / "fe" / "requirements.txt").write_text("requests==2.19.0\n")
    manifests = ["--dependency-file", str(project / "be" / "requirements.txt"),
                 "--dependency-file", str(project / "fe" / "requirements.txt")]

    result, answer = _soup(project, *manifests)
    assert result.exit_code == 1
    assert any("requests ships at 2.33.0" in e and "2.19.0" in e for e in answer["errors"]), answer["errors"]
    assert answer["created"] == [] and answer["updated"] == []

    (project / "fe" / "requirements.txt").write_text("requests==2.33.0\n")
    _soup(project, "--dependency-file", str(project / "be" / "requirements.txt"))
    (project / "fe" / "requirements.txt").write_text("requests==2.19.0\n")
    from medharness.services.verify_soup import soup_gate

    answer = soup_gate(project / "DHF", strict=True, query=lambda queries: [{} for _ in queries],
                       dependency_files=[project / "be" / "requirements.txt", project / "fe" / "requirements.txt"])
    assert answer["passed"] is False
    assert any("ships 2.19.0" in e for e in answer["errors"]), answer["errors"]
