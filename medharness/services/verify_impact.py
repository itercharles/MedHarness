"""`verify impact`: whether a CR's record of its impact holds for the branch that carries it.

`build plan` writes `impact_analysis`, `reviewed_items` and `affected_risk_items` onto the CR and checks them
before it finishes; this runs the same judgement on whatever is on the machine, so an agent that wrote them
itself, or a person, finds out before CI does. It also holds the branch to the CR's `affected_items`, both ways,
which `build plan` cannot: it writes that list from the branch afterwards.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from dhfkit.store import open_store
from medharness.services import design_validation, git
from medharness.services.impact import owns, module_reach
from medharness.services.envelope import envelope_from
from medharness.services.impact import owners_beside
from medharness.services.impact_update import as_command, proposed_update, unowned_files


def _failed(cr_id: str | None, since_ref: str, summary: str, field: str, issue: str, fix: str) -> dict:
    return envelope_from("verify impact", {
        "cr_id": cr_id, "since_ref": since_ref, "passed": False, "summary": summary,
        "errors": [issue], "findings": [{"field": field, "issue": issue, "fix": fix}],
    })


def judge_branch(
    cr_id: str,
    cr_item: dict,
    dhf_item_changes: dict[str, list[str]],
    code_changes: dict[str, list[str]],
    *,
    since_ref: str,
    dhf: str,
    code_paths: tuple[str, ...] = (),
) -> list[dict]:
    """What the branch does that the CR's `affected_items` does not say, and the reverse.

    The two change sets are ``{created, updated, deleted}``: item ids and file paths. The CR itself
    is exempt from listing itself. With ``code_paths``, at least one file under them must have changed.
    """
    findings: list[dict] = []
    if code_paths and not any(code_changes[bucket] for bucket in ("created", "updated", "deleted")):
        findings.append({
            "field": "code_branch",
            "issue": f"code: no product code changes found under {', '.join(code_paths)} since {since_ref}.",
            "fix": "Add the implementation changes on the same branch before opening a PR.",
        })

    changed = {uid for bucket in ("created", "updated", "deleted") for uid in dhf_item_changes[bucket]}
    promised = set(cr_item.get("affected_items") or [])
    if unchanged := sorted(promised - changed):
        findings.append({
            "field": "dhf_branch",
            "issue": f"{cr_id}: lists {', '.join(unchanged)} in affected_items, "
                     f"but the branch does not change {'it' if len(unchanged) == 1 else 'them'} since {since_ref}.",
            "fix": "Make the change the CR proposed, or update affected_items to match what this CR actually touches. "
                   "If the branch is for another CR, pass that one with --cr.",
        })
    elif not promised and not changed:
        findings.append({
            "field": "dhf_branch",
            "issue": f"{cr_id}: no DHF item YAML changes found on the branch since {since_ref}, "
                     f"and it lists no affected_items to check against.",
            "fix": "Change the items the CR affects, on a branch of its own (develop/CR-NNN). Work already committed on "
                   f"{since_ref} is not seen: name the commit before it with --since-ref.",
        })
    if unlisted := sorted(changed - promised - {cr_id}):
        findings.append({
            "field": "dhf_branch",
            "issue": f"{cr_id}: the branch changes {', '.join(unlisted)} since {since_ref}, "
                     f"which it does not list in affected_items.",
            "fix": f"Add them: medharness --dhf {dhf} item update {cr_id} --data "
                   f"'{json.dumps({'affected_items': sorted((changed | promised) - {cr_id})})}' "
                   f"— or revert the changes this CR should not make.",
        })
    return findings


_NAME_THE_CR = ("Name the CR this belongs to: run on a branch ending in its ID (develop/CR-NNN) and pass "
                "--cr CR-NNN, or open one with `medharness --dhf {dhf} item create --type CR`.")


def _needing_a_cr(store, repo_root: Path, dhf_path: Path, since_ref: str) -> tuple[list[str], list[str]]:
    """The items and the module-owned files the branch changes, which a CR has to account for."""
    exempt = {dt.code for dt in store.config.doc_types if dt.role in ("change_request", "release")}
    changes = git.collect_dhf_item_changes(repo_root, since_ref, dhf_path)
    items = sorted({uid for bucket in changes.values() for uid in bucket
                    if (dt := store.config.doc_type_of(uid)) is None or dt.code not in exempt})
    owned = [e for m in module_reach(store.list_items(), store.config).values() for e in m["paths"]]
    files = [path for path in git.collect_code_changes(repo_root, since_ref, dhf_path)
             if any(owns(e, path) for e in owned)]
    return items, files


def _without_releases(store, cr_item: dict, changes: dict[str, list[str]]) -> dict[str, list[str]]:
    """The changed items less the release records, which no CR has to account for; one the CR lists stays."""
    releases = {dt.code for dt in store.config.doc_types if dt.role == "release"}
    listed = set(cr_item.get("affected_items") or [])
    return {bucket: [uid for uid in ids if uid in listed or (dt := store.config.doc_type_of(uid)) is None or dt.code not in releases]
            for bucket, ids in changes.items()}


def _list(names: list[str], limit: int = 5) -> str:
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _verify_without_cr(repo_root: Path, dhf_path: Path, since_ref: str, store) -> dict:
    try:
        items, files = _needing_a_cr(store, repo_root, dhf_path, since_ref)
    except git.DiffUnavailable as exc:
        return _failed(None, since_ref, f"Could not read the diff against {since_ref}.", "diff_unavailable",
                       f"diff: could not diff against {since_ref}: {exc}.",
                       git.how_to_reach(repo_root, since_ref))
    if not items and not files:
        level = git.head(repo_root) == git.commit_of(repo_root, since_ref) and not git.dirty_paths(repo_root)
        return envelope_from("verify impact", {
            "cr_id": None, "since_ref": since_ref, "passed": True,
            "summary": (f"Nothing to check: there is no change since {since_ref}. Work already committed on it is not seen."
                        if level else "No change on this branch needs a CR."), "errors": [],
            "warnings": [f"branch: nothing was compared, as there is no change since {since_ref}. If the work is already "
                         f"committed on it, name the commit before it with --since-ref."] if level else [],
        })
    changed = "; ".join(part for part in (
        f"DHF items {_list(items)}" if items else "", f"files {_list(files)}" if files else "") if part)
    what = " and ".join(part for part in ("the DHF" if items else "", "code a module owns" if files else "") if part)
    return _failed(None, since_ref, f"The branch changes {what} since {since_ref} and names no CR.",
                   "cr", f"branch: changes {changed} since {since_ref}, and names no CR.", _NAME_THE_CR.format(dhf=shlex.quote(str(dhf_path))))


def verify_impact(repo_root: Path, dhf_path: Path, cr_id: str | None, *, since_ref: str | None = None,
                  code_paths: tuple[str, ...] = ()) -> dict:
    since_ref = git.resolve_since_ref(repo_root, since_ref)
    store = open_store(dhf_path)
    if not store.tracks_files:
        return envelope_from("verify impact", {
            "cr_id": cr_id, "since_ref": since_ref, "passed": False,
            "summary": f"{cr_id or 'the branch'}: the items are not files in Git, so there is no diff to check.",
            "errors": [f"diff: {git.FILES_IN_GIT.format(command='verify impact', store=store.store_type)}"],
        })
    if cr_id is None:
        return _verify_without_cr(repo_root, dhf_path, since_ref, store)
    cr_item = store.get_item(cr_id)
    if cr_item is None:
        return _failed(cr_id, since_ref, f"{cr_id}: not in the DHF.", "cr_item",
                       f"{cr_id}: not in the DHF.", f"Create {cr_id}, or name the CR the branch is for.")
    try:
        changed = _without_releases(store, cr_item, git.collect_dhf_item_changes(repo_root, since_ref, dhf_path))
        code_changed = git.collect_code_changes(repo_root, since_ref, dhf_path)
        code_changes = git.collect_path_changes(repo_root, since_ref, *code_paths) if code_paths else {
            "created": [], "updated": [], "deleted": [],
        }
    except git.DiffUnavailable as exc:
        return _failed(
            cr_id, since_ref, f"{cr_id}: could not read the diff against {since_ref}.", "diff_unavailable",
            f"diff: could not diff against {since_ref}: {exc}.",
            git.how_to_reach(repo_root, since_ref),
        )

    findings = [
        *([] if design_validation.triage_rejected(cr_item)
          else judge_branch(cr_id, cr_item, changed, code_changes, since_ref=since_ref, dhf=shlex.quote(str(dhf_path)),
                        code_paths=code_paths)),
        *design_validation.impact_findings(dhf_path, cr_id, changed, code_changed),
    ]
    warnings = [
        *design_validation.check_branch_names_the_cr(store.config, git.current_branch(repo_root), cr_id),
        *design_validation.check_shared_dimension_reasons(cr_item),
        *design_validation.check_verification_quality(dhf_path, changed),
        *design_validation.check_near_duplicates(dhf_path, changed),
        *design_validation.check_risk_controls_above(dhf_path, cr_id, changed),
        *design_validation.check_risk_controls_of_code(dhf_path, cr_id, changed, code_changed),
        *design_validation.check_code_ahead(dhf_path, cr_id, changed, code_changed),
        *design_validation.check_designs_beside_the_change(dhf_path, changed, code_changed),
        *design_validation.check_designs_that_mention_code(dhf_path, cr_id, changed, code_changed),
        *design_validation.check_reach_the_branch_removed(repo_root, dhf_path, cr_id, since_ref, changed, code_changed),
        *design_validation.check_large_edits(repo_root, since_ref, dhf_path),
        *design_validation.check_test_points_follow_requirements(repo_root, dhf_path, since_ref),
    ]
    return envelope_from("verify impact", {
        "cr_id": cr_id,
        "since_ref": since_ref,
        "passed": not findings,
        "summary": f"{cr_id}: {len(findings)} finding(s) in its impact record since {since_ref}.",
        "errors": [f["issue"] for f in findings],
        "warnings": [w["message"] for w in warnings],
        "findings": findings,
        "to_record": _to_record(store, dhf_path, cr_item, changed, code_changed) if findings else "",
    })


def _to_record(store, dhf_path: Path, cr_item: dict, changed: dict[str, list[str]], code_changed: list[str]) -> str:
    """The rest of the findings as one update a person completes, so they are not met one run at a time."""
    if design_validation.triage_rejected(cr_item):
        return ""
    parts = []
    if update := proposed_update(store, cr_item, changed, code_changed):
        parts.append("To record all of it at once: first edit the items that do have to change and run this again. "
                     "Then replace every TODO, and run\n" + as_command(dhf_path, cr_item["id"], update))
    root, items = dhf_path.resolve().parent, store.list_items()
    if files := [path for path in unowned_files(store, cr_item, changed, code_changed)
                 if not owners_beside(root, items, store.config, path)]:
        paths = json.dumps([*store.config.unowned_paths, *files])
        parts.append(f"If a changed file is not described by any design, such as a build script, exempt it in {dhf_path}/config/global.yaml. "
                     f"Leave product code out: it needs a MODULE. This replaces the default list; a directory ends in \"/\":\nunowned_paths: {paths}")
    return "\n\n".join(parts)
