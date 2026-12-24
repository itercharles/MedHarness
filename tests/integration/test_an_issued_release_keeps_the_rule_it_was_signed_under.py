"""An upgrade that asked for one more signature made every earlier release fail, telling its signers to sign again (#666)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from medharness.validation.approval import _srs_needs, signed_and_issued
from medharness.validation.signing import project_in


@pytest.mark.dhf_links("SRS-103")
@pytest.mark.dhf_testing("T1")
def test_the_sheet_of_an_issued_release_shows_the_signature_it_was_issued_with(tmp_path: Path) -> None:
    signed_and_issued(tmp_path)
    project = project_in(tmp_path)
    _srs_needs(project, "quality-lead")
    out = project.root / "rel" / "1.0.0"
    result = project.run("build", "approvals", "--release", "1.0.0", "--out-dir", str(out), "--since-ref", "main")
    assert result.exit_code == 0, result.stderr
    assert "software-lead" in (out / "approval-sheet.html").read_text()


@pytest.mark.dhf_links("SRS-018")
@pytest.mark.dhf_testing("T2")
def test_a_manifest_whose_roles_are_not_a_list_is_refused(tmp_path: Path) -> None:
    signed_and_issued(tmp_path)
    project = project_in(tmp_path)
    path = project.dhf / "releases" / "1.0.0" / "manifest.yaml"
    path.write_text(yaml.safe_dump({**project.manifest(), "release_roles": "quality-lead"}))
    assert any("is not a release manifest" in e for e in project.verify("--release", "1.0.0")["errors"])


@pytest.mark.dhf_links("SRS-103")
@pytest.mark.dhf_testing("T5")
def test_a_branch_that_changes_an_issued_manifest_is_told_so(tmp_path: Path) -> None:
    signed_and_issued(tmp_path)
    project = project_in(tmp_path)
    said = "issued before this branch, which changes its manifest"
    assert not any(said in w for w in project.verify()["warnings"])
    path = project.dhf / "releases" / "1.0.0" / "manifest.yaml"
    path.write_text(yaml.safe_dump({**project.manifest(), "release_roles": []}))
    assert any(said in w for w in project.verify()["warnings"])
    path.unlink()
    assert any(said in w for w in project.verify()["warnings"])
