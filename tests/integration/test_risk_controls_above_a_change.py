"""`verify impact` names a requirement above a change whose risk controls the CR passes over (#621).

A control linked to the changed requirement itself is SRS-009's, which blocks; this is the hint
for a project that linked its controls to the parent only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import dhfkit
from dhfkit.store import open_store
from medharness.validation.case import invoke
from medharness.validation.project import commit_base, dimensions, edit, starter


def _project(root: Path, **control) -> Path:
    """The starter, where RCM-001 controls SYS-001 and mitigates RISK-001, plus SRS-002 under SYS-001."""
    starter(root, "Above")
    open_store(root / "DHF").create_item({"type": "SRS", "title": "The scale is shown", "content": "It shows the scale.",
                                          "derives_from": ["SYS-001"]})
    if control:
        edit(root, "RCM-001", **control)
    return root


def _change(root: Path, changed=("SRS-001",), reviewed=("SYS-001", "SWDD-001"), risk_items=()) -> tuple[int, dict]:
    commit_base(root)
    for uid in changed:
        edit(root, uid, content=f"{uid} applies the calibration factor.")
    edit(root, "CR-001", affected_items=list(changed), reviewed_items=list(reviewed), affected_risk_items=list(risk_items),
         impact_analysis={
             "assumptions": [], "created": [],
             "anchors": [{"id": uid, "evidence": "named in the request"} for uid in changed],
             "unchanged": [{"id": uid, "reason": "still holds after the change"} for uid in reviewed],
             "dimensions": dimensions(*changed, *reviewed)})
    code, answer, _ = invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    return code, answer


def _hints(answer: dict) -> list[str]:
    return [w for w in answer["warnings"] if "names none of its risk controls" in w]


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T1")
def test_a_reviewed_parent_whose_control_is_passed_over_is_named_and_does_not_block(tmp_path: Path) -> None:
    code, answer = _change(_project(tmp_path))
    assert code == 0, answer["errors"]
    [hint] = _hints(answer)
    assert hint.startswith("SYS-001: SRS-001 changed under it, and CR-001 names none of its risk controls (RCM-001)")


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T2")
@pytest.mark.parametrize("named", [{"risk_items": ["RCM-001"]}, {"risk_items": ["RISK-001"]},
                                   {"reviewed": ["SYS-001", "SWDD-001", "RCM-001"]}])
def test_naming_the_control_or_its_risk_is_enough(tmp_path: Path, named: dict) -> None:
    code, answer = _change(_project(tmp_path), **named)
    assert code == 0 and _hints(answer) == [], answer


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T3")
def test_a_parent_that_changed_too_is_left_to_the_check_that_blocks(tmp_path: Path) -> None:
    code, answer = _change(_project(tmp_path), changed=["SYS-001", "SRS-001"], reviewed=["SWDD-001"])
    assert code == 1 and _hints(answer) == []
    assert any("RCM-001 controls SYS-001, which changed" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T4")
def test_a_control_linked_to_another_requirement_below_is_judged_by_that_link(tmp_path: Path) -> None:
    code, answer = _change(_project(tmp_path, implements=["SYS-001", "SRS-002"]))
    assert code == 0 and _hints(answer) == [], answer


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T4")
def test_only_the_control_without_such_a_link_is_named(tmp_path: Path) -> None:
    root = _project(tmp_path, implements=["SYS-001", "SRS-002"])
    open_store(root / "DHF").create_item({"type": "RCM", "title": "A label", "content": "A label warns of it.",
                                          "mitigates": ["RISK-001"], "implements": ["SYS-001"]})
    code, answer = _change(root)
    assert code == 0
    [hint] = _hints(answer)
    assert "(RCM-002)" in hint


@pytest.mark.dhf_links("SRS-091")
@pytest.mark.dhf_testing("T5")
def test_a_control_two_links_above_is_reached(tmp_path: Path) -> None:
    root = _project(tmp_path)
    default = Path(dhfkit.__file__).parent / "templates" / "config" / "doc_types" / "rcm.yaml"
    override = root / "DHF" / "config" / "doc_types" / "rcm.yaml"
    override.parent.mkdir(parents=True, exist_ok=True)
    override.write_text(default.read_text(encoding="utf-8").replace("  - SRS\n", "  - SRS\n  - CRS\n"), encoding="utf-8")
    edit(root, "RCM-001", implements=["CRS-001"])
    code, answer = _change(root)
    assert code == 0, answer["errors"]
    [hint] = _hints(answer)
    assert hint.startswith("CRS-001: SRS-001 changed under it")
