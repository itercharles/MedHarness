"""A new project's `verify dhf` says once what it would say of every sample item (#651)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.scaffold import scaffold_dhf
from medharness.validation.case import invoke

REQUIREMENTS = ("CRS-001", "SYS-001", "SRS-001")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """What `init` writes: every item is a sample, and no requirement says how it is verified."""
    scaffold_dhf(tmp_path)
    return tmp_path


def _lines(stderr: str, kind: str) -> list[str]:
    return [line for line in stderr.splitlines() if f"[{kind}]" in line]


@pytest.mark.dhf_links("SRS-098")
@pytest.mark.dhf_testing("T1")
def test_three_items_with_the_same_warning_share_a_line_and_the_json_keeps_each(project: Path) -> None:
    code, answer, stderr = invoke(project, "verify", "dhf")
    assert code == 0
    for kind, said in (("placeholder", "placeholder text in title"), ("verification", "verification_criteria is empty")):
        [line] = _lines(stderr, kind)
        assert all(uid in line for uid in REQUIREMENTS), line
        for uid in REQUIREMENTS:
            assert any(w.startswith(f"{uid}: {said}") for w in answer["warnings"]), answer["warnings"]
    assert "item update <ID> --data" in stderr


@pytest.mark.dhf_links("SRS-098")
@pytest.mark.dhf_testing("T2")
def test_errors_keep_a_line_and_a_fix_each(project: Path) -> None:
    code, _, stderr = invoke(project, "verify", "dhf", "--strict")
    assert code == 1
    for uid in REQUIREMENTS:
        assert f"FAIL [placeholder] {uid}: placeholder text in title" in stderr
        assert f"item update {uid} --data" in stderr


@pytest.mark.dhf_links("SRS-089")
@pytest.mark.dhf_testing("T5")
def test_the_samples_placeholder_sentence_is_not_a_repeat(project: Path) -> None:
    _, answer, _ = invoke(project, "verify", "dhf")
    assert any("placeholder text in title, content" in w for w in answer["warnings"])
    assert not [w for w in answer["warnings"] if "word for word" in w]
