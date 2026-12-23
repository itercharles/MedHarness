"""What each command answers with, declared once.

`docs/interface.md` renders its field tables from these models
(`scripts/generate_interface.py`), and tests validate real command output against
them, so an undeclared key, a missing one or a changed type fails the build. A
field description is documentation a caller reads: say what it means, not how it
is computed.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── verify ───────────────────────────────────────────────────────────────────

class GateResult(Shape):
    """What every `verify` command writes to stdout: one line of JSON."""

    gate: str = Field(description="The command that produced this, e.g. `verify tests`")
    passed: bool = Field(description="Whether the check is satisfied. Always agrees with the exit code")
    summary: str = Field(description="One line, never empty; starts with `Failed:` when `passed` is false")
    errors: list[str] = Field(description="What made the check fail. Empty when `passed` is true")
    warnings: list[str] = Field(description="What the check noticed without failing")


# ── build plan / build code ──────────────────────────────────────────────────

class Step(Shape):
    name: str = Field(description="The step, e.g. `run_initial_generation`, `validate_initial`, `run_review`")
    outcome: str = Field(description="`ok`, `warning` or `failed`")


class ChangeSet(Shape):
    created: list[str] = Field(description="Created since `since_ref`, committed or not")
    updated: list[str] = Field(description="Modified since `since_ref`")
    deleted: list[str] = Field(description="Deleted since `since_ref`")


class ReviewCycle(Shape):
    cycle: int = Field(description="1 for the first review, up to 3")
    verdict: Literal["approved", "needs_revision", "unknown"] = Field(description="What the reviewer concluded")
    issues: list[str] = Field(description="What it asked to change")


class Review(Shape):
    cycles: list[ReviewCycle] = Field(description="One entry per review round")


class PlanArtifacts(Shape):
    items_changed: ChangeSet | None = Field(
        description="The DHF items changed on the branch, the CR's whole change set; null when the diff could not be read")


class CodeArtifacts(Shape):
    files_changed: ChangeSet | None = Field(
        description="The code changed on the branch; null when the diff could not be read")


class StageReport(Shape):
    cr_id: str = Field(description="The CR the run was for")
    outcome: Literal["ok", "corrected", "completed_with_errors", "tool_error", "rejected"] = Field(
        description="`ok`; `corrected` after a fix pass; `completed_with_errors` when errors remain; "
                    "`tool_error` when a critical step failed (what the tool said is in `errors`); `rejected` when triage turned the CR down "
                    "(the reason is in `errors`, no design was generated). The last three exit 1")
    passed: bool = Field(description="Whether the run produced what it is for: true for `ok` and `corrected`. "
                                     "Always agrees with the exit code")
    summary: str = Field(description="One line, never empty")
    steps: list[Step] = Field(description="Every step, in order")
    warnings: list[str] = Field(description="What the run noticed without failing")
    errors: list[str] = Field(description="Empty unless the run ended with errors")
    pr_comments: list[str] | None = Field(
        default=None, description="With `--pr`: the URLs of the comments it posted on the PR to report warnings or errors")


class PlanReport(StageReport):
    """`build plan`."""

    artifacts: PlanArtifacts = Field(description="What the run changed")
    design_review: Review | None = Field(default=None, description="The design review rounds, when one ran")


class CheckResult(Shape):
    command: str = Field(description="The `--check` command, as given")
    exit_code: int = Field(description="What it exited with in the last run; 124 when it timed out")
    passed: bool = Field(description="Whether it exited 0")


class CodeReport(StageReport):
    """`build code`."""

    artifacts: CodeArtifacts = Field(description="What the run changed")
    code_review: Review | None = Field(default=None, description="The code review rounds, when one ran")
    checks: list[CheckResult] | None = Field(default=None, description="Each `--check` as the harness last ran it; absent without `--check`")


# ── build soup / build release / build approvals / build validation / init ────────────────────────────────────────

class SoupUpdated(Shape):
    id: str = Field(description="The SOUP item")
    name: str = Field(description="The package")
    old_version: str = Field(description="What the register says")
    new_version: str = Field(description="What the manifest says")


class SoupNotShipped(Shape):
    id: str = Field(description="The SOUP item no dependency file resolves")
    name: str = Field(description="The package")


class SoupReport(Shape):
    """`build soup`."""

    passed: bool = Field(description="Whether every manifest was read and every item written. Always agrees with the exit code")
    summary: str = Field(description="One line, never empty")
    dependency_files: list[str] = Field(description="The dependency files it read")
    packages_found: int = Field(description="Packages across them")
    created: list[str] = Field(description="SOUP items it created, one per package that had none, in the working tree")
    updated: list[SoupUpdated] = Field(description="SOUP items whose recorded version it set to the one that ships")
    not_shipped: list[SoupNotShipped] = Field(
        description="SOUP items no manifest resolves. Reported and left in the register: removing one is a design change")
    warnings: list[str] = Field(description="Packages registered with no exact version, which `verify soup` cannot scan")
    errors: list[str] = Field(description="Manifests or commands that could not be read; any exits 1")


class ReleaseReport(Shape):
    """`build release`."""

    passed: bool = Field(description="Whether the release is ready. Always agrees with the exit code")
    summary: str = Field(description="One line, never empty")
    version: str = Field(description="The version released")
    cr_ids: list[str] = Field(description="The completed CRs it includes")
    rel_id: str | None = Field(description="The REL item recorded; null without `--write` or when a check failed")
    files: list[str] = Field(description="Files written under `--out-dir`, relative to it")
    errors: list[str] = Field(description="What blocked the release; any exits 1, and a failing release still writes its evidence")
    warnings: list[str] = Field(description="What it noticed without blocking, such as a component with no purl")


class ApprovalSheetReport(Shape):
    """`build approvals`."""

    passed: bool = Field(description="Whether the sheet was written. Always agrees with the exit code")
    summary: str = Field(description="One line, never empty")
    version: str = Field(description="The release the sheet is for")
    path: str | None = Field(description="The sheet written; null when the release is not fully signed")
    errors: list[str] = Field(description="Why no sheet was written, as `verify approval --release` reports it; any exits 1")
    warnings: list[str] = Field(description="What `verify approval --release` noticed, such as a signature made without proven presence")


class ValidationReport(Shape):
    """`build validation`. The rest of what it found is in the report it writes."""

    passed: bool = Field(description="Whether `result` is `passed`. Always agrees with the exit code")
    summary: str = Field(description="One line, never empty")
    result: Literal["passed", "failed", "incomplete"] = Field(
        description="`failed` when a point failed or an installed file differs; `incomplete` when a point did not run, "
                    "the build has no release record or the install cannot be checked. Only `passed` exits 0")
    path: str | None = Field(description="The report written; null when it could not be rendered")
    errors: list[str] = Field(description="Why the result is not `passed`")


class InitReport(Shape):
    """`init`."""

    passed: bool = Field(description="Always true: a failed `init` exits 1 with no report")
    summary: str = Field(description="One line, never empty")
    project_name: str = Field(description="The name written into `global.yaml`")
    project_dir: str = Field(description="Where the project was scaffolded")
    created: list[str] = Field(description="Files created, relative to `project_dir`")


# What the generator renders, in this order, and which command each one is.
SHAPES: tuple[tuple[str, tuple[type[Shape], ...]], ...] = (
    ("`build plan`", (PlanReport,)),
    ("`build code`", (CodeReport,)),
    ("`build soup`", (SoupReport,)),
    ("`build release`", (ReleaseReport,)),
    ("`build approvals`", (ApprovalSheetReport,)),
    ("`build validation`", (ValidationReport,)),
    ("`init`", (InitReport,)),
)
