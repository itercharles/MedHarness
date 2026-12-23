"""Unit tests for medharness.services.soup_sync."""

from pathlib import Path
import pytest
from unittest.mock import patch

from medharness.services.soup_sync import (
    _find_soup_item,
    _normalize_name,
    _normalize_version,
    diff_against_dhf,
    parse_package_json,
    parse_requirements_txt,
    sync_soup_items,
)


@pytest.fixture(autouse=True)
def _the_dhf_exists(tmp_path):
    """The store opens a real DHF; what it holds is patched per test."""
    from dhfkit.tests.fixtures import bare_dhf

    bare_dhf(tmp_path / "DHF")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _req_txt(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "requirements.txt"
    p.write_text(content, encoding="utf-8")
    return p


def _pkg_json(tmp_path: Path, content: dict) -> Path:
    import json
    p = tmp_path / "package.json"
    p.write_text(json.dumps(content), encoding="utf-8")
    return p


def _make_soup_item(uid: str, name: str, version: str) -> dict:
    return {"id": uid, "type": "SOUP", "name": name, "version": version}


# ---------------------------------------------------------------------------
# parse_requirements_txt
# ---------------------------------------------------------------------------

class TestParseRequirementsTxt:
    def test_basic_pinned(self, tmp_path):
        path = _req_txt(tmp_path, "requests==2.31.0\n")
        pkgs = parse_requirements_txt(path)
        assert len(pkgs) == 1
        assert pkgs[0]["name"] == "requests"
        assert pkgs[0]["version"] == "2.31.0"
        assert pkgs[0]["ecosystem"] == "PyPI"

    def test_extras_ignored(self, tmp_path):
        path = _req_txt(tmp_path, "medharness[llm]==0.6.3\n")
        pkgs = parse_requirements_txt(path)
        assert pkgs[0]["name"] == "medharness"
        assert pkgs[0]["version"] == "0.6.3"

    def test_comments_and_blanks_skipped(self, tmp_path):
        path = _req_txt(tmp_path, "# comment\n\nnumpy==1.26.0\n")
        pkgs = parse_requirements_txt(path)
        assert len(pkgs) == 1
        assert pkgs[0]["name"] == "numpy"

    def test_non_pinned_keeps_its_range(self, tmp_path):
        path = _req_txt(tmp_path, "requests>=2.0\nfoo\nbar!=1.0\n")
        assert [p["version"] for p in parse_requirements_txt(path)] == [">=2.0", "*", "!=1.0"]

    def test_multiple_packages(self, tmp_path):
        path = _req_txt(tmp_path, "click==8.1.7\nrich==13.7.0\n")
        pkgs = parse_requirements_txt(path)
        assert {p["name"] for p in pkgs} == {"click", "rich"}

    def test_source_field_set(self, tmp_path):
        path = _req_txt(tmp_path, "flask==3.0.0\n")
        pkgs = parse_requirements_txt(path)
        assert pkgs[0]["source"] == str(path)


# ---------------------------------------------------------------------------
# parse_package_json
# ---------------------------------------------------------------------------

class TestParsePackageJson:
    def test_dependencies(self, tmp_path):
        path = _pkg_json(tmp_path, {"dependencies": {"react": "^18.2.0"}})
        pkgs = parse_package_json(path)
        assert any(p["name"] == "react" and p["dev"] is False for p in pkgs)

    def test_dev_dependencies_flagged(self, tmp_path):
        path = _pkg_json(tmp_path, {"devDependencies": {"vitest": "^2.0.0"}})
        pkgs = parse_package_json(path)
        assert any(p["name"] == "vitest" and p["dev"] is True for p in pkgs)

    def test_a_range_without_a_lockfile_is_kept_as_written(self, tmp_path):
        path = _pkg_json(tmp_path, {"dependencies": {"lodash": "^4.17.21"}})
        pkgs = parse_package_json(path)
        assert pkgs[0]["version"] == "^4.17.21"

    def test_empty_manifest(self, tmp_path):
        path = _pkg_json(tmp_path, {})
        pkgs = parse_package_json(path)
        assert pkgs == []

    def test_ecosystem_set(self, tmp_path):
        path = _pkg_json(tmp_path, {"dependencies": {"axios": "^1.6.0"}})
        pkgs = parse_package_json(path)
        assert pkgs[0]["ecosystem"] == "npm"


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

class TestNormalizeHelpers:
    def test_normalize_name_lowercases(self):
        assert _normalize_name("MyPackage") == "mypackage"

    def test_normalize_name_strips_separators(self):
        assert _normalize_name("my-package_v2.0") == "mypackagev20"

    def test_normalize_version_strips_caret(self):
        assert _normalize_version("^1.2.3") == "1.2.3"

    def test_normalize_version_strips_tilde(self):
        assert _normalize_version("~2.0.0") == "2.0.0"

    def test_normalize_version_strips_gte(self):
        assert _normalize_version(">=3.0") == "3.0"

    def test_normalize_version_leaves_plain(self):
        assert _normalize_version("4.5.6") == "4.5.6"


# ---------------------------------------------------------------------------
# _find_soup_item
# ---------------------------------------------------------------------------

class TestFindSoupItem:
    def test_exact_match(self):
        items = [_make_soup_item("SOUP-001", "requests", "2.31.0")]
        assert _find_soup_item(items, "requests")["id"] == "SOUP-001"

    def test_case_insensitive_match(self):
        items = [_make_soup_item("SOUP-001", "Requests", "2.31.0")]
        assert _find_soup_item(items, "requests") is not None

    def test_hyphen_underscore_match(self):
        items = [_make_soup_item("SOUP-001", "my_package", "1.0.0")]
        assert _find_soup_item(items, "my-package") is not None

    def test_no_match_returns_none(self):
        items = [_make_soup_item("SOUP-001", "flask", "3.0.0")]
        assert _find_soup_item(items, "click") is None

    def test_empty_list_returns_none(self):
        assert _find_soup_item([], "requests") is None


# ---------------------------------------------------------------------------
# diff_against_dhf
# ---------------------------------------------------------------------------

class TestDiffAgainstDhf:
    def test_new_package_goes_to_create(self):
        packages = [{"name": "click", "version": "8.0.0", "ecosystem": "pypi"}]
        diff = diff_against_dhf(packages, [])
        assert diff["to_create"] == [packages[0]]
        assert diff["misversioned"] == []
        assert diff["not_shipped"] == []

    def test_matching_package_goes_to_matched(self):
        soup = [_make_soup_item("SOUP-001", "click", "8.0.0")]
        packages = [{"name": "click", "version": "8.0.0", "ecosystem": "pypi"}]
        diff = diff_against_dhf(packages, soup)
        assert diff["to_create"] == []
        assert diff["misversioned"] == []
        assert diff["not_shipped"] == []
        assert len(diff["matched"]) == 1

    def test_version_drift_is_misversioned(self):
        soup = [_make_soup_item("SOUP-001", "click", "7.0.0")]
        packages = [{"name": "click", "version": "8.0.0", "ecosystem": "pypi"}]
        diff = diff_against_dhf(packages, soup)
        assert len(diff["misversioned"]) == 1
        assert diff["misversioned"][0]["old_version"] == "7.0.0"
        assert diff["misversioned"][0]["pkg"]["version"] == "8.0.0"

    def test_misversioned_entries_are_dicts(self):
        soup = [_make_soup_item("SOUP-001", "click", "7.0.0")]
        packages = [{"name": "click", "version": "8.0.0", "ecosystem": "pypi"}]
        diff = diff_against_dhf(packages, soup)
        assert isinstance(diff["misversioned"][0], dict)

    def test_extra_soup_item_is_not_shipped(self):
        soup = [_make_soup_item("SOUP-001", "oldlib", "1.0.0")]
        diff = diff_against_dhf([], soup)
        assert len(diff["not_shipped"]) == 1
        # diff_against_dhf returns the raw items, which carry "id".
        assert diff["not_shipped"][0]["id"] == "SOUP-001"

    def test_fuzzy_name_matching(self):
        soup = [_make_soup_item("SOUP-001", "My_Package", "1.0.0")]
        packages = [{"name": "my-package", "version": "1.0.0", "ecosystem": "pypi"}]
        diff = diff_against_dhf(packages, soup)
        assert diff["to_create"] == []
        assert len(diff["matched"]) == 1

    def test_caret_stripped_when_comparing_versions(self):
        soup = [_make_soup_item("SOUP-001", "react", "18.2.0")]
        packages = [{"name": "react", "version": "^18.2.0", "ecosystem": "npm"}]
        diff = diff_against_dhf(packages, soup)
        assert diff["misversioned"] == []
        assert len(diff["matched"]) == 1


# ---------------------------------------------------------------------------
# sync_soup_items (integration, mocked dhfkit)
# ---------------------------------------------------------------------------

class TestSyncSoupItems:
    def test_write_creates_new_items(self, tmp_path):
        req = _req_txt(tmp_path, "flask==3.0.0\n")
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]), \
             patch("dhfkit.item_store.ItemStore.create_item", return_value={"id": "SOUP-001"}) as mock_create:
            result = sync_soup_items(tmp_path / "DHF", [req])

        mock_create.assert_called_once()
        assert result["created"] == ["SOUP-001"]

    def test_write_updates_drifted_items(self, tmp_path):
        req = _req_txt(tmp_path, "click==8.1.7\n")
        existing = _make_soup_item("SOUP-001", "click", "8.0.0")
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[existing]), \
             patch("dhfkit.item_store.ItemStore.update_item", return_value=existing) as mock_update:
            result = sync_soup_items(tmp_path / "DHF", [req])

        mock_update.assert_called_once_with("SOUP-001", {"version": "8.1.7"})
        assert result["updated"] == [
            {"id": "SOUP-001", "name": "click", "old_version": "8.0.0", "new_version": "8.1.7"}]

    @pytest.mark.dhf_links("SRS-070")
    @pytest.mark.dhf_testing("T4")
    def test_invalid_manifest_adds_error(self, tmp_path):
        bad = tmp_path / "setup.cfg"
        bad.write_text("not a manifest", encoding="utf-8")
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]):
            result = sync_soup_items(tmp_path / "DHF", [bad])

        assert any("Unsupported manifest" in e for e in result["errors"])


    def test_multiple_manifests_merged(self, tmp_path):
        req = _req_txt(tmp_path, "flask==3.0.0\n")
        pkg = _pkg_json(tmp_path, {"dependencies": {"react": "^18.2.0"}})
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]), \
             patch("dhfkit.item_store.ItemStore.create_item", side_effect=[{"id": "SOUP-001"}, {"id": "SOUP-002"}]):
            result = sync_soup_items(tmp_path / "DHF", [req, pkg])

        assert len(result["created"]) == 2
        assert len(result["dependency_files"]) == 2

    @pytest.mark.dhf_links("SRS-070")
    @pytest.mark.dhf_testing("T5")
    def test_dhf_list_failure_adds_error(self, tmp_path):
        req = _req_txt(tmp_path, "requests==2.31.0\n")
        with patch("dhfkit.item_store.ItemStore.list_items", side_effect=RuntimeError("boom")):
            result = sync_soup_items(tmp_path / "DHF", [req])

        assert any("could not be listed" in e for e in result["errors"])

    def test_deduplication_across_manifests(self, tmp_path):
        # One name in two ecosystems is two packages.
        req1 = _req_txt(tmp_path, "requests==2.31.0\n")
        req2 = tmp_path / "req2.txt"
        # Use a second file with same name logic won't trigger (not named requirements.txt)
        # Simulate by calling with package.json that also lists 'requests' as peerDep
        pkg = _pkg_json(tmp_path, {"peerDependencies": {"requests": "^2.31.0"}})
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]), \
             patch("dhfkit.item_store.ItemStore.create_item", return_value={"id": "SOUP-001"}) as mock_create:
            result = sync_soup_items(tmp_path / "DHF", [req1, pkg])

        # "requests" on PyPI and "requests" on npm are two packages: each gets its item.
        assert mock_create.call_count == 2

    def test_deduplication_peer_and_direct_dep(self, tmp_path):
        # Same npm package in both dependencies and peerDependencies — only one entry.
        pkg = _pkg_json(tmp_path, {
            "dependencies": {"axios": "^1.6.0"},
            "peerDependencies": {"axios": "^1.0.0"},
        })
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]), \
             patch("dhfkit.item_store.ItemStore.create_item", return_value={"id": "SOUP-001"}) as mock_create:
            result = sync_soup_items(tmp_path / "DHF", [pkg])

        assert mock_create.call_count == 1 and len(result["created"]) == 1

    def test_partial_write_failure_is_reported(self, tmp_path):
        # create_item succeeds for first package, fails for second
        req = _req_txt(tmp_path, "flask==3.0.0\nnumpy==1.26.0\n")
        side_effects = [{"id": "SOUP-001"}, RuntimeError("db error")]
        with patch("dhfkit.item_store.ItemStore.list_items", return_value=[]), \
             patch("dhfkit.item_store.ItemStore.create_item", side_effect=side_effects):
            result = sync_soup_items(tmp_path / "DHF", [req])

        assert result["created"] == ["SOUP-001"]
        assert any("no SOUP item could be created for numpy" in e for e in result["errors"])
