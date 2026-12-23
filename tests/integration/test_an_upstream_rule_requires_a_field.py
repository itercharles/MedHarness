"""Malformed rules are configuration errors, not missing links on items."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf
from medharness.validation.project import keep_the_starter_text


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Traceability")
    path = tmp_path / "DHF"
    keep_the_starter_text(path)
    return path


def _verify(dhf: Path, **rule: object):
    path = dhf / "config" / "global.yaml"
    config = yaml.safe_load(path.read_text())
    config["required_traceability"] = [{"source_type": "SRS", "target_type": "SYS", **rule}]
    path.write_text(yaml.safe_dump(config))
    return CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf"])


@pytest.mark.dhf_links("SRS-037")
@pytest.mark.dhf_testing("T5")
@pytest.mark.parametrize("field", [{"field": None}, {"field": ""}, {"field": "  "}])
def test_an_invalid_upstream_rule_is_rejected_before_checking_items(dhf: Path, field: dict) -> None:
    result = _verify(dhf, direction="upstream", **field)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "does not match the config schema" in result.stderr
    assert "required_traceability[0]" in result.stderr
    assert "field is required for upstream traceability rules" in result.stderr


@pytest.mark.parametrize("rule", [
    {"direction": "upstream", "field": "derives_from"},
    {"source_type": "SYS", "target_type": "SRS", "direction": "downstream"},
])
def test_valid_rule_configs_still_run_the_gate(dhf: Path, rule: dict) -> None:
    result = _verify(dhf, **rule)
    assert result.exit_code == 0
    answer = json.loads(result.stdout)
    assert answer["gate"] == "verify dhf"
    assert answer["passed"] is True
    assert answer["errors"] == []
    assert "does not match the config schema" not in result.stderr
