"""Tests for soup_gate()."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from click.testing import CliRunner

from medharness.cli import main
from medharness.services.verify_soup import soup_gate
from dhfkit.tests.fixtures import bare_dhf


def _make_dhf(tmp_path: Path) -> Path:
    dhf = tmp_path / "DHF"
    bare_dhf(dhf)
    return dhf


def _write_soup(dhf: Path, soup_id: str, name: str, version: str, ecosystem: str | None = None,
                accepted_vulns: list | None = None) -> None:
    soup_dir = dhf / "items" / "09_soup"
    soup_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"id: {soup_id}", f"title: {name}", f"name: {name}", f"version: '{version}'"]
    if ecosystem:
        lines.append(f"ecosystem: {ecosystem}")
    if accepted_vulns is not None:
        lines.append("accepted_vulns:")
        for entry in accepted_vulns:
            if isinstance(entry, dict):
                first = True
                for key, value in entry.items():
                    prefix = "  - " if first else "    "
                    lines.append(f'{prefix}{key}: "{value}"')
                    first = False
            else:
                lines.append(f"  - {entry}")
    (soup_dir / f"{soup_id}.yaml").write_text("\n".join(lines) + "\n")


def _osv(mock_open, response: dict) -> None:
    """Wire a mocked urlopen to return *response* as the osv.dev body."""
    mock_open.return_value.__enter__ = lambda s: s
    mock_open.return_value.__exit__ = MagicMock(return_value=False)
    mock_open.return_value.read.return_value = json.dumps(response).encode()


def _answer(response: dict) -> MagicMock:
    resp = MagicMock()
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    resp.read.return_value = json.dumps(response).encode()
    return resp


# osv.dev's querybatch returns only id + modified — summary and severity come
# from the per-vulnerability endpoint, so batch fixtures must not invent them.
_VULN = {"id": "GHSA-x84v-xcm2-53pg", "modified": "2024-01-01T00:00:00Z"}


# ---------------------------------------------------------------------------
# Service-level tests (osv.dev mocked)
# ---------------------------------------------------------------------------

def _down(queries):
    raise OSError("timeout")


def _no_detail(vuln_id):
    raise AssertionError(f"looked up {vuln_id} with no budget or no need")


class TestSoupVulnGate:
    @pytest.mark.dhf_links("SRS-054")
    @pytest.mark.dhf_testing("T2")
    def test_no_soup_items_passes(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        result = soup_gate(dhf, query=_down)
        assert result["passed"] is True
        assert result["details"]["soup_count"] == 0
        assert result["details"]["checked_count"] == 0

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T4")
    def test_soup_without_ecosystem_skipped(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.25.0")  # no ecosystem
        result = soup_gate(dhf, query=_down)
        assert result["passed"] is True
        assert result["details"]["checked_count"] == 0
        assert any("ecosystem" in s["reason"] for s in result["details"]["skipped"])
        assert any(w.startswith("SOUP-001: was not checked: no ecosystem recorded, so osv.dev was not asked")
                   for w in result["warnings"]), result["warnings"]

    @pytest.mark.dhf_links("SRS-054")
    @pytest.mark.dhf_testing("T1")
    def test_clean_soup_passes(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        result = soup_gate(dhf, query=lambda q: [{"vulns": []}])
        assert result["passed"] is True
        assert result["details"]["checked_count"] == 1
        assert result["details"]["vulnerable"] == []

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T1")
    def test_vulnerable_soup_fails(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        result = soup_gate(dhf, query=lambda q: [{"vulns": [_VULN]}], lookup=lambda v: {})
        assert result["passed"] is False
        assert len(result["details"]["vulnerable"]) == 1
        assert result["details"]["vulnerable"][0]["soup_id"] == "SOUP-001"
        assert result["details"]["vulnerable"][0]["vulns"][0]["id"] == "GHSA-x84v-xcm2-53pg"

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T1")
    def test_network_error_fails(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        result = soup_gate(dhf, query=_down)
        assert result["passed"] is False
        assert any("unreachable" in e for e in result["errors"])

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T2")
    def test_network_error_tolerated_in_warn_mode(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        result = soup_gate(dhf, on_unreachable="warn", query=_down)
        assert result["passed"] is True
        assert any("unreachable" in w for w in result["warnings"])
        assert "offline process" in result["summary"]

    @pytest.mark.dhf_links("SRS-054")
    @pytest.mark.dhf_testing("T3")
    def test_multiple_items_batched(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        _write_soup(dhf, "SOUP-002", "flask", "2.0.0", ecosystem="PyPI")
        batches = []
        result = soup_gate(dhf, query=lambda q: batches.append(q) or [{"vulns": []}] * len(q))
        assert result["passed"] is True
        assert result["details"]["checked_count"] == 2
        assert len(batches) == 1, "every checkable item goes in one querybatch"
        assert sorted(x["package"]["name"] for x in batches[0]) == ["flask", "requests"]

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T4")
    def test_soup_without_name_skipped(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        soup_dir = dhf / "items" / "09_soup"
        soup_dir.mkdir(parents=True, exist_ok=True)
        (soup_dir / "SOUP-001.yaml").write_text(
            "id: SOUP-001\ntitle: Unnamed\nversion: '1.0'\necosystem: PyPI\n"
        )
        result = soup_gate(dhf, query=_down)
        assert result["details"]["checked_count"] == 0
        assert any("name" in s["reason"] for s in result["details"]["skipped"])


# ---------------------------------------------------------------------------
# Vulnerability detail enrichment
#
# osv.dev's querybatch returns only {id, modified}; summary and severity have to
# come from the per-vulnerability endpoint. These tests pin that behaviour so the
# gate never reports a bare ID with no way to act on it.
# ---------------------------------------------------------------------------

class TestVulnDetail:
    def test_summary_fetched_from_detail_endpoint(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        detail = {"summary": "CRLF injection in requests",
                  "database_specific": {"severity": "HIGH"}}
        result = soup_gate(dhf, query=lambda q: [{"vulns": [_VULN]}], lookup=lambda v: detail)
        vuln = result["details"]["vulnerable"][0]["vulns"][0]
        assert vuln["summary"] == "CRLF injection in requests"
        assert vuln["severity"] == "HIGH"

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T5")
    def test_url_present_when_detail_lookup_fails(self, tmp_path: Path) -> None:
        """A failed enrichment must still leave the finding actionable."""
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        result = soup_gate(dhf, query=lambda q: [{"vulns": [_VULN]}], lookup=lambda v: {})
        vuln = result["details"]["vulnerable"][0]["vulns"][0]
        assert result["passed"] is False
        assert vuln["summary"] == ""
        assert vuln["url"] == "https://osv.dev/vulnerability/GHSA-x84v-xcm2-53pg"

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T5")
    def test_cli_falls_back_to_url_when_summary_empty(self, tmp_path: Path) -> None:
        import urllib.error
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        batch = {"results": [{"vulns": [_VULN]}]}
        calls = {"n": 0}

        def _responses(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] > 1:
                raise urllib.error.URLError("detail endpoint down")
            resp = MagicMock()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            resp.read.return_value = json.dumps(batch).encode()
            return resp

        with patch("urllib.request.urlopen", side_effect=_responses):
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code != 0
        assert "https://osv.dev/vulnerability/GHSA-x84v-xcm2-53pg" in r.output
        assert "— \n" not in r.output  # no dangling separator

    def test_detail_lookups_are_budgeted(self, tmp_path: Path) -> None:
        """A large finding set must not fan out into unbounded requests."""
        from medharness.services.verify_soup import _VULN_DETAIL_BUDGET

        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        many = [{"id": f"GHSA-{i:04d}", "modified": "2024-01-01T00:00:00Z"}
                for i in range(_VULN_DETAIL_BUDGET + 10)]
        looked_up = []
        result = soup_gate(dhf, query=lambda q: [{"vulns": many}],
                           lookup=lambda v: looked_up.append(v) or {"summary": "x"})
        assert len(result["details"]["vulnerable"][0]["vulns"]) == _VULN_DETAIL_BUDGET + 10
        assert len(looked_up) == _VULN_DETAIL_BUDGET

    def test_budget_resets_between_calls(self, tmp_path: Path) -> None:
        """Budget is per-invocation, not process-global."""
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")

        def _run() -> str:
            result = soup_gate(dhf, query=lambda q: [{"vulns": [_VULN]}],
                               lookup=lambda v: {"summary": "enriched"})
            return result["details"]["vulnerable"][0]["vulns"][0]["summary"]

        assert _run() == "enriched"
        assert _run() == "enriched"  # second call still has budget


class TestTheOsvCalls:
    """The two functions the gate is given by default, against a mocked urlopen."""

    def test_querybatch_posts_the_queries_and_returns_the_results(self) -> None:
        from medharness.services.verify_soup import osv_querybatch

        with patch("urllib.request.urlopen") as mock_open:
            _osv(mock_open, {"results": [{"vulns": [_VULN]}]})
            assert osv_querybatch([{"version": "1"}]) == [{"vulns": [_VULN]}]
        req = mock_open.call_args.args[0]
        assert req.full_url == "https://api.osv.dev/v1/querybatch"
        assert json.loads(req.data) == {"queries": [{"version": "1"}]}

    def test_an_unreachable_osv_raises_oserror(self) -> None:
        import urllib.error

        from medharness.services.verify_soup import osv_querybatch

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")), \
                pytest.raises(OSError):
            osv_querybatch([{"version": "1"}])

    def test_a_failed_detail_lookup_is_an_empty_record(self) -> None:
        import urllib.error

        from medharness.services.verify_soup import osv_vuln

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            assert osv_vuln("GHSA-1") == {}


# ---------------------------------------------------------------------------
# Documented vulnerability acceptance (IEC 62304 §8.1.2)
# ---------------------------------------------------------------------------

def _found(*vulns):
    return lambda queries: [{"vulns": list(vulns)}]


class TestAcceptedVulns:
    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T2")
    def test_documented_acceptance_does_not_block(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=[{"id": "GHSA-x84v-xcm2-53pg",
                             "rationale": "Affected API not reachable from our code paths."}],
        )
        result = soup_gate(dhf, query=_found(_VULN), lookup=_no_detail)
        assert result["passed"] is True
        assert result["details"]["vulnerable"] == []
        assert len(result["details"]["accepted"]) == 1
        assert result["details"]["accepted"][0]["vuln_id"] == "GHSA-x84v-xcm2-53pg"
        assert "not reachable" in result["details"]["accepted"][0]["rationale"]

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T3")
    def test_unlisted_vuln_still_blocks(self, tmp_path: Path) -> None:
        """Acceptance is per-ID, so a newly published CVE is not absorbed."""
        dhf = _make_dhf(tmp_path)
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=[{"id": "GHSA-old-known-issue", "rationale": "Assessed in CR-004."}],
        )
        result = soup_gate(dhf, query=_found(_VULN), lookup=lambda v: {})
        assert result["passed"] is False
        assert result["details"]["vulnerable"][0]["vulns"][0]["id"] == "GHSA-x84v-xcm2-53pg"
        assert result["details"]["accepted"] == []

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T4")
    def test_acceptance_without_rationale_still_blocks(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=[{"id": "GHSA-x84v-xcm2-53pg"}],
        )
        result = soup_gate(dhf, query=_found(_VULN), lookup=lambda v: {})
        assert result["passed"] is False
        assert any("rationale" in p for p in result["details"]["acceptance_problems"])

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T4")
    def test_bare_string_entry_still_blocks(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=["GHSA-x84v-xcm2-53pg"],
        )
        result = soup_gate(dhf, query=_found(_VULN), lookup=lambda v: {})
        assert result["passed"] is False
        assert any("mapping" in p for p in result["details"]["acceptance_problems"])

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T3")
    def test_partial_acceptance_blocks_on_remainder(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        other = {"id": "GHSA-second-vuln", "modified": "2024-01-01T00:00:00Z"}
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=[{"id": "GHSA-x84v-xcm2-53pg", "rationale": "Assessed, not exploitable."}],
        )
        result = soup_gate(dhf, query=_found(_VULN, other), lookup=lambda v: {})
        assert result["passed"] is False
        assert len(result["details"]["accepted"]) == 1
        assert [v["id"] for v in result["details"]["vulnerable"][0]["vulns"]] == ["GHSA-second-vuln"]


# ---------------------------------------------------------------------------
# CLI integration tests
# ---------------------------------------------------------------------------

class TestVerifySoupCLI:
    @pytest.mark.dhf_links("SRS-054")
    @pytest.mark.dhf_testing("T2")
    def test_verify_soup_no_items_exits_zero(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code == 0, r.output
        payload = json.loads(r.stdout.splitlines()[0])
        assert payload["passed"] is True
        assert any("nothing was scanned" in w for w in payload["warnings"])
        assert "nothing was scanned" in r.stderr

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T1")
    def test_verify_soup_vulnerable_exits_nonzero(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        osv_response = {
            "results": [{
                "vulns": [{"id": "GHSA-test", "summary": "test vuln"}]
            }]
        }
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.return_value.__enter__ = lambda s: s
            mock_open.return_value.__exit__ = MagicMock(return_value=False)
            mock_open.return_value.read.return_value = json.dumps(osv_response).encode()
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code != 0
        payload = json.loads(r.output.splitlines()[0])
        assert payload["passed"] is False
        assert "FAIL [soup-vuln]" in r.output

    def test_a_dropped_detail_lookup_still_reports_the_vulnerability(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        batch = MagicMock()
        batch.__enter__ = lambda s: s
        batch.__exit__ = MagicMock(return_value=False)
        batch.read.return_value = json.dumps({"results": [{"vulns": [_VULN]}]}).encode()
        with patch("urllib.request.urlopen", side_effect=[batch, ConnectionResetError("reset by peer")]):
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code == 1, r.output
        payload = json.loads(r.stdout.splitlines()[0])
        assert payload["errors"] == [f"SOUP-001: requests@2.6.0 has {_VULN['id']} — "
                                     f"https://osv.dev/vulnerability/{_VULN['id']}"]

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T6")
    def test_a_vulnerability_on_a_later_page_fails(self, tmp_path: Path) -> None:
        import urllib.error

        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        _write_soup(dhf, "SOUP-002", "flask", "2.0.0", ecosystem="PyPI")
        asked = []

        def _osv_pages(req, timeout=None):
            if not hasattr(req, "data"):
                raise urllib.error.URLError("no detail lookups here")
            queries = json.loads(req.data)["queries"]
            asked.append(queries)
            if any("page_token" in q for q in queries):
                results = [{"vulns": [_VULN]}]
            else:
                results = [{"next_page_token": "page-2"}, {"vulns": []}]
            return _answer({"results": results})

        with patch("urllib.request.urlopen", side_effect=_osv_pages):
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code == 1, r.output
        payload = json.loads(r.stdout.splitlines()[0])
        assert payload["passed"] is False
        assert payload["errors"] == [f"SOUP-001: requests@2.6.0 has {_VULN['id']} — "
                                     f"https://osv.dev/vulnerability/{_VULN['id']}"]
        assert asked[1] == [{"package": {"name": "requests", "ecosystem": "PyPI"},
                             "version": "2.6.0", "page_token": "page-2"}]

    @pytest.mark.dhf_links("SRS-054")
    @pytest.mark.dhf_testing("T3")
    def test_more_than_a_thousand_packages_go_in_batches_of_a_thousand(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        for i in range(1001):
            _write_soup(dhf, f"SOUP-{i + 1:04d}", f"pkg{i}", "1.0.0", ecosystem="PyPI")
        sizes = []

        def _osv_batch(req, timeout=None):
            queries = json.loads(req.data)["queries"]
            sizes.append(len(queries))
            return _answer({"results": [{} for _ in queries]})

        with patch("urllib.request.urlopen", side_effect=_osv_batch):
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code == 0, r.output
        payload = json.loads(r.stdout.splitlines()[0])
        assert payload["summary"].startswith("1001 SOUP item(s), 1001 checked.")
        assert sizes == [1000, 1]

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T1", "T2")
    def test_a_rate_limit_is_an_outage_not_a_refusal(self, tmp_path: Path) -> None:
        import urllib.error

        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        _write_soup(dhf, "SOUP-002", "urllib3", "2.0.0", ecosystem="PyPI")
        limited = urllib.error.HTTPError("https://api.osv.dev/v1/querybatch", 429, "Too Many Requests", {}, None)
        with patch("urllib.request.urlopen", side_effect=limited) as opened:
            failed = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
            asked = opened.call_count
            tolerated = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup", "--on-unreachable", "warn"])
        assert failed.exit_code == 1, failed.output
        assert asked == 1, "a rate limit was retried one item at a time"
        errors = json.loads(failed.stdout.splitlines()[0])["errors"]
        assert errors[0].startswith("osv: osv.dev unreachable: ") and not any("refused" in e for e in errors)
        assert tolerated.exit_code == 0, tolerated.output

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T1", "T2")
    def test_an_unreadable_answer_from_osv_is_an_outage(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.return_value.__enter__ = lambda s: s
            mock_open.return_value.__exit__ = MagicMock(return_value=False)
            mock_open.return_value.read.return_value = b"<html>proxy login</html>"
            failed = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
            tolerated = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup", "--on-unreachable", "warn"])
        assert failed.exit_code == 1, failed.output
        assert json.loads(failed.stdout.splitlines()[0])["errors"][0].startswith("osv: osv.dev unreachable: ")
        assert tolerated.exit_code == 0, tolerated.output

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T1", "T2")
    def test_an_answer_missing_results_is_an_outage_not_clean(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI")
        _write_soup(dhf, "SOUP-002", "flask", "2.0.0", ecosystem="PyPI")
        short = {"results": [{"vulns": []}]}
        with patch("urllib.request.urlopen", side_effect=lambda *a, **k: _answer(short)):
            failed = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
            tolerated = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup", "--on-unreachable", "warn"])
        assert failed.exit_code == 1, failed.output
        errors = json.loads(failed.stdout.splitlines()[0])["errors"]
        assert errors[0].startswith("osv: osv.dev unreachable: no readable answer from osv.dev: 2 queries, 1 results")
        assert tolerated.exit_code == 0, tolerated.output
        answer = json.loads(tolerated.stdout.splitlines()[0])
        assert "No unresolved vulnerabilities" not in answer["summary"]
        assert any("osv.dev unreachable" in w for w in answer["warnings"])

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T2")
    def test_on_unreachable_warn_exits_zero(self, tmp_path: Path) -> None:
        import urllib.error
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
            r = CliRunner().invoke(
                main, ["--dhf", str(dhf), "verify", "soup", "--on-unreachable", "warn"]
            )
        assert r.exit_code == 0, r.output
        assert json.loads(r.output.splitlines()[0])["passed"] is True
        assert "WARN [soup-vuln]" in r.output

    @pytest.mark.dhf_links("SRS-052")
    @pytest.mark.dhf_testing("T1")
    def test_on_unreachable_defaults_to_fail(self, tmp_path: Path) -> None:
        import urllib.error
        dhf = _make_dhf(tmp_path)
        _write_soup(dhf, "SOUP-001", "requests", "2.28.0", ecosystem="PyPI")
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code != 0
        assert "FAIL [soup-vuln]" in r.output

    @pytest.mark.dhf_links("SRS-051")
    @pytest.mark.dhf_testing("T2")
    def test_accepted_vuln_reported_and_exits_zero(self, tmp_path: Path) -> None:
        dhf = _make_dhf(tmp_path)
        _write_soup(
            dhf, "SOUP-001", "requests", "2.6.0", ecosystem="PyPI",
            accepted_vulns=[{"id": "GHSA-x84v-xcm2-53pg", "rationale": "Not exploitable here."}],
        )
        with patch("urllib.request.urlopen") as mock_open:
            _osv(mock_open, {"results": [{"vulns": [_VULN]}]})
            r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])
        assert r.exit_code == 0, r.output
        assert "ACCEPTED [soup-vuln]" in r.output
        assert "Not exploitable here." in r.output


def test_the_old_name_of_on_unreachable_is_refused(tmp_path: Path) -> None:
    dhf = tmp_path / "DHF"
    dhf.mkdir()
    result = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup", "--offline-mode", "warn"])
    assert result.exit_code == 2 and result.stdout == ""
    assert "No such option" in result.stderr and "--offline-mode" in result.stderr


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T7")
def test_one_entry_accepts_several_ids_under_one_rationale(tmp_path: Path) -> None:
    dhf = _make_dhf(tmp_path)
    soup_dir = dhf / "items" / "09_soup"
    soup_dir.mkdir(parents=True, exist_ok=True)
    (soup_dir / "SOUP-001.yaml").write_text(
        "id: SOUP-001\ntitle: linux-libc-dev\nname: linux-libc-dev\nversion: '6.1.0'\necosystem: Debian\n"
        "accepted_vulns:\n- ids: [CVE-2026-0001, CVE-2026-0002]\n"
        "  rationale: Kernel headers only; the product never runs this kernel.\n")
    found = {"results": [{"vulns": [{"id": f"CVE-2026-000{n}", "modified": "2026-01-01T00:00:00Z"} for n in (1, 2, 3)]}]}
    with patch("urllib.request.urlopen", side_effect=lambda req, timeout=None: _answer(found if hasattr(req, "data") and req.data else {})):
        r = CliRunner().invoke(main, ["--dhf", str(dhf), "verify", "soup"])

    payload = json.loads(r.stdout.splitlines()[0])
    assert r.exit_code == 1 and payload["passed"] is False
    assert [e.split(" — ")[0] for e in payload["errors"]] == ["SOUP-001: linux-libc-dev@6.1.0 has CVE-2026-0003"]
    accepted = [w for w in payload["warnings"] if "Kernel headers only" in w]
    assert len(accepted) == 2 and all("CVE-2026-0003" not in w for w in accepted), payload["warnings"]


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T4")
@pytest.mark.parametrize("ids", ["[]", "GHSA-x84v-xcm2-53pg", "[GHSA-x84v-xcm2-53pg, '']"])
def test_an_ids_entry_that_names_no_list_of_ids_accepts_nothing(tmp_path: Path, ids: str) -> None:
    dhf = _make_dhf(tmp_path)
    soup_dir = dhf / "items" / "09_soup"
    soup_dir.mkdir(parents=True, exist_ok=True)
    (soup_dir / "SOUP-001.yaml").write_text(
        "id: SOUP-001\ntitle: requests\nname: requests\nversion: '2.6.0'\necosystem: PyPI\n"
        f"accepted_vulns:\n- ids: {ids}\n  rationale: Assessed, not exploitable.\n")

    result = soup_gate(dhf, query=_found(_VULN), lookup=lambda v: {})

    assert result["passed"] is False and result["details"]["accepted"] == []
    assert result["details"]["acceptance_problems"], result["details"]


# One vulnerability as osv.dev gives it: a record per database, each naming the others (#626).
_ALIASED = {
    "GHSA-9hjg-9r4m-mvj7": {
        "summary": "Leaks .netrc credentials", "aliases": ["CVE-2024-47081", "PYSEC-2026-1872"],
        "affected": [
            {"package": {"name": "Requests"}, "ranges": [
                {"type": "GIT", "events": [{"introduced": "0"}, {"fixed": "c45d7c49"}]},
                {"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.32.4"}]}]},
            {"package": {"name": "another"}, "ranges": [{"type": "ECOSYSTEM", "events": [{"fixed": "9.9"}]}]}]},
    "PYSEC-2026-1872": {"details": "The same", "aliases": ["CVE-2024-47081", "GHSA-9hjg-9r4m-mvj7"]},
    "GHSA-j8r2-6x86-q33q": {"summary": "Leaks a proxy header", "aliases": None},
}


def _aliased(tmp_path: Path, accepted: list | None = None, lookup=_ALIASED.__getitem__, order=1) -> dict:
    dhf = _make_dhf(tmp_path)
    _write_soup(dhf, "SOUP-001", "requests", "2.19.0", ecosystem="PyPI", accepted_vulns=accepted)
    return soup_gate(dhf, query=_found(*[{"id": i} for i in list(_ALIASED)[::order]]), lookup=lookup)


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T8")
@pytest.mark.parametrize("order", [1, -1], ids=["as given", "reversed"])
def test_one_vulnerability_under_several_ids_is_one_finding(tmp_path: Path, order: int) -> None:
    result = _aliased(tmp_path, order=order)
    assert result["passed"] is False and len(result["errors"]) == 2
    netrc = next(e for e in result["errors"] if "CVE-2024-47081" in e)
    assert "GHSA-9hjg-9r4m-mvj7" in netrc and "PYSEC-2026-1872" in netrc
    if order == 1:
        assert netrc == ("SOUP-001: requests@2.19.0 has GHSA-9hjg-9r4m-mvj7 (also CVE-2024-47081, PYSEC-2026-1872) — "
                         "Leaks .netrc credentials (fixed in 2.32.4)")


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T9")
@pytest.mark.parametrize("vuln_id", ["GHSA-9hjg-9r4m-mvj7", "PYSEC-2026-1872", "CVE-2024-47081"])
@pytest.mark.parametrize("order", [1, -1], ids=["as given", "reversed"])
def test_accepting_any_of_its_ids_accepts_it_and_nothing_else(tmp_path: Path, vuln_id: str, order: int) -> None:
    result = _aliased(tmp_path, [{"id": vuln_id, "rationale": "We read no netrc."}], order=order)
    assert [a["vuln_id"] for a in result["details"]["accepted"]] == [vuln_id]
    assert result["passed"] is False and len(result["errors"]) == 1 and "GHSA-j8r2-6x86-q33q" in result["errors"][0]


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T9")
def test_an_alias_that_could_not_be_read_still_blocks(tmp_path: Path) -> None:
    result = _aliased(tmp_path, [{"id": "GHSA-9hjg-9r4m-mvj7", "rationale": "We read no netrc."}], lookup=lambda v: {})
    assert result["passed"] is False and any("PYSEC-2026-1872" in e for e in result["errors"])


@pytest.mark.dhf_links("SRS-051")
@pytest.mark.dhf_testing("T8")
def test_records_joined_only_by_a_third_are_one(tmp_path: Path) -> None:
    dhf = _make_dhf(tmp_path)
    _write_soup(dhf, "SOUP-001", "x", "1", ecosystem="PyPI")
    aliases = {"A-1": ["C-1"], "B-1": ["C-2"], "D-1": ["C-1", "C-2"]}
    result = soup_gate(dhf, query=_found(*[{"id": i} for i in aliases]), lookup=lambda v: {"aliases": aliases[v]})
    assert len(result["errors"]) == 1 and "has A-1 (also B-1, C-1, C-2, D-1)" in result["errors"][0]
