"""`item transition` writes the new status and nothing else, and lands where it was sent.

A move out of a stable state is the project's to define (`closed` → `open` for a reopened defect).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from dhfkit.paths import DEFAULT_CONFIG_DIR
from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf

FILLED = {"description": "It breaks on load.", "steps_to_reproduce": "Open the app and load a study.",
          "severity": "Low", "assigned_to": "dev", "resolution": "The loader reads the header first."}


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Moves")
    dhf = tmp_path / "DHF"
    def_type = yaml.safe_load((DEFAULT_CONFIG_DIR / "doc_types" / "def.yaml").read_text())
    def_type["lifecycle"]["transitions"].append({"from_states": ["closed"], "to_state": "open", "label": "Reopen"})
    (dhf / "config" / "doc_types").mkdir(exist_ok=True)
    (dhf / "config" / "doc_types" / "def.yaml").write_text(yaml.safe_dump(def_type, sort_keys=False))
    return dhf


def _run(dhf: Path, *args: str):
    return CliRunner().invoke(main, ["--dhf", str(dhf), *args])


def _create_defect(dhf: Path) -> tuple[str, Path]:
    result = _run(dhf, "item", "create", "--type", "DEF", "--data",
                  json.dumps({"title": "Loader fails", **FILLED}))
    assert result.exit_code == 0, result.output
    answer = json.loads(result.stdout)
    return answer["id"], Path(answer["file_path"])


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T3")
def test_the_moves_are_also_listed_for_a_person(dhf: Path) -> None:
    assert _run(dhf, "item", "transition", "CR-001", "design").exit_code == 0
    result = _run(dhf, "item", "transitions", "CR-001")
    moves = {m["to_state"]: m["can_transition"] for m in json.loads(result.stdout)["transitions"]}
    head, *lines = result.stderr.splitlines()
    assert head == "CR-001 is design, and can move to:"
    assert {line.split(":")[0].strip(): ": not yet, " not in line for line in lines} == moves
    # REL-001 lists CR-001, which blocks its reopening from `completed` and says nothing of this move.
    needs = "Implementation notes written (implementation_notes)"
    assert f"  develop: not yet, {needs}" in lines
    refused = _run(dhf, "item", "transition", "CR-001", "develop")
    assert refused.exit_code == 1 and f"cannot move to 'develop': {needs}." in refused.stderr


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T5")
def test_a_transition_changes_only_the_status_line(dhf: Path) -> None:
    uid, path = _create_defect(dhf)
    before = path.read_text().splitlines()

    result = _run(dhf, "item", "transition", uid, "open")

    assert result.exit_code == 0, result.output
    after = path.read_text().splitlines()
    assert [line for line in after if line not in before] == ["status: open"]
    assert [line for line in before if line not in after] == ["status: draft"]


@pytest.mark.dhf_links("SRS-062")
@pytest.mark.dhf_testing("T5")
def test_a_move_out_of_a_stable_state_lands_where_it_was_sent(dhf: Path) -> None:
    uid, path = _create_defect(dhf)
    for state in ("open", "in_progress", "resolved", "closed"):
        assert _run(dhf, "item", "transition", uid, state).exit_code == 0

    result = _run(dhf, "item", "transition", uid, "open")

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "open"
    assert yaml.safe_load(path.read_text())["status"] == "open"
