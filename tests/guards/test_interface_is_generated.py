"""The command reference in docs/interface.md is generated, so it cannot drift.

It had drifted every way a hand-kept copy can: a README table that listed 8 of
16 commands, a manifest that called `--junit` required when the command did not,
a hint that named an option the command had lost. The command list and the gate
table are now rendered from the Click tree and `services/gates.py`; this fails
when the committed document is not what the generator writes.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import click

from medharness.cli import main

ROOT = Path(__file__).resolve().parents[2]


def _generator():
    spec = importlib.util.spec_from_file_location(
        "generate_interface", ROOT / "scripts" / "generate_interface.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_document_is_what_the_generator_writes() -> None:
    generator = _generator()
    current = generator.DOC.read_text(encoding="utf-8")
    assert generator.update(current) == current, (
        "docs/interface.md is out of date: run `python scripts/generate_interface.py`"
    )


def test_every_other_generated_document_is_what_the_generator_writes() -> None:
    """docs/for-quality.md has a generated block too, and no other guard read it."""
    generator = _generator()
    stale = [str(path.relative_to(ROOT)) for path, blocks in generator.OTHER_BLOCKS.items()
             if generator.update(path.read_text(encoding="utf-8"), blocks) != path.read_text(encoding="utf-8")]
    assert not stale, f"{stale} out of date: run `python scripts/generate_interface.py`"


def test_every_command_is_in_the_document() -> None:
    """Generated is not the same as complete: check it against the tree itself."""
    generator = _generator()
    listed = generator.render_reference() + generator.render_gate_table()
    for group, node in main.commands.items():
        commands = node.commands.items() if isinstance(node, click.Group) else [("", node)]
        for name, _ in commands:
            path = f"{group} {name}".strip()
            assert f"`{path}`" in listed, f"`{path}` is missing from docs/interface.md"


def test_every_command_that_reports_has_its_shape_declared() -> None:
    """A `build` command or `init` answers with a report; each one is declared in
    medharness/results.py, so the interface document lists its fields."""
    shapes = _generator().render_shapes()
    reporting = [f"build {name}" for name in main.commands["build"].commands] + ["init"]
    missing = [c for c in reporting if f"#### `{c}`" not in shapes]
    assert not missing, f"no declared result shape for {missing}; add one to medharness/results.py"
