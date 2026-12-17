"""`verify tests --cr` names the fix that fits each unmet field and tells how evidence is produced and linked."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from medharness.validation.case import invoke
from medharness.validation.project import edit, item_path, starter

JUNIT = "results/junit.xml"


def _cr_missing(root: Path, field: str) -> None:
    starter(root, "Guidance")
    edit(root, "CR-001", status="develop", affected_items=[], implementation_notes="Scale the dose by the calibration factor.",
         affected_risk_items=[])
    path = item_path(root, "CR-001")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.pop(field)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def _fix_line(stderr: str, field: str) -> str:
    lines = stderr.splitlines()
    at = next(i for i, line in enumerate(lines) if f"`{field}`" in line)
    return lines[at + 1]


def test_a_link_field_is_told_to_list_ids_not_write_prose(tmp_path: Path) -> None:
    _cr_missing(tmp_path, "affected_risk_items")

    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--cr", "CR-001", "--junit", str(tmp_path / JUNIT))

    fix = _fix_line(stderr, "affected_risk_items")
    assert code == 1 and answer["passed"] is False
    assert '"affected_risk_items": ["RISK-001"]' in fix and "[]" in fix and "RISK, RCM" in fix
    assert "three words" not in fix


def test_a_text_field_is_told_to_write_prose(tmp_path: Path) -> None:
    _cr_missing(tmp_path, "implementation_notes")

    code, _, stderr = invoke(tmp_path, "verify", "tests", "--cr", "CR-001", "--junit", str(tmp_path / JUNIT))

    fix = _fix_line(stderr, "implementation_notes")
    assert code == 1
    assert "three words" in fix and '"implementation_notes": "' in fix
    assert "[" not in fix


def test_no_evidence_says_how_to_produce_and_link_it(tmp_path: Path) -> None:
    _cr_missing(tmp_path, "affected_risk_items")
    edit(tmp_path, "CR-001", affected_risk_items=[], affected_items=["SRS-001"])

    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--cr", "CR-001")

    assert code == 1 and "junit: no JUnit files found — pass --junit." in answer["errors"]
    assert "--junit-xml" in stderr and "dhf_links" in stderr and "medharness.links" in stderr
    assert f"medharness --dhf {tmp_path / 'DHF'} verify tests --cr CR-001 --junit test-results" in stderr


def test_an_empty_junit_directory_is_named_and_not_called_missing(tmp_path: Path) -> None:
    _cr_missing(tmp_path, "affected_risk_items")
    edit(tmp_path, "CR-001", affected_risk_items=[], affected_items=["SRS-001"])
    empty = tmp_path / "tr"
    empty.mkdir()

    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--cr", "CR-001", "--junit", str(empty))

    assert code == 1
    assert any(str(empty) in e and "no JUnit XML found" in e for e in answer["errors"])
    assert "pass --junit" not in stderr and str(empty) in stderr and "--junit-xml" in stderr


@pytest.mark.dhf_links("SRS-003")
@pytest.mark.dhf_testing("T3")
def test_an_item_that_is_not_a_cr_is_refused_not_passed(tmp_path: Path) -> None:
    starter(tmp_path, "Guidance")

    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--cr", "SRS-001", "--junit", str(tmp_path / JUNIT))

    assert code == 1 and answer["passed"] is False
    assert answer["errors"] == ["SRS-001: not a change request, so it lists no affected_items to judge."]
    assert "FAIL [test-coverage] SRS-001: not a change request" in stderr


def test_a_requirement_no_passing_test_covers_is_reported_once(tmp_path: Path) -> None:
    starter(tmp_path, "Guidance")
    junit = tmp_path / "failing.xml"
    junit.write_text('<testsuite name="s" tests="1" failures="1"><testcase classname="t" name="test_srs">'
                     '<properties><property name="medharness.links" value="SRS-001"/></properties>'
                     '<failure message="no"/></testcase></testsuite>')

    code, answer, _ = invoke(tmp_path, "verify", "tests", "--junit", str(junit))

    assert code == 1
    assert [e for e in answer["errors"] if e.startswith("coverage:") and "SRS-001" in e] == [
        "coverage: 0 of 1 SRS covered by a passing test; uncovered: SRS-001"]
