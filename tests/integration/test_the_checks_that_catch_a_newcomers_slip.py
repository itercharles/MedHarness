"""The checks for what a newcomer does wrong without noticing: each warns and blocks nothing."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main


def _run(*args: str):
    return CliRunner().invoke(main, list(args))


def _git(*args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    assert _run("init").exit_code == 0
    _git("init", "-q", "-b", "main")
    _git("add", "-A")
    _git("commit", "-qm", "base")
    return tmp_path


def _warnings(*args: str) -> list[str]:
    return json.loads(_run(*args).stdout)["warnings"]


@pytest.mark.dhf_links("SRS-108")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("title", [None, "", "  "])
def test_an_item_with_no_title_is_named_and_does_not_block(project: Path, title: str | None) -> None:
    path = next((project / "DHF/items").rglob("SRS-001.yaml"))
    item = yaml.safe_load(path.read_text())
    item.pop("title")
    path.write_text(yaml.safe_dump(item | ({} if title is None else {"title": title})))

    result = _run("verify", "dhf")
    assert "SRS-001: has no title" in json.loads(result.stdout)["warnings"]
    assert "WARN [title] SRS-001: has no title" in result.stderr
    assert not [e for e in json.loads(_run("verify", "dhf", "--strict").stdout)["errors"] if "has no title" in e]


@pytest.mark.dhf_links("SRS-108")
@pytest.mark.dhf_testing("T2")
def test_a_soup_item_and_a_release_need_no_title(project: Path) -> None:
    for kind, data in (("SOUP", {"name": "zlib", "version": "1.3"}), ("REL", {"version": "9.0.0"})):
        assert _run("item", "create", "--type", kind, "--data", json.dumps(data)).exit_code == 0
    assert not [w for w in _warnings("verify", "dhf") if "has no title" in w]


@pytest.mark.dhf_links("SRS-109")
@pytest.mark.dhf_testing("T1")
def test_a_branch_level_with_its_base_is_warned_that_nothing_was_compared(project: Path) -> None:
    result = _run("verify", "impact", "--since-ref", "main")
    assert result.exit_code == 0
    assert [w.split(",")[0] for w in json.loads(result.stdout)["warnings"]] == ["branch: nothing was compared"]
    assert "WARN [impact] branch: nothing was compared" in result.stderr


@pytest.mark.dhf_links("SRS-109")
@pytest.mark.dhf_testing("T2")
@pytest.mark.parametrize("committed", [True, False])
def test_a_branch_with_a_change_that_needs_no_cr_is_not_warned(project: Path, committed: bool) -> None:
    _git("checkout", "-qb", "docs")
    (project / "NOTES.md").write_text("notes")
    if committed:
        _git("add", "-A")
        _git("commit", "-qm", "notes")
    assert _warnings("verify", "impact", "--since-ref", "main") == []


@pytest.mark.dhf_links("SRS-110")
@pytest.mark.parametrize("branch, named", [
    pytest.param("develop/CR-002", "CR-002", marks=pytest.mark.dhf_testing("T1")),
    pytest.param("develop/CR-001", None, marks=pytest.mark.dhf_testing("T2")),
    pytest.param("feature/dose-limit", None, marks=pytest.mark.dhf_testing("T2")),
    pytest.param("CR-002-follow-up", None, marks=pytest.mark.dhf_testing("T2")),
    pytest.param("fix/SRS-001", None, marks=pytest.mark.dhf_testing("T2")),
    pytest.param(None, None, marks=pytest.mark.dhf_testing("T2")),
])
def test_a_branch_named_for_another_cr_is_named(project: Path, branch: str | None, named: str | None) -> None:
    _git("checkout", "-q", *(["-b", branch] if branch else ["--detach"]))
    warned = [w for w in _warnings("verify", "impact", "--cr", "CR-001", "--since-ref", "main") if "the branch is" in w]
    assert warned == ([f"CR-001: the branch is {branch}, which names {named}. Pass --cr {named} if the branch is for that one."]
                      if named else [])


def _record(project: Path, dimensions: list[dict], **more) -> list[str]:
    path = next((project / "DHF/items").rglob("CR-001.yaml"))
    path.write_text(yaml.safe_dump(yaml.safe_load(path.read_text()) | {"impact_analysis": {
        "assumptions": [], "anchors": [], "created": [], "unchanged": [], "dimensions": dimensions, **more}}))
    return [w for w in _warnings("verify", "impact", "--cr", "CR-001", "--since-ref", "main") if "the same reason" in w]


@pytest.mark.dhf_links("SRS-111")
@pytest.mark.dhf_testing("T1")
def test_one_reason_on_several_dimensions_is_named_once(project: Path) -> None:
    warned = _record(project, [
        {"dimension": "risk", "verdict": "not_required", "reason": "No effect on this."},
        {"dimension": "soup", "verdict": "not_required", "reason": "no effect  on this.\n"},
        {"dimension": "usability", "verdict": "not_required", "reason": "The screen stays as it is."},
        {"dimension": "security", "verdict": "not_required", "reason": "No effect on this."}])
    assert warned == ["CR-001: dimensions risk, soup, security give the same reason. "
                      "Say for each what the change does, or does not do, to it."]


@pytest.mark.dhf_links("SRS-111")
@pytest.mark.dhf_testing("T2")
def test_a_reason_shared_by_unchanged_items_is_not_a_warning(project: Path) -> None:
    same = "The limit it states is not touched."
    assert _record(project, [{"dimension": "risk", "verdict": "not_required", "reason": same}],
                   unchanged=[{"id": "SRS-001", "reason": same}, {"id": "SWDD-001", "reason": same, "covers": ["SRS-001"]}]) == []


@pytest.mark.parametrize("dimensions", [None, "none", ["risk"], [{"dimension": "risk"}, {"dimension": "soup", "reason": 3}]])
def test_a_malformed_record_is_reported_and_not_crashed_on(project: Path, dimensions) -> None:
    assert _record(project, dimensions) == []
