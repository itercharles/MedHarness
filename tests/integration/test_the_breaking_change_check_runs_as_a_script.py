"""`scripts/check_breaking.py` as the release job runs it: two files, a verdict on stdout, the reasons on stderr."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_breaking.py"


def _run(tmp_path: Path, previous: dict | None, new: dict, previous_version: str, new_version: str):
    old_file, new_file = tmp_path / "previous.json", tmp_path / "new.json"
    if previous is not None:
        old_file.write_text(json.dumps(previous))
    new_file.write_text(json.dumps(new))
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(old_file), str(new_file),
         "--previous-version", previous_version, "--new-version", new_version],
        capture_output=True, text=True)


def test_a_break_in_a_minor_after_1_0_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, {"reports": {"GateResult": {"passed": "boolean"}}}, {"reports": {"GateResult": {}}}, "1.0.0", "1.1.0")
    assert result.returncode == 1
    answer = json.loads(result.stdout)
    assert answer["passed"] is False and answer["errors"] == ["reports.GateResult.passed: removed"]
    assert "reports.GateResult.passed: removed" in result.stderr


def test_the_same_break_before_1_0_is_a_warning(tmp_path: Path) -> None:
    result = _run(tmp_path, {"reports": {"GateResult": {"passed": "boolean"}}}, {"reports": {"GateResult": {}}}, "0.9.0", "0.10.0")
    assert result.returncode == 0
    answer = json.loads(result.stdout)
    assert answer["passed"] is True and answer["warnings"] == ["reports.GateResult.passed: removed"]


def test_a_previous_release_without_a_surface_file_passes(tmp_path: Path) -> None:
    result = _run(tmp_path, None, {"reports": {}}, "0.93.1", "1.0.0")
    assert result.returncode == 0
    assert len(json.loads(result.stdout)["warnings"]) == 1
    assert result.stdout.count("\n") == 1


def test_this_repository_surface_does_not_break_itself() -> None:
    surface = ROOT / "docs" / "public-surface.json"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(surface), str(surface), "--previous-version", "1.0.0", "--new-version", "1.1.0"],
        capture_output=True, text=True)
    assert result.returncode == 0 and json.loads(result.stdout)["passed"] is True
