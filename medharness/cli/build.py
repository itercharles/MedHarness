"""`build` — produce DHF items, code, and delivery artifacts."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import click

from dhfkit.approvers import approvers_path
from dhfkit.store import open_store
from medharness.cli.options import collect_junit_paths, junit_option
from medharness.cli.output import details, emit
from medharness.services.verify_dhf import missing_cr_fields


def _format_summary(stage_label: str, verb: str, cr_id: str, result: dict, started: float) -> str:
    """The readable stderr line of `build plan` and `build code`: outcome, errors left, time, what changed."""
    artifacts = result.get("artifacts") or {}
    details = [f"outcome: {result.get('outcome', 'unknown')}"]
    err_count = len(result.get("errors") or [])
    if err_count:
        details.append(f"errors: {err_count}")
    details.append(f"{int((time.perf_counter() - started) * 1000)} ms")

    # The branch's change set against origin/main, across every run — not this run's.
    for label, bucket in (
        ("DHF on the branch", artifacts.get("items_changed") or {}),
        ("files on the branch", artifacts.get("files_changed") or {}),
    ):
        created = len(bucket.get("created") or [])
        updated = len(bucket.get("updated") or [])
        deleted = len(bucket.get("deleted") or [])
        if created or updated or deleted:
            details.append(f"{label}: +{created} ~{updated} -{deleted}")

    prefix = {"tool_error": "ERROR", "rejected": "REJECTED"}.get(result.get("outcome"), "OK")
    if result.get("outcome") == "tool_error":
        verb = f"not {verb}"
    return f"{prefix} {stage_label} {verb} for {cr_id} ({', '.join(details)})."


def _print_findings(result: dict) -> None:
    for message in result.get("warnings") or []:
        click.echo(f"  WARN {message}", err=True)
    for finding in details(result).get("findings", []):
        click.echo(f"  FAIL {finding['issue']}", err=True)
        click.echo(f"    Fix: {finding['fix']}", err=True)


def _raise_for_outcome_error(result: dict) -> None:
    """Exit non-zero for every outcome that did not produce what the stage is for."""
    if result.get("outcome") in ("tool_error", "completed_with_errors", "rejected"):
        raise click.exceptions.Exit(1)


def _print_prompt(assemble, cr_id: str, dhf: Path, **options) -> None:
    """Markdown, not JSON: the reader is an agent following it, not a parser."""
    warnings: list[dict] = []
    click.echo(assemble(cr_id, dhf_path=dhf, warnings=warnings, **options))
    for w in warnings:
        click.echo(f"WARN [prompt] {w.get('message', w)}", err=True)


def _print_review_prompt(cr_id: str, dhf: Path, since_ref: str | None) -> None:
    from medharness.services import git  # noqa: PLC0415
    from medharness.services.prompt_assembly import _assemble_review_design_prompt  # noqa: PLC0415

    ref = git.resolve_since_ref(dhf.resolve().parent, since_ref)
    try:
        changed = git.collect_dhf_item_changes(dhf.resolve().parent, ref, dhf)
    except git.DiffUnavailable as exc:
        raise click.ClickException(f"Cannot tell which items the design changed: {exc}") from exc
    _print_prompt(_assemble_review_design_prompt, cr_id, dhf, changed_items=changed, since_ref=ref)


def _check_version(ctx, param, value: str) -> str:
    """The version names the artifacts, so it must be a safe file name part."""
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+-]*", value or ""):
        raise click.BadParameter("use letters, digits and . _ + - only, e.g. 1.2.0")
    return value


def _needs_files(store, command: str) -> str:
    from medharness.services.git import FILES_IN_GIT  # noqa: PLC0415

    return FILES_IN_GIT.format(command=command, store=store.store_type)


def _require_cr(dhf: Path, cr_id: str, command: str, *, needs_plan: bool = False) -> None:
    """Refuse a CR that is not in the DHF, or, for `build code`, has no plan to implement.

    The CR's state is the project's to move (`item transition`); the stages do not read it.
    """
    from medharness.services.stage_run import implementation_plan_file  # noqa: PLC0415

    try:
        store = open_store(dhf)
        if not store.tracks_files:
            raise click.ClickException(_needs_files(store, command))
        item = store.get_item(cr_id)
        if item is None:
            raise ValueError(f"CR '{cr_id}' not found.")
        cr_type, missing = missing_cr_fields(store.config)
        if missing:
            raise ValueError(
                f"The {cr_type} type does not declare {', '.join(missing)}, which `{command}` records or reads. "
                f"Add them to it in config/doc_types/, as the shipped cr.yaml declares them."
            )
        plan = implementation_plan_file(dhf.resolve().parent, cr_id)
        if needs_plan and not (plan.is_file() and plan.read_text(encoding="utf-8").strip()):
            raise ValueError(
                f"CR '{cr_id}' has no implementation plan to implement: {plan.relative_to(dhf.resolve().parent)} "
                f"is missing or empty. Run `medharness build plan --cr {cr_id}`, which writes it with the design."
            )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc


def register(main):
    build = main.commands["build"]

    @build.command("plan")
    @click.option("--cr", "cr_id", required=True, metavar="CR_ID",
                  help="The CR to design: its item cascade and impact analysis.")
    @click.option("--pr", "pr_number", default=None, type=int, metavar="N",
                  help="The PR this run belongs to, in CI: revise if a reviewer asked for changes, then "
                       "commit and push the result to its branch. Without it, local files "
                       "change and nothing is committed.")
    @click.option("--since-ref", "since_ref", default=None, metavar="REF",
                  help="What the branch is compared against: its changes since it left this ref. "
                       "Default: the base branch of the --pr, else the branch origin's HEAD points at, "
                       "else origin/main; with no remote, local main or master.")
    @click.option("--prompt", "print_prompt", is_flag=True, default=False,
                  help="Print the stage's instructions, with this CR's DHF context, for an "
                       "agent that is already running, instead of starting a model.")
    @click.option("--review", is_flag=True, default=False,
                  help="With --prompt: print the design review instead, for an agent that did not "
                       "write the design. Without --prompt the run reviews its own design.")
    @click.pass_context
    def build_plan(ctx: click.Context, cr_id: str, pr_number: int | None, since_ref: str | None,
                    print_prompt: bool, review: bool) -> None:
        """Draft the DHF item cascade and impact analysis for a CR, with a model.

        Drives the V-model (CRS→SYS→SYSARCH/RISK/RCM→SRS→SWDD). The model writes
        items with `medharness item`; deterministic validation and one fix pass
        run afterwards, then a design review.

        The model is MEDHARNESS_DESIGN_MODEL (and MEDHARNESS_DESIGN_REVIEW_MODEL
        for the review) as "provider:model", else Anthropic with ANTHROPIC_MODEL.
        Locally it edits files and commits nothing; in CI, --pr N commits and
        pushes to that PR, revising when a reviewer asked for changes.
        """
        from medharness.services.cr_generation import generate_dhf  # noqa: PLC0415
        dhf: Path = ctx.obj["dhf"]
        if review and not print_prompt:
            raise click.UsageError("--review needs --prompt: a run without it reviews its own design.")
        _require_cr(dhf, cr_id, "build plan")
        if review:
            _print_review_prompt(cr_id, dhf, since_ref)
            return
        if print_prompt:
            from medharness.services.prompt_assembly import _assemble_local_plan_prompt
            _print_prompt(_assemble_local_plan_prompt, cr_id, dhf)
            return
        started = time.perf_counter()
        result = generate_dhf(cr_id, dhf, pr_number=pr_number, since_ref=since_ref)
        emit(result)
        click.echo(
            _format_summary("DHF cascade", "revised" if pr_number else "generated", cr_id, result, started),
            err=True,
        )
        _print_findings(result)
        _raise_for_outcome_error(result)

    @build.command("code")
    @click.option("--cr", "cr_id", required=True, metavar="CR_ID",
                  help="The CR whose approved design to implement.")
    @click.option("--pr", "pr_number", default=None, type=int, metavar="N",
                  help="The PR this run belongs to, in CI: revise if a reviewer asked for changes, then "
                       "commit and push the result to its branch. Without it, local files "
                       "change and nothing is committed.")
    @click.option("--check", "checks", multiple=True, metavar="CMD",
                  help="A command that must exit 0 (typecheck, tests). The model is told to pass it, "
                       "the harness runs it when the model is done and sends a failure back for a fix, and "
                       "a run whose check still fails exits non-zero and pushes nothing. Repeatable.")
    @click.option("--since-ref", "since_ref", default=None, metavar="REF",
                  help="What the branch is compared against: its changes since it left this ref. "
                       "Default: the base branch of the --pr, else the branch origin's HEAD points at, "
                       "else origin/main; with no remote, local main or master.")
    @click.option("--prompt", "print_prompt", is_flag=True, default=False,
                  help="Print the stage's instructions, with this CR's DHF context, for an "
                       "agent that is already running, instead of starting a model.")
    @click.pass_context
    def build_code(ctx: click.Context, cr_id: str, pr_number: int | None,
                         checks: tuple[str, ...], since_ref: str | None, print_prompt: bool) -> None:
        """Write the code and tests for a CR's approved design, with a model.

        Reads the CR's implementation plan (docs/reviews/<CR>-Implementation-Plan.md)
        and the items it affects, and implements them following the repository's CLAUDE.md.

        The model is MEDHARNESS_DEVELOP_MODEL (and MEDHARNESS_CODE_REVIEW_MODEL
        for the review) as "provider:model", else Anthropic with ANTHROPIC_MODEL.
        Locally it edits files and commits nothing; in CI, --pr N commits and
        pushes to that PR, revising when a reviewer asked for changes.
        """
        from medharness.services.cr_generation import generate_code  # noqa: PLC0415
        dhf: Path = ctx.obj["dhf"]
        _require_cr(dhf, cr_id, "build code", needs_plan=True)
        if print_prompt:
            from medharness.services.prompt_assembly import _assemble_develop_prompt
            from medharness.services.git import resolve_since_ref
            _print_prompt(_assemble_develop_prompt, cr_id, dhf, checks=checks,
                          since_ref=resolve_since_ref(dhf.resolve().parent, since_ref))
            return
        started = time.perf_counter()
        result = generate_code(cr_id, dhf, pr_number=pr_number, checks=checks, since_ref=since_ref)
        emit(result)
        click.echo(
            _format_summary("Implementation", "revised" if pr_number else "generated", cr_id, result, started), err=True)
        _print_findings(result)
        _raise_for_outcome_error(result)

    @build.command("release")
    @click.option("--release", "version", required=True, metavar="VERSION",
                  callback=_check_version, help="The version being released, e.g. 1.2.0.")
    @click.option("--out-dir", required=True, type=click.Path(file_okay=False, path_type=Path),
                  help="Where to write the baseline, BOM, SBOM and evidence bundle.")
    @click.option("--write", is_flag=True, default=False,
                  help="Record a REL item in the DHF and write DHF/releases/VERSION/manifest.yaml and "
                       "changes.md. Happens only when every check passed; without it the DHF is not changed.")
    @click.option("--cr", "cr_ids", multiple=True, metavar="CR_ID",
                  help="A CR to include (repeatable). Default: every completed CR "
                       "not yet in a release.")
    @click.option("--dependency-file", "dependency_files", multiple=True,
                  type=click.Path(exists=True, dir_okay=False, path_type=Path), metavar="PATH",
                  help="Dependency file whose packages the BOM lists beside the "
                       "SOUP register (repeatable).")
    @junit_option("JUnit XML from the tests of this release: a file, or a directory searched "
                  "for *.xml (repeatable). Every requirement must be verified by it.", required=True)
    @click.option("--doc-format", type=click.Choice(["html", "pdf"]), default="html",
                  show_default=True,
                  help="Format of the bundled specifications. PDF needs "
                       "medharness[docs] plus cairo/pango.")
    @click.pass_context
    def build_release_cmd(ctx, version, out_dir, write, cr_ids, dependency_files,
                          junit_paths, doc_format) -> None:
        """Build everything one release needs (IEC 62304 §9).

        Checks the DHF — coverage gaps fail here — that every requirement is verified
        by the JUnit given, as `verify tests --strict` judges it, and that every included
        CR is completed and every open defect assessed, and runs the scan of `verify soup`:
        an unaccepted known vulnerability fails; an unreachable osv.dev is recorded, not
        fatal. Writes to --out-dir the release
        baseline, the software BOM, a CycloneDX SBOM, the specifications,
        traceability, test evidence, and a manifest hashing every file.

        With --write, and only if all of that passed, records the REL item and writes
        `DHF/releases/VERSION/manifest.yaml`, the item hashes each specification consists of and
        what `item approve --release` signs, and `changes.md`, what changed in each since the
        previous release (the one with the next lower version number). Run again for the same
        version, while its REL item is still in its first state, it rewrites that REL and the
        manifest; once the REL has moved on, the version is taken.
        """
        from medharness.services.release import build_release

        result = build_release(
            ctx.obj["dhf"], version, out_dir,
            dependency_files=list(dependency_files), cr_ids=list(cr_ids),
            junit_paths=collect_junit_paths(junit_paths),
            doc_format=doc_format, write=write,
        )
        if result["errors"]:
            note = " No REL item was recorded." if write else ""
            summary = f"Release {version} is not ready: {len(result['errors'])} problem(s).{note}"
        else:
            rel_note = f", recorded as {result['rel_id']}" if result["rel_id"] else " (dry run)"
            summary = (f"OK build release {version}{rel_note}: {len(result['cr_ids'])} CR(s), "
                       f"{len(result['files'])} file(s) in {out_dir}.")
        click.echo(json.dumps({"passed": not result["errors"], "summary": summary, **result}))
        for warning in result["warnings"]:
            click.echo(f"WARN [release] {warning}", err=True)
        for err in result["errors"]:
            click.echo(f"FAIL [release] {err}", err=True)
        if result["errors"]:
            click.echo("`medharness verify dhf --strict` and `medharness verify tests --strict --junit <PATH>` print the fix "
                       "for what they find.", err=True)
        if result["rel_id"] and approvers_path(ctx.obj["dhf"]).is_file():
            click.echo(f"Next: commit the REL item and DHF/releases/{version}/, then each signer runs "
                       f"`medharness item approve --release {version} --key <KEY>`.", err=True)
        click.echo(summary, err=True)
        if result["errors"]:
            sys.exit(1)

    @build.command("approvals")
    @click.option("--release", "version", required=True, metavar="VERSION",
                  callback=_check_version, help="The release whose approval sheet to write.")
    @click.option("--out-dir", required=True, type=click.Path(file_okay=False, path_type=Path),
                  help="Where to write approval-sheet.html (or .pdf): the folder of the release's evidence, "
                       "which is checked against the hash the release signs.")
    @click.option("--doc-format", type=click.Choice(["html", "pdf"]), default="html",
                  show_default=True, help="Format of the sheet. PDF needs medharness[docs] plus cairo/pango.")
    @click.option("--since-ref", default=None, metavar="REF",
                  help="What the branch is compared against: its changes since it left this ref. "
                       "Default: the branch origin's HEAD points at, else origin/main; with no remote, local main or master. "
                       "Needs enough history to reach the fork.")
    @click.pass_context
    def build_approvals(ctx, version, out_dir, doc_format, since_ref) -> None:
        """Write the approval sheet of a signed release: who approved which documents.

        Runs the judgement of `verify approval --release VERSION`; if the release is not
        fully signed it writes nothing and exits 1. Otherwise `approval-sheet` lists the
        manifest and approvers list hashes, and for each document its hashes and every
        signature over it: signer, roles, time, statement, key and record. A signature made
        without proven presence is marked. The records under DHF/approvals stay the evidence.

        --out-dir must hold the release's evidence: its `evidence-manifest.json` and every
        file it lists must match the evidence hash the manifest records, or nothing is written.
        """
        from medharness.services.approval_sheet import build_sheet  # noqa: PLC0415

        result = build_sheet(ctx.obj["dhf"], version, out_dir, doc_format=doc_format, since_ref=since_ref)
        summary = (f"No approval sheet written for release {version}." if result["errors"]
                   else f"OK build approvals {version}: {result['path']}.")
        click.echo(json.dumps({"passed": not result["errors"], "summary": summary, **result}))
        for warning in result["warnings"]:
            click.echo(f"WARN [approvals] {warning}", err=True)
        for err in result["errors"]:
            click.echo(f"FAIL [approvals] {err}", err=True)
        click.echo(summary, err=True)
        if result["errors"]:
            sys.exit(1)

    @build.command("validation")
    @click.option("--out-dir", required=True, type=click.Path(file_okay=False, path_type=Path),
                  help="Where to write validation-report.html (or .pdf).")
    @click.option("--doc-format", type=click.Choice(["html", "pdf"]), default="html",
                  show_default=True, help="Format of the report. PDF needs medharness[docs] plus cairo/pango.")
    @click.option("--jobs", type=click.IntRange(min=1), default=None, metavar="N",
                  help="Cases to run at the same time, each in a worker process; 1 runs them one after another. "
                       "Default: the number of CPUs, at most 8.")
    def build_validation(out_dir, doc_format, jobs) -> None:
        """Validate this installation: run the shipped validation set and write a report to file.

        Each case runs the CLI against a scratch project in a temporary directory, never
        the DHF of --dhf, and checks a test point of a high-risk requirement. The report
        also checks the installed files against the release, the installed dependencies
        against the versions the release was tested with, and records the environment.
        Exits 1 unless the result is `passed`: a point that failed, a modified install,
        or a point that could not run (a missing tool, a build with no release record).
        """
        from medharness.services.validation import build_validation as run, default_jobs  # noqa: PLC0415

        report = run(out_dir, doc_format, jobs or default_jobs())
        points = [p for r in report["requirements"] for p in r["points"]]
        points_passed = sum(p["status"] == "passed" for p in points)
        written = f" in {report['path']}" if report["path"] else "; no report was written"
        summary = (f"{report['result'].upper()} build validation: {points_passed} of {len(points)} test point(s) "
                   f"passed{written}.")
        passed = report["result"] == "passed" and bool(report["path"])
        click.echo(json.dumps({"passed": passed, "summary": summary,
                               **{key: report[key] for key in ("result", "path", "errors")}}))
        for err in report["errors"]:
            click.echo(f"{'FAIL' if report['result'] == 'failed' else 'WARN'} [validation] {err}", err=True)
        click.echo(summary, err=True)
        if not passed:
            sys.exit(1)

    @build.command("soup")
    @click.option("--dependency-file", "dependency_files", multiple=True,
                  type=click.Path(exists=True, dir_okay=False, path_type=Path),
                  metavar="PATH", help="Dependency file to read (repeatable). Auto-discovers when omitted.")
    @click.pass_context
    def build_soup(ctx, dependency_files) -> None:
        """Reconcile SOUP items from the project's dependency manifests.

        IEC 62304 §8.1.2 wants the SOUP a release ships to be the SOUP it
        documents. A package in a lockfile with no SOUP item is an undocumented
        component; a SOUP item no manifest resolves is a record of something that
        no longer ships. A drifted version is set on the item; an item that is not
        shipped is reported and left for a CR to remove.
        """
        from medharness.services.soup_sync import sync_soup_items

        result = sync_soup_items(ctx.obj["dhf"], list(dependency_files))
        summary = (f"{'FAIL' if result['errors'] else 'OK'} build soup: {len(result['created'])} created, "
                   f"{len(result['updated'])} updated, {len(result['not_shipped'])} not shipped, "
                   f"{result['packages_found']} package(s) read.")
        click.echo(json.dumps({"passed": not result["errors"], "summary": summary, **result}))
        click.echo(summary, err=True)
        for warning in result["warnings"]:
            click.echo(f"  WARN: {warning}", err=True)
        for err in result["errors"]:
            click.echo(f"  FAIL: {err}", err=True)
        if result["errors"]:
            sys.exit(1)
