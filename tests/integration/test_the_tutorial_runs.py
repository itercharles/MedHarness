"""docs/tutorial.md and docs/first-project.md are walkthroughs a stranger follows: run as written, they end where they say.

The tests run the fenced `bash` blocks of each in order, in a fresh git repository. In the
tutorial the first `verify impact` must refuse the change and the last must pass; every other block must succeed.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

TUTORIAL = Path(__file__).resolve().parents[2] / "docs" / "tutorial.md"
FIRST_PROJECT = TUTORIAL.with_name("first-project.md")


def _blocks(page: Path) -> list[str]:
    blocks = re.findall(r"^```bash\n(.*?)^```$", page.read_text(encoding="utf-8"), re.S | re.M)
    return ["\n".join(ln for ln in b.splitlines() if not ln.startswith("pip install")) + "\n" for b in blocks]


def _reader(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """An empty directory, and an environment where the commands of a page are this checkout's."""
    shim = tmp_path / "bin"
    shim.mkdir()
    for name in ("medharness", "pytest"):
        (shim / name).write_text(f'#!/bin/sh\nexec "{sys.executable}" -m {name} "$@"\n')
        (shim / name).chmod(0o755)
    work = tmp_path / "work"
    work.mkdir()
    return work, {
        # The release workflow runs on a tag, which is of this repository and not of the reader's project.
        **{k: v for k, v in os.environ.items() if not k.startswith("GITHUB_REF")},
        "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}",
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }


def test_the_tutorial_ends_with_the_check_passing(tmp_path: Path) -> None:
    work, env = _reader(tmp_path)

    checks = []
    for block in _blocks(TUTORIAL):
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


def test_the_first_project_ends_with_a_signed_release(tmp_path: Path) -> None:
    work, env = _reader(tmp_path)

    # One script, as a reader's one terminal: a later block runs in the directory an earlier one entered.
    script = "\n".join(_blocks(FIRST_PROJECT))
    done = subprocess.run(["bash", "-e", "-c", script], cwd=work, env=env, capture_output=True, text=True)

    assert done.returncode == 0, done.stderr[-3000:]
    project = work / "temp-alarm"
    assert "status: released" in (project / "DHF/items/08_rel/REL-001.yaml").read_text()
    assert (project / "artifacts/approval-sheet.html").is_file()
    assert (project / "artifacts/README.md").is_file()
    warned = [ln for ln in done.stderr.splitlines() if ln.startswith("WARN")]
    assert all("ordinary key" in ln or "no SOUP items" in ln for ln in warned), warned
