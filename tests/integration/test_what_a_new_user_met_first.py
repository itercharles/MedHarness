"""The commands a new project runs first, in the states a new project is in (#627, #629, #632, #633, #635)."""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from medharness.validation.case import invoke
from medharness.validation.project import commit_base, dimensions, edit, git, starter


def _soup(root: Path) -> dict[str, dict]:
    items = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in (root / "DHF" / "items" / "09_soup").glob("*.yaml")]
    return {item["name"]: item for item in items}


def _release(root: Path, *args: str) -> Path:
    """The evidence of a release, written whether or not the release is ready."""
    junit = root / "junit"
    junit.mkdir(exist_ok=True)
    (junit / "x.xml").write_text("<testsuites/>", encoding="utf-8")
    invoke(root, "build", "release", "--release", "1.0.0", "--out-dir", str(root / "out"), "--junit", str(junit), *args)
    return root / "out"


# --- unpinned Python dependencies --------------------------------------------------------------

@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T6")
def test_a_python_dependency_without_a_version_is_registered_and_named(tmp_path: Path) -> None:
    starter(tmp_path, "Soup")
    (tmp_path / "base.txt").write_text("scipy ~= 1.11  # maths\n-r requirements.txt\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text(
        "-r base.txt\nnumpy>=1.26,<3 ; python_version > '3.8'\nrequests == 2.33.0 \\\n    --hash=sha256:00\nflask\n"
        "tool @ https://example.com/tool.whl\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["rich[jupyter]>=13", "numpy>=1"]\n', encoding="utf-8")

    code, answer, stderr = invoke(tmp_path, "build", "soup")

    assert code == 0, answer["errors"]
    versions = {name: item["version"] for name, item in _soup(tmp_path).items()}
    versions.pop("example-library", None)
    assert versions == {"scipy": "~=1.11", "numpy": ">=1.26,<3", "requests": "2.33.0", "flask": "*", "tool": "*",
                        "rich": ">=13"}
    assert {w.split(":")[0] for w in answer["warnings"]} == {"scipy", "numpy", "flask", "tool", "rich"}
    assert "WARN: numpy: no exact version" in stderr

    out = _release(tmp_path, "--dependency-file", str(tmp_path / "requirements.txt"))
    components = {c["name"]: c for c in json.loads((out / "sbom.cdx.json").read_text())["components"]}
    assert "purl" not in components["numpy"] and "purl" not in components["flask"]
    assert components["requests"]["purl"] == "pkg:pypi/requests@2.33.0"


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T7")
def test_a_recorded_version_is_kept_and_a_lockfile_replaces_a_range(tmp_path: Path) -> None:
    starter(tmp_path, "Soup")
    requirements = tmp_path / "requirements.txt"
    requirements.write_text("numpy>=1.26\nflask\n", encoding="utf-8")
    invoke(tmp_path, "build", "soup")
    numpy = _soup(tmp_path)["numpy"]["id"]
    invoke(tmp_path, "item", "update", numpy, "--data", '{"version": "1.26.4"}')

    code, answer, _ = invoke(tmp_path, "build", "soup")
    assert code == 0 and answer["updated"] == [] and _soup(tmp_path)["numpy"]["version"] == "1.26.4"
    assert not any(w.startswith("numpy") for w in answer["warnings"])
    out = _release(tmp_path, "--dependency-file", str(requirements))
    listed = [c["version"] for c in json.loads((out / "sbom.cdx.json").read_text())["components"] if c["name"] == "numpy"]
    assert listed == ["1.26.4"]

    (tmp_path / "uv.lock").write_text('version = 1\n[[package]]\nname = "flask"\nversion = "3.0.3"\n', encoding="utf-8")
    code, answer, _ = invoke(tmp_path, "build", "soup")
    assert code == 0, answer["errors"]
    assert _soup(tmp_path)["flask"]["version"] == "3.0.3"


# --- the released documents --------------------------------------------------------------------

@pytest.mark.dhf_links("SRS-093")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("omitted", [True, False])
def test_a_project_without_use_cases_has_complete_chains(tmp_path: Path, omitted: bool) -> None:
    starter(tmp_path, "NoUC")
    edit(tmp_path, "CRS-001", derives_from=[])
    next((tmp_path / "DHF" / "items").rglob("UC-001.yaml")).unlink()
    if omitted:
        config = tmp_path / "DHF" / "config" / "global.yaml"
        text = re.sub(r"(?m)^omit_doc_types:.*\n", "", config.read_text(encoding="utf-8"))
        config.write_text(text + "\nomit_doc_types: [UC]\n", encoding="utf-8")
    commit_base(tmp_path)

    report = next(_release(tmp_path).rglob("Requirements_Traceability_Report.json"))
    matrix = json.loads(report.read_text(encoding="utf-8"))

    assert matrix["columns"] == ["CRS", "SYS", "SRS", "SWDD"]
    [row] = matrix["rows"]
    assert row["is_complete"] and not row["is_orphan"]
    assert [row[c] for c in matrix["columns"]] == ["CRS-001", "SYS-001", "SRS-001", "SWDD-001"]


@pytest.mark.dhf_links("SRS-093")
@pytest.mark.dhf_testing("T2")
def test_an_item_the_top_does_not_reach_is_an_orphan(tmp_path: Path) -> None:
    starter(tmp_path, "Orphan")
    edit(tmp_path, "CRS-001", derives_from=[])
    commit_base(tmp_path)
    report = next(_release(tmp_path).rglob("Requirements_Traceability_Report.json"))
    matrix = json.loads(report.read_text(encoding="utf-8"))
    assert matrix["columns"][0] == "UC"
    assert "CRS" in {row["orphan_type"] for row in matrix["rows"]}


def _cr_specification(root: Path) -> str:
    text = next(_release(root).rglob("CR_Specification*.html")).read_text(encoding="utf-8")
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text.split("<body>")[1])).split())


@pytest.mark.dhf_links("SRS-094")
@pytest.mark.dhf_testing("T1", "T2")
def test_the_change_request_specification_prints_the_analysis(tmp_path: Path) -> None:
    starter(tmp_path, "Spec")
    rows = dimensions("SRS-001")
    rows[0]["reason"] = "the use | intent\nis the same"
    edit(tmp_path, "CR-001", impact_analysis={
        "assumptions": ["the pump delivers 1500 mL/h"], "created": [],
        "anchors": [{"id": "SRS-001", "evidence": "it states the maximum rate"}],
        "unchanged": [{"id": "SYS-001", "reason": "it names no limit"}], "dimensions": rows})
    commit_base(tmp_path)
    text = _cr_specification(tmp_path)
    for said in ("the pump delivers 1500 mL/h", "SRS-001: it states the maximum rate", "SYS-001: it names no limit",
                 "the use | intent is the same", *(r["reason"] for r in rows[1:])):
        assert said in text, said
    assert "No impact analysis is recorded" not in text and "pending" not in text

    edit(tmp_path, "CR-001", impact_analysis=None)
    shutil.rmtree(tmp_path / "out")
    assert "No impact analysis is recorded." in _cr_specification(tmp_path)


# --- the base a branch is compared with ----------------------------------------------------------

def _edited(root: Path, base: str = "main") -> None:
    starter(root, "Base")
    commit_base(root)
    if base != "main":
        git(root, "branch", "-m", "main", base)
    edit(root, "SYS-001", content="Rewritten with no CR.")


@pytest.mark.dhf_links("SRS-092")
@pytest.mark.dhf_testing("T1")
@pytest.mark.parametrize("base", ["main", "master"])
def test_without_a_remote_the_base_is_the_local_main(tmp_path: Path, base: str) -> None:
    _edited(tmp_path, base)
    code, answer, _ = invoke(tmp_path, "verify", "impact")
    assert code == 1 and answer["summary"] == f"Failed: The branch changes the DHF since {base} and names no CR."


@pytest.mark.dhf_links("SRS-092")
@pytest.mark.dhf_testing("T2")
def test_without_a_remote_the_design_review_is_printed(tmp_path: Path) -> None:
    from click.testing import CliRunner

    from medharness.cli import main

    _edited(tmp_path)
    done = CliRunner().invoke(main, ["--dhf", str(tmp_path / "DHF"), "build", "plan", "--cr", "CR-001", "--review", "--prompt"])
    assert done.exit_code == 0, done.output
    assert "SYS-001" in done.output


@pytest.mark.dhf_links("SRS-092")
@pytest.mark.dhf_testing("T3")
def test_a_remote_that_was_not_fetched_is_not_replaced_by_the_local_main(tmp_path: Path) -> None:
    _edited(tmp_path)
    git(tmp_path, "remote", "add", "origin", "https://example.invalid/x.git")
    code, answer, stderr = invoke(tmp_path, "verify", "impact")
    assert code == 1 and answer["errors"][0].startswith("diff: could not diff against origin/main")
    assert "git fetch origin main" in stderr


@pytest.mark.dhf_links("SRS-092")
@pytest.mark.dhf_testing("T4")
def test_outside_a_git_repository_the_fix_says_to_create_one(tmp_path: Path) -> None:
    starter(tmp_path, "NoGit")
    code, _, stderr = invoke(tmp_path, "verify", "impact")
    assert code == 1 and "git init -b main" in stderr and "git fetch" not in stderr


@pytest.mark.dhf_links("SRS-092")
@pytest.mark.dhf_testing("T5")
def test_an_uncommitted_merge_of_the_base_is_not_the_branch_s_change(tmp_path: Path) -> None:
    starter(tmp_path, "Merging")
    commit_base(tmp_path)
    edit(tmp_path, "SRS-001", content="The branch's own text.")
    git(tmp_path, "commit", "-aqm", "work")
    git(tmp_path, "checkout", "-q", "main")
    edit(tmp_path, "RISK-001", title="Changed by another CR")
    git(tmp_path, "commit", "-aqm", "CR-002: other work")
    git(tmp_path, "checkout", "-q", "feat")

    def judged() -> tuple[int, dict]:
        code, answer, _ = invoke(tmp_path, "verify", "impact", "--cr", "CR-001")
        return code, answer

    before = judged()
    git(tmp_path, "merge", "-q", "--no-commit", "--no-ff", "main")
    assert (tmp_path / ".git" / "MERGE_HEAD").is_file()
    during = judged()
    git(tmp_path, "commit", "-qm", "Merge main")

    assert during == judged() == before
    assert any("SRS-001" in e for e in during[1]["errors"]) and not any("RISK-001:" in e for e in during[1]["errors"])


# --- tests whose tags never reached JUnit --------------------------------------------------------

@pytest.mark.parametrize(("name", "hinted"), [("test_dose", True), ("test_dose @links:SRS-001", False)],
                         ids=["untagged", "tagged"])
def test_results_that_name_no_item_point_at_the_plugin(tmp_path: Path, name: str, hinted: bool) -> None:
    starter(tmp_path, "Tags")
    (tmp_path / "x.xml").write_text(f'<testsuite><testcase classname="t" name="{name}"/></testsuite>', encoding="utf-8")
    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--junit", str(tmp_path / "x.xml"))
    assert ("none of the 1 test(s) names an item it verifies" in " ".join(answer["errors"])) is hinted
    assert ("install medharness in the environment that runs pytest" in stderr) is hinted
    assert code == 1 or not hinted
