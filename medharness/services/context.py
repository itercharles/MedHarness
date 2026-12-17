"""What an AI agent reads before working on a CR.

One definition, which `build plan` and `build code` render into their prompts,
so the two stages cannot be told different things about the same CR.

The CR's own state sets the scope. Before `build plan` records
`affected_items`, choosing what to change needs every item; after, the agent
needs only what the CR affects, in full.
"""

from __future__ import annotations

from typing import Any

from medharness.services.traceability import coverage_matrices

_FULL_ITEM_FIELDS = (
    "id", "type", "title", "status",
    "description", "content", "verification_criteria",
)


def build_module_map(items: list[dict], config: Any) -> list[dict]:
    """Build a MODULE → SWDD → SRS resolution map for AI implementation context.

    Scans all SWDD items for their ``module`` field (→ MODULE) and ``implements``
    field (→ SRS), then groups them by MODULE to produce a structured map that
    shows which software modules own which design items and requirements.

    Args:
        items: All DHF items with their field data.
        config: ProjectConfig whose `software_module` and `design_detail` types are MODULE and SWDD.

    Returns:
        Sorted list of dicts:
        [
          {
            "module_id": str,
            "title": str,
            "swdds": [{"swdd_id": str, "title": str, "implements": [str]}, ...],
            "all_requirements": [str],   # deduplicated SRS IDs across all SWDDs
          },
          ...
        ]
        Empty when MODULE or SWDD doc types are not configured.
    """
    module_types = _codes(config, "software_module")
    swdd_types = _codes(config, "design_detail")
    if not module_types or not swdd_types:
        return []

    requirements = set(config.requirement_types())
    module_items = {it["id"]: it for it in items if it.get("type") in module_types}

    by_module: dict[str, list[dict]] = {}
    for it in items:
        if it.get("type") not in swdd_types:
            continue
        for mod_id in _linked(config, it, module_types):
            by_module.setdefault(mod_id, []).append(it)

    result = []
    for mod_id in sorted(by_module):
        mod_meta = module_items.get(mod_id, {})
        swdds = []
        all_reqs: list[str] = []
        for swdd in sorted(by_module[mod_id], key=lambda x: x["id"]):
            implements = _linked(config, swdd, requirements)
            swdds.append({
                "swdd_id": swdd["id"],
                "title": swdd.get("title", ""),
                "implements": implements,
            })
            all_reqs.extend(r for r in implements if r not in all_reqs)
        result.append({
            "module_id": mod_id,
            "title": mod_meta.get("title", ""),
            "swdds": swdds,
            "all_requirements": all_reqs,
        })

    for mod_id in sorted(module_items):
        if mod_id not in by_module:
            result.append({
                "module_id": mod_id,
                "title": module_items[mod_id].get("title", ""),
                "swdds": [],
                "all_requirements": [],
            })

    return sorted(result, key=lambda x: x["module_id"])


def cr_context(adapter: Any, cr_id: str) -> dict:
    """``{project, cr, scope, types, items, modules, risks}`` for one CR.

    ``scope`` is ``"affected"`` when the CR records ``affected_items`` — then
    ``items`` holds those items in full and ``modules`` only the modules that
    own them — and ``"whole_dhf"`` otherwise, with every item summarized and
    every module.
    """
    items = adapter.list_items()
    cr = adapter.get_item(cr_id)
    affected = set((cr or {}).get("affected_items") or [])
    modules = build_module_map(items, adapter.config)

    if affected:
        scope = "affected"
        chosen = [
            {**{f: it.get(f, "") for f in _FULL_ITEM_FIELDS},
             "tracelinks": it.get("all_linked_ids", [])}
            for it in items if it["id"] in affected
        ]
        modules = [
            m for m in modules
            if m["module_id"] in affected
            or affected & {s["swdd_id"] for s in m["swdds"]}
            or affected & set(m["all_requirements"])
        ]
    else:
        scope = "whole_dhf"
        chosen = [
            {"id": it["id"], "type": it.get("type", ""), "title": it.get("title", ""),
             "status": it.get("status", ""), "tracelinks": it.get("all_linked_ids", [])}
            for it in items
        ]

    return {
        "project": adapter.config.project_name,
        "cr": cr if cr else {"id": cr_id, "found": False},
        "scope": scope,
        "types": [
            {"code": dt["code"], "display_name": dt.get("display_name", ""),
             "description": dt.get("description", ""), "role": dt.get("role") or "", "links": _link_fields(dt)}
            for dt in adapter.list_item_types()
        ],
        "chains": [m.path for m in coverage_matrices(adapter.config)],
        "items": chosen,
        "modules": modules,
        "risks": _risks(items, adapter.config),
    }


def _link_fields(item_type: dict) -> list[dict]:
    """The link fields a type declares: where they point, and what they mean."""
    return [
        {"field": f["name"], "targets": list(f.get("target_types") or []),
         "meaning": f.get("description") or f.get("label") or ""}
        for f in item_type.get("fields") or []
        if isinstance(f, dict) and f.get("format") in ("relationship", "item_multiselect") and f.get("name")
    ]


def _as_list(value: Any) -> list:
    if isinstance(value, list):
        return value
    return [value] if value else []


def _codes(config: Any, role: str) -> set[str]:
    return {dt.code for dt in config.doc_types if dt.role == role}


def _linked(config: Any, item: dict, targets: set[str]) -> list[str]:
    """The IDs *item* names in the link fields its type declares toward *targets*."""
    ids = (str(i).strip() for field in config.links_to(item.get("type", ""), targets) for i in _as_list(item.get(field)))
    return list(dict.fromkeys(i for i in ids if i))


def _risks(items: list[dict], config: Any) -> list[dict]:
    """Every RISK with the RCMs that mitigate it; empty when either type is omitted."""
    risk_types = _codes(config, "risk")
    rcm_types = _codes(config, "risk_control")
    if not risk_types or not rcm_types:
        return []
    rcms = [it for it in items if it.get("type") in rcm_types]
    return [
        {
            "id": risk["id"],
            "title": risk.get("title", ""),
            "controls": [
                {"id": rcm["id"], "title": rcm.get("title", ""),
                 "implements": _linked(config, rcm, set(config.requirement_types()))}
                for rcm in rcms if risk["id"] in _linked(config, rcm, risk_types)
            ],
        }
        for risk in items if risk.get("type") in risk_types
    ]
