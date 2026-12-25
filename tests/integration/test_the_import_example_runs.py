"""docs/importing.md's CSV and script, run as written in an `init` project, create linked items and leave `verify dhf` without errors."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

DOC = Path(__file__).resolve().parents[2] / "docs" / "importing.md"


def _block(lang: str, nth: int = 0) -> str:
    return re.findall(rf"^```{lang}\n(.*?)^```$", DOC.read_text(encoding="utf-8"), re.S | re.M)[nth]


def test_the_imported_items_are_linked_and_verify_dhf_has_no_error(tmp_path: Path) -> None:
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "medharness").write_text(f'#!/bin/sh\nexec "{sys.executable}" -m medharness "$@"\n')
    (shim / "medharness").chmod(0o755)
    work = tmp_path / "work"
    work.mkdir()
    env = {**os.environ, "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": os.devnull}
    for cmd in (["git", "init", "-q", "-b", "main"], ["medharness", "init"]):
        subprocess.run(cmd, cwd=work, env=env, check=True, capture_output=True)

    (work / "requirements.csv").write_text(_block("csv"), encoding="utf-8")
    (work / "import_requirements.py").write_text(_block("python"), encoding="utf-8")
    ran = subprocess.run([sys.executable, "import_requirements.py"], cwd=work, env=env, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    ids = ast.literal_eval(ran.stdout)

    assert {k: v.split("-")[0] for k, v in ids.items()} == {
        "Report export": "CRS", "PDF export": "SYS", "Print export": "SYS", "PDF layout": "SRS", "PDF failure": "SRS"}
    items = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (work / "DHF" / "items").rglob("*.yaml")}
    for title in ("PDF export", "Print export"):
        assert items[ids[title]]["satisfies"] == [ids["Report export"]]
    for title in ("PDF layout", "PDF failure"):
        assert items[ids[title]]["derives_from"] == [ids["PDF export"]]

    verify = subprocess.run(["medharness", "--dhf", "DHF", "verify", "dhf"], cwd=work, env=env, capture_output=True, text=True)
    assert verify.returncode == 0, verify.stderr
    report = json.loads(verify.stdout)
    assert report["errors"] == []
    gaps = [w for w in report["warnings"] if w.startswith("coverage: ")]
    assert len(gaps) == 3 and all(f"`{gap}`" in DOC.read_text(encoding="utf-8") for gap in gaps)
    imported = set(ids.values())
    assert not [w for w in report["warnings"] if w.split(":")[0] in imported and "placeholder" in w]


def test_a_table_with_its_own_ids_keeps_them(tmp_path: Path) -> None:
    def cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-m", "medharness", *args], cwd=tmp_path, capture_output=True, text=True)

    assert cli("init").returncode == 0
    for sample in (tmp_path / "DHF/items").rglob("*.yaml"):
        sample.unlink()
    table = _block("csv", 1) + "SW-REQ-96,SRS,Second,Another requirement.,SYS-REQ-99\n"
    (tmp_path / "trace.csv").write_text(table, encoding="utf-8")
    (tmp_path / "import_with_ids.py").write_text(_block("python", 1), encoding="utf-8")
    ran = subprocess.run([sys.executable, "import_with_ids.py"], cwd=tmp_path, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == "SW-REQ-96 links to SYS-REQ-99, which is not in the table\n"

    control = json.loads(cli("item", "get", "CTRL-4").stdout)
    assert control["mitigates"] == ["HAZ-3"] and control["implements"] == ["SYS-REQ-12", "SW-REQ-95"]
    assert (tmp_path / "DHF/items/11_rcm/CTRL-4.yaml").is_file()
    errors = json.loads(cli("verify", "dhf").stdout)["errors"]
    assert errors == ["SW-REQ-96: derives_from → SYS-REQ-99, which does not exist"], errors

    created = cli("item", "create", "--type", "SRS", "--data", '{"title": "Next", "derives_from": ["SYS-REQ-12"]}')
    assert json.loads(created.stdout)["id"] == "SW-REQ-097"
    assert "`SW-REQ-096`" in DOC.read_text(encoding="utf-8")


@pytest.fixture
def imports(tmp_path: Path):
    """Run the script that keeps IDs on a table, in a project without the sample items."""
    assert subprocess.run([sys.executable, "-m", "medharness", "init"], cwd=tmp_path, capture_output=True).returncode == 0
    for sample in (tmp_path / "DHF/items").rglob("*.yaml"):
        sample.unlink()
    (tmp_path / "import_with_ids.py").write_text(_block("python", 1), encoding="utf-8")

    def run(table: str) -> tuple[subprocess.CompletedProcess[str], dict[str, dict]]:
        (tmp_path / "trace.csv").write_text(table, encoding="utf-8")
        ran = subprocess.run([sys.executable, "import_with_ids.py"], cwd=tmp_path, capture_output=True, text=True)
        return ran, {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (tmp_path / "DHF/items").rglob("*.yaml")}
    return run


def test_a_table_as_excel_saves_it_is_read(imports) -> None:
    ran, items = imports("\ufeffid;type;title;content;links;verification_criteria\n"
                         "UR-1;CRS;Warned;The nurse is warned.;;\n"
                         'SYS-1;SYS;Alarm;"The alarm shall:\n- sound; at once\n- stay";UR-1;An alarm within 2 s\n'
                         "SYS-2;SYS;Limit;The limit is 38.0.;UR-1;\n"
                         'SW-1 ;SRS;Report;It reports.;"SYS-1, SYS-2";\n')
    assert ran.returncode == 0 and ran.stdout == "", ran.stderr
    assert items["SW-1"]["derives_from"] == ["SYS-1", "SYS-2"]
    assert items["SYS-1"]["content"] == "The alarm shall:\n- sound; at once\n- stay"
    assert items["SYS-1"]["verification_criteria"] == "An alarm within 2 s" and "verification_criteria" not in items["SYS-2"]


def test_a_table_with_ids_that_cannot_be_kept_imports_nothing_and_names_the_rows(imports) -> None:
    ran, items = imports("id,type,title,content,links\nSW-1,SRS,A,a,\n,SRS,,second paragraph,\nSW-1,SRS,B,b,\nSW-2a,SRS,C,c,\nSW-3.2,SRS,D,d,\n")
    assert ran.returncode == 1 and items == {}
    assert ran.stderr.splitlines() == [
        "Nothing was imported. Correct trace.csv:",
        "row 3: the ID '' does not end in a number after a prefix",
        "row 4: SW-1 is there twice",
        "row 5: the ID 'SW-2a' does not end in a number after a prefix",
        "row 6: SW-3.2 does not start with SW-, as the SRS rows above do"]
