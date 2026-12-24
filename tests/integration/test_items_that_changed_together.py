"""`verify impact` names items that changed with this CR's items or files in past CRs (#555).

History is read per CR, from the CR ID in each commit subject on the base branch. A
co-change is evidence, not a dependency: the hint is a warning and never blocks.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.store import open_store
from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def _change(repo: Path, subject: str, items=(), files=()) -> None:
    store = open_store(repo / "DHF")
    for uid in items:
        store.update_item(uid, {"title": f"{store.get_item(uid)['title']}, changed by {subject}"})
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{path.read_text() if path.exists() else ''}# {subject}\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", subject)


@pytest.fixture
def repo(tmp_path: Path):
    """A project on `main` with a remote; ``history`` adds CR-tagged changes to `main` before the branch."""
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    work = tmp_path / "work"
    _git(tmp_path, "clone", "-q", str(remote), str(work))
    _git(work, "config", "user.email", "ci@example.com")
    _git(work, "config", "user.name", "ci")
    scaffold_dhf(work)
    replace_placeholders(work, "History")
    (work / "src").mkdir()
    (work / "src" / "app.py").write_text("print('app')\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "base")
    return work


def _push(repo: Path) -> None:
    _git(repo, "push", "-q", "origin", "HEAD:main")
    _git(repo, "fetch", "-q", "origin")


def _branch(repo: Path, items=(), files=(), reviewed=()) -> None:
    _push(repo)
    _git(repo, "checkout", "-q", "-b", "feat/CR-001")
    _change(repo, "work", items, files)
    open_store(repo / "DHF").update_item("CR-001", {"affected_items": list(items), "reviewed_items": list(reviewed)})
    _git(repo, "commit", "-qam", "record")


def _verify(repo: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(repo)
    result = CliRunner().invoke(main, ["--dhf", "DHF", "verify", "impact", "--cr", "CR-001", "--since-ref", "origin/main"])
    return result, json.loads(result.stdout.splitlines()[0])


def _hints(answer: dict) -> list[str]:
    return [w for w in answer["warnings"] if "past CRs" in w]


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T1")
def test_an_item_that_changed_with_a_changed_item_is_named(repo: Path, monkeypatch) -> None:
    _change(repo, "CR-010: export", ["SRS-001", "SYS-001"])
    _change(repo, "CR-011: export again", ["SRS-001", "SYS-001"])
    _change(repo, "CR-012: design", ["SRS-001", "SWDD-001"])
    _branch(repo, ["SRS-001"])
    _, answer = _verify(repo, monkeypatch)
    assert _hints(answer) == [
        "SYS-001: changed with SRS-001 in 2 of 3 past CRs (CR-010, CR-011); CR-001 neither changes nor reviews it"
    ]


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T1")
def test_an_item_that_changed_with_a_changed_file_is_named(repo: Path, monkeypatch) -> None:
    _change(repo, "Merge pull request #4 from team/feat/CR-020", ["SWDD-001"], ["src/app.py"])
    _change(repo, "CR-021: fix (#5)", ["SWDD-001"], ["src/app.py"])
    _branch(repo, files=["src/app.py"])
    _, answer = _verify(repo, monkeypatch)
    assert ("SWDD-001: changed with src/app.py in 2 of 2 past CRs (CR-020, CR-021); CR-001 neither changes "
            "nor reviews it") in _hints(answer)


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T2")
def test_an_item_the_cr_reviews_is_not_named(repo: Path, monkeypatch) -> None:
    _change(repo, "CR-010: export", ["SRS-001", "SYS-001"])
    _change(repo, "CR-011: export again", ["SRS-001", "SYS-001"])
    _branch(repo, ["SRS-001"], reviewed=["SYS-001"])
    _, answer = _verify(repo, monkeypatch)
    assert _hints(answer) == []


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T3")
def test_one_shared_cr_or_under_half_is_not_a_hint(repo: Path, monkeypatch) -> None:
    _change(repo, "CR-010: export", ["SRS-001", "SYS-001", "SWDD-001"])
    _change(repo, "CR-011: export again", ["SRS-001", "SYS-001"])
    for n in range(12, 15):
        _change(repo, f"CR-0{n}: other", ["SRS-001", "CRS-001"])
    _branch(repo, ["SRS-001"])
    _, answer = _verify(repo, monkeypatch)
    # SWDD-001: one CR; SYS-001: 2 of 5; CRS-001: 3 of 5
    assert [h.split(":")[0] for h in _hints(answer)] == ["CRS-001"]


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T4")
def test_a_commit_with_no_cr_and_a_sweep_are_ignored(repo: Path, monkeypatch) -> None:
    _change(repo, "tidy the docs", ["SRS-001", "SYS-001"])
    _change(repo, "tidy again", ["SRS-001", "SYS-001"])
    _change(repo, "CR-010: reformat", ["SRS-001", "SWDD-001"], [f"src/f{n}.py" for n in range(61)])
    _change(repo, "CR-011: reformat again", ["SRS-001", "SWDD-001"], [f"src/f{n}.py" for n in range(61)])
    _branch(repo, ["SRS-001"])
    _, answer = _verify(repo, monkeypatch)
    assert _hints(answer) == []


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T4")
@pytest.mark.parametrize("wide, named", [(30, True), (31, False)])
def test_a_cr_that_changed_many_items_is_ignored(repo: Path, monkeypatch, wide: int, named: bool) -> None:
    first = next((repo / "DHF" / "items").rglob("SRS-001.yaml"))
    text = first.read_text()
    for turn in ("CR-010: reword every item", "CR-011: reword every item again"):
        for n in range(101, 101 + wide - 2):
            first.with_name(f"SRS-{n}.yaml").write_text(text.replace("SRS-001", f"SRS-{n}") + f"# {turn}\n")
        _change(repo, turn, ["SRS-001", "SYS-001"])
    _branch(repo, ["SRS-001"])
    _, answer = _verify(repo, monkeypatch)
    assert any(h.startswith("SYS-001: ") for h in _hints(answer)) is named


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T5")
def test_a_shallow_clone_says_history_was_not_read(repo: Path, tmp_path: Path, monkeypatch) -> None:
    for n in range(10, 14):
        _change(repo, f"CR-0{n}: export", ["SRS-001", "SYS-001"])
    _branch(repo, ["SRS-001"])
    _git(repo, "push", "-q", "origin", "feat/CR-001")
    shallow = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "3", "--no-single-branch", f"file://{tmp_path / 'remote.git'}", str(shallow))
    _git(shallow, "checkout", "-q", "feat/CR-001")
    result, answer = _verify(shallow, monkeypatch)
    assert [w for w in answer["warnings"] if w.startswith("history: the clone is shallow")], result.stdout


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T6")
def test_a_hint_does_not_change_the_exit_code(repo: Path, tmp_path: Path, monkeypatch) -> None:
    _branch(repo, ["SRS-001"])
    without, _ = _verify(repo, monkeypatch)
    _git(repo, "checkout", "-q", "main")
    _git(repo, "branch", "-qD", "feat/CR-001")
    _change(repo, "CR-010: export", ["SRS-001", "SYS-001"])
    _change(repo, "CR-011: export again", ["SRS-001", "SYS-001"])
    _branch(repo, ["SRS-001"])
    with_, answer = _verify(repo, monkeypatch)
    assert _hints(answer) and with_.exit_code == without.exit_code


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T7")
def test_a_soup_item_is_neither_named_nor_a_source(repo: Path, monkeypatch) -> None:
    _change(repo, "CR-010: bump the pin", ["SOUP-001", "SWDD-001"], ["src/app.py"])
    _change(repo, "CR-011: bump the pin again", ["SOUP-001", "SWDD-001"], ["src/app.py"])
    _branch(repo, ["SOUP-001"], files=["src/app.py"])
    _, answer = _verify(repo, monkeypatch)
    assert [h.split(":")[0] for h in _hints(answer)] == ["SWDD-001"]
    assert "with src/app.py" in _hints(answer)[0]


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T8")
@pytest.mark.parametrize("items, files", [(["SRS-001"], []), ([], ["src/app.py"])], ids=["a link", "a module's paths"])
def test_an_item_a_finding_asks_about_is_not_named_again(repo: Path, monkeypatch, items, files) -> None:
    open_store(repo / "DHF").update_item("MODULE-001", {"paths": ["src/"]})
    for subject in ("CR-010: export", "CR-011: export again"):
        _change(repo, subject, ["SRS-001", "SWDD-001", "CRS-001"], ["src/app.py"])
    _branch(repo, items, files)
    result, answer = _verify(repo, monkeypatch)
    assert result.exit_code == 1
    assert any("SWDD-001 is neither changed" in e or e.startswith("SWDD-001: depends on") for e in answer["errors"])
    assert [h.split(":")[0] for h in _hints(answer)] == ["CRS-001"]


@pytest.mark.dhf_links("SRS-090")
@pytest.mark.dhf_testing("T9")
def test_a_risk_the_cr_lists_as_affected_is_not_named(repo: Path, monkeypatch) -> None:
    _change(repo, "CR-010: export", ["SRS-001", "RISK-001"])
    _change(repo, "CR-011: export again", ["SRS-001", "RISK-001"])
    _branch(repo, ["SRS-001"])
    _, answer = _verify(repo, monkeypatch)
    assert [h.split(":")[0] for h in _hints(answer)] == ["RISK-001"]
    open_store(repo / "DHF").update_item("CR-001", {"affected_risk_items": ["RISK-001"]})
    _git(repo, "commit", "-qam", "record the risk")
    _, answer = _verify(repo, monkeypatch)
    assert _hints(answer) == []
