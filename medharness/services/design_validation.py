"""Deterministic post-design validation.

Runs structural checks against the DHF state, returning a list of structured
error dicts suitable for assembling a fix-only LLM prompt.

Checks:
- Schema validity of all DHF items
- Required traceability rules, coverage gaps
- verification_criteria present on verifiable items touched by `build plan`
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

import yaml

from dhfkit.exceptions import DHFDataError, ValidationError
from dhfkit.store import open_store
from medharness.services.verify_dhf import ci_structural_gate, parent_repeats, repeat_fix, repeat_message



def _verifiable_types(dhf_path: Path) -> frozenset[str]:
    return frozenset(open_store(dhf_path).config.requirement_types())

_VAGUE_VC_PHRASES: frozenset[str] = frozenset({
    "works correctly",
    "behaves as expected",
    "behaves correctly",
    "functions properly",
    "functions correctly",
    "operates correctly",
    "operates as expected",
    "as expected",
    "should work",
    "is correct",
    "properly implemented",
    "implemented correctly",
})

def cascade_children(config) -> dict[str, list[str]]:
    """Parent type code → the child type codes a parent `build plan` creates must get.

    Read from the project's `traceability_matrices`. A type is a parent when it sits
    below the head of some chain: the head is where requirements enter, written by
    people, so a head with nothing under it yet is not a gap `build plan` left.
    """
    from medharness.services.traceability import coverage_matrices

    chains = [m.path for m in coverage_matrices(config)]
    below = {code for chain in chains for code in chain[1:]}
    children: dict[str, list[str]] = {}
    for chain in chains:
        for parent, child in zip(chain, chain[1:]):
            if parent in below and child not in children.setdefault(parent, []):
                children[parent].append(child)
    return children


def _fix_pass_owns(finding: dict) -> bool:
    """What blocks `verify dhf`, and the uncovered items a design closes.

    The project's config is not the run's to change; a warning that never blocks is not the
    run's to clear: it may be another CR's, such as an open follow-up.
    """
    return (finding["severity"] == "error" and finding["kind"] != "cr-fields") or finding["kind"] == "coverage"


def triage_rejected(cr_item: dict | None) -> bool:
    """Whether triage turned the CR down: it stops at Step 2 and produces no cascade to check."""
    triage = (cr_item or {}).get("triage_result")
    return isinstance(triage, dict) and triage.get("verdict") == "rejected"


def cr_triage_rejection(dhf_path: Path, cr_id: str) -> str | None:
    """The reason triage gave for turning the CR down, or None when it did not."""
    cr_item = open_store(dhf_path).get_item(cr_id)
    if not triage_rejected(cr_item):
        return None
    return str(cr_item["triage_result"].get("notes") or "").strip() or "no reason was recorded"


def _validate_schema_and_traceability(dhf_path: Path, *, require_readable: bool = False) -> list[dict]:
    """What `verify dhf` would fail on or call a gap, as the fix pass needs it.

    The findings are `verify dhf`'s own (`structural_findings`), so what `build plan` calls
    clean cannot fail there afterwards. A missing `verification_criteria` is judged
    separately, on the items this run changed.
    """
    try:
        gate = ci_structural_gate(dhf_path, strict=False)
    except (FileNotFoundError, ValidationError, ValueError, yaml.YAMLError) as exc:
        if require_readable:
            raise DHFDataError(str(exc)) from exc
        return [{
            "field": "schema",
            "issue": f"schema: the DHF could not be read: {exc}",
            "fix": f"Inspect {dhf_path}/items/ for malformed YAML and fix the offending file.",
        }]
    findings = gate["details"]["findings"]
    if require_readable:
        results = gate["details"]["results"]
        if unchecked := results.get("verification_gaps_error") or results.get("traceability_error"):
            raise DHFDataError(unchecked)
    return [
        {"field": f["field"], "issue": f["issue"], "fix": f["fix"]}
        for f in findings
        if _fix_pass_owns(f)
    ]


def _list_items(dhf_path: Path, field: str) -> tuple[list[dict], list[dict]]:
    try:
        return open_store(dhf_path).list_items(), []
    except (FileNotFoundError, ValidationError, ValueError, yaml.YAMLError) as exc:
        return [], [{
            "field": field,
            "issue": f"items: could not enumerate the DHF items to verify expectations: {exc}",
            "fix": f"Run `medharness --dhf {shlex.quote(str(dhf_path))} item list` locally to debug.",
        }]


def _item_has_verification_criteria(item: dict | None) -> bool:
    return bool(str((item or {}).get("verification_criteria") or "").strip())


def _validate_cascade_completeness(
    created_ids: list[str],
    by_id: dict[str, dict],
    config,
) -> list[dict]:
    """Check that newly created parent-tier items have at least one child-tier
    item anywhere in the current DHF that links back to them.

    Searches by_id (the full post-`build plan` DHF state) rather than only the
    items touched in this run, so that child items created or updated in the same
    `build plan` pass are found regardless of how the caller bucketed them.
    """
    from medharness.services.traceability import link_targets

    errors: list[dict] = []
    cascade = cascade_children(config)

    for uid in created_ids:
        doc_type = config.doc_type_of(uid)
        child_codes = cascade.get(doc_type.code) if doc_type else None
        if not child_codes or by_id.get(uid) is None:
            continue
        parent_type = doc_type.code
        child_prefixes = tuple(dt.prefix for dt in (config.get_doc_type(c) for c in child_codes) if dt)

        covered = any(
            cid.startswith(child_prefixes) and uid in link_targets(item, config, parent_type)
            for cid, item in by_id.items()
        )
        if not covered:
            errors.append({
                "field": f"cascade.{uid}",
                "issue": (
                    f"{uid}: a {parent_type} created by `build plan`, but no "
                    f"{' or '.join(child_codes)} item in the DHF links back to it."
                ),
                "fix": (
                    f"Create a {' or '.join(child_codes)} item that links to '{uid}', "
                    "or confirm this tier is explicitly out of scope for this CR."
                ),
            })
    return errors


def validate_dhf_structure(dhf_path: Path, *, require_readable: bool = False) -> list[dict]:
    """Run schema and traceability checks only — no item-level or reconciliation logic.

    Used as a pre-flight inside `build code` to surface structural DHF gaps
    before the LLM runs, without triggering false positives from reconciliation
    checks that require a non-empty created_ids list. If require_readable is set,
    failing to read the DHF raises rather than returning a gap for the model to fix.
    """
    return _validate_schema_and_traceability(dhf_path, require_readable=require_readable)


def _check_cr_workflow_fields(dhf_path: Path, cr_id: str) -> list[dict]:
    """Report a CR that cannot be read or is not in the DHF, so `build plan` has something to work on."""
    try:
        cr_item = open_store(dhf_path).get_item(cr_id) or {}
    except Exception as exc:  # noqa: BLE001 — reported, not swallowed
        return [{
            "field": "cr_item",
            "issue": f"CR item '{cr_id}' could not be read: {exc}",
            "fix": f"Check that {cr_id} exists in the DHF.",
        }]

    if not cr_item:
        return [{
            "field": "cr_item",
            "issue": f"CR item '{cr_id}' is not in the DHF.",
            "fix": f"Create {cr_id} before running `build plan`.",
        }]

    return []


def validate_generate_dhf(
    cr_id: str,
    dhf_path: Path,
    changed_items: dict[str, list[str]] | None,
    code_changed: list[str] | None = None,
) -> list[dict]:
    """Validate `build plan` output without relying on a spec artifact.

    ``changed_items`` is None when the diff could not be read: only the checks that need no diff run.
    """
    errors = _validate_schema_and_traceability(dhf_path)
    errors.extend(_check_cr_workflow_fields(dhf_path, cr_id))
    if changed_items is None:
        return errors

    listed_items, item_errors = _list_items(dhf_path, "changed_items")
    errors.extend(item_errors)
    by_id = {item["id"]: item for item in listed_items}

    created_ids: list[str] = []
    seen_created: set[str] = set()
    for uid in changed_items.get("created", []):
        if uid not in seen_created:
            seen_created.add(uid)
            created_ids.append(uid)

    seen: set[str] = set()
    ordered_changed_ids: list[str] = []
    for bucket in ("created", "updated"):
        for uid in changed_items.get(bucket, []):
            if uid in seen:
                continue
            seen.add(uid)
            ordered_changed_ids.append(uid)

    verifiable = _verifiable_types(dhf_path)
    for idx, uid in enumerate(ordered_changed_ids):
        item = by_id.get(uid)
        if item is None:
            errors.append({
                "field": f"changed_items[{idx}]",
                "issue": (
                    f"{uid}: `build plan` reported it as changed, "
                    "but it is not present in the current DHF item list."
                ),
                "fix": (
                    f"Recreate or restore '{uid}', or remove the partial change so the "
                    "branch and DHF state match."
                ),
            })
            continue

        if item.get("type") in verifiable and not _item_has_verification_criteria(item):
            errors.append({
                "field": f"changed_items[{idx}].verification_criteria",
                "issue": (
                    f"{uid}: `build plan` changed this verifiable item, "
                    "but it has no `verification_criteria`."
                ),
                "fix": (
                    f"Update '{uid}' and add a `verification_criteria` field "
                    "with a measurable pass/fail criterion."
                ),
            })

    config = open_store(dhf_path).config
    # The whole-DHF warning is advisory; on the items this run wrote, a repeat is the run's to fix.
    for r in parent_repeats(listed_items, config, only=set(ordered_changed_ids)):
        errors.append({"field": f"{r['id']}.content", "issue": repeat_message(r),
                       "fix": repeat_fix(r, f"medharness --dhf {shlex.quote(str(dhf_path))} item update")})
    errors.extend(_validate_cascade_completeness(created_ids, by_id, config))
    errors.extend(impact_findings(dhf_path, cr_id, changed_items, code_changed))
    return errors


def impact_findings(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]],
                    code_changed: list[str] | None = None) -> list[dict]:
    """What the CR's record of its impact leaves wrong or unsaid about the items its branch changed.

    The one judgement `verify impact` and `build plan` share: dependents of a changed item nobody
    settled, code no module owns or whose module's items nobody settled, and an `impact_analysis`
    that is malformed, unevidenced or silent about what changed.
    """
    store = open_store(dhf_path)
    items = store.list_items()
    by_id = {item["id"]: item for item in items}
    rejected = triage_rejected(by_id.get(cr_id))
    beyond = _changes_beyond(cr_id, changed_items, code_changed or [])
    findings = []
    if rejected and beyond:
        findings.append(_rejected_but_changed(cr_id, beyond))
    findings.extend(_unreviewed_impact(dhf_path, cr_id, changed_items))
    if rejected and not beyond:
        return findings
    return [
        *findings,
        *_unreviewed_code(dhf_path, cr_id, changed_items, code_changed or []),
        *_check_impact_analysis(by_id.get(cr_id), items, store.config, changed_items, shlex.quote(str(dhf_path))),
    ]


def _changes_beyond(cr_id: str, changed_items: dict[str, list[str]], code_changed: list[str]) -> list[str]:
    """What the branch changes besides the CR: items first, then files."""
    items = [uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, []) if uid != cr_id]
    return [*dict.fromkeys(items), *code_changed]


def _rejected_but_changed(cr_id: str, beyond: list[str]) -> dict:
    shown = ", ".join(beyond[:5]) + (f" and {len(beyond) - 5} more" if len(beyond) > 5 else "")
    return {
        "field": "triage_result",
        "issue": f"{cr_id}: marked rejected, but the branch changes {shown}; a rejected CR changes nothing.",
        "fix": f"Revert the changes, or remove the rejection from {cr_id}'s triage_result and record its impact.",
    }


def _unreviewed_impact(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]]) -> list[dict]:
    """Dependents of a changed item that are neither changed nor reviewed."""
    from medharness.services.impact import unreviewed_dependents

    store = open_store(dhf_path)
    unreviewed = unreviewed_dependents(store, store.get_item(cr_id), {
        "created": changed_items.get("created", []), "updated": changed_items.get("updated", []),
        "deleted": changed_items.get("deleted", []),
    })
    return [{
        "field": f"impact.{dependent}",
        "issue": f"{dependent}: depends on {', '.join(origins)}, which this branch changes, "
                 f"but is neither changed nor listed in {cr_id}'s reviewed_items.",
        "fix": f"Update {dependent} to follow the change, or if it needs none add it to {cr_id}'s `reviewed_items`, "
               "with the reason in `impact_analysis.unchanged`.",
    } for dependent, origins in unreviewed.items()]


def _unreviewed_code(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]],
                     code_changed: list[str]) -> list[dict]:
    """Changed code that belongs to no module, or whose module's items are neither changed nor reviewed.

    One finding per folder for the first and one per design item for the second, each naming all it stands for.
    """
    from medharness.services.impact import code_dependents, designs_reached, module_reach, owners_beside

    store = open_store(dhf_path)
    cr_item, items = store.get_item(cr_id), store.list_items()
    modules = module_reach(items, store.config)
    unowned: dict[str, list[str]] = {}
    reached: dict[str, tuple[list[str], list[str], list[str]]] = {}
    for path, unsettled_by in code_dependents(store, cr_item, code_changed, {
        "created": changed_items.get("created", []), "updated": changed_items.get("updated", []),
        "deleted": changed_items.get("deleted", []),
    }).items():
        if "" in unsettled_by:
            unowned.setdefault(path.rpartition("/")[0], []).append(path)
        for name, unsettled in unsettled_by.items():
            for design in designs_reached(modules[name], path) if name else []:
                through = modules[name]["designs"][design]["items"]
                for known, more in zip(reached.setdefault(design, ([], [], [])),
                                       ([path], [name], [uid for uid in unsettled if uid in through])):
                    known.extend(new for new in more if new not in known)
    findings = []
    for folder, paths in unowned.items():
        others = f" (with {', '.join(p.rpartition('/')[2] for p in paths[1:])} in the same folder)" if paths[1:] else ""
        one = not paths[1:]
        beside = owners_beside(dhf_path.resolve().parent, items, store.config, paths[0])
        findings.append({
            "field": f"code.{paths[0]}",
            "issue": f"{paths[0]}: changed{others}, but {'it belongs' if one else 'they belong'} to no module: "
                     f"no MODULE's `paths` matches {'it' if one else 'them'}.",
            "fix": f"{', '.join(beside)} {'owns' if len(beside) == 1 else 'own'} other files in {'its' if one else 'their'} folder: "
                   f"what belongs there too, add to that module's `paths`, or give it a name they match. "
                   "Otherwise exempt it in `unowned_paths`." if beside else
                   f"Add {'it' if one else 'each'} to the `paths` of the MODULE whose design describes it, creating one if there is none. "
                   "If no design describes it (a test, a tool), exempt it in `unowned_paths`.",
        })
    asked: set[str] = set()
    for design, (paths, owners, unsettled) in sorted(reached.items()):
        left = sorted((uid for uid in unsettled if uid not in asked and (uid == design or uid not in reached)),
                      key=lambda uid: (uid != design, uid))
        asked.update(left)
        if left:
            findings.append({
                "field": f"code.{paths[0]}",
                "issue": f"{paths[0]}: changed{_with_others(paths[1:])}, and through {design} of {', '.join(owners)} it reaches "
                         f"{', '.join(left)}: neither changed nor listed in {cr_id}'s reviewed_items.",
                "fix": f"Update what has to follow the change. Add the rest to {cr_id}'s `reviewed_items`, "
                       "with the reason for each in `impact_analysis.unchanged`.",
            })
    return findings


def check_designs_beside_the_change(dhf_path: Path, changed_items: dict[str, list[str]], code_changed: list[str]) -> list[dict]:
    """Warnings for a changed design item that names none of the changed files of its module: a file it shares may be listed only elsewhere."""
    from medharness.services.impact import module_reach, owns

    try:
        store = open_store(dhf_path)
        modules = module_reach(store.list_items(), store.config)
    except Exception:
        return []
    if store.config.impact_depth < 1:
        return []
    changed = {uid for bucket in ("created", "updated") for uid in changed_items.get(bucket, [])}
    beside: dict[str, list[str]] = {}
    for module in modules.values():
        files = [path for path in sorted(code_changed) if any(owns(e, path) for e in module["paths"])]
        for design in sorted(changed & set(module["designs"])):
            entries = module["designs"][design]["paths"]
            if files and not module["designs"][design]["whole"]:
                beside.setdefault(design, []).extend(files)
                if any(owns(e, path) for e in entries for path in code_changed):
                    beside.pop(design)
                    changed.discard(design)
    return [{
        "code": "design_beside_the_change",
        "field": f"{design}.paths",
        "message": f"{design}: changed, but its `paths` name none of the files changed in its module: "
                   f"{', '.join(files[:5])}{f' and {len(files) - 5} more' if len(files) > 5 else ''}. If it describes one of "
                   f"them too, list that file in {design} as well.",
    } for design, files in beside.items()]


def check_designs_that_mention_code(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]],
                                    code_changed: list[str]) -> list[dict]:
    """Warnings for a design item whose text names a changed file, and that nothing else here asks about."""
    from medharness.services.impact import code_dependents, exempts, mentions, unreviewed_dependents

    try:
        store = open_store(dhf_path)
        items = store.list_items()
    except Exception:
        return []
    config = store.config
    cr_item = next((it for it in items if it["id"] == cr_id), None)
    if cr_item is None or config.impact_depth < 1:
        return []
    asked = {uid for modules in code_dependents(store, cr_item, code_changed, changed_items).values()
             for unsettled in modules.values() for uid in unsettled} | set(unreviewed_dependents(store, cr_item, changed_items))
    settled = ({uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, [])}
               | set(cr_item.get("reviewed_items") or []))
    files = [path for path in sorted(set(code_changed)) if not any(exempts(e, path) for e in config.unowned_paths)]
    warnings = []
    for item in items:
        doc_type = config.doc_type_of(item["id"])
        if doc_type is None or doc_type.role != "design_detail" or item["id"] in asked | settled:
            continue
        text = f"{item.get('title', '')}\n{item.get('content', '')}"
        if named := [path for path in files if mentions(text, path)]:
            warnings.append({
                "code": "design_mentions_code",
                "field": f"{item['id']}.content",
                "message": f"{item['id']}: its text names {named[0]}{_with_others(named[1:])}, which this branch changes, but it is "
                           f"neither changed nor listed in {cr_id}'s reviewed_items. Check that it still holds. If it describes "
                           f"the file, list the file in its `paths`, and a change will reach it from then on.",
            })
    return warnings


def check_reach_the_branch_removed(repo_root: Path, dhf_path: Path, cr_id: str, since_ref: str,
                                   changed_items: dict[str, list[str]], code_changed: list[str]) -> list[dict]:
    """Warnings for an item a changed file reached before the branch changed `paths` or links, and reaches no more.

    The findings read the DHF as the branch leaves it, so a branch could otherwise narrow the check of its own code.
    """
    import yaml

    from medharness.services import git
    from medharness.services.impact import file_reach, module_reach

    store = open_store(dhf_path)
    items, config = store.list_items(), store.config
    if config.impact_depth < 1 or not code_changed:
        return []
    before = {it["id"]: it for it in items if it["id"] not in changed_items.get("created", [])}
    try:
        moved = git.collect_path_changes(repo_root, since_ref, f"{dhf_path.resolve().name}/items/")
        for path in moved["updated"] + moved["deleted"]:
            data = yaml.safe_load(git.file_at_branch_point(repo_root, since_ref, path) or "")
            if isinstance(data, dict):
                before[Path(path).stem] = {**data, "id": Path(path).stem}
    except (git.DiffUnavailable, yaml.YAMLError) as exc:
        return [{"code": "reach_not_compared", "field": "impact.before",
                 "message": f"impact: what the changed code reached before this branch could not be read: {exc}."}]

    def reach(modules: dict[str, dict]) -> dict[str, list[str]]:
        reached: dict[str, list[str]] = {}
        for path in sorted(set(code_changed)):
            for uid in {uid for items_ in file_reach(modules, path).values() for uid in items_}:
                reached.setdefault(uid, []).append(path)
        return reached

    settled = {uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, [])} | {cr_id}
    settled |= set((store.get_item(cr_id) or {}).get("reviewed_items") or [])
    now = reach(module_reach(items, config))
    return [{
        "code": "reach_removed",
        "field": f"impact.{uid}",
        "message": f"{uid}: reached by {paths[0]}{_with_others(paths[1:])} before this branch changed `paths` or links, and by "
                   f"none of the changed files now. If the change to the code concerns it, change it or list it in {cr_id}'s "
                   f"`reviewed_items`.",
    } for uid, paths in sorted(reach(module_reach(list(before.values()), config)).items()) if uid not in now and uid not in settled]


def _with_others(paths: list[str], limit: int = 4) -> str:
    more = f" and {len(paths) - limit} more" if len(paths) > limit else ""
    return f" (with {', '.join(paths[:limit])}{more})" if paths else ""


def check_code_ahead(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]], code_changed: list[str]) -> list[dict]:
    """Warnings for what the code of a changed design item will reach, while none of its module's files has changed yet."""
    from medharness.services.impact import file_reach, module_reach, overlaps, owns

    try:
        store = open_store(dhf_path)
        items = store.list_items()
    except Exception:
        return []
    if store.config.impact_depth < 1:
        return []
    cr_item = next((it for it in items if it["id"] == cr_id), None) or {}
    changed = {uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, [])}
    settled = changed | set(cr_item.get("reviewed_items") or [])
    warnings = []
    modules = module_reach(items, store.config)
    for name, module in modules.items():
        designs = sorted(changed & set(module["designs"]))
        described = [entry for d in designs for entry in module["designs"][d]["paths"]]
        if not module["paths"] or not designs or any(owns(e, path) for e in module["paths"] + described for path in code_changed):
            continue
        reached = {uid for entry in described for items_ in file_reach(modules, entry, overlaps).values() for uid in items_}
        if any(module["designs"][d]["whole"] for d in designs):
            reached |= set(module["reaches"])
        if ahead := sorted(reached - settled):
            warnings.append({
                "code": "code_ahead",
                "field": name,
                "message": f"{name}: {', '.join(designs)} changed and its code has not yet. When it does, this check may also "
                           f"ask about {', '.join(ahead)}. Decide on them now, in {cr_id}'s `reviewed_items`.",
            })
    return warnings


def check_verification_quality(
    dhf_path: Path,
    changed_items: dict[str, list[str]],
) -> list[dict]:
    """Return warning-level quality issues about verification_criteria content.

    Detects vague, non-measurable criteria on changed verifiable items (CRS, SYS, SRS).
    Does not trigger fix passes — caller surfaces these as warnings only.
    """
    try:
        listed = open_store(dhf_path).list_items()
    except Exception:
        return []

    by_id = {item["id"]: item for item in listed}
    seen: set[str] = set()
    warnings: list[dict] = []

    verifiable = _verifiable_types(dhf_path)
    for uid in (*changed_items.get("created", []), *changed_items.get("updated", [])):
        if uid in seen:
            continue
        seen.add(uid)

        item = by_id.get(uid)
        if item is None or item.get("type") not in verifiable:
            continue

        vc = str((item.get("verification_criteria") or "")).strip()
        if not vc:
            continue  # absence is a hard error caught by validate_generate_dhf

        lower = vc.lower()
        matched = next((p for p in _VAGUE_VC_PHRASES if p in lower), None)
        if matched:
            excerpt = vc[:100] + ("..." if len(vc) > 100 else "")
            warnings.append({
                "code": "vague_verification_criteria",
                "field": f"{uid}.verification_criteria",
                "message": (
                    f"{uid}: verification_criteria may be vague (matched '{matched}'). "
                    f"State a measurable outcome, threshold, or pass/fail condition. "
                    f'Current: "{excerpt}"'
                ),
            })

    return warnings


DIMENSIONS = ("product", "requirements", "architecture", "risk", "soup",
              "test", "regulatory", "security", "usability")
VERDICTS = ("required", "not_required", "follow_up")
_IA_KEYS = ("assumptions", "anchors", "unchanged", "created", "dimensions")
_IA_FIX = ("medharness --dhf {dhf} item update {cr} --data '{{\"impact_analysis\": {{"
           "\"assumptions\": [\"how an ambiguity in the CR was resolved\"], "
           "\"anchors\": [{{\"id\": \"SRS-001\", \"evidence\": \"the test or text that shows the change lands here\"}}], "
           "\"unchanged\": [{{\"id\": \"SYS-001\", \"reason\": \"why it still holds after the change\"}}], "
           "\"created\": [], "
           "\"dimensions\": [{{\"dimension\": \"requirements\", \"verdict\": \"required\", "
           "\"reason\": \"what the change does to this dimension\", \"items\": [\"SRS-001\"]}}, ...]}}}}' "
           "— all nine dimensions once each (" + ", ".join(DIMENSIONS) + "), verdict one of "
           + ", ".join(VERDICTS))
# The dimension an item type belongs to, by the type's role; a dimension with no type stays the reviewer's.
_ROLE_DIMENSION = {
    "customer_requirement": "product", "use_case": "product",
    "system_requirement": "requirements", "software_requirement": "requirements",
    "architecture": "architecture",
    "risk": "risk", "risk_control": "risk",
    "soup": "soup",
}
_MIN_WORDS = 3


def dimension_of(uid: str, config) -> str | None:
    """The dimension that must list *uid* when it changes; None when its type has none."""
    doc_type = config.doc_type_of(uid)
    return _ROLE_DIMENSION.get((doc_type.role if doc_type else None) or "")


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _says_nothing(text: str, placeholders: list[re.Pattern]) -> bool:
    return len(text.split()) < _MIN_WORDS or any(p.search(text) for p in placeholders)


def _entries(ia: dict, key: str) -> list[dict]:
    value = ia.get(key)
    return [e for e in value if isinstance(e, dict)] if isinstance(value, list) else []


def impact_analysis_shape_errors(cr_id: str, ia, dhf: str) -> list[dict]:
    """What is wrong with the form of a CR's `impact_analysis`, without reading the DHF."""
    fix = _IA_FIX.format(cr=cr_id, dhf=dhf)
    if not isinstance(ia, dict):
        return [{"field": "impact_analysis",
                 "issue": f"{cr_id}: has no `impact_analysis`: what was assessed across the nine dimensions, and why.",
                 "fix": fix}]
    errors = []

    def err(field: str, issue: str) -> None:
        errors.append({"field": f"impact_analysis.{field}", "issue": f"{cr_id}: {issue}", "fix": fix})

    for key in _IA_KEYS:
        if key not in ia:
            err(key, f"`impact_analysis.{key}` is missing (use [] when there is nothing to say).")
        elif not isinstance(ia[key], list):
            err(key, f"`impact_analysis.{key}` must be a list.")
    for i, text in enumerate(ia.get("assumptions") if isinstance(ia.get("assumptions"), list) else []):
        if not _text(text):
            err(f"assumptions[{i}]", f"assumptions[{i}] must be a non-empty string.")
    for key in ("anchors", "unchanged", "created"):
        for i, entry in enumerate(ia.get(key) if isinstance(ia.get(key), list) else []):
            if not isinstance(entry, dict) or not _text(entry.get("id")):
                err(f"{key}[{i}]", f"{key}[{i}] must be a mapping with an `id`.")
            elif key == "unchanged" and not (isinstance(covers := entry.get("covers", []), list)
                                             and all(_text(uid) for uid in covers)):
                err(f"{key}[{i}]", f"unchanged {entry['id']} `covers` must be a list of IDs.")

    seen: dict[str, int] = {}
    for i, entry in enumerate(ia.get("dimensions") if isinstance(ia.get("dimensions"), list) else []):
        if not isinstance(entry, dict):
            err(f"dimensions[{i}]", f"dimensions[{i}] must be a mapping.")
            continue
        name = entry.get("dimension")
        if name not in DIMENSIONS:
            err(f"dimensions[{i}]", f"dimensions[{i}] names '{name}'; it must be one of {', '.join(DIMENSIONS)}.")
            continue
        seen[name] = seen.get(name, 0) + 1
        if entry.get("verdict") not in VERDICTS:
            err(f"dimensions[{i}]", f"'{name}' has verdict '{entry.get('verdict')}'; use {', '.join(VERDICTS)}.")
        if not _text(entry.get("reason")):
            err(f"dimensions[{i}]", f"'{name}' has no `reason`.")
        items = entry.get("items", [])
        if not isinstance(items, list) or not all(_text(uid) for uid in items):
            err(f"dimensions[{i}]", f"'{name}' `items` must be a list of IDs.")
        follows = entry.get("follows_up", [])
        if not isinstance(follows, list) or not all(_text(uid) for uid in follows):
            err(f"dimensions[{i}]", f"'{name}' `follows_up` must be a list of CR IDs.")
    if isinstance(ia.get("dimensions"), list):
        for name in DIMENSIONS:
            if seen.get(name, 0) != 1:
                err("dimensions", f"dimension '{name}' appears {seen.get(name, 0)} times; each of the nine must appear exactly once.")
    return errors


def check_shared_dimension_reasons(cr_item: dict) -> list[dict]:
    """A warning for each reason given word for word on more than one dimension. An `unchanged` reason may be shared."""
    ia = cr_item.get("impact_analysis")
    sharing: dict[str, list[str]] = {}
    for entry in _entries(ia, "dimensions") if isinstance(ia, dict) and not triage_rejected(cr_item) else []:
        if _text(entry.get("reason")):
            sharing.setdefault(" ".join(entry["reason"].casefold().split()), []).append(str(entry.get("dimension")))
    return [{
        "code": "shared_reason",
        "message": f"{cr_item['id']}: dimensions {', '.join(names)} give the same reason. "
                   f"Say for each what the change does, or does not do, to it.",
    } for names in sharing.values() if len(names) > 1]


def check_branch_names_the_cr(config, branch: str | None, cr_id: str) -> list[dict]:
    """A warning when the branch is named for one CR and another is judged."""
    named = (branch or "").rsplit("/", 1)[-1]
    doc_type = config.doc_type_of(named)
    if (named == cr_id or doc_type is None or doc_type.role != "change_request"
            or not named[len(doc_type.prefix):].isdigit()):
        return []
    return [{
        "code": "branch_names_another_cr",
        "message": f"{cr_id}: the branch is {branch}, which names {named}. Pass --cr {named} if the branch is for that one.",
    }]


def follow_ups(cr_item: dict | None) -> dict[str, str]:
    """The dimensions a CR left to another change, each with its reason."""
    ia = (cr_item or {}).get("impact_analysis")
    dimensions = ia.get("dimensions") if isinstance(ia, dict) else None
    return {d["dimension"]: str(d.get("reason") or "") for d in dimensions or []
            if isinstance(d, dict) and d.get("verdict") == "follow_up" and d.get("dimension")}


def reasoned(ia: dict) -> set[str]:
    """The items an `unchanged` entry gives a reason for: its own, and those it covers."""
    return {uid for entry in _entries(ia, "unchanged") if _text(entry.get("reason"))
            for uid in (entry["id"], *entry.get("covers", []))}


def impact_analysis_closure_errors(cr_item: dict, items: list[dict], config,
                                   changed_items: dict[str, list[str]], dhf: str) -> list[dict]:
    """What a well-formed `impact_analysis` still leaves unsaid about the items this run changed."""
    from medharness.services.impact import described_by

    cr_id = cr_item["id"]
    ia = cr_item["impact_analysis"]
    by_id = {it["id"]: it for it in items}
    follow_up_errors = [
        {"field": f"impact_analysis.dimensions.{entry['dimension']}.follows_up",
         "issue": f"{cr_id}: its {entry['dimension']} dimension follows up {uid}, which has no {entry['dimension']} "
                  f"follow_up to take up.",
         "fix": f"name only a CR whose `{entry['dimension']}` dimension has verdict `follow_up`; "
                "`verify dhf` lists the open ones."}
        for entry in ia.get("dimensions", []) for uid in entry.get("follows_up", [])
        if entry["dimension"] not in follow_ups(by_id.get(uid))]
    changed = [uid for bucket in ("created", "updated") for uid in changed_items.get(bucket, []) if uid != cr_id]
    created = [uid for uid in changed_items.get("created", []) if uid != cr_id]
    affected = set(cr_item.get("affected_items") or []) | set(changed)
    reviewed = set(cr_item.get("reviewed_items") or [])
    risk_items = set(cr_item.get("affected_risk_items") or [])
    errors = follow_up_errors

    def err(field: str, issue: str, fix: str) -> None:
        errors.append({"field": f"impact_analysis.{field}", "issue": f"{cr_id}: {issue}", "fix": fix})

    def update(**fields) -> str:
        return f"medharness --dhf {dhf} item update {cr_id} --data '{json.dumps(fields)}'"

    anchors, unchanged = _entries(ia, "anchors"), _entries(ia, "unchanged")
    created_entries = _entries(ia, "created")
    dimensions = _entries(ia, "dimensions")

    named = [e["id"] for e in (*anchors, *unchanged, *created_entries)]
    named += [i for d in dimensions for i in (d.get("items") or []) if isinstance(i, str)]
    for uid in sorted(set(named) - set(by_id)):
        err("ids", f"`impact_analysis` names {uid}, which is not in the DHF.",
            f"Correct or remove {uid} in `impact_analysis` of {cr_id}.")

    for entry in anchors:
        uid = entry["id"]
        if uid not in affected | reviewed:
            err("anchors", f"anchor {uid} is neither changed nor in `reviewed_items`.",
                f"Change {uid}, or list it in `reviewed_items` with an `unchanged` entry, or drop the anchor.")
        if not _text(entry.get("evidence")):
            err("anchors", f"anchor {uid} has no `evidence`.",
                f"Say what found {uid}: a test file and tag, item text, or the search.")

    created_reasons = {e["id"]: e.get("reason") for e in created_entries}
    for uid in created:
        if not _text(created_reasons.get(uid)):
            err("created", f"{uid} was created but has no `created` entry with a reason.",
                f"Add {{\"id\": \"{uid}\", \"reason\": \"why no existing item could be updated\"}} to `impact_analysis.created`.")

    design_types = {dt.code for dt in config.doc_types if dt.role == "design_detail"}
    covering: dict[str, set[str]] = {}
    for entry in unchanged:
        uid = entry["id"]
        doc_type = config.doc_type_of(uid)
        is_design = uid in by_id and doc_type is not None and doc_type.code in design_types
        if is_design and uid not in changed:
            covering[uid] = described_by(by_id[uid], config)
        if not (covers := entry.get("covers")):
            continue
        own_reason = "Give each item it covers an `unchanged` entry of its own."
        if not is_design:
            err("unchanged", f"unchanged {uid} `covers` {', '.join(covers)}, but only a design item can cover others.",
                own_reason)
        elif uid in changed:
            err("unchanged", f"unchanged {uid} `covers` {', '.join(covers)}, but the branch changes {uid}.", own_reason)
        elif strangers := sorted(set(covers) - covering[uid]):
            err("unchanged", f"unchanged {uid} `covers` {', '.join(strangers)}, which {uid} does not implement.",
                f"Take {', '.join(strangers)} out of `covers` and give each an `unchanged` entry of its own.")

    with_reason = reasoned(ia)
    for uid in sorted(reviewed - with_reason):
        designs = sorted(design for design, implements in covering.items() if uid in implements)
        err("unchanged", f"{uid} is in `reviewed_items` but has no `unchanged` entry with a reason.",
            f"Add {{\"id\": \"{uid}\", \"reason\": \"why it still holds\"}} to `impact_analysis.unchanged`"
            + (f", or name it in `covers` of {' or '.join(designs)} if that reason holds for it too." if designs else "."))

    for entry in dimensions:
        for uid in entry.get("items") or []:
            if uid in by_id and uid not in affected | reviewed | risk_items:
                err("dimensions", f"dimension '{entry['dimension']}' touches {uid}, which is not changed, "
                    f"reviewed or in `affected_risk_items`.",
                    f"Drop {uid} from the dimension, or review it ({update(reviewed_items=['...', uid])}).")

    by_dimension = {d.get("dimension"): d for d in dimensions}
    for uid in changed:
        name = dimension_of(uid, config)
        entry = by_dimension.get(name)
        if entry is None:
            continue
        if entry.get("verdict") != "required":
            err("dimensions", f"{uid} changed, but dimension '{name}' says {entry.get('verdict')}.",
                f"Set '{name}' to required, say what the change does to it, and list {uid} in its `items`.")
        elif uid not in (entry.get("items") or []):
            err("dimensions", f"{uid} changed, but dimension '{name}' does not list it in `items`.",
                f"Add {uid} to the `items` of '{name}'.")

    placeholders = [re.compile(p, re.IGNORECASE) for p in config.placeholder_patterns]
    texts = [(f"assumptions[{i}]", t) for i, t in enumerate(ia.get("assumptions") or [])]
    texts += [(f"anchor {e['id']} `evidence`", e.get("evidence")) for e in anchors]
    texts += [(f"{key} {e['id']} `reason`", e.get("reason"))
              for key, entries in (("unchanged", unchanged), ("created", created_entries)) for e in entries]
    texts += [(f"dimension '{d.get('dimension')}' `reason`", d.get("reason")) for d in dimensions]
    for where, text in texts:
        if _text(text) and _says_nothing(text, placeholders):
            err("reasons", f"{where} says nothing: {text.strip()!r}.",
                f"Write what you found, in at least {_MIN_WORDS} words; a placeholder is not a reason.")

    return errors


def unsettled_scope(cr_item: dict, items: list[dict], config,
                    changed_items: dict[str, list[str]]) -> tuple[list[tuple[str, str]], dict[str, str]]:
    """What the change reaches that the CR's lists do not name, whatever its `impact_analysis` says.

    ``([(changed requirement, parent)], {risk item missing from affected_risk_items: why})``.
    """
    from medharness.services.impact import parents

    by_id = {it["id"]: it for it in items}
    changed = [uid for bucket in ("created", "updated") for uid in changed_items.get(bucket, []) if uid != cr_item["id"]]
    settled = set(cr_item.get("affected_items") or []) | set(changed) | set(cr_item.get("reviewed_items") or [])
    risk_items = set(cr_item.get("affected_risk_items") or [])

    def role(uid: str) -> str:
        doc_type = config.doc_type_of(uid)
        return (doc_type.role if doc_type else None) or ""

    # Only a changed requirement can stop its parent holding; a design item does not
    # change the requirements it designs.
    up = parents(items, config)
    requirement_types = set(config.requirement_types())
    unsettled_parents = [
        (uid, parent) for uid in changed
        if (doc_type := config.doc_type_of(uid)) is not None and doc_type.code in requirement_types
        for parent in up.get(uid, []) if parent in by_id and parent not in settled]

    missing_risk: dict[str, str] = {}
    for uid in changed:
        if role(uid) in ("risk", "risk_control") and uid not in risk_items:
            missing_risk[uid] = f"{uid} is a changed risk item"
        for control in items:
            if role(control["id"]) != "risk_control" or uid not in (control.get("all_linked_ids") or []):
                continue
            if control["id"] not in risk_items:
                missing_risk.setdefault(control["id"], f"{control['id']} controls {uid}, which changed")
            for linked in control.get("all_linked_ids") or []:
                if role(linked) == "risk" and linked not in risk_items:
                    missing_risk.setdefault(linked, f"{linked} is mitigated by {control['id']}, which controls {uid}")
    return unsettled_parents, dict(sorted(missing_risk.items()))


def _scope_errors(cr_item: dict, items: list[dict], config, changed_items: dict[str, list[str]], dhf: str) -> list[dict]:
    cr_id = cr_item["id"]
    unsettled_parents, missing_risk = unsettled_scope(cr_item, items, config, changed_items)
    # One command for all of them: `item update` replaces the list, so one per item would undo the last.
    risk_items = sorted({*(cr_item.get("affected_risk_items") or []), *missing_risk})
    return [{
        "field": "impact_analysis.parents",
        "issue": f"{cr_id}: {uid} changed but its parent {parent} is neither changed nor in `reviewed_items`.",
        "fix": f"Update {parent} to follow the change, or list it in `reviewed_items` with an `unchanged` entry.",
    } for uid, parent in unsettled_parents] + [{
        "field": "impact_analysis.risk",
        "issue": f"{cr_id}: {why}, but {uid} is not in `affected_risk_items`.",
        "fix": f"medharness --dhf {dhf} item update {cr_id} --data '{json.dumps({'affected_risk_items': risk_items})}'",
    } for uid, why in missing_risk.items()]


def _check_impact_analysis(cr_item: dict | None, items: list[dict], config,
                           changed_items: dict[str, list[str]], dhf: str) -> list[dict]:
    # A missing CR is `_check_cr_workflow_fields`'s to report.
    if cr_item is None:
        return []
    errors = impact_analysis_shape_errors(cr_item["id"], cr_item.get("impact_analysis"), dhf)
    errors = errors or impact_analysis_closure_errors(cr_item, items, config, changed_items, dhf)
    return errors + _scope_errors(cr_item, items, config, changed_items, dhf)


def check_near_duplicates(dhf_path: Path, changed_items: dict[str, list[str]]) -> list[dict]:
    """Warnings for created items that read like an existing item of the same type.

    The CR being planned is created by intake, not by the model, so it is not compared.
    """
    from medharness.services.impact import NEAR_DUPLICATE_RATIO, closest_same_type

    try:
        store = open_store(dhf_path)
        items = store.list_items()
    except Exception:
        return []
    change_types = {dt.code for dt in store.config.doc_types if dt.role == "change_request"}
    by_id = {it["id"]: it for it in items}
    created = set(changed_items.get("created", []))
    warnings = []
    for uid in sorted(created):
        if uid not in by_id or by_id[uid].get("type") in change_types:
            continue
        closest = closest_same_type(by_id[uid], items, created)
        if closest and closest[1] >= NEAR_DUPLICATE_RATIO:
            warnings.append({
                "code": "possible_duplicate",
                "field": uid,
                "message": f"{uid}: reads like {closest[0]} (similarity {closest[1]:.2f}); "
                           f"update {closest[0]} instead if it is the same requirement.",
            })
    return warnings


def check_risk_controls_above(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]]) -> list[dict]:
    """Warnings for unchanged requirements above a changed one whose risk controls the CR passes over entirely.

    One line per requirement, and only when the CR names none of its controls or their risks: naming
    every control above a change is mostly neighbours (#621). A control that also links to a requirement
    below is left out, since `verify impact` blocks on that link when what it names changes.
    """
    from medharness.services.impact import parents

    try:
        store = open_store(dhf_path)
        items = store.list_items()
    except Exception:
        return []
    config = store.config
    by_id = {it["id"]: it for it in items}
    up = parents(items, config)

    def above(uid: str) -> set[str]:
        seen: set[str] = set()
        frontier = [uid]
        while frontier:
            frontier = [p for node in frontier for p in up.get(node, []) if p in by_id and p not in seen]
            seen.update(frontier)
        return seen

    def role(uid: str) -> str:
        doc_type = config.doc_type_of(uid)
        return (doc_type.role if doc_type else None) or ""

    links = {it["id"]: it.get("all_linked_ids") or [] for it in items if role(it["id"]) == "risk_control"}
    requirement_types = set(config.requirement_types())
    changed = {uid for bucket in ("created", "updated") for uid in changed_items.get(bucket, [])}
    changed_below: dict[str, list[str]] = {}
    for uid in sorted(changed):
        doc_type = config.doc_type_of(uid)
        if doc_type is not None and doc_type.code in requirement_types:
            for requirement in above(uid) - changed:
                changed_below.setdefault(requirement, []).append(uid)

    cr_item = by_id.get(cr_id) or {}
    named = changed | set(cr_item.get("affected_risk_items") or []) | set(cr_item.get("reviewed_items") or [])
    warnings = []
    for requirement, sources in sorted(changed_below.items()):
        controls = {c for c, linked in links.items() if requirement in linked}
        risks = {uid for c in controls for uid in links[c] if role(uid) == "risk"}
        loose = sorted(c for c in controls if not any(requirement in above(uid) for uid in links[c]))
        if loose and not (controls | risks) & named:
            warnings.append({
                "code": "risk_controls_above",
                "field": requirement,
                "message": f"{requirement}: {', '.join(sources)} changed under it, and {cr_id} names none of its risk "
                           f"controls ({', '.join(loose)}) or their risks. List those the change touches in "
                           f"`affected_risk_items`; link a control to the requirement below that carries it out.",
            })
    return warnings


def check_risk_controls_of_code(dhf_path: Path, cr_id: str, changed_items: dict[str, list[str]],
                                code_changed: list[str]) -> list[dict]:
    """One warning when the changed code reaches controlled requirements and the CR names none of their controls or risks.

    Code reaches the items of its design, and the requirements above them. A control of a changed item, and one above
    a changed requirement, is left to the checks that ask about those.
    """
    from medharness.services.impact import file_reach, module_reach, parents

    try:
        store = open_store(dhf_path)
        items = store.list_items()
    except Exception:
        return []
    config = store.config
    by_id = {it["id"]: it for it in items}
    cr_item = by_id.get(cr_id) or {}
    if config.impact_depth < 1 or triage_rejected(cr_item):
        return []
    up = parents(items, config)

    def above(uids: set[str]) -> set[str]:
        seen: set[str] = set()
        frontier = set(uids)
        while frontier:
            frontier = {p for uid in frontier for p in up.get(uid, []) if p in by_id} - seen
            seen |= frontier
        return seen

    def of_role(uids, role: str) -> list[str]:
        return sorted(uid for uid in uids if (dt := config.doc_type_of(uid)) and dt.role == role)

    changed = {uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, [])}
    modules = module_reach(items, config)
    direct = {uid for path in code_changed for reached in file_reach(modules, path).values() for uid in reached}
    asked_elsewhere = changed | above(changed)
    direct, higher = direct - asked_elsewhere, above(direct) - direct - asked_elsewhere
    controlled: dict[str, list[str]] = {}
    for control in of_role(by_id, "risk_control"):
        linked = set(by_id[control].get("all_linked_ids") or [])
        # A control that also links below a higher requirement is about that part of it, not about this code.
        if hit := linked & direct or {uid for uid in linked & higher if uid not in above(linked)}:
            controlled[control] = sorted(hit)
    risks = {uid for control in controlled for uid in of_role(by_id[control].get("all_linked_ids") or [], "risk")}
    named = changed | set(cr_item.get("affected_risk_items") or []) | set(cr_item.get("reviewed_items") or [])
    if not controlled or (controlled.keys() | risks) & named:
        return []

    def some(uids) -> str:
        uids = sorted(uids)
        return ", ".join(uids[:5]) + (f" and {len(uids) - 5} more" if len(uids) > 5 else "")

    return [{
        "code": "risk_controls_of_code",
        "message": f"{cr_id}: the changed code reaches {some({uid for hit in controlled.values() for uid in hit})}, controlled by "
                   f"{some(controlled)}{f' (for {some(risks)})' if risks else ''}, and {cr_id} names none of these controls or risks. "
                   f"List those the change touches in `affected_risk_items`, or a control in `reviewed_items` with the reason it still holds.",
    }]


LARGE_EDIT_LINES = 40
_GROWING_RECORD_ROLES = frozenset({"change_request", "soup", "release"})


def check_large_edits(repo_root: Path, since_ref: str, dhf_path: Path) -> list[dict]:
    """Warnings for existing items that gained more than ``LARGE_EDIT_LINES`` lines.

    A change to one behaviour is a line or two; a large addition usually means the item
    absorbed a second behaviour that deserves its own. Records that grow by design are not
    judged: a CR's plan, a SOUP item's accepted vulnerabilities, a release's included items.
    """
    from medharness.services import git

    try:
        updated = git.collect_path_changes(repo_root, since_ref, f"{dhf_path.resolve().name}/items/")["updated"]
        if not updated:
            return []
        store = open_store(dhf_path)
        records = {dt.code for dt in store.config.doc_types if dt.role in _GROWING_RECORD_ROLES}
        type_of = {it["id"]: it.get("type") for it in store.list_items()}
        updated = [path for path in updated if type_of.get(Path(path).stem) not in records]
        added = git.added_line_counts(repo_root, since_ref, *updated) if updated else {}
    except git.DiffUnavailable:
        return []
    return [
        {
            "code": "large_edit",
            "field": Path(path).stem,
            "message": f"{Path(path).stem}: gained {count} lines; a change to one behaviour is usually a line or two. "
                       f"Check it has not taken on a second behaviour that needs its own item.",
        }
        for path, count in sorted(added.items()) if count > LARGE_EDIT_LINES
    ]


def check_test_points_follow_requirements(repo_root: Path, dhf_path: Path, since_ref: str) -> list[dict]:
    """Warnings for requirements whose statement or criteria changed while `testing` did not.

    A changed expectation edits its test point, and a new case adds one; leaving
    `testing` alone means the tests are still held to the old behaviour. A requirement
    with no test points is tested through its children, when it has any that need a test.
    """
    import yaml

    from dhfkit.testing_points import parse_testing_points
    from medharness.services import git
    from medharness.services.traceability import requirement_children
    from medharness.services.verify_tests import _needs_a_test

    try:
        requirement_types = _verifiable_types(dhf_path)
        store = open_store(dhf_path)
        by_id = {it["id"]: it for it in store.list_items()}
        children = requirement_children(list(by_id.values()), store.config)
        updated = git.collect_path_changes(repo_root, since_ref, f"{dhf_path.resolve().name}/items/")["updated"]
    except Exception:
        return []
    warnings = []
    for path in sorted(updated):
        uid = Path(path).stem
        if by_id.get(uid, {}).get("type") not in requirement_types:
            continue
        if (not parse_testing_points(by_id[uid].get("testing") or "")
                and any(_needs_a_test(child) for child in children.get(uid, []))):
            continue
        try:
            before = yaml.safe_load(git.file_at_branch_point(repo_root, since_ref, path) or "") or {}
            after = yaml.safe_load((repo_root / path).read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError, git.DiffUnavailable):
            continue
        said_more = any(before.get(f) != after.get(f) for f in ("content", "verification_criteria"))
        if said_more and before.get("testing") == after.get("testing"):
            warnings.append({
                "code": "test_points_unchanged",
                "field": uid,
                "message": f"{uid}: changed what it requires but its `testing` points did not. "
                           f"Edit the point whose expectation changed, or add the next `T<n>` for a new case.",
            })
    return warnings
