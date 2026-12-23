"""A wrong configuration file printed pydantic's own report, and one unreadable item was reported three times (#674)."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.project import item_path, starter


def _stderr(root: Path, *args: str) -> str:
    from click.testing import CliRunner

    from medharness.cli import main

    result = CliRunner().invoke(main, ["--dhf", str(root / "DHF"), *args])
    assert result.exit_code == 1
    assert not any(raw in result.stderr for raw in ("pydantic", "input_value", "validation error", "Traceback")), result.stderr
    return result.stderr


@pytest.mark.parametrize(("name", "text", "said"), [
    ("global.yaml", "impact_depth: many\n", "`impact_depth` input should be a valid integer, unable to parse string as an integer, not 'many'"),
    ("global.yaml", "required_traceability:\n- source_type: SRS\n", "`required_traceability[0].direction` is missing; `required_traceability[0].target_type` is missing"),
    ("doc_types/srs.yaml", "code: SRS\nname: S\nproperties: 3\n", "doc type SRS: `prefix` is missing; doc type SRS: `properties` input should be a valid list, not 3"),
])
def test_a_wrong_configuration_names_each_field(tmp_path: Path, name: str, text: str, said: str) -> None:
    starter(tmp_path, "Config")
    path = tmp_path / "DHF" / "config" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text((path.read_text() if path.exists() else "") + "\n" + text)
    assert said in _stderr(tmp_path, "verify", "dhf")


@pytest.mark.parametrize(("entry", "said"), [
    ("{name: Me, roles: [quality-lead], key: ssh-ed25519 AAAA}", "Me: `principal` is missing; `keys` is missing; `key` is not a key it has"),
    ("{name: Me, principal: a b, roles: [], keys: [x]}", "Me: `principal` must be a single word with no spaces, not 'a b'"),
    ("Me", "entry 1: input should be a valid dictionary"),
])
def test_a_wrong_approvers_list_names_the_person_and_the_field(tmp_path: Path, entry: str, said: str) -> None:
    starter(tmp_path, "Approvers")
    (tmp_path / "DHF" / "config" / "approvers.yaml").write_text(f"- {entry}\n")
    assert said in _stderr(tmp_path, "verify", "approval")


def test_an_unreadable_item_is_reported_once(tmp_path: Path) -> None:
    starter(tmp_path, "Broken")
    item_path(tmp_path, "SRS-001").write_text("title: [a\n")
    code, answer, _ = invoke(tmp_path, "verify", "dhf")
    assert code == 1 and len(answer["errors"]) == 1 and "SRS-001.yaml could not be read" in answer["errors"][0]
