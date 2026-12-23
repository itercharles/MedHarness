"""The project's plans are controlled documents: a release's manifest pins them and its signatures cover them."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fixtures.approvals import build_project
from medharness.validation.signing import Project


def _with_a_plan(tmp_path: Path) -> Project:
    project = build_project(tmp_path)
    plans = project.dhf / "documents" / "plans"
    plans.mkdir(parents=True, exist_ok=True)
    (plans / "development_plan.md").write_text("# Development Plan\n\nSoftware safety class B.\n", encoding="utf-8")
    project.ready_to_release()
    project.release()
    return project


@pytest.mark.dhf_links("SRS-081")
@pytest.mark.dhf_testing("T1")
def test_the_manifest_pins_each_plan_and_the_quality_lead_signs_them(tmp_path: Path) -> None:
    project = _with_a_plan(tmp_path)

    plan = project.manifest()["documents"]["PLAN"]
    assert [i["id"] for i in plan["items"]] == ["development_plan"]
    assert plan["file"] == "plans/"
    entry = plan["items"][0]
    rendered = project.root / "rel" / "1.0.0" / entry["file"]
    assert entry["file"] == "plans/development_plan.html"
    assert entry["file_hash"] == "sha256:" + hashlib.sha256(rendered.read_bytes()).hexdigest()
    assert "## PLAN" in (project.dhf / "releases" / "1.0.0" / "changes.md").read_text()

    for who in ("Lead", "Pat", "Sam"):
        project.sign(who)
    answer = project.verify("--release", "1.0.0")
    assert answer["passed"] is False
    assert any(e.startswith("release 1.0.0: the PLAN document has no signature") and "quality-lead: Quinn" in e
               for e in answer["errors"]), answer["errors"]

    project.sign("Quinn")
    assert project.verify("--release", "1.0.0")["passed"] is True
    sheet = project.run("build", "approvals", "--release", "1.0.0", "--out-dir", str(project.root / "rel" / "1.0.0"), "--since-ref", "main")
    assert sheet.exit_code == 0, sheet.stderr
    assert "PLAN: Plans" in (project.root / "rel" / "1.0.0" / "approval-sheet.html").read_text()


@pytest.mark.dhf_links("SRS-081")
@pytest.mark.dhf_testing("T2")
def test_a_plan_edited_after_the_manifest_fails_the_release(tmp_path: Path) -> None:
    project = _with_a_plan(tmp_path)
    for who in ("Lead", "Pat", "Sam", "Quinn"):
        project.sign(who)
    (project.dhf / "documents" / "plans" / "development_plan.md").write_text("# Development Plan\n\nClass C.\n")

    answer = project.verify("--release", "1.0.0")

    assert answer["passed"] is False
    assert any(e.startswith("development_plan: was edited after the manifest of release 1.0.0 was written (PLAN document)")
               for e in answer["errors"]), answer["errors"]
