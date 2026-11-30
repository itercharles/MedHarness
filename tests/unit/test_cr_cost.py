from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("cr_cost", ROOT / "scripts" / "cr_cost.py")
cr_cost = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cr_cost)


def _pr(number, title, branch, paths=(), created="2026-11-01T00:00:00Z", merged="2026-11-01T06:00:00Z"):
    return {"number": number, "title": title, "headRefName": branch, "createdAt": created, "mergedAt": merged,
            "files": [{"path": p} for p in paths]}


@pytest.mark.parametrize(
    ("title", "branch", "expected"),
    [
        ("feat(CR-029): upgrade", "feat/CR-029", ["CR-029"]),
        ("chore: complete CR-7", "chore/x", ["CR-007"]),
        ("fix: nothing", "fix/CR-12-thing", ["CR-012"]),
        ("fix: ACR-12 and CR-123x", "fix/xCR-1", []),
        ("touches CR-1 and CR-2", "x", ["CR-001", "CR-002"]),
    ],
)
def test_a_pr_names_its_cr_by_a_word_bounded_id(title, branch, expected):
    assert cr_cost.cr_ids(title, branch) == expected


def test_prs_group_by_cr_and_a_pr_without_one_is_left_out():
    prs = [_pr(1, "feat(CR-1): a", "feat/CR-1"), _pr(2, "chore: complete CR-1", "c/1"), _pr(3, "chore: x", "c/x")]
    assert {k: [p["number"] for p in v] for k, v in cr_cost.group_by_cr(prs).items()} == {"CR-001": [1, 2]}


CR = "DHF/items/07_cr/CR-030.yaml"


@pytest.mark.parametrize(
    ("paths", "kind"),
    [
        ([CR, "DHF/items/00_rel/REL-001.yaml", "DHF/items/08_rel/REL-001.yaml"], "release"),
        ([CR, "DHF/items/14_defects/DEF-001.yaml", "client/a.ts"], "defect"),
        ([CR, "DHF/items/09_soup/SOUP-002.yaml", "requirements.txt", ".github/actions/setup/action.yml"], "soup-bump"),
        ([CR, "DHF/items/09_soup/SOUP-002.yaml", "client/a.ts"], "other"),
        ([CR, "DHF/items/09_soup/SOUP-002.yaml", "pnpm-lock.yaml", "docs/a.md", "client/__tests__/a.test.ts"], "soup-bump"),
        ([CR, "DHF/items/03_req_srs/SRS-001.yaml", "client/a.ts", "tests/a.test.ts"], "requirement"),
        ([CR, "DHF/items/02_req_sys/SYS-001.yaml"], "design-only"),
        ([CR, "DHF/items/05_swdd/SWDD-001.yaml", "docs/a.md"], "design-only"),
        ([CR], "other"),
        (["client/a.ts"], "other"),
    ],
)
def test_a_cr_is_classified_from_the_paths_it_changed(paths, kind):
    assert cr_cost.classify(paths) == kind


def test_a_cr_is_summarised_across_its_prs():
    prs = [
        _pr(1, "feat(CR-5): a", "feat/CR-5", [CR, "a.py"], "2026-11-01T00:00:00Z", "2026-11-01T10:00:00Z"),
        _pr(2, "chore: complete CR-5", "c/5", [CR], "2026-11-02T00:00:00Z", "2026-11-02T12:00:00Z"),
    ]
    prs[0]["files"].append({"path": "DHF/items/03_req_srs/SRS-001.yaml"})
    got = cr_cost.summarise_cr("CR-005", prs)
    assert (got["elapsed_hours"], got["dhf_files"], got["other_files"], got["kind"]) == (36.0, 2, 1, "requirement")
    assert got["item_kinds"] == ["CR", "SRS"]


def _cr(cr, kind, version, opened, merged):
    return {"cr": cr, "kind": kind, "medharness": version, "opened": opened, "merged": merged}


def test_the_criterion_needs_every_kind_on_one_minor_over_two_weeks():
    kinds = cr_cost.KINDS
    crs = [_cr(f"CR-{i}", k, "0.94.0", f"2026-11-0{i + 1}T00:00:00+00:00", f"2026-11-0{i + 1}T01:00:00+00:00")
           for i, k in enumerate(kinds)]
    short = cr_cost.criterion(crs)
    assert not short["met"] and short["by_minor"]["0.94"]["missing"] == []
    crs[-1]["merged"] = "2026-11-20T00:00:00+00:00"
    assert cr_cost.criterion(crs)["met"]


def test_a_cr_on_another_minor_does_not_count_toward_the_first():
    crs = [_cr("CR-1", "release", "0.93.1", "2026-11-01T00:00:00+00:00", "2026-11-30T00:00:00+00:00"),
           _cr("CR-2", "defect", "0.94.0", "2026-11-01T00:00:00+00:00", "2026-11-30T00:00:00+00:00")]
    got = cr_cost.criterion(crs)["by_minor"]
    assert got["0.93"]["missing"] == ["requirement", "soup-bump", "defect", "design-only"]
    assert got["0.94"]["kinds"]["defect"] == ["CR-2"]
