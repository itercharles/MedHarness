"""The checks find change requests and SOUP by the type's role, not by the codes `CR` and `SOUP`.

A project may replace a default type with its own: omit the default, declare a type with the same role.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf
from medharness.services.verify_release import unfinished_changes

DEFAULTS = Path(__file__).resolve().parents[2] / "dhfkit" / "templates" / "config" / "doc_types"


def _replace(root: Path, default: str, new: str, replacements: dict[str, str], *, also: dict[str, str] = ()) -> Path:
    """A project where the default type *default* is omitted and *new* takes its role."""
    scaffold_dhf(root)
    replace_placeholders(root, "Renamed")
    config = root / "DHF" / "config"
    (config / "doc_types").mkdir(exist_ok=True)
    text = (DEFAULTS / f"{default.lower()}.yaml").read_text()
    for old, value in replacements.items():
        text = text.replace(old, value, 1)
    (config / "doc_types" / f"{new.lower()}.yaml").write_text(text)
    for name, (old, value) in dict(also).items():
        (config / "doc_types" / name).write_text((DEFAULTS / name).read_text().replace(old, value))
    (config / "global.yaml").write_text((config / "global.yaml").read_text() + f"\nomit_doc_types: [{default}]\n")
    return root / "DHF"


def _change_type(root: Path) -> Path:
    """CHG takes the change_request role; its items keep the CR- prefix, so the starter CR-001 is a CHG."""
    return _replace(root, "CR", "CHG", {"code: CR\n": "code: CHG\n"}, also={"rel.yaml": ("  - CR\n", "  - CHG\n")})


def _edit(dhf: Path, uid: str, **fields) -> None:
    path = next((dhf / "items").rglob(f"{uid}.yaml"))
    data = yaml.safe_load(path.read_text())
    data.update(fields)
    path.write_text(yaml.safe_dump(data))


def test_a_completed_change_of_another_code_is_held_to_its_record(tmp_path: Path) -> None:
    dhf = _change_type(tmp_path)
    _edit(dhf, "CR-001", status="completed")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf"])

    answer = json.loads(result.stdout.splitlines()[0])
    assert any(w.startswith("CR-001: completed, but `implementation_notes`") for w in answer["warnings"]), answer


def test_a_change_type_that_lacks_the_plan_fields_is_named(tmp_path: Path) -> None:
    dhf = _change_type(tmp_path)
    chg = dhf / "config" / "doc_types" / "chg.yaml"
    data = yaml.safe_load(chg.read_text())
    data["properties"] = [p for p in data["properties"] if not (isinstance(p, dict) and p.get("name") == "reviewed_items")]
    chg.write_text(yaml.safe_dump(data))

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "dhf"])

    assert result.exit_code == 1
    assert any(e.startswith("config: CR does not declare reviewed_items")
               for e in json.loads(result.stdout.splitlines()[0])["errors"])


def test_an_unfinished_change_of_another_code_is_named_by_the_release(tmp_path: Path) -> None:
    dhf = _change_type(tmp_path)
    _edit(dhf, "CR-001", status="develop", affected_items=["SRS-001"])

    _, warnings = unfinished_changes(dhf, "1.0.0", [])

    assert [w.split(":")[0] for w in warnings] == ["CR-001"]


def test_soup_of_another_code_is_scanned(tmp_path: Path) -> None:
    dhf = _replace(tmp_path, "SOUP", "OTS",
                   {"code: SOUP\n": "code: OTS\n", "prefix: SOUP-": "prefix: OTS-", "directory: 09_soup": "directory: 09_ots"})
    shutil.rmtree(dhf / "items" / "09_soup")
    (dhf / "items" / "09_ots").mkdir()
    (dhf / "items" / "09_ots" / "OTS-001.yaml").write_text(
        "id: OTS-001\ntitle: requests\nname: requests\nversion: '2.6.0'\necosystem: PyPI\npurpose: HTTP client.\n")
    answer = MagicMock()
    answer.__enter__ = lambda s: s
    answer.__exit__ = MagicMock(return_value=False)
    answer.read.return_value = json.dumps({"results": [{"vulns": [{"id": "GHSA-x", "summary": "bad"}]}]}).encode()

    with patch("urllib.request.urlopen", return_value=answer):
        result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])

    assert result.exit_code == 1, result.output
    assert json.loads(result.stdout.splitlines()[0])["errors"][0].startswith("OTS-001: requests@2.6.0 has GHSA-x")
