"""Root conftest — shared fixtures for unit and integration tests.

MedHarness keeps its own DHF (`DHF/`, see docs/validation.md). A test that verifies
one of its requirements carries `@pytest.mark.dhf_links("SRS-nnn")` and, for a numbered
test point, `@pytest.mark.dhf_testing("Tn")`. The `dhfkit` pytest plugin turns those into
`medharness.links` and `medharness.testing` properties in the JUnit XML, which
`medharness verify tests` reads. The plugin is the package's `pytest11` entry point;
`pytest_configure` below loads it when the package is not installed.
"""

import os
import sys
from pathlib import Path

import pytest

# Make tests/ root importable for shared fixtures
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures.data import build_test_adapter


def pytest_configure(config):
    pm = config.pluginmanager
    if not pm.has_plugin("dhfkit") and not pm.has_plugin("dhfkit.pytest_plugin"):
        pm.import_plugin("dhfkit.pytest_plugin")


def pytest_collection_modifyitems(config, items):
    """MEDHARNESS_TEST_SHARD=i/n keeps every n-th test, starting at the i-th, for CI's parallel jobs."""
    shard = os.environ.get("MEDHARNESS_TEST_SHARD")
    if not shard:
        return
    index, count = (int(part) for part in shard.split("/"))
    ordered = sorted(items, key=lambda item: item.nodeid)
    kept = set(ordered[index - 1::count])
    config.hook.pytest_deselected(items=[item for item in items if item not in kept])
    items[:] = [item for item in items if item in kept]


@pytest.fixture
def stub_adapter():
    """In-memory DHF adapter pre-populated with the standard test dataset."""
    return build_test_adapter()


@pytest.fixture
def populated_dhf(tmp_path):
    """The dhfkit test DHF, populated, for command tests that pass it as --dhf."""
    from dhfkit.tests.fixtures import create_test_dhf, populate_test_dhf_direct

    root = create_test_dhf(tmp_path)
    populate_test_dhf_direct(root)
    return root


@pytest.fixture(autouse=True)
def _osv_is_unreachable(monkeypatch):
    """No test reaches osv.dev; one that needs an answer patches `urlopen` with its own."""
    import urllib.error
    import urllib.request

    real = urllib.request.urlopen

    def offline(req, *args, **kwargs):
        if "osv.dev" in str(getattr(req, "full_url", req)):
            raise urllib.error.URLError("osv.dev is not reached from the test suite")
        return real(req, *args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", offline)
