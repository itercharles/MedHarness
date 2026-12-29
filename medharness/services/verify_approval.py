"""`verify approval`: whether the approval log is sound and, for a release, signed by the roles that own it.

Fails until the project keeps `DHF/config/approvers.yaml`: with no list, nothing could be checked. The list guards itself: a change to
it must be approved by someone on the list as it was where the branch left the base.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml

from dhfkit.approvers import approvers_path, parse_approvers
from dhfkit.exceptions import DHFDataError
from dhfkit.models.config import ProjectConfig
from medharness.services import git
from medharness.services.approval import (
    APPROVALS_DIR, APPROVERS_ID, RELEASE_ID, Approval, ApprovalError, Roster, Standing, content_hash, evaluate,
    read_standing,
)
from medharness.services.envelope import gate_result
from medharness.services.release_manifest import documented, drift, load_manifest, manifest_path, plan_records, required_roles, roles_for

GATE = "verify approval"
#: The REL state that issues a release: reaching it needs the release signed.
RELEASED = "released"


def approval_gate(dhf_path: Path, *, since_ref: str | None = None, release: str | None = None) -> dict:
    repo_root = dhf_path.resolve().parent
    since_ref = git.resolve_since_ref(repo_root, since_ref)
    try:
        return _judge(repo_root, dhf_path, since_ref, release)
    except (ApprovalError, DHFDataError) as exc:
        return gate_result(GATE, False, "Approvals could not be checked.", errors=[f"approvals: {exc}"])
    except git.DiffUnavailable as exc:
        return gate_result(GATE, False, f"Could not diff against {since_ref}.", errors=[
            f"diff: could not diff against {since_ref}: {exc}. Fetch it (`git fetch origin main`), or pass "
            f"--since-ref with a ref that exists here."])


def _judge(repo_root: Path, dhf_path: Path, since_ref: str, release: str | None) -> dict:
    standing = read_standing(dhf_path)
    list_path = approvers_path(dhf_path)
    rel_list = os.path.relpath(list_path.resolve(), repo_root.resolve())
    if standing is None:
        if _existed_at(repo_root, since_ref, rel_list) or git.in_history(repo_root, rel_list):
            return gate_result(GATE, False, "The approvers list is gone.", errors=[
                f"{rel_list}: existed on this branch or at {since_ref} and is deleted, and removing it would switch "
                f"approvals off. Restore it."])
        what = f"release {release} cannot be signed" if release is not None else "no approval can be checked"
        return gate_result(GATE, False, "Approvals are not configured: nothing was checked.", errors=[
            f"{rel_list}: does not exist, so {what}. Add it to sign releases "
            f"(docs/ci.md, 'Signing a release'); a project that does not sign releases does not run this check, "
            f"since approval during development is the review of the pull request."])
    if not standing.store.tracks_files:
        raise ApprovalError(git.FILES_IN_GIT.format(command=GATE, store=standing.store.store_type))

    errors = list(standing.problems) + _unreachable_release(standing.store.config)
    warnings = [f"approvals: {a.id} was signed with {a.unproven}: made without proven presence."
                for a in standing.approvals if a.unproven]

    errors += _append_only(repo_root, dhf_path, since_ref)
    warnings += [
        f"release {version}: it was issued before this branch, which changes its manifest. The manifest is what was signed: "
        f"restore it with `git checkout {since_ref} -- {os.path.relpath(manifest_path(dhf_path, version).resolve(), repo_root.resolve())}`."
        for rel in _releases(standing) if _was_released(repo_root, since_ref, rel)
        and _manifest_changed(repo_root, dhf_path, since_ref, version := str(rel.get("version")))]

    list_errors, list_warnings = _approvers_list(repo_root, dhf_path, since_ref, rel_list)
    errors += list_errors
    warnings += list_warnings

    errors += _released_here(repo_root, standing, dhf_path, since_ref, release)

    if standing.approvals:
        summary = f"{len(standing.approvals)} valid approval record(s) in the log"
    else:
        summary = "no valid approval in the log" if errors else "no approval recorded yet, and none is needed"
    if release is not None:
        release_errors, stale, signed, needed = _release(standing, dhf_path, release, issued=any(
            str(rel.get("version")) == release and _was_released(repo_root, since_ref, rel) for rel in _releases(standing))
            and not _manifest_changed(repo_root, dhf_path, since_ref, release))
        errors += release_errors + stale
        summary = (f"release {release}: {len(stale)} change(s) since the manifest was written, so no signature "
                   f"covers what ships" if stale else f"release {release}: {signed} of {needed} signature(s) in place")
    return gate_result(GATE, not errors, summary, errors=errors, warnings=warnings)


def unsigned(dhf_path: Path, release: dict, to_state: str) -> list[str] | None:
    """Why *release* may not move to *to_state* yet, or None when the project does not sign releases.

    While its type never reaches `released`, no move is allowed: the state that issues it is unknown.
    """
    standing = read_standing(dhf_path)
    if standing is None:
        return None
    if unreachable := _unreachable_release(standing.store.config, release["type"]):
        return unreachable
    if to_state != RELEASED:
        return []
    errors, stale, _, _ = _release(standing, dhf_path, str(release.get("version")))
    return errors + stale


def _unreachable_release(config: ProjectConfig, code: str | None = None) -> list[str]:
    """A release type whose lifecycle never reaches `released` would issue releases no signature gate sees."""
    found = []
    for dt in config.doc_types:
        if dt.role != "release" or code not in (None, dt.code):
            continue
        if RELEASED not in (config.valid_states(dt.code) or set()):
            found.append(f"{dt.code}: its lifecycle never reaches `{RELEASED}`, the state whose transition needs the "
                         f"release signed, so a release issued in any other state is never checked. Name the state "
                         f"that issues a {dt.code} `{RELEASED}`.")
    return found


def _released_here(repo_root: Path, standing: Standing, dhf_path: Path, since_ref: str, judged: str | None) -> list[str]:
    """A REL that reached `released` on this branch, by transition or by hand, needs its release signed.

    Releases issued before the branch are not judged again: their signatures were judged on their own
    release branch, against the approvers list as it was then.
    """
    found = []
    for item in _releases(standing):
        if item.get("status") != RELEASED or str(item.get("version")) == judged or _was_released(repo_root, since_ref, item):
            continue
        version = str(item.get("version"))
        errors, stale, _, _ = _release(standing, dhf_path, version)
        found += [f"{item['id']} is released on this branch, yet {e}" for e in errors + stale]
    return found


def _releases(standing: Standing) -> list[dict]:
    release_types = {dt.code for dt in standing.store.config.doc_types if dt.role == "release"}
    return [item for item in standing.store.list_items() if item["type"] in release_types]


def _was_released(repo_root: Path, since_ref: str, item: dict) -> bool:
    """Whether the release was issued before the branch: its record already said so where the branch left the base."""
    before = git.file_at_branch_point(repo_root, since_ref, os.path.relpath(Path(item["file_path"]).resolve(), repo_root.resolve()))
    try:
        return bool(before) and (yaml.safe_load(before) or {}).get("status") == RELEASED
    except yaml.YAMLError:
        return False


def _manifest_changed(repo_root: Path, dhf_path: Path, since_ref: str, version: str) -> bool:
    """Whether the branch changed the manifest of a release, which holds the roles an issued one is judged by."""
    path = manifest_path(dhf_path, version)
    before = git.file_at_branch_point(repo_root, since_ref, os.path.relpath(path.resolve(), repo_root.resolve()))
    return before is not None and (not path.is_file() or path.read_text(encoding="utf-8") != before)


def covering(approvals: list[Approval], version: str, doc_id: str, hash_: str, roles: list[str]) -> list[Approval]:
    """The approvals of release *version* that sign *doc_id* at *hash_* for one of *roles*."""
    return [a for a in approvals if a.release == version and a.hashes.get(doc_id) == hash_ and set(a.roles) & set(roles)]


def _release(standing: Standing, dhf_path: Path, version: str, *, issued: bool = False) -> tuple[list[str], list[str], int, int]:
    """Missing signatures, items edited since the manifest, and how many signatures stand of how many needed.

    The roles are those the manifest recorded. Until the release is *issued* they must also be the configured
    ones, so that editing the manifest cannot excuse a role.
    """
    manifest, problem = load_manifest(dhf_path, version)
    if manifest is None:
        return [problem], [], 0, 0
    config = standing.store.config
    wanted = [(code, entry["hash"]) for code, entry in manifest["documents"].items() if required_roles(manifest, config, code)]
    wanted.append((RELEASE_ID, content_hash(manifest_path(dhf_path, version))))
    errors = [] if issued else [
        f"release {version}: its manifest has {doc_id} signed by {' or '.join(recorded) or 'no one'}, and the configuration "
        f"by {' or '.join(configured) or 'no one'}. Rerun `medharness build release --release {version} --out-dir artifacts --junit test-results --write`."
        for doc_id in (*manifest["documents"], RELEASE_ID)
        if (recorded := required_roles(manifest, config, doc_id)) != (configured := roles_for(config, doc_id))]
    what_to_do = (
        "It was issued before MedHarness recorded who had to sign, so this is today's rule: if it was complete when "
        "issued, do not sign it again; check it with the MedHarness version that built it."
        if issued and "release_roles" not in manifest
        else f"They run `medharness item approve --release {version} --key <KEY>`.")
    signed = 0
    for doc_id, hash_ in wanted:
        roles = required_roles(manifest, config, doc_id)
        if covering(standing.approvals, version, doc_id, hash_, roles):
            signed += 1
            continue
        names = [a.name for a in standing.roster.holding(roles)]
        errors.append(
            f"release {version}: the {'release' if doc_id == RELEASE_ID else doc_id + ' document'} has no signature over its current "
            f"content. It needs one from {' or '.join(roles)}: {', '.join(names) if names else 'no one on approvers.yaml holds it yet'}. "
            f"{what_to_do}")
    return errors, changed_since(manifest, dhf_path, standing.store), signed, len(wanted)


def changed_since(manifest: dict, dhf_path: Path, store) -> list[str]:
    """What changed in the DHF and the approvers list since the manifest was written."""
    items = store.list_items()
    releases = {dt.code for dt in store.config.doc_types if dt.role == "release"}
    issued = any(i.get("type") in releases and i.get("status") == "released"
                 and str(i.get("version")) == str(manifest.get("version")) for i in items)
    return drift(manifest, dhf_path, documented(items, store.config) + plan_records(store), issued=issued)


def _existed_at(repo_root: Path, since_ref: str, rel_path: str) -> bool:
    try:
        return git.file_at_branch_point(repo_root, since_ref, rel_path) is not None
    except git.DiffUnavailable:
        return False


def _append_only(repo_root: Path, dhf_path: Path, since_ref: str) -> list[str]:
    log_dir = os.path.relpath(dhf_path.resolve(), repo_root.resolve()) + f"/{APPROVALS_DIR}/"
    changes = git.collect_path_changes(repo_root, since_ref, log_dir)
    found = []
    for bucket, verb in (("updated", "modified"), ("deleted", "deleted")):
        for path in changes[bucket]:
            if path.endswith((".yaml", ".yaml.sig")):
                found.append(f"{path}: was {verb} since {since_ref}, and approvals are append-only. "
                             f"Restore it from {since_ref} and record a new approval instead.")
    return found


def _approvers_list(repo_root: Path, dhf_path: Path, since_ref: str, rel_path: str) -> tuple[list[str], list[str]]:
    """Findings and warnings about a change to the approvers list since the ref."""
    path = approvers_path(dhf_path)
    before = git.file_at_branch_point(repo_root, since_ref, rel_path)
    now = path.read_text(encoding="utf-8")
    if before == now:
        return [], []
    if before is None:
        return [], [f"{rel_path}: is new since {since_ref}, and is the root of trust, accepted without an earlier signer."]
    old_roster = Roster(parse_approvers(before, f"{rel_path} at {since_ref}"))
    approvals, _ = evaluate(dhf_path, old_roster)
    wanted = content_hash(path)
    if any(a.hashes.get(APPROVERS_ID) == wanted for a in approvals):
        return [], []
    names = ", ".join(a.name for a in old_roster.approvers)
    return [f"{rel_path}: changed since {since_ref} without an approval from someone on the list as it was then "
            f"({names}). One of them runs `medharness item approve --approvers --key <KEY>`."], []
