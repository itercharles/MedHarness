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
from medharness.validation.project import commit_base, git, keep_the_starter_text, verify_the_starter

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


def test_the_plan_prompt_shows_risks_of_another_code(tmp_path: Path) -> None:
    """HAZ takes the risk role; its items keep the RISK- prefix."""
    dhf = _replace(tmp_path, "RISK", "HAZ", {"code: RISK\n": "code: HAZ\n"},
                   also={"rcm.yaml": ("  - RISK\n", "  - HAZ\n"), "cr.yaml": ("  - RISK\n", "  - HAZ\n")})

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "plan", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.output
    assert "**RISK-001**" in result.stdout and "↳ RCM-001" in result.stdout


def test_the_code_prompt_maps_modules_of_another_code(tmp_path: Path) -> None:
    """COMP takes the software_module role; its items keep the MODULE- prefix."""
    dhf = _replace(tmp_path, "MODULE", "COMP", {"code: MODULE\n": "code: COMP\n"},
                   also={"swdd.yaml": ("  - MODULE\n", "  - COMP\n")})
    _edit(dhf, "CR-001", implementation_notes="Implement the change.")
    (dhf.parent / "docs" / "reviews").mkdir(parents=True, exist_ok=True)
    (dhf.parent / "docs" / "reviews" / "CR-001-Implementation-Plan.md").write_text("1. Follow it.\n")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "code", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.output
    assert "**MODULE-001**" in result.stdout and "- SWDD-001:" in result.stdout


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
    assert any(e.startswith("config: CHG does not declare reviewed_items")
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


def _change_and_release_types(root: Path) -> Path:
    """CR and REL both replaced: CHG takes the change_request role, RLS the release role."""
    root.mkdir()
    dhf = _change_type(root)
    config = dhf / "config"
    rel = (DEFAULTS / "rel.yaml").read_text().replace("code: REL\n", "code: RLS\n", 1).replace(
        "prefix: REL-", "prefix: RLS-", 1).replace("directory: 08_rel", "directory: 08_rls", 1).replace("  - CR\n", "  - CHG\n")
    (config / "doc_types" / "rel.yaml").unlink()
    shutil.rmtree(dhf / "items" / "08_rel")
    (config / "doc_types" / "rls.yaml").write_text(rel)
    (config / "global.yaml").write_text((config / "global.yaml").read_text().replace(
        "omit_doc_types: [CR]", "omit_doc_types: [CR, REL]"))
    keep_the_starter_text(dhf)
    _edit(dhf, "CR-001", status="completed", implementation_notes="Implement the change.", affected_risk_items=[],
          affected_items=["SRS-001"])
    commit_base(root)
    return dhf


def test_a_release_records_itself_and_its_changes_in_the_types_that_took_their_roles(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    dhf = _change_and_release_types(root)
    junit = verify_the_starter(dhf, root / "test-results")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "verified")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                                       "--out-dir", str(root / "rel"), "--junit", str(junit), "--write"])

    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout.splitlines()[0])
    assert report["rel_id"] == "RLS-001"
    record = yaml.safe_load((dhf / "items" / "08_rls" / "RLS-001.yaml").read_text())
    assert record["included_items"] == ["CR-001"] and record["status"] == "draft"
    assert "CR" not in yaml.safe_load((dhf / "releases" / "1.0.0" / "manifest.yaml").read_text())["documents"]
    assert "- SRS-001 (CR-001)" in (dhf / "releases" / "1.0.0" / "changes.md").read_text()

    git(root, "add", "-A")
    git(root, "commit", "-qm", "released")
    rerun = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                                      "--out-dir", str(root / "rel"), "--junit", str(junit), "--write"])

    assert rerun.exit_code == 0, rerun.output
    assert json.loads(rerun.stdout.splitlines()[0])["rel_id"] == "RLS-001"
    assert sorted(p.name for p in (dhf / "items" / "08_rls").iterdir()) == ["RLS-001.yaml"]


def _soup_type(root: Path) -> Path:
    """OTS takes the soup role, with OTS-001 for requests 2.6.0."""
    dhf = _replace(root, "SOUP", "OTS",
                   {"code: SOUP\n": "code: OTS\n", "prefix: SOUP-": "prefix: OTS-", "directory: 09_soup": "directory: 09_ots"})
    shutil.rmtree(dhf / "items" / "09_soup")
    (dhf / "items" / "09_ots").mkdir()
    (dhf / "items" / "09_ots" / "OTS-001.yaml").write_text(
        "id: OTS-001\ntitle: requests\nname: requests\nversion: '2.6.0'\necosystem: PyPI\npurpose: HTTP client.\n")
    return dhf


def test_the_release_bom_lists_soup_of_another_code(tmp_path: Path) -> None:
    dhf = _soup_type(tmp_path)
    junit = verify_the_starter(dhf, tmp_path / "test-results")

    CliRunner().invoke(main, ["--dhf", str(dhf), "build", "release", "--release", "1.0.0",
                              "--out-dir", str(tmp_path / "rel"), "--junit", str(junit)])

    bom = json.loads((tmp_path / "rel" / "software-bom.json").read_text())
    assert [s["id"] for s in bom["dhf_soup"]] == ["OTS-001"]
    sbom = json.loads((tmp_path / "rel" / "sbom.cdx.json").read_text())
    assert [c["name"] for c in sbom["components"]] == ["requests"]


def test_build_soup_registers_a_package_as_the_type_with_the_soup_role(tmp_path: Path) -> None:
    dhf = _soup_type(tmp_path)
    manifest = tmp_path / "requirements.txt"
    manifest.write_text("requests==2.6.0\nidna==3.7\n")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "soup", "--dependency-file", str(manifest)])

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout.splitlines()[0])["created"] == ["OTS-002"]
    assert yaml.safe_load((dhf / "items" / "09_ots" / "OTS-002.yaml").read_text())["name"] == "idna"


def test_a_new_change_of_another_code_is_not_a_possible_duplicate(tmp_path: Path) -> None:
    """The CR a branch adds is written by intake, not the model, so it is never compared with the others."""
    dhf = _change_type(tmp_path)
    commit_base(tmp_path)
    cr = yaml.safe_load((dhf / "items" / "07_cr" / "CR-001.yaml").read_text())
    (dhf / "items" / "07_cr" / "CR-002.yaml").write_text(yaml.safe_dump({**cr, "id": "CR-002"}))

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "impact", "--cr", "CR-002", "--since-ref", "main"])

    warnings = json.loads(result.stdout.splitlines()[0])["warnings"]
    assert not [w for w in warnings if "reads like" in w], warnings


def _rename_field(root: Path, doc_type: str, uid: str, old: str, new: str) -> Path:
    """A project whose *doc_type* calls its link field *new*; *uid* is rewritten to match."""
    scaffold_dhf(root)
    replace_placeholders(root, "Renamed")
    dhf = root / "DHF"
    (dhf / "config" / "doc_types").mkdir(exist_ok=True)
    text = (DEFAULTS / f"{doc_type}.yaml").read_text().replace(f"- name: {old}\n", f"- name: {new}\n")
    (dhf / "config" / "doc_types" / f"{doc_type}.yaml").write_text(text)
    path = next((dhf / "items").rglob(f"{uid}.yaml"))
    data = yaml.safe_load(path.read_text())
    data[new] = data.pop(old, [])
    path.write_text(yaml.safe_dump(data))
    return dhf


def test_the_code_prompt_maps_modules_through_a_renamed_field(tmp_path: Path) -> None:
    dhf = _rename_field(tmp_path, "swdd", "SWDD-001", "module", "component")
    _edit(dhf, "CR-001", implementation_notes="Implement the change.")
    (dhf.parent / "docs" / "reviews").mkdir(parents=True, exist_ok=True)
    (dhf.parent / "docs" / "reviews" / "CR-001-Implementation-Plan.md").write_text("1. Follow it.\n")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "code", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.output
    assert "**MODULE-001**" in result.stdout and "- SWDD-001:" in result.stdout


def test_the_plan_prompt_shows_risk_controls_through_a_renamed_field(tmp_path: Path) -> None:
    dhf = _rename_field(tmp_path, "rcm", "RCM-001", "mitigates", "controls")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "build", "plan", "--cr", "CR-001", "--prompt"])

    assert result.exit_code == 0, result.output
    assert "**RISK-001**" in result.stdout and "↳ RCM-001" in result.stdout


def test_a_change_a_release_lists_through_a_renamed_field_is_not_collected_again(tmp_path: Path) -> None:
    from medharness.services.release import _auto_collect_crs

    dhf = _rename_field(tmp_path, "rel", "REL-001", "included_items", "ships")
    _edit(dhf, "REL-001", ships=["CR-001"], version="0.9.0")
    _edit(dhf, "CR-001", status="completed")

    assert "CR-001" not in _auto_collect_crs(dhf, "1.0.0")
