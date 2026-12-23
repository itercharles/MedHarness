"""Signed approvals: content hashes, keys, and the records on file.

Shared by `verify approval`, which judges them, and `item approve`, which writes one.
An approval is a record in the log `DHF/approvals/<scope>/<ULID>.yaml`, kept apart from the
items; its file is signed with `ssh-keygen -Y sign` and the signature sits beside it as
`<file>.sig`, covering the file's bytes. A record signs `documents`: a release's
specifications and the release itself, or the approvers list.
"""

from __future__ import annotations

import hashlib
import secrets
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from dhfkit.approvers import Approver, load_approvers
from dhfkit.store import DHFStore, open_store

NAMESPACE = "medharness-approval"
#: The `id` a record's `documents` entry uses for the approvers list, and for the release manifest.
APPROVERS_ID = "approvers"
RELEASE_ID = "release"
APPROVALS_DIR = "approvals"
#: The folder of an approval given outside any release.
UNSCOPED = "unscoped"
_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


class ApprovalError(Exception):
    """Approvals cannot be read or made: ssh-keygen is missing, or a key is unusable."""


def new_ulid() -> str:
    """A 26-character ID that sorts by creation time and does not collide across branches."""
    value = (time.time_ns() // 1_000_000) << 80 | secrets.randbits(80)
    return "".join(_CROCKFORD[(value >> shift) & 31] for shift in range(125, -1, -5))


def approvals_dir(dhf_path: Path) -> Path:
    return Path(dhf_path) / APPROVALS_DIR


def release_folder(version: str) -> str:
    return f"release-{version}"


def content_hash(path: Path) -> str:
    """What an approval binds to: the bytes of the file, so any edit leaves it behind."""
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def ssh_keygen(*args: str, data: bytes | None = None) -> tuple[int, str, str]:
    try:
        done = subprocess.run(["ssh-keygen", *args], input=data, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise ApprovalError("ssh-keygen (OpenSSH 8.0 or later) is needed for approvals and is not installed") from exc
    return done.returncode, done.stdout.decode(errors="replace"), done.stderr.decode(errors="replace")


def fingerprint(public_key: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        key_file = Path(tmp) / "key.pub"
        key_file.write_text(public_key.strip() + "\n", encoding="utf-8")
        code, out, _ = ssh_keygen("-l", "-f", str(key_file))
    if code != 0 or len(out.split()) < 2:
        raise ApprovalError(f"not an OpenSSH public key: {public_key.strip()[:60]!r}")
    return out.split()[1]


class Roster:
    """The approvers, looked up by the fingerprint of the key that signed."""

    def __init__(self, approvers: list[Approver]):
        self.approvers = approvers
        self.by_fingerprint = {fingerprint(k): (a, k) for a in approvers for k in a.keys}

    def holding(self, roles: list[str]) -> list[Approver]:
        return [a for a in self.approvers if set(a.roles) & set(roles)]


@dataclass(frozen=True)
class Approval:
    id: str
    release: str | None
    roles: tuple[str, ...]
    hashes: dict[str, str]
    approver: Approver
    signed_at: str
    statement: str
    key: str
    unproven: str | None


def unproven_presence(approver: Approver, public_key: str) -> str | None:
    """Why a signature with this key does not show that a person touched it; None for a hardware key taken at its word."""
    if approver.no_touch_required:
        return "a key marked no_touch_required"
    if not public_key.startswith("sk-"):
        return "an ordinary key, which cannot require a touch"
    return None


def check_signature(record: dict, path: Path, roster: Roster) -> tuple[Approver | None, str | None]:
    """Who signed the file at *path*, and what is wrong with it, if anything."""
    uid = path.stem
    roles = record.get("roles")
    if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
        return None, f"{uid} has no list of roles it was signed for"
    entry = roster.by_fingerprint.get(record.get("key"))
    if entry is None:
        return None, f"{uid} was signed with key {record.get('key')}, which is not on the approvers list"
    approver, key_line = entry
    foreign = [r for r in roles if r not in approver.roles]
    if foreign:
        return approver, f"{uid} claims role(s) {', '.join(foreign)}, which {approver.name} does not hold"
    if record.get("signer") != approver.name:
        return approver, f"{uid} names {record.get('signer')!r} as signer, but its key belongs to {approver.name}"
    sig = path.with_name(path.name + ".sig")
    if not sig.is_file():
        return approver, f"{uid} has no signature file ({sig.name})"
    with tempfile.TemporaryDirectory() as tmp:
        allowed = Path(tmp) / "allowed_signers"
        # OpenSSH rejects a `no-touch-required` option in allowed_signers, so presence is reported, not configured.
        allowed.write_text(f"{approver.principal} {key_line}\n", encoding="utf-8")
        code, _, err = ssh_keygen("-Y", "verify", "-f", str(allowed), "-I", approver.principal,
                                  "-n", NAMESPACE, "-s", str(sig), data=path.read_bytes())
    if code != 0:
        return approver, (f"{uid}'s signature does not verify: the file changed after it was signed, "
                          f"or the key differs ({err.strip() or 'ssh-keygen refused it'})")
    return approver, None


def _hashes(record: dict) -> dict[str, str] | None:
    entries = record.get("documents")
    if not isinstance(entries, list):
        return None
    hashes: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not isinstance(entry.get("hash"), str):
            return None
        hashes[entry["id"]] = entry["hash"]
    return hashes


def evaluate(dhf_path: Path, roster: Roster) -> tuple[list[Approval], list[str]]:
    """The approvals that stand, and a finding for each record in the log that does not."""
    valid: list[Approval] = []
    problems: list[str] = []
    for path in sorted(approvals_dir(dhf_path).glob("**/*.yaml"), key=lambda p: p.stem):
        uid = path.stem
        try:
            record = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (yaml.YAMLError, UnicodeDecodeError):
            record = None
        approver = hashes = None
        if not isinstance(record, dict):
            problem = f"{uid} is not a readable approval record"
        elif record.get("id") != uid:
            problem = f"{uid} has id {record.get('id')!r}, which differs from its file name"
        else:
            approver, problem = check_signature(record, path, roster)
            hashes = _hashes(record)
            if problem is None and hashes is None:
                problem = f"{uid} does not list its documents as {{id, hash}} entries"
        if problem is not None or approver is None or hashes is None:
            problems.append(f"approvals: {problem}. It counts for nothing; an approver records a new approval with `medharness item approve`.")
            continue
        valid.append(Approval(uid, record.get("release"), tuple(record["roles"]), hashes, approver,
                              str(record.get("signed_at") or ""), str(record.get("statement") or ""), record["key"],
                              unproven_presence(*roster.by_fingerprint[record["key"]])))
    return valid, problems


@dataclass
class Standing:
    """The approvals on file for a DHF whose project keeps an approvers list."""
    store: DHFStore
    roster: Roster
    approvals: list[Approval]
    problems: list[str]


def read_standing(dhf_path: Path) -> Standing | None:
    """None when the project keeps no approvers list: approvals are off."""
    approvers = load_approvers(dhf_path)
    if approvers is None:
        return None
    store = open_store(dhf_path)
    roster = Roster(approvers)
    approvals, problems = evaluate(dhf_path, roster)
    return Standing(store, roster, approvals, problems)
