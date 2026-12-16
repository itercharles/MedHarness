"""A package.json range is not the version that ships; the lockfile beside it is.

`^2.1.0` was recorded as 2.1.0, the floor of the range. verify soup then asked OSV about versions
nobody runs: 21 advisories where the installed versions had 9. Without a lockfile the range is
kept as written, and verify soup says it did not check it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from dhfkit.tests.fixtures import bare_dhf
from medharness.cli import main

PNPM = """\
lockfileVersion: '9.0'
importers:
  .:
    dependencies:
      left-pad: {specifier: ^1.0.0, version: 1.3.0}
  apps/client:
    devDependencies:
      vitest: {specifier: ^2.1.0, version: 2.1.9(@types/node@20.1.0)}
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    bare_dhf(tmp_path / "DHF")
    (tmp_path / ".git").mkdir()
    return tmp_path


def _manifest(directory: Path, **deps: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "package.json"
    path.write_text(json.dumps({"devDependencies": deps}))
    return path


def _versions(project: Path, manifest: Path) -> dict[str, str]:
    result = CliRunner().invoke(main, ["--dhf", str(project / "DHF"), "build", "soup",
                                       "--dependency-file", str(manifest)])
    assert result.exit_code == 0, result.stderr
    items = {}
    for path in (project / "DHF" / "items").rglob("SOUP-*.yaml"):
        text = path.read_text(encoding="utf-8")
        name = next(l.split(": ", 1)[1] for l in text.splitlines() if l.startswith("name:")).strip("'\"")
        version = next(l.split(": ", 1)[1] for l in text.splitlines() if l.startswith("version:")).strip("'\"")
        items[name] = version
    return items


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T1")
def test_a_workspace_member_gets_the_version_its_importer_installed(project: Path) -> None:
    (project / "pnpm-lock.yaml").write_text(PNPM)
    manifest = _manifest(project / "apps" / "client", vitest="^2.1.0")

    assert _versions(project, manifest) == {"vitest": "2.1.9"}


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T1")
def test_a_package_lock_beside_the_manifest_is_read(project: Path) -> None:
    (project / "package-lock.json").write_text(json.dumps({"lockfileVersion": 3, "packages": {
        "": {"name": "app"}, "node_modules/express": {"version": "4.19.2"}}}))
    manifest = _manifest(project, express="^4.18.0")

    assert _versions(project, manifest) == {"express": "4.19.2"}


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T2")
def test_a_dependency_the_lockfile_does_not_list_keeps_its_range_as_written(project: Path) -> None:
    (project / "pnpm-lock.yaml").write_text(PNPM)
    manifest = _manifest(project / "apps" / "client", vitest="^2.1.0", missing="^3.0.0")

    assert _versions(project, manifest) == {"vitest": "2.1.9", "missing": "^3.0.0"}


@pytest.mark.dhf_links("SRS-069")
@pytest.mark.dhf_testing("T3")
def test_a_lockfile_above_the_repository_root_is_not_read(tmp_path: Path) -> None:
    (tmp_path / "pnpm-lock.yaml").write_text(PNPM)
    repo = tmp_path / "repo"
    bare_dhf(repo / "DHF")
    (repo / ".git").mkdir()
    manifest = _manifest(repo, **{"left-pad": "^1.0.0"})

    assert _versions(repo, manifest) == {"left-pad": "^1.0.0"}


@pytest.mark.dhf_links("SRS-052")
@pytest.mark.dhf_testing("T4")
def test_verify_soup_does_not_look_a_range_up_and_says_so(project: Path) -> None:
    manifest = _manifest(project, vitest="^2.1.0")
    _versions(project, manifest)
    queried: list[dict] = []

    from medharness.services.verify_soup import soup_gate

    def query(queries):
        queried.extend(queries)
        return [{} for _ in queries]

    answer = soup_gate(project / "DHF", query=query)

    assert queried == [], "a range was sent to OSV as if it were a version"
    assert any("vitest" in w or "SOUP-" in w for w in answer["warnings"])
    assert any("is a range, not a version" in w for w in answer["warnings"]), answer["warnings"]


@pytest.mark.dhf_links("SRS-052")
@pytest.mark.dhf_testing("T3")
def test_an_ecosystem_osv_does_not_know_is_named_and_the_rest_is_still_scanned(project: Path) -> None:
    """osv.dev answers HTTP 400 to the whole batch for one bad ecosystem; that was read as an
    outage, so with `--on-unreachable warn` no package was scanned and the gate passed."""
    import io
    import urllib.error

    from dhfkit.store import open_store
    from medharness.services.verify_soup import soup_gate

    store = open_store(project / "DHF")
    store.create_item({"type": "SOUP", "name": "jinja2", "version": "2.4.1", "ecosystem": "PyPI"})
    store.create_item({"type": "SOUP", "name": "requests", "version": "2.31.0", "ecosystem": "pypi"})

    def query(queries):
        if any(q["package"]["ecosystem"] != "PyPI" for q in queries):
            raise urllib.error.HTTPError("https://api.osv.dev", 400, "invalid ecosystem", {}, io.BytesIO())
        return [{"vulns": [{"id": "GHSA-jinja"}]} for _ in queries]

    answer = soup_gate(project / "DHF", query=query, lookup=lambda _id: {}, on_unreachable="warn")

    assert answer["passed"] is False
    assert any("GHSA-jinja" in e for e in answer["errors"]), answer["errors"]
    assert any("'pypi'" in e and "refused by osv.dev" in e for e in answer["errors"]), answer["errors"]


def _verify_soup(project: Path, *args: str) -> dict:
    result = CliRunner().invoke(main, ["--dhf", str(project / "DHF"), "verify", "soup",
                                       "--on-unreachable", "warn", *args])
    return json.loads(result.stdout.splitlines()[0])


def test_a_lockfile_of_an_ecosystem_not_read_is_named(project: Path) -> None:
    (project / "Cargo.lock").write_text("[[package]]\nname = \"serde\"\nversion = \"1.0.0\"\n")
    (project / "go.sum").write_text("golang.org/x/text v0.3.0 h1:abc=\n")

    warnings = _verify_soup(project)["warnings"]

    for name in ("Cargo.lock", "go.sum"):
        assert f"soup: {name} is not read, so its packages are matched to no SOUP item and asked of no CVE " \
               "database; list them in soup-sources.yaml" in warnings, warnings


def test_a_lockfile_not_read_is_not_named_once_the_sources_are_given(project: Path) -> None:
    (project / "Cargo.lock").write_text("[[package]]\nname = \"serde\"\nversion = \"1.0.0\"\n")
    manifest = _manifest(project / "web", **{"left-pad": "1.3.0"})

    warnings = _verify_soup(project, "--dependency-file", str(manifest))["warnings"]

    assert not any("Cargo.lock" in w for w in warnings), warnings
