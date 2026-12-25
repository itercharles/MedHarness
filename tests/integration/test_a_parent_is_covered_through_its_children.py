"""A CRS or SYS with no test points of its own is covered through its children (#540).

Each tier kept its own copies of the same tests: a test that checked an SRS was tagged
with the SYS and CRS above it too, under test points all three had to declare.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.store import open_store
from dhfkit.tests.fixtures import bare_dhf
from medharness.cli import main


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    dhf = bare_dhf(tmp_path / "DHF")
    store = open_store(dhf)
    store.create_item({"type": "CRS", "title": "The planner reviews a dose", "verification_method": ["Test"]})
    store.create_item({"type": "SYS", "title": "The system shows the dose", "satisfies": ["CRS-001"],
                       "content": "The system shows the dose.", "category": "Functional",
                       "verification_method": ["Test"]})
    for title in ("The dose is drawn over the images", "The dose scale is shown"):
        store.create_item({"type": "SRS", "title": title, "derives_from": ["SYS-001"],
                           "verification_method": ["Test"], "testing": "T1: it is shown"})
    return dhf


def _junit(tmp_path: Path, *tests: tuple[str, str, bool]) -> Path:
    cases = "".join(
        f'<testcase classname="t" name="{name}"><properties>'
        f'<property name="medharness.links" value="{links}"/>'
        f'<property name="medharness.testing" value="T1"/></properties>'
        f'{"" if passed else "<failure/>"}</testcase>'
        for name, links, passed in tests)
    path = tmp_path / "junit.xml"
    path.write_text(f'<testsuite name="s">{cases}</testsuite>', encoding="utf-8")
    return path


def _verify(dhf: Path, junit: Path) -> tuple[int, dict]:
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--junit", str(junit)])
    return result.exit_code, json.loads(result.stdout.splitlines()[0])


@pytest.mark.dhf_links("SRS-005", "SRS-024")
@pytest.mark.dhf_testing("T6")
def test_a_sys_and_its_crs_are_covered_by_the_tests_of_their_srs(dhf: Path, tmp_path: Path) -> None:
    code, answer = _verify(dhf, _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", True)))

    assert code == 0 and answer["passed"] is True, answer["errors"]
    assert answer["summary"] == "4/4 requirement(s) covered by passing tests."


@pytest.mark.dhf_links("SRS-005", "SRS-024")
@pytest.mark.dhf_testing("T7")
def test_one_child_failing_leaves_the_parents_uncovered_and_names_it(dhf: Path, tmp_path: Path) -> None:
    code, answer = _verify(dhf, _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", False)))

    assert code == 1
    assert "SYS-001: covered through its children, but SRS-002 has no passing test" in answer["errors"]
    assert "CRS-001: covered through its children, but SRS-002 has no passing test" in answer["errors"]
    assert "coverage: 0 of 1 SYS covered by a passing test; uncovered: SYS-001" in answer["errors"]
    assert answer["summary"] == "Failed: 1/4 requirement(s) covered by passing tests; 1 test point(s) uncovered."


@pytest.mark.dhf_links("SRS-005", "SRS-024")
@pytest.mark.dhf_testing("T7")
def test_a_child_with_a_test_point_left_uncovered_blocks_its_parent(dhf: Path, tmp_path: Path) -> None:
    store = open_store(dhf)
    store.update_item("SRS-002", {"testing": "T1: it is shown\nT2: it updates with the plan"})

    code, answer = _verify(dhf, _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", True)))

    assert code == 1
    assert "SYS-001: covered through its children, but SRS-002 leaves test points T2 uncovered" in answer["errors"]


@pytest.mark.dhf_links("SRS-005", "SRS-024")
@pytest.mark.dhf_testing("T8")
def test_a_parent_that_declares_test_points_is_still_tested_itself(dhf: Path, tmp_path: Path) -> None:
    open_store(dhf).update_item("SYS-001", {"testing": "T1: the dose and its scale appear together"})

    code, answer = _verify(dhf, _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", True)))

    assert code == 1
    assert "coverage: 0 of 1 SYS covered by a passing test; uncovered: SYS-001" in answer["errors"]
    assert not any(e.startswith("SYS-001: covered through") for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-005", "SRS-024")
@pytest.mark.dhf_testing("T8")
def test_a_parent_with_no_children_needs_a_test_of_its_own(tmp_path: Path) -> None:
    dhf = bare_dhf(tmp_path / "DHF")
    open_store(dhf).create_item({"type": "SYS", "title": "The system shows the dose", "content": "It shows the dose.",
                                 "category": "Functional", "verification_method": ["Test"]})

    code, answer = _verify(dhf, _junit(tmp_path, ("other", "SYS-002", True)))

    assert code == 1
    assert "coverage: 0 of 1 SYS covered by a passing test; uncovered: SYS-001" in answer["errors"]


def test_the_traceability_report_gives_the_parent_its_childrens_status(dhf: Path, tmp_path: Path) -> None:
    junit = _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", False))
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                                       "--out-dir", str(tmp_path / "out"), "--junit", str(junit)])
    assert result.exit_code in (0, 1), result.output

    matrix = json.loads(next((tmp_path / "out").rglob("Requirements_Traceability_Report.json")).read_text(encoding="utf-8"))
    statuses = {item["id"]: item["status"] for level in matrix["coverage"].values() for item in level}
    assert statuses["SYS-001"] == statuses["CRS-001"] == "failed"
    assert statuses["SRS-001"] == "verified"


def test_the_release_reports_say_what_a_verified_item_rests_on(dhf: Path, tmp_path: Path) -> None:
    junit = _junit(tmp_path, ("drawn", "SRS-001", True), ("scale", "SRS-002", True))
    CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                              "--out-dir", str(tmp_path / "out"), "--junit", str(junit)])
    report = next((tmp_path / "out").rglob("Requirements_Traceability_Report.json"))
    items = {i["id"]: i for level in json.loads(report.read_text(encoding="utf-8"))["coverage"].values() for i in level}
    assert items["CRS-001"]["through"] == ["SYS-001"] and items["SYS-001"]["through"] == ["SRS-001", "SRS-002"]
    assert "through" not in items["SRS-001"]

    page = report.with_suffix(".html").read_text(encoding="utf-8")
    assert "none of its own; through SRS-001, SRS-002" in page and "drawn [PASS] (T1)" in page
    risk = next((tmp_path / "out").rglob("Risk_to_Control_Measures_Traceability_Report.html")).read_text(encoding="utf-8")
    assert ">Risk to Control Measures Traceability Report</h1>" in risk


def test_the_change_request_document_names_the_risks_the_change_touches(dhf: Path, tmp_path: Path) -> None:
    store = open_store(dhf)
    store.create_item({"type": "RISK", "title": "A wrong dose is read"})
    store.create_item({"type": "CR", "title": "Bolder scale", "affected_items": ["SRS-002"], "affected_risk_items": ["RISK-001"]})
    CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0", "--out-dir", str(tmp_path / "out"),
                              "--junit", str(_junit(tmp_path, ("drawn", "SRS-001", True)))])
    page = next((tmp_path / "out").rglob("CR_Specification*.html")).read_text(encoding="utf-8")
    touched = page.split("Risks and Risk Controls the Change Touches")[1]
    assert "RISK-001: A wrong dose is read" in touched.split("</ul>")[0]
    assert "SRS-002: The dose scale is shown" in page
