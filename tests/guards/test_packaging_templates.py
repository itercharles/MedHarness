"""Guards on what the wheel does and does not carry.

The CI workflow is deliberately not part of the release payload — adopters copy
it from `docs/adopting.md` and own it. That policy had drifted: `scaffold_dhf`
copied the template, `_UPGRADE_MAP` claimed to manage it, and the README showed
it as init output, while `exclude-package-data` kept it out of the wheel. So
`init` silently created no workflow and `upgrade` reported "all up to date"
about a file it never opened.

Nothing caught it, because the scaffold CI job installs with `pip install -e .`,
where the repo tree stands in for the package and every template is present.
These tests check the built distribution, which is the only place the split
between policy and payload is visible.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

from dhfkit.paths import DEFAULTS_DIR as _TEMPLATES_DIR

REPO_ROOT = Path(__file__).resolve().parents[2]


WORKFLOW_TEMPLATE = REPO_ROOT / "dhfkit" / "templates" / "github" / "workflows" / "dhf.yml"
ADOPTING_DOC = REPO_ROOT / "docs" / "ci.md"


class TestDocumentedRecipeMatchesTemplate:
    """The docs are the only delivery path for the CI recipe, so pin them to it."""

    def test_adopting_doc_embeds_the_template_verbatim(self) -> None:
        recipe = WORKFLOW_TEMPLATE.read_text().rstrip("\n")
        doc = ADOPTING_DOC.read_text()
        assert recipe in doc, (
            "docs/ci.md no longer embeds the workflow template verbatim — "
            "adopters copy the recipe from there, so the two must not drift"
        )

    def test_setup_section_exists(self) -> None:
        assert "## Setting up CI" in ADOPTING_DOC.read_text()


_BUILD_NOISE = shutil.ignore_patterns(
    ".git", ".claude", ".venv", "build", "dist", "*.egg-info", "__pycache__", ".pytest_cache",
)


@pytest.fixture(scope="module")
def built_wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build a wheel the way release.yml does, from a pristine copy of the tree.

    Two details are load-bearing:

    * ``python -m build`` — `uv build` resolves a different setuptools, and
      applies ``exclude-package-data`` globs differently, so it does not
      reproduce what actually gets published.
    * A clean copy — a stale ``*.egg-info/SOURCES.txt`` in the working tree is
      reused by setuptools and masks exclusion changes entirely.

    Getting either wrong yields a test that passes while the bug ships.
    """
    try:
        import build  # noqa: F401
    except ImportError:
        pytest.skip("the 'build' package is required to inspect packaging")

    src = tmp_path_factory.mktemp("src") / "repo"
    shutil.copytree(REPO_ROOT, src, ignore=_BUILD_NOISE)
    out = tmp_path_factory.mktemp("dist")

    proc = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(out)],
        cwd=src, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        pytest.fail(f"wheel build failed:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
    wheels = list(out.glob("*.whl"))
    assert wheels, "build produced no wheel"
    return wheels[0]


class TestWheelContents:
    def test_both_packages_are_packaged(self, built_wheel: Path) -> None:
        with zipfile.ZipFile(built_wheel) as zf:
            names = zf.namelist()
        assert "medharness/__main__.py" in names and "dhfkit/store.py" in names

    def test_workflow_templates_are_not_packaged(self, built_wheel: Path) -> None:
        with zipfile.ZipFile(built_wheel) as zf:
            names = zf.namelist()
        bundled = [n for n in names if "templates/github/workflows/" in n]
        assert bundled == [], (
            f"the CI workflow is not part of the release payload, but the wheel "
            f"carries {bundled}"
        )

    def test_tests_are_not_packaged(self, built_wheel: Path) -> None:
        """The exclusion that does belong stays in force."""
        with zipfile.ZipFile(built_wheel) as zf:
            names = zf.namelist()
        assert not [n for n in names if n.startswith("dhfkit/tests/")]


def _recipe_commands() -> list[tuple[str, ...]]:
    """Every medharness/dhfkit invocation in the CI recipe, one per entry."""
    text = WORKFLOW_TEMPLATE.read_text()
    text = re.sub(r"\$\{\{[^}]*\}\}", "X", text)
    text = re.sub(r"\\\n\s*", " ", text)
    calls = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(-\s*)?(name:.*|run:\s*)", "", line).strip()
        if re.match(r"^(medharness|dhfkit)\s", line):
            calls.append(tuple(line.split()))
    return calls


RECIPE_CALLS = _recipe_commands()


class TestRecipeCommandsParse:
    """The recipe is copy-paste deployment, so its options must exist.

    `test_documented_commands_exist` strips every flag before checking, so it
    verifies the command path and nothing else. The recipe shipped
    `evidence bundle --dhf DHF` for months; `--dhf` is a group option there, not
    a command one, and the job died with exit 2 on the adopter's first merge.
    """

    def test_the_scan_found_commands(self) -> None:
        """The jobs' commands: `verify dhf`, `verify impact` and `verify tests --cr` on a PR, `build release` on tags."""
        found = {call[3:5] for call in RECIPE_CALLS}
        assert found == {("verify", "dhf"), ("verify", "impact"), ("verify", "tests"), ("build", "release")}, f"found {RECIPE_CALLS}"

    @pytest.mark.parametrize(
        "call", RECIPE_CALLS, ids=[" ".join(c[:3]) for c in RECIPE_CALLS]
    )
    def test_a_recipe_command_parses(self, call: tuple[str, ...]) -> None:
        result = subprocess.run(
            [sys.executable, "-m", call[0], *call[1:], "--help"],
            capture_output=True, text=True, cwd=REPO_ROOT,
        )
        output = result.stderr + result.stdout
        for fault in ("No such option", "No such command", "Got unexpected extra argument"):
            assert fault not in output, (
                f"the CI recipe runs `{' '.join(call)}`, which fails: {fault}"
            )


class TestTheWheelCarriesTheDefaults:
    """Every DHF reads its defaults from the installed package, so a template
    missing from the wheel is missing from every project. `docs/reviews/.gitkeep`
    once never reached the wheel — the build drops dotfiles."""

    def test_every_template_init_copies_is_packaged(self, built_wheel: Path) -> None:
        with zipfile.ZipFile(built_wheel) as zf:
            packaged = {n.split("dhfkit/templates/", 1)[1] for n in zf.namelist()
                        if "dhfkit/templates/" in n and not n.endswith("/")}
        source = {
            str(p.relative_to(_TEMPLATES_DIR))
            for p in _TEMPLATES_DIR.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
            # The CI recipe is published through the docs, not the package.
            and p.relative_to(_TEMPLATES_DIR).parts[:2] != ("github", "workflows")
        }
        assert source - packaged == set(), f"not in the wheel: {sorted(source - packaged)}"


class TestEveryPullRequestIsChecked:
    """`change-check` skips nothing: a branch with no CR still runs `verify impact`, without `--cr`."""

    @staticmethod
    def _steps() -> list[dict]:
        import yaml  # noqa: PLC0415

        job = yaml.safe_load(WORKFLOW_TEMPLATE.read_text())["jobs"]["change-check"]
        assert job["if"] == "github.event_name == 'pull_request'", "a job condition skips branches that name no CR"
        return job["steps"]

    def test_impact_runs_with_and_without_a_cr(self) -> None:
        impact = {s.get("if"): s["run"] for s in self._steps() if "verify impact" in s.get("run", "")}
        assert "--cr" in impact["steps.cr.outputs.id != ''"]
        assert "--cr" not in impact["steps.cr.outputs.id == ''"]

    def test_the_title_must_carry_the_cr(self) -> None:
        step = next(s for s in self._steps() if "pull_request.title" in str(s.get("env")))
        assert step["if"] == "steps.cr.outputs.id != ''" and "exit 1" in step["run"]

    @pytest.mark.parametrize("title, ok", [
        ("CR-12: Scale the dose", True), ("develop/CR-12", True),
        ("CR-123: another change", False), ("Scale the dose", False),
    ])
    def test_the_title_check_matches_the_whole_id(self, title: str, ok: bool) -> None:
        step = next(s for s in self._steps() if "pull_request.title" in str(s.get("env")))
        done = subprocess.run(["bash", "-c", step["run"]], env={"CR": "CR-12", "TITLE": title, "PATH": "/usr/bin:/bin"},
                              capture_output=True, text=True)
        assert (done.returncode == 0) is ok, done.stdout

    def test_tests_wait_for_a_cr(self) -> None:
        gated = [s for s in self._steps() if "verify tests" in s.get("run", "") or "test_command" in s.get("run", "")]
        assert gated and all(s.get("if", "").startswith("steps.cr.outputs.id != ''") for s in gated)


def test_the_release_evidence_is_named_after_the_release(tmp_path: Path) -> None:
    """`os-release` sets `VERSION` too, and the test summary took its name from there (#643)."""
    workflow = yaml.safe_load((REPO_ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    script = next(step["run"] for job in workflow["jobs"].values() for step in job["steps"]
                  if step.get("name") == "Record the tested configuration")
    (tmp_path / "os-release").write_text('PRETTY_NAME="Some Linux 9"\nVERSION="9 (Nine)"\n', encoding="utf-8")
    (tmp_path / "test-results").mkdir()
    for name in ("junit.xml", "pytest-output.txt"):
        (tmp_path / "test-results" / name).write_text("1 passed\n", encoding="utf-8")
    stubs = "uv() { echo stub; }\ngit() { echo stub; }\n"
    subprocess.run(["bash", "-ec", stubs + script.replace("/etc/os-release", "./os-release")], cwd=tmp_path, check=True,
                   env={**os.environ, "GITHUB_REF_NAME": "v1.2.3"})
    assert sorted(p.name for p in (tmp_path / "evidence").iterdir()) == [
        "medharness-1.2.3-junit.xml", "medharness-1.2.3-test-summary.txt", "medharness-1.2.3-tested-with.txt"]
    summary = (tmp_path / "evidence" / "medharness-1.2.3-test-summary.txt").read_text(encoding="utf-8")
    assert summary.startswith("medharness 1.2.3\n") and "(Some Linux 9)" in summary
