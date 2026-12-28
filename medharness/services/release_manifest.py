"""The release manifest and change report: what a release's signatures cover, and what changed since the last one.

`build release --write` writes `DHF/releases/<version>/manifest.yaml` and `changes.md`. A document
is signed over the item hashes it lists, not over the rendered file, because rendering is not
byte-stable. Neither file is an item: the store never loads them.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from pathlib import Path
from typing import Iterable

import yaml

from dhfkit.approvers import approvers_path

from medharness.services import git
from medharness.services.approval import RELEASE_ID, ApprovalError, content_hash

RELEASES_DIR = "releases"
#: The manifest document of the project's plans (`documents/plans/`), signed like a specification.
PLAN = "PLAN"
MANIFEST = "manifest.yaml"
CHANGES = "changes.md"
EVIDENCE_MANIFEST = "evidence-manifest.json"
_VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z._+-]*")


def release_dir(dhf_path: Path, version: str) -> Path:
    if not _VERSION.fullmatch(version):
        raise ApprovalError(f"{version!r} is not a release version")
    return Path(dhf_path) / RELEASES_DIR / version


def manifest_path(dhf_path: Path, version: str) -> Path:
    return release_dir(dhf_path, version) / MANIFEST


def roles_for(config, doc_id: str) -> list[str]:
    """The roles whose signature a manifest document needs; none for a type nobody owns."""
    return [config.release_role] if doc_id == RELEASE_ID else config.approval_roles.get(doc_id, [])


def required_roles(manifest: dict, config, doc_id: str) -> list[str]:
    """The roles *manifest* recorded for a document; the configured ones for a manifest that recorded none."""
    recorded = manifest.get("release_roles") if doc_id == RELEASE_ID else manifest["documents"][doc_id].get("roles")
    return roles_for(config, doc_id) if recorded is None else recorded


def digest(pairs: Iterable[tuple[str, str]]) -> str:
    lines = "\n".join(f"{uid}:{hash_}" for uid, hash_ in sorted(pairs))
    return "sha256:" + hashlib.sha256(lines.encode("utf-8")).hexdigest()


def documented(items: list[dict], config) -> list[dict]:
    """The items a release's documents and `dhf_hash` cover: all but the release records themselves."""
    # A REL moves through its states after its release is signed; it is the record of the release, not its content.
    release_types = {dt.code for dt in config.doc_types if dt.role == "release"}
    return [item for item in items if item["type"] not in release_types]


def plan_records(store) -> list[dict]:
    """The plans, shaped as items of type `PLAN`, so a manifest hashes and diffs them as it does items."""
    return [{"id": pid, "type": PLAN, "file_path": str(store.document_path(pid))}
            for pid in sorted(store.list_documents("plans"))]


def item_hashes(items: list[dict]) -> dict[str, str]:
    return {item["id"]: content_hash(Path(item["file_path"])) for item in items}


def build_manifest(dhf_path: Path, version: str, config, items: list[dict], specs: list[dict], out_dir: Path,
                   rendered_plans: list[dict]) -> dict:
    hashes = item_hashes(items)
    documents = {}
    for spec in sorted(specs, key=lambda s: s["doc_type"]):
        code = spec["doc_type"]
        pairs = sorted((i["id"], hashes[i["id"]]) for i in items if i["type"] == code)
        rendered = Path(spec["path"])
        documents[code] = {
            "file": rendered.relative_to(out_dir).as_posix(),
            "file_hash": content_hash(rendered),
            "items": [{"id": uid, "hash": hash_} for uid, hash_ in pairs],
            "hash": digest(pairs),
        }
    plans = sorted((i["id"], hashes[i["id"]]) for i in items if i["type"] == PLAN)
    if plans:
        # Each plan renders to its own file, so each entry ties its file; the document names the folder.
        files = {Path(p["path"]).stem: Path(p["path"]) for p in rendered_plans}
        documents[PLAN] = {"file": "plans/", "file_hash": None, "items": [
            {"id": uid, "hash": hash_, "file": files[uid].relative_to(out_dir).as_posix(), "file_hash": content_hash(files[uid])}
            for uid, hash_ in plans], "hash": digest(plans)}
    for code, entry in documents.items():
        entry["roles"] = roles_for(config, code)
    approvers = approvers_path(dhf_path)
    evidence = out_dir / EVIDENCE_MANIFEST
    return {
        "version": version,
        # The commit the evidence was built from; `--write` refuses a tree that differs from it.
        "commit": git.head(dhf_path.resolve().parent),
        "dhf_hash": digest(hashes.items()),
        "approvers_hash": content_hash(approvers) if approvers.is_file() else None,
        # The bundle's own manifest hashes every other file in it, so signing this signs the evidence too.
        "evidence_hash": content_hash(evidence) if evidence.is_file() else None,
        # Who has to sign: a later change of the configuration or its defaults does not reopen an issued release.
        "release_roles": roles_for(config, RELEASE_ID),
        "documents": documents,
    }


def load_manifest(dhf_path: Path, version: str) -> tuple[dict | None, str | None]:
    """The manifest of *version*, or what is wrong with it."""
    path = manifest_path(dhf_path, version)
    if not path.is_file():
        return None, (f"release {version}: has no manifest ({path.name} under {RELEASES_DIR}/{version}/). "
                      f"Run `medharness build release --release {version} --out-dir artifacts --junit test-results --write`.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        documents = data["documents"]
        ok = isinstance(data["dhf_hash"], str) and all(
            isinstance(entry["hash"], str) and all(isinstance(i["id"], str) and isinstance(i["hash"], str) for i in entry["items"])
            for entry in documents.values()) and all(
            roles is None or isinstance(roles, list) and all(isinstance(r, str) for r in roles)
            for roles in (data.get("release_roles"), *(entry.get("roles") for entry in documents.values())))
    except (yaml.YAMLError, UnicodeDecodeError, KeyError, TypeError, AttributeError):
        ok = False
    if not ok:
        return None, f"release {version}: {RELEASES_DIR}/{version}/{MANIFEST} is not a release manifest."
    return data, None


def drift(manifest: dict, dhf_path: Path, items: list[dict], *, issued: bool = False) -> list[str]:
    """What changed in the DHF since the manifest was written. An *issued* release is not rebuilt."""
    version = manifest.get("version")
    hashes = item_hashes(items)
    types = {item["id"]: item["type"] for item in items}
    rerun = "The release is issued: to check it again, check out the commit that issued it and run this there." if issued else \
        f"Rerun `medharness build release --release {version} --out-dir artifacts --junit test-results --write` so the documents are signed over the current content."
    found = []
    for code, entry in manifest["documents"].items():
        listed = {i["id"]: i["hash"] for i in entry["items"]}
        now = {uid: h for uid, h in hashes.items() if types[uid] == code}
        for uid in sorted(set(listed) | set(now)):
            if listed.get(uid) != now.get(uid):
                what = "was added" if uid not in listed else "was removed" if uid not in now else "was edited"
                found.append(f"{uid}: {what} after the manifest of release {version} was written ({code} document). {rerun}")
    if not found and manifest["dhf_hash"] != digest(hashes.items()):
        found.append(f"release {version}: the DHF changed after its manifest was written, in an item no document lists. {rerun}")
    approvers = approvers_path(dhf_path)
    now_approvers = content_hash(approvers) if approvers.is_file() else None
    if manifest.get("approvers_hash") != now_approvers:
        found.append(f"release {version}: the approvers list changed after its manifest was written. {rerun}")
    return found


def _order(version: str) -> tuple:
    """Numbers first, then a pre-release (`1.2.0-rc1`) below its release; empty for a version with no number."""
    m = re.match(r"v?(\d+(?:\.\d+)*)(.*)", version)
    if not m:
        return ()
    pre = m.group(2).split("+", 1)[0]
    tokens = tuple((1, int(t)) if t.isdigit() else (0, t.lower()) for t in re.findall(r"\d+|[A-Za-z]+", pre))
    return tuple(int(n) for n in m.group(1).split(".")), (0, tokens) if tokens else (1, ())


def previous_manifest(dhf_path: Path, version: str) -> dict | None:
    """The manifest of the latest release numbered below *version*; versions order by their numbers, 1.10.0 after 1.9.0."""
    here = _order(version)
    earlier = sorted(
        ((_order(p.parent.name), p.parent.name) for p in (Path(dhf_path) / RELEASES_DIR).glob(f"*/{MANIFEST}")
         if _order(p.parent.name) and _order(p.parent.name) < here))
    if not earlier:
        return None
    manifest, problem = load_manifest(dhf_path, earlier[-1][1])
    if problem:
        raise ApprovalError(problem)
    return manifest


def releases_holding(dhf_path: Path, item: dict, release_types: set[str]) -> list[str]:
    """The versions whose manifest lists *item*, or whose release record it is."""
    held = []
    for path in sorted((Path(dhf_path) / RELEASES_DIR).glob(f"*/{MANIFEST}")):
        version = path.parent.name
        manifest, problem = load_manifest(dhf_path, version)
        if problem:
            raise ApprovalError(problem)
        listed = {i["id"] for entry in manifest["documents"].values() for i in entry["items"]}
        if item["id"] in listed or (item.get("type") in release_types and str(item.get("version")) == version):
            held.append(version)
    return held


def changes_markdown(manifest: dict, previous: dict | None, crs: dict[str, list[str]]) -> str:
    """Per document the items added, modified and removed since *previous*, each with the CRs that list it."""
    since = f"release {previous['version']}" if previous else "nothing: this is the first release, so every item is added"
    lines = [f"# Changes in release {manifest['version']}", "", f"Compared with {since}.", ""]
    for code, entry in manifest["documents"].items():
        old = {i["id"]: i["hash"] for i in previous["documents"].get(code, {}).get("items", [])} if previous else {}
        now = {i["id"]: i["hash"] for i in entry["items"]}
        groups = {
            "Added": sorted(set(now) - set(old)),
            "Modified": sorted(u for u in set(now) & set(old) if now[u] != old[u]),
            "Removed": sorted(set(old) - set(now)),
        }
        lines += [f"## {code}", ""]
        if not any(groups.values()):
            lines += ["No changes.", ""]
        for name, ids in groups.items():
            if ids:
                lines += [f"{name} ({len(ids)})", ""]
                lines += [f"- {uid}" + (f" ({', '.join(crs[uid])})" if crs.get(uid) else "") for uid in ids]
                lines.append("")
    return "\n".join(lines)


def write_release_files(dhf_path: Path, version: str, store, specs: list[dict], plans: list[dict], out_dir: Path,
                        cr_ids: list[str]) -> None:
    items = store.list_items()
    manifest = build_manifest(dhf_path, version, store.config, documented(items, store.config) + plan_records(store), specs, out_dir,
                              plans)
    change_types = {dt.code for dt in store.config.doc_types if dt.role == "change_request"}
    crs: dict[str, list[str]] = defaultdict(list)
    for item in sorted(items, key=lambda i: i["id"]):
        if item["type"] in change_types and item["id"] in cr_ids:
            for uid in item.get("affected_items") or []:
                crs[uid].append(item["id"])
    changes = changes_markdown(manifest, previous_manifest(dhf_path, version), crs)
    folder = release_dir(dhf_path, version)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MANIFEST).write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    (folder / CHANGES).write_text(changes, encoding="utf-8")


def changes_for(dhf_path: Path, version: str, code: str) -> str:
    """The section of `changes.md` for one document, or an empty string."""
    path = release_dir(dhf_path, version) / CHANGES
    if not path.is_file():
        return ""
    section: list[str] = []
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line == f"## {code}"
        elif inside:
            section.append(line)
    return "\n".join(section).strip()
