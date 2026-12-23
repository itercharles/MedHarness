"""`verify tests`, `verify tests --cr` and the release report agree on what a test verifies.

Three things read JUnit three ways. A requirement verified by Inspection failed
`verify tests` for having no test, so the only way through was a fake link; a test tagged
only in its name (`@links:SYS-001`) counted as coverage in one place and as no evidence in
another; and a link to an ID the DHF does not have was accepted without a word.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from medharness.validation.project import keep_the_starter_text

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Verify")
    keep_the_starter_text(tmp_path / "DHF")
    for name, methods in (("CRS-001.yaml", ["Test"]), ("SYS-001.yaml", ["Test"]), ("SRS-001.yaml", ["Test"])):
        _set(tmp_path / "DHF", name, verification_method=methods, verification_criteria="c")
    return tmp_path / "DHF"


def _set(dhf: Path, name: str, **fields) -> None:
    path = next((dhf / "items").rglob(name))
    data = yaml.safe_load(path.read_text())
    data.update(fields)
    path.write_text(yaml.safe_dump(data))


def _junit(tmp_path: Path, *cases: tuple) -> Path:
    """(name, medharness.links value or None, failed[, medharness.testing value])."""
    xml = ["<testsuite>"]
    for name, links, failed, *points in cases:
        props = ""
        if links:
            props = f'<property name="medharness.links" value="{links}"/>'
            if points:
                props += f'<property name="medharness.testing" value="{points[0]}"/>'
            props = f"<properties>{props}</properties>"
        failure = '<failure message="x"/>' if failed else ""
        xml.append(f'<testcase name="{name}" classname="c">{props}{failure}</testcase>')
    xml.append("</testsuite>")
    path = tmp_path / "r.xml"
    path.write_text("".join(xml))
    return path


def _tests(dhf: Path, junit: Path, *flags: str):
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--junit", str(junit), *flags])
    return result, json.loads(result.stdout.splitlines()[0])


@pytest.mark.dhf_links("SRS-027")
@pytest.mark.dhf_testing("T1")
def test_a_requirement_verified_by_inspection_needs_no_test(dhf: Path, tmp_path: Path) -> None:
    _set(dhf, "SRS-001.yaml", verification_method=["Inspection"])
    result, answer = _tests(dhf, _junit(tmp_path, ("t", "CRS-001,SYS-001", False)))
    assert result.exit_code == 0, answer["errors"]
    assert any("SRS-001: verified by Inspection" in w for w in answer["warnings"]), answer["warnings"]


@pytest.mark.dhf_links("SRS-027")
@pytest.mark.dhf_testing("T4")
def test_a_failing_test_fails_a_requirement_verified_by_inspection(dhf: Path, tmp_path: Path) -> None:
    _set(dhf, "SRS-001.yaml", verification_method=["Inspection"])
    _set(dhf, "SYS-001.yaml", verification_method=["Analysis"])
    junit = _junit(tmp_path, ("t", "CRS-001", False), ("test_srs", "SRS-001", True), ("test_sys", "SYS-001", False))
    result, answer = _tests(dhf, junit)
    assert result.exit_code == 1, result.stdout
    assert answer["passed"] is False
    assert answer["errors"] == ["SRS-001: verified by Inspection, but its linked test 'test_srs' fails"]
    assert "test_srs" in result.stderr
    assert not any(w.startswith("SRS-001:") for w in answer["warnings"]), answer["warnings"]
    assert any(w.startswith("SYS-001: verified by Analysis — no test evidence") for w in answer["warnings"])


@pytest.mark.dhf_links("SRS-027")
@pytest.mark.dhf_testing("T5")
def test_a_failing_test_fails_an_inspected_item_the_cr_changed(dhf: Path, tmp_path: Path) -> None:
    _set(dhf, "SRS-001.yaml", verification_method=["Inspection"])
    _set(dhf, "SYS-001.yaml", verification_method=["Inspection"])
    _set(dhf, "CR-001.yaml", status="develop", implementation_notes="Implement the change.",
         affected_risk_items=[], affected_items=["SRS-001"])
    junit = _junit(tmp_path, ("test_srs", "SRS-001", True), ("test_sys", "SYS-001", True))
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--cr", "CR-001", "--junit", str(junit)])
    answer = json.loads(result.stdout.splitlines()[0])
    assert result.exit_code == 1, result.stdout
    assert answer["errors"] == ["SRS-001: verified by Inspection, but its linked test 'test_srs' fails"]


@pytest.mark.dhf_links("SRS-024")
@pytest.mark.dhf_testing("T1")
def test_a_requirement_that_declares_a_test_still_needs_one(dhf: Path, tmp_path: Path) -> None:
    result, answer = _tests(dhf, _junit(tmp_path, ("t", "CRS-001,SYS-001", False)))
    assert result.exit_code == 1 and any(e.startswith("coverage: ") and "SRS covered" in e for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-024")
@pytest.mark.dhf_testing("T2")
def test_a_failing_test_is_not_evidence(dhf: Path, tmp_path: Path) -> None:
    result, _ = _tests(dhf, _junit(tmp_path, ("t", "CRS-001,SYS-001,SRS-001", True)))
    assert result.exit_code == 1


@pytest.mark.dhf_links("SRS-005")
@pytest.mark.dhf_testing("T4")
def test_one_failing_test_outweighs_a_passing_one(dhf: Path, tmp_path: Path) -> None:
    """The release report calls such a requirement `failed`; the gates called it covered."""
    junit = _junit(tmp_path, ("ok", "CRS-001,SYS-001,SRS-001", False), ("bad", "SRS-001", True))
    result, answer = _tests(dhf, junit)
    assert result.exit_code == 1
    assert any("SRS-001" in e for e in answer["errors"]), answer["errors"]

    _set(dhf, "CR-001.yaml", affected_items=["SRS-001"])
    completion = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--cr", "CR-001",
                                           "--junit", str(junit)])
    assert any("SRS-001" in e for e in json.loads(completion.stdout.splitlines()[0])["errors"])


def test_a_name_tag_counts_everywhere(dhf: Path, tmp_path: Path) -> None:
    junit = _junit(tmp_path, ("test_all @links:CRS-001 @links:SYS-001 @links:SRS-001", None, False))
    result, answer = _tests(dhf, junit)
    assert result.exit_code == 0, answer["errors"]
    assert not any("declares Test but no passing case" in e for e in answer["errors"])


@pytest.mark.dhf_links("SRS-006")
@pytest.mark.dhf_testing("T7")
def test_the_closure_gate_reads_name_tags_too(dhf: Path, tmp_path: Path) -> None:
    cr = next((dhf / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(cr.read_text())
    data.update({"status": "develop", "implementation_notes": "Implement the change.", "affected_risk_items": [],
                 "affected_items": ["SYS-001"]})
    cr.write_text(yaml.safe_dump(data))
    junit = _junit(tmp_path, ("test_it @links:SYS-001", None, False))
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--cr", "CR-001", "--junit", str(junit)])
    assert result.exit_code == 0, result.stdout


@pytest.mark.dhf_links("SRS-006")
@pytest.mark.dhf_testing("T8")
def test_a_name_tag_may_list_several_ids_and_points(dhf: Path, tmp_path: Path) -> None:
    for name in ("SYS-001.yaml", "SRS-001.yaml"):
        _set(dhf, name, testing="T1: one.\nT2: two.")
    _set(dhf, "CR-001.yaml", status="develop", implementation_notes="Implement the change.",
         affected_risk_items=[], affected_items=["SYS-001", "SRS-001"])
    junit = _junit(tmp_path, ("test_it @links:SYS-001,SRS-001 @testing:T1,T2", None, False))
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--cr", "CR-001", "--junit", str(junit)])
    answer = json.loads(result.stdout.splitlines()[0])
    assert result.exit_code == 0 and answer["passed"] is True, answer["errors"]


@pytest.mark.dhf_links("SRS-005")
@pytest.mark.dhf_testing("T5")
def test_a_failing_closure_says_so_on_its_last_line(dhf: Path, tmp_path: Path) -> None:
    """A log cut to its last line showed '2/2 ... covered by passing tests' on a failing run."""
    path = next((dhf / "items").rglob("SYS-001.yaml"))
    data = yaml.safe_load(path.read_text())
    data.pop("verification_method")
    path.write_text(yaml.safe_dump(data))
    _set(dhf, "CR-001.yaml", status="develop", implementation_notes="Implement the change.",
         affected_risk_items=[], affected_items=["SYS-001", "SRS-001"])
    junit = _junit(tmp_path, ("test_srs", "SRS-001", False))
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--cr", "CR-001", "--junit", str(junit)])
    answer = json.loads(result.stdout.splitlines()[0])
    assert result.exit_code == 1 and any("SYS-001" in e for e in answer["errors"]), answer["errors"]
    assert answer["summary"].startswith("Failed: ") and answer["summary"].endswith("; 1 other error(s).")
    assert result.stderr.strip().splitlines()[-1] == answer["summary"]


@pytest.mark.dhf_links("SRS-028")
@pytest.mark.dhf_testing("T1", "T2")
def test_a_link_to_an_id_the_dhf_does_not_have_warns_and_fails_under_strict(dhf: Path, tmp_path: Path) -> None:
    junit = _junit(tmp_path, ("test_gone", "CRS-001,SYS-001,SRS-001,SRS-999", False))
    loose, loose_answer = _tests(dhf, junit)
    strict, strict_answer = _tests(dhf, junit, "--strict")
    assert loose.exit_code == 0
    assert any("SRS-999: linked by 'test_gone' but not in the DHF" in w for w in loose_answer["warnings"])
    assert strict.exit_code == 1
    assert any("SRS-999: linked by 'test_gone'" in e for e in strict_answer["errors"])


@pytest.mark.dhf_links("SRS-028")
@pytest.mark.dhf_testing("T3", "T4")
def test_a_test_point_the_requirement_does_not_declare_warns_and_fails_under_strict(dhf: Path, tmp_path: Path) -> None:
    junit = _junit(tmp_path, ("test_all", "CRS-001,SYS-001,SRS-001", False), ("test_extra", "SRS-001", False, "T9"))
    loose, loose_answer = _tests(dhf, junit)
    strict, strict_answer = _tests(dhf, junit, "--strict")
    assert any("SRS-001: T9 is claimed by 'test_extra' but SRS-001 does not declare it" in w
               for w in loose_answer["warnings"])
    assert strict.exit_code == 1
    assert any("SRS-001: T9 is claimed by 'test_extra'" in e for e in strict_answer["errors"])

