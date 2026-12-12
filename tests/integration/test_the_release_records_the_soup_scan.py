"""`build release` runs the SOUP scan: an unaccepted vulnerability refuses the release, and the bundle records the scan."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from medharness.validation import release as release_cases
from medharness.validation.case import invoke
from medharness.validation.project import edit


@pytest.fixture
def project(tmp_path: Path) -> Path:
    release_cases.releasable(tmp_path)
    edit(tmp_path, "SOUP-001", name="requests", version="2.6.0", ecosystem="PyPI")
    return tmp_path


def _osv(vulns: list[dict]):
    def answer(req, timeout=None):
        resp = MagicMock()
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        body = {"results": [{"vulns": vulns}]} if getattr(req, "data", None) else {}
        resp.read.return_value = json.dumps(body).encode()
        return resp
    return answer


def _release(root: Path) -> tuple[int, dict]:
    code, report, _ = invoke(root, "build", "release", "--release", "1.0.0", "--out-dir", str(root / "out"),
                             "--junit", str(root / "results" / "junit.xml"), "--write")
    return code, report


@pytest.mark.dhf_links("SRS-085")
@pytest.mark.dhf_testing("T1")
def test_an_unaccepted_vulnerability_refuses_the_release(project: Path) -> None:
    with patch("urllib.request.urlopen", side_effect=_osv([{"id": "GHSA-x84v-xcm2-53pg"}])):
        code, report = _release(project)

    assert code == 1 and report["rel_id"] is None
    assert any(e.startswith("SOUP-001: requests@2.6.0 has GHSA-x84v-xcm2-53pg") for e in report["errors"]), report["errors"]


@pytest.mark.dhf_links("SRS-085")
@pytest.mark.dhf_testing("T2")
def test_the_bundle_records_the_scan(project: Path) -> None:
    with patch("urllib.request.urlopen", side_effect=_osv([])):
        code, report = _release(project)

    assert code == 0, report["errors"]
    checks = json.loads((project / "out" / "evidence-summary.json").read_text())["checks"]
    assert checks["verify soup"]["passed"] is True and checks["verify soup"]["summary"]


@pytest.mark.dhf_links("SRS-085")
@pytest.mark.dhf_testing("T3")
def test_an_unreachable_osv_is_recorded_not_fatal(project: Path) -> None:
    code, report = _release(project)

    assert code == 0, report["errors"]
    said = [w for w in report["warnings"] if "osv.dev" in w]
    assert said, report["warnings"]
    summary = json.loads((project / "out" / "evidence-summary.json").read_text())
    assert set(said) <= set(summary["warnings"])
