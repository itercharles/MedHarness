"""dhfkit stores and retrieves. medharness analyses.

A change-controlled organisation may already keep its DHF in Jira, Azure DevOps
or a system of its own, and those manage a single item well. What none of them
do is take the items together and ask whether the V-model holds. That analysis
is what this project is for, so it cannot live inside one storage
implementation — `dhfkit` is one adapter among possible others, and an
organisation swapping it must keep the analysis.

The line is what a store already answers on its own: item well-formed, IDs
unique, links resolving. Coverage between layers, cycles, risk impact and
required-link rules all need the set, and all belong to medharness.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DHFKIT = ROOT / "dhfkit"

#: Names that mean analysis over the item set rather than storage of one item.
#: Matched as whole words of a snake_case name, a trailing "s" allowed: `find_cycle`
#: and `has_cycles` hit, `lifecycle` (one item's state machine, squarely storage) does not.
ANALYSIS = ("coverage", "orphan", "cycle", "risk_chain", "affected_risk", "module_map",
            "required_traceability", "traceability_report", "check_traceability")


def _analysis_term(name: str) -> str | None:
    words = name.lower().strip("_").split("_")
    for term in ANALYSIS:
        want = term.split("_")
        for i in range(len(words) - len(want) + 1):
            got = words[i:i + len(want)]
            if got[:-1] == want[:-1] and got[-1] in (want[-1], want[-1] + "s"):
                return term
    return None


#: `find_dangling_links` is referential integrity: does this link name something
#: that exists. A store answers that, and a Jira link cannot dangle at all.
ALLOWED = {"find_dangling_links"}


def _dhfkit_functions() -> list[tuple[str, str]]:
    found = []
    for path in sorted(DHFKIT.rglob("*.py")):
        if "tests" in path.parts or "templates" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.append((str(path.relative_to(ROOT)), node.name))
    return found


FUNCTIONS = _dhfkit_functions()


def test_the_scan_found_functions() -> None:
    assert len(FUNCTIONS) > 50, f"only {len(FUNCTIONS)} — the scan is broken"


@pytest.mark.parametrize("name,term", [
    ("find_cycle", "cycle"), ("has_cycles", "cycle"), ("_detect_link_cycle", "cycle"),
    ("coverage_gaps", "coverage"), ("list_orphans", "orphan"), ("walk_risk_chain", "risk_chain"),
    ("lifecycle_states", None), ("execute_transition", None), ("recover_age", None),
])
def test_the_matcher_reads_whole_words(name: str, term: str | None) -> None:
    assert _analysis_term(name) == term


def test_no_analysis_function_lives_in_storage() -> None:
    offenders = []
    for where, name in FUNCTIONS:
        if name in ALLOWED:
            continue
        hit = _analysis_term(name)
        if hit:
            offenders.append(f"{where}::{name} ({hit!r})")
    assert not offenders, (
        "dhfkit stores; these look like analysis:\n  "
        + "\n  ".join(offenders)
        + "\nAnalysis over the item set belongs in medharness.services.traceability, "
        "which takes items as data so it works against any adapter."
    )


class TestTheAnalysisTakesDataNotStorage:
    """It must not reach for a path or a loader, or it is coupled again."""

    def _module(self) -> ast.Module:
        return ast.parse(
            (ROOT / "medharness" / "services" / "traceability.py").read_text(encoding="utf-8")
        )

    def test_it_does_not_import_the_local_adapter(self) -> None:
        for node in ast.walk(self._module()):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert "local_adapter" not in node.module, (
                    "the analysis imported one storage adapter — it takes items "
                    "as data so any adapter works"
                )

    def test_it_does_no_file_access(self) -> None:
        ops = {"read_text", "write_text", "open", "rglob", "glob", "iterdir"}
        for node in ast.walk(self._module()):
            if isinstance(node, ast.Attribute) and node.attr in ops:
                pytest.fail(f"the analysis reads the filesystem: .{node.attr}()")


class TestTheStoreHasNoAnalysisMethod:
    """What medharness asks of the store must be storage only.

    `validate_traceability` once sat on the storage interface, which would have
    made any store — one fed from another system included — implement the
    V-model analysis just to be a store.
    """

    def test_the_store_has_no_analysis_method(self) -> None:
        store = (ROOT / "dhfkit" / "local_adapter.py").read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(store)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                hit = _analysis_term(node.name)
                assert hit is None, (
                    f"the store defines {node.name!r} — analysis belongs to medharness"
                )
