"""A bundle names a commit, and the tree it was built from is that commit's content (or says it is not)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from medharness.validation import release as cases
from medharness.validation.case import invoke
from medharness.validation.project import commit_base, edit, git


@pytest.fixture
def project(tmp_path: Path) -> Path:
    cases.releasable(tmp_path)
    return tmp_path


def _release(root: Path, *extra: str, junit: Path | None = None) -> tuple[int, dict]:
    code, report, _ = invoke(root, "build", "release", "--release", "1.0.0", "--out-dir", str(root / "out"),
                             "--junit", str(junit or root / "results" / "junit.xml"), *extra)
    return code, report


@pytest.mark.dhf_links("SRS-078")
@pytest.mark.dhf_testing("T1")
def test_a_written_release_of_a_dirty_tree_is_refused(project: Path) -> None:
    cases.dirty_tree_blocks_the_written_release(project)


def test_a_deleted_file_counts_and_a_long_list_is_cut(project: Path) -> None:
    commit_base(project)
    (project / "DHF" / "items" / "03_srs" / "SRS-001.yaml").unlink()
    for index in range(7):
        (project / "DHF" / f"note{index}.txt").write_text("x\n", encoding="utf-8")
    code, report = _release(project, "--write")
    assert code == 1 and report["rel_id"] is None
    (message,) = [e for e in report["errors"] if e.startswith("branch:")]
    assert "SRS-001.yaml" in message and "and 3 more" in message
    assert (project / "out" / "RELEASE-REFUSED.txt").is_file()


@pytest.mark.dhf_links("SRS-078")
@pytest.mark.dhf_testing("T2")
def test_what_the_release_writes_and_files_outside_the_dhf_are_not_changes(project: Path) -> None:
    cases.what_the_release_itself_writes_is_not_dirt(project)


def test_the_test_results_given_to_the_release_are_not_changes(project: Path) -> None:
    (project / ".gitignore").unlink()
    commit_base(project)
    junit = project / "results" / "junit.xml"
    junit.write_text(junit.read_text() + "<!-- rerun -->\n", encoding="utf-8")
    code, report = _release(project, "--write")
    assert code == 0, report["errors"]


@pytest.mark.dhf_links("SRS-078")
@pytest.mark.dhf_testing("T3")
def test_a_dry_run_of_a_dirty_tree_warns_and_records_it(project: Path) -> None:
    cases.dry_run_on_a_dirty_tree_warns(project)


@pytest.mark.dhf_links("SRS-078")
@pytest.mark.dhf_testing("T4")
def test_outside_a_repository_the_tree_is_unknown_not_a_crash(project: Path) -> None:
    cases.outside_a_repository_the_tree_is_unknown(project)
    code, report = _release(project, "--write")
    assert code == 0 and report["rel_id"], report["errors"]
    assert json.loads((project / "out" / "release-baseline.json").read_text())["tree_clean"] is None


@pytest.mark.dhf_links("SRS-078")
@pytest.mark.dhf_testing("T5")
def test_a_tag_event_warns_when_head_is_not_the_tagged_commit(project: Path) -> None:
    cases.tag_event_warns_when_head_is_not_the_tag(project)


def test_a_release_in_a_repository_with_no_commit_does_not_crash(project: Path) -> None:
    git(project, "init", "-q", "-b", "main")
    code, report = _release(project)
    assert code == 0 and any(w.startswith("branch: not a git repository") for w in report["warnings"])
