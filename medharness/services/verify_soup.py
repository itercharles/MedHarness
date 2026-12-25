"""`verify soup` — the SOUP register against what ships, and against OSV."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from dhfkit.sbom import is_a_range
from medharness.services.envelope import envelope_from


def _parse_accepted_vulns(item: dict, soup_id: str) -> tuple[dict[str, str], list[str]]:
    """Read a SOUP item's ``accepted_vulns`` into {vuln_id: rationale}.

    IEC 62304 §8.1.2 requires SOUP anomalies to be *evaluated*, not necessarily
    fixed. An acceptance is only honoured when it names specific vulnerability
    IDs and records why they are acceptable — a bare ID carries no assessment, and
    blanket acceptance would silently absorb newly published CVEs. One entry may
    name several, in `ids`, under one rationale.

    Returns ({vuln_id: rationale}, malformed_entry_messages).
    """
    accepted: dict[str, str] = {}
    problems: list[str] = []

    for entry in item.get("accepted_vulns") or []:
        if not isinstance(entry, dict):
            problems.append(
                f"{soup_id}: accepted_vulns entry {entry!r} must be a mapping with "
                "'id' (or 'ids') and 'rationale'; the vulnerability still blocks."
            )
            continue
        ids = entry.get("ids") if "ids" in entry else [entry.get("id")]
        if not isinstance(ids, list):
            problems.append(f"{soup_id}: accepted_vulns entry's 'ids' must be a list of vulnerability IDs.")
            continue
        vuln_ids = [str(i or "").strip() for i in ids]
        rationale = str(entry.get("rationale") or "").strip()
        if not vuln_ids or not all(vuln_ids):
            problems.append(f"{soup_id}: accepted_vulns entry is missing 'id'" + (" or has an empty one in 'ids'." if "ids" in entry else "."))
            continue
        if not rationale:
            problems.append(
                f"{soup_id}: accepted_vulns entry {', '.join(vuln_ids)} is missing 'rationale'; "
                "record why the vulnerability is acceptable or it will keep blocking."
            )
            continue
        accepted.update(dict.fromkeys(vuln_ids, rationale))

    return accepted, problems


_VULN_DETAIL_BUDGET = 25


# osv.dev refuses a querybatch of more than 1000 queries.
_OSV_BATCH_LIMIT = 1000


def _post_querybatch(queries: list[dict]) -> list[dict]:
    req = urllib.request.Request(
        "https://api.osv.dev/v1/querybatch",
        data=json.dumps({"queries": queries}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            results = json.loads(resp.read()).get("results", [])
    except (ValueError, http.client.HTTPException) as exc:
        raise OSError(f"no readable answer from osv.dev: {exc}") from exc
    if not isinstance(results, list) or len(results) != len(queries):
        raise OSError(f"no readable answer from osv.dev: {len(queries)} queries, "
                      f"{len(results) if isinstance(results, list) else 'no list of'} results")
    return results


def osv_querybatch(queries: list[dict]) -> list[dict]:
    """osv.dev's querybatch results, one per query, every page of each collected.

    Sent in batches of at most 1000. A result carrying ``next_page_token`` has more
    vulnerabilities: its query is asked again with that ``page_token`` until none
    comes back. Raises OSError when unreachable.
    """
    results: list[dict] = [{"vulns": []} for _ in queries]
    pending = list(enumerate(queries))
    while pending:
        next_pages = []
        for start in range(0, len(pending), _OSV_BATCH_LIMIT):
            chunk = pending[start:start + _OSV_BATCH_LIMIT]
            for (index, query), answer in zip(chunk, _post_querybatch([q for _, q in chunk])):
                results[index]["vulns"] += answer.get("vulns") or []
                if answer.get("next_page_token"):
                    next_pages.append((index, {**query, "page_token": answer["next_page_token"]}))
        pending = next_pages
    return results


def osv_vuln(vuln_id: str) -> dict:
    """osv.dev's record for one vulnerability, or ``{}`` when it cannot be read."""
    try:
        with urllib.request.urlopen(f"https://api.osv.dev/v1/vulns/{vuln_id}", timeout=10) as resp:
            return json.loads(resp.read())
    except (OSError, ValueError, http.client.HTTPException):
        return {}


def _package_key(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def _fixed_in(detail: dict, package: str) -> list[str]:
    """The versions of *package* the record says fix it, one per affected release line; commits are left out."""
    return list(dict.fromkeys(
        str(event["fixed"])
        for affected in detail.get("affected") or []
        if _package_key(str((affected.get("package") or {}).get("name") or "")) == _package_key(package)
        for span in affected.get("ranges") or [] if span.get("type") != "GIT"
        for event in span.get("events") or [] if event.get("fixed")))


def _one_per_vulnerability(entries: list[dict]) -> list[dict]:
    """Merge the records that share an ID: OSV lists one vulnerability under its GHSA, CVE and PYSEC IDs.

    Each entry is a :func:`_vuln_detail`; the merged one keeps the first record's ID and whatever it lacked.
    """
    merged: list[dict] = []
    for entry in entries:
        same = [m for m in merged if m["names"] & entry["names"]]
        if not same:
            merged.append(dict(entry))
            continue
        into = same[0]
        for other in (*same[1:], entry):
            into["names"] = into["names"] | other["names"]
            for field in ("summary", "severity", "fixed"):
                into[field] = into[field] or other[field]
        merged = [m for m in merged if not any(m is s for s in same[1:])]
    return merged


def _finding(item: dict, v: dict) -> str:
    also = sorted(v["names"] - {v["id"]})
    return (f"{item['soup_id']}: {item['name']}@{item['version']} has {v['id']}"
            + (f" (also {', '.join(also)})" if also else "") + " — "
            + (f"[{v['severity']}] " if v["severity"] else "") + (v["summary"] or v["url"] or "see osv.dev")
            + (f" (fixed in {', '.join(v['fixed'])})" if v["fixed"] else ""))


def _vuln_detail(vuln_id: str, batch_entry: dict, package: str, *, fetch: bool,
                 lookup: Callable[[str], dict]) -> dict:
    """Build a reportable vulnerability record for *vuln_id* in *package*.

    osv.dev's ``querybatch`` returns only ``id`` and ``modified`` — summary and
    severity live on the per-vulnerability endpoint — so a batch entry alone
    cannot describe what is wrong, nor name its other IDs. Look that detail up when *fetch* is set, and
    always emit a URL so the finding stays actionable if the lookup fails.
    """
    summary = batch_entry.get("summary") or ""
    severity = (
        batch_entry.get("database_specific", {}).get("severity")
        or (batch_entry.get("severity") or [{}])[0].get("score", "")
    )

    detail: dict = {}
    if fetch and vuln_id:
        # An empty record leaves summary empty; the URL below still identifies it.
        detail = lookup(vuln_id)
        summary = summary or detail.get("summary") or (detail.get("details") or "").split("\n")[0]
        severity = severity or detail.get("database_specific", {}).get("severity") or ""

    return {
        "id": vuln_id,
        "names": {vuln_id, *(detail.get("aliases") or [])},
        "fixed": _fixed_in(detail, package),
        "summary": summary.strip()[:200],
        "severity": severity,
        "url": f"https://osv.dev/vulnerability/{vuln_id}" if vuln_id else "",
    }


def _refused(exc: urllib.error.HTTPError) -> bool:
    """A 4xx is osv.dev refusing the query itself; a 429 is a rate limit, an outage like a 5xx."""
    return 400 <= exc.code < 500 and exc.code != 429


def _drift_messages(drift: dict) -> list[str]:
    """The drift findings that change severity with `--strict`."""
    return [
        f"soup: {name} ships but has no SOUP item — it is also never scanned for "
        f"vulnerabilities." for name in drift.get("undocumented", [])
    ] + list(drift.get("misversioned", []))


def soup_gate(
    dhf_path: Path,
    *,
    on_unreachable: str = "fail",
    dependency_files: list[Path] | None = None,
    strict: bool = False,
    query: Callable[[list[dict]], list[dict]] = osv_querybatch,
    lookup: Callable[[str], dict] = osv_vuln,
) -> dict:
    """The SOUP register against the manifests, and against known CVEs.

    Both halves of IEC 62304 §8.1.2, because asking them separately gives a
    dangerous answer: a package in a lockfile with no SOUP item is never queried
    for vulnerabilities at all. It does not come back clean — it comes back
    absent.

    Drift warns by default so a project backfilling its register is not blocked;
    `strict` makes an undocumented or misversioned component fail.


    For each SOUP item that has both ``name`` and ``ecosystem`` fields, queries
    https://api.osv.dev/v1/querybatch and reports known vulnerabilities.

    Items without an ``ecosystem`` field are skipped with a note so adopters can
    add the field without breaking CI.

    A vulnerability listed in the item's ``accepted_vulns`` (with a rationale) is
    reported as accepted rather than blocking — see :func:`_parse_accepted_vulns`.

    *query* and *lookup* are the two osv.dev calls, ``osv_querybatch`` and
    ``osv_vuln``; a test passes its own.

    Args:
        on_unreachable: ``"fail"`` (default) treats an unreachable osv.dev as a gate
            failure. ``"warn"`` reports the outage but leaves the gate passing, for
            air-gapped or proxy-restricted pipelines where the scan runs elsewhere.

    Returns:
        {
          "passed": bool,
          "soup_count": int,
          "checked_count": int,
          "vulnerable": [{"soup_id", "name", "version", "vulns": [...]}],
          "accepted": [{"soup_id", "name", "version", "vuln_id", "rationale"}],
          "skipped": [{"soup_id", "reason"}],
          "acceptance_problems": [str],
          "summary": str,
        }
    """
    from dhfkit.store import open_store

    adapter = open_store(dhf_path)
    all_items = adapter.list_items()
    soup_types = {dt.code for dt in adapter.config.doc_types if dt.role == "soup"}
    soup_items = [it for it in all_items if it.get("type") in soup_types]
    from medharness.services.soup_sync import unread_manifests

    drift = _soup_drift(dhf_path, soup_items, dependency_files)
    drift_blocks = strict and bool(drift["undocumented"] or drift["misversioned"])

    checkable: list[dict] = []
    skipped: list[dict] = []
    acceptance_problems: list[str] = []

    for item in soup_items:
        soup_id = item.get("id", "?")
        name = str(item.get("name") or "").strip()
        version = str(item.get("version") or "").strip()
        ecosystem = str(item.get("ecosystem") or "").strip()
        accepted, problems = _parse_accepted_vulns(item, soup_id)
        acceptance_problems.extend(problems)
        if not name or not version:
            skipped.append({"soup_id": soup_id, "reason": "missing name or version"})
            continue
        if not ecosystem:
            skipped.append({"soup_id": soup_id, "reason": "no ecosystem recorded, so osv.dev was not asked; set `ecosystem` (PyPI, npm, NuGet…) if it is a package"})
            continue
        if is_a_range(version):
            skipped.append({"soup_id": soup_id, "reason": (
                f"version {version!r} is a range, not a version — record the one in use, "
                f"or pass the lockfile to `build soup`")})
            continue
        checkable.append({
            "soup_id": soup_id, "name": name, "version": version,
            "ecosystem": ecosystem, "accepted": accepted,
        })

    base_errors = _drift_messages(drift) if drift_blocks else []
    base_warnings = (
        list(acceptance_problems)
        + [f"{item['soup_id']}: was not checked: {item['reason']}" for item in skipped]
        + ([] if drift_blocks else _drift_messages(drift))
        + [f"{soup_id}: has no purpose recorded — §8.1.2 asks why the component "
           f"is used." for soup_id in drift["undescribed"]]
        + [f"{soup_id}: not shipped: no manifest resolves it; if it ships, list its source in soup-sources.yaml"
           for soup_id in drift["no_longer_shipped"]]
        + list(drift["errors"])
        + [f"soup: {name} is not read, so its packages are matched to no SOUP item and asked of no CVE "
           "database; list them in soup-sources.yaml" for name in unread_manifests(dhf_path, dependency_files)]
    )

    def outcome(passed: bool, summary: str, *, errors: list[str], warnings: list[str],
               checked: int = 0, vulnerable: list[dict] = (), accepted: list[dict] = ()) -> dict:
        return envelope_from("verify soup", {
            "passed": passed and not drift_blocks,
            "errors": base_errors + errors,
            "warnings": base_warnings + warnings,
            "soup_count": len(soup_items),
            "checked_count": checked,
            "vulnerable": list(vulnerable),
            "accepted": list(accepted),
            "skipped": skipped,
            "acceptance_problems": acceptance_problems,
            "drift": drift,
            "summary": summary,
        })

    if not checkable:
        n_soup = len(soup_items)
        if n_soup:
            return outcome(True, f"0 of {n_soup} SOUP item(s) scanned: none has a version and an ecosystem.",
                           errors=[], warnings=[])
        return outcome(True, "No SOUP items in DHF.", errors=[],
                       warnings=["soup: no SOUP items in the DHF, so nothing was scanned. Run `medharness build soup` to fill "
                                 "the register from your dependency files; a product that ships no third-party component needs none."])

    queries = [
        {"package": {"name": c["name"], "ecosystem": c["ecosystem"]}, "version": c["version"]}
        for c in checkable
    ]
    refused: list[str] = []
    try:
        try:
            results = query(queries)
        except urllib.error.HTTPError as exc:
            if not _refused(exc):
                raise
            # osv.dev refuses the whole batch for one query it cannot read, such as an
            # ecosystem it does not know. That is the item's data, not an outage: ask
            # for each item alone and name the ones refused.
            results = []
            for meta, single in zip(checkable, queries):
                try:
                    results += query([single])
                except urllib.error.HTTPError as one:
                    if not _refused(one):
                        raise
                    results.append({})
                    refused.append(f"{meta['soup_id']}: {meta['name']} (ecosystem {meta['ecosystem']!r}) "
                                   f"was refused by osv.dev (HTTP {one.code}) and not checked — "
                                   f"is the ecosystem spelt as osv.dev names it (PyPI, npm, Go, …)?")
    except OSError as exc:
        tolerated = on_unreachable == "warn"
        outage = f"osv: osv.dev unreachable: {exc}"
        return outcome(tolerated, (
            f"SOUP vulnerability scan skipped — osv.dev unreachable ({exc}). "
            "Gate tolerated the outage (--on-unreachable warn); scan SOUP through "
            "your offline process to keep IEC 62304 §8.1.2 evidence complete."
            if tolerated
            else f"SOUP vulnerability check failed: {exc}"
        ), errors=[] if tolerated else [outage], warnings=[outage] if tolerated else [])

    vulnerable: list[dict] = []
    accepted_found: list[dict] = []
    detail_budget = _VULN_DETAIL_BUDGET
    for meta, result in zip(checkable, results):
        vulns_raw = result.get("vulns") or []
        if not vulns_raw:
            continue
        records: list[dict] = []
        for v in vulns_raw:
            vuln_id = v.get("id", "")
            if any(vuln_id in r["names"] for r in records):
                continue
            # An ID accepted as it stands needs no look at its record.
            look = vuln_id not in meta["accepted"]
            records.append(_vuln_detail(vuln_id, v, meta["name"], fetch=look and detail_budget > 0, lookup=lookup))
            detail_budget -= look
        blocking = []
        for record in _one_per_vulnerability(records):
            vuln_id = next((i for i in meta["accepted"] if i in record["names"]), None)
            if vuln_id is not None:
                accepted_found.append({
                    "soup_id": meta["soup_id"],
                    "name": meta["name"],
                    "version": meta["version"],
                    "vuln_id": vuln_id,
                    "rationale": meta["accepted"][vuln_id],
                })
                continue
            blocking.append(record)
        if blocking:
            vulnerable.append({
                "soup_id": meta["soup_id"],
                "name": meta["name"],
                "version": meta["version"],
                "vulns": blocking,
            })

    passed = not vulnerable and not refused
    n_vuln = sum(len(v["vulns"]) for v in vulnerable)
    summary_parts = [
        f"{len(soup_items)} SOUP item(s), {len(checkable)} checked.",
        f"{n_vuln} unresolved vulnerability(-ies) across {len(vulnerable)} item(s)."
        if not passed
        else "No unresolved vulnerabilities found.",
    ]
    if accepted_found:
        summary_parts.append(f"{len(accepted_found)} documented as accepted.")
    return outcome(
        passed, " ".join(summary_parts), checked=len(checkable),
        vulnerable=vulnerable, accepted=accepted_found,
        # Phrased exactly as a reader needs it — severity and a URL fallback
        # included — so the CLI renders the envelope instead of rebuilding the
        # same line beside it.
        errors=[
            _finding(item, v) for item in vulnerable for v in item["vulns"]
        ] + refused,
        warnings=[
            f"{a['soup_id']}: {a['vuln_id']} accepted — {a['rationale']}"
            for a in accepted_found
        ],
    )


def _soup_drift(
    dhf_path: Path,
    soup_items: list[dict],
    dependency_files: list[Path] | None,
) -> dict:
    """The register against the manifests, read-only.

    Writing back is a separate action: a gate that edits the DHF it is judging
    has no business being a gate.
    """
    from medharness.services.soup_sync import (
        collect_manifest_packages,
        diff_against_dhf,
    )

    packages, _parsed, errors = collect_manifest_packages(
        dhf_path, list(dependency_files or [])
    )
    diff = diff_against_dhf(packages, soup_items)
    return {
        "manifests_read": len(packages),
        "undocumented": list(dict.fromkeys(p["name"] for p in diff["to_create"])),
        "misversioned": [
            f"{e['item']['id']}: records {e['old_version']}, ships {e['pkg']['version']}"
            for e in diff["misversioned"]
        ],
        "no_longer_shipped": [it["id"] for it in diff["not_shipped"]],
        # An entry with no purpose satisfies "is it documented" and answers
        # nothing §8.1.2 asks. `build soup` leaves it empty rather than filling
        # in "Dependency from PyPI", so the gap is visible instead of
        # papered over.
        "undescribed": sorted(
            it["id"] for it in soup_items if not str(it.get("purpose") or "").strip()
        ),
        "errors": errors,
    }
