"""One update to a CR that answers every finding of `verify impact` a person can answer on the CR.

It proposes which items to name and leaves every judgement as `TODO`, which the check refuses, so
pasting it unread does not pass.
"""

from __future__ import annotations

import copy
import json
import shlex
from pathlib import Path

from medharness.services import design_validation
from medharness.services.impact import code_dependents, unreviewed_dependents

TODO = "TODO"


def proposed_update(store, cr_item: dict, changed_items: dict[str, list[str]], code_changed: list[str]) -> dict:
    """The CR fields to set, each whole, as `item update` replaces a field; only those that differ."""
    items, config, cr_id = store.list_items(), store.config, cr_item["id"]
    changed = [uid for bucket in ("created", "updated", "deleted") for uid in changed_items.get(bucket, []) if uid != cr_id]
    parents, missing_risk = design_validation.unsettled_scope(cr_item, items, config, changed_items)
    reviewed = _with(cr_item.get("reviewed_items"), {
        *unreviewed_dependents(store, cr_item, changed_items),
        *(parent for _, parent in parents),
        *(uid for modules in code_dependents(store, cr_item, code_changed, changed_items).values()
          for unsettled in modules.values() for uid in unsettled),
    })
    fields = {
        "affected_items": _with(cr_item.get("affected_items"), set(changed)),
        "reviewed_items": reviewed,
        "affected_risk_items": _with(cr_item.get("affected_risk_items"), set(missing_risk)),
    }
    update = {name: value for name, value in fields.items() if value != list(cr_item.get(name) or [])}
    analysis = _analysis(cr_item, config, changed_items, reviewed)
    if analysis is not None and analysis != cr_item.get("impact_analysis"):
        update["impact_analysis"] = analysis
    return update


def _with(current, more: set[str]) -> list[str]:
    current = list(current or [])
    return current + sorted(more - set(current))


def _analysis(cr_item: dict, config, changed_items: dict[str, list[str]], reviewed: list[str]) -> dict | None:
    """The CR's `impact_analysis` with an entry for all it leaves out; None for one that is malformed."""
    changed = [uid for bucket in ("created", "updated") for uid in changed_items.get(bucket, []) if uid != cr_item["id"]]
    analysis = copy.deepcopy(cr_item.get("impact_analysis"))
    if not analysis:
        analysis = {"assumptions": [], "anchors": [{"id": uid, "evidence": TODO} for uid in changed[:1]],
                    "unchanged": [], "created": [],
                    "dimensions": [{"dimension": name, "verdict": TODO, "reason": TODO}
                                   for name in design_validation.DIMENSIONS]}
    elif design_validation.impact_analysis_shape_errors(cr_item["id"], analysis, ""):
        return None
    for key, ids in (("unchanged", reviewed), ("created", [u for u in changed if u in changed_items.get("created", [])])):
        have = {entry["id"] for entry in analysis[key]} | (design_validation.reasoned(analysis) if key == "unchanged" else set())
        analysis[key] += [{"id": uid, "reason": TODO} for uid in ids if uid not in have]
    dimensions = {entry["dimension"]: entry for entry in analysis["dimensions"]}
    for uid in changed:
        entry = dimensions.get(design_validation.dimension_of(uid, config) or "")
        if entry is None:
            continue
        if entry["verdict"] != "required":
            entry.update(verdict="required", reason=TODO)
        if uid not in (entry.get("items") or []):
            entry["items"] = [*(entry.get("items") or []), uid]
    return analysis


def unowned_files(store, cr_item: dict, changed_items: dict[str, list[str]], code_changed: list[str]) -> list[str]:
    return [path for path, modules in code_dependents(store, cr_item, code_changed, changed_items).items() if "" in modules]


def as_command(dhf_path: Path, cr_id: str, update: dict) -> str:
    """The shell command that writes *update*, one entry a line so that each TODO is easy to find."""
    lines = []
    for name, value in update.items():
        if name == "impact_analysis":
            inner = [f'  {json.dumps(key)}: ' + ("[\n    " + ",\n    ".join(json.dumps(e, ensure_ascii=False) for e in entries)
                                                + "]" if entries else "[]") for key, entries in value.items()]
            lines.append(f'"{name}": {{\n' + ",\n".join(inner) + "}")
        else:
            lines.append(f"{json.dumps(name)}: {json.dumps(value)}")
    return (f"medharness --dhf {shlex.quote(str(dhf_path))} item update {cr_id} --data - <<'EOF'\n"
            "{" + ",\n ".join(lines) + "}\nEOF")
