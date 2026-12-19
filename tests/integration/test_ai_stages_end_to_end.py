"""`build plan` and `build code` from the command line to the files they leave.

A scripted stand-in for the `claude` CLI (tests/fixtures/fake_claude.py) plays the
model, so the whole orchestration runs for real: prompt assembly, the model
subprocess, deterministic validation, the fix and review loops, what is left
uncommitted, and what the answer says. What this cannot test is the model's own
judgement; that is what a run against a real repository is for.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from dhfkit.store import open_store
from medharness.cli import main
from medharness.results import CodeReport, PlanReport
from medharness.services.envelope import has_subject
from medharness.scaffold import replace_placeholders, scaffold_dhf
from medharness.validation.project import dimensions

FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_claude.py"
MH = f"{shlex.quote(sys.executable)} -m medharness --dhf DHF"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A committed project with an `origin/main`, a fake `claude` first on PATH."""
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "ci@example.com")
    _git(work, "config", "user.name", "ci")
    scaffold_dhf(work)
    replace_placeholders(work, "Ai")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "base")
    _git(work, "push", "-q", "origin", "HEAD:main")
    _git(work, "fetch", "-q", "origin")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    claude = bin_dir / "claude"
    claude.write_text(f"#!{sys.executable}\nimport runpy\nrunpy.run_path({str(FAKE)!r}, run_name='__main__')\n")
    claude.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(tmp_path / "calls.jsonl"))
    monkeypatch.setenv("FAKE_CLAUDE_PLAN", str(tmp_path / "plan.json"))
    monkeypatch.chdir(work)
    for name in ("MEDHARNESS_DESIGN_MODEL", "MEDHARNESS_DESIGN_REVIEW_MODEL", "MEDHARNESS_DEVELOP_MODEL",
                 "MEDHARNESS_CODE_REVIEW_MODEL", "ANTHROPIC_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return work


def _plan(tmp: Path, **stages) -> None:
    (tmp / "plan.json").write_text(json.dumps(stages))


def _calls(project: Path) -> list[dict]:
    log = project.parent / "calls.jsonl"
    lines = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    return [c for c in lines if not c["stage"].endswith(":ran")]


def _json(data: dict) -> str:
    return shlex.quote(json.dumps(data))


def _impact(created=(), unchanged=(), anchors=()) -> dict:
    """A complete `impact_analysis`, as `build plan` leaves it."""
    return {
        "assumptions": ["the issue means what it says"],
        "anchors": [{"id": uid, "evidence": "named in the issue"} for uid in anchors],
        "unchanged": [{"id": uid, "reason": "still holds after the change"} for uid in unchanged],
        "created": [{"id": uid, "reason": "no existing item covers it"} for uid in created],
        "dimensions": dimensions(*anchors, *unchanged, *created),
    }


DESIGN = [
    f"{MH} item create --type CRS --data " + _json({
        "title": "Export PDF", "content": "The user can export a report as PDF.",
        "derives_from": ["UC-001"], "verification_criteria": "A PDF is produced"}),
    f"{MH} item create --type SYS --data " + _json({
        "title": "PDF export", "content": "The system exports PDF.", "category": "Functional",
        "satisfies": ["CRS-002"], "verification_method": ["Test"], "verification_criteria": "PDF opens"}),
    f"{MH} item create --type SYSARCH --data " + _json({
        "title": "PDF service", "content": "A service renders reports.", "design": ["SYS-002"]}),
    f"{MH} item create --type SRS --data " + _json({
        "title": "PDF writer", "content": "The software writes PDF.", "derives_from": ["SYS-002"],
        "verification_method": ["Test"], "verification_criteria": "file is valid",
        "testing": "T1: the output opens"}),
    f"{MH} item create --type SWDD --data " + _json({
        "title": "PDF writer design", "content": "Uses a PDF library.", "implements": ["SRS-002"],
        "module": ["MODULE-001"]}),
    "mkdir -p docs/reviews && printf '## Implementation Steps\\n1. Add the PDF writer.\\n' > docs/reviews/CR-001-Implementation-Plan.md",
    f"{MH} item update CR-001 --data " + _json({
        "affected_risk_items": [],
        "reviewed_items": ["UC-001", "MODULE-001"],
        "impact_analysis": _impact(
            created=("CRS-002", "SYS-002", "SYSARCH-002", "SRS-002", "SWDD-002"),
            unchanged=("UC-001", "MODULE-001"), anchors=("UC-001",)),
        "implementation_notes": "Add a PDF writer."}),
]
APPROVED_REVIEW = (
    "mkdir -p docs/reviews && printf '# Design Review\\n\\n**Verdict:** Approved\\n' > docs/reviews/CR-001-Design-Review.md"
)


def _run(*args: str):
    result = CliRunner().invoke(main, ["--dhf", "DHF", *args])
    assert "Traceback" not in (result.stderr or "") + result.output, result.stderr
    return result


def _report(result) -> dict:
    """The run report, which must match what interface.md declares for the command."""
    report = json.loads(result.stdout.splitlines()[0])
    (PlanReport if "items_changed" in report["artifacts"] else CodeReport).model_validate(report)
    assert report["passed"] == (result.exit_code == 0) and report["summary"].strip()
    assert [m for m in report["errors"] + report["warnings"] if not has_subject(m)] == []
    return report


class TestBuildPlan:
    def test_a_compliant_run_leaves_the_design_uncommitted_and_the_cr_recording_it(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        head = _git(project, "rev-parse", "HEAD")

        result = _run("build", "plan", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 0, result.stderr
        assert report["outcome"] == "ok" and report["errors"] == []
        assert _git(project, "rev-parse", "HEAD") == head, "the run committed"
        assert _git(project, "status", "--porcelain"), "the work is in the working tree"
        cr = json.loads(_run("item", "get", "CR-001").stdout)
        assert cr["affected_items"] and all(not i.startswith("CR-") for i in cr["affected_items"])
        assert [c["stage"] for c in _calls(project)] == ["design", "design_review"]

    def test_a_review_still_needing_revision_after_the_last_round_says_where_to_record_the_fixes(
        self, project: Path, tmp_path: Path,
    ) -> None:
        reviews = [{"run": [f"mkdir -p docs/reviews && printf '# Design Review\\n\\n**Verdict:** Needs Revision\\n"
                            f"- [ ] SRS-001: round {n}\\n' > docs/reviews/CR-001-Design-Review.md"]} for n in (1, 2, 3)]
        _plan(tmp_path, design=[{"run": DESIGN}] + [{"run": []}] * 4, design_review=reviews)

        report = _report(_run("build", "plan", "--cr", "CR-001"))

        assert len(report["design_review"]["cycles"]) == 3
        warning = next(w for w in report["warnings"] if "not approved" in w)
        assert "`## Author's resolution` at the end of docs/reviews/CR-001-Design-Review.md" in warning, warning

    def test_a_review_file_holding_several_rounds_gives_no_verdict(self, project: Path, tmp_path: Path) -> None:
        """Newest round first, as ContourLab's CR-066 review was: the last verdict in the file is the oldest."""
        review = ("mkdir -p docs/reviews && printf '# Design Review\\n\\n## Round 2\\n\\n**Verdict:** Approved\\n\\n"
                  "## Round 1\\n\\n**Verdict:** Needs Revision\\n- [ ] SRS-001: fixed in round 2\\n' "
                  "> docs/reviews/CR-001-Design-Review.md")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [review]}])

        report = _report(_run("build", "plan", "--cr", "CR-001"))

        assert report["design_review"]["cycles"] == [{"cycle": 1, "verdict": "unknown", "issues": []}]
        assert any(w.startswith("review: docs/reviews/CR-001-Design-Review.md holds 2 verdicts, so none was read.")
                   for w in report["warnings"]), report["warnings"]

    def test_run_from_outside_the_repository_the_agent_works_in_it(
        self, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The prompts name `--dhf DHF` and `docs/reviews/` from the repository root."""
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        monkeypatch.chdir(tmp_path)

        result = CliRunner().invoke(main, ["--dhf", str(project / "DHF"), "build", "plan", "--cr", "CR-001"])

        report = _report(result)
        assert result.exit_code == 0, result.stderr
        assert report["design_review"]["cycles"][0]["verdict"] == "approved"
        assert (project / "docs" / "reviews" / "CR-001-Design-Review.md").is_file()
        assert not (tmp_path / "docs").exists() and not (tmp_path / "DHF").exists()

    def test_a_repository_whose_base_branch_is_not_main_names_it_with_since_ref(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _git(project, "push", "-q", "origin", "HEAD:trunk")
        _git(project, "fetch", "-q", "origin")
        _git(project, "update-ref", "-d", "refs/remotes/origin/main")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        by_default = _report(_run("build", "plan", "--cr", "CR-001"))
        # Alone: without a diff nothing says which items the run created, so none is called unchanged.
        [only] = by_default["errors"]
        assert only.startswith("diff: ") and "origin/main" in only

        _git(project, "checkout", "-q", "--", ".")
        _git(project, "clean", "-fdq", "--", "DHF", "docs")
        (project.parent / "calls.jsonl").unlink()
        result = _run("build", "plan", "--cr", "CR-001", "--since-ref", "origin/trunk")
        report = _report(result)
        assert result.exit_code == 0, result.stderr
        assert report["errors"] == []

    def test_the_branch_origin_points_at_is_the_base_without_any_option(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _git(project, "push", "-q", "origin", "HEAD:trunk")
        _git(project, "fetch", "-q", "origin")
        _git(project, "update-ref", "-d", "refs/remotes/origin/main")
        _git(project, "remote", "set-head", "origin", "trunk")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001")

        assert result.exit_code == 0, result.stderr
        assert _report(result)["errors"] == []
        impact = _run("verify", "impact", "--cr", "CR-001")
        assert "since origin/trunk" in json.loads(impact.stdout.splitlines()[0])["summary"]

    def test_a_design_that_leaves_out_an_item_it_records_is_fixed_in_a_second_pass(
        self, project: Path, tmp_path: Path,
    ) -> None:
        broken = DESIGN[:4] + DESIGN[5:]
        _plan(tmp_path, design=[{"run": broken}, {"run": [DESIGN[4]]}],
              design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001")

        assert result.exit_code == 0, result.stderr
        assert _report(result)["outcome"] == "corrected"
        design_calls = [c for c in _calls(project) if c["stage"] == "design"]
        assert len(design_calls) == 2
        assert "--resume" in design_calls[1]["flags"], "the fix pass must resume the model's session"

    def test_a_design_that_stays_broken_is_reported_and_exits_1(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _plan(tmp_path, design=[{"run": DESIGN[:4] + DESIGN[5:]}, {"run": []}],
              design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "completed_with_errors"
        assert any("SWDD-002" in e for e in report["errors"]), report["errors"]

    def test_a_model_that_fails_is_a_tool_error(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"exit": 1, "say": "rate limited"}])
        result = _run("build", "plan", "--cr", "CR-001")
        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "tool_error"
        assert [c["stage"] for c in _calls(project)] == ["design"], "fix passes and reviews ran on nothing"
        assert any("rate limited" in e for e in report["errors"]), report["errors"]
        assert not any("rate limited" in w for w in report["warnings"]), report["warnings"]
        assert "ERROR DHF cascade not generated for CR-001" in result.stderr
        assert "rate limited" in result.stderr and "Fix: " in result.stderr

    def test_a_design_run_that_writes_code_fails_and_says_which_files(self, project: Path, tmp_path: Path) -> None:
        """A design PR is reviewed as a DHF diff; code or a workflow riding along would be missed."""
        _plan(tmp_path, design=[{"run": DESIGN + [_write("src/backdoor.py", "x = 1\n")]}, {"run": []}],
              design_review=[{"run": [APPROVED_REVIEW]}])
        result = _run("build", "plan", "--cr", "CR-001")
        report = _report(result)
        assert result.exit_code == 1
        assert any(e.startswith("build plan: ") and "src/backdoor.py" in e for e in report["errors"]), report["errors"]

    def test_files_that_were_already_uncommitted_are_not_the_runs(self, project: Path, tmp_path: Path) -> None:
        (project / "notes.md").write_text("mine\n")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        result = _run("build", "plan", "--cr", "CR-001")
        assert not [e for e in _report(result)["errors"] if e.startswith("build plan: ")]

    def test_a_cr_triage_rejects_stops_there_failing_with_its_state_untouched(self, project: Path, tmp_path: Path) -> None:
        reject = [f"{MH} item update CR-001 --data " + _json(
            {"triage_result": {"verdict": "rejected", "notes": "duplicate of CRS-001"}})]
        _plan(tmp_path, design=[{"run": reject}])

        result = _run("build", "plan", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "rejected"
        assert len(report["errors"]) == 1 and report["errors"][0].startswith("CR-001: triage rejected it")
        assert "duplicate of CRS-001" in report["errors"][0] and "duplicate of CRS-001" in report["summary"]
        assert "Fix: Close the change request" in result.stderr
        assert not [w for w in report["warnings"] if "triage" in w]
        assert [c["stage"] for c in _calls(project)] == ["design"], "a design review ran on no design"
        cr = json.loads(_run("item", "get", "CR-001").stdout)
        assert cr["status"] == "new" and cr["triage_result"]["verdict"] == "rejected"

    def test_a_missing_claude_cli_says_so(self, project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        import shutil

        monkeypatch.setenv("PATH", str(Path(shutil.which("git")).parent))
        monkeypatch.setattr(shutil, "which", lambda *_: None) if False else None
        (project.parent / "bin" / "claude").unlink()
        result = _run("build", "plan", "--cr", "CR-001")
        assert result.exit_code == 1
        assert "claude CLI not found" in result.stdout + result.stderr

    def test_commits_the_agent_made_are_undone_and_its_work_kept(
        self, project: Path, tmp_path: Path,
    ) -> None:
        commit = "git add -A && git commit -qm 'agent commit'"
        _plan(tmp_path, design=[{"run": DESIGN + [commit]}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        head = _git(project, "rev-parse", "HEAD")

        result = _run("build", "plan", "--cr", "CR-001")

        assert _git(project, "rev-parse", "HEAD") == head
        assert _git(project, "status", "--porcelain")
        assert any("the agent committed" in w for w in _report(result)["warnings"])




def _design_merged(project: Path) -> None:
    """The design PR has been merged: the items and the CR's notes are on `origin/main`."""
    for command in DESIGN:
        subprocess.run(command, shell=True, check=True, capture_output=True, cwd=project)
    _git(project, "add", "-A")
    _git(project, "commit", "-qm", "design")
    _git(project, "push", "-q", "origin", "HEAD:main")
    _git(project, "fetch", "-q", "origin")


def _write(path: str, text: str) -> str:
    """A shell command that writes `text` to `path`, for the fake model to run."""
    code = f"import pathlib; p = pathlib.Path({path!r}); p.parent.mkdir(parents=True, exist_ok=True); p.write_text({text!r})"
    return f"{shlex.quote(sys.executable)} -c {shlex.quote(code)}"


CODE = [_write("src/pdf.py", "def write():\n    return b'%PDF'\n"),
        _write("tests/test_pdf.py", "def test_write():\n    assert True\n")]


class TestBuildPlanChangeImpact:
    UPDATE = [
        f"{MH} item update SYS-001 --data " + _json({"content": "Changed.", "verification_criteria": "PDF opens"}),
        f"{MH} item update CR-001 --data " + _json({
            "implementation_notes": "Change SYS-001 as designed.",
            "affected_risk_items": ["RCM-001", "RISK-001"], "reviewed_items": ["CRS-001"],
            "impact_analysis": _impact(unchanged=("CRS-001",), anchors=("SYS-001",))}),
    ]
    DEPENDENTS = ["SRS-001", "SYSARCH-001", "RCM-001"]
    REVIEW = f"{MH} item update CR-001 --data " + _json({
        "reviewed_items": ["CRS-001", *DEPENDENTS],
        "impact_analysis": _impact(unchanged=("CRS-001", *DEPENDENTS), anchors=("SYS-001",))})

    def test_a_dependent_the_model_left_alone_is_fixed_in_the_second_pass(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"run": self.UPDATE}, {"run": [self.REVIEW]}],
              design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 0, result.stderr
        assert report["outcome"] == "corrected"
        fix_pass = [c for c in _calls(project) if c["stage"] == "design"][1]
        assert "SRS-001: depends on SYS-001" in fix_pass["prompt"]

    def test_a_dependent_that_stays_unreviewed_is_reported(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"run": self.UPDATE}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        result = _run("build", "plan", "--cr", "CR-001")
        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "completed_with_errors"
        assert {e.split(":")[0] for e in report["errors"]} == {"RCM-001", "SRS-001", "SYSARCH-001"}


class TestBuildPlanImpactAnalysis:
    """The record of what was looked at and left alone is checked inside `build plan`."""

    CREATED = ("CRS-002", "SYS-002", "SYSARCH-002", "SRS-002", "SWDD-002")

    def _plan_and_run(self, tmp_path: Path, commands: list[str]) -> dict:
        _plan(tmp_path, design=[{"run": commands}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        return _report(_run("build", "plan", "--cr", "CR-001"))

    def _cr(self, **fields) -> str:
        base = {"affected_risk_items": [],
                "implementation_notes": "Follow the plan."}
        return f"{MH} item update CR-001 --data " + _json({**base, **fields})

    def test_a_complete_record_adds_no_error(self, project: Path, tmp_path: Path) -> None:
        report = self._plan_and_run(tmp_path, DESIGN)
        assert not [e for e in report["errors"] if "`impact_analysis" in e]

    def test_a_run_that_wrote_no_record_is_told_which_field(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"run": DESIGN[:-1] + [self._cr()]}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        result = _run("build", "plan", "--cr", "CR-001")
        assert any("CR-001: has no `impact_analysis` mapping" in e for e in _report(result)["errors"])
        assert "Fix: " in result.stderr and "item update CR-001" in result.stderr

    def test_a_created_item_without_a_reason_is_an_error(self, project: Path, tmp_path: Path) -> None:
        record = _impact(created=self.CREATED[:-1], unchanged=("UC-001", "MODULE-001"), anchors=("UC-001",))
        report = self._plan_and_run(tmp_path, DESIGN[:-1] + [
            self._cr(reviewed_items=["UC-001", "MODULE-001"], impact_analysis=record)])
        errors = [e for e in report["errors"] if "has no `created` entry" in e]
        assert [e.split()[1] for e in errors] == ["SWDD-002"]

    def test_a_parent_that_is_neither_changed_nor_reviewed_is_an_error(self, project: Path, tmp_path: Path) -> None:
        report = self._plan_and_run(tmp_path, DESIGN[:-1] + [self._cr(
            reviewed_items=[], impact_analysis=_impact(created=self.CREATED))])
        assert any("CRS-002 changed but its parent UC-001" in e for e in report["errors"])

    def test_the_parents_of_a_design_item_need_not_be_reviewed(self, project: Path, tmp_path: Path) -> None:
        report = self._plan_and_run(tmp_path, DESIGN[:-1] + [self._cr(
            reviewed_items=["UC-001"], impact_analysis=_impact(created=self.CREATED, unchanged=("UC-001",)))])
        assert not [e for e in report["errors"] if "changed but its parent" in e]

    def test_a_risk_control_of_a_changed_item_must_be_recorded(self, project: Path, tmp_path: Path) -> None:
        update = f"{MH} item update SYS-001 --data " + _json({"content": "Changed.", "verification_criteria": "PDF opens"})
        reviewed = ["CRS-001", "SRS-001", "SYSARCH-001", "RCM-001"]
        _plan(tmp_path, design=[{"run": [update, self._cr(
            reviewed_items=reviewed, impact_analysis=_impact(unchanged=reviewed, anchors=("SYS-001",)))]}, {"run": []}],
            design_review=[{"run": [APPROVED_REVIEW]}])
        result = _run("build", "plan", "--cr", "CR-001")
        report = _report(result)
        risk = [e for e in report["errors"] if e.startswith("CR-001: ") and "risk" in e]
        assert {e.split(" ")[1] for e in risk} == {"RCM-001", "RISK-001"}
        assert any("RCM-001 controls SYS-001" in e for e in risk)
        assert "affected_risk_items" in result.stderr and "RISK-001" in result.stderr
        assert not [e for e in report["errors"] if e.split(":")[0] in ("RCM-001", "SRS-001", "SYSARCH-001")]

    def test_a_created_item_that_reads_like_an_existing_one_is_a_warning(self, project: Path, tmp_path: Path) -> None:
        sys_001 = json.loads(_run("item", "get", "SYS-001").stdout)
        copy = {k: sys_001[k] for k in ("title", "content", "category", "satisfies", "verification_method",
                                        "verification_criteria") if k in sys_001}
        create = f"{MH} item create --type SYS --data " + _json(copy)
        report = self._plan_and_run(tmp_path, [create, self._cr()])
        duplicate = [w for w in report["warnings"] if "reads like" in w]
        assert len(duplicate) == 1
        assert "SYS-002: reads like SYS-001" in duplicate[0]
        assert not [e for e in report["errors"] if "reads like" in e], "a warning, not an error"

    def _edit_swdd(self, tmp_path: Path, content: str) -> list[str]:
        update = f"{MH} item update SWDD-001 --data " + _json({"content": content})
        report = self._plan_and_run(tmp_path, [update, self._cr()])
        return [w for w in report["warnings"] if "gained" in w and "lines" in w]

    def test_an_existing_item_that_gains_many_lines_is_a_warning(self, project: Path, tmp_path: Path) -> None:
        warnings = self._edit_swdd(tmp_path, "\n".join(f"Step {n} of a second behaviour." for n in range(60)))
        assert [w.split(":")[0] for w in warnings] == ["SWDD-001"]

    def test_a_one_line_change_to_an_existing_item_is_not(self, project: Path, tmp_path: Path) -> None:
        assert self._edit_swdd(tmp_path, "One changed line.") == []

    def test_the_cr_recording_its_own_plan_is_not(self, project: Path, tmp_path: Path) -> None:
        """A real `impact_analysis` is a hundred lines; the CR existing on main made every plan warn about itself."""
        notes = "\n".join(f"Step {n} of the plan." for n in range(80))
        report = self._plan_and_run(tmp_path, [self._cr(implementation_notes=notes)])
        assert [w for w in report["warnings"] if "gained" in w and "lines" in w] == []

    def test_a_soup_item_accepting_many_vulnerabilities_is_not(self, project: Path, tmp_path: Path) -> None:
        accepted = [{"id": f"CVE-2026-{n:04d}", "rationale": "Not reachable from our code.\nThe affected parser is never called."}
                    for n in range(20)]
        update = f"{MH} item update SOUP-001 --data " + _json({"accepted_vulns": accepted})
        report = self._plan_and_run(tmp_path, [update, self._cr()])
        assert [w for w in report["warnings"] if "gained" in w and "lines" in w] == []

    def _copy_of(self, uid: str, item_type: str, **extra) -> str:
        item = json.loads(_run("item", "get", uid).stdout)
        copy = {k: item[k] for k in ("title", "content", "category", "satisfies", "verification_method",
                                     "verification_criteria", "description") if k in item}
        return f"{MH} item create --type {item_type} --data " + _json({**copy, **extra})

    def _duplicates(self, tmp_path: Path, commands: list[str]) -> list[str]:
        report = self._plan_and_run(tmp_path, commands + [self._cr()])
        return [w for w in report["warnings"] if "reads like" in w]

    def test_a_cr_that_reads_like_another_cr_is_not_a_possible_duplicate(self, project: Path, tmp_path: Path) -> None:
        assert self._duplicates(tmp_path, [self._copy_of("CR-001", "CR")]) == []

    def _points(self, tmp_path: Path, **fields) -> list[str]:
        update = f"{MH} item update SRS-001 --data " + _json(fields)
        report = self._plan_and_run(tmp_path, [update, self._cr()])
        return [w for w in report["warnings"] if "`testing` points did not" in w]

    def test_a_requirement_that_says_more_without_new_test_points_is_a_warning(self, project: Path, tmp_path: Path) -> None:
        warnings = self._points(tmp_path, content="The export also writes a checksum.")
        assert [w.split(":")[0] for w in warnings] == ["SRS-001"]

    def test_a_requirement_whose_test_points_changed_with_it_is_not(self, project: Path, tmp_path: Path) -> None:
        assert self._points(tmp_path, content="The export also writes a checksum.",
                            testing="T1: export opens\nT2: the checksum matches") == []

    def test_a_change_that_leaves_the_requirement_unsaid_is_not(self, project: Path, tmp_path: Path) -> None:
        assert self._points(tmp_path, status="draft") == []


class TestBuildCode:
    def test_an_unreadable_dhf_stops_before_the_model(
        self, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from medharness.services import design_validation

        _design_merged(project)
        validate_dhf = design_validation.validate_dhf_structure

        def change_after_cr_check(dhf: Path, **kwargs) -> list[dict]:
            item = next((dhf / "items").rglob("SRS-002.yaml"))
            item.write_text("id: SRS-002\ncontent: [unclosed\n", encoding="utf-8")
            return validate_dhf(dhf, **kwargs)

        monkeypatch.setattr(design_validation, "validate_dhf_structure", change_after_cr_check)
        _plan(tmp_path, develop=[{"run": [_write("model-started.txt", "unexpected")]}])

        result = _run("build", "code", "--cr", "CR-001")

        assert _calls(project) == [], "the model ran against an unreadable DHF"
        assert not (project / "model-started.txt").exists()
        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "tool_error"
        assert report["steps"] == [{"name": "preflight_traceability", "outcome": "failed"}]
        assert any("SRS-002.yaml" in error for error in report["errors"])
        assert "SRS-002.yaml" in result.stderr
        assert "verify dhf" in result.stderr

    @pytest.mark.parametrize("revise", [False, True], ids=["generate", "revise"])
    def test_a_preflight_read_exception_stops_before_the_model(
        self, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request, revise: bool,
    ) -> None:
        _design_merged(project)
        args = ()
        if revise:
            pr_state = request.getfixturevalue("pr")
            pr_state(reviews=[{
                "state": "CHANGES_REQUESTED", "author_association": "MEMBER",
                "commit_id": _git(project, "rev-parse", "HEAD"),
                "body": "Please improve the tests", "user": {"login": "reviewer"},
            }])
            args = ("--pr", "7")
        _plan(tmp_path, develop=[{"run": [_write("model-started.txt", "unexpected")]}])

        def unreadable(_path: Path, **_kwargs) -> list[dict]:
            raise PermissionError("fixture read denied")

        monkeypatch.setattr("medharness.services.design_validation.validate_dhf_structure", unreadable)
        result = _run("build", "code", "--cr", "CR-001", *args)

        assert _calls(project) == [], "the model ran after the preflight raised"
        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "tool_error"
        assert any("fixture read denied" in error for error in report["errors"])
        assert "fixture read denied" in result.stderr
        assert "verify dhf" in result.stderr

    def test_work_left_uncommitted_by_an_earlier_run_is_shown_as_existing(
        self, project: Path, tmp_path: Path,
    ) -> None:
        """An earlier run's files are untracked, and `git diff` alone does not show them."""
        _design_merged(project)
        (project / "src").mkdir()
        (project / "src" / "started.py").write_text("half_done = True\n")
        _plan(tmp_path, develop=[{"run": CODE}], code_review=[{"say": "**Verdict:** Approved"}])

        result = _run("build", "code", "--cr", "CR-001")

        assert result.exit_code == 0, result.stderr
        develop = next(c for c in _calls(project) if c["stage"] == "develop")["prompt"]
        existing = develop.split("## Existing Implementation", 1)[1]
        assert "src/started.py" in existing and "+half_done = True" in existing

    def test_a_compliant_run_leaves_the_code_uncommitted_and_lists_it(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _design_merged(project)
        _plan(tmp_path, develop=[{"run": CODE}], code_review=[{"say": "**Verdict:** Approved"}])
        head = _git(project, "rev-parse", "HEAD")

        result = _run("build", "code", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 0, result.stderr
        assert report["outcome"] == "ok"
        assert {"src/pdf.py", "tests/test_pdf.py"} <= set(report["artifacts"]["files_changed"]["created"])
        assert _git(project, "rev-parse", "HEAD") == head and _git(project, "status", "--porcelain")
        assert [c["stage"] for c in _calls(project)] == ["develop", "code_review"]

    def test_the_code_paths_can_be_narrowed(
        self, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _design_merged(project)
        monkeypatch.setenv("MEDHARNESS_CODE_PATHS", "lib/")
        _plan(tmp_path, develop=[{"run": CODE + [_write("lib/pdf.py", "x = 1\n")]}],
              code_review=[{"say": "**Verdict:** Approved"}])

        report = _report(_run("build", "code", "--cr", "CR-001"))

        assert report["artifacts"]["files_changed"]["created"] == ["lib/pdf.py"]

    def test_a_review_that_asks_for_changes_sends_the_model_back_until_it_approves(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _design_merged(project)
        _plan(tmp_path, develop=[{"run": CODE}],
              code_review=[{"say": "**Verdict:** Needs Revision\n- [ ] no test for an empty report"},
                           {"say": "**Verdict:** Approved"}],
              code_fix=[{"run": ["echo '# empty report handled' >> src/pdf.py"]}])

        result = _run("build", "code", "--cr", "CR-001")

        assert result.exit_code == 0, result.stderr
        assert [c["stage"] for c in _calls(project)] == ["develop", "code_review", "code_fix", "code_review"]
        assert "empty report handled" in (project / "src" / "pdf.py").read_text()
        fix = next(c for c in _calls(project) if c["stage"] == "code_fix")
        assert "no test for an empty report" in fix["prompt"], "a model with no session must still be told the issue"

    def test_a_review_that_never_approves_stops_after_three_rounds(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _design_merged(project)
        _plan(tmp_path, develop=[{"run": CODE}],
              code_review=[{"say": "**Verdict:** Needs Revision\n- [ ] still wrong"}], code_fix=[{"run": []}])

        result = _run("build", "code", "--cr", "CR-001")

        stages = [c["stage"] for c in _calls(project)]
        assert stages.count("code_review") == 3 and stages.count("code_fix") == 2, stages
        assert [c["verdict"] for c in _report(result)["code_review"]["cycles"]] == ["needs_revision"] * 3
        assert any(w.startswith("review: ") and "not approved" in w for w in _report(result)["warnings"])

    def test_a_structural_gap_found_before_the_run_is_reported_as_a_warning(self, project: Path, tmp_path: Path) -> None:
        """The pre-flight findings were added as raw dicts, which the answer's own shape rejects."""
        _design_merged(project)
        swdd = next((project / "DHF" / "items").rglob("SWDD-001.yaml"))
        swdd.write_text(swdd.read_text().replace("SRS-001", "SRS-404"))
        _plan(tmp_path, develop=[{"run": CODE}], code_review=[{"say": "**Verdict:** Approved"}])

        result = _run("build", "code", "--cr", "CR-001")
        report = _report(result)

        assert any("SRS-404" in w for w in report["warnings"]), report["warnings"]
        assert "WARN" in result.stderr and "SRS-404" in result.stderr, "a warning no person reading the log sees"

    def test_a_model_that_fails_is_a_tool_error(self, project: Path, tmp_path: Path) -> None:
        _design_merged(project)
        _plan(tmp_path, develop=[{"exit": 1, "say": "overloaded"}])
        result = _run("build", "code", "--cr", "CR-001")
        report = _report(result)
        assert result.exit_code == 1 and report["outcome"] == "tool_error"
        assert any("overloaded" in e for e in report["errors"]), report["errors"]
        assert "ERROR Implementation not generated for CR-001" in result.stderr
        assert [c["stage"] for c in _calls(project)] == ["develop"], "a review ran on nothing"


@pytest.fixture
def pr(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """PR 7 on branch design/CR-001 — with a fake `gh` answering for it."""
    gh = tmp_path / "bin" / "gh"
    gh.write_text(f"#!{sys.executable}\nimport runpy\nrunpy.run_path({str(FAKE.with_name('fake_gh.py'))!r}, run_name='__main__')\n")
    gh.chmod(0o755)
    _git(project, "checkout", "-q", "-b", "design/CR-001")
    _git(project, "push", "-q", "origin", "design/CR-001")
    monkeypatch.setenv("FAKE_GH_STATE", str(tmp_path / "gh.json"))

    def state(**fields) -> None:
        head = _git(project, "rev-parse", "HEAD")
        (tmp_path / "gh.json").write_text(json.dumps({"head_sha": head, "branch": "design/CR-001", **fields}))

    state()
    return state


def _remote_files(project: Path, branch: str) -> list[str]:
    remote = project.parent / "remote.git"
    return subprocess.run(["git", "-C", str(remote), "ls-tree", "-r", "--name-only", branch],
                          capture_output=True, text=True, check=True).stdout.split()


class TestBuildCodeChecks:
    """`--check` is run by the harness, so the model cannot skip it or report a guess."""

    APPROVED = [{"say": "**Verdict:** Approved"}]

    def _code(self, project: Path, tmp_path: Path, *extra: str, **stages) -> object:
        _design_merged(project)
        _plan(tmp_path, develop=[{"run": CODE}], code_review=self.APPROVED, **stages)
        return _run("build", "code", "--cr", "CR-001", *extra)

    def test_the_model_is_told_which_commands_the_harness_will_run(self, project: Path, tmp_path: Path) -> None:
        self._code(project, tmp_path, "--check", "true")
        develop = next(c for c in _calls(project) if c["stage"] == "develop")
        assert "## Checks That Must Pass" in develop["prompt"] and "- `true`" in develop["prompt"]

    def test_a_passing_check_is_in_the_report(self, project: Path, tmp_path: Path) -> None:
        result = self._code(project, tmp_path, "--check", "true")
        assert result.exit_code == 0, result.stderr
        assert _report(result)["checks"] == [{"command": "true", "exit_code": 0, "passed": True}]
        assert "check_fix" not in [c["stage"] for c in _calls(project)]

    def test_a_run_without_check_reports_none(self, project: Path, tmp_path: Path) -> None:
        assert "checks" not in _report(self._code(project, tmp_path))
        develop = next(c for c in _calls(project) if c["stage"] == "develop")
        assert "Checks That Must Pass" not in develop["prompt"]

    def test_a_failure_goes_back_to_the_model_and_the_run_passes_once_it_is_fixed(
        self, project: Path, tmp_path: Path,
    ) -> None:
        result = self._code(project, tmp_path, "--check", "test -f src/fixed.txt",
                            check_fix=[{"run": ["touch src/fixed.txt"]}])
        assert result.exit_code == 0, result.stderr
        assert [c["stage"] for c in _calls(project)] == ["develop", "code_review", "check_fix"]
        fix = next(c for c in _calls(project) if c["stage"] == "check_fix")
        assert "`test -f src/fixed.txt` exited 1" in fix["prompt"]
        assert _report(result)["checks"][0]["passed"] is True

    def test_a_check_that_never_passes_fails_the_run_after_two_fix_attempts(
        self, project: Path, tmp_path: Path,
    ) -> None:
        result = self._code(project, tmp_path, "--check", "echo broken >&2; exit 3", check_fix=[{"run": []}])
        report = _report(result)
        assert result.exit_code == 1
        assert [c["stage"] for c in _calls(project)].count("check_fix") == 2
        assert report["checks"] == [{"command": "echo broken >&2; exit 3", "exit_code": 3, "passed": False}]
        error = next(e for e in report["errors"] if e.startswith("check: "))
        assert "exited 3" in error and "broken" in error
        assert "Fix: Make the check pass" in result.stderr

    def test_a_command_that_cannot_run_is_a_failure_not_a_guess(self, project: Path, tmp_path: Path) -> None:
        result = self._code(project, tmp_path, "--check", "no-such-tool-for-this-test", check_fix=[{"run": []}])
        assert result.exit_code == 1
        assert _report(result)["checks"][0]["exit_code"] == 127

    def test_every_check_must_pass(self, project: Path, tmp_path: Path) -> None:
        result = self._code(project, tmp_path, "--check", "true", "--check", "false", check_fix=[{"run": []}])
        assert result.exit_code == 1
        assert [c["passed"] for c in _report(result)["checks"]] == [True, False]

    def test_the_prompt_for_an_agent_already_running_lists_them_too(self, project: Path, tmp_path: Path) -> None:
        _design_merged(project)
        result = _run("build", "code", "--cr", "CR-001", "--check", "pnpm test", "--prompt")
        assert "- `pnpm test`" in result.stdout

    def test_a_pull_request_gets_nothing_pushed_while_a_check_fails(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        before = _remote_files(project, "design/CR-001")
        result = self._code(project, tmp_path, "--check", "false", "--pr", "7", check_fix=[{"run": []}])
        assert result.exit_code == 1
        assert not any(e.startswith("pr: ") for e in _report(result)["errors"])
        assert _remote_files(project, "design/CR-001") == before


class TestWithAPullRequest:
    def test_the_work_is_committed_and_pushed_to_the_prs_branch(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        assert result.exit_code == 0, result.stderr
        assert _git(project, "status", "--porcelain") == ""
        assert any(f.endswith("SRS-002.yaml") for f in _remote_files(project, "design/CR-001"))

    def test_the_prs_base_branch_is_what_the_run_compares_against(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        _git(project, "push", "-q", "origin", "HEAD:release")
        _git(project, "fetch", "-q", "origin")
        _git(project, "update-ref", "-d", "refs/remotes/origin/main")
        pr(base="release")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        assert result.exit_code == 0, result.stderr
        assert _report(result)["errors"] == []

    def test_a_reviewer_asking_for_changes_reaches_the_model(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        head = _git(project, "rev-parse", "HEAD")
        pr(reviews=[{"state": "CHANGES_REQUESTED", "author_association": "MEMBER", "commit_id": head, "body": "Please assess the battery risk",
                     "user": {"login": "reviewer"}}])
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        first = next(c for c in _calls(project) if c["stage"] == "design")
        assert "Please assess the battery risk" in first["prompt"]

    def test_an_approval_asks_for_nothing_so_the_run_generates_afresh(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        head = _git(project, "rev-parse", "HEAD")
        pr(reviews=[{"state": "APPROVED", "author_association": "MEMBER", "commit_id": head, "body": "Looks good", "user": {"login": "reviewer"}}])
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        first = next(c for c in _calls(project) if c["stage"] == "design")
        assert "Looks good" not in first["prompt"]

    @pytest.mark.parametrize(("association", "login", "resumed"), [
        ("MEMBER", "reviewer", True),
        ("NONE", "github-actions", True),
        ("NONE", "outsider", False),
    ])
    def test_the_session_resumed_is_one_the_repository_posted(
        self, project: Path, tmp_path: Path, pr, association: str, login: str, resumed: bool,
    ) -> None:
        """Anyone can comment on a public PR; the session the agent resumes is not theirs to choose."""
        pr(pr_comments=[{"author": {"login": login}, "authorAssociation": association,
                         "body": "<!-- claude-session: chosen-session -->"}])
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        first = next(c for c in _calls(project) if c["stage"] == "design")
        assert ("chosen-session" in first["flags"]) is resumed, first["flags"]

    @pytest.mark.parametrize("stored", [True, False])
    def test_a_provider_without_sessions_is_named_only_when_there_is_a_session(
        self, project: Path, tmp_path: Path, pr, monkeypatch: pytest.MonkeyPatch, stored: bool,
    ) -> None:
        monkeypatch.setenv("MEDHARNESS_DESIGN_REVIEW_MODEL", "ollama:llama3")
        pr(pr_comments=[{"author": {"login": "reviewer"}, "authorAssociation": "MEMBER",
                         "body": "<!-- claude-session: session-0 -->"}] if stored else [])
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}])

        report = _report(_run("build", "plan", "--cr", "CR-001", "--pr", "7"))

        named = [w for w in report["warnings"] if "is not resumed by every stage" in w]
        assert bool(named) is stored, report["warnings"]

    def test_a_push_that_fails_is_reported_not_swallowed(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        _git(project, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001", "--pr", "7")

        assert result.exit_code == 1
        assert any(e.startswith("pr: ") for e in _report(result)["errors"])


def _ai_runs(project: Path) -> list[dict]:
    return json.loads(_run("item", "get", "CR-001").stdout).get("ai_runs") or []


@pytest.mark.dhf_links("SRS-079")
class TestTheRunIsRecordedOnTheCr:
    @pytest.mark.dhf_testing("T1")
    def test_a_plan_run_records_its_stage_date_model_and_items(
        self, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("MEDHARNESS_DESIGN_MODEL", "claude-design-1")
        monkeypatch.setenv("MEDHARNESS_DESIGN_REVIEW_MODEL", "deepseek:deepseek-chat")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "unused")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        monkeypatch.setattr("medharness.services.llm._run_openai_compatible",
                            lambda *a, **k: (0, "**Verdict:** Approved", ""))

        # The run's date is one of the days it spanned, so a run across midnight still matches.
        before = datetime.now(timezone.utc).date().isoformat()
        assert _run("build", "plan", "--cr", "CR-001").exit_code == 0
        after = datetime.now(timezone.utc).date().isoformat()

        (entry,) = _ai_runs(project)
        assert entry["stage"] == "plan" and entry["model"] == ["claude-design-1", "deepseek:deepseek-chat"]
        assert entry["date"] in {before, after}
        assert {"CRS-002", "SRS-002", "SWDD-002"} <= set(entry["changed"]) and "pr" not in entry

    @pytest.mark.dhf_testing("T2")
    def test_a_code_run_records_the_files_it_changed_and_the_default_model(
        self, project: Path, tmp_path: Path,
    ) -> None:
        _design_merged(project)
        _plan(tmp_path, develop=[{"run": CODE}], code_review=[{"say": "**Verdict:** Approved"}])

        assert _run("build", "code", "--cr", "CR-001").exit_code == 0

        (entry,) = _ai_runs(project)
        assert entry["stage"] == "code" and entry["model"] == ["default"]
        assert {"src/pdf.py", "tests/test_pdf.py"} <= set(entry["changed"])

    @pytest.mark.dhf_testing("T3")
    def test_two_runs_leave_two_entries_and_a_pull_request_is_named(
        self, project: Path, tmp_path: Path, pr,
    ) -> None:
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        assert _run("build", "plan", "--cr", "CR-001", "--pr", "7").exit_code == 0
        _plan(tmp_path, develop=[{"run": CODE}], code_review=[{"say": "**Verdict:** Approved"}])
        pr()
        assert _run("build", "code", "--cr", "CR-001", "--pr", "7").exit_code == 0

        first, second = _ai_runs(project)
        assert (first["stage"], first["pr"], second["stage"], second["pr"]) == ("plan", 7, "code", 7)
        assert "ai_runs" in _git(project, "show", "HEAD:DHF/items/07_cr/CR-001.yaml")

    @pytest.mark.dhf_testing("T4")
    def test_a_prompt_run_records_nothing(self, project: Path) -> None:
        for stage in ("plan", "code"):
            _design_merged(project) if stage == "code" else None
            assert _run("build", stage, "--cr", "CR-001", "--prompt").exit_code == 0
        assert _ai_runs(project) == []

    @pytest.mark.dhf_testing("T5")
    def test_a_run_that_did_not_generate_records_nothing(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"exit": 1, "say": "rate limited"}])
        assert _run("build", "plan", "--cr", "CR-001").exit_code == 1
        reject = [f"{MH} item update CR-001 --data " + _json({"triage_result": {"verdict": "rejected", "notes": "dup"}})]
        _plan(tmp_path, design=[{"run": reject}])
        assert _report(_run("build", "plan", "--cr", "CR-001"))["outcome"] == "rejected"
        _plan(tmp_path, design=[{"run": []}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        _run("build", "plan", "--cr", "CR-001")
        assert _ai_runs(project) == []

    @pytest.mark.dhf_testing("T6")
    def test_a_cr_type_without_ai_runs_warns_and_the_run_still_succeeds(
        self, project: Path, tmp_path: Path,
    ) -> None:
        shipped = Path(__file__).resolve().parents[2] / "dhfkit" / "templates" / "config" / "doc_types" / "cr.yaml"
        path = project / "DHF" / "config" / "doc_types" / "cr.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = yaml.safe_load(shipped.read_text())
        data["properties"] = [p for p in data["properties"] if not (isinstance(p, dict) and p["name"] == "ai_runs")]
        path.write_text(yaml.safe_dump(data))
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])

        result = _run("build", "plan", "--cr", "CR-001")

        report = _report(result)
        assert result.exit_code == 0 and report["outcome"] == "ok", result.stderr
        assert any(w.startswith("CR-001: the run was not recorded in ai_runs: ") for w in report["warnings"]), report["warnings"]
        assert "ai_runs" not in json.loads(_run("item", "get", "CR-001").stdout)

    @pytest.mark.dhf_testing("T7")
    def test_the_change_request_specification_lists_the_runs(self, project: Path, tmp_path: Path) -> None:
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        assert _run("build", "plan", "--cr", "CR-001").exit_code == 0

        out = project / "specs"
        open_store(project / "DHF").render_spec("CR", "html", out, "0.0.1")

        text = next(out.glob("*.html")).read_text()
        assert "AI Runs</h4>" in text and "<td>plan</td>" in text and "SRS-002" in text


class TestBuildPlanRepeats:
    """A sentence that repeats its parent is the run's to fix only on the items it wrote (#541)."""

    PARENT = ("The system shall export the open report as a PDF file that a standard reader opens "
              "without warnings.")

    def _repeat(self, uid: str, parent: str, content: str) -> list[str]:
        return [f"{MH} item update {parent} --data " + _json({"content": self.PARENT}),
                f"{MH} item update {uid} --data " + _json({"content": content})]

    @pytest.mark.dhf_links("SRS-089")
    @pytest.mark.dhf_testing("T4")
    def test_an_item_the_run_wrote_is_sent_back(self, project: Path, tmp_path: Path) -> None:
        repeat = self._repeat("SRS-002", "SYS-002", self.PARENT.replace("The system", "The software"))
        _plan(tmp_path, design=[{"run": DESIGN + repeat}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        report = _report(_run("build", "plan", "--cr", "CR-001"))
        assert [e for e in report["errors"] if e.startswith("SRS-002: 1 sentence repeats SYS-002")]

    @pytest.mark.dhf_links("SRS-089")
    @pytest.mark.dhf_testing("T4")
    def test_an_item_the_run_did_not_touch_is_left_alone(self, project: Path, tmp_path: Path) -> None:
        for command in self._repeat("SRS-001", "SYS-001", self.PARENT.replace("The system", "The software")):
            subprocess.run(command, shell=True, check=True, capture_output=True, cwd=project)
        _git(project, "commit", "-qam", "an old repeat")
        _git(project, "push", "-q", "origin", "HEAD:main")
        _git(project, "fetch", "-q", "origin")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        report = _report(_run("build", "plan", "--cr", "CR-001"))
        assert not [e for e in report["errors"] if "word for word" in e]


class TestBuildPlanLeavesOtherCrsAlone:
    """A warning that never blocks `verify dhf` is not the fix pass's to clear (#616)."""

    def test_an_open_follow_up_of_a_finished_cr_does_not_fail_the_design(self, project: Path, tmp_path: Path) -> None:
        from medharness.validation.project import dimensions

        source = next((project / "DHF" / "items").rglob("CR-001.yaml"))
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
        handed_on = [dict(d, verdict="follow_up", reason="the manual is another change")
                     if d["dimension"] == "regulatory" else d for d in dimensions()]
        data.update(id="CR-002", status="completed", impact_analysis={"dimensions": handed_on},
                    affected_items=[], affected_risk_items=[], implementation_notes="Done long ago, in full.")
        source.with_name("CR-002.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        _git(project, "add", "-A")
        _git(project, "commit", "-qm", "a finished CR with a follow-up")
        _git(project, "push", "-q", "origin", "HEAD:main")
        _git(project, "fetch", "-q", "origin")
        _plan(tmp_path, design=[{"run": DESIGN}, {"run": []}], design_review=[{"run": [APPROVED_REVIEW]}])
        report = _report(_run("build", "plan", "--cr", "CR-001"))
        assert not [e for e in report["errors"] if "follow-up" in e], report["errors"]
