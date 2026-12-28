"""`build release`: a release ships only what the gates still pass, and records what it shipped (SRS-043 to SRS-050, SRS-083)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from importlib import metadata
from pathlib import Path

import yaml

from medharness.validation.case import Case, check, invoke
from medharness.validation.project import commit_base, edit, git, init_repo, item_path, junit, scaffolded, starter, verify_the_starter

CLOSED = {"status": "completed", "implementation_notes": "Scale the dose by the calibration factor.",
          "affected_risk_items": [], "affected_items": ["SRS-001"]}


def releasable(root: Path) -> None:
    """The starter with CR-001 properly closed over SRS-001, and a JUnit that verifies every requirement."""
    starter(root, "Release")
    edit(root, "CR-001", **CLOSED)


def placeholder_starter(root: Path) -> None:
    scaffolded(root, "Release")
    verify_the_starter(root / "DHF", root / "results")
    edit(root, "CR-001", **CLOSED)


def _release(root: Path, *args: str, version: str = "1.0.0", results: Path | None = None,
             env: dict[str, str] | None = None) -> tuple[int, dict, str]:
    return invoke(root, "build", "release", "--release", version, "--out-dir", str(root / "out" / version),
                  "--junit", str(results or root / "results" / "junit.xml"), *args, env=env)


def _refused(root: Path, *needles: str, args: tuple[str, ...] = (), results: Path | None = None,
             version: str = "1.0.0") -> dict:
    code, report, _ = _release(root, *args, version=version, results=results)
    check(code == 1 and report["errors"] and report["rel_id"] is None,
          f"exited {code}, rel_id {report.get('rel_id')}: {report.get('errors')}")
    for needle in needles:
        check(any(needle in e for e in report["errors"]), f"no error says {needle!r}: {report['errors']}")
    return report


def _released(root: Path, *args: str, version: str = "1.0.0", env: dict[str, str] | None = None) -> dict:
    code, report, _ = _release(root, *args, version=version, env=env)
    check(code == 0 and report["errors"] == [], f"exited {code}: {report.get('errors')}")
    return report


def _rels(root: Path) -> list[str]:
    return sorted(p.stem for p in (root / "DHF" / "items").rglob("REL-*.yaml"))


def _nothing_recorded(root: Path) -> None:
    check(_rels(root) == ["REL-001"], f"a REL was recorded for a failed release: {_rels(root)}")
    check(not (root / "DHF" / "releases").exists(), "DHF/releases was written for a failed release")


# --- SRS-043: the DHF must pass verify dhf --strict ----------------------------------------------

def dangling_link_blocks_the_release(root: Path) -> None:
    edit(root, "RCM-001", mitigates=["RISK-404"])
    _refused(root, "RISK-404", args=("--write",))
    _nothing_recorded(root)


def placeholder_starter_cannot_be_released(root: Path) -> None:
    _refused(root, "placeholder text")


def coverage_gap_blocks_the_release(root: Path) -> None:
    item_path(root, "SWDD-001").unlink()
    _refused(root, "coverage: 1 SRS has no SWDD", args=("--write",))
    _nothing_recorded(root)


# --- SRS-044: every included CR must be completed and still close --------------------------------

def unfinished_cr_blocks_the_release(root: Path) -> None:
    for state in ("design", "develop", "cancelled", "rejected"):
        edit(root, "CR-001", status=state)
        _refused(root, f"CR-001: CR is in state '{state}'", args=("--cr", "CR-001"))


def missing_cr_blocks_the_release(root: Path) -> None:
    _refused(root, "CR-404: CR not found", args=("--cr", "CR-404"))


def cr_completed_by_hand_blocks_the_release(root: Path) -> None:
    edit(root, "CR-001", status="completed", implementation_notes=None, affected_risk_items=None)
    report = _refused(root, args=("--write",))
    check(any(e.startswith("CR-001:") and "implementation_notes" in e for e in report["errors"]),
          f"the closure findings are not reported: {report['errors']}")
    _nothing_recorded(root)
    edit(root, "CR-001", **CLOSED)
    check(_released(root)["cr_ids"] == ["CR-001"], "a properly closed CR is not released")


def _cr(root: Path, uid: str, **fields) -> None:
    source = item_path(root, "CR-001")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data.update({"id": uid, "title": uid, **fields})
    (source.parent / f"{uid}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def default_crs_are_the_unreleased_completed_ones(root: Path) -> None:
    _cr(root, "CR-003")
    _cr(root, "CR-002")
    _cr(root, "CR-004", status="develop")
    edit(root, "REL-001", included_items=["CR-002"])
    cr_ids = _released(root)["cr_ids"]
    check(cr_ids == ["CR-001", "CR-003"], f"included {cr_ids}, not the completed CRs no REL lists, sorted")


# --- SRS-045: open defects need a rationale ------------------------------------------------------

def unassessed_defect_blocks_the_release(root: Path) -> None:
    edit(root, "DEF-001", status="open")
    _refused(root, "DEF-001: is unresolved (state 'open') and has no release_rationale", args=("--write",))
    _nothing_recorded(root)


def one_unassessed_among_several(root: Path) -> None:
    edit(root, "DEF-001", status="open", release_rationale="Cosmetic.")
    for uid in ("DEF-002", "DEF-003"):
        source = item_path(root, "DEF-001")
        (source.parent / f"{uid}.yaml").write_text(source.read_text(encoding="utf-8").replace("DEF-001", uid), encoding="utf-8")
    edit(root, "DEF-003", release_rationale=None)
    report = _refused(root, "DEF-003: is unresolved")
    check(not any(e.startswith(("DEF-001", "DEF-002")) for e in report["errors"]), f"assessed defects blamed: {report['errors']}")


def which_states_are_anomalies(root: Path) -> None:
    for state in ("resolved", "closed", "cancelled"):
        edit(root, "DEF-001", status=state)
        _released(root)
    for state in ("draft", "open", "in_progress", None):
        edit(root, "DEF-001", status=state)
        _refused(root, "DEF-001: is unresolved")


def assessed_defect_is_carried_as_an_anomaly(root: Path) -> None:
    edit(root, "DEF-001", status="open", release_rationale="Cosmetic; no effect on the dose.")
    report = _released(root, "--write")
    baseline = json.loads((root / "out" / "1.0.0" / "release-baseline.json").read_text(encoding="utf-8"))
    rel = yaml.safe_load(item_path(root, report["rel_id"]).read_text(encoding="utf-8"))
    for where, anomalies in (("baseline", baseline["known_anomalies"]), ("REL item", rel["known_anomalies"])):
        check([(a["defect"], a["rationale"]) for a in anomalies] == [("DEF-001", "Cosmetic; no effect on the dose.")],
              f"the {where} carries {anomalies}")


# --- SRS-046: the JUnit must verify every requirement --------------------------------------------

def unverified_requirement_blocks_the_release(root: Path) -> None:
    partial = junit(root / "results" / "partial.xml", ("test_others", "CRS-001,SYS-001", "passed"))
    report = _refused(root, results=partial)
    check(any("covered by a passing test" in e for e in report["errors"]), f"no test-coverage finding: {report['errors']}")


def verified_requirements_release(root: Path) -> None:
    _released(root)


def junit_is_required(root: Path) -> None:
    code, _, stderr = invoke(root, "build", "release", "--release", "1.0.0", "--out-dir", str(root / "out"))
    check(code == 2 and "--junit" in stderr, f"exited {code}; stderr: {stderr[-300:]!r}")


# --- SRS-047: --write records the release only when it passed ------------------------------------

def written_release_is_a_draft_with_its_records(root: Path) -> None:
    report = _released(root, "--write")
    rel = yaml.safe_load(item_path(root, report["rel_id"]).read_text(encoding="utf-8"))
    check(rel["status"] == "draft", f"the REL is {rel['status']!r}, not draft")
    for name in ("manifest.yaml", "changes.md"):
        check((root / "DHF" / "releases" / "1.0.0" / name).is_file(), f"{name} was not written")


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {str(p.relative_to(directory)): p.read_bytes() for p in sorted(directory.rglob("*")) if p.is_file()}


def dry_run_leaves_the_dhf_alone(root: Path) -> None:
    before = _snapshot(root / "DHF")
    _released(root)
    check(_snapshot(root / "DHF") == before, "a dry run changed the DHF")
    check((root / "out" / "1.0.0" / "release-baseline.json").is_file(), "the dry run wrote nothing to --out-dir")


def _changes(root: Path, version: str) -> str:
    return (root / "DHF" / "releases" / version / "changes.md").read_text(encoding="utf-8")


def first_release_adds_everything(root: Path) -> None:
    _released(root, "--write")
    changes = _changes(root, "1.0.0")
    check("first release, so every item is added" in changes and "## SRS\n\nAdded (1)\n\n- SRS-001 (CR-001)\n" in changes,
          f"changes.md:\n{changes[:600]}")
    check("Modified" not in changes and "Removed" not in changes, "the first release lists modified or removed items")


def later_release_lists_what_changed(root: Path) -> None:
    _released(root, "--write")
    edit(root, "SRS-001", content="Changed after the first release.")
    edit(root, "SYS-001", content="Also changed, but no CR lists it.")
    _released(root, "--write", "--cr", "CR-001", version="1.1.0")
    changes = _changes(root, "1.1.0")
    for expected in ("Compared with release 1.0.0.", "## SRS\n\nModified (1)\n\n- SRS-001 (CR-001)\n",
                     "## SYS\n\nModified (1)\n\n- SYS-001\n", "## SWDD\n\nNo changes.\n"):
        check(expected in changes, f"changes.md lacks {expected!r}:\n{changes[:800]}")


def removed_item_is_listed(root: Path) -> None:
    source = item_path(root, "SOUP-001")
    extra = source.with_name("SOUP-002.yaml")
    extra.write_text(source.read_text(encoding="utf-8").replace("SOUP-001", "SOUP-002"), encoding="utf-8")
    _released(root, "--write")
    extra.unlink()
    _released(root, "--write", "--cr", "CR-001", version="1.1.0")
    check("## SOUP\n\nRemoved (1)\n\n- SOUP-002\n" in _changes(root, "1.1.0"), "SOUP-002 is not listed as removed")


def rerun_of_a_draft_rewrites_its_rel(root: Path) -> None:
    first = _released(root, "--write")
    edit(root, "SRS-001", content="A late fix.")
    again = _released(root, "--write")
    check(_rels(root) == ["REL-001", first["rel_id"]], f"a rerun recorded another REL: {_rels(root)}")
    check(again["rel_id"] == first["rel_id"] and again["cr_ids"] == ["CR-001"], f"rerun answered {again['rel_id']}, {again['cr_ids']}")
    rel = yaml.safe_load(item_path(root, first["rel_id"]).read_text(encoding="utf-8"))
    check(rel["included_items"] == ["CR-001"], f"the REL lists {rel['included_items']}")
    check("SRS-001 (CR-001)" in _changes(root, "1.0.0"), "changes.md lost the CR")


def rerun_past_draft_is_refused(root: Path) -> None:
    first = _released(root, "--write")
    code, _, err = invoke(root, "item", "transition", first["rel_id"], "approved")
    check(code == 0, f"the REL could not be approved: {err[-400:]}")
    before = _rels(root)
    report = _refused(root, f"already recorded as {first['rel_id']}, which is 'approved'", "new version", args=("--write",))
    check(_rels(root) == before, f"a REL was recorded: {_rels(root)}")
    check(report["rel_id"] is None, f"rel_id {report['rel_id']}")


# --- SRS-083: a change the release's CRs do not account for is named ----------------------------

def _unfinished_cr(root: Path, uid: str = "CR-002", status: str = "design", affected: tuple[str, ...] = ("SYS-001",)) -> None:
    source = item_path(root, "CR-001")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data.update(id=uid, status=status, affected_items=list(affected))
    source.with_name(f"{uid}.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def unfinished_crs_change_blocks_the_release(root: Path) -> None:
    _released(root, "--write")
    _unfinished_cr(root)
    edit(root, "SYS-001", content="Changed for CR-002, which is still in design.")
    before = _rels(root)
    _refused(root, "CR-002: is 'design' and not in release 1.1.0, yet SYS-001 changed since release 1.0.0",
             args=("--write", "--cr", "CR-001"), version="1.1.0")
    check(_rels(root) == before, f"a REL was recorded: {_rels(root)}")


def change_no_cr_lists_is_a_warning(root: Path) -> None:
    _released(root, "--write")
    edit(root, "SYS-001", content="Changed, and no CR lists it.")
    _unfinished_cr(root, "CR-003", status="completed", affected=("SRS-001",))
    _unfinished_cr(root, "CR-004", status="new", affected=())
    report = _released(root, "--write", "--cr", "CR-001", version="1.1.0")
    check("SYS-001: changed since release 1.0.0, but no CR in release 1.1.0 lists it." in report["warnings"],
          f"warnings: {report['warnings']}")
    records = [w for w in report["warnings"] if w.startswith(("CR-003:", "CR-004:"))]
    check(not records, f"a CR record new since the last release is reported as an unlisted change: {records}")


def code_between_releases(root: Path) -> None:
    """Release 1.0.0 recorded and committed, with MODULE-001 owning src/."""
    releasable(root)
    edit(root, "MODULE-001", paths=["src/"])
    (root / "src").mkdir()
    (root / "src" / "dose.py").write_text("DOSE = 1\n", encoding="utf-8")
    (root / ".gitignore").write_text("out/\n", encoding="utf-8")
    commit_base(root, "release")
    _released(root, "--write")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "Release 1.0.0")


def code_no_cr_lists_is_a_warning(root: Path) -> None:
    def warned() -> list[str]:
        return [w for w in _released(root, version="1.1.0")["warnings"] if w.startswith("code: ")]

    check(warned() == [], f"nothing changed, yet: {warned()}")
    (root / "src" / "dose.py").write_text("DOSE = 2\n", encoding="utf-8")
    git(root, "commit", "-qam", "hotfix")
    check(len(warned()) == 1 and all(part in warned()[0] for part in ("src/dose.py", "release 1.0.0", "SRS-001", "SWDD-001")),
          f"warnings: {warned()}")


def first_release_warns_of_unfinished_crs(root: Path) -> None:
    _unfinished_cr(root)
    report = _released(root)
    check(any(w.startswith("CR-002: is 'design' and not in release 1.0.0, yet the items it lists are in it (SYS-001)")
              for w in report["warnings"]), f"warnings: {report['warnings']}")


# --- SRS-048: a failing release writes evidence, not records -------------------------------------

def failing_release_records_nothing(root: Path) -> None:
    edit(root, "CR-001", status="design")
    _refused(root, args=("--cr", "CR-001", "--write"))
    _nothing_recorded(root)


def failing_release_writes_its_evidence(root: Path) -> None:
    edit(root, "CR-001", status="design")
    report = _refused(root, args=("--cr", "CR-001", "--write"))
    check((root / "out" / "1.0.0" / "evidence-manifest.json").is_file(), "evidence-manifest.json is missing")
    check(any(a.startswith("specifications/SRS_Specification_") for a in report["files"]),
          f"no specification in {report['files']}")


def refused_bundle_says_so(root: Path) -> None:
    edit(root, "CR-001", status="design")
    report = _refused(root, args=("--cr", "CR-001"))
    out = root / "out" / "1.0.0"
    summary = json.loads((out / "evidence-summary.json").read_text(encoding="utf-8"))
    check(summary["passed"] is False and summary["errors"] == report["errors"],
          f"the summary of a refused release says passed={summary['passed']}, errors={summary['errors']}")
    check("RELEASE-REFUSED.txt" in report["files"], f"no RELEASE-REFUSED.txt in {report['files']}")
    check(all(e in (out / "RELEASE-REFUSED.txt").read_text(encoding="utf-8") for e in report["errors"]),
          "RELEASE-REFUSED.txt does not list every error")
    edit(root, "CR-001", **CLOSED)
    released = _released(root)
    summary = json.loads((out / "evidence-summary.json").read_text(encoding="utf-8"))
    check(summary["passed"] is True and summary["errors"] == [], f"the summary of a release says {summary['passed']}")
    check(not (out / "RELEASE-REFUSED.txt").exists() and "RELEASE-REFUSED.txt" not in released["files"],
          "a release that passed on a rerun still carries RELEASE-REFUSED.txt")


def bundle_names_no_absolute_path(root: Path) -> None:
    _released(root)
    out = root / "out" / "1.0.0"
    for name in ("evidence-summary.json", "evidence-manifest.json"):
        text = (out / name).read_text(encoding="utf-8")
        check(str(root.resolve()) not in text and str(root) not in text, f"{name} names a path on this machine")


def manifest_hashes_the_test_results(root: Path) -> None:
    _released(root)
    out = root / "out" / "1.0.0"
    manifest = json.loads((out / "evidence-manifest.json").read_text(encoding="utf-8"))
    hashes = {f["path"]: f["sha256"] for f in manifest["files"]}
    check("test-results/junit.xml" in hashes, f"the test results are not in the manifest: {sorted(hashes)[:6]}")
    check(hashes["test-results/junit.xml"] == hashlib.sha256((root / "results" / "junit.xml").read_bytes()).hexdigest(),
          "the manifest's hash of the test results is not the hash of the file the release was given")
    summary = json.loads((out / "evidence-summary.json").read_text(encoding="utf-8"))
    check(summary["artifacts"]["junit_files"] == ["test-results/junit.xml"],
          f"the summary names {summary['artifacts']['junit_files']}")


def baseline_names_the_build(root: Path) -> None:
    init_repo(root)
    git(root, "config", "user.email", "validation@medharness.invalid")
    git(root, "config", "user.name", "validation")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    _released(root)
    out = root / "out" / "1.0.0"
    baseline = json.loads((out / "release-baseline.json").read_text(encoding="utf-8"))
    check(baseline["commit_sha"] == head, f"the baseline names commit {baseline['commit_sha']!r}, not {head!r}")
    check(baseline["medharness_version"] == metadata.version("medharness"),
          f"the baseline names tool version {baseline['medharness_version']!r}")
    sbom = json.loads((out / "sbom.cdx.json").read_text(encoding="utf-8"))
    check(sbom["metadata"]["component"].get("version") == "1.0.0", f"the SBOM subject: {sbom['metadata']['component']}")


# --- SRS-049: the manifest leaves the release records out ----------------------------------------

def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _digest(pairs) -> str:
    return "sha256:" + hashlib.sha256("\n".join(f"{u}:{h}" for u, h in sorted(pairs)).encode()).hexdigest()


def manifest_hashes_everything_but_releases(root: Path) -> None:
    _released(root, "--write")
    manifest = yaml.safe_load((root / "DHF" / "releases" / "1.0.0" / "manifest.yaml").read_text(encoding="utf-8"))
    items = {p.stem: _sha(p) for p in (root / "DHF" / "items").rglob("*.yaml")}
    content = [(uid, h) for uid, h in items.items() if not uid.startswith("REL-")]
    check(manifest["dhf_hash"] == _digest(content), "dhf_hash is not the digest of every item but the REL items")
    srs = manifest["documents"]["SRS"]
    check(srs["items"] == [{"id": "SRS-001", "hash": items["SRS-001"]}] and srs["hash"] == _digest([("SRS-001", items["SRS-001"])]),
          f"the SRS document is hashed wrongly: {srs}")
    check("REL" not in manifest["documents"], "REL is among the documents")


def manifest_names_the_commit(root: Path) -> None:
    init_repo(root)
    git(root, "config", "user.email", "validation@medharness.invalid")
    git(root, "config", "user.name", "validation")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    _released(root, "--write")
    manifest = yaml.safe_load((root / "DHF" / "releases" / "1.0.0" / "manifest.yaml").read_text(encoding="utf-8"))
    check(manifest.get("commit") == head, f"the manifest names commit {manifest.get('commit')!r}, not {head!r}")


def manifest_without_approvers(root: Path) -> None:
    _released(root, "--write")
    manifest = yaml.safe_load((root / "DHF" / "releases" / "1.0.0" / "manifest.yaml").read_text(encoding="utf-8"))
    check(manifest["approvers_hash"] is None, f"approvers_hash is {manifest['approvers_hash']!r} without an approvers list")


# --- SRS-086: the evidence under the signatures, and the run that built it -----------------------

_ACTIONS = {"GITHUB_ACTIONS": "true", "GITHUB_SERVER_URL": "https://github.example", "GITHUB_REPOSITORY": "acme/device",
            "GITHUB_RUN_ID": "4242", "GITHUB_RUN_ATTEMPT": "2"}
_NO_ACTIONS = {name: None for name in _ACTIONS}


def manifest_hashes_the_evidence(root: Path) -> None:
    _released(root, "--write", env=_NO_ACTIONS)
    manifest = yaml.safe_load((root / "DHF" / "releases" / "1.0.0" / "manifest.yaml").read_text(encoding="utf-8"))
    evidence = (root / "out" / "1.0.0" / "evidence-manifest.json").read_bytes()
    want = "sha256:" + hashlib.sha256(evidence).hexdigest()
    check(manifest.get("evidence_hash") == want, f"evidence_hash is {manifest.get('evidence_hash')!r}, not {want!r}")


def _ci_runs(root: Path) -> tuple[object, object, str]:
    out = root / "out" / "1.0.0"
    summary = json.loads((out / "evidence-summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((out / "evidence-manifest.json").read_text(encoding="utf-8"))
    return summary.get("ci_run"), manifest.get("ci_run"), (out / "README.md").read_text(encoding="utf-8")


def bundle_names_the_ci_run(root: Path) -> None:
    _released(root, env=_ACTIONS)
    url = "https://github.example/acme/device/actions/runs/4242/attempts/2"
    summary, manifest, readme = _ci_runs(root)
    check(summary == manifest == url, f"ci_run is {summary!r} and {manifest!r}, not {url!r}")
    check(f"- CI run: {url}" in readme, "the README does not name the run")


def bundle_outside_actions_names_no_run(root: Path) -> None:
    _released(root, env=_NO_ACTIONS)
    summary, manifest, readme = _ci_runs(root)
    check(summary is None and manifest is None, f"ci_run is {summary!r} and {manifest!r} outside GitHub Actions")
    check("- CI run: none (not built in GitHub Actions)" in readme, "the README does not say no run built it")


# --- SRS-050: the software BOM -------------------------------------------------------------------

def unreadable_manifest_is_named(root: Path) -> None:
    (root / "deps.lock").write_text("not a manifest\n", encoding="utf-8")
    _refused(root, f"{root / 'deps.lock'}: unsupported manifest format for the BOM", args=("--dependency-file", str(root / "deps.lock")))


def malformed_package_json_is_a_parse_failure(root: Path) -> None:
    (root / "package.json").write_text("{not json", encoding="utf-8")
    report = _refused(root, f"{root / 'package.json'}: the BOM manifest could not be parsed", args=("--dependency-file", str(root / "package.json")))
    check(not any("Unsupported" in e for e in report["errors"]), f"reported as unsupported: {report['errors']}")


def bom_lists_soup_and_packages(root: Path) -> None:
    (root / "package.json").write_text(json.dumps({"name": "app", "version": "1.0.0", "dependencies": {"left-pad": "1.3.0"}}),
                                       encoding="utf-8")
    _released(root, "--dependency-file", str(root / "package.json"))
    bom = json.loads((root / "out" / "1.0.0" / "software-bom.json").read_text(encoding="utf-8"))
    check([s["id"] for s in bom["dhf_soup"]] == ["SOUP-001"], f"dhf_soup: {bom['dhf_soup']}")
    check([(p["name"], p["version"]) for p in bom["manifest_packages"]] == [("left-pad", "1.3.0")],
          f"manifest_packages: {bom['manifest_packages']}")


def _baseline(root: Path) -> dict:
    return json.loads((root / "out" / "1.0.0" / "release-baseline.json").read_text(encoding="utf-8"))


def _index_rows(out: Path) -> list[str]:
    return [line.split("`")[1] for line in (out / "README.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("| `")]


def bundle_has_an_index(root: Path) -> None:
    commit_base(root)
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    _released(root)
    out = root / "out" / "1.0.0"
    text = (out / "README.md").read_text(encoding="utf-8")
    for expected in ("# Release 1.0.0", f"Commit: {head}", "Verdict: Passed.", f"MedHarness: {metadata.version('medharness')}"):
        check(expected in text, f"README.md lacks {expected!r}:\n{text[:500]}")
    rows = _index_rows(out)
    check("specifications/" in rows and "evidence-manifest.json" in rows and "RELEASE-REFUSED.txt" not in rows,
          f"the index lists {rows}")
    manifest = json.loads((out / "evidence-manifest.json").read_text(encoding="utf-8"))
    hashes = {f["path"]: f["sha256"] for f in manifest["files"]}
    check(hashes.get("README.md") == hashlib.sha256((out / "README.md").read_bytes()).hexdigest(),
          "the manifest does not hash README.md")
    edit(root, "CR-001", status="design")
    _refused(root, args=("--cr", "CR-001"))
    text = (out / "README.md").read_text(encoding="utf-8")
    check("Verdict: Refused." in text and "`RELEASE-REFUSED.txt`" in text and "RELEASE-REFUSED.txt" in _index_rows(out),
          f"the index of a refused bundle does not say so:\n{text[:600]}")


def every_file_of_the_bundle_is_described(root: Path) -> None:
    out = root / "out" / "1.0.0"
    _released(root)
    edit(root, "CR-001", status="design")
    _refused(root, args=("--cr", "CR-001"))
    for state in ("refused", "passed"):
        names = {p.name + ("/" if p.is_dir() else "") for p in out.iterdir()} - {"README.md"}
        undescribed = names - set(_index_rows(out))
        check(not undescribed, f"the bundle of a {state} release has files no row of the index describes: {sorted(undescribed)}")
        edit(root, "CR-001", **CLOSED)
        _released(root)


# --- SRS-078: the evidence is of the commit it names ---------------------------------------------

def dirty_tree_blocks_the_written_release(root: Path) -> None:
    commit_base(root)
    edit(root, "SRS-001", content="Changed after the commit.")
    report = _refused(root, "branch: uncommitted changes, so the evidence would not be of commit", args=("--write",))
    check(any("SRS-001.yaml" in e for e in report["errors"]), f"the changed file is not named: {report['errors']}")
    _nothing_recorded(root)
    git(root, "checkout", "--", ".")
    (root / "DHF" / "notes.txt").write_text("not committed\n", encoding="utf-8")
    _refused(root, "notes.txt", args=("--write",))
    _nothing_recorded(root)
    (root / "DHF" / "notes.txt").unlink()
    check(_released(root, "--write")["rel_id"], "a clean tree did not record the release")


def what_the_release_itself_writes_is_not_dirt(root: Path) -> None:
    commit_base(root)
    (root / "scratch.txt").write_text("not the DHF\n", encoding="utf-8")
    _released(root)
    report = _released(root)
    check(_baseline(root)["tree_clean"] is True and not any(w.startswith("branch:") for w in report["warnings"]),
          f"untracked files outside the DHF, and the bundle of the first run, counted: {report['warnings']}")


def dry_run_on_a_dirty_tree_warns(root: Path) -> None:
    commit_base(root)
    report = _released(root)
    check(_baseline(root)["tree_clean"] is True and not any(w.startswith("branch:") for w in report["warnings"]),
          f"a clean tree: tree_clean {_baseline(root)['tree_clean']}, warnings {report['warnings']}")
    edit(root, "SRS-001", content="Changed after the commit.")
    report = _released(root)
    check(any(w.startswith("branch: uncommitted changes, so this evidence is not of commit") for w in report["warnings"]),
          f"a dirty dry run does not warn: {report['warnings']}")
    check(_baseline(root)["tree_clean"] is False, f"tree_clean is {_baseline(root)['tree_clean']!r}")


def outside_a_repository_the_tree_is_unknown(root: Path) -> None:
    report = _released(root)
    check(any(w.startswith("branch: not a git repository") for w in report["warnings"]), f"warnings: {report['warnings']}")
    check(_baseline(root)["tree_clean"] is None, f"tree_clean is {_baseline(root)['tree_clean']!r}")


def _tag_event(ref: str) -> dict[str, str]:
    return {"GITHUB_REF_TYPE": "tag", "GITHUB_REF": ref}


def tag_event_warns_when_head_is_not_the_tag(root: Path) -> None:
    commit_base(root)
    git(root, "tag", "-a", "v1.0.0", "-m", "release")
    edit(root, "SRS-001", content="Changed after the tag.")
    git(root, "commit", "-qam", "after the tag")
    report = _released(root, env=_tag_event("refs/tags/v1.0.0"))
    check(any(w.startswith("branch: HEAD is ") and "tag v1.0.0 points at" in w for w in report["warnings"]),
          f"warnings: {report['warnings']}")
    git(root, "checkout", "-q", "v1.0.0")
    check(not any("points at" in w for w in _released(root, env=_tag_event("refs/tags/v1.0.0"))["warnings"]),
          "HEAD at the tag still warns")
    check(any("v9.9.9 points at could not be read" in w
              for w in _released(root, env=_tag_event("refs/tags/v9.9.9"))["warnings"]),
          "an unreadable tag is not named")
    check(not any("points at" in w for w in _released(root)["warnings"]), "a run outside a tag event warns about a tag")


CASES = [
    Case("dangling_link_blocks_the_release", "SRS-043", ("T1",), releasable, dangling_link_blocks_the_release, tools=()),
    Case("placeholder_starter_cannot_be_released", "SRS-043", ("T2",), placeholder_starter,
         placeholder_starter_cannot_be_released, tools=()),
    Case("coverage_gap_blocks_the_release", "SRS-043", ("T3",), releasable, coverage_gap_blocks_the_release, tools=()),
    Case("unfinished_cr_blocks_the_release", "SRS-044", ("T1",), releasable, unfinished_cr_blocks_the_release, tools=()),
    Case("missing_cr_blocks_the_release", "SRS-044", ("T2",), releasable, missing_cr_blocks_the_release, tools=()),
    Case("cr_completed_by_hand_blocks_the_release", "SRS-044", ("T3",), releasable,
         cr_completed_by_hand_blocks_the_release, tools=()),
    Case("default_crs_are_the_unreleased_completed_ones", "SRS-044", ("T4",), releasable,
         default_crs_are_the_unreleased_completed_ones, tools=()),
    Case("unassessed_defect_blocks_the_release", "SRS-045", ("T1",), releasable, unassessed_defect_blocks_the_release, tools=()),
    Case("one_unassessed_among_several", "SRS-045", ("T2",), releasable, one_unassessed_among_several, tools=()),
    Case("which_states_are_anomalies", "SRS-045", ("T3",), releasable, which_states_are_anomalies, tools=()),
    Case("assessed_defect_is_carried_as_an_anomaly", "SRS-045", ("T4",), releasable,
         assessed_defect_is_carried_as_an_anomaly, tools=()),
    Case("unverified_requirement_blocks_the_release", "SRS-046", ("T1",), releasable,
         unverified_requirement_blocks_the_release, tools=()),
    Case("verified_requirements_release", "SRS-046", ("T2",), releasable, verified_requirements_release, tools=()),
    Case("junit_is_required", "SRS-046", ("T3",), releasable, junit_is_required, tools=()),
    Case("written_release_is_a_draft_with_its_records", "SRS-047", ("T1",), releasable,
         written_release_is_a_draft_with_its_records, tools=()),
    Case("dry_run_leaves_the_dhf_alone", "SRS-047", ("T2",), releasable, dry_run_leaves_the_dhf_alone, tools=()),
    Case("first_release_adds_everything", "SRS-047", ("T3",), releasable, first_release_adds_everything, tools=()),
    Case("later_release_lists_what_changed", "SRS-047", ("T4",), releasable, later_release_lists_what_changed, tools=()),
    Case("removed_item_is_listed", "SRS-047", ("T5",), releasable, removed_item_is_listed, tools=()),
    Case("rerun_of_a_draft_rewrites_its_rel", "SRS-047", ("T6",), releasable, rerun_of_a_draft_rewrites_its_rel, tools=()),
    Case("rerun_past_draft_is_refused", "SRS-047", ("T7",), releasable, rerun_past_draft_is_refused, tools=()),
    Case("unfinished_crs_change_blocks_the_release", "SRS-083", ("T1",), releasable,
         unfinished_crs_change_blocks_the_release, tools=()),
    Case("change_no_cr_lists_is_a_warning", "SRS-083", ("T2",), releasable, change_no_cr_lists_is_a_warning, tools=()),
    Case("code_no_cr_lists_is_a_warning", "SRS-083", ("T4",), code_between_releases, code_no_cr_lists_is_a_warning),
    Case("first_release_warns_of_unfinished_crs", "SRS-083", ("T3",), releasable, first_release_warns_of_unfinished_crs,
         tools=()),
    Case("failing_release_records_nothing", "SRS-048", ("T1",), releasable, failing_release_records_nothing, tools=()),
    Case("failing_release_writes_its_evidence", "SRS-048", ("T2",), releasable, failing_release_writes_its_evidence, tools=()),
    Case("manifest_hashes_the_test_results", "SRS-048", ("T3",), releasable, manifest_hashes_the_test_results, tools=()),
    Case("baseline_names_the_build", "SRS-048", ("T4",), releasable, baseline_names_the_build, tools=("git",)),
    Case("refused_bundle_says_so", "SRS-048", ("T5",), releasable, refused_bundle_says_so, tools=()),
    Case("bundle_names_no_absolute_path", "SRS-048", ("T6",), releasable, bundle_names_no_absolute_path, tools=()),
    Case("bundle_has_an_index", "SRS-048", ("T7",), releasable, bundle_has_an_index, tools=("git",)),
    Case("every_file_of_the_bundle_is_described", "SRS-048", ("T8",), releasable, every_file_of_the_bundle_is_described,
         tools=()),
    Case("dirty_tree_blocks_the_written_release", "SRS-078", ("T1",), releasable, dirty_tree_blocks_the_written_release),
    Case("what_the_release_itself_writes_is_not_dirt", "SRS-078", ("T2",), releasable, what_the_release_itself_writes_is_not_dirt),
    Case("dry_run_on_a_dirty_tree_warns", "SRS-078", ("T3",), releasable, dry_run_on_a_dirty_tree_warns),
    Case("outside_a_repository_the_tree_is_unknown", "SRS-078", ("T4",), releasable,
         outside_a_repository_the_tree_is_unknown, tools=()),
    Case("tag_event_warns_when_head_is_not_the_tag", "SRS-078", ("T5",), releasable, tag_event_warns_when_head_is_not_the_tag),
    Case("manifest_hashes_everything_but_releases", "SRS-049", ("T1",), releasable,
         manifest_hashes_everything_but_releases, tools=()),
    Case("manifest_names_the_commit", "SRS-049", ("T3",), releasable, manifest_names_the_commit, tools=("git",)),
    Case("manifest_without_approvers", "SRS-049", ("T2",), releasable, manifest_without_approvers, tools=()),
    Case("manifest_hashes_the_evidence", "SRS-086", ("T1",), releasable, manifest_hashes_the_evidence, tools=()),
    Case("bundle_names_the_ci_run", "SRS-086", ("T2",), releasable, bundle_names_the_ci_run, tools=()),
    Case("bundle_outside_actions_names_no_run", "SRS-086", ("T3",), releasable, bundle_outside_actions_names_no_run,
         tools=()),
    Case("unreadable_manifest_is_named", "SRS-050", ("T1",), releasable, unreadable_manifest_is_named, tools=()),
    Case("malformed_package_json_is_a_parse_failure", "SRS-050", ("T2",), releasable,
         malformed_package_json_is_a_parse_failure, tools=()),
    Case("bom_lists_soup_and_packages", "SRS-050", ("T3",), releasable, bom_lists_soup_and_packages, tools=()),
]
