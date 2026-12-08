"""What counts as a break between two public surfaces, and when it blocks a release."""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("check_breaking", ROOT / "scripts" / "check_breaking.py")
check_breaking = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_breaking)

SURFACE = {
    "commands": {"verify dhf": {"arguments": {"path": {"required": False}},
                                "options": {"--format": {"required": False, "flag": False, "multiple": False,
                                                         "choices": {"json": True, "text": True}}}}},
    "reports": {"GateResult": {"passed": "boolean", "errors": "list of strings"}},
    "config": {"global.yaml": {"impact_depth": {"type": "integer", "required": False}}},
    "lifecycle_check_types": {"field_written": True},
    "subject_words": {"dhf": True},
    "defaults": {"required_properties": {"SRS.content": True},
                 "required_lifecycle_checks": {"CR: develop: design": "field_not_empty",
                                               "CR: develop: free": "not_listed_in"},
                 "required_traceability": {"SRS upstream derives_from to SYS": 1}},
}


def _changed(change) -> dict:
    new = copy.deepcopy(SURFACE)
    change(new)
    return new


def _fmt(new: dict) -> dict:
    return new["commands"]["verify dhf"]["options"]["--format"]


@pytest.mark.parametrize("change, expected", [
    (lambda s: s["commands"].pop("verify dhf"), "commands.verify dhf.arguments.path.required: removed"),
    (lambda s: s["commands"]["verify dhf"]["options"].pop("--format"),
     "commands.verify dhf.options.--format.choices.json: removed"),
    (lambda s: _fmt(s)["choices"].pop("text"), "commands.verify dhf.options.--format.choices.text: removed"),
    (lambda s: s["reports"]["GateResult"].pop("errors"), "reports.GateResult.errors: removed"),
    (lambda s: s["reports"]["GateResult"].update(passed="string"),
     "reports.GateResult.passed: changed from 'boolean' to 'string'"),
    (lambda s: _fmt(s).update(flag=True), "commands.verify dhf.options.--format.flag: changed from False to True"),
    (lambda s: s["commands"]["verify dhf"]["options"]["--format"].update(required=True),
     "commands.verify dhf.options.--format: now required"),
    (lambda s: s["commands"]["verify dhf"]["arguments"]["path"].update(required=True),
     "commands.verify dhf.arguments.path: now required"),
    (lambda s: s["commands"]["verify dhf"]["options"].update({"--new": {"required": True, "flag": False, "multiple": False}}),
     "commands.verify dhf.options.--new: new and required"),
    (lambda s: s["config"]["global.yaml"].pop("impact_depth"), "config.global.yaml.impact_depth.type: removed"),
    (lambda s: s["config"]["global.yaml"]["impact_depth"].update(type="string"),
     "config.global.yaml.impact_depth.type: changed from 'integer' to 'string'"),
    (lambda s: s["lifecycle_check_types"].pop("field_written"), "lifecycle_check_types.field_written: removed"),
    (lambda s: s["subject_words"].pop("dhf"), "subject_words.dhf: removed"),
    (lambda s: s["defaults"]["required_properties"].update({"SYS.title": True}),
     "defaults.required_properties.SYS.title: a stricter default"),
    (lambda s: s["defaults"]["required_traceability"].update({"SYS upstream satisfies to CRS": 1}),
     "defaults.required_traceability.SYS upstream satisfies to CRS: a stricter default"),
    (lambda s: s["defaults"]["required_traceability"].update({"SRS upstream derives_from to SYS": 2}),
     "defaults.required_traceability.SRS upstream derives_from to SYS: a stricter default"),
    (lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: completed: notes": "field_written"}),
     "defaults.required_lifecycle_checks.CR: completed: notes: a stricter default"),
    (lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: develop: design": "field_written"}),
     "defaults.required_lifecycle_checks.CR: develop: design: a stricter default"),
    (lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: develop: free": "field_present"}),
     "defaults.required_lifecycle_checks.CR: develop: free: a stricter default"),
    (lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: develop: design": "not_listed_in"}),
     "defaults.required_lifecycle_checks.CR: develop: design: a stricter default"),
    (lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: develop: design": 2}),
     "defaults.required_lifecycle_checks.CR: develop: design: a stricter default"),
    (lambda s: s["defaults"]["required_traceability"].update({"SRS upstream derives_from to SYS": "field_written"}),
     "defaults.required_traceability.SRS upstream derives_from to SYS: a stricter default"),
    (lambda s: s["defaults"]["required_traceability"].update({"SRS upstream derives_from to SYS": True}),
     "defaults.required_traceability.SRS upstream derives_from to SYS: a stricter default"),
])
def test_each_kind_of_break_is_listed(change, expected: str) -> None:
    assert expected in check_breaking.breaking(SURFACE, _changed(change))


@pytest.mark.parametrize("change", [
    lambda s: s["commands"].update({"build new": {"arguments": {}, "options": {}}}),
    lambda s: s["commands"]["verify dhf"]["options"].update({"--opt": {"required": False, "flag": True, "multiple": False}}),
    lambda s: _fmt(s)["choices"].update(yaml=True),
    lambda s: s["reports"]["GateResult"].update(extra="string"),
    lambda s: s["config"]["global.yaml"].update(new_key={"type": "string", "required": False}),
    lambda s: s["subject_words"].update(git=True),
    lambda s: s["lifecycle_check_types"].update(other=True),
    lambda s: s["commands"]["verify dhf"]["arguments"]["path"].update(required=False),
    lambda s: s["defaults"]["required_properties"].pop("SRS.content"),
    lambda s: s["defaults"]["required_traceability"].pop("SRS upstream derives_from to SYS"),
    lambda s: s["defaults"]["required_traceability"].update({"SRS upstream derives_from to SYS": 0}),
    lambda s: s["defaults"]["required_lifecycle_checks"].update({"CR: develop: design": "field_present"}),
    lambda s: s["defaults"]["required_lifecycle_checks"].pop("CR: develop: design"),
])
def test_an_addition_or_a_relaxation_is_not_a_break(change) -> None:
    assert check_breaking.breaking(SURFACE, _changed(change)) == []


def test_an_emptied_mapping_is_not_a_removal_of_its_parent() -> None:
    new = _changed(lambda s: s["commands"]["verify dhf"]["arguments"].update(more={"required": False}))
    old = _changed(lambda s: s["commands"]["verify dhf"].update(arguments={}))
    assert check_breaking.breaking(old, new) == []


BROKEN = _changed(lambda s: s["reports"]["GateResult"].pop("errors"))


@pytest.mark.parametrize("previous, new, blocks", [
    ("1.2.0", "1.3.0", True),
    ("1.2.0", "1.2.1", True),
    ("1.2.0", "2.0.0", False),
    ("0.93.1", "0.94.0", False),
    ("0.93.1", "1.0.0", False),
])
def test_a_break_blocks_only_inside_a_major_from_1_0(previous: str, new: str, blocks: bool) -> None:
    result = check_breaking.judge(SURFACE, BROKEN, previous, new)
    assert result["passed"] is (not blocks)
    assert bool(result["errors"]) is blocks and bool(result["warnings"]) is not blocks


def test_no_break_passes_clean() -> None:
    result = check_breaking.judge(SURFACE, SURFACE, "1.2.0", "1.3.0")
    assert result == {"passed": True, "summary": "No breaking difference from 1.2.0 to 1.3.0.",
                      "errors": [], "warnings": []}


def test_a_previous_release_without_a_surface_passes_with_a_warning() -> None:
    result = check_breaking.judge(None, SURFACE, "0.93.1", "0.94.0")
    assert result["passed"] is True and result["errors"] == []
    assert len(result["warnings"]) == 1 and "public-surface.json" in result["warnings"][0]
