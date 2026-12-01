"""`build release` ships only what the gates still pass.

`completed` is a status anyone can write. A CR edited to it by hand shipped in a
release that `verify dhf` and `verify tests --cr` failed it with four errors, and the release's
traceability report followed only the first configured matrix, so the chain from
risk to control was missing from its own evidence.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.validation.project import keep_the_starter_text, verify_the_starter
from medharness.cli import main
from medharness.results import ReleaseReport
from medharness.services.envelope import has_subject
from medharness.scaffold import replace_placeholders, scaffold_dhf


def _project(tmp_path: Path, **cr_fields) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Rel")
    dhf = tmp_path / "DHF"
    keep_the_starter_text(dhf)
    cr = next((dhf / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(cr.read_text())
    data.update({"status": "completed", **cr_fields})
    cr.write_text(yaml.safe_dump(data))
    return dhf


CLOSED = {"implementation_notes": "Implement the change.", "affected_risk_items": []}


def _release(dhf: Path, *extra: str, junit: Path | None = None):
    junit = junit or verify_the_starter(dhf, dhf.parent / "test-results")
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                                       "--out-dir", str(dhf.parent / "rel"), "--junit", str(junit), *extra])
    report = ReleaseReport.model_validate_json(result.stdout.splitlines()[0])
    assert report.passed == (result.exit_code == 0) and report.summary.strip()
    assert all(has_subject(m) for m in report.errors + report.warnings), report.errors + report.warnings
    return result, report


def _junit(tmp_path: Path, links: str, failed: bool = False) -> Path:
    body = "<failure message='x'/>" if failed else ""
    path = tmp_path / "r.xml"
    path.write_text(
        f'<testsuite><testcase name="t" classname="c"><properties>'
        f'<property name="medharness.links" value="{links}"/></properties>{body}</testcase></testsuite>')
    return path


@pytest.mark.dhf_links("SRS-044")
@pytest.mark.dhf_testing("T3")
def test_a_cr_edited_to_completed_by_hand_blocks_the_release(tmp_path: Path) -> None:
    dhf = _project(tmp_path)
    result, report = _release(dhf, "--write")
    assert result.exit_code == 1 and report.errors
    assert any(e.startswith("CR-001:") for e in report.errors), report.errors
    assert report.rel_id is None
    assert not list((dhf / "items").rglob("REL-002.yaml")), "a REL was recorded for a failed release"


@pytest.mark.dhf_links("SRS-044")
@pytest.mark.dhf_testing("T3")
def test_a_properly_closed_cr_releases(tmp_path: Path) -> None:
    result, report = _release(_project(tmp_path, **CLOSED, affected_items=[]))
    assert result.exit_code == 0, report.errors
    assert report.cr_ids == ["CR-001"]


@pytest.mark.dhf_links("SRS-046")
@pytest.mark.dhf_testing("T1", "T2")
def test_every_requirement_must_be_verified_by_the_junit_given(tmp_path: Path) -> None:
    """Not only those the included CRs touched: a release with no CR shipped on no evidence."""
    dhf = _project(tmp_path, **CLOSED, affected_items=["SRS-001"])
    verify_the_starter(dhf, tmp_path / "unused")

    result, failing = _release(dhf, junit=_junit(tmp_path, "CRS-001,SYS-001"))
    assert result.exit_code == 1 and any("covered by a passing test" in e for e in failing.errors), failing.errors

    result, passing = _release(dhf, junit=_junit(tmp_path, "CRS-001,SYS-001,SRS-001"))
    assert result.exit_code == 0, passing.errors


@pytest.mark.dhf_links("SRS-046")
@pytest.mark.dhf_testing("T3")
def test_a_release_without_junit_is_refused(tmp_path: Path) -> None:
    dhf = _project(tmp_path, **CLOSED, affected_items=[])
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                                       "--out-dir", str(tmp_path / "rel")])
    assert result.exit_code == 2 and "--junit" in result.output


def test_every_configured_matrix_gets_a_traceability_report(tmp_path: Path) -> None:
    _, report = _release(_project(tmp_path, **CLOSED, affected_items=[]))
    reports = [a for a in report.files if a.startswith("traceability/") and a.endswith(".json")]
    assert "traceability/Requirements_Traceability_Report.json" in reports
    assert any("System_Requirements_to_System_Architecture" in a for a in reports), reports


@pytest.mark.dhf_links("SRS-043")
@pytest.mark.dhf_testing("T3")
def test_a_coverage_gap_in_the_chain_blocks_the_release(tmp_path: Path) -> None:
    dhf = _project(tmp_path, **CLOSED, affected_items=[])
    junit = verify_the_starter(dhf, tmp_path / "unused")
    for design in (dhf / "items").rglob("SWDD-*.yaml"):
        design.unlink()     # SRS-001 now has no design: advisory for `verify dhf`, a gap in a release

    result, report = _release(dhf, "--write", junit=junit)

    assert result.exit_code == 1 and report.rel_id is None
    assert any(e.startswith("coverage: 1 SRS has no SWDD") for e in report.errors), report.errors


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T2")
def test_a_failing_release_still_writes_the_evidence_to_the_out_dir(tmp_path: Path) -> None:
    dhf = _project(tmp_path)            # CR-001 is completed by hand and fails its closure
    result, report = _release(dhf, "--write")

    assert result.exit_code == 1 and report.rel_id is None
    assert "evidence-summary.json" in report.files, report.files
    assert any(a.startswith("specifications/SRS_Specification_") for a in report.files), report.files
    assert (tmp_path / "rel" / "evidence-manifest.json").is_file()
    assert not (dhf / "releases").exists()


def test_every_printed_page_names_the_project_and_the_release(tmp_path: Path) -> None:
    dhf = _project(tmp_path, **CLOSED, affected_items=[])
    (dhf / "config" / "global.yaml").write_text(
        (dhf / "config" / "global.yaml").read_text().replace('project_name: "Rel"', 'project_name: "Rel & Co"'))
    (dhf / "documents" / "plans").mkdir(parents=True, exist_ok=True)
    (dhf / "documents" / "plans" / "development_plan.md").write_text("# Development Plan\n\nClass B.\n")
    result, report = _release(dhf)
    assert result.exit_code == 0, report.errors

    printed = [f for f in report.files if f.startswith(("specifications/", "plans/", "traceability/")) and f.endswith(".html")]
    assert any(f.startswith("plans/") for f in printed), report.files
    for f in printed:
        page = (dhf.parent / "rel" / f).read_text()
        assert '<div class="page-header">Rel &amp; Co</div>' in page, f
        assert '<div class="page-footer">Version 1.0.0</div>' in page, f
        assert "MedHarness Documentation" not in page and "Version 1.0<" not in page, f
        assert "position: running(page-header)" in page, f"{f} has no stylesheet to place the header"


@pytest.mark.dhf_links("SRS-082")
@pytest.mark.dhf_testing("T1")
def test_the_risk_report_shows_how_each_control_is_verified(tmp_path: Path) -> None:
    dhf = _project(tmp_path, **CLOSED, affected_items=[])
    result, report = _release(dhf)
    assert result.exit_code == 0, report.errors

    risk = json.loads((dhf.parent / "rel" / "traceability" / "Risk_to_Control_Measures_Traceability_Report.json").read_text())
    row = next(r for r in risk["rows"] if r.get("RCM") == "RCM-001")
    assert row["verified_through"] == ["SYS-001"] and row["verification_status"] == "verified"
    assert [i["id"] for i in risk["coverage"]["SYS"]] == ["SYS-001"] and risk["coverage"]["SYS"][0]["tests"]
    page = (dhf.parent / "rel" / "traceability" / "Risk_to_Control_Measures_Traceability_Report.html").read_text()
    assert "Verified through" in page and "SYS-001" in page


@pytest.mark.dhf_links("SRS-082")
@pytest.mark.dhf_testing("T2")
def test_a_control_whose_requirement_fails_its_test_is_shown_failed(tmp_path: Path) -> None:
    dhf = _project(tmp_path, **CLOSED, affected_items=[])
    junit = verify_the_starter(dhf, tmp_path / "tr")
    failing = tmp_path / "failing.xml"
    failing.write_text('<testsuite><testcase name="sys1" classname="c"><properties>'
                       '<property name="medharness.links" value="SYS-001"/></properties>'
                       "<failure message='x'/></testcase></testsuite>")
    _release(dhf, "--junit", str(failing), junit=junit)

    risk = json.loads((dhf.parent / "rel" / "traceability" / "Risk_to_Control_Measures_Traceability_Report.json").read_text())
    row = next(r for r in risk["rows"] if r.get("RCM") == "RCM-001")
    assert row["verification_status"] == "failed", row
