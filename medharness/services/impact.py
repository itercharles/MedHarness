"""What a change reaches: the items that depend on the ones it changed.

Pure, like `traceability`: items and a config in, a mapping out. The graph is the
project's own — items whose type sits in a traceability chain, linked through fields that
declare `target_types`. A CR's `affected_items` or `affected_risk_items` is bookkeeping
about a change, not a design dependency, and neither is a defect's list of violated
requirements, so none of them drag the CR into the impact of what it changes.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
from typing import Any

from medharness.services.traceability import _ids, coverage_matrices, link_targets


NEAR_DUPLICATE_RATIO = 0.75


def chain_links(items: list[dict], config: Any) -> list[tuple[str, str]]:
    """``(item, target)`` for each typed link an item in a traceability chain carries."""
    chain_types = {code for matrix in coverage_matrices(config) for code in matrix.path}
    links = []
    for item in items:
        doc_type = config.doc_type_of(item["id"])
        if doc_type is None or doc_type.code not in chain_types:
            continue
        for field, allowed in config.link_properties(doc_type.code).items():
            if allowed:
                links.extend((item["id"], target) for target in _ids(item.get(field)))
    return links


def parents(items: list[dict], config: Any) -> dict[str, list[str]]:
    """``{item: [the items it depends on]}``: the edges `dependents` follows, reversed."""
    up: dict[str, list[str]] = {}
    for item, target in chain_links(items, config):
        up.setdefault(item, []).append(target)
    return up


def closest_same_type(item: dict, items: list[dict], excluded: set[str]) -> tuple[str, float] | None:
    """The item of the same type, outside ``excluded``, whose title and content read most like ``item``'s."""
    def text(it: dict) -> str:
        return " ".join(f"{it.get('title', '')} {it.get('content', '')}".lower().split())

    mine = text(item)
    if not mine:
        return None
    best = None
    for other in items:
        if other["id"] == item["id"] or other["id"] in excluded or other.get("type") != item.get("type"):
            continue
        theirs = text(other)
        if not theirs:
            continue
        ratio = SequenceMatcher(None, mine, theirs).ratio()
        if best is None or ratio > best[1]:
            best = (other["id"], ratio)
    return best


def dependents(items: list[dict], config: Any, changed: set[str], depth: int) -> dict[str, list[str]]:
    """``{dependent: [changed items it depends on]}`` within ``depth`` links of a changed item."""
    depends_on_me: dict[str, list[str]] = {}
    for item, target in chain_links(items, config):
        depends_on_me.setdefault(target, []).append(item)

    reached: dict[str, set[str]] = {}
    for origin in sorted(changed):
        seen, frontier = {origin}, [origin]
        for _ in range(depth):
            frontier = [dep for node in frontier for dep in depends_on_me.get(node, []) if dep not in seen]
            seen.update(frontier)
            for dep in frontier:
                reached.setdefault(dep, set()).add(origin)
    return {dep: sorted(origins) for dep, origins in sorted(reached.items())}


def unreviewed_dependents(store, cr_item: dict | None, dhf_item_changes: dict[str, list[str]]) -> dict[str, list[str]]:
    """Items that depend on one the branch changed, and are neither changed nor reviewed."""
    depth = store.config.impact_depth
    if cr_item is None or depth < 1:
        return {}
    changed = set(dhf_item_changes["created"] + dhf_item_changes["updated"] + dhf_item_changes["deleted"])
    origins = set(dhf_item_changes["updated"]) - {cr_item["id"]}
    reached = dependents(store.list_items(), store.config, origins, depth)
    settled = changed | set(cr_item.get("reviewed_items") or []) | {cr_item["id"]}
    return {dep: origins_ for dep, origins_ in reached.items() if dep not in settled}


def _matches(entry: str, path: str) -> bool:
    return path.startswith(entry) if entry.endswith("/") else path == entry or fnmatchcase(path, entry)


def owns(entry: str, path: str) -> bool:
    """Whether a `paths` entry covers a changed file, or a submodule that holds what it names.

    Git reports a submodule as one file at its folder, so what lies inside may have changed.
    """
    return _matches(entry, path) or entry.startswith(f"{path}/")


def exempts(entry: str, path: str) -> bool:
    """Whether an `unowned_paths` entry covers all of a changed file or submodule."""
    return _matches(entry, path) or entry == f"{path}/"


def owners_beside(root: Path, items: list[dict], config: Any, path: str) -> list[str]:
    """The modules that own another file in the folder of *path*: one of them most likely owns it too.

    Files at the top of the project are no hint: a manifest there sits beside anything.
    """
    folder = (root / path).parent
    if folder == root or not folder.is_dir():
        return []
    beside = [p.relative_to(root).as_posix() for p in folder.iterdir() if p.is_file() and p != root / path]
    return [name for name, module in module_reach(items, config).items()
            if any(owns(entry, other) for entry in module["paths"] for other in beside)]


def overlaps(entry: str, other: str) -> bool:
    """Whether two `paths` entries can name the same file, read from the text of the entries alone."""
    return _matches(entry, other) or _matches(other, entry)


def described_by(design: dict, config: Any) -> set[str]:
    """What a design item links to besides its module: the requirements it implements."""
    module_type = next((dt.code for dt in config.doc_types if dt.role == "software_module"), None)
    return {t for field, allowed in config.link_properties(config.doc_type_of(design["id"]).code).items()
            if allowed and module_type not in allowed for t in _ids(design.get(field))}


def module_reach(items: list[dict], config: Any) -> dict[str, dict]:
    """``{module: {"paths": [...], "reaches": [items its design items name or implement], "designs": {...}}}``.

    `designs` holds, for each design item of the module, the `paths` it describes, the items it reaches, and
    whether it describes the `whole` module: it does when it lists no file of this module.

    A module's design items are those of the `design_detail` type that link to it; what they
    link to besides the module (the requirements they implement) is reached with them.
    """
    module_type = next((dt.code for dt in config.doc_types if dt.role == "software_module"), None)
    design_types = {dt.code for dt in config.doc_types if dt.role == "design_detail"}
    if module_type is None:
        return {}
    modules = {it["id"]: {"paths": _ids(it.get("paths")), "reaches": set(), "designs": {}}
               for it in items if config.doc_type_of(it["id"]) and config.doc_type_of(it["id"]).code == module_type}
    for item in items:
        doc_type = config.doc_type_of(item["id"])
        if doc_type is None or doc_type.code not in design_types:
            continue
        owners = [m for m in link_targets(item, config, module_type) if m in modules]
        others = described_by(item, config)
        for module in owners:
            modules[module]["reaches"] |= {item["id"], *others}
            paths = _ids(item.get("paths"))
            modules[module]["designs"][item["id"]] = {
                "paths": paths, "items": {item["id"], *others},
                "whole": not any(overlaps(own, entry) for own in modules[module]["paths"] for entry in paths)}
    return {m: {**v, "reaches": sorted(v["reaches"])} for m, v in sorted(modules.items())}


def designs_reached(module: dict, path: str, match=owns) -> list[str]:
    """The design items of *module* a changed file reaches, whether the module owns the file or a design of it names it.

    A file of the module that none names reaches them all, since nobody has said whose it is.
    """
    designs = module["designs"]
    named = [name for name, d in designs.items() if any(match(entry, path) for entry in d["paths"])]
    if not any(match(entry, path) for entry in module["paths"]):
        return named
    return [name for name, d in designs.items() if d["whole"] or name in named] if named else list(designs)


def mentions(text: str, path: str) -> bool:
    """Whether *text* names the file: by its name, with any folders written before it, or by its stem.

    A stem counts only when it is no ordinary word: `DicomRepoPanel` or `dose_sampling`, not `dose`.
    """
    file = PurePosixPath(path)
    for match in re.finditer(rf"(?<![\w.-])((?:[\w.@-]+/)*){re.escape(file.name)}(?![\w-]|\.\w)", text):
        if f"/{path}".endswith(f"/{match.group(1).removeprefix('./')}{file.name}"):
            return True
    distinctive = re.search(r"[a-z0-9][A-Z]|[A-Za-z0-9][_-][A-Za-z0-9]", file.stem)
    return bool(distinctive and re.search(rf"(?<![\w./-]){re.escape(file.stem)}(?![\w/-]|\.\w)", text))


def file_reach(modules: dict[str, dict], path: str, match=owns) -> dict[str, list[str]]:
    """``{module: [items]}`` for a file: through the module that owns it, and through any other module's design that names it."""
    reach = {}
    for name, module in modules.items():
        designs = designs_reached(module, path, match)
        if designs or any(match(entry, path) for entry in module["paths"]):
            reach[name] = sorted({uid for d in designs for uid in module["designs"][d]["items"]})
    return reach


def code_dependents(store, cr_item: dict | None, code_changes: list[str],
                    dhf_item_changes: dict[str, list[str]]) -> dict[str, dict[str, list[str]]]:
    """``{file: {module or "": [unsettled items]}}`` for each changed code file that leaves something unsettled.

    A file no module owns is listed under `""`, unless `unowned_paths` exempts it. The check is off
    until some module declares `paths`.
    """
    if cr_item is None or store.config.impact_depth < 1:
        return {}
    modules = module_reach(store.list_items(), store.config)
    if not any(m["paths"] for m in modules.values()):
        return {}
    settled = (set(dhf_item_changes["created"] + dhf_item_changes["updated"] + dhf_item_changes["deleted"])
               | set(cr_item.get("reviewed_items") or []) | {cr_item["id"]})
    unowned = store.config.unowned_paths
    found: dict[str, dict[str, list[str]]] = {}
    for path in sorted(set(code_changes)):
        reach = {m: [i for i in items if i not in settled] for m, items in file_reach(modules, path).items()}
        unsettled = {m: items for m, items in reach.items() if items}
        if not any(owns(e, path) for m in modules.values() for e in m["paths"]) and not any(exempts(e, path) for e in unowned):
            unsettled[""] = []
        if unsettled:
            found[path] = unsettled
    return found
