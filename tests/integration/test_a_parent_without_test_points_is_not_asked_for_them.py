"""A requirement tested through its children has no test points to update (#653)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.project import commit_base, edit, starter


def _warned(root: Path, **srs) -> bool:
    starter(root, "Points")
    edit(root, "SYS-001", testing="")
    edit(root, "SRS-001", testing="T1: 120 alarms", **srs)
    commit_base(root)
    edit(root, "SYS-001", content="The system shall alarm above 120.")
    _, answer, _ = invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    return any(w.startswith("SYS-001: changed what it requires but its `testing` points") for w in answer["warnings"])


@pytest.mark.dhf_links("SRS-099")
@pytest.mark.dhf_testing("T2")
def test_a_parent_tested_through_its_child_is_not_warned_about(tmp_path: Path) -> None:
    assert not _warned(tmp_path, verification_method=["Test"])


@pytest.mark.dhf_links("SRS-099")
@pytest.mark.dhf_testing("T3")
def test_a_parent_whose_child_is_only_inspected_is(tmp_path: Path) -> None:
    assert _warned(tmp_path, verification_method=["Inspection"])


@pytest.mark.dhf_links("SRS-099")
@pytest.mark.dhf_testing("T1")
def test_a_requirement_with_points_that_stayed_the_same_is(tmp_path: Path) -> None:
    starter(tmp_path, "Points")
    edit(tmp_path, "SYS-001", testing="T1: 100 alarms")
    commit_base(tmp_path)
    edit(tmp_path, "SYS-001", content="The system shall alarm above 120.")
    _, answer, _ = invoke(tmp_path, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    assert any(w.startswith("SYS-001: changed what it requires but its `testing` points") for w in answer["warnings"])
