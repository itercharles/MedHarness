"""A design drafted from `build plan --prompt` gets the review a model run gives its own.

Under `--prompt` the running agent writes the design and MedHarness exits, so nothing
reviewed it: the design review ran only when MedHarness started the model itself.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf
from medharness.services import prompt_assembly


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch) -> Path:
    """A branch off main whose design changed SRS-001."""
    def no_model(*a, **k):
        raise AssertionError("--prompt started a model")
    monkeypatch.setattr("medharness.services.llm._run_claude", no_model)

    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Review")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feat")
    path = tmp_path / "DHF" / "items" / "03_srs" / "SRS-001.yaml"
    data = yaml.safe_load(path.read_text())
    data["content"] = "The software shall show the version it was built from."
    path.write_text(yaml.safe_dump(data))
    return tmp_path


def _plan(repo: Path, *args: str):
    return CliRunner().invoke(main, ["--dhf", str(repo / "DHF"), "build", "plan", "--cr", "CR-001", *args])


def test_the_review_prompt_names_what_the_design_changed(repo: Path) -> None:
    r = _plan(repo, "--review", "--prompt", "--since-ref", "main")

    assert r.exit_code == 0, r.output
    assert "# CR Design Review" in r.stdout
    assert "Write the review to `docs/reviews/CR-001-Design-Review.md`" in r.stdout
    neighbourhood = r.stdout.split("## Neighbourhood of the Changed Items", 1)
    assert len(neighbourhood) == 2 and "SRS-001" in neighbourhood[1]
    assert "medharness --dhf DHF item get <ID>" in r.stdout
    assert "One\n   marked *repeats* is an issue, and the verdict is Needs Revision." in r.stdout
    assert "## Repetition\n| Item | Sentence or test point | adds / repeats |" in r.stdout
    assert not (repo / "docs" / "reviews").exists()


def test_a_design_that_changes_no_other_item_says_so_where_the_neighbourhood_goes(repo: Path) -> None:
    _git(repo, "checkout", "-q", "--", ".")
    path = repo / "DHF" / "items" / "07_cr" / "CR-001.yaml"
    data = yaml.safe_load(path.read_text())
    data["description"] = "Fix the release notes wording; no DHF item changes."
    path.write_text(yaml.safe_dump(data))

    r = _plan(repo, "--review", "--prompt", "--since-ref", "main")

    assert r.exit_code == 0, r.output
    section = r.stdout.split("## Neighbourhood of the Changed Items", 1)
    assert len(section) == 2, "the prompt names a section it does not print"
    assert section[1].lstrip().startswith("CR-001 creates or updates no DHF item besides itself")


def test_the_design_prompt_ends_by_handing_the_design_to_a_reviewer(repo: Path) -> None:
    r = _plan(repo, "--prompt")

    assert r.exit_code == 0, r.output
    assert r.stdout.startswith(prompt_assembly._assemble_generate_dhf_prompt("CR-001", dhf_path=repo / "DHF"))
    tail = r.stdout.split("## Before you stop: an independent design review", 1)[1]
    assert "build plan --cr CR-001 --review --prompt" in tail
    assert "subagent" in tail


def test_review_without_prompt_is_refused_and_starts_nothing(repo: Path) -> None:
    r = _plan(repo, "--review")

    assert r.exit_code == 2
    assert "--review needs --prompt" in r.output


def test_a_since_ref_git_cannot_find_fails_naming_it(repo: Path) -> None:
    r = _plan(repo, "--review", "--prompt", "--since-ref", "no-such-ref")

    assert r.exit_code == 1
    assert "Cannot tell which items the design changed" in r.output
    assert r.stdout == ""
