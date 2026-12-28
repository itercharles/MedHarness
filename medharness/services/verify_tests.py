"""`verify tests` — each requirement verified by the method it declares."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any, Iterable

from dhfkit.junit_parser import read_test_evidence, verified
from dhfkit.testing_points import parse_testing_points
from medharness.services.envelope import gate_result
from medharness.services.traceability import requirement_children


def ci_test_coverage_gate(
    dhf_path: Path,
    junit_paths: list[Path],
    strict: bool = False,
    cr_id: str | None = None,
    junit_given: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """Check requirement coverage from JUnit evidence.

    Checks every requirement type in the config — a role ending in
    ``_requirement``.

    Returns a dict with ``passed`` (bool) and a ``results`` list of
    per-type coverage dicts.

    Every requirement that needs a test must have at least one passing linked test:
    one whose methods are only Inspection, Analysis or Demonstration does not, and is
    listed as verified without a test instead, and fails only if a test linked to it fails. If a requirement declares numbered test points in its ``testing`` field,
    each declared point must also be covered by at least one passing linked test.

    With ``cr_id`` only the items in that CR's ``affected_items`` are judged, and as under
    ``strict``: charging one CR with every requirement the DHF never verified would make the
    check unusable on a project that has any. The CR must also carry what its type requires of the
    move to `completed`, and be in a state that can make that move, so the check fails before
    the merge rather than in the close-out on `main`.
    """
    from dhfkit.store import open_store

    scope: set[str] | None = None
    closing: list[dict] = []
    dhf = shlex.quote(str(dhf_path))
    if cr_id is not None:
        store = open_store(dhf_path)
        cr_item = store.get_item(cr_id)
        doc_type = store.config.doc_type_of(cr_id)
        refused = (f"{cr_id}: not in the DHF." if cr_item is None
                   else None if doc_type and doc_type.role == "change_request"
                   else f"{cr_id}: not a change request, so it lists no affected_items to judge.")
        if refused:
            return gate_result(
                "verify tests", False, refused,
                errors=[refused], warnings=[], results=[],
                missing_method=[], unverified_test=[], manual_review_required=[],
                findings=[{"error": refused, "fix": "Pass --cr the CR the branch is for: "
                           f"`medharness --dhf {dhf} item list --type CR --brief` shows them."}],
            )
        scope = {uid for uid in cr_item.get("affected_items") or [] if isinstance(uid, str)}
        strict = True
        from medharness.services.verify_release import RELEASABLE_STATE

        closing = _state_cannot_complete(store, dhf, cr_id, cr_item.get("status")) + [{
            "error": f"{cr_id}: `{c['field']}` is missing or says nothing ({c['name']}); the CR cannot be completed.",
            "fix": closing_fix(store.config, dhf, cr_id, c["field"]),
        } for c in store.unmet_criteria(cr_id, RELEASABLE_STATE)]

    if not junit_paths and (scope is None or _scope_needs_evidence(dhf_path, scope)):
        # The method check needs no test run, so it is answered without evidence too.
        methods = validate_verification_completeness(
            dhf_path, [], enforce_test_evidence=False, item_ids=scope,
        )
        missing = methods["missing_method"]
        missing_findings = [_missing_method(g["id"], dhf) for g in missing] if strict else []
        no_evidence = _no_evidence_finding(junit_given, dhf, cr_id)
        # Missing evidence fails whatever the method check says: the gate cannot confirm the tests passed.
        return gate_result(
            "verify tests", False,
            "No JUnit evidence given — test results were not checked.",
            errors=[f["error"] for f in closing] + [no_evidence["error"]]
            + [f["error"] for f in missing_findings],
            warnings=(
                [] if strict else
                [f"{g['id']}: no verification_method declared" for g in missing]
            ),
            results=[],
            missing_method=missing,
            unverified_test=[],
            manual_review_required=methods["manual_review_required"],
            findings=closing + [no_evidence] + missing_findings,
        )

    evidence = read_test_evidence(junit_paths)
    covered_reqs, covered_pairs = verified(evidence)

    adapter = open_store(dhf_path)
    all_items = adapter.list_items()
    judged = all_items if scope is None else [it for it in all_items if it["id"] in scope]

    results: list[dict] = []
    testing_points: list[dict] = []
    coverage, through = requirement_coverage(all_items, adapter.config, covered_reqs, covered_pairs)
    blocked_through: list[str] = []

    for rt in adapter.config.requirement_types():
        prefix = adapter.config.get_doc_type(rt).prefix
        req_items = [it for it in judged if it["id"].startswith(prefix) and _needs_a_test(it)]
        if not req_items:
            continue
        covered_count = 0
        uncovered: list[str] = []
        for ri in req_items:
            req_id = ri["id"]
            has_req_coverage = req_id in covered_reqs
            if req_id in through:
                has_req_coverage = coverage[req_id] is None
                if not has_req_coverage:
                    leaf, why = coverage[req_id]
                    blocked_through.append(f"{req_id}: covered through its children, but {leaf} {why}")
            testing_text = ri.get("testing") or ""
            points = parse_testing_points(testing_text)
            uncovered_points = [pt for pt in points if (req_id, pt) not in covered_pairs]
            if uncovered_points:
                testing_points.append({
                    "req_id": req_id,
                    "total": len(points),
                    "covered": len(points) - len(uncovered_points),
                    "uncovered": uncovered_points,
                    "passed": False,
                })
            elif points:
                testing_points.append({
                    "req_id": req_id,
                    "total": len(points),
                    "covered": len(points),
                    "uncovered": [],
                    "passed": True,
                })

            if has_req_coverage:
                covered_count += 1
            else:
                uncovered.append(req_id)
        total = len(req_items)
        results.append({
            "type": rt,
            "passed": covered_count == total,
            "covered": covered_count,
            "total": total,
            "uncovered": uncovered,
        })

    # A requirement needing no test still must not have one that fails: the failure says it is not met.
    req_prefixes = tuple(adapter.config.get_doc_type(rt).prefix for rt in adapter.config.requirement_types())
    failing = [(it, test) for it in judged if it["id"].startswith(req_prefixes) and not _needs_a_test(it)
               for test in evidence if test.status == "FAIL" and it["id"] in test.links]
    failing_findings = [{
        "error": f"{it['id']}: verified by {', '.join(_methods(it))}, but its linked test {test.name!r} fails",
        "fix": f"Fix {test.name!r}, or remove its link to {it['id']} if it does not verify it.",
    } for it, test in failing]
    failed_ids = {it["id"] for it, _ in failing}

    findings = list(closing) + failing_findings
    if evidence and not any(test.links for test in evidence) and any(row["uncovered"] for row in results):
        failing_findings.append({
            "error": f"junit: none of the {len(evidence)} test(s) names an item it verifies",
            "fix": "Tag them (`@pytest.mark.dhf_links(\"SRS-001\")`). If they are tagged, install medharness in the "
                   "environment that runs pytest: its plugin writes the tags into the JUnit file.",
        })
        findings.append(failing_findings[-1])
    if junit_paths and not evidence and any(row["uncovered"] for row in results):
        failing_findings.append({
            "error": f"junit: no test case in {_list([Path(p).name for p in junit_paths])}",
            "fix": "Check that the tests ran and that the file is JUnit XML, with a <testcase> for each test. "
                   "Runners with a format of their own, such as xUnit.net and NUnit, need a JUnit logger.",
        })
        findings.append(failing_findings[-1])
    errors = [f["error"] for f in closing + failing_findings] + [
        f"coverage: {row['covered']} of {row['total']} {row['type']} covered by a passing test; "
        f"uncovered: {_list(row['uncovered'])}"
        for row in results if not row.get("passed")
    ] + [
        f"{tp['req_id']}: test points {', '.join(tp['uncovered'])} uncovered"
        for tp in testing_points if not tp["passed"]
    ] + blocked_through
    warnings: list[str] = []
    covered = sum(r.get("covered", 0) for r in results)
    total = sum(r.get("total", 0) for r in results)
    if cr_id is not None and total == 0:
        warnings.append(f"{cr_id}: changed no requirement that needs a test, so no test result was checked.")

    # A requirement that declares Test and has no passing case is already an uncovered row above.
    methods = validate_verification_completeness(
        dhf_path, list(junit_paths),
        enforce_test_evidence=bool(junit_paths) or scope is not None,
        item_ids=scope,
    )
    warnings += [
        f"{gap['id']}: verified by {', '.join(gap.get('methods', []))} — no test evidence, "
        f"so no check here covers it"
        for gap in methods["manual_review_required"] if gap["id"] not in failed_ids
    ]
    if not junit_paths and scope is None:
        warnings.append(
            "junit: no evidence given, so test results were not checked — "
            "pass --junit to verify them."
        )
    # A test that links an ID the DHF does not have is evidence for nothing: the item
    # was renamed or deleted, or the link is a typo. Like a missing method, it warns
    # until asked to block.
    known = {item["id"] for item in all_items}
    stale: dict[str, list[str]] = {}
    for test in evidence if scope is None else []:
        if test.status != "SKIP":
            for link in test.links:
                if link not in known:
                    stale.setdefault(link, []).append(test.name)
    unknown_links = [{"id": uid, "tests": sorted(set(names))} for uid, names in sorted(stale.items())]
    stale_findings = [{
        "error": f"{u['id']}: linked by {', '.join(repr(n) for n in u['tests'][:3])} but not in the DHF",
        "fix": f"Correct the link in those tests, or restore {u['id']}.",
    } for u in unknown_links]
    # The same for a test point: one the requirement does not declare is evidence for nothing, and
    # a test tagged with a point that was never written down passes unseen.
    declared = {item["id"]: set(parse_testing_points(item.get("testing") or "")) for item in all_items}
    unclaimed: dict[tuple[str, str], list[str]] = {}
    for test in evidence:
        if test.status != "SKIP":
            for link in test.links:
                for point in test.testing_points:
                    if link in declared and (scope is None or link in scope) and point not in declared[link]:
                        unclaimed.setdefault((link, point), []).append(test.name)
    unclaimed_findings = [{
        "error": f"{uid}: {point} is claimed by {', '.join(repr(n) for n in sorted(set(names))[:3])} "
                 f"but {uid} does not declare it",
        "fix": f"Declare {point} in {uid}'s `testing`, or tag the test with a point {uid} declares.",
    } for (uid, point), names in sorted(unclaimed.items())]
    if strict:
        findings += stale_findings + unclaimed_findings
        errors += [f["error"] for f in stale_findings + unclaimed_findings]
    else:
        warnings += [f["error"] for f in stale_findings + unclaimed_findings]
    # A requirement with no declared method is a §5.7 gap, but a project that
    # adopted this before the field existed has one on every item. It warns
    # until asked to block, the call `verify dhf` makes for coverage gaps.
    missing_findings = [_missing_method(gap["id"], dhf) for gap in methods["missing_method"]]
    if strict:
        findings += missing_findings
        errors += [f["error"] for f in missing_findings]
    else:
        warnings += [f"{f['error']} — pass --strict to block on this, as `build release` does. "
                     "The method is Test, Inspection, Analysis or Demonstration" for f in missing_findings]

    summary = (f"{covered}/{total} requirement(s) covered by passing tests" if cr_id is None
               else f"{cr_id}: {covered}/{total} requirement(s) it changed are covered by passing tests")
    open_points = sum(len(tp["uncovered"]) for tp in testing_points)
    if open_points:
        summary += f"; {open_points} test point(s) uncovered"
    if errors and covered == total and not open_points:
        summary += f"; {len(errors)} other error(s)"
    return gate_result(
        "verify tests", not errors, summary + ".",
        errors=errors, warnings=warnings,
        results=results,
        testing_points=testing_points,
        unknown_links=unknown_links,
        missing_method=methods["missing_method"],
        unverified_test=methods["unverified_test"],
        manual_review_required=methods["manual_review_required"],
        findings=findings,
    )


def requirement_coverage(
    items: list[dict], config: Any, covered_reqs: set[str], covered_pairs: set[tuple[str, str]],
) -> tuple[dict[str, tuple[str, str] | None], set[str]]:
    """Whether each requirement that needs a test is covered, and which are judged through their children.

    A requirement with no test points and no passing test of its own is covered when it has
    children that need a test and each of them is covered, judged the same way. The answer per ID
    is None when covered, else the item that blocks it and why.
    """
    children = requirement_children(items, config)
    by_id = {it["id"]: it for it in items}
    memo: dict[str, tuple[str, str] | None] = {}
    through: set[str] = set()

    def block(uid: str, path: frozenset[str]) -> tuple[str, str] | None:
        if uid in memo:
            return memo[uid]
        points = parse_testing_points(by_id[uid].get("testing") or "")
        kids = [k for k in children.get(uid, []) if _needs_a_test(k)]
        if points or uid in covered_reqs or not kids or uid in path:
            missing = [p for p in points if (uid, p) not in covered_pairs]
            result = ((uid, "has no passing test") if uid not in covered_reqs
                      else (uid, f"leaves test points {', '.join(missing)} uncovered") if missing else None)
        else:
            through.add(uid)
            result = next((b for k in kids if (b := block(k["id"], path | {uid})) is not None), None)
        memo[uid] = result
        return result

    answer = {uid: block(uid, frozenset()) for uid in children if _needs_a_test(by_id[uid])}
    return answer, through


def _list(ids: list[str], limit: int = 20) -> str:
    return ", ".join(ids[:limit]) + (f" and {len(ids) - limit} more" if len(ids) > limit else "")


def _no_evidence_finding(junit_given: tuple[Path, ...], dhf: str, cr_id: str | None) -> dict:
    error = (f"junit: no JUnit XML found under {', '.join(str(p) for p in junit_given)}" if junit_given
             else "junit: no JUnit files found — pass --junit.")
    rerun = (f"medharness --dhf {dhf} verify tests --cr {cr_id} --junit test-results" if cr_id
             else f"medharness --dhf {dhf} verify tests --junit test-results")
    return {"error": error,
            "fix": "Run the tests with JUnit output (pytest: `pytest --junit-xml=test-results/junit.xml`) and "
                   "pass that file or directory with --junit. Link a test to a requirement with "
                   "`@pytest.mark.dhf_links(\"SRS-001\")` (pytest, with the plugin MedHarness installs), "
                   "the JUnit property `medharness.links`, or `@links:SRS-001` in the test name. "
                   f"Then rerun: `{rerun}`."}


def _state_cannot_complete(store: Any, dhf: str, cr_id: str, status: Any) -> list[dict]:
    """A CR whose state has no move to `completed` fails here, before the merge, not in the close-out on `main`."""
    from medharness.services.verify_release import RELEASABLE_STATE

    if status == RELEASABLE_STATE:
        return []
    doc_type = store.config.doc_type_of(cr_id)
    into = [t for t in ((doc_type.lifecycle if doc_type else None) or {}).get("transitions", [])
            if t.get("to_state") == RELEASABLE_STATE]
    if not into or any(t["to_state"] == RELEASABLE_STATE for t in store.get_available_transitions(cr_id)):
        return []
    before = [s for t in into for s in t.get("from_states", []) if s]
    fix = (f"medharness --dhf {dhf} item transition {cr_id} {before[0]}" if before
           else f"medharness --dhf {dhf} item transitions {cr_id}")
    return [{
        "error": f"{cr_id}: in `{status}`, which cannot move to `{RELEASABLE_STATE}`"
                 + (f" (only {', '.join(f'`{b}`' for b in before)} can)" if before else "")
                 + "; the CR cannot be completed.",
        "fix": fix,
    }]


def closing_fix(config: Any, dhf: str, cr_id: str, field: str) -> str:
    update = f"medharness --dhf {dhf} item update {cr_id} --data"
    doc_type = config.doc_type_of(cr_id)
    links = config.link_properties(doc_type.code) if doc_type else {}
    if field in links:
        targets = links[field]
        example = f"{config.get_doc_type(targets[0]).prefix}001" if targets else "RISK-001"
        names = f" ({', '.join(targets)})" if targets else ""
        return (f"{update} '{{\"{field}\": [\"{example}\"]}}' "
                f"— list the IDs of the items it links{names}, or [] when none are affected.")
    prop = next((p for p in (doc_type.properties if doc_type else None) or ()
                 if isinstance(p, dict) and p.get("name") == field), {})
    if prop.get("format") in ("short_text", "long_text", "markdown"):
        return (f"{update} '{{\"{field}\": \"what changes and why, in your words\"}}' "
                f"— at least three words that say something, not a placeholder.")
    return f"{update} '{{\"{field}\": ...}}'"


def _missing_method(uid: str, dhf: str) -> dict:
    return {"error": f"{uid}: no verification_method declared",
            "fix": f"medharness --dhf {dhf} item update {uid} --data '{{\"verification_method\": [\"Test\"]}}' "
                   f"(or Inspection, Analysis, Demonstration)."}


def _scope_needs_evidence(dhf_path: Path, scope: set[str]) -> bool:
    """Whether any requirement in ``scope`` is expected to have a passing test."""
    from dhfkit.store import open_store

    adapter = open_store(dhf_path)
    prefixes = tuple(adapter.config.get_doc_type(code).prefix for code in adapter.config.requirement_types())
    return any(it["id"] in scope and it["id"].startswith(prefixes) and _needs_a_test(it)
               for it in adapter.list_items())


_NON_TEST_METHODS = frozenset({"Inspection", "Analysis", "Demonstration"})


def _methods(item: dict) -> list[str]:
    """The verification methods an item declares, from either a list or a comma-separated string."""
    raw = item.get("verification_method")
    if isinstance(raw, str):
        return [m.strip() for m in raw.split(",") if m.strip()]
    if isinstance(raw, list):
        return [str(m).strip() for m in raw if str(m).strip()]
    return []


def _needs_a_test(item: dict) -> bool:
    """A requirement verified only by Inspection, Analysis or Demonstration has no test by design.

    One with no declared method is expected to have one: nothing says otherwise.
    """
    methods = _methods(item)
    return not methods or "Test" in methods


def validate_verification_completeness(
    dhf_path: Path,
    junit_paths: list[Path] = (),
    req_types: tuple[str, ...] = (),
    enforce_test_evidence: bool = False,
    item_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Check that every requirement has a declared verification method with evidence.

    Three distinct gap categories are returned:

    - ``missing_method``: items with no ``verification_method`` field declared.
      These are unconditional failures — no verification can be planned or
      tracked without a declared method.

    - ``unverified_test``: items that declare "Test" as a method but have no
      linked passing test case in the provided JUnit evidence. Gate failure when
      JUnit paths are supplied; warning when no JUnit paths are provided.

    - ``manual_review_required``: items that declare only non-Test methods
      (Inspection, Analysis, Demonstration). These cannot be automatically
      verified; they are listed as verified without a test. Not a gate
      failure by default.

    Args:
        dhf_path: Path to the DHF directory.
        junit_paths: JUnit XML files providing test evidence (optional).
        req_types: Requirement type codes to check (default: every
            requirement type in the config).
        item_ids: Restrict the scan to these items. A CR-scoped caller must pass
            them; scanning the whole DHF charges one CR with every pre-existing
            requirement that never declared a method.

    Returns a plain dict, not a gate envelope: callers fold it into their own.

        {
          "passed": bool,
          "missing_method": [{"id": str, "type": str, "title": str}],
          "unverified_test": [{"id": str, "type": str, "title": str}],
          "manual_review_required": [{"id": str, "type": str, "title": str, "methods": list[str]}],
          "summary": str,
        }
    """
    from dhfkit.store import open_store

    adapter = open_store(dhf_path)
    every_item = all_items = adapter.list_items()
    if item_ids is not None:
        in_scope = set(item_ids)
        all_items = [it for it in all_items if it.get("id") in in_scope]
    config = adapter.config

    # Resolve configured prefixes so custom prefixes (e.g. SYSREQ-) are handled correctly.
    default_types = req_types or tuple(config.requirement_types())
    prefix_to_code: dict[str, str] = {}
    for rt in default_types:
        dt = config.get_doc_type(rt)
        if dt:
            prefix_to_code[dt.prefix] = rt

    # Requirement IDs covered by passing tests
    tested, tested_points = verified(read_test_evidence(junit_paths))
    coverage, through = requirement_coverage(every_item, config, tested, tested_points)
    covered_by_test = tested | {uid for uid in through if coverage[uid] is None}

    missing_method: list[dict] = []
    unverified_test: list[dict] = []
    manual_review_required: list[dict] = []

    for item in all_items:
        uid = item.get("id", "")
        type_code = next((code for pfx, code in prefix_to_code.items() if uid.startswith(pfx)), None)
        if not type_code:
            continue

        methods = _methods(item)

        title = item.get("title", "")
        entry = {"id": uid, "type": type_code, "title": title}

        if not methods:
            missing_method.append(entry)
            continue

        test_methods = [m for m in methods if m == "Test"]
        non_test_methods = [m for m in methods if m in _NON_TEST_METHODS]

        if test_methods and uid not in covered_by_test:
            unverified_test.append(entry)

        if non_test_methods and not test_methods:
            manual_review_required.append({**entry, "methods": non_test_methods})

    has_junit = bool(junit_paths)
    # enforce_test_evidence=True: Test items without passing TCs always fail even
    # when no JUnit files are provided — used by the CR-scoped `verify tests`, where missing
    # evidence is itself the failure, not an acceptable "not yet checked" state.
    passed = not missing_method and (not unverified_test if (has_junit or enforce_test_evidence) else True)

    parts = []
    if missing_method:
        parts.append(f"{len(missing_method)} missing verification_method")
    if unverified_test:
        parts.append(f"{len(unverified_test)} unverified (Test method, no passing TC)")
    if manual_review_required:
        parts.append(f"{len(manual_review_required)} verified without a test")
    summary = ("PASS" if passed else "FAIL") + " — " + ", ".join(parts) if parts else "All verification checks passed."

    return {
        "passed": passed,
        "missing_method": missing_method,
        "unverified_test": unverified_test,
        "manual_review_required": manual_review_required,
        "summary": summary,
    }
