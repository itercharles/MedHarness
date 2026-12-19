"""Which CRs `build plan` and `build code` will work on.

`build plan` needs the CR to exist; `build code` also needs a plan to implement,
`docs/reviews/<CR>-Implementation-Plan.md`, which `build plan` writes outside the DHF (#547). The CR's state is the project's to move: the stages neither read nor change it.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.store import open_store
from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Trial")
    return tmp_path / "DHF"


def _run(dhf: Path, stage: str, cr: str = "CR-001"):
    return CliRunner().invoke(main, ["--dhf", str(dhf), "build", stage, "--cr", cr, "--prompt"])


def _set_status(dhf: Path, status: str | None) -> None:
    cr = dhf / "items" / "07_cr" / "CR-001.yaml"
    text = cr.read_text().replace("status: new\n", "")
    cr.write_text(text if status is None else text + f"status: {status}\n")


def test_the_scaffolded_cr_can_be_planned(dhf: Path) -> None:
    """The documented first command must work on a fresh project."""
    assert _run(dhf, "plan").exit_code == 0


@pytest.mark.parametrize("status", [None, "new", "design", "develop", "completed", "rejected", "cancelled"])
def test_the_state_of_the_cr_is_not_looked_at(dhf: Path, status) -> None:
    _set_status(dhf, status)
    assert _run(dhf, "plan").exit_code == 0
    _plan_file(dhf)
    assert _run(dhf, "code").exit_code == 0


def test_code_needs_a_plan_to_implement(dhf: Path) -> None:
    result = _run(dhf, "code")
    assert result.exit_code == 1
    assert "docs/reviews/CR-001-Implementation-Plan.md is missing or empty" in result.stderr
    assert "build plan --cr CR-001" in result.stderr


def test_notes_on_the_cr_are_not_a_plan(dhf: Path) -> None:
    open_store(dhf).update_item("CR-001", {"implementation_notes": "Follow the plan."})
    (dhf.parent / "docs" / "reviews").mkdir(parents=True)
    (dhf.parent / "docs" / "reviews" / "CR-001-Implementation-Plan.md").write_text("  \n")
    result = _run(dhf, "code")
    assert result.exit_code == 1 and "missing or empty" in result.stderr


def _plan_file(dhf: Path) -> None:
    plan = dhf.parent / "docs" / "reviews" / "CR-001-Implementation-Plan.md"
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text("## Implementation Steps\n1. Follow it.\n")


@pytest.mark.parametrize("stage", ["plan", "code"])
def test_a_missing_cr_says_not_found(dhf: Path, stage: str) -> None:
    result = _run(dhf, stage, "CR-999")
    assert result.exit_code == 1
    assert "not found" in result.stderr


def test_the_code_prompt_names_the_plan_file(dhf: Path) -> None:
    _plan_file(dhf)
    result = _run(dhf, "code")
    assert result.exit_code == 0, result.stderr
    assert "docs/reviews/CR-001-Implementation-Plan.md" in result.stdout


def test_the_cr_specification_shows_the_summary(dhf: Path, tmp_path: Path) -> None:
    open_store(dhf).update_item("CR-001", {"implementation_notes": "Adds a PDF export to the report module."})
    CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                              "--out-dir", str(tmp_path / "out"), "--junit", str(_junit(tmp_path))])
    spec = next((tmp_path / "out").rglob("CR_Specification_1.0.0.html")).read_text(encoding="utf-8")
    assert "Summary" in spec and "Adds a PDF export to the report module." in spec
    assert "Implementation Notes" not in spec


def _junit(tmp_path: Path) -> Path:
    path = tmp_path / "junit.xml"
    path.write_text('<testsuite name="s"></testsuite>', encoding="utf-8")
    return path
