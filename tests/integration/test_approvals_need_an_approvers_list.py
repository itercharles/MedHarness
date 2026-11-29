"""Without `DHF/config/approvers.yaml` no approval can be checked, and `verify approval` says so by failing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fixtures.approvals import build_project


@pytest.mark.dhf_links("SRS-063")
@pytest.mark.dhf_testing("T1")
def test_a_project_without_an_approvers_list_fails_saying_nothing_was_checked(tmp_path: Path) -> None:
    project = build_project(tmp_path, with_approvers=False)
    project.ready_to_release()
    project.release()

    result = project.run("verify", "approval")
    answer = json.loads(result.stdout.splitlines()[0])

    assert result.exit_code == 1 and answer["passed"] is False
    assert "nothing was checked" in answer["summary"]
    assert "approvers.yaml: does not exist" in answer["errors"][0] and "Signing a release" in answer["errors"][0]
    assert "approvers.yaml" in result.stderr


def test_approving_without_an_approvers_list_says_how_to_turn_it_on(tmp_path: Path) -> None:
    project = build_project(tmp_path, with_approvers=False)

    result = project.sign("Lead")

    assert result.exit_code == 1
    assert "approvers.yaml" in result.stderr


@pytest.mark.dhf_links("SRS-022")
@pytest.mark.dhf_testing("T5")
def test_deleting_the_approvers_list_does_not_switch_approvals_off(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    project.approvers_file.unlink()

    answer = project.verify()

    assert answer["passed"] is False
    assert "approvers.yaml" in answer["errors"][0]


@pytest.mark.dhf_links("SRS-022")
@pytest.mark.dhf_testing("T6")
def test_a_malformed_approvers_list_is_named_not_crashed_on(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    project.approvers_file.write_text("name: Lead\n", encoding="utf-8")

    answer = project.verify()

    assert answer["passed"] is False
    assert "must be a list of approvers" in answer["errors"][0]


def _verify_against(project, ref: str) -> dict:
    result = project.run("verify", "approval", "--since-ref", ref)
    return json.loads(result.stdout.splitlines()[0])


@pytest.mark.dhf_links("SRS-022")
@pytest.mark.dhf_testing("T5")
def test_deleting_the_list_is_refused_even_when_the_reference_cannot_be_reached(tmp_path: Path) -> None:
    """A branch could delete the list and name a reference no one can fetch, so the gate looked at nothing."""
    project = build_project(tmp_path)
    project.approvers_file.unlink()

    answer = _verify_against(project, "origin/nowhere")

    assert answer["passed"] is False
    assert "existed on this branch" in answer["errors"][0] and "approvers.yaml" in answer["errors"][0]


@pytest.mark.dhf_links("SRS-063")
@pytest.mark.dhf_testing("T1")
def test_a_project_that_never_had_a_list_is_told_so_when_the_reference_cannot_be_reached(tmp_path: Path) -> None:
    """The missing list is the answer, not the unreachable reference."""
    project = build_project(tmp_path, with_approvers=False)

    answer = _verify_against(project, "origin/nowhere")

    assert answer["passed"] is False
    assert "not configured" in answer["summary"] and "approvers.yaml: does not exist" in answer["errors"][0]
