"""Every read answers with what the item's file holds now (#613).

The loader parses each distinct file content once per process; an edit by hand, by an
agent or by git between two reads must still be seen, and a caller changing what it read
must not change what the next read answers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.local_adapter import LocalDHFAdapter
from dhfkit.store import open_store
from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Reads")
    return tmp_path / "DHF"


def _get(dhf: Path, uid: str) -> dict:
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "item", "get", uid])
    assert result.exit_code == 0, result.stderr
    return json.loads(result.stdout)


def test_a_file_edited_between_two_reads_is_read_again(dhf: Path) -> None:
    path = Path(_get(dhf, "SRS-001")["file_path"])
    original = path.read_bytes()
    path.write_text(original.decode().replace("title:", "title: Edited", 1), encoding="utf-8")
    assert _get(dhf, "SRS-001")["title"].startswith("Edited")
    path.write_bytes(original)
    assert not _get(dhf, "SRS-001")["title"].startswith("Edited")


def test_changing_an_item_that_was_read_does_not_change_the_next_read(dhf: Path) -> None:
    adapter = LocalDHFAdapter(dhf / "items", open_store(dhf).config)
    adapter.load_by_uid("SRS-001").model_extra["derives_from"].append("SYS-999")
    assert adapter.load_by_uid("SRS-001").model_extra["derives_from"] == ["SYS-001"]
