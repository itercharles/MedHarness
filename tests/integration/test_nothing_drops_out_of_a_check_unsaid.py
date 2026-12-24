"""Ways a change could leave a check's view without a word, found by rereading 0.107.0 to 0.109.1 (#690)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from medharness.validation.case import invoke
from medharness.validation.impact import two_designs
from medharness.validation.project import edit, git, item_path


def _blind(root: Path) -> list[str]:
    return [w for w in invoke(root, "verify", "dhf")[1]["warnings"] if w.startswith("SWDD-002: ")]


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T8")
@pytest.mark.parametrize("entry", ["src/report", "src/*.tsx", "src/Export.py"])
def test_a_design_path_that_matches_no_file_is_named(tmp_path: Path, entry: str) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / "report").mkdir()
    (tmp_path / "src" / "report" / "pdf.py").write_text("VALUE = 1\n")
    edit(tmp_path, "SWDD-002", paths=[entry])
    assert any(entry in w for w in _blind(tmp_path))


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T8")
@pytest.mark.parametrize("entry", ["src/report/", "src/*.py", "src/export.py", "src/[id].tsx"])
def test_a_design_path_that_matches_a_file_is_not(tmp_path: Path, entry: str) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / "report").mkdir()
    (tmp_path / "src" / "[id].tsx").write_text("export {}\n")
    edit(tmp_path, "SWDD-002", paths=[entry])
    assert _blind(tmp_path) == []


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T8")
@pytest.mark.parametrize("entry", ["src/typo.py", "lib/typo/", "lib/*.py", "typo.py"])
def test_a_path_that_does_not_exist_is_called_that_wherever_it_points(tmp_path: Path, entry: str) -> None:
    """A typo in a folder's name leaves every module too: "no module owns" sent the reader to the wrong item (#694)."""
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-002", paths=[entry])
    [warning] = _blind(tmp_path)
    assert f"{entry}, which matches no file" in warning


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T9")
def test_a_design_with_paths_and_no_module_is_named(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-002", module=[])
    assert any("module" in w for w in _blind(tmp_path))


def _narrowed(root: Path) -> list[str]:
    answer = invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")[1]
    return [w for w in answer["warnings"] if "before this branch" in w]


@pytest.mark.dhf_links("SRS-106")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("narrow", ["design", "module", "deleted"])
def test_what_the_branch_itself_takes_out_of_reach_is_named(tmp_path: Path, narrow: str) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / "export.py").write_text("VALUE = 2\n")
    if narrow == "design":
        edit(tmp_path, "SWDD-002", paths=["src/shared.py"])
        edit(tmp_path, "SWDD-001", paths=["src/dose.py", "src/export.py"])
    elif narrow == "module":
        edit(tmp_path, "SWDD-002", module=["MODULE-002"], paths=[])
    else:
        item_path(tmp_path, "SWDD-002").unlink()
        edit(tmp_path, "SWDD-001", paths=["src/dose.py", "src/export.py"])
    [warning] = _narrowed(tmp_path)
    assert "SRS-002" in warning and "src/export.py" in warning


@pytest.mark.dhf_links("SRS-106")
@pytest.mark.dhf_testing("T2")
def test_a_branch_that_takes_nothing_out_of_reach_or_settles_it_is_not(tmp_path: Path) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / "export.py").write_text("VALUE = 2\n")
    assert _narrowed(tmp_path) == []
    edit(tmp_path, "SWDD-002", paths=["src/shared.py"])
    edit(tmp_path, "SWDD-001", paths=["src/dose.py", "src/export.py"])
    edit(tmp_path, "CR-001", reviewed_items=["SRS-002"])
    assert _narrowed(tmp_path) == []
    git(tmp_path, "checkout", "--", "src")
    edit(tmp_path, "CR-001", reviewed_items=[])
    assert _narrowed(tmp_path) == [], "no code changed"
