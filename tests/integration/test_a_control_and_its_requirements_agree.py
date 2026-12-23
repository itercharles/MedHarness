"""`verify dhf` names a control linked to a requirement and to another one's parent (#665)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from medharness.validation.case import invoke
from medharness.validation.project import edit, item_path, starter


def _links(root: Path, *implements: str) -> tuple[int, list[str]]:
    edit(root, "RCM-001", implements=list(implements))
    code, answer, _ = invoke(root, "verify", "dhf", "--strict")
    return code, [w for w in answer["warnings"] if "one of these links is wrong" in w]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    starter(tmp_path, "Links")
    source = item_path(tmp_path, "SYS-001")
    data = yaml.safe_load(source.read_text())
    data.update(id="SYS-002", title="Another system requirement")
    (source.parent / "SYS-002.yaml").write_text(yaml.safe_dump(data))
    return tmp_path


@pytest.mark.dhf_links("SRS-102")
@pytest.mark.dhf_testing("T1")
def test_a_requirement_beside_another_ones_parent_is_named(root: Path) -> None:
    _, found = _links(root, "SYS-002", "SRS-001")
    assert found == ["RCM-001: names SRS-001, whose parent is SYS-001, beside SYS-002: "
                     "one of these links is wrong, or one is missing."]


@pytest.mark.dhf_links("SRS-102")
@pytest.mark.dhf_testing("T2")
@pytest.mark.parametrize("implements", [("SYS-001", "SRS-001"), ("SRS-001",), ("SYS-002",), ("SYS-001", "SYS-002", "SRS-001")])
def test_links_that_agree_are_not(root: Path, implements: tuple[str, ...]) -> None:
    assert _links(root, *implements)[1] == []
