"""docs/tutorial.md is a walkthrough a stranger follows: its commands, run as written, must end where it says.

The test runs the fenced `bash` blocks of the tutorial in order, in a fresh git repository. The first
`verify impact` must refuse the change and the last must pass; every other block must succeed.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

TUTORIAL = Path(__file__).resolve().parents[2] / "docs" / "tutorial.md"


def _blocks() -> list[str]:
    blocks = re.findall(r"^```bash\n(.*?)^```$", TUTORIAL.read_text(encoding="utf-8"), re.S | re.M)
    return ["\n".join(ln for ln in b.splitlines() if not ln.startswith("pip install")) + "\n" for b in blocks]


def test_the_tutorial_ends_with_the_check_passing(tmp_path: Path) -> None:
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "medharness").write_text(f'#!/bin/sh\nexec "{sys.executable}" -m medharness "$@"\n')
    (shim / "medharness").chmod(0o755)
    work = tmp_path / "work"
    work.mkdir()
    env = {
        **os.environ,
        "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}",
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }

    checks = []
    for block in _blocks():
        result = subprocess.run(["bash", "-e", "-c", block], cwd=work, env=env, capture_output=True, text=True)
        if "verify impact" in block:
            checks.append(result)
        else:
            assert result.returncode == 0, f"{block}\n{result.stderr}"
        if (work / "dose-app").exists():
            work = work / "dose-app"

    assert len(checks) == 2
    first, last = checks
    assert first.returncode != 0 and "affected_items" in first.stderr
    assert last.returncode == 0, last.stderr
    assert "PASS [impact] CR-002" in last.stderr
