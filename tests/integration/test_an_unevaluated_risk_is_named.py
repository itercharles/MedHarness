"""`verify dhf` names what a risk leaves blank; a risk with only a title used to pass unremarked (#630)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.project import edit, starter

FIELDS = ("hazard", "effect", "severity_pre", "probability_pre", "severity_post", "probability_post", "risk_acceptability")


def _risk_warnings(root: Path) -> tuple[int, list[str], str]:
    code, answer, stderr = invoke(root, "verify", "dhf", "--strict")
    return code, [w for w in answer["warnings"] if "not evaluated" in w], stderr


@pytest.mark.dhf_links("SRS-096")
@pytest.mark.dhf_testing("T1")
def test_a_risk_with_only_a_title_is_named_with_its_blank_fields(tmp_path: Path) -> None:
    starter(tmp_path, "Risk")
    assert _risk_warnings(tmp_path)[:2] == (0, [])
    edit(tmp_path, "RISK-001", **dict.fromkeys(FIELDS), cause=None, risk_benefit=None)
    code, found, stderr = _risk_warnings(tmp_path)
    assert found == [f"RISK-001: the risk is not evaluated: {', '.join(FIELDS)} are blank"]
    assert code == 0, "a new check is a warning until the next major"
    assert "item update RISK-001 --data '{\"hazard\"" in stderr
    assert '"severity_pre": "<S1|S2|S3|S4|S5>"' in stderr and '"risk_acceptability": "<Acceptable|' in stderr


@pytest.mark.dhf_links("SRS-096")
@pytest.mark.dhf_testing("T1")
def test_one_blank_field_is_enough(tmp_path: Path) -> None:
    starter(tmp_path, "Risk")
    edit(tmp_path, "RISK-001", risk_acceptability=None)
    assert _risk_warnings(tmp_path)[1] == ["RISK-001: the risk is not evaluated: risk_acceptability is blank"]


@pytest.mark.dhf_links("SRS-096")
@pytest.mark.dhf_testing("T2")
def test_a_risk_type_of_the_projects_own_is_held_to_its_own_fields(tmp_path: Path) -> None:
    starter(tmp_path, "Risk")
    types = tmp_path / "DHF" / "config" / "doc_types"
    types.mkdir(exist_ok=True)
    (types / "risk.yaml").write_text(
        "code: RISK\nrole: risk\nname: Risk\nprefix: RISK-\ndirectory: 10_risk\nproperties:\n- id\n"
        "- {name: title, format: short_text, label: Title}\n- {name: hazard, format: long_text, label: Hazard}\n",
        encoding="utf-8")
    path = tmp_path / "DHF" / "items" / "10_risk" / "RISK-001.yaml"
    path.write_text("id: RISK-001\ntitle: Overdose\n", encoding="utf-8")
    assert _risk_warnings(tmp_path)[1] == ["RISK-001: the risk is not evaluated: hazard is blank"]
