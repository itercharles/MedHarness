"""The evidence bundle of a release says what it was built from, and an auditor can trust its headline.

A mock audit of a real project's bundle found: the manifest hashed everything but the test results, the baseline
named neither the commit nor the tool, and every traceability chain read `not_verified` because design items were
expected to carry tests.
"""

from __future__ import annotations

import hashlib
import json
from importlib import metadata
from pathlib import Path

import pytest

from medharness.validation import release as release_cases
from medharness.validation.case import invoke
from medharness.validation.project import git


@pytest.fixture
def project(tmp_path: Path) -> Path:
    release_cases.releasable(tmp_path)
    return tmp_path


def _release(root: Path) -> Path:
    code, report, _ = invoke(root, "build", "release", "--release", "1.0.0", "--out-dir", str(root / "out"),
                             "--junit", str(root / "results" / "junit.xml"))
    assert code == 0, report.get("errors")
    return root / "out"


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T3")
def test_the_manifest_hashes_the_test_results_the_release_was_given(project: Path) -> None:
    out = _release(project)

    manifest = json.loads((out / "evidence-manifest.json").read_text())
    hashes = {f["path"]: f["sha256"] for f in manifest["files"]}
    given = (project / "results" / "junit.xml").read_bytes()
    assert hashes["test-results/junit.xml"] == hashlib.sha256(given).hexdigest()
    assert (out / "test-results" / "junit.xml").read_bytes() == given
    summary = json.loads((out / "evidence-summary.json").read_text())
    assert summary["artifacts"]["junit_files"] == ["test-results/junit.xml"]


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T5")
def test_a_refused_release_says_so_inside_its_bundle(project: Path) -> None:
    release_cases.refused_bundle_says_so(project)


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T6")
def test_the_bundle_names_no_path_of_the_machine_that_built_it(project: Path) -> None:
    release_cases.bundle_names_no_absolute_path(project)


def test_a_directory_of_test_results_is_copied_whole_and_two_with_one_name_do_not_overwrite(project: Path) -> None:
    for name in ("srs", "sys"):
        (project / "more" / name).mkdir(parents=True)
        (project / "more" / name / "junit.xml").write_text((project / "results" / "junit.xml").read_text() + f"<!--{name}-->")
    code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", str(project / "out"),
                             "--junit", str(project / "results" / "junit.xml"),
                             "--junit", str(project / "more" / "srs"), "--junit", str(project / "more" / "sys"))
    assert code == 0, report.get("errors")

    summary = json.loads((project / "out" / "evidence-summary.json").read_text())
    names = summary["artifacts"]["junit_files"]
    assert len(names) == 3 and len(set(names)) == 3
    assert all((project / "out" / n).is_file() for n in names)


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T4")
def test_the_baseline_names_the_commit_and_the_tool_and_the_sbom_subject_the_release(project: Path) -> None:
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "t")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "base")
    import subprocess
    head = subprocess.run(["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()

    out = _release(project)

    baseline = json.loads((out / "release-baseline.json").read_text())
    assert baseline["commit_sha"] == head
    assert baseline["medharness_version"] == metadata.version("medharness")
    assert json.loads((out / "sbom.cdx.json").read_text())["metadata"]["component"]["version"] == "1.0.0"


def test_a_chain_whose_requirements_are_verified_reads_verified_though_design_items_have_no_tests(project: Path) -> None:
    out = _release(project)

    report = json.loads((out / "traceability" / "Requirements_Traceability_Report.json").read_text())

    assert report["rows"], "no chain in the report"
    for row in report["rows"]:
        assert "SWDD" not in row["level_statuses"], "design items are not verified by tests"
        assert row["verification_status"] == "verified", row


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T7")
def test_the_bundle_has_an_index_the_manifest_hashes(project: Path) -> None:
    release_cases.bundle_has_an_index(project)


@pytest.mark.dhf_links("SRS-048")
@pytest.mark.dhf_testing("T8")
def test_no_file_of_the_bundle_goes_undescribed(project: Path) -> None:
    release_cases.every_file_of_the_bundle_is_described(project)


def test_every_row_of_the_table_describes_a_distinct_name() -> None:
    from medharness.services.bundle_index import RECORDS, describe

    assert len({r.pattern for r in RECORDS}) == len(RECORDS)
    assert all(describe(r.pattern.replace("*", "html")) is r for r in RECORDS)
    assert describe("README.md") is None and describe("surprise.bin") is None


def test_a_rerun_into_the_same_folder_carries_no_test_result_of_the_run_before(project: Path) -> None:
    stale = project / "out" / "test-results" / "old-junit.xml"
    stale.parent.mkdir(parents=True)
    stale.write_text("<testsuite/>")

    out = _release(project)

    manifest = json.loads((out / "evidence-manifest.json").read_text())
    assert not stale.exists()
    assert [f["path"] for f in manifest["files"] if f["path"].startswith("test-results/")] == ["test-results/junit.xml"]


def test_test_results_given_from_inside_the_bundle_folder_are_kept(project: Path) -> None:
    inside = project / "out" / "test-results" / "junit.xml"
    inside.parent.mkdir(parents=True)
    inside.write_bytes((project / "results" / "junit.xml").read_bytes())

    code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", str(project / "out"),
                             "--junit", str(inside))

    assert code == 0, report.get("errors")
    assert inside.read_bytes() == (project / "results" / "junit.xml").read_bytes()


def _strings(node) -> list[str]:
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return [node] if isinstance(node, str) else []


def test_the_summary_carries_every_warning_of_its_checks_and_paths_inside_the_bundle(project: Path, monkeypatch) -> None:
    monkeypatch.chdir(project)
    _, dhf, _ = invoke(project, "verify", "dhf", "--strict")
    assert dhf["warnings"], "the starter should give verify dhf a warning to carry"

    code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", "artifacts",
                             "--junit", "results/junit.xml")

    assert code == 0, report.get("errors")
    summary = json.loads((project / "artifacts" / "evidence-summary.json").read_text())
    assert set(dhf["warnings"]) <= set(summary["warnings"]) and set(dhf["warnings"]) <= set(report["warnings"])
    paths = [s for s in _strings(summary["artifacts"]) if "/" in s]
    assert paths and all((project / "artifacts" / p).exists() for p in paths), paths


def _wrong_hashes(out: Path) -> list[str]:
    files = json.loads((out / "evidence-manifest.json").read_text())["files"]
    return [f["path"] for f in files if hashlib.sha256((out / f["path"]).read_bytes()).hexdigest() != f["sha256"]]


@pytest.mark.dhf_links("SRS-097")
@pytest.mark.dhf_testing("T1")
def test_a_second_run_into_the_same_folder_lists_no_wrong_hash(project: Path) -> None:
    for _ in range(2):
        code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", str(project / "out"),
                                 "--junit", str(project / "results" / "junit.xml"))
        assert code == 0 and not [w for w in report["warnings"] if "not written by this release" in w]
        assert _wrong_hashes(project / "out") == []
        assert "evidence-manifest.json" not in report["files"]
    assert "hashes every other file" in (project / "out" / "README.md").read_text()


@pytest.mark.dhf_links("SRS-097")
@pytest.mark.dhf_testing("T2")
def test_a_file_the_release_did_not_write_is_named_and_kept(project: Path) -> None:
    out = _release(project)
    (out / "specifications" / "old.html").write_text("an earlier run", encoding="utf-8")
    code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", str(out),
                             "--junit", str(project / "results" / "junit.xml"))
    named = [w for w in report["warnings"] if "not written by this release" in w]
    assert code == 0 and len(named) == 1
    assert named[0].startswith("release 1.0.0: 1 file(s) already in out/") and "specifications/old.html" in named[0]
    assert named == [w for w in json.loads((out / "evidence-summary.json").read_text())["warnings"] if w in named]
    assert (out / "specifications" / "old.html").is_file() and _wrong_hashes(out) == []


@pytest.mark.dhf_links("SRS-097")
@pytest.mark.dhf_testing("T2")
def test_the_results_it_was_given_are_not_left_over(project: Path) -> None:
    out = project / "out"
    out.mkdir()
    given = out / "junit.xml"
    given.write_bytes((project / "results" / "junit.xml").read_bytes())
    code, report, _ = invoke(project, "build", "release", "--release", "1.0.0", "--out-dir", str(out), "--junit", str(given))
    assert code == 0 and not [w for w in report["warnings"] if "not written by this release" in w]
