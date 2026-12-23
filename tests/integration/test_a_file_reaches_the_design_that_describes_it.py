"""Three files of one module repeated the same findings, and a design learned what its code reaches only once it was written (#664)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.impact import two_designs
from medharness.validation.project import edit, git


def _impact(root: Path) -> dict:
    return invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")[1]


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T5")
def test_an_item_several_files_reach_is_one_finding_that_names_them(tmp_path: Path) -> None:
    two_designs(tmp_path)
    for name in ("dose", "shared"):
        (tmp_path / "src" / f"{name}.py").write_text("VALUE = 2\n")
    errors = [e for e in _impact(tmp_path)["errors"] if "reaches SRS-001," in e]
    assert len(errors) == 1
    assert errors[0].startswith("src/dose.py: changed in MODULE-001 (with src/shared.py), whose design reaches SRS-001, ")


def _ahead(root: Path) -> list[str]:
    return [w for w in _impact(root)["warnings"] if "its code has not yet" in w]


@pytest.mark.dhf_links("SRS-101")
@pytest.mark.dhf_testing("T1")
def test_a_changed_design_says_what_its_code_will_reach(tmp_path: Path) -> None:
    two_designs(tmp_path)
    assert _ahead(tmp_path) == []
    edit(tmp_path, "SWDD-001", content="Applies the new constant.")
    [warning] = _ahead(tmp_path)
    assert warning.startswith("MODULE-001: SWDD-001 changed") and "SRS-001" in warning
    assert "SWDD-002" not in warning and "SRS-002" not in warning, "it narrows as the findings will"
    git(tmp_path, "checkout", "--", "DHF/items/05_swdd")
    edit(tmp_path, "SWDD-001", content="Applies the new constant.", paths=[])
    assert "SRS-002" in _ahead(tmp_path)[0]


@pytest.mark.dhf_links("SRS-101")
@pytest.mark.dhf_testing("T2")
def test_it_is_silent_once_settled_or_once_the_code_changed(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-001", content="Applies the new constant.")
    edit(tmp_path, "CR-001", reviewed_items=["SRS-001"])
    assert _ahead(tmp_path) == []
    edit(tmp_path, "CR-001", reviewed_items=[])
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert _ahead(tmp_path) == []


def _beside(root: Path) -> list[str]:
    return [w for w in _impact(root)["warnings"] if "name none of the files changed" in w]


@pytest.mark.dhf_links("SRS-104")
@pytest.mark.dhf_testing("T1")
def test_a_changed_design_that_names_no_changed_file_is_named(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-002", content="Exports in the new unit.")
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    [warning] = _beside(tmp_path)
    assert warning.startswith("SWDD-002: changed, but its `paths` name none") and "src/dose.py" in warning


@pytest.mark.dhf_links("SRS-104")
@pytest.mark.dhf_testing("T2")
def test_a_design_whose_file_changed_or_that_names_none_is_not(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-002", content="Exports in the new unit.")
    assert _beside(tmp_path) == [], "no code changed yet"
    for name in ("dose", "export"):
        (tmp_path / "src" / f"{name}.py").write_text("VALUE = 2\n")
    assert _beside(tmp_path) == []
    git(tmp_path, "checkout", "--", "src/export.py")
    edit(tmp_path, "SWDD-002", paths=[])
    assert _beside(tmp_path) == []
