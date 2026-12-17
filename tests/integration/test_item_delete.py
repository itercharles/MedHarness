"""`item delete` removes an item nothing links to and no release holds, and refuses the rest."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner
from fixtures.approvals import build_project

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Delete")
    return tmp_path / "DHF"


def _run(dhf: Path, *args: str):
    return CliRunner().invoke(main, ["--dhf", str(dhf), *args])


def _file(dhf: Path, uid: str) -> list[Path]:
    return list((dhf / "items").rglob(f"{uid}.yaml"))


def _create_srs(dhf: Path) -> str:
    result = _run(dhf, "item", "create", "--type", "SRS", "--data", json.dumps(
        {"title": "Extra", "content": "The export writes a checksum.", "derives_from": ["SYS-001"]}))
    assert result.exit_code == 0, result.stderr
    return json.loads(result.stdout)["id"]


@pytest.mark.dhf_links("SRS-084")
@pytest.mark.dhf_testing("T1")
def test_an_item_nothing_links_to_is_deleted(dhf: Path) -> None:
    uid = _create_srs(dhf)

    result = _run(dhf, "item", "delete", uid)

    assert result.exit_code == 0, result.stderr
    assert json.loads(result.stdout)["id"] == uid
    assert _file(dhf, uid) == []


@pytest.mark.dhf_links("SRS-084")
@pytest.mark.dhf_testing("T2")
def test_an_item_another_links_to_is_refused(dhf: Path) -> None:
    result = _run(dhf, "item", "delete", "SYS-001")

    assert result.exit_code == 1
    assert "SYS-001 not deleted" in result.stderr and "SRS-001" in result.stderr, result.stderr
    assert _file(dhf, "SYS-001")


def test_an_unknown_item_is_refused(dhf: Path) -> None:
    result = _run(dhf, "item", "delete", "SRS-999")

    assert result.exit_code == 1 and "SRS-999" in result.stderr


@pytest.mark.dhf_links("SRS-084")
@pytest.mark.dhf_testing("T5")
def test_a_committed_item_keeps_its_id_after_it_is_deleted(dhf: Path) -> None:
    root = dhf.parent
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    uid = _create_srs(dhf)
    for args in (["add", "-A"], ["-c", "user.email=ci@example.com", "-c", "user.name=ci", "commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    assert _run(dhf, "item", "delete", uid).exit_code == 0

    assert _create_srs(dhf) != uid


@pytest.mark.dhf_links("SRS-084")
@pytest.mark.dhf_testing("T3")
def test_an_item_a_release_holds_is_refused(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    project.ready_to_release()
    project.release()
    linked = {i for line in project.run("item", "list").stdout.splitlines()
              for i in json.loads(line).get("all_linked_ids", [])}
    listed = [i["id"] for entry in project.manifest()["documents"].values() for i in entry["items"]]
    unlinked = next(uid for uid in listed if uid not in linked)
    rel = next(json.loads(line)["id"] for line in project.run("item", "list", "--type", "REL").stdout.splitlines()
               if json.loads(line).get("version") == "1.0.0")

    for uid in (unlinked, rel):
        result = project.run("item", "delete", uid)

        assert result.exit_code == 1, result.stdout
        assert f"{uid} not deleted: release 1.0.0 holds it" in result.stderr, result.stderr
        assert _file(project.dhf, uid)


@pytest.mark.dhf_links("SRS-084")
@pytest.mark.dhf_testing("T4")
def test_an_unreadable_manifest_refuses_the_delete(dhf: Path) -> None:
    uid = _create_srs(dhf)
    (dhf / "releases" / "1.0.0").mkdir(parents=True)
    (dhf / "releases" / "1.0.0" / "manifest.yaml").write_text("not: a manifest\n")

    result = _run(dhf, "item", "delete", uid)

    assert result.exit_code == 1 and "releases/1.0.0/manifest.yaml is not a release manifest" in result.stderr
    assert _file(dhf, uid)
