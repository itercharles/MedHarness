"""A DHF below the top of its repository, `repo/product/DHF`, as `docs/interface.md` allows.

The project is the DHF's parent; git runs there with `--relative`, so the DHF's changes are
seen and a `DHF/` elsewhere in the repository is not this project's.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _edit(path: Path, **fields) -> None:
    data = yaml.safe_load(path.read_text())
    data.update(fields)
    path.write_text(yaml.safe_dump(data))


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`product/DHF` with SRS-001 changed on a branch, and a decoy `DHF/` at the top changed too."""
    scaffold_dhf(tmp_path / "product")
    replace_placeholders(tmp_path / "product", "Nested")
    decoy = tmp_path / "DHF" / "items" / "03_srs" / "SRS-009.yaml"
    decoy.parent.mkdir(parents=True)
    decoy.write_text("id: SRS-009\ntitle: not this project's\n")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feat")
    _edit(tmp_path / "product" / "DHF" / "items" / "03_srs" / "SRS-001.yaml", title="Changed on the branch")
    _edit(decoy, title="changed too")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _impact(dhf: str) -> dict:
    result = CliRunner().invoke(main, ["--dhf", dhf, "verify", "impact", "--cr", "CR-001", "--since-ref", "main"])
    assert result.exit_code == 1, result.output
    return json.loads(result.stdout.splitlines()[0])


def test_the_nested_dhfs_change_is_seen_and_a_dhf_elsewhere_is_not(repo: Path) -> None:
    errors = _impact("product/DHF")["errors"]

    assert "CR-001: the branch changes SRS-001 since main, which it does not list in affected_items." in errors
    assert not any("SRS-009" in e for e in errors), errors


def test_a_dhf_named_in_another_case_is_read_as_stored(repo: Path) -> None:
    if not Path("product/dhf").exists():
        pytest.skip("a case-sensitive filesystem: `product/dhf` is another directory, which does not exist")

    assert _impact("product/dhf")["errors"] == _impact("product/DHF")["errors"]
