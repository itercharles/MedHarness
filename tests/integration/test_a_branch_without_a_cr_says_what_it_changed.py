"""`verify impact` with no `--cr` says in its summary what the branch changed (#622)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.project import commit_base, edit, starter


@pytest.mark.parametrize(("item", "code", "what"), [
    (True, False, "the DHF"),
    (False, True, "code a module owns"),
    (True, True, "the DHF and code a module owns"),
])
def test_the_summary_names_what_changed(tmp_path: Path, item: bool, code: bool, what: str) -> None:
    starter(tmp_path, "NoCR")
    edit(tmp_path, "MODULE-001", paths=["src/dose.py"])
    source = tmp_path / "src" / "dose.py"
    source.parent.mkdir()
    source.write_text("DOSE = 1\n", encoding="utf-8")
    commit_base(tmp_path)
    if item:
        edit(tmp_path, "SYS-001", content="Rewritten with no CR.")
    if code:
        source.write_text("DOSE = 2\n", encoding="utf-8")

    exit_code, answer, _ = invoke(tmp_path, "verify", "impact", "--since-ref", "main")

    assert exit_code == 1
    assert answer["summary"] == f"Failed: The branch changes {what} since main and names no CR."
