"""The diff `build code` shows the model names tracked and new files alike, from the project root."""

from __future__ import annotations

import subprocess
from pathlib import Path

from medharness.services import git


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_a_project_below_the_top_of_the_repository_sees_one_naming(tmp_path: Path) -> None:
    project = tmp_path / "product"
    (project / "src").mkdir(parents=True)
    (project / "src" / "dose.py").write_text("DOSE = 1\n")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "-A")
    _git(tmp_path, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "base")
    (project / "src" / "dose.py").write_text("DOSE = 2\n")
    (project / "src" / "export.py").write_text("EXPORT = 1\n")

    diff = git.compute_diff(project, "main", ".")

    headers = [line for line in diff.splitlines() if line.startswith("diff --git")]
    assert headers == ["diff --git a/src/dose.py b/src/dose.py", "diff --git a/src/export.py b/src/export.py"]
