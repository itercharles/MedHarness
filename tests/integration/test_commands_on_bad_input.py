"""Every command answers bad input with an exit code and a reason, never a traceback.

These run the real CLI against a scaffolded project. They are the tests that
matter most: a defect in any helper shows up here, as a wrong exit code, a
missing reason, or a file changed when it should not have been. Two were found
by writing them — `--data '[1]'` crashed `item create` and `item update`, and
`build release --release ''` was accepted.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.validation.project import keep_the_starter_text, verify_the_starter
from medharness.results import GateResult, InitReport, ReleaseReport
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def project(tmp_path: Path) -> Path:
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Edge")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


def _run(project: Path, *args: str):
    result = CliRunner().invoke(main, ["--dhf", str(project / "DHF"), *args])
    assert "Traceback" not in (result.stderr or "") + result.output, result.stderr
    return result


def _envelope(result) -> dict:
    lines = result.stdout.strip().splitlines()
    assert len(lines) == 1, f"expected one JSON line, got {result.stdout!r}"
    GateResult.model_validate_json(lines[0])      # what interface.md declares
    return json.loads(lines[0])


class TestItemCommands:
    @pytest.mark.parametrize("args,reason", [
        (["get", "NOPE-1"], "not found"),
        (["update", "NOPE-1", "--data", "{}"], "not found"),
        pytest.param(["transitions", "NOPE-1"], "not found",
                     marks=[pytest.mark.dhf_links("SRS-060"), pytest.mark.dhf_testing("T4")]),
        pytest.param(["create", "--type", "ZZZ", "--data", "{}"], "Unknown doc type",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T4")]),
        pytest.param(["create", "--type", "SRS", "--data", "not json"], "not valid JSON",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T5")]),
        pytest.param(["create", "--type", "SRS", "--data", "[1]"], "must be a JSON object",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T5")]),
        pytest.param(["create", "--type", "SRS", "--data", "null"], "must be a JSON object",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T5")]),
        pytest.param(["update", "SRS-001", "--data", '"text"'], "must be a JSON object",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T5")]),
        pytest.param(["update", "SRS-001", "--data", '{"nope": 1}'], "Unknown field",
                     marks=[pytest.mark.dhf_links("SRS-055"), pytest.mark.dhf_testing("T1")]),
        pytest.param(["transition", "CR-001", "completed"], "not allowed",
                     marks=[pytest.mark.dhf_links("SRS-060"), pytest.mark.dhf_testing("T1")]),
    ])
    def test_a_bad_request_exits_1_with_the_reason_and_no_stdout(
        self, project: Path, args: list[str], reason: str,
    ) -> None:
        result = _run(project, "item", *args)
        assert result.exit_code == 1
        assert result.stdout == ""
        assert reason in result.stderr

    @pytest.mark.dhf_links("SRS-055")
    @pytest.mark.dhf_testing("T1")
    def test_a_refused_update_leaves_the_file_as_it_was(self, project: Path) -> None:
        path = next((project / "DHF" / "items").rglob("SRS-001.yaml"))
        before = path.read_bytes()
        assert _run(project, "item", "update", "SRS-001", "--data", '{"nope": 1}').exit_code == 1
        assert path.read_bytes() == before

    @pytest.mark.dhf_links("SRS-055")
    @pytest.mark.dhf_testing("T2")
    def test_a_refused_create_writes_no_file(self, project: Path) -> None:
        before = sorted((project / "DHF" / "items").rglob("*.yaml"))
        assert _run(project, "item", "create", "--type", "SRS", "--data", '{"bogus": 1}').exit_code == 1
        assert sorted((project / "DHF" / "items").rglob("*.yaml")) == before

    def test_listing_an_unknown_type_is_refused_with_the_valid_codes(self, project: Path) -> None:
        result = _run(project, "item", "list", "--type", "ZZZ")
        assert result.exit_code == 1 and result.stdout == ""
        assert "Unknown doc type 'ZZZ'. Valid codes: " in result.stderr and "SRS" in result.stderr


class TestVerifyOnABrokenDhf:
    def test_a_dangling_link_fails_and_names_it(self, project: Path) -> None:
        path = next((project / "DHF" / "items").rglob("SRS-001.yaml"))
        data = yaml.safe_load(path.read_text())
        data["derives_from"] = ["SYS-404"]
        path.write_text(yaml.safe_dump(data))
        result = _run(project, "verify", "dhf")
        envelope = _envelope(result)
        assert result.exit_code == 1 and envelope["passed"] is False
        assert any("SYS-404" in e for e in envelope["errors"])

    def test_a_file_that_is_not_yaml_is_named(self, project: Path) -> None:
        path = next((project / "DHF" / "items").rglob("SRS-001.yaml"))
        path.write_text("id: SRS-001\n: [broken\n")
        result = _run(project, "verify", "dhf")
        assert result.exit_code == 1
        assert any("SRS-001.yaml" in e for e in _envelope(result)["errors"])

    def test_a_lifecycle_with_no_initial_state_is_a_config_error(self, project: Path) -> None:
        from dhfkit.paths import DEFAULT_CONFIG_DIR

        sys_type = yaml.safe_load((DEFAULT_CONFIG_DIR / "doc_types" / "sys.yaml").read_text())
        sys_type["lifecycle"] = {"transitions": [{"from_states": ["draft"], "to_state": "approved"}]}
        (project / "DHF" / "config" / "doc_types").mkdir(exist_ok=True)
        (project / "DHF" / "config" / "doc_types" / "sys.yaml").write_text(yaml.safe_dump(sys_type))

        for command in (["verify", "dhf"], ["item", "update", "SYS-001", "--data", '{"content": "edited"}']):
            result = _run(project, *command)
            assert result.exit_code == 1 and result.stdout == "", command
            assert "the SYS lifecycle has no initial state" in result.stderr, result.stderr
        assert "status: null" not in next((project / "DHF" / "items").rglob("SYS-001.yaml")).read_text()

    def test_item_types_listed_in_global_yaml_are_a_config_error_not_a_crash(self, project: Path) -> None:
        global_yaml = project / "DHF" / "config" / "global.yaml"
        global_yaml.write_text(global_yaml.read_text() + "doc_types: []\n")

        result = _run(project, "verify", "dhf")

        assert result.exit_code == 1 and result.stdout == ""
        assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)
        assert "could not be read" in result.stderr and "`doc_types` is not read from global.yaml" in result.stderr
        assert "Traceback" not in result.stderr

    def test_a_missing_dhf_is_reported_not_crashed_on(self, tmp_path: Path) -> None:
        result = CliRunner().invoke(main, ["--dhf", str(tmp_path / "nowhere"), "verify", "dhf"])
        assert result.exit_code == 1 and result.stdout == ""
        assert "could not be read" in result.stderr

    @pytest.mark.parametrize("stage", ["plan", "code"])
    def test_a_stage_on_a_missing_dhf_stops_before_any_model_runs(self, tmp_path: Path, stage: str) -> None:
        from unittest.mock import patch

        with patch(f"medharness.services.cr_generation.generate_{'dhf' if stage == 'plan' else 'code'}") as run:
            result = CliRunner().invoke(main, ["--dhf", str(tmp_path / "nowhere"), "build", stage, "--cr", "CR-001"])
        assert result.exit_code == 1 and result.stdout == ""
        assert "The DHF could not be read" in result.stderr
        run.assert_not_called()

    def test_the_verdict_always_agrees_with_the_exit_code(self, project: Path) -> None:
        for flags in ([], ["--strict"]):
            result = _run(project, "verify", "dhf", *flags)
            assert _envelope(result)["passed"] == (result.exit_code == 0)


class TestVerifyArguments:
    def test_a_junit_path_that_does_not_exist_is_a_usage_error(self, project: Path) -> None:
        result = _run(project, "verify", "tests", "--junit", str(project / "no-such"))
        assert result.exit_code == 2 and result.stdout == ""

    @pytest.mark.parametrize("command", [["verify", "tests"], ["build", "release", "--release", "1.0.0", "--out-dir"]])
    def test_a_junit_file_that_is_not_xml_is_a_usage_error_naming_it(self, project: Path, command: list[str]) -> None:
        results = project / "test-results"
        results.mkdir()
        (results / "junit.xml").write_text("<testsuite><testcase")
        out = [str(project / "r")] if command[0] == "build" else []
        result = _run(project, *command, *out, "--junit", str(results))
        assert result.exit_code == 2 and result.stdout == ""
        assert "junit.xml is not XML" in result.stderr
        assert not (project / "r").exists()

    @pytest.mark.parametrize("strict", [[], ["--strict"]])
    def test_verify_tests_with_no_junit_always_says_why_it_failed(self, project: Path, strict: list[str]) -> None:
        """`--strict` with every requirement declaring a method failed with `errors: []`."""
        for path in (project / "DHF" / "items").rglob("*.yaml"):
            data = yaml.safe_load(path.read_text())
            if data.get("id", "").split("-")[0] in {"CRS", "SYS", "SRS"}:
                data["verification_method"] = ["Inspection"]
                path.write_text(yaml.safe_dump(data))

        result = _run(project, "verify", "tests", *strict)

        envelope = _envelope(result)
        assert result.exit_code == 1 and envelope["passed"] is False
        assert any("pass --junit" in e for e in envelope["errors"]), envelope["errors"]

    def test_an_unknown_option_is_a_usage_error(self, project: Path) -> None:
        assert _run(project, "verify", "dhf", "--nope").exit_code == 2

    def test_a_missing_required_option_is_a_usage_error(self, project: Path) -> None:
        assert _run(project, "build", "plan").exit_code == 2

    def test_tests_for_an_unknown_cr_fail_with_json(self, project: Path) -> None:
        result = _run(project, "verify", "tests", "--cr", "CR-999")
        assert result.exit_code == 1 and _envelope(result)["errors"]

    @pytest.mark.dhf_links("SRS-033")
    @pytest.mark.dhf_testing("T2")
    def test_impact_against_a_ref_that_does_not_exist_fails_with_json(self, project: Path) -> None:
        result = _run(project, "verify", "impact", "--cr", "CR-001", "--since-ref", "no-such-ref")
        assert result.exit_code == 1
        assert any("no-such-ref" in e for e in _envelope(result)["errors"])


class TestBuildArguments:
    @pytest.mark.parametrize("version", ["", " ", "../evil", "1.0/../../x", "a b"])
    def test_a_release_version_that_cannot_name_a_file_is_refused(
        self, project: Path, version: str,
    ) -> None:
        result = _run(project, "build", "release", "--release", version, "--out-dir", str(project / "r"),
                      "--junit", str(project / "DHF"))
        assert result.exit_code == 2
        assert not (project / "r").exists() and not (project.parent / "evil").exists()

    def test_the_version_of_a_release_is_named_release_not_version(self, project: Path) -> None:
        result = _run(project, "build", "release", "--version", "1.0.0", "--out-dir", str(project / "r"),
                      "--junit", str(project / "DHF"))
        assert result.exit_code == 2 and "No such option" in result.stderr and "--version" in result.stderr
        assert not (project / "r").exists()

    def test_a_release_without_write_leaves_the_dhf_alone(self, project: Path) -> None:
        keep_the_starter_text(project / "DHF")
        junit = verify_the_starter(project / "DHF", project / "tr")
        before = {p: p.read_bytes() for p in (project / "DHF").rglob("*.yaml")}
        result = _run(project, "build", "release", "--release", "1.0.0", "--out-dir", str(project / "r"),
                      "--junit", str(junit))
        assert result.exit_code == 0 and ReleaseReport.model_validate_json(result.stdout).rel_id is None
        assert {p: p.read_bytes() for p in (project / "DHF").rglob("*.yaml")} == before

    def test_a_manifest_that_does_not_exist_is_a_usage_error(self, project: Path) -> None:
        result = _run(project, "build", "soup", "--dependency-file", str(project / "no-such.txt"))
        assert result.exit_code == 2

    @pytest.mark.parametrize("stage", ["plan", "code"])
    @pytest.mark.parametrize("extra", [[], ["--prompt"]])
    def test_an_unknown_cr_is_refused_before_any_model_runs(
        self, project: Path, stage: str, extra: list[str],
    ) -> None:
        result = _run(project, "build", stage, "--cr", "CR-999", *extra)
        assert result.exit_code == 1 and "not found" in result.stderr

    def test_code_without_a_plan_is_refused_before_any_model_runs(self, project: Path) -> None:
        result = _run(project, "build", "code", "--cr", "CR-001")
        assert result.exit_code == 1 and "CR-001-Implementation-Plan.md is missing or empty" in result.stderr


class TestInit:
    def test_init_refuses_an_existing_dhf_and_changes_nothing(
        self, project: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def snapshot() -> dict:
            return {p: p.read_bytes() for p in project.rglob("*") if p.is_file() and ".git" not in p.parts}

        before = snapshot()
        monkeypatch.chdir(project)
        result = CliRunner().invoke(main, ["init"])
        assert result.exit_code == 1 and "already exists" in result.stderr
        assert snapshot() == before


class TestReportsMatchTheirDeclaredShape:
    def test_init(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)
        result = CliRunner().invoke(main, ["init"])
        assert result.exit_code == 0
        report = InitReport.model_validate_json(result.stdout)
        assert report.passed is True and report.summary.strip()
        assert "DHF/config/global.yaml" in report.created and "AGENTS.md" in report.created
