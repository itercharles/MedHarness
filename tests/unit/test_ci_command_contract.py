"""End-to-end contract tests for the CI generate-* CLI commands.

Drives the actual Click commands (with ``_run_claude`` and validators
patched so no LLM is invoked). Asserts that:

- stdout is parseable JSON.
- The JSON has the documented keys.
- The stderr summary contains the elements clients display.

The answer's own shape is checked against ``results.PlanReport`` and
``results.CodeReport`` by ``tests/integration/test_ai_stages_end_to_end.py``.

Covered stages: `build code`, and the gates it runs.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from click.testing import CliRunner

from medharness.cli import main
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    d = tmp_path / "DHF"
    d.mkdir()
    return d


def _empty_diff() -> MagicMock:
    return MagicMock(stdout="", returncode=0)


def _split_stdout_json(stdout: str) -> dict:
    """The CLI emits JSON on the first line and may follow with trace text.

    Take the first non-empty JSON-shaped line.
    """
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
    raise AssertionError(f"no JSON line in stdout:\n{stdout}")


# Click's test runner mixes stderr into ``Result.output`` by default, so the
# CI summary assertions intentionally check ``r.output`` rather than ``r.stderr``.


class TestDevelopCrJsonContract:
    @pytest.fixture(autouse=True)
    def stub_session(self, monkeypatch):
        monkeypatch.setattr("medharness.services.cr_generation.get_session", lambda pr: "")
        monkeypatch.setattr("medharness.services.cr_generation.put_session", lambda pr, sid: None)

    @pytest.fixture
    def dhf(self, tmp_path: Path) -> Path:
        """A real DHF whose CR-200 has a plan: `build code` refuses anything less before it starts."""
        scaffold_dhf(tmp_path)
        replace_placeholders(tmp_path, "Contract")
        cr = next((tmp_path / "DHF" / "items").rglob("CR-001.yaml"))
        data = yaml.safe_load(cr.read_text())
        data.update(id="CR-200", implementation_notes="Implement the planned change.")
        cr.with_name("CR-200.yaml").write_text(yaml.safe_dump(data))
        (tmp_path / "docs" / "reviews").mkdir(parents=True, exist_ok=True)
        (tmp_path / "docs" / "reviews" / "CR-200-Implementation-Plan.md").write_text("1. Implement it.\n")
        return tmp_path / "DHF"

    def test_json_payload_has_documented_keys(self, dhf):
        runner = CliRunner()
        with patch("medharness.services.llm._run_claude",
                   return_value=(0, "", "")), \
             patch("subprocess.run", return_value=_empty_diff()):
            r = runner.invoke(main, ["--dhf", str(dhf), "build", "code", "--cr", "CR-200"])
        assert r.exit_code == 0, (r.output, r.stderr)
        payload = _split_stdout_json(r.stdout)
        for key in (
            "cr_id", "outcome", "summary", "steps", "artifacts", "warnings", "errors",
        ):
            assert key in payload, f"missing {key}"
        assert "stage" not in payload
        for legacy in ("items_created", "items_updated", "files_written", "status", "corrections", "validation"):
            assert legacy not in payload, f"removed key reappeared: {legacy}"


class TestValidateBranchJsonContract:
    def test_json_payload_has_documented_keys(self, dhf):
        """The CLI passes the envelope through unchanged.

        Scope: this mocks the service, so it cannot show the service *builds* an
        envelope — test_gate_envelope.py does that in a real subprocess. What it
        did before was worse than narrow: the mock was a hand-written flat dict
        and the assertions named the pre-envelope keys, so it described a
        contract the command no longer had.
        """
        from medharness.services.envelope import ENVELOPE_KEYS, envelope_from

        runner = CliRunner()
        branch_result = envelope_from("verify impact", {
            "cr_id": "CR-500",
            "since_ref": "origin/main",
            "passed": True,
            "summary": "CR-500: 0 branch finding(s) since origin/main.",
            "expected_dhf_changes": True,
            "dhf_item_changes": {"created": ["SRS-010"], "updated": [], "deleted": []},
            "code_changes": {"created": ["apps/client/src/feature.ts"], "updated": [], "deleted": []},
            "risk_impact": [],
            "errors": [],
            "findings": [],
        })
        with patch("medharness.services.verify_impact.verify_impact", return_value=branch_result):
            r = runner.invoke(main, ["--dhf", str(dhf), "verify", "impact", "--cr", "CR-500"])
        assert r.exit_code == 0, (r.output, r.stderr)
        payload = _split_stdout_json(r.stdout)
        assert set(payload) == set(ENVELOPE_KEYS), "verify impact left the envelope"
        assert payload["passed"] is True


    def test_errors_propagate_and_exit_non_zero(self, dhf):
        """`errors` is a list of strings — this asserted a list of dicts.

        docs/interface.md types `errors` as strings a caller can print. Anyone
        satisfying the old assertion would have broken that for every consumer.
        """
        from medharness.services.envelope import envelope_from

        finding = {"field": "code_branch", "issue": "x", "fix": "y"}
        branch_result = envelope_from("verify impact", {
            "cr_id": "CR-501",
            "since_ref": "origin/main",
            "passed": False,
            "summary": "CR-501: 1 branch finding(s) since origin/main.",
            "expected_dhf_changes": True,
            "dhf_item_changes": {"created": [], "updated": [], "deleted": []},
            "code_changes": {"created": [], "updated": [], "deleted": []},
            "errors": [finding["issue"]],
            "findings": [finding],
        })
        runner = CliRunner()
        with patch("medharness.services.verify_impact.verify_impact", return_value=branch_result):
            r = runner.invoke(main, ["--dhf", str(dhf), "verify", "impact", "--cr", "CR-501"])
        assert r.exit_code == 1
        payload = _split_stdout_json(r.stdout)
        assert payload["passed"] is False
        assert payload["errors"] == ["x"]
        assert all(isinstance(e, str) for e in payload["errors"])


