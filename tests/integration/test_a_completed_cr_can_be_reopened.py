"""A completed CR whose approval no longer stands goes back to `develop`, and is completed again.

`completed` had no way out, so after approving a CR, a reviewer's "Request changes" could not start a
revision: the AI stages refused a completed CR and `item transition` offered no move.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from medharness.validation.project import keep_the_starter_text, verify_the_starter

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf

CLOSED = {"implementation_notes": "Implement the change.", "affected_risk_items": [], "affected_items": []}


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Reopen")
    keep_the_starter_text(tmp_path / "DHF")
    path = next((tmp_path / "DHF" / "items").rglob("CR-001.yaml"))
    data = yaml.safe_load(path.read_text())
    data.update(CLOSED)
    path.write_text(yaml.safe_dump(data))
    for state in ("design", "develop", "completed"):
        assert _run(tmp_path / "DHF", "item", "transition", "CR-001", state).exit_code == 0
    return tmp_path / "DHF"


def _run(dhf: Path, *args: str):
    return CliRunner().invoke(main, ["--dhf", str(dhf), *args])


def _status(dhf: Path) -> str:
    return json.loads(_run(dhf, "item", "get", "CR-001").stdout)["status"]


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T2")
def test_a_completed_cr_is_reopened_to_develop(dhf: Path) -> None:
    assert _status(dhf) == "completed"
    result = _run(dhf, "item", "transition", "CR-001", "develop")
    assert result.exit_code == 0, result.stderr
    assert _status(dhf) == "develop"


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T3")
def test_the_moves_are_read_by_item_transitions_under_the_names_item_get_uses(dhf: Path) -> None:
    result = _run(dhf, "item", "transitions", "CR-001")

    assert result.exit_code == 0
    answer = json.loads(result.stdout)
    assert set(answer) == {"id", "status", "transitions"}
    assert answer["id"] == "CR-001" and answer["status"] == "completed"
    assert _status(dhf) == "completed"


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T3")
def test_item_transition_without_a_state_is_a_usage_error_and_moves_nothing(dhf: Path) -> None:
    result = _run(dhf, "item", "transition", "CR-001")

    assert result.exit_code == 2 and result.stdout == ""
    assert "Missing argument 'TO_STATE'" in result.stderr
    assert _status(dhf) == "completed"


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T3")
def test_item_list_brief_names_the_same_facts_as_item_get(dhf: Path) -> None:
    result = _run(dhf, "item", "list", "--type", "CR", "--brief")

    row = json.loads(result.stdout.splitlines()[0])
    assert result.exit_code == 0
    assert set(row) == {"id", "type", "title", "status", "all_linked_ids"}
    assert row["status"] == "completed"


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T3")
def test_the_transition_is_offered_on_a_completed_cr(dhf: Path) -> None:
    moves = {t["to_state"]: t for t in json.loads(_run(dhf, "item", "transitions", "CR-001").stdout)["transitions"]}
    assert moves["develop"]["can_transition"] is True


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T2")
def test_a_reopened_cr_is_completed_again_on_the_next_approval(dhf: Path) -> None:
    _run(dhf, "item", "transition", "CR-001", "develop")
    assert _run(dhf, "item", "transition", "CR-001", "completed").exit_code == 0
    assert _status(dhf) == "completed"


@pytest.mark.dhf_links("SRS-061")
@pytest.mark.dhf_testing("T4")
def test_a_cr_a_release_lists_cannot_be_reopened(dhf: Path) -> None:
    created = _run(dhf, "item", "create", "--type", "REL", "--data", json.dumps(
        {"title": "r", "version": "1.0.0", "included_items": ["CR-001"], "release_notes": "n"}))
    assert created.exit_code == 0, created.stderr

    result = _run(dhf, "item", "transition", "CR-001", "develop")

    assert result.exit_code == 1 and "Not part of a release (included_items)" in result.stderr, result.stderr
    assert _status(dhf) == "completed"


@pytest.mark.dhf_links("SRS-061")
@pytest.mark.dhf_testing("T4")
def test_a_release_type_of_another_code_also_keeps_it_closed(dhf: Path) -> None:
    """The default `cr.yaml` names the release by role, so a project's own release type counts."""
    templates = Path(__file__).resolve().parents[2] / "dhfkit" / "templates" / "config" / "doc_types"
    ship = (templates / "rel.yaml").read_text().replace("code: REL", "code: SHIP").replace("prefix: REL-", "prefix: SHIP-")
    (dhf / "config" / "doc_types").mkdir(exist_ok=True)
    (dhf / "config" / "doc_types" / "ship.yaml").write_text(ship.replace("directory: 08_rel", "directory: 08_ship"))
    glob = dhf / "config" / "global.yaml"
    glob.write_text(glob.read_text().replace("omit_doc_types: []", "omit_doc_types: [REL]"))
    for rel in (dhf / "items").rglob("REL-*.yaml"):
        rel.unlink()
    created = _run(dhf, "item", "create", "--type", "SHIP", "--data", json.dumps(
        {"title": "r", "version": "1.0.0", "included_items": ["CR-001"], "release_notes": "n"}))
    assert created.exit_code == 0, created.stderr

    result = _run(dhf, "item", "transition", "CR-001", "develop")

    assert result.exit_code == 1 and "Not part of a release (included_items)" in result.stderr, result.stderr
    assert _status(dhf) == "completed"


@pytest.mark.dhf_links("SRS-044")
@pytest.mark.dhf_testing("T4")
def test_a_reopened_cr_is_left_out_of_a_release_until_it_is_completed_again(dhf: Path, tmp_path: Path) -> None:
    junit = verify_the_starter(dhf, tmp_path / "tr")
    release = lambda: json.loads(_run(dhf, "build", "release", "--release", "1.0.0", "--out-dir",
                                      str(tmp_path / "rel"), "--junit", str(junit)).stdout.splitlines()[0])
    assert release()["cr_ids"] == ["CR-001"]

    _run(dhf, "item", "transition", "CR-001", "develop")

    assert release()["cr_ids"] == []
