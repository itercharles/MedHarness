"""What every AI stage shares: steps, warnings, the model call, and the answer's shape."""

from __future__ import annotations

from pathlib import Path

from medharness.services import git
from medharness.services.llm import LLMConfig, _resume_unavailable, _run_llm


_MAX_DESIGN_REVIEW_CYCLES = 3


_MAX_CODE_REVIEW_CYCLES = 3


_MAX_CHECK_FIX_CYCLES = 2


def _warning(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def _step(name: str, outcome: str) -> dict:
    return {"name": name, "outcome": outcome}


def _truncate(text: str, limit: int = 300) -> str:
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    return stripped[:limit].rstrip() + "..."


def _run_claude_step(
    *,
    name: str,
    prompt: str,
    steps: list[dict],
    warnings: list[dict],
    critical: bool,
    resume_session: str = "",
    llm_config: LLMConfig | None = None,
    cwd: Path | None = None,
) -> tuple[int, str, str]:
    """Run an LLM step. Returns (exit_code, output, session_id)."""
    config = llm_config or LLMConfig()
    is_anthropic = config.provider == "anthropic"
    rc, output, session_id = _run_llm(prompt, config=config, resume_session=resume_session, cwd=cwd)

    # A session lives on the machine that created it, so a CI runner can never
    # resume one. The prompt reads the branch and carries its feedback inline,
    # so the session is continuity, not a precondition.
    resume_dropped = False
    if rc != 0 and resume_session and _resume_unavailable(output):
        resume_dropped = True
        rc, output, session_id = _run_llm(prompt, config=config, resume_session="", cwd=cwd)

    cli_found = "claude CLI not found" not in output if is_anthropic else True
    outcome = "ok" if rc == 0 else ("failed" if critical else "warning")
    steps.append(_step(name, outcome))
    if resume_dropped:
        warnings.append(
            _warning(
                "resume_session_unavailable",
                f"session: `{resume_session}` is not on this machine; "
                f"step `{name}` ran without it.",
            )
        )
    if rc != 0:
        excerpt = _truncate(output)
        warnings.append(
            _warning(
                "claude_cli_missing" if (is_anthropic and not cli_found) else "claude_step_failed",
                f"step: `{name}` exited with code {rc}" + (f": {excerpt}" if excerpt else "."),
            )
        )
    return rc, output, session_id


def _determine_outcome(
    *,
    errors: list[dict],
    fix_attempted: bool,
    critical_step_failed: bool,
    rejected: bool = False,
) -> str:
    if critical_step_failed:
        return "tool_error"
    if rejected:
        return "rejected"
    if errors:
        return "completed_with_errors"
    if fix_attempted:
        return "corrected"
    return "ok"


def _build_summary(
    *,
    stage: str,
    outcome: str,
    errors: list[dict],
    fix_attempted: bool,
) -> str:
    stage_label = {
        "spec": "Spec",
        "design": "Design generation",
        "develop": "Implementation generation",
        "generate_dhf": "DHF cascade generation",
    }.get(stage, stage.capitalize())
    if outcome == "tool_error":
        if errors:
            return f"{stage_label} hit a tool or environment error: {errors[0]['issue']}"
        return f"{stage_label} hit a tool or environment error."
    if outcome == "rejected":
        return f"{stage_label} stopped: {errors[0]['issue']}"
    if outcome == "completed_with_errors":
        suffix = " after one fix attempt" if fix_attempted else ""
        return (
            f"{stage_label} completed, but deterministic validation still found "
            f"{len(errors)} error(s){suffix}."
        )
    if outcome == "corrected":
        return f"{stage_label} completed after one successful fix pass."
    return f"{stage_label} completed successfully."


def _build_response(
    *,
    cr_id: str,
    stage: str,
    steps: list[dict],
    artifacts: dict,
    warnings: list[dict],
    errors: list[dict],
    fix_attempted: bool,
    critical_step_failed: bool,
    rejected: bool = False,
) -> dict:
    outcome = _determine_outcome(
        errors=errors,
        fix_attempted=fix_attempted,
        critical_step_failed=critical_step_failed,
        rejected=rejected,
    )
    return {
        "cr_id": cr_id,
        "passed": outcome in ("ok", "corrected"),
        "outcome": outcome,
        "summary": _build_summary(
            stage=stage,
            outcome=outcome,
            errors=errors,
            fix_attempted=fix_attempted,
        ),
        "steps": steps,
        "artifacts": artifacts,
        "warnings": warnings,
        "errors": errors,
    }


def _format_error_lines(errors: list[dict]) -> str:
    return "\n".join(
        f"- {e.get('field', '?')}: {e.get('issue', '')} (fix: {e.get('fix', '')})"
        for e in errors
    )


def _augment_review_prompt(base: str, errors: list[dict]) -> str:
    """Attach a 'Deterministic Checks' note to a soft-review prompt.

    When deterministic checks pass we tell the reviewer not to re-derive them;
    when residual issues remain we surface them so the review captures the gap.
    """
    if not errors:
        return base + (
            "\n\n## Deterministic Checks (already passed)\n\n"
            "Schema, traceability, and the CR's recorded `affected_items` "
            "have been verified mechanically. Do not re-derive them — focus on judgment questions "
            "that a script cannot answer."
        )
    residual = "\n".join(f"- {e.get('field', '?')}: {e.get('issue', '')}" for e in errors)
    return base + (
        "\n\n## Deterministic Checks (residual issues)\n\n"
        f"The following deterministic-check failures remain after one fix attempt:\n"
        f"{residual}\n\nNote these in the review output."
    )


#: Where the author records what was done after the last round; the reviewer's verdict ends above it.
RESOLUTION_HEADING = "## Author's resolution"


def _parse_review_data(text: str) -> dict:
    """Parse a review response into verdict and issue list.

    Returns {"verdict": "approved"|"needs_revision"|"unknown", "issues": [str, ...]}.
    Issues are extracted from Markdown task-list lines starting with "- [ ]". A text with more
    than one verdict is several reviews, so no verdict is read from it and ``several_verdicts``
    says how many it holds.
    """
    verdict = "unknown"
    issues: list[str] = []
    verdicts = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == RESOLUTION_HEADING:
            break
        if stripped.startswith("**Verdict:**"):
            verdicts += 1
            # The words right after the label decide. "Not approved — needs revision" and the
            # unfilled template line "Approved | Needs Revision" both contain "approved".
            said = stripped[len("**Verdict:**"):].strip().lower()
            if "|" in said:
                verdict = "unknown"
            elif said.startswith("needs revision") or said.startswith("not approved"):
                verdict = "needs_revision"
            elif said.startswith("approved"):
                verdict = "approved"
        elif stripped.startswith("- [ ]"):
            issues.append(stripped[5:].strip())
    if verdicts > 1:
        return {"verdict": "unknown", "issues": [], "several_verdicts": verdicts}
    return {"verdict": verdict, "issues": issues}


def design_review_file(repo_root: Path, cr_id: str) -> Path:
    return repo_root / "docs" / "reviews" / f"{cr_id}-Design-Review.md"


def implementation_plan_file(repo_root: Path, cr_id: str) -> Path:
    return repo_root / "docs" / "reviews" / f"{cr_id}-Implementation-Plan.md"


def _read_design_review_data(repo_root: Path, cr_id: str, before: str | None = None) -> dict:
    """The verdict and issues of the review file the reviewer just wrote.

    ``before`` is the file as it was before the review ran: a file the reviewer left as it
    was is an earlier review, not this one, and says nothing about the design now.
    """
    try:
        content = design_review_file(repo_root, cr_id).read_text(encoding="utf-8")
    except OSError:
        return {"verdict": "unknown", "issues": []}
    if before is not None and content == before:
        return {"verdict": "unknown", "issues": []}
    return _parse_review_data(content)


def _review_not_approved(kind: str, verdict: str, review_file: str | None = None) -> dict | None:
    """A warning when a review loop ended without an approval, so the caller sees it."""
    if verdict == "approved":
        return None
    resolve = (f" Record what you fixed after it under `{RESOLUTION_HEADING}` at the end of {review_file}; "
               f"leave the verdict as the reviewer wrote it.") if review_file else ""
    return _warning("review_not_approved",
                    f"review: the {kind} review's last verdict is '{verdict}', not approved. "
                    f"Read the review before merging.{resolve}")


def _build_review_result(log: list[dict]) -> dict:
    return {
        "cycles": [
            {"cycle": e["cycle"], "verdict": e["verdict"], "issues": e.get("issues") or []}
            for e in log
        ],
    }


def _leave_uncommitted(repo_root: Path, start_head: str | None, warnings: list[dict]) -> None:
    """The caller commits a stage's work. Commits the agent made are undone, staged."""
    undone = git.uncommit_since(repo_root, start_head)
    if undone:
        warnings.append(_warning(
            "agent_commits_undone",
            f"branch: the agent committed {len(undone)} time(s); the commits were undone and "
            f"their changes left staged for the caller to commit: {', '.join(c[:7] for c in undone)}.",
        ))


def _items_changed(repo_root: Path, unreadable: list[str],
                   since_ref: str = git.DEFAULT_SINCE_REF, dhf_path: Path | str = "DHF") -> dict[str, list[str]]:
    """The DHF items this branch changed, noting in ``unreadable`` when git could not say."""
    try:
        return git.collect_dhf_item_changes(repo_root, since_ref, dhf_path)
    except git.DiffUnavailable as exc:
        unreadable.append(str(exc))
        return {"created": [], "updated": [], "deleted": []}


_FROM_RUN = object()


class Run:
    """What an AI stage carries from its first step to its answer."""

    def __init__(self, cr_id: str, dhf_path: Path, pr_number: int | None, since_ref: str,
                 llms: tuple[LLMConfig, ...]) -> None:
        self.cr_id = cr_id
        self.dhf_path = dhf_path
        self.pr_number = pr_number
        self.since_ref = since_ref
        self.llms = llms
        self.fix_attempted = False
        self.repo_root = dhf_path.resolve().parent
        self.start_head = git.head(self.repo_root)
        # What was already uncommitted before the run, so only the run's own writes are judged.
        self.dirty_before = git.dirty_paths(self.repo_root)
        self.steps: list[dict] = []
        self.warnings: list[dict] = []
        self.unreadable: list[str] = []
        self.critical_failed = False
        self.failures: list[dict] = []
        self.session_id: str | None = None
        self.models: list[str] = []

    def resume_from(self, prior_session: str) -> None:
        """Warn when there is a session to continue and a stage's provider cannot; only the Anthropic CLI can."""
        if prior_session and any(llm.provider != "anthropic" for llm in self.llms):
            self.warnings.append(_warning(
                "non_anthropic_provider_no_session",
                f"session: `{prior_session}` is not resumed by every stage: one or more use a non-anthropic "
                "provider, and session continuity is supported only by the Anthropic Claude CLI.",
            ))

    def call(self, name: str, prompt: str, llm: LLMConfig, *, critical: bool,
             resume: str | None = _FROM_RUN) -> tuple[int, str]:
        """One model step. A critical one that fails fails the run; the session carries on."""
        rc, output, session_id = _run_claude_step(
            name=name,
            prompt=prompt,
            steps=self.steps,
            warnings=self.warnings,
            critical=critical,
            resume_session=self.session_id if resume is _FROM_RUN else resume,
            llm_config=llm,
            cwd=self.repo_root,
        )
        if critical and rc != 0:
            # The step's failure is the last warning it appended; failing the run, it is an error.
            failure = self.warnings.pop()
            fix = ("install Claude Code (`claude`), or run the stage with --prompt in an agent that is already running"
                   if failure["code"] == "claude_cli_missing" else
                   "fix what the tool reports and run the stage again, or run it with --prompt in an agent "
                   "that is already running")
            self.failures.append({"field": "step", "issue": failure["message"], "fix": fix})
            self.critical_failed = True
        label = llm.model or "default" if llm.provider == "anthropic" else f"{llm.provider}:{llm.model}"
        if label not in self.models:
            self.models.append(label)
        if session_id:
            self.session_id = session_id
        return rc, output

    def items_changed(self) -> dict[str, list[str]]:
        return _items_changed(self.repo_root, self.unreadable, self.since_ref, self.dhf_path)

    def code_changed(self) -> list[str]:
        try:
            return git.collect_code_changes(self.repo_root, self.since_ref, self.dhf_path)
        except git.DiffUnavailable:
            return []

    def warn(self, found: list[dict]) -> None:
        for w in found:
            self.warnings.append(_warning(w["code"], w["message"]))

    def leave_uncommitted(self) -> None:
        _leave_uncommitted(self.repo_root, self.start_head, self.warnings)

    def respond(self, stage: str, artifacts: dict, errors: list[dict], *, rejected: bool = False) -> dict:
        return _build_response(
            cr_id=self.cr_id,
            stage=stage,
            steps=self.steps,
            artifacts=artifacts,
            warnings=self.warnings,
            errors=self.failures + errors,
            fix_attempted=self.fix_attempted,
            critical_step_failed=self.critical_failed,
            rejected=rejected,
        )
