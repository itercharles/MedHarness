"""A CR that named its target release blocked every release after that one (#669)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.impact import sys_change
from medharness.validation.project import edit
from medharness.validation.signing import build_project


@pytest.mark.dhf_links("SRS-038")
@pytest.mark.dhf_testing("T3")
def test_the_next_release_is_built(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    project.ready_to_release()
    project.release()
    project.edit("CR-001", target_release=["REL-001"])
    project.release("1.1.0", "--cr", "CR-001")


def test_a_cr_need_not_list_a_release_recorded_on_its_branch(tmp_path: Path) -> None:
    sys_change(tmp_path)
    folder = tmp_path / "DHF" / "items" / "08_rel"
    folder.mkdir(exist_ok=True)
    (folder / "REL-001.yaml").write_text("id: REL-001\nversion: 1.0.0\nincluded_items: [CR-001]\nstatus: draft\n")
    code, answer, _ = invoke(tmp_path, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    assert code == 0, answer["errors"]
