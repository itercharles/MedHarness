"""`build approvals`: who signed what in a release, laid out for a person to read.

The records under `DHF/approvals/` stay the only evidence; the sheet presents the ones
`verify approval --release` accepts and adds nothing of its own.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

from dhfkit.approvers import approvers_path

from medharness.services import git
from medharness.services.approval import RELEASE_ID, Approval, Standing, content_hash, read_standing
from medharness.services.release_manifest import EVIDENCE_MANIFEST, PLAN, load_manifest, manifest_path, roles_for
from medharness.services.verify_approval import approval_gate, covering

SHEET = "approval-sheet"
TEMPLATE = "approval_sheet.md.j2"


def _text(value: str) -> str:
    """One line with no pipe, so it sits in a Markdown table cell or paragraph."""
    return " ".join(value.split()).replace("|", "\\|")


def _signature(approval: Approval) -> dict:
    return {
        "id": approval.id, "signer": _text(approval.approver.name), "roles": ", ".join(approval.roles),
        "signed_at": _text(approval.signed_at), "statement": _text(approval.statement), "key": approval.key,
        "unproven_presence": approval.approver.no_touch_required,
    }


def _documents(standing: Standing, dhf_path: Path, version: str, manifest: dict) -> list[dict]:
    config = standing.store.config
    pinned = [(code, entry["hash"], entry["file"], entry["file_hash"]) for code, entry in manifest["documents"].items()]
    # The release is the manifest file itself, so its hash is the file's.
    pinned.append((RELEASE_ID, content_hash(manifest_path(dhf_path, version)), f"releases/{version}/manifest.yaml", None))
    documents = []
    for code, hash_, file, file_hash in pinned:
        roles = roles_for(config, code)
        doc_type = config.get_doc_type(code)
        documents.append({
            "code": code, "name": "Release" if code == RELEASE_ID else "Plans" if code == PLAN else (doc_type.name if doc_type else code),
            "file": file, "file_hash": file_hash, "hash": hash_, "roles": roles,
            "signatures": [_signature(a) for a in covering(standing.approvals, version, code, hash_, roles)],
        })
    return documents


def _approvers(standing: Standing) -> list[dict]:
    return [{
        "name": _text(a.name), "roles": ", ".join(a.roles), "no_touch_required": a.no_touch_required,
        "fingerprints": [fp for fp, (owner, _) in standing.roster.by_fingerprint.items() if owner.name == a.name],
    } for a in standing.roster.approvers]


def _trust_root(dhf_path: Path) -> dict | None:
    repo = dhf_path.resolve().parent
    added = git.first_commit(repo, approvers_path(dhf_path).resolve().relative_to(repo).as_posix())
    return {"commit": added[0][:12], "date": added[1]} if added else None


def _evidence_findings(manifest: dict, out_dir: Path) -> tuple[list[str], list[str]]:
    """The bundle in *out_dir* against the evidence hash the release's signatures cover."""
    signed = manifest.get("evidence_hash")
    if not signed:
        return [], []
    path = out_dir / EVIDENCE_MANIFEST
    shown = f"{out_dir.name}/{EVIDENCE_MANIFEST}"
    if not path.is_file():
        return [], [f"{shown}: not found, so the bundle was not checked against the hash the release signs. "
                    "Render the sheet into the folder of the release's evidence."]
    if content_hash(path) != signed:
        return [f"{shown}: not the one the release signs ({signed}): the bundle is of another run of `build release`."], []
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))["files"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        return [f"{shown}: cannot be read: {exc}"], []
    changed = [f["path"] for f in listed
               if not (out_dir / f["path"]).is_file()
               or hashlib.sha256((out_dir / f["path"]).read_bytes()).hexdigest() != f["sha256"]]
    if changed:
        return [f"{shown}: {len(changed)} file(s) it lists are missing or differ from what the release signs: "
                f"{', '.join(changed)}"], []
    return [], []


def build_sheet(dhf_path: Path, version: str, out_dir: Path, *, doc_format: str = "html",
                since_ref: str | None = None) -> dict:
    """Write the sheet of release *version* when `verify approval --release` passes; otherwise write nothing."""
    gate = approval_gate(dhf_path, since_ref=since_ref, release=version)
    report = {"version": version, "path": None, "errors": gate["errors"], "warnings": gate["warnings"]}
    if not gate["passed"]:
        return report

    standing = read_standing(dhf_path)
    manifest, _ = load_manifest(dhf_path, version)
    evidence_errors, evidence_warnings = _evidence_findings(manifest, out_dir)
    report["warnings"] = report["warnings"] + evidence_warnings
    if evidence_errors:
        return {**report, "errors": evidence_errors}
    documents = _documents(standing, dhf_path, version, manifest)
    context = {
        "version": version, "project_name": standing.store.config.project_name,
        "generated": datetime.now().isoformat()[:10], "manifest_hash": content_hash(manifest_path(dhf_path, version)),
        "commit": manifest.get("commit"), "dhf_hash": manifest["dhf_hash"], "approvers_hash": manifest.get("approvers_hash"),
        "evidence_hash": manifest.get("evidence_hash"),
        "documents": documents, "approvers": _approvers(standing),
        "trust_root": _trust_root(dhf_path),
    }
    path = out_dir / f"{SHEET}.{doc_format}"
    try:
        standing.store.render_document(TEMPLATE, context, doc_format, path, version)
    except RuntimeError as exc:
        return {**report, "errors": [str(exc)]}
    return {**report, "path": str(path)}
