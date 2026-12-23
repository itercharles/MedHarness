"""Every case of the shipped validation set passes, traced to the point it exercises.

`build validation` runs these cases on a user's machine. Running them here as tests puts each
point in the JUnit that `verify tests --strict` holds to MedHarness's own DHF and that the
release attaches, so a user's report and the vendor's run name the same cases.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dhfkit.store import open_store
from dhfkit.testing_points import parse_testing_points
from medharness.validation import CASES
from medharness.validation.case import Case, run_cases
from medharness.validation.project import commit_base, starter

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("case", [
    pytest.param(c, id=c.name, marks=[pytest.mark.dhf_links(c.requirement), pytest.mark.dhf_testing(*c.points)])
    for c in CASES
])
def test_the_case_passes(case: Case, tmp_path: Path) -> None:
    (outcome,) = run_cases([case], tmp_path)
    if outcome.status == "not_run":
        pytest.skip(outcome.message)
    assert outcome.status == "passed", outcome.message


def _high_risk_points() -> dict[str, set[str]]:
    return {item["id"]: set(parse_testing_points(item.get("testing")))
            for item in open_store(ROOT / "DHF").list_items("SRS") if item.get("risk") == "high"}


def test_every_high_risk_point_has_a_case() -> None:
    exercised = {(c.requirement, p) for c in CASES for p in c.points}
    missing = [f"{uid} {p}" for uid, points in _high_risk_points().items() for p in sorted(points)
               if (uid, p) not in exercised]
    assert not missing, f"high-risk points no validation case exercises, so `build validation` reports incomplete: {missing}"


def test_every_case_exercises_a_high_risk_point_of_the_dhf() -> None:
    high = _high_risk_points()
    strays = [f"{c.name}: {c.requirement} {p}" for c in CASES for p in c.points
              if p not in high.get(c.requirement, set())]
    assert not strays, f"cases name points the high-risk requirements do not have: {strays}"


def test_case_names_are_unique() -> None:
    names = [c.name for c in CASES]
    assert len(names) == len(set(names))


def test_the_cases_pass_when_the_validation_runs_on_a_release_tag(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_REF_TYPE", "tag")
    monkeypatch.setenv("GITHUB_REF", "refs/tags/v9.9.9")
    release = [c for c in CASES if c.name in {"what_the_release_itself_writes_is_not_dirt", "tag_event_warns_when_head_is_not_the_tag"}]
    assert len(release) == 2
    outcomes = run_cases(release, tmp_path)
    assert all(o.status in ("passed", "not_run") for o in outcomes), [o.message for o in outcomes]


def test_git_does_not_repack_a_project_in_the_background(tmp_path, monkeypatch) -> None:
    """A repack while a case copies the project makes objects vanish from under the copy (#656)."""
    trace = tmp_path / "trace"
    monkeypatch.setenv("GIT_TRACE2_EVENT", str(trace))
    (tmp_path / "repo").mkdir()
    starter(tmp_path / "repo", "Copied")
    commit_base(tmp_path / "repo")
    commands = trace.read_text(encoding="utf-8")
    assert '"commit"' in commands and '"maintenance","run"' not in commands
