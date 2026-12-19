"""A requirement sentence that repeats its parent's almost word for word adds nothing a tier lower (#541).

`verify dhf` warns, and never blocks, even under --strict: the score is a heuristic.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.store import open_store
from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf

SYS = ("The system shall allow a stored structure set to be compared with the active workspace "
       "without replacing it. The result shall be visible inline in the review workflow.")


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Repeats")
    dhf = tmp_path / "DHF"
    open_store(dhf).update_item("SYS-001", {"content": SYS})
    return dhf


def _verify(dhf: Path, *flags: str):
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf", *flags])
    return result, json.loads(result.stdout.splitlines()[0])


def _srs(dhf: Path, content: str) -> None:
    open_store(dhf).update_item("SRS-001", {"content": content})


def _repeats(answer: dict) -> list[str]:
    return [w for w in answer["warnings"] if "word for word" in w]


@pytest.mark.dhf_links("SRS-089")
@pytest.mark.dhf_testing("T1")
def test_a_sentence_that_repeats_its_parent_is_named(dhf: Path) -> None:
    _srs(dhf, "The client software shall allow a stored structure set to be compared with the active "
              "workspace without replacing it. It shall list the structures added and removed by name.")
    result, answer = _verify(dhf)
    assert result.exit_code == 0
    assert _repeats(answer) == [
        'SRS-001: 1 sentence repeats SYS-001 almost word for word, starting "The client software shall '
        'allow a stored structure set to be compared with the…"'
    ]
    assert "Fix: say in SRS-001 what it adds to SYS-001" in result.stderr


@pytest.mark.dhf_links("SRS-089")
@pytest.mark.dhf_testing("T1")
def test_every_repeated_sentence_is_counted(dhf: Path) -> None:
    _srs(dhf, SYS.replace("The system", "The software"))
    _, answer = _verify(dhf)
    assert _repeats(answer) and _repeats(answer)[0].startswith("SRS-001: 2 sentences repeat SYS-001")


@pytest.mark.dhf_links("SRS-089")
@pytest.mark.dhf_testing("T2")
@pytest.mark.parametrize("content", [
    "The software shall open a stored structure set in a side panel and colour each changed contour, "
    "leaving the active workspace as it is.",
    "The result shall be visible inline.",
], ids=["reworded", "short"])
def test_a_refinement_or_a_short_sentence_is_not_a_repeat(dhf: Path, content: str) -> None:
    _srs(dhf, content)
    _, answer = _verify(dhf)
    assert _repeats(answer) == []


@pytest.mark.dhf_links("SRS-089")
@pytest.mark.dhf_testing("T3")
def test_a_repeat_does_not_fail_strict(dhf: Path) -> None:
    _, clean = _verify(dhf, "--strict")
    _srs(dhf, SYS)
    result, answer = _verify(dhf, "--strict")
    assert _repeats(answer) and answer["passed"] == clean["passed"]
    assert result.exit_code == (0 if clean["passed"] else 1)
    assert not [e for e in answer["errors"] if "word for word" in e]
