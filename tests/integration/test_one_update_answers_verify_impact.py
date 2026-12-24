"""`verify impact` says everything at once, with one update that answers it (#625)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from medharness.validation.case import invoke
from medharness.validation.project import commit_base, edit, item_path, starter

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A first change: one requirement, its code and its test, and a CR that records nothing."""
    root = tmp_path / "my product"
    root.mkdir()
    starter(root, "Once")
    for path in ("src/a.py", "tools/make_a.py"):
        (root / path).parent.mkdir()
        (root / path).write_text("a = 1\n", encoding="utf-8")
    edit(root, "MODULE-001", paths=["src/"])
    edit(root, "RCM-001", implements=["SYS-001", "SRS-001"])
    commit_base(root)
    edit(root, "SRS-001", content="The software shall alarm above 120.")
    for path in ("src/a.py", "tools/make_a.py"):
        (root / path).write_text("a = 2\n", encoding="utf-8")
    return root


def _check(root: Path):
    return invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")


def _command(stderr: str) -> str:
    return re.search(r"^medharness .*?^EOF$", stderr, re.S | re.M).group(0)


def _paste(root: Path, command: str) -> None:
    """Run what was printed in a shell, as a person would."""
    bin_dir = root.parent / "bin"
    bin_dir.mkdir(exist_ok=True)
    shim = bin_dir / "medharness"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m medharness "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "PYTHONPATH": str(ROOT)}
    done = subprocess.run(["sh", "-c", command], cwd=root.parent, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


@pytest.mark.dhf_links("SRS-095")
@pytest.mark.dhf_testing("T1")
def test_a_cr_that_records_nothing_is_told_everything_at_once(project: Path) -> None:
    code, answer, _ = _check(project)
    assert code == 1
    said = "\n".join(answer["errors"])
    for finding in ("does not list in affected_items", "SWDD-001: depends on SRS-001", "belongs to no module",
                    "has no `impact_analysis`", "its parent SYS-001", "RCM-001 controls SRS-001",
                    "RISK-001 is mitigated by RCM-001"):
        assert finding in said


@pytest.mark.dhf_links("SRS-095")
@pytest.mark.dhf_testing("T2")
def test_the_printed_update_once_completed_leaves_nothing_else_to_say(project: Path) -> None:
    _, _, stderr = _check(project)
    exemption = re.search(r"^unowned_paths: .*$", stderr, re.M).group(0)
    config = project / "DHF" / "config" / "global.yaml"
    config.write_text(config.read_text(encoding="utf-8") + f"\n{exemption}\n", encoding="utf-8")
    command = _command(stderr).replace('"verdict": "TODO"', '"verdict": "not_required"')
    _paste(project, command.replace("TODO", "the change was looked at here"))
    code, answer, _ = _check(project)
    assert (code, answer["errors"]) == (0, [])


@pytest.mark.dhf_links("SRS-095")
@pytest.mark.dhf_testing("T3")
def test_the_printed_update_pasted_unread_does_not_pass(project: Path) -> None:
    _paste(project, _command(_check(project)[2]))
    code, answer, _ = _check(project)
    assert code == 1 and any("'product' has verdict 'TODO'" in e for e in answer["errors"])

    # Verdicts alone are not enough either: every reason is still the reviewer's to write.
    path = item_path(project, "CR-001")
    path.write_text(path.read_text(encoding="utf-8").replace("verdict: TODO", "verdict: not_required"), encoding="utf-8")
    code, answer, _ = _check(project)
    said = "\n".join(answer["errors"])
    assert code == 1 and "unchanged SWDD-001 `reason` says nothing" in said and "anchor SRS-001 `evidence` says nothing" in said


@pytest.mark.dhf_links("SRS-095")
@pytest.mark.dhf_testing("T4")
def test_what_the_cr_already_records_is_kept(project: Path) -> None:
    _paste(project, _command(_check(project)[2]).replace('"verdict": "TODO"', '"verdict": "not_required"')
           .replace("TODO", "written by the reviewer"))
    edit(project, "UC-001", content="A changed use case.")
    _paste(project, _command(_check(project)[2]))
    cr = yaml.safe_load(item_path(project, "CR-001").read_text(encoding="utf-8"))
    assert cr["affected_items"] == ["SRS-001", "UC-001"]
    assert cr["affected_risk_items"] == ["RCM-001", "RISK-001"]
    reasons = {e["id"]: e["reason"] for e in cr["impact_analysis"]["unchanged"]}
    assert reasons["SYS-001"] == "written by the reviewer" and "TODO" in reasons.values()
    product = next(d for d in cr["impact_analysis"]["dimensions"] if d["dimension"] == "product")
    assert product == {"dimension": "product", "verdict": "required", "reason": "TODO", "items": ["UC-001"]}


def test_a_malformed_analysis_is_not_rewritten(project: Path) -> None:
    edit(project, "CR-001", impact_analysis={"assumptions": "none"})
    _, answer, stderr = _check(project)
    assert any("`impact_analysis.assumptions` must be a list" in e for e in answer["errors"])
    assert '"affected_items": ["SRS-001"]' in _command(stderr) and '"impact_analysis"' not in _command(stderr)


@pytest.mark.dhf_links("SRS-095")
@pytest.mark.dhf_testing("T5")
def test_a_file_beside_a_modules_files_is_sent_to_that_module_not_exempted(project: Path) -> None:
    edit(project, "MODULE-001", paths=["src/a.py"])
    (project / "src" / "new.py").write_text("n = 1\n", encoding="utf-8")
    _, answer, stderr = _check(project)
    assert any(e.startswith("src/new.py: changed, but it belongs to no module") for e in answer["errors"]), "it still fails"
    assert "MODULE-001 owns other files in its folder" in stderr
    exemption = re.search(r"^unowned_paths: .*$", stderr, re.M).group(0)
    assert "tools/make_a.py" in exemption and "src/new.py" not in exemption

    (project / "src" / "b.py").write_text("b = 1\n", encoding="utf-8")
    item_path(project, "MODULE-001").with_name("MODULE-002.yaml").write_text(
        item_path(project, "MODULE-001").read_text(encoding="utf-8"), encoding="utf-8")
    edit(project, "MODULE-002", id="MODULE-002", paths=["src/b.py"])
    assert "MODULE-001, MODULE-002 own other files in its folder" in _check(project)[2]
