"""Judge whether one release's public surface breaks the previous one.

    python scripts/check_breaking.py PREVIOUS_SURFACE NEW_SURFACE --previous-version X --new-version Y

Both files are `docs/public-surface.json`. Writes one line of JSON to stdout and the
differences to stderr. Exits 1 only when the surface breaks and the release is a
minor or patch of a version 1 or later; before 1.0 a break is a warning.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _flatten(node, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], object]:
    if isinstance(node, dict):
        return {k: v for key, value in node.items() for k, v in _flatten(value, path + (key,)).items()}
    return {path: node}


#: Each lifecycle check type passes only what the ones before it pass.
_CHECK_STRICTNESS = ("field_present", "field_not_empty", "field_written")


def _stricter_default(old, new) -> bool:
    if old is None or type(old) is not type(new):
        return True
    if isinstance(new, int) and not isinstance(new, bool):
        return new > old
    if old in _CHECK_STRICTNESS and new in _CHECK_STRICTNESS:
        return _CHECK_STRICTNESS.index(new) > _CHECK_STRICTNESS.index(old)
    return new != old


def _show(path: tuple[str, ...]) -> str:
    return ".".join(path)


def breaking(previous: dict, new: dict) -> list[str]:
    """The differences a caller relying on `previous` would trip over."""
    before, after = _flatten(previous), _flatten(new)
    found: list[str] = []
    for path, old in before.items():
        if path[0] == "defaults":
            continue
        if path not in after:
            found.append(f"{_show(path)}: removed")
        elif after[path] != old:
            if path[-1] == "required":
                if after[path]:
                    found.append(f"{_show(path[:-1])}: now required")
            else:
                found.append(f"{_show(path)}: changed from {old!r} to {after[path]!r}")
    for path, value in after.items():
        if path[0] == "defaults":
            if _stricter_default(before.get(path), value):
                found.append(f"{_show(path)}: a stricter default")
        elif path not in before and path[-1] == "required" and value:
            found.append(f"{_show(path[:-1])}: new and required")
    return sorted(found)


def _major(version: str) -> int:
    return int(version.lstrip("v").split(".")[0])


def judge(previous: dict | None, new: dict, previous_version: str, new_version: str) -> dict:
    if previous is None:
        return {"passed": True, "summary": f"Nothing to compare: {previous_version} has no public-surface.json.",
                "errors": [], "warnings": [f"surface: {previous_version} published no public-surface.json, so nothing was compared"]}
    found = breaking(previous, new)
    blocks = bool(found) and _major(previous_version) >= 1 and _major(new_version) == _major(previous_version)
    summary = (f"{len(found)} breaking difference(s) from {previous_version} to {new_version}." if found
               else f"No breaking difference from {previous_version} to {new_version}.")
    if blocks:
        summary += " A breaking change needs a new major version."
    return {"passed": not blocks, "summary": summary, "errors": found if blocks else [], "warnings": [] if blocks else found}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("previous", type=Path, help="the previous release's docs/public-surface.json; may not exist")
    parser.add_argument("new", type=Path, help="this release's docs/public-surface.json")
    parser.add_argument("--previous-version", required=True)
    parser.add_argument("--new-version", required=True)
    args = parser.parse_args(argv)

    previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous.is_file() else None
    result = judge(previous, json.loads(args.new.read_text(encoding="utf-8")), args.previous_version, args.new_version)
    print(json.dumps(result))
    print(result["summary"], file=sys.stderr)
    for line in result["errors"] + result["warnings"]:
        print(f"  {line}", file=sys.stderr)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
