"""The README's pump demo gives the outcome the README and the clip show."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from medharness.validation.case import invoke

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def demo(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("demo")
    command = root / "bin" / "medharness"
    command.parent.mkdir()
    command.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m medharness "$@"\n', encoding="utf-8")
    command.chmod(0o755)
    env = {**os.environ, "PATH": f"{command.parent}{os.pathsep}{os.environ['PATH']}", "PYTHONPATH": str(ROOT)}
    done = subprocess.run(["bash", str(ROOT / "examples" / "pump-demo.sh")], cwd=root, env=env,
                          capture_output=True, text=True)
    log = root / "pump-demo" / "setup.log"
    assert done.returncode == 0, done.stdout + done.stderr + (log.read_text() if log.is_file() else "")
    return root / "pump-demo"


@pytest.mark.parametrize(("branch", "cr", "errors"), [
    ("1-code-only", None, ["src/rate_control/rate.py since main, and names no CR"]),
    ("2-incomplete", "CR-001", ["RCM-001: depends on SYS-001", "RCM-001 controls SYS-001",
                                "RISK-001 is mitigated by RCM-001"]),
    ("3-complete", "CR-001", []),
])
def test_each_branch_is_judged_as_shown(demo: Path, branch: str, cr: str | None, errors: list[str]) -> None:
    subprocess.run(["git", "checkout", "-q", branch], cwd=demo, check=True)
    code, answer, _ = invoke(demo, "verify", "impact", *(["--cr", cr] if cr else []), "--since-ref", "main")
    assert code == (1 if errors else 0)
    assert len(answer["errors"]) == len(errors), answer["errors"]
    for text, error in zip(errors, answer["errors"]):
        assert text in error
        assert not cr or text in (ROOT / "README.md").read_text(encoding="utf-8"), "the README shows another output"
