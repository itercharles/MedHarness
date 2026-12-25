"""What a newcomer gets wrong is answered with the next step, not only with what is wrong."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


def _git(*args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Next step")
    monkeypatch.chdir(tmp_path)
    _git("init", "-b", "main")
    _git("add", "-A")
    _git("commit", "-m", "Start")
    return tmp_path


def _run(*args: str):
    return CliRunner().invoke(main, list(args))


@pytest.mark.parametrize("args, says", [
    (["create", "--type", "SYS", "--data", '{"content": "x"}'], "'category' is missing or empty. Must be one of: ['Functional'"),
    (["create", "--type", "SYS", "--data", '{"content": "x", "category": "Functional", "verification_method": "Test"}'],
     'must be a list, got str. Write it as ["Test"]'),
    (["create", "--type", "sys", "--data", "{}"], "Unknown doc type 'sys'. Valid codes: "),
    (["get", "SRS-01"], "`medharness item list --type SRS --brief` shows the IDs"),
    (["get", "srs-001"], "`medharness item list --type SRS --brief` shows the IDs, which are case-sensitive"),
    (["get", "nonsense"], "`medharness item list --brief` shows the IDs"),
    (["update", "SRS-999", "--data", '{"title": "x"}'], "`medharness item list --type SRS --brief`"),
    (["transition", "CR-999", "design"], "`medharness item list --type CR --brief`"),
])
def test_an_item_command_names_the_values_or_the_ids(project: Path, args: list[str], says: str) -> None:
    result = _run("item", *args)
    assert result.exit_code == 1 and says in result.stderr, result.stderr
    assert result.stdout == ""


def test_a_blocked_transition_prints_the_command_that_unblocks_it(project: Path) -> None:
    assert _run("item", "create", "--type", "CR", "--data", '{"title": "A"}').exit_code == 0
    assert _run("item", "transition", "CR-002", "design").exit_code == 0

    blocked = _run("item", "transition", "CR-002", "develop")
    assert blocked.exit_code == 1
    assert "Fix: medharness --dhf DHF item update CR-002 --data '{\"implementation_notes\":" in blocked.stderr

    # A move the state does not allow is not a missing field.
    not_allowed = _run("item", "transition", "CR-002", "completed")
    assert not_allowed.exit_code == 1 and "it can move to: develop" in not_allowed.stderr
    assert "Fix:" not in not_allowed.stderr


def test_work_committed_on_the_base_is_not_called_checked(project: Path) -> None:
    assert _run("item", "update", "SWDD-001", "--data", '{"content": "Something else."}').exit_code == 0
    _git("commit", "-am", "Straight to main")

    result = _run("verify", "impact", "--since-ref", "main")
    assert result.exit_code == 0
    assert json.loads(result.stdout)["summary"] == (
        "Nothing to check: there is no change since main. Work already committed on it is not seen.")

    assert _run("item", "create", "--type", "CR", "--data", '{"title": "A"}').exit_code == 0
    _git("add", "-A")
    _git("commit", "-m", "The CR too")
    with_cr = _run("verify", "impact", "--cr", "CR-002", "--since-ref", "main")
    assert with_cr.exit_code == 1 and "Work already committed on main is not seen" in with_cr.stderr


def test_a_branch_whose_change_needs_no_cr_still_says_so(project: Path) -> None:
    _git("checkout", "-b", "docs")
    (project / "NOTES.md").write_text("x\n")
    result = _run("verify", "impact", "--since-ref", "main")
    assert json.loads(result.stdout)["summary"] == "No change on this branch needs a CR."


def test_verify_tests_says_how_to_name_the_cr_and_tag_the_test(project: Path) -> None:
    unknown = _run("verify", "tests", "--cr", "CR-999", "--junit", "DHF")
    assert unknown.exit_code == 1 and "Fix: Pass --cr the CR the branch is for" in unknown.stderr
    assert unknown.stderr.count("FAIL") == 1

    (project / "junit.xml").write_text('<testsuite><testcase classname="t" name="t"/></testsuite>')
    untagged = _run("verify", "tests", "--junit", "junit.xml")
    assert untagged.exit_code == 1 and '@pytest.mark.dhf_links("SRS-001") under pytest' in untagged.stderr


def test_build_soup_says_when_it_read_no_file(project: Path) -> None:
    empty = _run("build", "soup")
    assert empty.exit_code == 0
    assert any("no dependency file was found" in w for w in json.loads(empty.stdout)["warnings"])

    (project / "requirements.txt").write_text("requests==2.32.0\n")
    assert not any("no dependency file" in w for w in json.loads(_run("build", "soup").stdout)["warnings"])
