"""Everything one release needs, built in one pass — IEC 62304 §9.

`build_release` runs the checks (`services/verify_release.py` and the other
`verify_*` gates), writes the baseline, the software BOM, the SBOM and the
evidence bundle — specifications, plans, traceability reports, a hashed
manifest — to one directory, and, only when all of that passed, records the
REL item. What makes a release unfit is judged in `verify_release`; this module
only builds.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import click

from dhfkit.approvers import approvers_path
from dhfkit.lifecycle import get_initial_state
from dhfkit.store import open_store
from medharness.services import bundle_index, git
from medharness.services.approval import ApprovalError
from medharness.services.release_manifest import EVIDENCE_MANIFEST, write_release_files
from medharness.services.soup_sync import _KNOWN_MANIFESTS, _dispatch_parser, without_resolved_ranges
from medharness.services.traceability import coverage_matrices
from medharness.services.verify_release import (
    RELEASABLE_STATE,
    known_anomalies,
    still_closed,
    unfinished_changes,
    unreleasable_crs,
)


# ---------------------------------------------------------------------------
# Evidence files: specifications, plans, traceability reports, the manifest
# ---------------------------------------------------------------------------

class _MissingPDFDeps(RuntimeError):
    """Raised when WeasyPrint or its native libraries are not available."""


def write_traceability_report(adapter, doc_types: tuple[str, ...], output: Path,
                                junit_paths: tuple[str, ...] = (), version: str | None = None) -> dict:
    from medharness.services.traceability_report import traceability_report

    matrix = traceability_report(adapter.list_items(), adapter.list_item_types(),
                                 list(doc_types), adapter.config, [Path(p) for p in junit_paths])
    output.parent.mkdir(parents=True, exist_ok=True)

    json_output = output.with_suffix(".json")
    json_output.write_text(json.dumps(matrix, indent=2), encoding="utf-8")

    result: dict = {
        "path": str(json_output),
        "json_path": str(json_output),
        "rows": len(matrix["rows"]),
    }

    if output.suffix.lower() in (".pdf", ".html"):
        try:
            rendered = _render_traceability_matrix(matrix, output, adapter.page_marks(version))
        except _MissingPDFDeps as exc:
            result["pdf_skipped"] = str(exc)
        else:
            result["path"] = str(rendered)
            result[f"{output.suffix.lower()[1:]}_path"] = str(rendered)

    return result


def _render_traceability_matrix(matrix: dict, output: Path, marks: str = "") -> Path:
    """Render the matrix to ``output`` as HTML, or as PDF when it ends in .pdf.

    PDF needs WeasyPrint and its native libraries; when either is missing the
    caller degrades to the JSON matrix with a ``pdf_skipped`` reason.
    """
    import markdown as _markdown

    md = format_traceability_matrix_markdown(matrix, output.stem.replace("_", " "))
    html_body = _markdown.markdown(md, extensions=["tables", "fenced_code", "toc"])
    css_path = (
        Path(__file__).resolve().parents[2]
        / "dhfkit" / "templates" / "specs" / "styles" / "default.css"
    )
    css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    full_html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{css}</style></head><body>{marks}{html_body}</body></html>"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() != ".pdf":
        output.write_text(full_html, encoding="utf-8")
        return output
    try:
        from dhfkit.document_generation import load_weasyprint
        HTML = load_weasyprint()
    except (ImportError, OSError) as exc:
        raise _MissingPDFDeps(str(exc)) from exc
    HTML(string=full_html, base_url=str(output.parent)).write_pdf(str(output))
    return output


def format_traceability_matrix_markdown(matrix: dict, title: str = "Requirements Traceability Report") -> str:
    """Render matrix payload as a Markdown traceability matrix document."""
    columns: list[str] = matrix.get("columns") or []
    rows: list[dict] = matrix.get("rows") or []
    coverage: dict[str, list[dict]] = matrix.get("coverage") or {}

    def _esc(value) -> str:
        if value is None or value == "":
            return "—"
        return str(value).replace("\n", " ").replace("|", r"\|")

    lines: list[str] = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().isoformat(timespec='seconds')}")
    lines.append("")
    lines.append(
        "**Trace Path:** " + (" → ".join(columns) if columns else "—")
    )
    lines.append("")

    total_rows = len(rows)
    complete_rows = sum(
        1 for row in rows if columns and all(row.get(c) for c in columns)
    )
    pct = round((complete_rows / total_rows) * 100, 1) if total_rows else 0.0
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- **Total chains:** {total_rows}")
    lines.append(f"- **Complete chains:** {complete_rows} ({pct}%)")
    lines.append(f"- **Incomplete chains:** {total_rows - complete_rows}")
    lines.append("")

    lines.append("## Matrix")
    lines.append("")
    if columns and rows:
        through = any(row.get("verified_through") for row in rows)
        extra = ["Verified through"] if through else []
        lines.append("| # | " + " | ".join(columns + extra) + " | Status |")
        lines.append("|---|" + "|".join(["---"] * (len(columns) + len(extra))) + "|---|")
        for idx, row in enumerate(rows, 1):
            cells = [_esc(row.get(col)) for col in columns]
            if through:
                cells.append(_esc(", ".join(row.get("verified_through") or [])))
            status = (
                row.get("verification_status")
                or (row.get("level_statuses") or {}).get(columns[-1], "")
                or "—"
            )
            lines.append(
                f"| {idx} | " + " | ".join(cells) + f" | {_esc(status)} |"
            )
    else:
        lines.append("_No traceability data available._")
    lines.append("")

    if coverage:
        lines.append("## Coverage by Level")
        lines.append("")
        for level in sorted(coverage.keys()):
            items = coverage[level]
            verified = sum(1 for it in items if it.get("status") == "verified")
            pct_l = round((verified / len(items)) * 100, 1) if items else 0.0
            lines.append(f"### {level}")
            lines.append("")
            lines.append(f"- **Total:** {len(items)}")
            lines.append(f"- **Verified:** {verified} ({pct_l}%)")
            lines.append("")
            lines.append("| ID | Title | Status | Tests |")
            lines.append("|---|---|---|---|")
            for it in items:
                tests = ", ".join(
                    f"{t['name']} [{t['status']}]" + (f" ({', '.join(points)})" if (points := t.get("testing_points")) else "")
                    for t in it.get("tests") or []
                ) or (f"none of its own; through {', '.join(it['through'])}" if it.get("through") else "—")
                lines.append(
                    f"| {_esc(it.get('id'))} | {_esc(it.get('title') or '')} "
                    f"| {_esc(it.get('status', 'not_verified'))} | {_esc(tests)} |"
                )
            lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("*Generated by MedHarness*")
    return "\n".join(lines)


def _generate_specification_artifacts(adapter, out_dir: Path,
                                      doc_types: tuple[str, ...],
                                      doc_format: str, version: str, notice: str) -> list[dict]:
    # Rendered straight into out_dir: evidence is a copy of the DHF's state,
    # and producing it must not change the DHF.
    spec_dir = out_dir / "specifications"
    generated = []
    for doc_type in doc_types:
        try:
            generated.append(adapter.render_spec(doc_type, doc_format, spec_dir, version, notice))
        except RuntimeError as exc:
            # Renderer unavailable (e.g. PDF without native libs) — the message
            # already says what to install, so present it rather than traceback.
            raise click.ClickException(str(exc)) from exc
    return generated


def generate_release_artifacts(
    adapter,
    out_dir: Path,
    junit_paths: list[Path],
    version: str,
    doc_format: str = "html",
    notice: str = "",
) -> dict:
    """Every specification, every plan, and a traceability report per configured matrix, into out_dir.

    The first matrix keeps the name `Requirements_Traceability_Report`; the others
    are named for their matrix. A release that shipped only the first left the
    risk-to-control chain out of its own evidence.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    specifications = _generate_specification_artifacts(
        adapter, out_dir, tuple(sorted(adapter.get_available_doc_types())), doc_format, version, notice
    )
    plans = _generate_plan_artifacts(adapter, out_dir, version, doc_format)
    traceability = [
        write_traceability_report(
            adapter,
            tuple(matrix.path),
            out_dir / "traceability" / f"{_report_stem(matrix.name, first=index == 0)}.{doc_format}",
            [str(path) for path in junit_paths],
            version,
        )
        for index, matrix in enumerate(coverage_matrices(adapter.config))
    ]
    return {
        "out_dir": str(out_dir),
        "specifications": specifications,
        "plans": plans,
        "traceability": traceability,
        "junit_files": [str(path) for path in junit_paths],
    }


def _report_stem(matrix_name: str, *, first: bool) -> str:
    if first:
        return "Requirements_Traceability_Report"
    return re.sub(r"[^A-Za-z0-9]+", "_", matrix_name).strip("_") + "_Traceability_Report"


def _generate_plan_artifacts(adapter, out_dir: Path, version: str, doc_format: str = "html") -> list[dict]:
    """Each plan rendered as the specifications are: their stylesheet, page header and footer."""
    generated = []
    for plan_id in sorted(adapter.list_documents("plans")):
        source = adapter.document_path(plan_id)
        output = out_dir / "plans" / f"{plan_id}.{doc_format}"
        try:
            adapter.render_markdown(adapter.get_document(plan_id) or "", doc_format, output, version)
        except RuntimeError as exc:
            raise click.ClickException(str(exc)) from exc
        generated.append({"source": str(source), "path": str(output)})
    return generated


def _copy_test_results(junit_paths: list[Path], out_dir: Path) -> list[str]:
    """The test results the release was judged on, copied into the bundle so the manifest hashes them.

    Returns their paths relative to *out_dir*, which is what the evidence summary names.
    """
    read: list[tuple[Path, bytes]] = []
    for index, given in enumerate(junit_paths):
        source = Path(given)
        pairs = ([(f, Path(source.name) / f.relative_to(source)) for f in sorted(source.rglob("*.xml"))]
                 if source.is_dir() else [(source, Path(source.name))])
        taken = {r for r, _ in read}
        read += [(r.with_name(f"{index}_{r.name}") if r in taken else r, f.read_bytes()) for f, r in pairs]
    # Read before clearing: a previous run's copies would be hashed as this run's evidence,
    # and --junit may point into this very folder.
    shutil.rmtree(out_dir / "test-results", ignore_errors=True)
    copied: list[str] = []
    for relative, data in read:
        target = out_dir / "test-results" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        copied.append(str(target.relative_to(out_dir)))
    return copied


def _written_at(out_dir: Path) -> dict[Path, int]:
    """When each file of *out_dir* was last written, to tell afterwards which ones this release did not write."""
    return {p: p.stat().st_mtime_ns for p in out_dir.rglob("*") if p.is_file() and not p.name.startswith(".")}


def _left_over(out_dir: Path, before: dict[Path, int], junit_paths: list[Path], version: str) -> list[str]:
    """A warning naming the files that were in *out_dir* already, and that this release neither wrote nor was given."""
    given = [Path(j).resolve() for j in junit_paths]
    # Written after this is asked, but for the SBOM, which is left as it is when its content has not changed.
    its_own = {"sbom.cdx.json", "evidence-summary.json", "RELEASE-REFUSED.txt", bundle_index.INDEX, EVIDENCE_MANIFEST}
    left = sorted(str(p.relative_to(out_dir)) for p, written in before.items()
                  if p.is_file() and p.stat().st_mtime_ns == written
                  and str(p.relative_to(out_dir)) not in its_own
                  and not any(p.resolve().is_relative_to(g) for g in given))
    if not left:
        return []
    shown = ", ".join(left[:_SHOWN]) + (f", and {len(left) - _SHOWN} more" if len(left) > _SHOWN else "")
    return [f"release {version}: {len(left)} file(s) already in {out_dir.name}/ were not written by this release, but its "
            f"evidence manifest covers them: {shown}. Build into an empty folder, or remove them and rerun, if they are not evidence."]


def _tool_version() -> str:
    try:
        from importlib.metadata import version as pkg_version

        return pkg_version("medharness")
    except Exception:  # noqa: BLE001
        return "unknown"


def _ci_run() -> str | None:
    """The GitHub Actions run building this, as a link; None outside one."""
    env = os.environ
    if env.get("GITHUB_ACTIONS") != "true" or not env.get("GITHUB_RUN_ID"):
        return None
    attempt = env.get("GITHUB_RUN_ATTEMPT")
    return (f"{env.get('GITHUB_SERVER_URL', 'https://github.com')}/{env.get('GITHUB_REPOSITORY', '')}/actions/runs/"
            f"{env['GITHUB_RUN_ID']}" + (f"/attempts/{attempt}" if attempt else ""))


def _write_index(out_dir: Path, provenance: dict, tool_version: str) -> None:
    written = {p.name + ("/" if p.is_dir() else "") for p in out_dir.iterdir() if not p.name.startswith(".")}
    top = sorted(written | {EVIDENCE_MANIFEST})
    verdict = ("Passed." if provenance["passed"]
               else "Refused. This bundle is evidence of the refusal, not of a release; see `RELEASE-REFUSED.txt`.")
    (out_dir / bundle_index.INDEX).write_text(
        f"# Release {provenance['version']}: evidence bundle\n\n"
        f"- Release: {provenance['version']}\n"
        f"- Commit: {provenance['commit_sha'] or 'none (not built in a git repository)'}\n"
        f"- CI run: {provenance['ci_run'] or 'none (not built in GitHub Actions)'}\n"
        f"- Verdict: {verdict}\n"
        f"- MedHarness: {tool_version}\n"
        f"- Generated: {provenance['generated_at']}\n\n"
        "`evidence-manifest.json` hashes every other file here, except the approval sheet, which `build approvals` adds after the signatures.\n\n"
        f"{bundle_index.render_index(top)}\n", encoding="utf-8")


def _inside(node: Any, out_dir: Path) -> Any:
    """*node* with each path under *out_dir* made relative to it: the bundle is handed to people who do not have the machine."""
    if isinstance(node, dict):
        return {k: _inside(v, out_dir) for k, v in node.items() if k != "out_dir"}
    if isinstance(node, list):
        return [_inside(v, out_dir) for v in node]
    if isinstance(node, str) and node:
        path = Path(node)
        try:
            return path.resolve().relative_to(out_dir.resolve()).as_posix()
        except (ValueError, OSError):
            return path.name if path.is_absolute() else node
    return node


def build_evidence_bundle(
    dhf_path: Path,
    out_dir: Path,
    *,
    version: str,
    junit_paths: list[Path] = (),
    doc_format: str = "html",
    checks: dict[str, dict],
    errors: list[str],
    warnings: list[str],
    before: dict[Path, int],
) -> dict[str, Any]:
    """Write the specifications, traceability and test evidence, then a manifest.

    Records the verdict it is given rather than reaching its own, so a refused release's bundle says it
    was refused. The manifest hashes every other file in ``out_dir``, so whatever was written there before
    this runs is covered too; what is still as *before* (:func:`_written_at`) found it was not written by
    this release, and is a warning. Returns the manifest, the specifications and the warnings.
    """
    adapter = open_store(dhf_path)

    out_dir.mkdir(parents=True, exist_ok=True)
    notice = f"Approval: see the approval sheet of release {version}." if approvers_path(dhf_path).is_file() else ""
    artifacts = generate_release_artifacts(
        adapter, out_dir, list(junit_paths), version,
        doc_format=doc_format, notice=notice,
    )

    artifacts["junit_files"] = _copy_test_results(junit_paths, out_dir)
    warnings = [*warnings, *_left_over(out_dir, before, junit_paths, version)]

    provenance = {
        "version": version,
        "commit_sha": git.head(dhf_path.resolve().parent) or "",
        "dhf_root": dhf_path.name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ci_run": _ci_run(),
        "passed": not errors,
    }
    (out_dir / "evidence-summary.json").write_text(
        json.dumps({**provenance, "errors": errors, "warnings": warnings,
                    "checks": {name: {"passed": c["passed"], "summary": c["summary"]} for name, c in checks.items()},
                    "artifacts": _inside(artifacts, out_dir)},
                   indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    refused = out_dir / "RELEASE-REFUSED.txt"
    if errors:
        refused.write_text(f"Release {version} was refused. This bundle is evidence of the refusal, not of a release.\n\n"
                           + "".join(f"- {e}\n" for e in errors), encoding="utf-8")
    else:
        refused.unlink(missing_ok=True)
    _write_index(out_dir, provenance, _tool_version())

    files: list[dict] = []
    for candidate in sorted(out_dir.rglob("*")):
        if not candidate.is_file() or candidate.name.startswith(".") or candidate == out_dir / EVIDENCE_MANIFEST:
            continue
        files.append({
            "path": str(candidate.relative_to(out_dir)),
            "size": candidate.stat().st_size,
            "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
        })
    manifest = {**provenance, "files": files}
    (out_dir / EVIDENCE_MANIFEST).write_text(
        json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8"
    )
    return {**manifest, "specifications": artifacts["specifications"], "plans": artifacts["plans"],
            "warnings": warnings}


# ---------------------------------------------------------------------------
# Baseline, BOM, release notes and the REL record
# ---------------------------------------------------------------------------

def _codes(config, role: str) -> set[str]:
    return {dt.code for dt in config.doc_types if dt.role == role}


def _recorded(dhf: Path, version: str) -> Optional[dict]:
    """The REL item already recorded for *version*, if any."""
    store = open_store(dhf)
    releases = _codes(store.config, "release")
    return next((i for i in store.list_items()
                 if i.get("type") in releases and str(i.get("version")) == version), None)


def _auto_collect_crs(dhf: Path, version: Optional[str] = None) -> list[str]:
    """Completed CRs no other release's REL item includes; a rerun of *version* collects its own again."""
    released_crs: set[str] = set()
    completed_unreleased: list[str] = []
    store = open_store(dhf)
    releases = _codes(store.config, "release")
    changes = _codes(store.config, "change_request")

    for item in store.list_items():
        item_type = item.get("type")
        if item_type in releases and str(item.get("version")) != version:
            for field in store.config.links_to(item_type, changes):
                released_crs.update(item.get(field) or [])
        elif item_type in changes:
            state = item.get("status") or ""
            if state == RELEASABLE_STATE:
                completed_unreleased.append(item["id"])

    return sorted(uid for uid in completed_unreleased if uid not in released_crs)


# ---------------------------------------------------------------------------
# BOM collection
# ---------------------------------------------------------------------------

def _collect_bom(dhf: Path, dependency_files: list[Path]) -> tuple[dict, list[str]]:
    """Collect SOUP items and manifest packages into a software BOM.

    Returns ``(bom_dict, errors)`` where errors is non-empty when any manifest
    is unreadable or unsupported — callers must propagate these to avoid
    producing an incomplete BOM that silently looks successful.
    """
    bom_errors: list[str] = []

    dhf_soup: list[dict] = []
    store = open_store(dhf)
    soup_types = _codes(store.config, "soup")
    for item in store.list_items():
        if item.get("type") in soup_types:
            dhf_soup.append({
                "id": item["id"],
                "name": item.get("name", ""),
                "version": item.get("version", ""),
                "manufacturer": item.get("manufacturer", ""),
                "license": item.get("license", ""),
                "safety_class": item.get("safety_class", ""),
            })

    manifest_packages: list[dict] = []
    for path in dependency_files:
        # Support is decided by filename, not by catching the parser's error:
        # a malformed package.json raises JSONDecodeError, which is a ValueError,
        # and reporting that as "unsupported format" would send a reader looking
        # for the wrong problem.
        if path.name not in _KNOWN_MANIFESTS:
            bom_errors.append(f"{path}: unsupported manifest format for the BOM")
            continue
        try:
            # The same dispatch `build soup` uses. This listed requirements.txt and
            # package.json by hand and failed the whole baseline on the other
            # seven formats `build soup` reads — a project on a lockfile could sync
            # its SOUP register and then not build a release from it.
            manifest_packages.extend(_dispatch_parser(path))
        except Exception as exc:  # noqa: BLE001
            bom_errors.append(f"{path}: the BOM manifest could not be parsed: {exc}")

    return {"dhf_soup": dhf_soup, "manifest_packages": without_resolved_ranges(manifest_packages)}, bom_errors


# ---------------------------------------------------------------------------
# Release notes generation
# ---------------------------------------------------------------------------

def _generate_release_notes(
    version: str,
    cr_ids: list[str],
    bom: dict,
    dhf: Path,
) -> str:
    lines: list[str] = [f"# Release {version}", ""]

    if cr_ids:
        lines.append("## Included Change Requests")
        for cr_id in sorted(cr_ids):
            item = open_store(dhf).get_item(cr_id)
            title = item.get("title", "") if item else ""
            lines.append(f"- {cr_id}: {title}")
        lines.append("")

    soup_count = len(bom.get("dhf_soup") or [])
    if soup_count:
        lines.append("## Software BOM")
        lines.append(f"{soup_count} SOUP component(s) in DHF — see software-bom.json for details.")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main entrypoint
# ---------------------------------------------------------------------------

def _refused(version: str, cr_ids: list[str], errors: list[str],
             known_anomalies: list[dict] = ()) -> dict:
    """The baseline of a release that failed a gate before anything was written."""
    return {
        "version": version,
        "cr_ids": sorted(cr_ids),
        "known_anomalies": list(known_anomalies),
        "release_notes": "",
        "artifacts": [],
        "errors": errors,
        "warnings": [],
    }


def build_release_baseline(
    dhf: Path,
    version: str,
    dependency_files: list[Path],
    cr_ids: list[str],
    out_dir: Path,
    tree_clean: Optional[bool] = None,
) -> dict:
    """Check the CRs and anomalies, and write the baseline and BOM artifacts."""
    errors: list[str] = []
    warnings: list[str] = []

    # Auto-collect CRs if none provided
    if not cr_ids:
        cr_ids = _auto_collect_crs(dhf, version)

    # Gate: all CRs must be completed
    gate_violations = unreleasable_crs(dhf, cr_ids)
    for v in gate_violations:
        errors.append(f"{v['cr']}: {v['issue']}")

    if gate_violations:
        return _refused(version, cr_ids, errors)

    # Gate: unresolved defects must each carry an assessment (§9.7)
    anomalies, anomaly_errors = known_anomalies(dhf)
    errors.extend(anomaly_errors)
    if anomaly_errors:
        return _refused(version, cr_ids, errors, anomalies)

    # Collect BOM — propagate any manifest errors so an incomplete BOM fails loudly
    bom, bom_errors = _collect_bom(dhf, dependency_files)
    errors.extend(bom_errors)

    # Generate release notes
    release_notes = _generate_release_notes(version, cr_ids, bom, dhf)

    soup_count = len(bom.get("dhf_soup") or [])
    manifest_packages_count = len(bom.get("manifest_packages") or [])

    tool_version = _tool_version()

    # Build baseline record
    baseline = {
        "version": version,
        "commit_sha": git.head(dhf.resolve().parent) or "",
        "medharness_version": tool_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tree_clean": tree_clean,
        "included_crs": sorted(cr_ids),
        "soup_count": soup_count,
        "manifest_packages_count": manifest_packages_count,
        "known_anomalies": anomalies,
        "release_notes": release_notes,
    }

    bom_record = {
        "version": version,
        "generated_at": baseline["generated_at"],
        "dhf_soup": bom["dhf_soup"],
        "manifest_packages": bom["manifest_packages"],
    }

    # Write artifacts
    artifacts: list[str] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        baseline_path = out_dir / "release-baseline.json"
        baseline_path.write_text(json.dumps(baseline, indent=2), encoding="utf-8")
        artifacts.append(str(baseline_path))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"release-baseline.json: could not be written: {exc}")

    try:
        bom_path = out_dir / "software-bom.json"
        bom_path.write_text(json.dumps(bom_record, indent=2), encoding="utf-8")
        artifacts.append(str(bom_path))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"software-bom.json: could not be written: {exc}")

    # The same components in the format a regulator asks for. software-bom.json
    # is dhfkit's own shape and stays as it is; this is the CycloneDX view of
    # the release, which is what FDA cybersecurity guidance and the EU CRA want.
    try:
        from dhfkit.sbom import build_sbom, merge_release_components, purl_gap, write_sbom

        store = open_store(dhf)
        soup_types = _codes(store.config, "soup")
        soup_items = [i for i in store.list_items() if i.get("type") in soup_types]
        components = merge_release_components(soup_items, bom["manifest_packages"])
        document = build_sbom(
            components, project_name=store.config.project_name, tool_version=tool_version, subject_version=version,
        )
        sbom_path, _changed = write_sbom(document, out_dir / "sbom.cdx.json")
        artifacts.append(str(sbom_path))
        # A component with no purl is one a consumer of the SBOM cannot resolve;
        # the two causes need different fixes, so each is named.
        for component in document["components"]:
            if "purl" not in component:
                props = {p["name"]: p["value"] for p in component.get("properties", [])}
                reason = purl_gap(component["name"], component["version"],
                                  props.get("dhfkit:ecosystem", ""))
                warnings.append(f"{component['bom-ref']}: no purl in the SBOM — {reason}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"sbom.cdx.json: could not be written: {exc}")

    return {
        "version": version,
        "cr_ids": sorted(cr_ids),
        "known_anomalies": anomalies,
        "release_notes": release_notes,
        "artifacts": artifacts,
        "errors": errors,
        "warnings": warnings,
    }


def record_release(dhf: Path, baseline: dict, existing: Optional[dict] = None) -> str:
    """Create the REL item for a baseline that passed, or rewrite *existing*, the draft of a rerun. Returns its ID."""
    fields = {
        "included_items": baseline["cr_ids"],
        # §9.7: the anomalies this release ships with, carried on the record
        # rather than only in the generated artifact.
        "known_anomalies": baseline["known_anomalies"],
        "release_notes": baseline["release_notes"],
    }
    store = open_store(dhf)
    if existing is not None:
        store.update_item(existing["id"], fields)
        return existing["id"]
    code = next((dt.code for dt in store.config.doc_types if dt.role == "release"), None)
    if code is None:
        raise ValueError("no doc type has the role `release`")
    return store.create_item({"type": code, "version": baseline["version"], **fields})["id"]


def _rerun_errors(dhf: Path, version: str, existing: Optional[dict]) -> list[str]:
    """A REL past its first state is a release that happened: it is not rebuilt under the same version."""
    if existing is None:
        return []
    initial = get_initial_state(open_store(dhf).config, existing["type"])
    if existing.get("status") == initial:
        return []
    return [f"items: release {version} is already recorded as {existing['id']}, which is '{existing.get('status')}', "
            f"not '{initial}'; a release that moved on is not rebuilt. Release the change as a new version."]


_SHOWN = 5


def _provenance_findings(dhf: Path, out_dir: Path, junit_paths: list[Path], write: bool) -> tuple[Optional[bool], list[str], list[str]]:
    """Whether the tree is the commit it names, and what to say when it is not or cannot be told.

    The first is None outside a repository. Untracked files outside the DHF do not change what the commit
    holds, so only the DHF's own count; what the release itself writes (--out-dir, the JUnit) never does.
    """
    repo = dhf.resolve().parent
    sha = git.head(repo)
    changed = git.uncommitted(repo, dhf, [out_dir, *junit_paths]) if sha else None
    if changed is None:
        return None, [], ["branch: not a git repository with a commit, so the evidence is not tied to one"]
    errors, warnings = [], []
    if changed:
        shown = ", ".join(changed[:_SHOWN]) + (f", and {len(changed) - _SHOWN} more" if len(changed) > _SHOWN else "")
        if write:
            errors.append(f"branch: uncommitted changes, so the evidence would not be of commit {sha[:12]}: {shown}. "
                          "Commit them and rerun, or leave out --write for a preview")
        else:
            warnings.append(f"branch: uncommitted changes, so this evidence is not of commit {sha[:12]}: {shown}")
    ref = os.environ.get("GITHUB_REF")
    if os.environ.get("GITHUB_REF_TYPE") == "tag" and ref:
        tag = ref.removeprefix("refs/tags/")
        tagged = git.commit_of(repo, ref)
        if tagged is None:
            warnings.append(f"branch: the commit tag {tag} points at could not be read, so the evidence is not tied to the release")
        elif tagged != sha:
            warnings.append(f"branch: HEAD is {sha[:12]}, not the commit tag {tag} points at ({tagged[:12]}); "
                            "the evidence is not of the release")
    return not changed, errors, warnings


def build_release(
    dhf: Path,
    version: str,
    out_dir: Path,
    *,
    dependency_files: list[Path] = (),
    cr_ids: list[str] = (),
    junit_paths: list[Path] = (),
    doc_format: str = "html",
    write: bool = False,
) -> dict:
    """Check, build and optionally record one release.

    The DHF is checked by `verify dhf`'s own gate with coverage gaps failing: a
    release is not the place for advisory findings, and a second definition of
    "the DHF is sound" is how two gates came to disagree before.
    """
    from medharness.services.verify_dhf import ci_structural_gate
    from medharness.services.verify_soup import soup_gate
    from medharness.services.verify_tests import ci_test_coverage_gate

    before = _written_at(out_dir)
    gate = ci_structural_gate(dhf, strict=True)
    # Every requirement, not only those the included CRs touched: a release with no CR in it
    # would otherwise ship on no test evidence at all.
    tests = ci_test_coverage_gate(dhf, list(junit_paths), strict=True)
    # The known vulnerabilities as they stand at release, in the evidence; an unreachable osv.dev is recorded, not fatal.
    soup = soup_gate(dhf, on_unreachable="warn", dependency_files=list(dependency_files))
    tree_clean, tree_errors, tree_warnings = _provenance_findings(dhf, out_dir, list(junit_paths), write)
    existing = _recorded(dhf, version)
    if write:
        tree_errors += _rerun_errors(dhf, version, existing)
    baseline = build_release_baseline(dhf, version, list(dependency_files), list(cr_ids), out_dir, tree_clean)
    closure_errors, closure_warnings = still_closed(dhf, baseline["cr_ids"], list(junit_paths))
    unclaimed_errors, unclaimed_warnings = unfinished_changes(dhf, version, baseline["cr_ids"])
    errors = (gate["errors"] + tests["errors"] + soup["errors"] + baseline["errors"] + closure_errors
              + unclaimed_errors + tree_errors)
    warnings = (gate["warnings"] + tests["warnings"] + soup["warnings"] + list(baseline.get("warnings", []))
                + closure_warnings + unclaimed_warnings + tree_warnings)
    # Last, so its manifest hashes the baseline's files as well as its own.
    manifest = build_evidence_bundle(
        dhf, out_dir, version=version, junit_paths=list(junit_paths), doc_format=doc_format,
        checks={"verify dhf": gate, "verify tests": tests, "verify soup": soup}, errors=list(errors), warnings=list(warnings),
        before=before,
    )
    warnings = manifest["warnings"]
    rel_id: Optional[str] = None
    if write and not errors:
        try:
            rel_id = record_release(dhf, baseline, existing)
        except Exception as exc:  # noqa: BLE001
            # The artifacts are written; a REL the store refused is reported,
            # not raised, so the run still says what it produced.
            errors.append(f"items: the REL item could not be created: {exc}")
        else:
            store = open_store(dhf)
            if store.tracks_files:
                try:
                    # After the REL, so the manifest's DHF hash covers it.
                    write_release_files(dhf, version, store, manifest["specifications"], manifest["plans"],
                                        out_dir, baseline["cr_ids"])
                except ApprovalError as exc:
                    errors.append(f"items: the release manifest could not be written: {exc}")
            else:
                warnings.append(f"items: no release manifest: the '{store.store_type}' store keeps no item files to hash.")

    return {
        "version": version,
        "cr_ids": baseline["cr_ids"],
        "rel_id": rel_id,
        "files": [f["path"] for f in manifest["files"]],
        "errors": errors,
        "warnings": warnings,
    }
