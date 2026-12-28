"""Three files of one module repeated the same findings, and a design learned what its code reaches only once it was written (#664)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.impact import another_module, two_designs
from medharness.validation.project import edit, edit_on_main, git


def _impact(root: Path) -> dict:
    return invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")[1]


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T5")
def test_a_design_several_files_reach_is_one_finding_that_names_them(tmp_path: Path) -> None:
    two_designs(tmp_path)
    for name in ("dose", "shared"):
        (tmp_path / "src" / f"{name}.py").write_text("VALUE = 2\n")
    errors = _impact(tmp_path)["errors"]
    assert len(errors) == 2, errors
    assert errors[0].startswith("src/dose.py: changed (with src/shared.py), and through SWDD-001 of MODULE-001 it reaches SWDD-001, SRS-001: ")
    assert errors[1].startswith("src/shared.py: changed, and through SWDD-002 of MODULE-001 it reaches SWDD-002, SRS-002: ")


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T5")
def test_a_requirement_two_designs_implement_is_asked_about_once_and_never_dropped(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit_on_main(tmp_path, "SWDD-002", implements=["SRS-001", "SRS-002"])
    (tmp_path / "src" / "shared.py").write_text("VALUE = 2\n")
    assert "SRS-001" in _impact(tmp_path)["errors"][0] and "SRS-001" not in _impact(tmp_path)["errors"][1]
    (tmp_path / "src" / "shared.py").write_text("VALUE = 1\n")
    (tmp_path / "src" / "export.py").write_text("VALUE = 2\n")
    edit(tmp_path, "CR-001", reviewed_items=["SWDD-002"])
    [error] = [e for e in _impact(tmp_path)["errors"] if "it reaches" in e]
    assert "through SWDD-002 of MODULE-001 it reaches SRS-001, SRS-002: " in error, "a settled design still leads to what it implements"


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


@pytest.mark.dhf_links("SRS-104")
@pytest.mark.dhf_testing("T2")
def test_a_design_whose_file_in_another_module_changed_is_not(tmp_path: Path) -> None:
    another_module(tmp_path)
    edit(tmp_path, "SWDD-002", content="Exports in the new unit.")
    assert "SRS-001" in _ahead(tmp_path)[0], "the code it describes also reaches the module that owns it"
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "report.py").write_text("VALUE = 2\n")
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert _beside(tmp_path) == [] and _ahead(tmp_path) == []


@pytest.mark.dhf_links("SRS-104")
@pytest.mark.dhf_testing("T2")
def test_a_design_that_names_only_another_modules_files_is_not(tmp_path: Path) -> None:
    another_module(tmp_path)
    edit_on_main(tmp_path, "SWDD-002", module=["MODULE-001"], paths=["lib/report.py"])
    edit(tmp_path, "SWDD-002", content="Exports in the new unit.")
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert _beside(tmp_path) == []


def _mentioned(root: Path) -> list[str]:
    return [w for w in _impact(root)["warnings"] if "its text names" in w]


@pytest.mark.dhf_links("SRS-105")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("text", ["DosePanel picks the newest plan.", "Uses `DosePanel.tsx`.", "See src/DosePanel.tsx."])
def test_a_design_whose_text_names_a_changed_file_is_named(tmp_path: Path, text: str) -> None:
    two_designs(tmp_path)
    edit_on_main(tmp_path, "SWDD-002", content=text)
    edit_on_main(tmp_path, "SWDD-001", paths=["src/DosePanel.tsx"])
    (tmp_path / "src" / "DosePanel.tsx").write_text("export const a = 1\n")
    [warning] = _mentioned(tmp_path)
    assert warning.startswith("SWDD-002: its text names src/DosePanel.tsx, which this branch changes")
    assert not any("SWDD-002" in e for e in _impact(tmp_path)["errors"]), "a hint does not block"


@pytest.mark.dhf_links("SRS-105")
@pytest.mark.dhf_testing("T2")
def test_a_settled_design_or_an_ordinary_word_is_not(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit_on_main(tmp_path, "SWDD-002", content="Exports the dose; lib/dose.py and dose.pyc are other files.")
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert _mentioned(tmp_path) == []
    edit_on_main(tmp_path, "SWDD-002", content="Exports what dose.py computes.")
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert len(_mentioned(tmp_path)) == 1
    edit(tmp_path, "CR-001", reviewed_items=["SWDD-002"])
    assert _mentioned(tmp_path) == []
    edit(tmp_path, "CR-001", reviewed_items=[])
    edit_on_main(tmp_path, "SWDD-002", paths=["src/dose.py"])
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert _mentioned(tmp_path) == [], "the finding already asks about it"
