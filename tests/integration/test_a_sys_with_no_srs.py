"""A SYS the software adds nothing to has no SRS; its SWDD implements it directly (#542).

The SRS such a SYS needed said only what the SYS said, and the repetition check then
removed every sentence of it, leaving an item whose only purpose was to exist.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.project import commit_base, edit, item_path, starter


def _without_its_srs(root: Path) -> None:
    starter(root, "Omit")
    item_path(root, "SRS-001").unlink()
    edit(root, "SWDD-001", implements=["SYS-001"])


@pytest.mark.dhf_links("SRS-040")
@pytest.mark.dhf_testing("T5")
def test_a_sys_its_design_implements_directly_needs_no_srs(tmp_path: Path) -> None:
    _without_its_srs(tmp_path)

    code, answer, _ = invoke(tmp_path, "verify", "dhf", "--strict")

    assert code == 0 and answer["passed"] is True, answer["errors"]
    assert not any("SRS" in m for m in answer["errors"] + answer["warnings"]), answer


@pytest.mark.dhf_links("SRS-037")
@pytest.mark.dhf_testing("T6")
def test_a_sys_with_neither_an_srs_nor_a_design_is_still_a_gap(tmp_path: Path) -> None:
    _without_its_srs(tmp_path)
    edit(tmp_path, "SWDD-001", implements=[])

    code, answer, _ = invoke(tmp_path, "verify", "dhf", "--strict")

    assert code == 1
    assert "coverage: 1 SYS has no SRS (SYS-001)" in answer["errors"]
    assert any(e.startswith("SWDD-001: SWDD implements → SRS or SYS (count=0") for e in answer["errors"]), answer["errors"]


def test_a_design_still_cannot_implement_a_customer_requirement(tmp_path: Path) -> None:
    _without_its_srs(tmp_path)
    edit(tmp_path, "SWDD-001", implements=["CRS-001"])

    code, answer, _ = invoke(tmp_path, "verify", "dhf", "--strict")

    assert code == 1
    assert any("SWDD-001" in e and "CRS-001" in e for e in answer["errors"]), answer["errors"]


def test_a_changed_file_of_its_module_reaches_the_sys(tmp_path: Path) -> None:
    _without_its_srs(tmp_path)
    edit(tmp_path, "MODULE-001", paths=["src/dose.py"])
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "dose.py").write_text("DOSE = 1\n", encoding="utf-8")
    commit_base(tmp_path)
    (tmp_path / "src" / "dose.py").write_text("DOSE = 2\n", encoding="utf-8")

    code, answer, _ = invoke(tmp_path, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")

    assert code == 1
    assert ("src/dose.py: changed, and through SWDD-001 of MODULE-001 it reaches SWDD-001, SYS-001: neither "
            "changed nor listed in CR-001's reviewed_items.") in answer["errors"]


def test_the_release_traces_the_sys_to_its_design(tmp_path: Path) -> None:
    _without_its_srs(tmp_path)

    invoke(tmp_path, "build", "release", "--release", "1.0.0", "--out-dir", str(tmp_path / "out"),
           "--junit", str(tmp_path / "results" / "junit.xml"))

    report = json.loads(next((tmp_path / "out").rglob("Requirements_Traceability_Report.json")).read_text())
    row = next(r for r in report["rows"] if r.get("SYS") == "SYS-001")
    assert row["SRS"] is None and row["SWDD"] == "SWDD-001" and row["is_complete"] is True
    assert not any(r["is_orphan"] for r in report["rows"]), report["rows"]
