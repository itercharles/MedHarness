"""What a change request costs on a product that uses MedHarness.

    python scripts/cr_cost.py [--repo itercharles/ContourLab] [--since 2026-10-01] [--clone PATH]

Reads merged pull requests with `gh`, groups them by the CR they name, and writes
one JSON object to stdout and a table to stderr. `--clone` is read with
`git -C PATH log/show/ls-tree origin/main`, never changed; it adds the MedHarness
version pinned in requirements.txt at the CR's last merge commit, and the CR
item's status and affected items.

A PR belongs to a CR when its title or branch holds a word-bounded `CR-<n>`.
Elapsed is the earliest PR creation to the latest merge: wall clock, not effort.

A CR is classified from the paths its PRs changed, first rule that matches:
  release       a REL item changed
  defect        a DEF item changed
  soup-bump     a SOUP item changed; the only DHF items are CR, SOUP; every other
                file is a manifest, workflow, Markdown file or test
  requirement   an SRS, SYS or CRS item changed and so did a code file
  design-only   DHF items other than CR changed and no code file did
  other         anything else
A code file is any file outside DHF/ that is not a manifest, workflow or Markdown.

The 1.0 criterion needs the five kinds on one MedHarness minor version over at
least 14 days; `criterion` shows, per minor, which kinds it holds and its span.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime, timedelta

import yaml

KINDS = ("requirement", "soup-bump", "defect", "design-only", "release")
CR_ID = re.compile(r"\bCR-(\d+)\b")
ITEM = re.compile(r"^DHF/items/[^/]+/([A-Z]+)-\d+\.yaml$")
MANIFEST = re.compile(
    r"(^|/)(requirements[^/]*\.txt|package(-lock)?\.json|pnpm-lock\.yaml|yarn\.lock|"
    r"pyproject\.toml|uv\.lock|poetry\.lock|Dockerfile[^/]*)$|^\.github/"
)
TEST = re.compile(r"(^|/)(tests?|__tests__)/|\.(test|spec)\.|Tests?\.cs$|(^|/)test_[^/]*\.py$")
MIN_SPAN = timedelta(days=14)


def cr_ids(title: str, branch: str) -> list[str]:
    found = {f"CR-{int(n):03d}" for n in CR_ID.findall(f"{title}\n{branch}")}
    return sorted(found)


def group_by_cr(prs: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for pr in prs:
        for cr in cr_ids(pr["title"], pr["headRefName"]):
            groups.setdefault(cr, []).append(pr)
    return groups


def item_prefixes(paths: list[str]) -> list[str]:
    return sorted({m.group(1) for p in paths if (m := ITEM.match(p))})


def _is_code(path: str) -> bool:
    return not path.startswith("DHF/") and not MANIFEST.search(path) and not path.endswith(".md")


def classify(paths: list[str]) -> str:
    kinds = set(item_prefixes(paths))
    code = any(_is_code(p) for p in paths)
    if "REL" in kinds:
        return "release"
    if "DEF" in kinds:
        return "defect"
    others = [p for p in paths if not p.startswith("DHF/")]
    if "SOUP" in kinds and kinds <= {"CR", "SOUP"} and all(not _is_code(p) or TEST.search(p) for p in others):
        return "soup-bump"
    if kinds & {"SRS", "SYS", "CRS"} and code:
        return "requirement"
    if kinds - {"CR"} and not code:
        return "design-only"
    return "other"


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def summarise_cr(cr: str, prs: list[dict]) -> dict:
    paths = sorted({f["path"] for pr in prs for f in pr["files"]})
    opened = min(_time(pr["createdAt"]) for pr in prs)
    merged = max(_time(pr["mergedAt"]) for pr in prs)
    dhf = [p for p in paths if p.startswith("DHF/")]
    return {
        "cr": cr,
        "kind": classify(paths),
        "prs": sorted(pr["number"] for pr in prs),
        "opened": opened.isoformat(),
        "merged": merged.isoformat(),
        "elapsed_hours": round((merged - opened).total_seconds() / 3600, 1),
        "dhf_files": len(dhf),
        "other_files": len(paths) - len(dhf),
        "item_kinds": item_prefixes(paths),
        "last_merge_commit": max(prs, key=lambda pr: pr["mergedAt"]).get("mergeCommit", {}).get("oid"),
    }


def minor(version: str | None) -> str | None:
    m = re.match(r"(\d+\.\d+)", version or "")
    return m.group(1) if m else None


def criterion(crs: list[dict]) -> dict:
    by_minor: dict[str, list[dict]] = {}
    for cr in crs:
        if m := minor(cr.get("medharness")):
            by_minor.setdefault(m, []).append(cr)
    minors = {}
    for m, group in sorted(by_minor.items()):
        span = max(_time(c["merged"]) for c in group) - min(_time(c["opened"]) for c in group)
        held = {k: [c["cr"] for c in group if c["kind"] == k] for k in KINDS}
        minors[m] = {
            "kinds": held,
            "missing": [k for k, ids in held.items() if not ids],
            "span_days": round(span.total_seconds() / 86400, 1),
            "met": all(held.values()) and span >= MIN_SPAN,
        }
    return {
        "kinds": {k: [c["cr"] for c in crs if c["kind"] == k] for k in KINDS},
        "by_minor": minors,
        "met": any(v["met"] for v in minors.values()),
    }


def _run(cmd: list[str]) -> str:
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"{' '.join(cmd)}: {done.stderr.strip()}")
    return done.stdout


def _show(clone: str, rev: str, path: str) -> str | None:
    done = subprocess.run(["git", "-C", clone, "show", f"{rev}:{path}"], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def pinned_version(clone: str, rev: str) -> str | None:
    text = _show(clone, rev, "requirements.txt") or ""
    m = re.search(r"^medharness(?:\[[^\]]*\])?==([\w.]+)", text, re.M)
    return m.group(1) if m else None


def enrich(crs: list[dict], clone: str) -> None:
    tree = _run(["git", "-C", clone, "ls-tree", "-r", "--name-only", "origin/main"]).splitlines()
    item_path = {m.group(1): p for p in tree if (m := re.match(r"^DHF/items/[^/]+/(CR-\d+)\.yaml$", p))}
    for cr in crs:
        cr["medharness"] = pinned_version(clone, cr["last_merge_commit"]) if cr["last_merge_commit"] else None
        data = yaml.safe_load(_show(clone, "origin/main", item_path[cr["cr"]]) or "") if cr["cr"] in item_path else None
        data = data if isinstance(data, dict) else {}
        cr["item_status"] = data.get("status")
        cr["affected_items"] = data.get("affected_items", [])


def fetch(repo: str) -> list[dict]:
    fields = "number,title,headRefName,createdAt,mergedAt,files,additions,deletions,mergeCommit"
    out = _run(["gh", "pr", "list", "--repo", repo, "--state", "merged", "--limit", "500", "--json", fields])
    return json.loads(out)


def summary(crs: list[dict]) -> dict:
    hours = [c["elapsed_hours"] for c in crs]
    by_kind = {}
    for kind in (*KINDS, "other"):
        group = [c for c in crs if c["kind"] == kind]
        if group:
            by_kind[kind] = {"count": len(group), "median_hours": statistics.median(c["elapsed_hours"] for c in group)}
    return {
        "crs": len(crs),
        "median_hours": statistics.median(hours) if hours else None,
        "median_prs": statistics.median(len(c["prs"]) for c in crs) if crs else None,
        "median_dhf_files": statistics.median(c["dhf_files"] for c in crs) if crs else None,
        "median_other_files": statistics.median(c["other_files"] for c in crs) if crs else None,
        "by_kind": by_kind,
    }


def table(crs: list[dict]) -> str:
    rows = [("CR", "kind", "PRs", "hours", "dhf", "other", "medharness", "items")]
    for c in crs:
        rows.append((c["cr"], c["kind"], str(len(c["prs"])), str(c["elapsed_hours"]), str(c["dhf_files"]),
                     str(c["other_files"]), c.get("medharness") or "-", ",".join(c["item_kinds"])))
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(v.ljust(w) for v, w in zip(r, widths)) for r in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compliance overhead per change request.")
    parser.add_argument("--repo", default="itercharles/ContourLab", help="GitHub repo slug")
    parser.add_argument("--since", help="only PRs merged on or after this date (YYYY-MM-DD)")
    parser.add_argument("--clone", help="local clone, read with git -C ... origin/main")
    args = parser.parse_args(argv)

    prs = fetch(args.repo)
    if args.since:
        prs = [p for p in prs if p["mergedAt"][:10] >= args.since]
    crs = [summarise_cr(cr, group) for cr, group in sorted(group_by_cr(prs).items())]
    if args.clone:
        enrich(crs, args.clone)
    for c in crs:
        c.pop("last_merge_commit")
    result = {"crs": crs, "summary": summary(crs), "criterion": criterion(crs)}
    print(json.dumps(result, indent=2))
    print(table(crs), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
