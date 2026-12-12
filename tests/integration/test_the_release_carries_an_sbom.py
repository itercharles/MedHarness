"""The release carries a CycloneDX SBOM of what ships, read from every manifest `build soup` reads."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dhfkit.tests.fixtures import bare_dhf
from medharness.services.release import build_release, build_release_baseline


def _soup(dhf: Path, soup_id: str, body: str) -> None:
    d = dhf / "items" / "09_soup"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{soup_id}.yaml").write_text(f"id: {soup_id}\n{body}")


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    return bare_dhf(tmp_path / "DHF")


class TestReleaseBaselineEmitsAnSbom:
    def test_the_release_carries_a_cyclonedx_file(self, dhf: Path, tmp_path: Path) -> None:
        _soup(dhf, "SOUP-001",
              "title: requests\nname: requests\nversion: '2.31.0'\n"
              "ecosystem: PyPI\nlicense: Apache-2.0\n")
        manifest = tmp_path / "requirements.txt"
        manifest.write_text("requests==2.31.0\nurllib3==2.0.0\n")
        out = tmp_path / "out"

        result = build_release_baseline(
            dhf, "1.0.0", [manifest], [], out
        )

        sbom_path = out / "sbom.cdx.json"
        assert sbom_path.exists(), f"no SBOM in {result['artifacts']}"
        assert str(sbom_path) in result["artifacts"]

        document = json.loads(sbom_path.read_text())
        by_name = {c["name"]: c for c in document["components"]}
        assert set(by_name) == {"requests", "urllib3"}, (
            "a package that ships was left out of the release SBOM"
        )
        documented = {p["name"]: p["value"] for p in by_name["requests"]["properties"]}
        inferred = {p["name"]: p["value"] for p in by_name["urllib3"]["properties"]}
        assert documented["dhfkit:soup_id"] == "SOUP-001"
        assert "dhfkit:soup_id" not in inferred

    def test_the_existing_artifacts_are_unchanged(self, dhf: Path, tmp_path: Path) -> None:
        """software-bom.json keeps its own shape; consumers of it are unaffected."""
        _soup(dhf, "SOUP-001", "title: a\nname: a\nversion: '1'\necosystem: PyPI\n")
        out = tmp_path / "out"
        build_release_baseline(dhf, "1.0.0", [], [], out)

        legacy = json.loads((out / "software-bom.json").read_text())
        assert {"dhf_soup", "manifest_packages"} <= set(legacy)
        assert legacy["dhf_soup"][0]["id"] == "SOUP-001"
        assert "uid" not in legacy["dhf_soup"][0]


class TestReleaseBaselineReadsEveryManifestSoupSyncDoes:
    """The two commands disagreed on what a manifest is.

    `build soup` reads several formats; `release-baseline --manifest` listed two by
    hand and failed the whole baseline on the rest. A project that synced its
    SOUP register from a lockfile could not then build a release from it.
    """

    @pytest.mark.parametrize("filename,content,expected", [
        ("requirements.txt", "requests==2.31.0\n", "requests"),
        ("package-lock.json",
         '{"lockfileVersion":3,"packages":{"node_modules/lodash":{"version":"4.17.21"}}}',
         "lodash"),
        ("pnpm-lock.yaml",
         "lockfileVersion: '9.0'\nimporters:\n  .:\n    dependencies:\n      chalk: {specifier: ^5, version: 5.3.0}\n",
         "chalk"),
    ])
    def test_a_supported_manifest_does_not_fail_the_baseline(
        self, dhf: Path, tmp_path: Path, filename, content, expected
    ) -> None:
        manifest = tmp_path / filename
        manifest.write_text(content)
        out = tmp_path / "out"

        result = build_release_baseline(
            dhf, "1.0.0", [manifest], [], out
        )

        assert result["errors"] == []
        names = {c["name"] for c in json.loads((out / "sbom.cdx.json").read_text())["components"]}
        assert expected in names

    def test_an_unknown_format_is_still_reported(self, dhf: Path, tmp_path: Path) -> None:
        """Widening the set must not swallow a genuinely unreadable file."""
        manifest = tmp_path / "Gemfile.lock"
        manifest.write_text("GEM\n")
        result = build_release_baseline(
            dhf, "1.0.0", [manifest], [], tmp_path / "out"
        )
        assert result["errors"]
        assert any("unsupported manifest format" in e for e in result["errors"])

    def test_a_malformed_manifest_is_not_called_unsupported(
        self, dhf: Path, tmp_path: Path
    ) -> None:
        """A JSONDecodeError is a ValueError, and so was the "unsupported" signal.

        Catching the parser's exception to mean "format not supported" reported
        a malformed package.json as an unsupported format, sending a reader
        after the wrong problem. Support is decided by filename instead.
        """
        manifest = tmp_path / "package.json"
        manifest.write_text("{not valid json}")
        result = build_release_baseline(
            dhf, "1.0.0", [manifest], [], tmp_path / "out"
        )
        assert result["errors"]
        assert any("could not be parsed" in e for e in result["errors"]), result["errors"]
        assert not any("Unsupported" in e for e in result["errors"])


def test_the_release_names_each_component_without_a_purl(dhf: Path, tmp_path: Path) -> None:
    """The per-component warning the removed `sbom` command printed."""
    _soup(dhf, "SOUP-001", "title: x\nname: x\nversion: '1'\necosystem: Conan\n")
    result = build_release(dhf, "1.0.0", tmp_path / "out", write=False)
    assert any("SOUP-001" in w and "no purl" in w for w in result["warnings"]), result["warnings"]
