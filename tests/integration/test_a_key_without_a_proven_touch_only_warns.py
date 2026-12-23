"""A signature made with a key the list marks `no_touch_required` is valid, and says it was made without proven presence."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from dhfkit.approvers import Approver
from fixtures.approvals import build_project
from medharness.services.approval import unproven_presence


@pytest.mark.dhf_links("SRS-064")
@pytest.mark.dhf_testing("T2")
def test_a_valid_signature_from_a_no_touch_key_warns(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    project.ready_to_release()
    project.release()
    project.sign("Lead")

    answer = project.verify()

    assert answer["passed"] is True
    assert answer["warnings"] == [f"approvals: {project.records()[0].stem} was signed with a key marked no_touch_required: made without proven presence."]


@pytest.mark.dhf_links("SRS-064")
@pytest.mark.dhf_testing("T4")
def test_an_ordinary_key_warns_though_its_owner_is_not_marked(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    entries = yaml.safe_load(project.approvers_file.read_text())
    for entry in entries:
        entry["no_touch_required"] = False
    project.write_approvers(entries)
    project.approve("Lead", "--approvers")
    project.ready_to_release()
    project.release()
    for who in ("Lead", "Pat", "Sam", "Quinn"):
        project.sign(who)

    answer = project.verify()
    assert answer["passed"] is True, answer["errors"]
    assert len(answer["warnings"]) == 5 and all("with an ordinary key, which cannot require a touch" in w for w in answer["warnings"])

    out = project.root / "rel" / "1.0.0"
    assert project.run("build", "approvals", "--release", "1.0.0", "--out-dir", str(out), "--since-ref", "main").exit_code == 0
    sheet = (out / "approval-sheet.html").read_text()
    assert "not proven: an ordinary key" in sheet and "touch required" not in sheet


@pytest.mark.dhf_links("SRS-064")
@pytest.mark.dhf_testing("T3")
@pytest.mark.parametrize("key", ["sk-ssh-ed25519@openssh.com AAAA", "sk-ecdsa-sha2-nistp256@openssh.com AAAA"])
def test_a_hardware_key_gives_no_warning(key: str) -> None:
    """No test can sign with a hardware key, so this asks the judge."""
    who = Approver(name="Ada", principal="ada", roles=["quality-lead"], keys=[key])
    assert unproven_presence(who, key) is None
    assert "no_touch_required" in unproven_presence(who.model_copy(update={"no_touch_required": True}), key)
