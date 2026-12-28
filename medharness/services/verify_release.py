"""What makes a release unfit to cut: the checks `build release` runs before it writes anything.

Judging only, like every other `verify` module: nothing here writes.
"""

from __future__ import annotations

from pathlib import Path

from dhfkit.store import open_store

# Only completed CRs may be included in a release.  cancelled/rejected CRs
# represent abandoned work and are not deliverables.
RELEASABLE_STATE = "completed"


# A defect in any other state, no state included, still affects the software being
# released. 'cancelled' means the report was withdrawn, not that the software changed.
_RESOLVED_DEFECT_STATES = ("resolved", "closed", "cancelled")


def known_anomalies(dhf: Path) -> tuple[list[dict], list[str]]:
    """Gather unresolved defects and the rationale each carries.

    IEC 62304 §9.7 requires a release to document its residual known anomalies
    and why each is acceptable. A defect may ship — but not silently, and not
    without someone having judged it.

    Mirrors the SOUP accepted_vulns mechanism: an assessment recorded against
    the specific finding, not a blanket suppression.

    Returns (anomalies, errors).
    """
    anomalies: list[dict] = []
    errors: list[str] = []

    store = open_store(dhf)
    defects = {dt.code for dt in store.config.doc_types if dt.role == "defect"}
    for item in store.list_items():
        if item.get("type") not in defects:
            continue
        uid = item["id"]
        state = str(item.get("status") or "").strip().lower()
        if state in _RESOLVED_DEFECT_STATES:
            continue

        rationale = str(item.get("release_rationale") or "").strip()
        entry = {
            "defect": uid,
            "title": item.get("title", ""),
            "severity": item.get("severity", ""),
            "state": state,
            "rationale": rationale,
        }
        anomalies.append(entry)
        if not rationale:
            errors.append(
                f"{uid}: is unresolved (state '{state}') and has no "
                f"release_rationale. §9.7 requires the residual anomalies a "
                f"release ships with to be documented and assessed — record why "
                f"it is acceptable, or resolve it before baselining."
            )

    return sorted(anomalies, key=lambda a: a["defect"]), errors


def unreleasable_crs(dhf: Path, cr_ids: list[str]) -> list[dict]:
    """Return violation dicts for any CR not in `completed` state."""
    violations: list[dict] = []
    for cr_id in cr_ids:
        item = open_store(dhf).get_item(cr_id)
        if item is None:
            violations.append({"cr": cr_id, "issue": "CR not found"})
            continue
        state = item.get("status") or ""
        if state != RELEASABLE_STATE:
            violations.append({
                "cr": cr_id,
                "issue": f"CR is in state '{state}', must be '{RELEASABLE_STATE}' to be included in a release",
            })
    return violations


def still_closed(dhf: Path, cr_ids: list[str], junit_paths: list[Path]) -> tuple[list[str], list[str]]:
    """``(errors, warnings)`` of asking again, of each CR to be released, what closing it asked.

    `completed` is a status anyone can write. A CR ships only if `verify tests --cr` still passes it:
    it meets the criteria of the move to `completed` and what it changed has passing tests.
    """
    from medharness.services.verify_tests import ci_test_coverage_gate

    errors: list[str] = []
    warnings: list[str] = []
    for cr_id in cr_ids:
        tests = ci_test_coverage_gate(dhf, junit_paths, cr_id=cr_id)
        errors += [e if e.startswith(f"{cr_id}:") else f"{cr_id}: {e}" for e in tests["errors"]]
        warnings += [w if w.startswith(f"{cr_id}:") else f"{cr_id}: {w}" for w in tests["warnings"]]
    return errors, warnings


# The CR states that are not a change in progress: done, or abandoned.
_SETTLED_CR_STATES = (RELEASABLE_STATE, "rejected", "cancelled")


def unfinished_changes(dhf: Path, version: str, cr_ids: list[str]) -> tuple[list[str], list[str]]:
    """``(errors, warnings)`` for changes the release carries that its CRs do not account for.

    An item that changed since the previous release and is listed by an unfinished CR is an error: the release
    would ship a change nobody closed. One no CR lists is a warning. Before the first release nothing can be
    compared, so an unfinished CR whose items the release carries is a warning.
    """
    from medharness.services.approval import ApprovalError
    from medharness.services.release_manifest import documented, item_hashes, previous_manifest

    store = open_store(dhf)
    if not store.tracks_files:
        return [], []
    items = store.list_items()
    try:
        previous = previous_manifest(dhf, version)
    except ApprovalError:
        return [], []
    now = item_hashes(documented(items, store.config))
    changes = {dt.code for dt in store.config.doc_types if dt.role == "change_request"}
    unfinished = sorted((i for i in items if i.get("type") in changes and i["id"] not in cr_ids
                         and (i.get("status") or "") not in _SETTLED_CR_STATES), key=lambda i: i["id"])
    errors: list[str] = []
    warnings: list[str] = []
    if previous is None:
        for cr in unfinished:
            carried = [u for u in cr.get("affected_items") or [] if u in now]
            if carried:
                warnings.append(f"{cr['id']}: is '{cr.get('status')}' and not in release {version}, yet the items it lists "
                                f"are in it ({', '.join(carried)}). This is the first release, so whether they changed "
                                "for it cannot be told: complete it and include it if its work is in the release.")
        return errors, warnings
    before = {i["id"]: i["hash"] for entry in previous["documents"].values() for i in entry["items"]}
    # CRs and defect reports are records of the process, not content a CR changes: no CR lists them.
    records = {dt.code for dt in store.config.doc_types if dt.role in ("change_request", "defect")}
    kinds = {i["id"]: i.get("type") for i in items}
    changed = {uid for uid, h in now.items() if before.get(uid) != h and kinds.get(uid) not in records}
    listed = {u for i in items if i.get("type") in changes and i["id"] in cr_ids for u in i.get("affected_items") or []}
    claimed: set[str] = set()
    for cr in unfinished:
        hit = sorted(changed & set(cr.get("affected_items") or []))
        claimed.update(hit)
        if hit:
            errors.append(f"{cr['id']}: is '{cr.get('status')}' and not in release {version}, yet {', '.join(hit)} "
                          f"changed since release {previous['version']}. Complete it and include it, or undo its changes.")
    for uid in sorted(changed - listed - claimed):
        warnings.append(f"{uid}: changed since release {previous['version']}, but no CR in release {version} lists it.")
    return errors, warnings + _unlisted_code(dhf, store, previous, version, [i for i in items if i["id"] in cr_ids])


def _unlisted_code(dhf: Path, store, previous: dict, version: str, crs: list[dict]) -> list[str]:
    """Warnings for a module's code that changed since the previous release and reaches an item no CR of this one lists."""
    from medharness.services import git
    from medharness.services.impact import code_dependents

    try:
        files = git.collect_code_changes(dhf.resolve().parent, previous.get("commit") or "", dhf)
    except git.DiffUnavailable as exc:
        return [f"code: what changed since release {previous['version']} was not compared with the CRs of release {version}: {exc}. "
                "It needs the history back to that release's commit."]
    listed = {uid for cr in crs for field in ("affected_items", "reviewed_items") for uid in cr.get(field) or []}
    reached: dict[tuple[str, ...], list[str]] = {}
    for path, modules in code_dependents(store, {"id": "", "reviewed_items": sorted(listed)}, files,
                                         {"created": [], "updated": [], "deleted": []}).items():
        if left := sorted({uid for unsettled in modules.values() for uid in unsettled}):
            reached.setdefault(tuple(left), []).append(path)
    return [f"code: {', '.join(paths[:5])}{f' and {len(paths) - 5} more' if len(paths) > 5 else ''} changed since release "
            f"{previous['version']} and {'reaches' if len(paths) == 1 else 'reach'} {', '.join(left)}, but no CR in release "
            f"{version} lists {'it' if len(left) == 1 else 'them'}." for left, paths in reached.items()]
