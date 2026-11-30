"""The configuration reference and the public surface are generated, and a release checks the surface.

`docs/public-surface.json` is what `scripts/check_breaking.py` compares across
releases; a hand-edited or stale copy would let a break through, so it is what the
generator writes. The release preflight must run the check.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _generator():
    spec = importlib.util.spec_from_file_location("generate_interface", ROOT / "scripts" / "generate_interface.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_configuration_reference_is_what_the_generator_writes() -> None:
    generator = _generator()
    path = ROOT / "docs" / "configuration.md"
    current = path.read_text(encoding="utf-8")
    assert generator.update(current, generator.OTHER_BLOCKS[path]) == current, (
        "docs/configuration.md is out of date: run `python scripts/generate_interface.py`")


def test_the_public_surface_is_what_the_generator_writes() -> None:
    generator = _generator()
    assert generator.SURFACE.read_text(encoding="utf-8") == generator.render_surface(), (
        "docs/public-surface.json is out of date: run `python scripts/generate_interface.py`")


def test_the_release_preflight_runs_the_breaking_change_check() -> None:
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    preflight = workflow.split("\n  tests:")[0]
    assert "scripts/check_breaking.py" in preflight and "docs/public-surface.json" in preflight
