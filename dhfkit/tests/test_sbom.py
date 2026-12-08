"""The SBOM is a claim about a standard, so it is checked against the standard.

`dhfkit/tests/schema/bom-1.6.schema.json` is the official CycloneDX schema,
vendored so the check runs offline and in CI. A document that says
`"bomFormat": "CycloneDX"` and does not validate is a false claim in a file
someone will submit to a regulator.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dhfkit.sbom import (
    build_sbom,
    merge_release_components,
    purl_for,
    write_sbom,
)
from dhfkit.tests.fixtures import bare_dhf

SCHEMA_DIR = Path(__file__).parent / "schema"


def _soup(dhf: Path, soup_id: str, body: str) -> None:
    d = dhf / "items" / "09_soup"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{soup_id}.yaml").write_text(f"id: {soup_id}\n{body}")


@pytest.fixture
def dhf(tmp_path: Path) -> Path:
    dhf = tmp_path / "DHF"
    bare_dhf(dhf)
    return dhf


class TestPurl:
    """A wrong purl resolves against a real registry, so absence beats a guess."""

    @pytest.mark.parametrize("name,version,ecosystem,expected", [
        ("requests", "2.31.0", "PyPI", "pkg:pypi/requests@2.31.0"),
        ("lodash", "4.17.21", "npm", "pkg:npm/lodash@4.17.21"),
        ("@types/node", "20.11.0", "npm", "pkg:npm/%40types/node@20.11.0"),
        ("@types/node", "", "npm", "pkg:npm/%40types/node"),
        ("org.apache.commons:commons-lang3", "3.14.0", "Maven",
         "pkg:maven/org.apache.commons/commons-lang3@3.14.0"),
        ("serde", "1.0.0", "crates.io", "pkg:cargo/serde@1.0.0"),
        ("github.com/pkg/errors", "0.9.1", "Go", "pkg:golang/github.com%2Fpkg%2Ferrors@0.9.1"),
    ])
    def test_known_ecosystems(self, name, version, ecosystem, expected) -> None:
        assert purl_for(name, version, ecosystem) == expected

    def test_an_unmapped_ecosystem_gets_no_purl(self) -> None:
        assert purl_for("internal-lib", "1.0.0", "Conan") is None

    def test_a_nameless_component_gets_no_purl(self) -> None:
        assert purl_for("", "1.0.0", "PyPI") is None

    def test_a_slash_without_a_scope_is_not_an_npm_namespace(self) -> None:
        """Only a leading '@' makes a '/' a scope."""
        assert purl_for("a/b", "1.0", "npm") == "pkg:npm/a%2Fb@1.0"


class TestDocumentValidatesAgainstTheSpec:
    @pytest.fixture(scope="class")
    def validator(self):
        # A hard import, not importorskip: this is the check that backs the
        # claim `"bomFormat": "CycloneDX"`, and a check that disappears when a
        # dependency is absent is not one. jsonschema is in [dev] and CI
        # installs it.
        import jsonschema
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT7

        schema = json.loads((SCHEMA_DIR / "bom-1.6.schema.json").read_text())
        registry = Registry().with_resources([
            (f"http://cyclonedx.org/schema/{n}",
             Resource(contents=json.loads((SCHEMA_DIR / n).read_text()),
                      specification=DRAFT7))
            for n in ("jsf-0.82.schema.json", "spdx.schema.json")
        ])
        return jsonschema.Draft7Validator(schema, registry=registry)

    def _validate(self, validator, document) -> None:
        errors = sorted(validator.iter_errors(document), key=lambda e: list(e.path))
        assert not errors, "\n".join(
            f"{list(e.path)}: {e.message}" for e in errors[:5]
        )

    def test_a_full_component_validates(self, validator) -> None:
        document = build_sbom([{
            "id": "SOUP-001", "name": "requests", "version": "2.31.0",
            "ecosystem": "PyPI", "license": "Apache-2.0",
            "manufacturer": "PSF", "homepage": "https://example.org",
            "purpose": "HTTP client.",
            "accepted_vulns": [{"id": "GHSA-x", "rationale": "not reachable"}],
        }], project_name="Trial", tool_version="1.0.0")
        self._validate(validator, document)

    def test_a_bare_component_validates(self, validator) -> None:
        """Only name and version are guaranteed present on a SOUP item."""
        document = build_sbom(
            [{"id": "SOUP-002", "name": "x", "version": "1.0"}],
            project_name="Trial", tool_version="1.0.0",
        )
        self._validate(validator, document)

    def test_an_empty_register_validates(self, validator) -> None:
        document = build_sbom([], project_name="Trial", tool_version="1.0.0")
        self._validate(validator, document)


class TestRegenerationIsNotADiff:
    """A DHF repository exists to show what changed.

    Document generation had this exact defect: a regeneration on a later day
    looked like a content change. An SBOM carries both a timestamp and a serial
    number, so it can churn twice over.
    """

    def test_the_serial_number_is_derived_from_content(self) -> None:
        items = [{"id": "SOUP-001", "name": "a", "version": "1.0"}]
        first = build_sbom(items, project_name="P", tool_version="1.0.0")
        second = build_sbom(items, project_name="P", tool_version="1.0.0")
        assert first["serialNumber"] == second["serialNumber"]

    def test_the_serial_number_changes_when_components_do(self) -> None:
        base = build_sbom([{"id": "S1", "name": "a", "version": "1.0"}],
                          project_name="P", tool_version="1.0.0")
        bumped = build_sbom([{"id": "S1", "name": "a", "version": "1.1"}],
                            project_name="P", tool_version="1.0.0")
        assert base["serialNumber"] != bumped["serialNumber"]

    def test_an_unchanged_sbom_keeps_its_timestamp(self, tmp_path: Path) -> None:
        items = [{"id": "SOUP-001", "name": "a", "version": "1.0"}]
        out = tmp_path / "sbom.cdx.json"

        first = build_sbom(items, project_name="P", tool_version="1.0.0",
                           timestamp="2026-01-01T00:00:00Z")
        write_sbom(first, out)

        later = build_sbom(items, project_name="P", tool_version="1.0.0",
                           timestamp="2026-09-04T00:00:00Z")
        _path, changed = write_sbom(later, out)

        assert changed is False, "regenerating an identical SBOM rewrote the file"
        assert json.loads(out.read_text())["metadata"]["timestamp"] == \
            "2026-01-01T00:00:00Z"

    def test_a_changed_sbom_is_written(self, tmp_path: Path) -> None:
        out = tmp_path / "sbom.cdx.json"
        write_sbom(build_sbom([{"id": "S1", "name": "a", "version": "1.0"}],
                              project_name="P", tool_version="1.0.0"), out)
        _path, changed = write_sbom(
            build_sbom([{"id": "S1", "name": "a", "version": "1.1"}],
                       project_name="P", tool_version="1.0.0"), out)
        assert changed is True
        assert json.loads(out.read_text())["components"][0]["version"] == "1.1"


class TestMergingTheTwoRegisters:
    """An SBOM that lists only documented components understates what ships.

    A package in requirements.txt that nobody has made a SOUP item for is still
    in the release. Omitting it would also hide the §8.1.2 gap `build soup`
    exists to close, so it is included and says where it came from.
    """

    def test_a_soup_item_wins_over_the_manifest_entry(self) -> None:
        merged = merge_release_components(
            [{"id": "SOUP-001", "name": "requests", "version": "2.31.0",
              "ecosystem": "PyPI", "license": "Apache-2.0"}],
            [{"name": "requests", "version": "2.31.0", "ecosystem": "PyPI",
              "source": "requirements.txt"}],
        )
        assert len(merged) == 1
        assert merged[0]["id"] == "SOUP-001", "the inferred entry displaced the documented one"
        assert merged[0]["license"] == "Apache-2.0"

    def test_a_soup_item_named_only_by_its_title_merges_with_its_manifest_entry(self) -> None:
        merged = merge_release_components(
            [{"id": "SOUP-001", "title": "requests", "version": "2.31.0", "ecosystem": "PyPI"}],
            [{"name": "requests", "version": "2.31.0", "ecosystem": "PyPI", "source": "requirements.txt"}],
        )
        assert [m.get("id") for m in merged] == ["SOUP-001"]

    def test_a_manifest_only_package_is_kept_and_marked(self) -> None:
        merged = merge_release_components(
            [], [{"name": "urllib3", "version": "2.0.0", "ecosystem": "PyPI",
                  "source": "requirements.txt"}],
        )
        document = build_sbom(merged, project_name="P", tool_version="1.0")
        props = {p["name"]: p["value"] for p in document["components"][0]["properties"]}
        assert "dhfkit:soup_id" not in props
        assert props["dhfkit:manifest_source"] == "requirements.txt"

    def test_different_versions_of_one_package_are_distinct(self) -> None:
        """bom-ref must be unique; the name alone would collide."""
        document = build_sbom(
            merge_release_components([], [
                {"name": "a", "version": "1.0", "ecosystem": "PyPI"},
                {"name": "a", "version": "2.0", "ecosystem": "PyPI"},
            ]),
            project_name="P", tool_version="1.0",
        )
        refs = [c["bom-ref"] for c in document["components"]]
        assert len(refs) == len(set(refs)) == 2, refs


class TestReleaseBaselineEmitsAnSbom:
    def test_the_release_carries_a_cyclonedx_file(self, dhf: Path, tmp_path: Path) -> None:
        from medharness.services.release import build_release_baseline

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
        from medharness.services.release import build_release_baseline

        _soup(dhf, "SOUP-001", "title: a\nname: a\nversion: '1'\necosystem: PyPI\n")
        out = tmp_path / "out"
        build_release_baseline(dhf, "1.0.0", [], [], out)

        legacy = json.loads((out / "software-bom.json").read_text())
        assert {"dhf_soup", "manifest_packages"} <= set(legacy)
        assert legacy["dhf_soup"][0]["id"] == "SOUP-001"
        assert "uid" not in legacy["dhf_soup"][0]

    def test_an_unreadable_project_name_does_not_fail_the_release(
        self, tmp_path: Path
    ) -> None:
        """Cosmetic metadata must not turn a successful release into an errored one.

        Reading the project name from config was fatal at first: a caller
        without a loadable DHF config got `completed_with_errors` on an
        otherwise clean baseline.
        """
        from unittest.mock import MagicMock, PropertyMock, patch

        from medharness.services.release import build_release_baseline

        out = tmp_path / "out"
        store = MagicMock()
        store.get_item.return_value = {"id": "CR-001", "type": "CR", "status": "completed", "title": "x"}
        store.list_items.return_value = []
        type(store).config = PropertyMock(side_effect=FileNotFoundError("global.yaml not found"))
        with patch("medharness.services.release.open_store", return_value=store), patch("medharness.services.verify_release.open_store", return_value=store), \
                patch("medharness.services.release.known_anomalies", return_value=([], [])):
            result = build_release_baseline(
                tmp_path / "nonexistent-DHF", "1.0.0", [], ["CR-001"], out,
            )

        assert result["errors"] == []
        assert (out / "sbom.cdx.json").exists()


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
        from medharness.services.release import build_release_baseline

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
        from medharness.services.release import build_release_baseline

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
        from medharness.services.release import build_release_baseline

        manifest = tmp_path / "package.json"
        manifest.write_text("{not valid json}")
        result = build_release_baseline(
            dhf, "1.0.0", [manifest], [], tmp_path / "out"
        )
        assert result["errors"]
        assert any("could not be parsed" in e for e in result["errors"]), result["errors"]
        assert not any("Unsupported" in e for e in result["errors"])


class TestAVersionRangeIsNotAVersion:
    """`purl_for` promised this and did not do it.

    Its docstring says a wrong purl is worse than an absent one, because a
    consumer resolves it against a real registry. It then built
    `pkg:npm/@kitware/vtk.js@%5E34.15.1` from a SOUP item recording a semver
    range — a purl that resolves against npm and matches nothing. The reference
    project found it in the first SBOM they generated.
    """

    @pytest.mark.parametrize("version", ["^34.15.1", "~4.17.0", ">=1.0,<2.0", "*", "latest", "1.x", "1.2.X", "x"])
    def test_a_range_yields_no_purl(self, version: str) -> None:
        assert purl_for("pkg", version, "npm") is None

    @pytest.mark.parametrize("version", ["34.15.1", "1.0.0-rc.1", "2.0.0+build", "0.9", "1.0.0-next.1", "6.0.0-xray"])
    def test_a_real_version_still_does(self, version: str) -> None:
        assert purl_for("pkg", version, "npm") == f"pkg:npm/pkg@{version}"

    def test_the_reason_distinguishes_the_two_causes(self) -> None:
        """A count said there was a problem without saying which one."""
        from dhfkit.sbom import purl_gap

        assert "range" in (purl_gap("pkg", "^1.0.0", "npm") or "")
        assert "package-URL type" in (purl_gap("pkg", "1.0.0", "Conan") or "")
        assert purl_gap("pkg", "1.0.0", "npm") is None

    def test_the_component_is_still_listed(self) -> None:
        """No purl is not a reason to drop a component that ships."""
        document = build_sbom(
            [{"id": "SOUP-001", "name": "vtk", "version": "^34.15.1", "ecosystem": "npm"}],
            project_name="P", tool_version="1.0",
        )
        assert len(document["components"]) == 1
        assert "purl" not in document["components"][0]
        assert document["components"][0]["version"] == "^34.15.1", (
            "the SBOM must report what the DHF records, not a cleaned-up guess"
        )


def test_the_release_names_each_component_without_a_purl(dhf: Path, tmp_path: Path) -> None:
    """The per-component warning the removed `sbom` command printed."""
    from medharness.services.release import build_release

    _soup(dhf, "SOUP-001", "title: x\nname: x\nversion: '1'\necosystem: Conan\n")
    result = build_release(dhf, "1.0.0", tmp_path / "out", write=False)
    assert any("SOUP-001" in w and "no purl" in w for w in result["warnings"]), result["warnings"]
