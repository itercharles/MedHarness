"""`verify dhf` — schema, links, cycles and coverage across the DHF."""

from __future__ import annotations

import json
import os
import re
import shlex
import textwrap
from pathlib import Path
from typing import Any

from medharness.services.envelope import gate_result
from medharness.services.traceability import BOOKKEEPING_ROLES, analyse


#: The CR fields `build plan` records and `build code` and the gates read; `cr.yaml` must declare them.
CR_PLAN_FIELDS = (
    "triage_result", "impact_analysis", "implementation_notes",
    "affected_items", "reviewed_items", "affected_risk_items",
)


def missing_cr_fields(config) -> tuple[str, list[str]]:
    """The code of the project's CR type and the `CR_PLAN_FIELDS` it does not declare; none when it has no CR type."""
    doc_type = next((dt for dt in config.doc_types if dt.role == "change_request"), None)
    if doc_type is None:
        return "", []
    declared = {p.get("name") for p in doc_type.properties or [] if isinstance(p, dict)}
    return doc_type.code, [name for name in CR_PLAN_FIELDS if name not in declared]


def ci_structural_gate(
    dhf_path: Path,
    strict: bool = False,
) -> dict[str, Any]:
    """Run the DHF structural validation gate.

    Returns a dict with ``passed`` (bool) and ``results`` keyed by
    ``schema``, ``traceability``, and ``coverage``.  Each result entry
    is a dict with its own ``passed`` and details.
    """
    from dhfkit.store import open_store

    adapter = open_store(dhf_path)

    results: dict[str, Any] = {
        "coverage_gaps": [],
        "verification_gaps": [],
    }

    results["cr_type"], results["cr_fields_missing"] = missing_cr_fields(adapter.config)
    results["unknown_keys"] = [
        {"file": file, "key": key} for file, key in adapter.unknown_config_keys()
    ]

    r = adapter.validate_schema()
    results["schema"] = {
        "passed": r["valid"],
        "valid": r["valid"],
        "item_count": r["item_count"],
        "errors": r["errors"],
    }

    try:
        tr = analyse(adapter)
    except Exception as exc:  # noqa: BLE001
        # Reporting zero findings on a DHF the analysis could not read is a
        # pass indistinguishable from a sound one. Say it could not run.
        tr = {}
        results["traceability_error"] = f"links: traceability could not be checked: {exc}"
    coverage_list = tr.get("coverage", [])
    results["traceability"] = {
        "passed": tr.get("passed", True),
        "required": tr.get("required", {}),
        "dangling": tr.get("dangling", []),
        "mistyped": tr.get("mistyped", []),
        "cycles": tr.get("cycles", []),
        "coverage": coverage_list,
        "summary": tr.get("summary", ""),
    }

    # Structured extracts for machine consumers
    results["coverage_gaps"] = [
        {
            "matrix": c.get("matrix"),
            "parent_type": c.get("parent_type"),
            "child_type": c.get("child_type"),
            "uncovered": c.get("uncovered", []),
        }
        for c in coverage_list
        if not c.get("passed", True)
    ]

    # verification_criteria gaps: verifiable items missing the field
    _REQUIREMENTS = frozenset(adapter.config.requirement_types())
    verification_gaps = []
    try:
        for item in adapter.list_items():
            uid = item["id"]
            type_code = item["type"]
            if type_code in _REQUIREMENTS:
                vc = str(item.get("verification_criteria") or "").strip()
                if not vc:
                    verification_gaps.append({
                        "id": uid,
                        "type": type_code,
                        # The schema does not require the field, so the message says why it is asked for.
                        "issue": "verification_criteria is empty — an optional "
                                 "field, but §5.7 verification needs a stated "
                                 "criterion to verify against",
                    })
        results["placeholders"] = _placeholders(adapter)
        results["untitled"] = _untitled(adapter)
        results["unevaluated_risks"] = _unevaluated_risks(adapter)
        results["invalid_statuses"] = _invalid_statuses(adapter)
        results["completed_but_unmet"] = _completed_but_unmet(adapter, dhf_path)
        results["blind_spots"] = _blind_spots(adapter, dhf_path)
        results["unrelated_control_links"] = _unrelated_control_links(adapter)
        results["open_follow_ups"] = _open_follow_ups(adapter)
        unwritten = {p["id"] for p in results["placeholders"] if "content" in p["fields"]}
        results["repeats"] = [r for r in parent_repeats(adapter.list_items(), adapter.config) if r["id"] not in unwritten]
    except Exception as exc:  # noqa: BLE001
        # An unread DHF must fail, not read as one with no gaps.
        results["verification_gaps_error"] = (
            f"items: verification_criteria could not be checked: {exc}"
        )
    results["verification_gaps"] = verification_gaps

    findings = structural_findings(results, dhf_path, strict)
    errors = [f["issue"] for f in findings if f["severity"] == "error"]
    warnings = [f["issue"] for f in findings if f["severity"] == "warning"]
    schema_n = results.get("schema", {}).get("item_count", 0)
    return gate_result(
        "verify dhf", not errors,
        f"{schema_n} item(s) checked; {len(errors)} error(s), {len(warnings)} warning(s).",
        errors=errors, warnings=warnings, results=results, findings=findings,
    )


def _invalid_statuses(adapter) -> list[dict]:
    """Items whose `status` is not a state of their type: anyone can write one by hand."""
    found = []
    for item in adapter.list_items():
        allowed = adapter.config.valid_states(item.get("type", ""))
        status = item.get("status")
        if status and allowed is not None and status not in allowed:
            found.append({"id": item["id"], "type": item["type"], "status": status, "allowed": sorted(allowed)})
    return found


def _completed_but_unmet(adapter, dhf_path: Path) -> list[dict]:
    """Completed CRs that no REL lists yet, while the criteria of the move into `completed` are not met.

    One a REL lists is released or baselined, and its record is not asked for again.
    """
    from medharness.services.release import _auto_collect_crs
    from medharness.services.verify_release import RELEASABLE_STATE

    found = []
    for cr_id in _auto_collect_crs(dhf_path):
        unmet = adapter.unmet_criteria(cr_id, RELEASABLE_STATE)
        if unmet:
            found.append({"id": cr_id, "unmet": unmet})
    return found


def _open_follow_ups(adapter) -> list[dict]:
    """Each dimension a completed CR left to another change that no CR's `follows_up` names."""
    from medharness.services.design_validation import follow_ups
    from medharness.services.verify_release import RELEASABLE_STATE

    change_types = {dt.code for dt in adapter.config.doc_types if dt.role == "change_request"}
    crs = [item for item in adapter.list_items() if item["type"] in change_types]
    taken = {(uid, d.get("dimension")) for cr in crs
             for d in ((cr.get("impact_analysis") or {}).get("dimensions") or []) if isinstance(d, dict)
             for uid in (d.get("follows_up") or [])} if crs else set()
    return [{"id": cr["id"], "dimension": name, "reason": reason}
            for cr in sorted(crs, key=lambda c: c["id"]) if cr.get("status") == RELEASABLE_STATE
            for name, reason in follow_ups(cr).items() if (cr["id"], name) not in taken]




def _list(ids: list[str], limit: int = 20) -> str:
    return ", ".join(ids[:limit]) + (f" and {len(ids) - limit} more" if len(ids) > limit else "")


def _blind_spots(adapter, dhf_path: Path) -> list[dict]:
    """Where `verify impact` has nothing to follow in this project: ``{field, issue, fix}`` each.

    Computed from the items and config alone; each one names a kind of omission the checks cannot stop here.
    """
    from medharness.services.impact import chain_links, module_reach
    from medharness.services.traceability import coverage_matrices

    config, items = adapter.config, adapter.list_items()
    update = f"medharness --dhf {shlex.quote(str(dhf_path))} item update"
    found: list[dict] = []
    if config.impact_depth < 1:
        found.append({"field": "config.impact_depth",
                      "issue": "config: dependents and code are not checked: `impact_depth` is 0, so `verify impact` "
                               "follows no link from a changed item and no changed file to a requirement.",
                      "fix": f"set `impact_depth: 1` (or more) in {dhf_path}/config/global.yaml."})
    else:
        modules = module_reach(items, config)
        module_type = next((dt.code for dt in config.doc_types if dt.role == "software_module"), None)
        if module_type is None:
            found.append({"field": "code",
                          "issue": "code: not checked, as the project has no module type, so a changed source "
                                   "file reaches no requirement in `verify impact`.",
                          "fix": f"stop omitting MODULE in {dhf_path}/config/global.yaml and list the files each "
                                 "MODULE owns in its `paths`."})
        elif not any(m["paths"] for m in modules.values()):
            first = next(iter(modules), f"{module_type}-001")
            found.append({"field": "code",
                          "issue": f"code: not checked, as no {module_type} declares `paths`, so a changed source "
                                   f"file reaches no requirement in `verify impact`.",
                          "fix": f"{update} {first} --data '{{\"paths\": [\"src/<module>/\"]}}' "
                                 f"— list the files each {module_type} owns."})
        link = next((field for dt in config.doc_types if dt.role == "design_detail"
                     for field, targets in config.link_properties(dt.code).items() if module_type in targets),
                    "module")
        for module, reach in modules.items():
            if reach["paths"] and not reach["reaches"]:
                found.append({"field": module,
                              "issue": f"{module}: owns {_list(reach['paths'], 5)}, but no design item links to it, "
                                       f"so a change to those files is checked against no requirement.",
                              "fix": f"link the SWDD items that design it: {update} SWDD-NNN "
                                     f"--data '{{\"{link}\": [\"{module}\"]}}'"})
        root = dhf_path.resolve().parent
        for module, reach in modules.items():
            if gone := [entry for entry in reach["paths"] if not _names_a_file(root, entry)]:
                found.append({"field": f"paths.{module}",
                              "issue": f"{module}: owns {_list(gone, 5)}, which matches no file (a folder ends in `/`), "
                                       f"so a change to the code it is meant for is not checked.",
                              "fix": f"write each path from the top of the project, with `/` and in the letter case of the files: "
                                     f"{update} {module} --data '{{\"paths\": [\"<folder>/\"]}}'. "
                                     "Leave it if the code is still to be written."})
        found += _misplaced_design_paths(modules, dhf_path, update)
        in_a_module = {design for module in modules.values() for design in module["designs"]}
        design_types = {dt.code for dt in config.doc_types if dt.role == "design_detail"}
        for item in items:
            if modules and item.get("paths") and item.get("type") in design_types and item["id"] not in in_a_module:
                found.append({"field": f"paths.{item['id']}",
                              "issue": f"{item['id']}: lists `paths` but links to no module, so a change to those files does not reach it.",
                              "fix": f"link it to its module: {update} {item['id']} --data '{{\"{link}\": [\"<{module_type}>\"]}}'"})

    exempt = {dt.code for dt in config.doc_types if dt.role in BOOKKEEPING_ROLES}
    chain_types = {code for matrix in coverage_matrices(config) for code in matrix.path} - exempt
    linked = {end for pair in chain_links(items, config) for end in pair}
    isolated: dict[str, list[str]] = {}
    for item in items:
        doc_type = config.doc_type_of(item["id"])
        if doc_type and doc_type.code in chain_types and item["id"] not in linked:
            isolated.setdefault(doc_type.code, []).append(item["id"])
    for code, ids in sorted(isolated.items()):
        found.append({"field": f"links.{code}",
                      "issue": f"links: {len(ids)} {code} item(s) linked to nothing in a traceability chain "
                               f"({_list(sorted(ids))}), so a change to one reaches no other item.",
                      "fix": f"link each to its parent, or link its children to it: {update} <id> "
                             f"--data '{{\"<link field>\": [\"<id>\"]}}'"})

    in_use = {doc_type.code for item in items if (doc_type := config.doc_type_of(item["id"]))}
    for dt in config.doc_types:
        if (dt.code in in_use and dt.code not in exempt and dt.code not in chain_types
                and any(config.link_properties(dt.code).values())):
            found.append({"field": f"chains.{dt.code}",
                          "issue": f"chains: {dt.code} is in no traceability chain, so `verify impact` does not follow "
                                   f"its links: a change to a {dt.code} item asks nothing of what it links to.",
                          "fix": f"add {dt.code} to a `traceability_matrices` path in {dhf_path}/config/global.yaml, "
                                 f"or leave it out on purpose."})
    return found


def _names_a_file(root: Path, entry: str) -> bool:
    """Whether a `paths` entry matches something on disk, read as `verify impact` reads it, letter case included."""
    from medharness.services.impact import owns

    parts = entry.removesuffix("/").split("/")
    if not {"", ".", ".."}.isdisjoint(parts):
        return False
    if entry.endswith("/"):
        folder = root
        for part in parts:
            if not folder.is_dir() or part not in os.listdir(folder):
                return False
            folder /= part
        return folder.is_dir()
    literal = entry[:min((entry.find(c) for c in "*?[" if c in entry), default=len(entry))]
    folder = root / literal.rpartition("/")[0]
    within = (Path(top) / name for top, dirs, names in os.walk(folder) for name in names) if literal != entry else (
        folder.iterdir() if folder.is_dir() else ())
    return any(path.is_file() and owns(entry, path.relative_to(root).as_posix()) for path in within)


def _misplaced_design_paths(modules: dict[str, dict], dhf_path: Path, update: str) -> list[dict]:
    """`paths` of a design item that no module owns or that name nothing on disk: a change there would pass it by."""
    from medharness.services.impact import owns

    root = dhf_path.resolve().parent
    owned = [entry for module in modules.values() for entry in module["paths"]]
    of_design = {design: described["paths"] for module in modules.values() for design, described in module["designs"].items()}
    found = []
    for design, entries in sorted(of_design.items()):
        gone = [e for e in entries if not _names_a_file(root, e)]
        outside = [e for e in entries if e not in gone and not any(owns(o, e) for o in owned)]
        for wrong, why in ((gone, "which matches no file (a folder ends in `/`)"), (outside, "which no module owns")):
            if wrong:
                found.append({"field": f"paths.{design}",
                              "issue": f"{design}: describes {_list(wrong, 5)}, {why}, so a change to the code it is "
                                       f"meant for can pass it by.",
                              "fix": f"name the files it describes now: {update} {design} "
                                     f"--data '{{\"paths\": [\"<path>\"]}}'"})
    return found


def _unrelated_control_links(adapter) -> list[dict]:
    """A control that names requirements of two levels, where the lower one derives from no upper one it names."""
    from medharness.services.impact import parents

    config, items = adapter.config, adapter.list_items()
    up = parents(items, config)
    types = {it["id"]: it["type"] for it in items}
    requirement_types = set(config.requirement_types())
    found = []
    for item in items:
        doc_type = config.doc_type_of(item["id"])
        if doc_type is None or doc_type.role != "risk_control":
            continue
        named = [uid for uid in item.get("all_linked_ids") or [] if types.get(uid) in requirement_types]
        for uid in named:
            above = {p for p in up.get(uid, []) if types.get(p) in requirement_types}
            beside = {n for n in named if types[n] in {types[p] for p in above}}
            if beside and not above & beside:
                found.append({"id": item["id"], "requirement": uid, "parents": sorted(above), "named": sorted(beside)})
    return found


def _untitled(adapter) -> list[str]:
    """The items with a blank `title`; a SOUP item goes by its name and a release by its version."""
    return [item["id"] for item in adapter.list_items()
            if (dt := adapter.config.get_doc_type(item["type"])) and dt.role not in ("soup", "release")
            and any(p == "title" or isinstance(p, dict) and p.get("name") == "title" for p in dt.properties or [])
            and not str(item.get("title") or "").strip()]


def _placeholders(adapter) -> list[dict]:
    """Per item, the text fields (`short_text`, `long_text`) whose text matches one of the config's `placeholder_patterns`."""
    import re

    patterns = [re.compile(p, re.IGNORECASE) for p in adapter.config.placeholder_patterns]
    if not patterns:
        return []
    text_fields = {
        dt.code: [p["name"] for p in dt.properties or []
                  if isinstance(p, dict) and p.get("format") in ("short_text", "long_text")]
        for dt in adapter.config.doc_types
    }
    found = []
    for item in adapter.list_items():
        fields = [
            field for field in text_fields.get(item.get("type"), [])
            if isinstance(item.get(field), str) and any(p.search(item[field]) for p in patterns)
        ]
        if fields:
            found.append({"id": item["id"], "fields": fields})
    return found


#: What a risk evaluation consists of; a project's own RISK type is held only to those it declares.
_RISK_FIELDS = ("hazard", "effect", "severity_pre", "probability_pre", "severity_post", "probability_post",
                "risk_acceptability")


def _unevaluated_risks(adapter) -> list[dict]:
    """Per risk item, the fields of its evaluation that are blank, each with the values it takes."""
    asked = {dt.code: {p["name"]: "|".join(p.get("options") or ["value"]) for p in dt.properties or []
                       if isinstance(p, dict) and p.get("name") in _RISK_FIELDS}
             for dt in adapter.config.doc_types if dt.role == "risk"}
    return [{"id": item["id"], "fields": blank} for item in adapter.list_items()
            if (blank := {f: allowed for f, allowed in asked.get(item.get("type"), {}).items()
                          if not str(item.get(f) or "").strip()})]


#: A child sentence this close to one of its parent's repeats it; measured on ContourLab's DHF,
#: where every restatement scored 0.88 or more and nothing else above 0.78 (#541).
REPEAT_RATIO = 0.85
#: Shorter sentences ("The summary shall be shown.") match by chance.
REPEAT_MIN_WORDS = 8

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[a-z0-9]+")


def _sentences(text) -> list[tuple[str, list[str]]]:
    """``(sentence, its lower-case words)`` for each sentence of ``text``."""
    flat = " ".join(str(text or "").split())
    return [(s, _WORD.findall(s.lower())) for s in _SENTENCE_END.split(flat) if s.strip()]


def parent_repeats(items: list[dict], config, only: set[str] | None = None) -> list[dict]:
    """Per item and parent, the item's sentences that repeat one of the parent's almost word for word.

    The parents are the targets of the config's upstream `required_traceability` rules.
    ``{id, parent, sentences}``; ``only`` limits the items judged, not their parents.
    """
    from difflib import SequenceMatcher

    by_id = {item["id"]: item for item in items}
    found = []
    seen: set[tuple[str, str]] = set()
    for rule in config.required_traceability:
        if rule.direction != "upstream":
            continue
        targets = {rule.target_type, rule.or_target_type} - {None}
        for item in items:
            if item.get("type") != rule.source_type or (only is not None and item["id"] not in only):
                continue
            mine = [(s, words) for s, words in _sentences(item.get("content")) if len(words) >= REPEAT_MIN_WORDS]
            links = item.get(rule.field) or []
            for parent_id in links if isinstance(links, list) else [links]:
                parent = by_id.get(parent_id)
                if parent is None or parent.get("type") not in targets or (item["id"], parent_id) in seen:
                    continue
                seen.add((item["id"], parent_id))
                theirs = [words for _, words in _sentences(parent.get("content")) if words]
                repeated = [
                    s for s, words in mine
                    if any(SequenceMatcher(None, words, other, autojunk=False).ratio() >= REPEAT_RATIO for other in theirs)
                ]
                if repeated:
                    found.append({"id": item["id"], "parent": parent_id, "sentences": repeated})
    return found


def repeat_message(r: dict) -> str:
    n = len(r["sentences"])
    first = textwrap.shorten(r["sentences"][0], 80, placeholder="…")
    return (f"{r['id']}: {n} sentence{'s' if n > 1 else ''} repeat{'' if n > 1 else 's'} {r['parent']} "
            f"almost word for word, starting \"{first}\"")


def repeat_fix(r: dict, update: str) -> str:
    return (f"say in {r['id']} what it adds to {r['parent']}, or remove the sentence: "
            f"{update} {r['id']} --data '{{\"content\": \"<the text>\"}}'")


_ITEM_ID_RE = re.compile(r"^([A-Z]+-\d+)")


def structural_findings(results: dict, dhf_path: Path, strict: bool) -> list[dict]:
    """Every structural finding once: what it is, whether it blocks, and how to fix it.

    ``{kind, severity, field, issue, fix}``. The gate's ``errors`` and ``warnings``,
    the lines `verify dhf` prints and the fix pass of `build plan` are all read from
    this list, so a finding added here reaches all of them. ``fix`` is a command with the
    real ``--dhf`` path where one exists.
    """
    update = f"medharness --dhf {shlex.quote(str(dhf_path))} item update"
    found: list[dict] = []

    def add(kind: str, severity: str, field: str, issue: str, fix: str) -> None:
        found.append({"kind": kind, "severity": severity, "field": field, "issue": issue, "fix": fix})

    for err in (results.get("schema") or {}).get("errors") or []:
        match = _ITEM_ID_RE.match(str(err))
        err = str(err) if _ITEM_ID_RE.match(str(err)) else f"schema: {err}"
        add("schema", "error", "schema", err,
            f"{update} {match.group(1)} --data '{{\"<field>\": \"<value>\"}}'" if match
            else "Correct the file the message names, then run `medharness verify dhf`.")

    schema = results.get("schema") or {}
    if schema.get("valid") and schema.get("item_count") == 0:
        add("empty", "warning", "items", "items: the DHF has none, so nothing was checked.",
            "create items with `medharness item create`, or start from the sample with `medharness init`.")

    trace = results.get("traceability") or {}
    for failure in (trace.get("required") or {}).get("failures", []):
        target = failure.get("target_type")
        add("required", "error", f"traceability.required.{failure.get('field') or 'links'}",
            f"{failure.get('id')}: {failure.get('issue')}",
            f"{update} {failure['id']} --data '{{\"{failure['field']}\": [\"<{target} id>\"]}}'"
            if failure.get("direction") == "upstream"
            else f"create a {target} item that links to {failure.get('id')}.")
    for d in trace.get("dangling", []):
        add("dangling", "error", f"traceability.dangling.{d['field']}", dangling_message(d),
            "correct the ID in the source item, or create the target. The link exists but resolves to nothing.")
    for m in trace.get("mistyped", []):
        add("link-type", "error", f"traceability.mistyped.{m['field']}", mistyped_message(m),
            "link to an item of a type the field accepts, or move the link to the field that takes that type.")
    for cycle in trace.get("cycles", []):
        add("cycle", "error", "traceability.cycle", cycle_message(cycle),
            "the V-model is directed. Remove whichever link reverses the chain so each item has an origin.")

    # Uncovered items block only under --strict; anywhere else they
    # are a gap in design still to be written, not a broken reference.
    for gap in results.get("coverage_gaps", []):
        uncovered = gap.get("uncovered") or []
        add("coverage", "error" if strict else "warning", f"traceability.coverage.{gap['parent_type']}",
            f"coverage: {len(uncovered)} {gap['parent_type']} {'has' if len(uncovered) == 1 else 'have'} "
            f"no {gap['child_type']} ({_list(uncovered)})",
            f"link a {gap['child_type']} item to each uncovered {gap['parent_type']} "
            f"({', '.join(uncovered[:20])}{', ...' if len(uncovered) > 20 else ''}).")
    for gap in results.get("verification_gaps", []):
        add("verification", "warning", f"{gap['id']}.verification_criteria", f"{gap['id']}: {gap['issue']}",
            f"{update} {gap['id']} --data '{{\"verification_criteria\": \"<how this is verified>\"}}'")
    # A status that is no state of its type is a broken record, like a broken link.
    for bad in results.get("invalid_statuses", []):
        add("status", "error", f"{bad['id']}.status",
            f"{bad['id']}: status '{bad['status']}' is not a state of {bad['type']} (one of {', '.join(bad['allowed'])})",
            f"{update} {bad['id']} --data '{{\"status\": \"{bad['allowed'][0]}\"}}'")
    # A CR that says it is done and lacks what finishing it asks is a claim nothing backs; like an
    # uncovered item it advises, and blocks under --strict. A release asks again regardless.
    for done in results.get("completed_but_unmet", []):
        first = done["unmet"][0]
        add("completed", "error" if strict else "warning", f"{done['id']}.{first['field']}",
            f"{done['id']}: completed, but " + "; ".join(f"`{c['field']}` is missing or says nothing ({c['name']})" for c in done["unmet"]),
            f"{update} {done['id']} --data '{{\"{first['field']}\": \"<the record>\"}}'")
    # Content that still says nothing is design to be written, like an uncovered
    # item: it advises, and blocks under --strict.
    for p in results.get("placeholders", []):
        add("placeholder", "error" if strict else "warning", f"{p['id']}.{p['fields'][0]}",
            f"{p['id']}: placeholder text in {', '.join(p['fields'])}",
            f"{update} {p['id']} --data '{json.dumps({f: '<the real text>' for f in p['fields']})}'")
    # New checks: warnings, even under --strict, until the next major.
    for uid in results.get("untitled", []):
        add("title", "warning", f"{uid}.title", f"{uid}: has no title",
            f"{update} {uid} --data '{{\"title\": \"<what it is, in a few words>\"}}'")
    for r in results.get("unevaluated_risks", []):
        add("risk", "warning", f"{r['id']}.{next(iter(r['fields']))}",
            f"{r['id']}: the risk is not evaluated: {', '.join(r['fields'])} {'is' if len(r['fields']) == 1 else 'are'} blank",
            f"{update} {r['id']} --data '{json.dumps({f: f'<{allowed}>' for f, allowed in r['fields'].items()})}'")
    # Work a finished change handed on: it stays in view until a CR takes it up, and never blocks.
    for open_ in results.get("open_follow_ups", []):
        add("follow-up", "warning", f"{open_['id']}.impact_analysis.{open_['dimension']}",
            f"{open_['id']}: its {open_['dimension']} follow-up is taken up by no CR: {open_['reason']}",
            f"the CR that takes it up lists {open_['id']} under `follows_up` on its {open_['dimension']} dimension.")
    # A similarity score is a heuristic: it advises, and never blocks, even under --strict.
    for r in results.get("repeats", []):
        add("repeats", "warning", f"{r['id']}.content", repeat_message(r), repeat_fix(r, update))
    for r in results.get("unrelated_control_links", []):
        add("links", "warning", f"{r['id']}.{r['requirement']}",
            f"{r['id']}: names {r['requirement']}, whose parent is {', '.join(r['parents'])}, beside {', '.join(r['named'])}: "
            f"one of these links is wrong, or one is missing.",
            f"read what {r['id']} does, and link it to the requirement that states it and to that requirement's parent.")
    # How far the checks reach, not a defect in a record: never blocks, even under --strict.
    for spot in results.get("blind_spots", []):
        add("blind", "warning", f"blind.{spot['field']}", spot["issue"], spot["fix"])
    for unknown in results.get("unknown_keys", []):
        add("config-key", "warning", f"config.unknown.{unknown['key']}",
            f"{unknown['file']}: unknown key '{unknown['key']}', which MedHarness does not read",
            "correct its spelling or remove it; configuration.md lists every key.")
    if results.get("cr_fields_missing"):
        add("cr-fields", "error", "config.cr_fields",
            f"config: {results['cr_type']} does not declare {', '.join(results['cr_fields_missing'])}, which "
            f"`build plan` records and `build code` and the gates read",
            f"add them to the {results['cr_type']} type in config/doc_types/, as the shipped cr.yaml declares them.")
    # A check that could not run is an error, not silence: reporting zero gaps
    # because the items would not load is the same output as a clean DHF.
    for key in ("verification_gaps_error", "traceability_error"):
        # An item file that cannot be read stops these checks too: it is reported once, above.
        if results.get(key) and not any(str(e) in results[key] for e in (results.get("schema") or {}).get("errors") or []):
            add("unchecked", "error", key, results[key],
                "run `medharness verify dhf` and read what it reports.")
    return found


def dangling_message(d: dict) -> str:
    return f"{d['source']}: {d['field']} → {d['target']}, which does not exist"


def mistyped_message(m: dict) -> str:
    return f"{m['source']}: {m['field']} → {m['target']}, but {m['found']} is not one of {', '.join(m['expected'])}"


def cycle_message(cycle: list[str]) -> str:
    path = " → ".join(cycle + [cycle[0]]) if len(cycle) > 1 else f"{cycle[0]} → itself"
    return f"links: traceability cycle {path}"
