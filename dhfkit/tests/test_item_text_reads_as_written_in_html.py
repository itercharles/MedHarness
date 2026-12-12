"""Item text is plain text: in an HTML or PDF specification it reads as written.

Python-Markdown passes raw HTML through, so `<min>` in a requirement vanished as an unknown tag
and `<script>` ran in the reader's browser.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from dhfkit.store import open_store
from dhfkit.tests.fixtures import default_dhf


def _html(tmp_path: Path, content: str) -> str:
    dhf = default_dhf(tmp_path, "Escape")
    path = next((dhf / "items").rglob("SRS-001.yaml"))
    data = yaml.safe_load(path.read_text())
    data["content"] = content
    path.write_text(yaml.safe_dump(data))
    result = open_store(dhf).render_spec("SRS", "html", tmp_path / "out", "1.0")
    return Path(result["path"]).read_text(encoding="utf-8")


def test_angle_brackets_in_item_text_are_kept(tmp_path: Path) -> None:
    page = _html(tmp_path, "The dose stays between <min> and <max>. <script>alert(1)</script>")
    assert "&lt;min&gt;" in page and "&lt;max&gt;" in page
    assert "<script>" not in page


def test_code_in_item_text_is_shown_once_escaped(tmp_path: Path) -> None:
    page = _html(tmp_path, "The check is `dose < limit`.")
    assert "<code>dose &lt; limit</code>" in page


def test_the_templates_own_markup_still_renders(tmp_path: Path) -> None:
    page = _html(tmp_path, "The export writes a file.")
    assert '<div class="requirement-section">' in page and "&lt;div" not in page
