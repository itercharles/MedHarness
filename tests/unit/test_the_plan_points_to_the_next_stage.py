"""The plan prompt names the stage that follows it, at the top.

A coding agent that had just designed a CR, told by the user to go on, wrote the code from its own plan and never read
the next stage's instructions. The prompt is the one place both the CI agent and a local one read, so the pointer lives
there and not in a skill, which can neither force it nor stay in step with the prompt.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


def test_the_prompt_names_build_code_for_this_cr_and_the_dhf_in_use(tmp_path: Path) -> None:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Next")
    (tmp_path / "DHF").rename(tmp_path / "Records")

    result = CliRunner().invoke(main, ["--dhf", str(tmp_path / "Records"), "build", "plan", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.stderr
    assert "medharness --dhf Records build code --cr CR-001 --prompt" in result.stdout
    assert "Do not write the code until the design is approved" in result.stdout
    assert result.stdout.index("build code --cr CR-001 --prompt") < result.stdout.index("## Inputs"), (
        "the pointer is read before the DHF context, which can run to tens of thousands of characters")


def test_the_code_prompt_shows_how_a_python_test_claims_a_requirement(tmp_path: Path) -> None:
    """An agent writing Python tests read MedHarness's own source to learn the pytest markers."""
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Markers")
    CliRunner().invoke(main, ["--dhf", str(tmp_path / "DHF"), "item", "update", "CR-001", "--data",
                              '{"implementation_notes": "Follow the plan."}'])
    (tmp_path / "docs" / "reviews").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "reviews" / "CR-001-Implementation-Plan.md").write_text("1. Follow it.\n")

    result = CliRunner().invoke(main, ["--dhf", str(tmp_path / "DHF"), "build", "code", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.stderr
    assert '@pytest.mark.dhf_links("SRS-012")' in result.stdout and '@pytest.mark.dhf_testing("T1")' in result.stdout
