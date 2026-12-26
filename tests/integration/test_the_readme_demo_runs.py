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
    ("4-drafted", "CR-002", []),
])
def test_each_branch_is_judged_as_shown(demo: Path, branch: str, cr: str | None, errors: list[str]) -> None:
    subprocess.run(["git", "checkout", "-q", branch], cwd=demo, check=True)
    code, answer, _ = invoke(demo, "verify", "impact", *(["--cr", cr] if cr else []), "--since-ref", "main")
    assert code == (1 if errors else 0)
    assert len(answer["errors"]) == len(errors), answer["errors"]
    for text, error in zip(errors, answer["errors"]):
        assert text in error


def test_the_readme_shows_a_finding_as_it_is_printed(demo: Path) -> None:
    subprocess.run(["git", "checkout", "-q", "2-incomplete"], cwd=demo, check=True)
    _, _, stderr = invoke(demo, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    shown = [ln.strip() for ln in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
             if ln.strip().startswith("FAIL")]
    assert shown and set(shown) <= set(stderr.splitlines())


def test_the_drafted_change_goes_through_to_a_release(demo: Path) -> None:
    subprocess.run(["git", "checkout", "-q", "4-drafted"], cwd=demo, check=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q", "--junit-xml=out/junit.xml"], cwd=demo, check=True,
                   env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True)
    assert invoke(demo, "verify", "tests", "--cr", "CR-002", "--junit", str(demo / "out"))[0] == 0
    code, answer, _ = invoke(demo, "build", "release", "--release", "1.1.0",
                             "--junit", str(demo / "out"), "--out-dir", str(demo / "artifacts"))
    assert code == 0, answer["errors"]
    assert (demo / "artifacts/specifications/SRS_Specification_1.1.0.html").is_file()
