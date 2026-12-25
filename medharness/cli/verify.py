"""`verify` — check a change against the DHF and the working tree. Never GitHub."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import click

from medharness.cli.options import collect_junit_paths, junit_option
from medharness.cli.output import details, emit, render_envelope
from medharness.services.verify_dhf import ci_structural_gate
from medharness.services.verify_tests import ci_test_coverage_gate

#: Warnings every item of a new project gets: what they say of several items, and the field data that fixes one.
_PER_ITEM = {
    "verification": ("have no `verification_criteria`", '{"verification_criteria": "<how this is verified>"}'),
    "title": ("have no title", '{"title": "<what it is, in a few words>"}'),
    "placeholder": ("still hold placeholder text", '{"<field>": "<the real text>"}'),
}


def _together(findings: list[dict], dhf: str) -> list[dict]:
    """The findings to print, with three or more warnings of a `_PER_ITEM` kind as one."""
    shown: list[dict] = []
    for finding in findings:
        kind = finding["kind"]
        same = [f for f in findings if f["kind"] == kind and f["severity"] == "warning"] if kind in _PER_ITEM else []
        if len(same) < 3 or finding["severity"] != "warning":
            shown.append(finding)
        elif finding is same[0]:
            says, data = _PER_ITEM[kind]
            ids = ", ".join(f["field"].split(".")[0] for f in same)
            shown.append({**finding, "issue": f"{len(same)} items {says}: {ids}",
                          "fix": f"for each, medharness --dhf {dhf} item update <ID> --data '{data}'"})
    return shown


def register(main):
    verify = main.commands["verify"]

    @verify.command("dhf")
    @click.option("--strict", is_flag=True, default=False,
                  help="Fail on what is otherwise only a warning: an item with no downstream "
                       "coverage, placeholder text in a text field, and a completed CR that lacks "
                       "a field its type requires of one.")
    @click.pass_context
    def verify_dhf(ctx: click.Context, strict: bool) -> None:
        """Check the DHF holds together: schema, links, cycles, coverage.

        Always blocking: schema errors, required-traceability failures, dangling
        links (a link whose target ID does not exist), and links to a type the
        field does not accept.

        Advisory by default: coverage gaps, a text field that is still a
        placeholder (TBD, the starter items' "Replace with your own"), and a
        completed CR that lacks a field its type requires of one — pass
        --strict to enforce.

        Never blocking, even under --strict: `[blind]` warnings, the parts of this project
        `verify impact` cannot see — code no MODULE's `paths` owns, a module no design item
        links to, a design item's `paths` that no module owns or that do not exist, items linked to nothing, a type outside every chain, `impact_depth: 0` — and
        `[follow-up]` warnings, a completed CR's `follow_up` dimension that no CR lists under
        `follows_up`.
        """
        effective_dhf = ctx.obj["dhf"]
        result = ci_structural_gate(dhf_path=effective_dhf,
                                     strict=strict)
        emit(result)
        r = details(result)["results"]
        if r["schema"]["passed"]:
            click.echo(f"PASS [schema]: {r['schema'].get('item_count', 0)} items valid", err=True)
        for c in r.get("traceability", {}).get("coverage", []):
            if c["passed"]:
                click.echo(f"PASS [coverage] {c['parent_type']}→{c['child_type']}: "
                           f"{c['covered']}/{c['total']} covered", err=True)
        findings = details(result)["findings"]
        for finding in _together(findings, shlex.quote(str(effective_dhf))):
            label = "FAIL" if finding["severity"] == "error" else "WARN"
            click.echo(f"{label} [{finding['kind']}] {finding['issue']}", err=True)
            click.echo(f"    Fix: {finding['fix']}", err=True)
        if any(f["kind"] == "coverage" and f["severity"] == "warning" for f in findings):
            click.echo("    Coverage gaps are advisory only — pass --strict to block the build on them.", err=True)
        click.echo(result["summary"], err=True)
        if not result["passed"]:
            raise click.exceptions.Exit(1)

    @verify.command("tests")
    @junit_option("JUnit XML results: a file, or a directory searched for *.xml (repeatable). "
                  "Required, except with --cr when none of the CR's affected_items "
                  "is a requirement verified by Test or with no method declared. "
                  "Produce it with `pytest --junit-xml=test-results/junit.xml`; link a test with "
                  "@pytest.mark.dhf_links(\"SRS-001\"), the property medharness.links, or @links:SRS-001 in its name.")
    @click.option("--strict", is_flag=True, default=False,
                  help="Make a requirement with no declared verification_method fail. "
                       "Warns by default, so a project adding the field is not blocked.")
    @click.option("--cr", "cr_id", default=None, metavar="CR_ID",
                  help="The check before closing this CR: judge only the items in its affected_items, as "
                       "under --strict, and require the CR to carry what its type requires of the move "
                       "to completed, whatever state it is in.")
    @click.pass_context
    def verify_tests(ctx: click.Context,
                         junit_paths: tuple[Path, ...],
                         strict: bool = False,
                         cr_id: str | None = None) -> None:
        """Check each requirement is verified by the method it declares.

        A requirement declaring Test needs a passing JUnit case linked to it;
        declared test points each need a covering case.

        With --cr, only the requirements the CR changed are judged, so a CR can be closed on
        what it did. A requirement with no declared method fails there, and so does a CR that lacks
        a field its type requires of the move to completed or is in a state that cannot make it:
        run it before the merge, while the CR is in develop.
        """
        effective_dhf = ctx.obj["dhf"]
        result = ci_test_coverage_gate(dhf_path=effective_dhf,
                                       junit_paths=collect_junit_paths(junit_paths),
                                       strict=strict, cr_id=cr_id, junit_given=junit_paths)
        emit(result)
        rows = details(result)["results"]
        findings = details(result).get("findings", [])
        for message in result.get("warnings") or []:
            click.echo(f"WARN [test-coverage] {message}", err=True)
        for finding in findings:
            click.echo(f"FAIL [test-coverage] {finding['error']}", err=True)
            click.echo(f"    Fix: {finding['fix']}", err=True)
        if not rows:
            # With no rows the envelope is the only place the reason exists.
            shown = {f["error"] for f in findings}
            for message in result.get("errors") or []:
                if message not in shown:
                    click.echo(f"FAIL [test-coverage] {message}", err=True)
        for row in rows:
            if row["passed"]:
                click.echo(f"PASS [test-coverage] coverage: "
                           f"{row['covered']} of {row['total']} {row['type']} covered by a passing test", err=True)
            else:
                click.echo(f"FAIL [test-coverage] coverage: "
                           f"{row['covered']} of {row['total']} {row['type']} covered by a passing test", err=True)
                for uid in row.get("uncovered", []):
                    click.echo(f"      ↳ uncovered: {uid}", err=True)
                    click.echo(f"        Fix: tag a passing test with {uid} — @pytest.mark.dhf_links(\"{uid}\") under pytest, "
                               "with medharness installed in the environment that runs it; elsewhere the JUnit "
                               f"property medharness.links, or @links:{uid} in its name.", err=True)
        for row in details(result).get("testing_points", []):
            if row["passed"]:
                click.echo(
                    f"PASS [test-coverage] {row['req_id']} test points: {row['covered']}/{row['total']} covered",
                    err=True,
                )
            else:
                click.echo(
                    f"FAIL [test-coverage] {row['req_id']} test points: {row['covered']}/{row['total']} covered",
                    err=True,
                )
                for pt in row.get("uncovered", []):
                    click.echo(f"      ↳ uncovered test point: {pt}", err=True)
        click.echo(result["summary"], err=True)
        if not result["passed"]:
            raise click.exceptions.Exit(1)


    @verify.command("impact")
    @click.option("--cr", "cr_id", default=None, metavar="CR_ID",
                  help="The CR whose record of its impact is checked against the branch. "
                       "Omitted, the command only decides whether the branch needs one.")
    @click.option("--since-ref", default=None, metavar="REF",
                  help="What the branch is compared against: its changes since it left this ref. "
                       "Default: the branch origin's HEAD points at, else origin/main; with no remote, local main or master. "
                       "Needs enough history to reach the fork.")
    @click.option("--code-path", "code_paths", multiple=True, metavar="PATH",
                  help="Also require a change to at least one file under PATH (repeatable). "
                       "Omitted, code is not required, so a design-only branch passes.")
    @click.pass_context
    def verify_impact(ctx: click.Context, cr_id: str | None, since_ref: str | None, code_paths: tuple[str, ...]) -> None:
        """Check the CR's record of its impact against the items the branch changed.

        `impact_analysis` must be complete and evidenced (assumptions, anchors, every item
        examined and left alone, why each created item is not an update, a verdict for each of
        nine dimensions), name only items the DHF has, and say nothing false about what changed.
        An item that depends on a changed one, through a typed link in a traceability chain,
        must be changed or listed in `reviewed_items`; `impact_depth` in global.yaml sets how
        many links out (default 1; 0 turns that off). A requirement's parent and a changed
        item's risk controls must be settled the same way. Items that read like an existing one,
        grew by more than 40 lines, or changed wording without their test points are warnings.
        So are one reason given word for word on several dimensions, a branch named for another CR,
        and changed code that reaches a risk control while the CR names no such control or risk.

        The branch's DHF changes must also be exactly the CR's `affected_items`, apart from the CR itself:
        an item the CR lists and the branch leaves alone fails, and so does one the branch changes and
        the CR does not list. A CR that lists nothing on a branch that changes no item means `build plan`
        never ran.

        This is the judgement `build plan` makes before it finishes. A CR that triage rejected
        has no design and is not checked. Compares the working tree, so it runs before anything
        is committed as well as in CI. Needs a reachable `--since-ref`.

        Without `--cr`, it fails when the branch changes a DHF item (other than a CR or release) or a file
        a MODULE's `paths` owns, since that change has to name its CR, and passes otherwise, with a warning when there was nothing to compare.
        """
        from medharness.services.verify_impact import verify_impact as run  # noqa: PLC0415

        dhf_path: Path = ctx.obj["dhf"]
        payload = run(dhf_path.resolve().parent, dhf_path, cr_id, since_ref=since_ref, code_paths=code_paths)
        emit(payload)
        for warning in payload.get("warnings") or []:
            click.echo(f"WARN [impact] {warning}", err=True)
        if payload["passed"]:
            click.echo(f"PASS [impact] {payload['summary']}" if cr_id is None
                       else f"PASS [impact] {cr_id}: its impact record holds for the branch.", err=True)
            return
        last_fix = None
        for finding in details(payload).get("findings", []):
            click.echo(f"FAIL [impact] {finding['issue']}", err=True)
            if finding["fix"] != last_fix:
                click.echo(f"    Fix: {finding['fix']}", err=True)
            last_fix = finding["fix"]
        if to_record := details(payload).get("to_record"):
            click.echo(f"\n{to_record}\n", err=True)
        click.echo(payload["summary"], err=True)
        raise click.exceptions.Exit(1)

    @verify.command("approval")
    @click.option("--since-ref", default=None, metavar="REF",
                  help="What the branch is compared against: its changes since it left this ref. "
                       "Default: the branch origin's HEAD points at, else origin/main; with no remote, local main or master. "
                       "Needs enough history to reach the fork.")
    @click.option("--release", "release", default=None, metavar="VERSION",
                  help="Also check that release VERSION is signed: every document of its manifest by the role "
                       "that owns it, the release by the release role, and the manifest still matches the DHF.")
    @click.pass_context
    def verify_approval(ctx: click.Context, since_ref: str | None, release: str | None) -> None:
        """Check the approval log is sound and, with --release, that the release is signed.

        Always checks every signature against `DHF/config/approvers.yaml`, that each signer holds
        the roles the record claims, that approvals are only ever added, and that a change to the
        approvers list is approved by someone on the list as it was before. It never asks for a
        signature by itself, except of a release whose REL reached `released` on this branch.
        A signature made without a proven touch of the key warns.
        Without an approvers list it fails: no approval could be checked. A project that does not
        sign releases does not run it.

        With --release, each document in `DHF/releases/VERSION/manifest.yaml` whose type has a role
        (`approval_roles` in global.yaml) needs a signature from that role over its current hash,
        the release needs one from `release_role`, and an item edited since the manifest was
        written fails here: rerun `build release`.

        Compares the working tree, so it runs before anything is committed as well as in CI. Needs a reachable
        `--since-ref`.
        """
        from medharness.services.verify_approval import approval_gate  # noqa: PLC0415

        result = approval_gate(ctx.obj["dhf"], since_ref=since_ref, release=release)
        emit(result)
        render_envelope(result, "approval")
        click.echo(result["summary"], err=True)
        if not result["passed"]:
            raise click.exceptions.Exit(1)

    @verify.command("soup")
    @click.option("--dependency-file", "dependency_files", multiple=True,
                  type=click.Path(exists=True, dir_okay=False, path_type=Path),
                  metavar="PATH",
                  help="Dependency file to compare the register against (repeatable). "
                       "Auto-discovers when omitted.")
    @click.option("--strict", is_flag=True, default=False,
                  help="Make an undocumented or misversioned component fail the gate. "
                       "Warns by default, so a project backfilling its register is not blocked.")
    @click.option("--on-unreachable", type=click.Choice(["fail", "warn"]), default="fail",
                  help="Behaviour when osv.dev is unreachable. 'warn' keeps the gate "
                       "passing for air-gapped or proxy-restricted pipelines.")
    @click.pass_context
    def verify_soup(
        ctx: click.Context,
        dependency_files: tuple[Path, ...],
        strict: bool,
        on_unreachable: str,
    ) -> None:
        """Check the SOUP register matches what ships, and is not known-vulnerable.

        Compares the register against the dependency manifests, then each item
        against the OSV database. A package in a manifest with no SOUP item, or
        at a different version, warns unless --strict is passed.

        SOUP items must have an 'ecosystem' field (e.g. PyPI, npm) to be checked.
        Exits non-zero if any unresolved vulnerabilities are found.

        A vulnerability the team has assessed can be recorded on the SOUP item so it
        no longer blocks, per IEC 62304 §8.1.2 — both 'id' and 'rationale' are required:

            accepted_vulns:
              - id: GHSA-xxxx-yyyy-zzzz
                rationale: "Affected API is not reachable from our code paths."
              - ids: [CVE-2026-0001, CVE-2026-0002]
                rationale: "Kernel headers only; the product never runs this kernel."

        Newly published vulnerabilities still block, because acceptance is per-ID.

        Outputs structured JSON to stdout; human-readable messages to stderr.
        """
        from medharness.services.verify_soup import soup_gate

        effective_dhf = ctx.obj["dhf"]
        result = soup_gate(effective_dhf, on_unreachable=on_unreachable,
                           dependency_files=list(dependency_files), strict=strict)
        emit(result)

        for entry in details(result).get("accepted", []):
            click.echo(
                f"ACCEPTED [soup-vuln] {entry['soup_id']} ({entry['name']}@{entry['version']}): "
                f"{entry['vuln_id']} — {entry['rationale']}",
                err=True,
            )

        render_envelope(result, "soup-vuln")
        if details(result).get("drift", {}).get("undocumented") or \
                details(result).get("drift", {}).get("misversioned"):
            click.echo(f"    Fix: medharness --dhf {shlex.quote(str(ctx.obj['dhf']))} build soup, then commit. "
                       "Pass --strict to block the build on this.", err=True)
        click.echo(result["summary"], err=True)
        if not result["passed"]:
            raise click.exceptions.Exit(1)
