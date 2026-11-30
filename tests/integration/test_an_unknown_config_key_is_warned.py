"""A key in `global.yaml` or a doc type file that nothing reads is named, not silently ignored.

A renamed or misspelt key otherwise turns a rule off with no message. The warning
never blocks.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.validation.project import keep_the_starter_text
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Keys")
    keep_the_starter_text(tmp_path / "DHF")
    return tmp_path / "DHF"


def _verify(dhf: Path, *flags: str):
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf", *flags])
    return result, json.loads(result.stdout.splitlines()[0])


def _unknown(answer: dict) -> list[str]:
    return [w for w in answer["warnings"] if "unknown key" in w]


def _edit(path: Path, change) -> None:
    data = yaml.safe_load(path.read_text()) or {}
    change(data)
    path.write_text(yaml.safe_dump(data))


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T1")
def test_an_unknown_key_in_global_yaml_is_named_with_its_file(dhf: Path) -> None:
    _edit(dhf / "config" / "global.yaml", lambda d: d.update(foo=1))
    result, answer = _verify(dhf)
    assert result.exit_code == 0
    assert _unknown(answer) == [f"{dhf}/config/global.yaml: unknown key 'foo', which MedHarness does not read"]


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T2")
def test_an_unknown_key_in_a_rule_is_named_with_its_path(dhf: Path) -> None:
    rule = {"source_type": "SRS", "direction": "upstream", "field": "derives_from",
            "target_type": "SYS", "min_count": 1, "min_cuont": 2}
    _edit(dhf / "config" / "global.yaml", lambda d: d.update(required_traceability=[rule]))
    _, answer = _verify(dhf)
    assert _unknown(answer) == [
        f"{dhf}/config/global.yaml: unknown key 'required_traceability[0].min_cuont', which MedHarness does not read"]


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T3")
def test_an_unknown_key_in_a_doc_type_and_in_a_property_is_named(dhf: Path) -> None:
    path = dhf / "config" / "doc_types" / "srs.yaml"
    path.parent.mkdir(exist_ok=True)
    data = yaml.safe_load((Path(__file__).parents[2] / "dhfkit/templates/config/doc_types/srs.yaml").read_text())
    data["colour"] = "red"
    data["properties"][1]["lable"] = "Title"
    path.write_text(yaml.safe_dump(data))
    _, answer = _verify(dhf)
    assert sorted(_unknown(answer)) == [
        f"{dhf}/config/doc_types/srs.yaml: unknown key 'colour', which MedHarness does not read",
        f"{dhf}/config/doc_types/srs.yaml: unknown key 'properties[1].lable', which MedHarness does not read",
    ]


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T4")
def test_the_warning_does_not_block_under_strict(dhf: Path) -> None:
    _edit(dhf / "config" / "global.yaml", lambda d: d.update(foo=1))
    result, answer = _verify(dhf, "--strict")
    assert result.exit_code == 0 and answer["errors"] == []
    assert len(_unknown(answer)) == 1
    assert "WARN [config-key]" in result.stderr


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T5")
def test_a_fresh_init_and_the_defaults_warn_of_no_key(dhf: Path) -> None:
    _, answer = _verify(dhf, "--strict")
    assert _unknown(answer) == []


@pytest.mark.dhf_links("SRS-077")
@pytest.mark.dhf_testing("T6")
def test_a_malformed_config_is_reported_as_before(dhf: Path) -> None:
    (dhf / "config" / "global.yaml").write_text("project_name: [unclosed\n")
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf"])
    assert result.exit_code == 1
    assert "not valid YAML" in result.output
    assert "unknown key" not in result.output
