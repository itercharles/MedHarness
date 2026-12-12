"""A project that signs releases issues one only signed: `item transition` and `verify approval` both hold the REL back."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from dhfkit.paths import DEFAULT_CONFIG_DIR
from fixtures.approvals import build_project
from medharness.validation.signing import Project

SIGNERS = ("Lead", "Pat", "Sam", "Quinn")


def _released(tmp_path: Path, *, with_approvers: bool = True) -> tuple[Project, str]:
    project = build_project(tmp_path, with_approvers=with_approvers)
    project.ready_to_release()
    rel = json.loads(project.release().stdout.splitlines()[0])["rel_id"]
    assert project.run("item", "transition", rel, "approved").exit_code == 0
    return project, rel


def _status(project: Project, rel: str) -> str:
    return yaml.safe_load(project.item_file(rel).read_text())["status"]


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T1")
def test_an_unsigned_release_cannot_be_released(tmp_path: Path) -> None:
    project, rel = _released(tmp_path)
    project.sign("Lead")

    result = project.run("item", "transition", rel, "released")

    assert result.exit_code == 1 and result.stdout == ""
    assert f"{rel} not moved to released: release 1.0.0 is not signed." in result.stderr
    assert "the CRS document has no signature" in result.stderr and "quality-lead: Quinn" in result.stderr
    assert "the SRS document" not in result.stderr
    assert _status(project, rel) == "approved"


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T2")
def test_a_signed_release_is_released(tmp_path: Path) -> None:
    project, rel = _released(tmp_path)
    for who in SIGNERS:
        project.sign(who)

    result = project.run("item", "transition", rel, "released")

    assert result.exit_code == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "released"


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T3")
def test_a_rel_released_by_hand_fails_verify_until_the_release_is_signed(tmp_path: Path) -> None:
    project, rel = _released(tmp_path)
    project.edit(rel, status="released")

    answer = project.verify()
    assert answer["passed"] is False
    assert any(e.startswith(f"{rel} is released on this branch, yet release 1.0.0: the release has no signature")
               for e in answer["errors"]), answer["errors"]

    for who in SIGNERS:
        project.sign(who)
    assert project.verify()["passed"] is True


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T4")
def test_a_rel_released_before_the_branch_is_not_judged_again(tmp_path: Path) -> None:
    project, rel = _released(tmp_path)
    project.edit(rel, status="released")
    project.commit()

    result = project.run("verify", "approval", "--since-ref", "HEAD")

    assert result.exit_code == 0, result.stderr
    assert json.loads(result.stdout)["passed"] is True


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T5")
def test_without_an_approvers_list_a_rel_is_released_as_before(tmp_path: Path) -> None:
    project, rel = _released(tmp_path, with_approvers=False)

    result = project.run("item", "transition", rel, "released")

    assert result.exit_code == 0, result.stderr
    assert _status(project, rel) == "released"


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T6")
def test_a_rel_lifecycle_that_never_reaches_released_fails_verify(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    rel_type = yaml.safe_load((DEFAULT_CONFIG_DIR / "doc_types" / "rel.yaml").read_text())
    rel_type["lifecycle"]["transitions"][-1]["to_state"] = "issued"
    (project.dhf / "config" / "doc_types").mkdir(exist_ok=True)
    (project.dhf / "config" / "doc_types" / "rel.yaml").write_text(yaml.safe_dump(rel_type))

    answer = project.verify()

    assert answer["passed"] is False
    assert any(e.startswith("REL: its lifecycle never reaches `released`") for e in answer["errors"]), answer["errors"]


@pytest.mark.dhf_links("SRS-080")
@pytest.mark.dhf_testing("T7")
def test_a_rel_whose_lifecycle_never_reaches_released_does_not_move(tmp_path: Path) -> None:
    project, rel = _released(tmp_path)
    rel_type = yaml.safe_load((DEFAULT_CONFIG_DIR / "doc_types" / "rel.yaml").read_text())
    rel_type["lifecycle"]["transitions"][-1]["to_state"] = "issued"
    (project.dhf / "config" / "doc_types").mkdir(exist_ok=True)
    (project.dhf / "config" / "doc_types" / "rel.yaml").write_text(yaml.safe_dump(rel_type))
    lifecycle = yaml.safe_load((DEFAULT_CONFIG_DIR / "global.yaml").read_text())["global_lifecycle"]
    lifecycle["states"].append({"id": "issued", "label": "Issued", "action_label": "Issue", "is_stable": True})
    global_yaml = project.dhf / "config" / "global.yaml"
    global_yaml.write_text(global_yaml.read_text() + yaml.safe_dump({"global_lifecycle": lifecycle}))

    result = project.run("item", "transition", rel, "issued")

    assert result.exit_code == 1 and result.stdout == "", result.stdout
    assert f"{rel} not moved to issued" in result.stderr
    assert "REL: its lifecycle never reaches `released`" in result.stderr, result.stderr
    assert _status(project, rel) == "approved"
