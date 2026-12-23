"""What each file of a release bundle is, in one table: the bundle's `README.md` and `docs/for-quality.md` both render it."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass(frozen=True)
class Record:
    #: A top-level name in the bundle; a folder ends in `/`.
    pattern: str
    what: str
    activity: str


RECORDS = (
    Record("specifications/",
           "Specifications: customer and software requirements, architecture, design, risk, risk controls, "
           "and the change request specification. A CR's `ai_runs` record what `build plan` or `build code` "
           "drafted, with what model; work done by an agent outside those commands leaves no `ai_runs`",
           "Software requirements; architecture and detailed design; change control"),
    Record("plans/", "Plans kept in the DHF", "The activity each plan describes"),
    Record("traceability/",
           "Traceability reports, one per configured chain (for example requirement to test, risk to control)",
           "Traceability of risk control measures; verification"),
    Record("test-results/", "The test results the release was judged on", "Verification"),
    Record("evidence-summary.json",
           "The verdict, passed or refused, with every error and warning and the result of each check: "
           "the DHF, the tests, and the SOUP vulnerability scan", "Verification; management of SOUP"),
    Record("RELEASE-REFUSED.txt", "Present only when the release was refused: every error", "Verification"),
    Record("release-baseline.json",
           "Release baseline: included change requests, commit, tool version, release notes, and the known "
           "anomalies, each with the reason it ships open",
           "Change control; configuration management; problem resolution"),
    Record("software-bom.json", "Software bill of materials: the SOUP register and the dependency files' packages",
           "Management of SOUP; configuration management"),
    Record("sbom.cdx.json", "The same components in CycloneDX format", "Management of SOUP; configuration management"),
    Record("evidence-manifest.json", "Hash of every other file in the folder", "Configuration management"),
    Record("approval-sheet.*",
           "Signed approval sheet, added by `build approvals`: each document, its hashes, every signature over it",
           "Change control; configuration management"),
)

#: Describes the index itself, so it is the one name no row covers.
INDEX = "README.md"


def describe(name: str) -> Record | None:
    return next((r for r in RECORDS if fnmatchcase(name, r.pattern)), None)


def render_table(rows: list[tuple[str, Record]]) -> str:
    lines = ["| File | What it is | Development activity it records |", "|---|---|---|"]
    lines += [f"| `{name}` | {r.what} | {r.activity} |" for name, r in rows]
    return "\n".join(lines)


def render_index(names: list[str]) -> str:
    """The table for the top-level *names* of a bundle, in the table's order; a name no row describes is left out."""
    described = [(n, r) for n in names if (r := describe(n))]
    order = {r.pattern: i for i, r in enumerate(RECORDS)}
    return render_table(sorted(described, key=lambda pair: (order[pair[1].pattern], pair[0])))


def render_all() -> str:
    return render_table([(r.pattern, r) for r in RECORDS])
