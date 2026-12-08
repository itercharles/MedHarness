"""`verify impact`: the CR's record of its impact, judged on whatever is on the machine.

`build plan` makes this judgement before it finishes; a coding agent that wrote the record itself had no
command that made it, and handed in a design `verify dhf` passed and `build plan` would
have refused (an anchor neither changed nor reviewed).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from medharness.validation.project import dimensions, keep_the_starter_text

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf

REVIEWED = ["CRS-001", "SRS-001", "SYSARCH-001", "RCM-001"]


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _edit(repo: Path, name: str, **fields) -> None:
    path = next((repo / "DHF" / "items").rglob(name))
    data = yaml.safe_load(path.read_text())
    data.update(fields)
    path.write_text(yaml.safe_dump(data))


def _analysis(**overrides) -> dict:
    record = {
        "assumptions": ["the request means what it says"],
        "anchors": [{"id": "SYS-001", "evidence": "named in the request"}],
        "unchanged": [{"id": uid, "reason": "still holds after the change"} for uid in REVIEWED],
        "created": [],
    }
    record = {**record, **overrides}
    named = [e["id"] for key in ("anchors", "unchanged", "created") for e in record[key]]
    return {"dimensions": dimensions(*named), **record}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """SYS-001 changed, the CR settling everything it reaches."""
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Impact")
    keep_the_starter_text(tmp_path / "DHF")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feat")
    _edit(tmp_path, "SYS-001.yaml", content="Changed requirement.")
    _edit(tmp_path, "CR-001.yaml", affected_items=["SYS-001"], reviewed_items=REVIEWED,
          affected_risk_items=["RCM-001", "RISK-001"], impact_analysis=_analysis())
    return tmp_path


def _run(repo: Path, *args: str):
    result = CliRunner().invoke(main, ["--dhf", str(repo / "DHF"), *args])
    assert "Traceback" not in (result.stderr or "")
    return result, json.loads(result.stdout.splitlines()[0])


def _impact(repo: Path, cr: str = "CR-001", *extra: str):
    return _run(repo, "verify", "impact", "--cr", cr, "--since-ref", "main", *extra)


@pytest.mark.dhf_links("SRS-015")
@pytest.mark.dhf_testing("T1")
def test_a_record_that_settles_what_the_branch_reaches_passes(repo: Path) -> None:
    result, answer = _impact(repo)
    assert result.exit_code == 0 and answer["passed"] is True, answer["errors"]


@pytest.mark.dhf_links("SRS-013")
@pytest.mark.dhf_testing("T1")
def test_a_cr_with_no_impact_analysis_fails_naming_what_is_missing(repo: Path) -> None:
    path = next((repo / "DHF" / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(path.read_text())
    del data["impact_analysis"]
    path.write_text(yaml.safe_dump(data))
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any("`impact_analysis`" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-013")
@pytest.mark.dhf_testing("T2")
def test_an_anchor_nobody_settled_fails(repo: Path) -> None:
    """The record `verify dhf` passed, and `build plan` refused."""
    _edit(repo, "CR-001.yaml", impact_analysis=_analysis(
        anchors=[{"id": "SYS-001", "evidence": "x"}, {"id": "UC-001", "evidence": "named in the request"}]))
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any("anchor UC-001 is neither changed nor in `reviewed_items`" in e for e in answer["errors"])


def test_a_dimension_listing_something_other_than_ids_fails_naming_it(repo: Path) -> None:
    analysis = _analysis()
    analysis["dimensions"][1]["items"] = [{"id": "SYS-001"}]
    _edit(repo, "CR-001.yaml", impact_analysis=analysis)
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert answer["errors"] == [f"CR-001: '{analysis['dimensions'][1]['dimension']}' `items` must be a list of IDs."]


@pytest.mark.dhf_links("SRS-007")
@pytest.mark.dhf_testing("T1")
def test_a_dependent_of_a_changed_item_nobody_reviewed_fails(repo: Path) -> None:
    _edit(repo, "CR-001.yaml", reviewed_items=["CRS-001", "SRS-001", "SYSARCH-001"])
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any(e.startswith("RCM-001: depends on") for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-015")
@pytest.mark.dhf_testing("T5")
def test_a_cr_triage_rejected_on_a_branch_that_changes_only_the_cr_is_not_checked(repo: Path) -> None:
    _git(repo, "checkout", "main", "--", str(next((repo / "DHF" / "items").rglob("SYS-001.yaml")).relative_to(repo)))
    path = next((repo / "DHF" / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(path.read_text())
    del data["impact_analysis"]
    data["triage_result"] = {"verdict": "rejected", "notes": "duplicate"}
    path.write_text(yaml.safe_dump(data))
    result, answer = _impact(repo)
    assert result.exit_code == 0, answer["errors"]


@pytest.mark.dhf_links("SRS-012")
@pytest.mark.dhf_testing("T1")
def test_a_cr_marked_rejected_whose_branch_changes_items_is_checked(repo: Path) -> None:
    path = next((repo / "DHF" / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(path.read_text())
    del data["impact_analysis"]
    data["triage_result"] = {"verdict": "rejected", "notes": "duplicate"}
    path.write_text(yaml.safe_dump(data))
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert "marked rejected" in answer["errors"][0], answer["errors"]
    assert any("`impact_analysis`" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-014")
@pytest.mark.dhf_testing("T1")
def test_a_cr_that_is_not_in_the_dhf_is_named(repo: Path) -> None:
    result, answer = _impact(repo, "CR-099")
    assert result.exit_code == 1 and answer["errors"][0].startswith("CR-099: not in the DHF")


@pytest.mark.dhf_links("SRS-014")
@pytest.mark.dhf_testing("T2")
def test_a_ref_that_cannot_be_reached_is_not_an_empty_diff(repo: Path) -> None:
    result, answer = _run(repo, "verify", "impact", "--cr", "CR-001", "--since-ref", "origin/nowhere")
    assert result.exit_code == 1 and answer["errors"][0].startswith("diff: ")


@pytest.mark.dhf_links("SRS-008")
@pytest.mark.dhf_testing("T1")
def test_a_changed_requirement_whose_parent_nobody_settled_fails(repo: Path) -> None:
    _git(repo, "checkout", "main", "--", str(next((repo / "DHF" / "items").rglob("SYS-001.yaml")).relative_to(repo)))
    _edit(repo, "SRS-001.yaml", content="The module applies the calibration factor.")
    _edit(repo, "CR-001.yaml", affected_items=["SRS-001"], reviewed_items=["SWDD-001"],
          impact_analysis=_analysis(anchors=[{"id": "SRS-001", "evidence": "named in the request"}],
                                    unchanged=[{"id": "SWDD-001", "reason": "still holds after the change"}]))
    result, answer = _impact(repo)
    assert result.exit_code == 1 and answer["passed"] is False
    assert any("SRS-001 changed but its parent SYS-001" in e
               for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-009")
@pytest.mark.dhf_testing("T1")
def test_a_risk_control_of_a_changed_item_missing_from_affected_risk_items_fails(repo: Path) -> None:
    _edit(repo, "CR-001.yaml", affected_risk_items=[])
    result, answer = _impact(repo)
    assert result.exit_code == 1 and answer["passed"] is False
    risk = [e for e in answer["errors"] if "`affected_risk_items`" in e]
    assert any("RCM-001 controls SYS-001, which changed, but RCM-001 is not in `affected_risk_items`" in e
               for e in risk), answer["errors"]
    assert any("RISK-001 is mitigated by RCM-001" in e for e in risk), answer["errors"]


def test_a_new_item_of_a_type_with_no_title_or_content_is_not_a_possible_duplicate(repo: Path) -> None:
    """A SOUP item has a name and a purpose, not text to compare: nothing reads alike when nothing was read."""
    soup = repo / "DHF" / "items" / "09_soup"
    existing = yaml.safe_load((soup / "SOUP-001.yaml").read_text())
    existing.pop("title"), existing.pop("content")
    (soup / "SOUP-001.yaml").write_text(yaml.safe_dump(existing))
    (soup / "SOUP-002.yaml").write_text(yaml.safe_dump({**existing, "id": "SOUP-002", "name": "another-library"}))
    _, answer = _impact(repo)
    assert not [w for w in answer["warnings"] if "reads like" in w], answer["warnings"]


def _branch_errors(answer: dict) -> list[str]:
    return [e for e in answer["errors"] if e.startswith(("CR-001: lists", "CR-001: the branch changes", "CR-001: no DHF item", "code: no product code"))]


def _item(repo: Path, uid: str) -> Path:
    return next((repo / "DHF" / "items").rglob(f"{uid}.yaml"))


def _copy_item(repo: Path, uid: str, new: str) -> None:
    source = _item(repo, uid)
    (source.parent / f"{new}.yaml").write_text(source.read_text().replace(uid, new))


def _write_code(repo: Path) -> None:
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "dose.py").write_text("def dose(mu):\n    return mu\n")


@pytest.mark.dhf_links("SRS-030")
@pytest.mark.dhf_testing("T1")
def test_an_item_the_branch_updates_and_the_cr_does_not_list_fails(repo: Path) -> None:
    _edit(repo, "UC-001.yaml", content="A use case the request never mentioned.")
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any("UC-001" in e and "does not list" in e for e in _branch_errors(answer)), answer["errors"]


@pytest.mark.dhf_links("SRS-030")
@pytest.mark.dhf_testing("T2")
@pytest.mark.parametrize("change", ["create", "delete"])
def test_an_item_the_branch_creates_or_deletes_and_the_cr_does_not_list_fails(repo: Path, change: str) -> None:
    if change == "create":
        _copy_item(repo, "SRS-001", "SRS-002")
    else:
        _item(repo, "UC-001").unlink()
    result, answer = _impact(repo)
    named = "SRS-002" if change == "create" else "UC-001"
    assert result.exit_code == 1
    assert any(named in e and "does not list" in e for e in _branch_errors(answer)), answer["errors"]


@pytest.mark.dhf_links("SRS-030")
@pytest.mark.dhf_testing("T3")
def test_the_cr_need_not_list_itself(repo: Path) -> None:
    _, answer = _impact(repo)
    assert "CR-001" not in " ".join(_branch_errors(answer)) and _branch_errors(answer) == []


@pytest.mark.dhf_links("SRS-031")
@pytest.mark.dhf_testing("T1")
def test_a_listed_item_the_branch_leaves_alone_fails(repo: Path) -> None:
    _edit(repo, "CR-001.yaml", affected_items=["SYS-001", "SRS-001"])
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any(e.startswith("CR-001: lists SRS-001 in affected_items, but the branch does not change it since")
               for e in _branch_errors(answer)), answer["errors"]


@pytest.mark.dhf_links("SRS-031")
@pytest.mark.dhf_testing("T1")
def test_several_listed_items_the_branch_leaves_alone_are_named_together(repo: Path) -> None:
    _edit(repo, "CR-001.yaml", affected_items=["SYS-001", "SRS-001", "SWDD-001"])
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any("SRS-001, SWDD-001 in affected_items, but the branch does not change them since" in e
               for e in _branch_errors(answer)), answer["errors"]


@pytest.mark.dhf_links("SRS-031")
@pytest.mark.dhf_testing("T3")
def test_a_cr_that_lists_nothing_on_a_branch_that_changes_nothing_fails(repo: Path) -> None:
    for uid in ("SYS-001", "CR-001"):
        _git(repo, "checkout", "main", "--", str(_item(repo, uid).relative_to(repo)))
    _edit(repo, "CR-001.yaml", affected_items=[])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "the CR lists nothing")
    _git(repo, "checkout", "-q", "-b", "empty")
    _git(repo, "branch", "-f", "main", "HEAD")
    result, answer = _impact(repo)
    assert result.exit_code == 1
    assert any("lists no affected_items" in e for e in _branch_errors(answer)), answer["errors"]


@pytest.mark.dhf_links("SRS-032")
@pytest.mark.dhf_testing("T1")
def test_no_changed_file_under_the_code_path_fails(repo: Path) -> None:
    result, answer = _impact(repo, "CR-001", "--code-path", "src")
    assert result.exit_code == 1
    assert any(e.startswith("code: no product code") and "src" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-032")
@pytest.mark.dhf_testing("T2")
def test_a_changed_file_under_the_code_path_satisfies_it(repo: Path) -> None:
    _write_code(repo)
    _, answer = _impact(repo, "CR-001", "--code-path", "src")
    assert not [e for e in answer["errors"] if e.startswith("code: no product code")], answer["errors"]


@pytest.mark.dhf_links("SRS-032")
@pytest.mark.dhf_testing("T3")
def test_without_a_code_path_code_is_not_looked_at(repo: Path) -> None:
    _, answer = _impact(repo)
    assert not [e for e in answer["errors"] if e.startswith("code: no product code")], answer["errors"]


@pytest.mark.dhf_links("SRS-033")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("listed", [["SYS-001"], []], ids=["promised SYS-001", "promised nothing"])
def test_an_unreachable_ref_is_reported_and_does_not_accuse_the_cr(repo: Path, listed: list[str]) -> None:
    _edit(repo, "CR-001.yaml", affected_items=listed)
    result, answer = _run(repo, "verify", "impact", "--cr", "CR-001", "--since-ref", "origin/nowhere")
    assert result.exit_code == 1
    assert answer["errors"] == [
        a for a in answer["errors"] if a.startswith("diff: ") and "origin/nowhere" in a]
    assert not _branch_errors(answer)


@pytest.mark.dhf_links("SRS-034")
@pytest.mark.dhf_testing("T1")
def test_a_branch_that_creates_and_updates_exactly_what_the_cr_lists_draws_no_branch_finding(repo: Path) -> None:
    _copy_item(repo, "SRS-001", "SRS-002")
    _edit(repo, "CR-001.yaml", affected_items=["SYS-001", "SRS-002"])
    _, answer = _impact(repo)
    assert _branch_errors(answer) == []


@pytest.mark.dhf_links("SRS-034")
@pytest.mark.dhf_testing("T2")
def test_a_deleted_item_counts_as_changed(repo: Path) -> None:
    _item(repo, "UC-001").unlink()
    _edit(repo, "CR-001.yaml", affected_items=["SYS-001", "UC-001"])
    _, answer = _impact(repo)
    assert _branch_errors(answer) == []


@pytest.mark.dhf_links("SRS-034")
@pytest.mark.dhf_testing("T3")
def test_uncommitted_changes_to_listed_items_and_code_draw_no_branch_finding(repo: Path) -> None:
    _write_code(repo)
    _, answer = _impact(repo, "CR-001", "--code-path", "src")
    assert _branch_errors(answer) == []
