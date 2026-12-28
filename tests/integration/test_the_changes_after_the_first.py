"""What a project meets after its first change: a merge conflict in an item, and code changed between two releases with no CR."""

from __future__ import annotations

from pathlib import Path

import pytest
from fixtures.approvals import build_project

from medharness.validation.case import invoke
from medharness.validation.project import edit, git, item_path
from medharness.validation.release import code_between_releases


@pytest.mark.dhf_links("SRS-041")
@pytest.mark.parametrize("command", [("verify", "dhf"), ("verify", "impact", "--cr", "CR-001"), ("item", "get", "SYS-001")])
def test_an_item_with_a_merge_conflict_is_called_that(tmp_path: Path, command: tuple[str, ...]) -> None:
    code_between_releases(tmp_path)
    path = item_path(tmp_path, "SYS-001")
    first, rest = path.read_text(encoding="utf-8").split("\n", 1)
    path.write_text(f"{first}\n<<<<<<< HEAD\ntitle: a\n=======\ntitle: b\n>>>>>>> main\n{rest}", encoding="utf-8")
    from click.testing import CliRunner

    from medharness.cli import main
    result = CliRunner().invoke(main, ["--dhf", str(tmp_path / "DHF"), *command])
    said = result.stdout + result.stderr
    assert result.exit_code != 0 and "SYS-001.yaml" in said and "unresolved merge conflict" in said and "simple key" not in said


def _code(root: Path, *args: str) -> list[str]:
    code, report, _ = invoke(root, "build", "release", "--release", "1.1.0", "--out-dir", str(root / "out" / "1.1.0"),
                             "--junit", str(root / "results" / "junit.xml"), *args)
    assert code == 0, report["errors"]
    return [w for w in report["warnings"] if w.startswith("code: ")]


@pytest.mark.dhf_links("SRS-083")
@pytest.mark.dhf_testing("T4")
def test_code_no_cr_of_the_release_accounts_for_is_named(tmp_path: Path) -> None:
    code_between_releases(tmp_path)
    assert _code(tmp_path) == [], "nothing changed since the last release"
    (tmp_path / "src" / "dose.py").write_text("DOSE = 2\n")
    git(tmp_path, "commit", "-qam", "hotfix")
    [warning] = _code(tmp_path)
    assert warning == ("code: src/dose.py changed since release 1.0.0 and reaches SRS-001, SWDD-001, "
                       "but no CR in release 1.1.0 lists them.")


@pytest.mark.dhf_links("SRS-083")
@pytest.mark.dhf_testing("T4")
@pytest.mark.parametrize("reviewed", [["SWDD-001"], []])
def test_code_a_cr_of_the_release_accounts_for_is_not(tmp_path: Path, reviewed: list[str]) -> None:
    code_between_releases(tmp_path)
    (tmp_path / "src" / "dose.py").write_text("DOSE = 2\n")
    edit(tmp_path, "CR-001", reviewed_items=reviewed)      # SRS-001 is in its affected_items
    git(tmp_path, "commit", "-qam", "the CR's change")
    warnings = _code(tmp_path, "--cr", "CR-001")
    assert warnings == [] if reviewed else "reaches SWDD-001, but" in warnings[0] and "SRS-001" not in warnings[0]


@pytest.mark.dhf_links("SRS-083")
@pytest.mark.dhf_testing("T4")
def test_a_previous_release_out_of_reach_is_said(tmp_path: Path) -> None:
    code_between_releases(tmp_path)
    manifest = tmp_path / "DHF" / "releases" / "1.0.0" / "manifest.yaml"
    text = manifest.read_text(encoding="utf-8")
    line = next(row for row in text.splitlines() if row.startswith("commit: "))
    manifest.write_text(text.replace(line, "commit: " + "0" * 40), encoding="utf-8")
    [warning] = _code(tmp_path)
    assert "what changed since release 1.0.0 was not compared" in warning


@pytest.mark.parametrize("status", ["draft", "released"])
def test_an_issued_release_is_sent_to_its_own_commit_not_to_a_rebuild(tmp_path: Path, status: str) -> None:
    """`build release --write` refuses to rebuild a release that moved on, so the advice to do so led nowhere."""
    project = build_project(tmp_path)
    project.ready_to_release()
    project.release()
    rel = next(p.stem for p in (project.dhf / "items").rglob("REL-*.yaml") if "version: 1.0.0" in p.read_text())
    project.edit(rel, status=status)
    project.edit("SYS-001", content="Changed for the next release.")
    [error] = [e for e in project.verify("--release", "1.0.0")["errors"] if e.startswith("SYS-001: was edited")]
    assert ("Rerun `medharness build release" in error) is (status == "draft")
    assert ("check out the commit that issued it" in error) is (status == "released")
