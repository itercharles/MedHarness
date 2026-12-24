"""One reason on an unchanged design item may cover the requirements it implements, each still listed (#684)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from medharness.validation import impact
from medharness.validation.case import invoke
from medharness.validation.project import edit

pytestmark = pytest.mark.dhf_links("SRS-107")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    impact.code_change(tmp_path)
    return tmp_path


@pytest.mark.parametrize("covers", ["SRS-001", [1], [""], {"SRS-001": "x"}, None])
def test_covers_that_is_no_list_of_ids_is_one_plain_finding(repo: Path, covers) -> None:
    impact._cover(repo, covers)
    code, answer, _ = impact._impact(repo)
    assert code == 1
    assert "CR-001: unchanged SWDD-001 `covers` must be a list of IDs." in answer["errors"]


@pytest.mark.parametrize("uid", ["SRS-999", "MODULE-001", "SWDD-001"])
def test_an_id_the_design_does_not_implement_is_named(repo: Path, uid: str) -> None:
    impact._cover(repo, ["SRS-001", uid])
    code, answer, _ = impact._impact(repo)
    assert code == 1 and any(f"`covers` {uid}, which SWDD-001 does not implement" in e for e in answer["errors"])


def test_the_printed_command_leaves_every_reason_to_the_author(repo: Path) -> None:
    """It proposes no `covers`, and asks no second reason for an item already covered."""
    impact._review(repo, [])
    printed = invoke(repo, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")[2]
    assert "covers" not in printed and '{"id": "SRS-001", "reason": "TODO"}' in printed

    impact._cover(repo, ["SRS-001"])
    edit(repo, "CR-001", reviewed_items=["SWDD-001"])
    printed = invoke(repo, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")[2]
    update = json.loads(printed.split("<<'EOF'\n", 1)[1].split("\nEOF", 1)[0])
    assert update == {"reviewed_items": ["SWDD-001", "SRS-001"]}
