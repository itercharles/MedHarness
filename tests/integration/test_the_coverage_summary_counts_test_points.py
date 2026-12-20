"""The summary of `verify tests` counts uncovered test points, not only requirements (#619)."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from dhfkit.store import open_store
from dhfkit.tests.fixtures import bare_dhf
from medharness.cli import main


def test_a_requirement_with_a_point_left_uncovered_shows_in_the_summary(tmp_path: Path) -> None:
    dhf = bare_dhf(tmp_path / "DHF")
    open_store(dhf).create_item({"type": "SRS", "title": "The dose scale is shown",
                                 "verification_method": ["Test"], "testing": "T1: it is shown\nT2: it has units"})
    junit = tmp_path / "junit.xml"
    junit.write_text(
        '<testsuite name="s"><testcase classname="t" name="scale"><properties>'
        '<property name="medharness.links" value="SRS-001"/>'
        '<property name="medharness.testing" value="T1"/></properties></testcase></testsuite>',
        encoding="utf-8")

    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "tests", "--junit", str(junit)])
    answer = json.loads(result.stdout.splitlines()[0])

    assert result.exit_code == 1
    assert answer["errors"] == ["SRS-001: test points T2 uncovered"]
    assert answer["summary"] == "Failed: 1/1 requirement(s) covered by passing tests; 1 test point(s) uncovered."
