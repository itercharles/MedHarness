"""Git: what a branch changed, committing and pushing a run's work, and where a branch left its base."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

DEFAULT_SINCE_REF = "origin/main"

# Without this git writes a path with non-ASCII characters as a quoted, octal-escaped string,
# which matches no `--code-path` and names no file.
_PLAIN_PATHS = ("-c", "core.quotePath=false")


class DiffUnavailable(Exception):
    """git could not produce the diff — not the same answer as an empty one."""


def _branch_point(repo_root: Path, since_ref: str) -> str:
    """Where the branch left ``since_ref``, so work that landed on it since is not the branch's.

    Raises DiffUnavailable when git is missing or there is no common ancestor — an
    unfetched ref, or a shallow clone too short to reach the fork. During an uncommitted
    merge it is the base the merge commit will have: HEAD alone does not hold what came in yet.
    """
    tips = ["HEAD", *(["MERGE_HEAD"] if commit_of(repo_root, "MERGE_HEAD") else [])]
    try:
        result = subprocess.run(
            ["git", "merge-base", since_ref, *tips],
            capture_output=True, text=True, cwd=str(repo_root), check=False,
        )
    except FileNotFoundError as exc:
        raise DiffUnavailable("git is not installed") from exc
    if result.returncode != 0:
        reason = (result.stderr or "").strip().splitlines()
        raise DiffUnavailable(reason[0] if reason else f"no common ancestor of {since_ref} and HEAD")
    return result.stdout.strip()


def resolve_since_ref(repo_root: Path, explicit: str | None = None) -> str:
    """What the branch is compared against: what the caller named, else the branch
    ``origin``'s HEAD points at, else ``origin/main``; in a repository with no remote, the
    local ``main`` or ``master``. A remote that was not fetched is not replaced by a local
    branch, which may be behind it."""
    if explicit:
        return explicit
    if _remotes(repo_root) == []:
        return next((b for b in ("main", "master") if commit_of(repo_root, f"refs/heads/{b}")), DEFAULT_SINCE_REF)
    try:
        done = subprocess.run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                              capture_output=True, text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return DEFAULT_SINCE_REF
    ref = done.stdout.strip()
    return ref if done.returncode == 0 and ref else DEFAULT_SINCE_REF


def _remotes(repo_root: Path) -> list[str] | None:
    """The repository's remotes; None outside a repository or without git."""
    try:
        done = subprocess.run(["git", "remote"], capture_output=True, text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return None
    return done.stdout.split() if done.returncode == 0 else None


def how_to_reach(repo_root: Path, since_ref: str) -> str:
    """What to do when the diff against *since_ref* could not be read."""
    remotes = _remotes(repo_root)
    if remotes is None:
        return "Work in a git repository: `git init -b main`, commit the DHF, and start a branch for the change."
    if not remotes:
        return "Pass --since-ref with the branch the work started from; it needs at least one commit."
    return (f"Fetch it (`git fetch origin main`), or pass --since-ref with a ref that exists here. "
            f"A shallow clone may not reach {since_ref}.")


def compute_diff(
    repo_root: Path,
    since_ref: str,
    *paths: str,
) -> str | None:
    """Return git diff output.

    Returns:
        ``""`` for a legitimate empty diff (git ran, no changes since ``since_ref``).
        ``None`` for an environment failure (git missing, ref unfetched, etc.) —
        callers should treat this as un-checkable rather than as "no changes".
        Otherwise the diff text.
    """
    try:
        base = _branch_point(repo_root, since_ref)
        result = subprocess.run(
            ["git", *_PLAIN_PATHS, "diff", "--relative", base, "--", *paths],
            capture_output=True,
            text=True,
            cwd=str(repo_root),
            check=False,
        )
        untracked = subprocess.run(
            ["git", *_PLAIN_PATHS, "ls-files", "--others", "--exclude-standard", "--", *paths],
            capture_output=True, text=True, cwd=str(repo_root), check=False,
        )
    except (FileNotFoundError, DiffUnavailable):
        return None
    if result.returncode != 0 or untracked.returncode != 0:
        return None
    # A file the agent created and left uncommitted is part of the work; `git diff <base>` omits it.
    new_files = []
    for path in untracked.stdout.splitlines():
        added = subprocess.run(["git", *_PLAIN_PATHS, "diff", "--no-index", "--", os.devnull, path],
                               capture_output=True, text=True, cwd=str(repo_root), check=False)
        if added.returncode > 1:
            return None
        new_files.append(added.stdout)
    return (result.stdout or "") + "".join(new_files)


def head(repo_root: Path) -> str | None:
    """The commit HEAD names, or None outside a repository or without git."""
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def dirty_paths(repo_root: Path) -> set[str]:
    """Every path the working tree differs from HEAD in, untracked files included. Empty without git."""
    try:
        done = subprocess.run(["git", *_PLAIN_PATHS, "status", "--porcelain", "--untracked-files=all"],
                              capture_output=True, text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return set()
    paths: set[str] = set()
    for line in done.stdout.splitlines() if done.returncode == 0 else []:
        entry = line[3:]
        paths.update(part.strip('"') for part in entry.split(" -> "))
    return paths


def commit_of(repo_root: Path, ref: str) -> str | None:
    """The commit *ref* names, peeling an annotated tag; None when it names none."""
    try:
        done = subprocess.run(["git", "rev-list", "-n", "1", ref], capture_output=True,
                              text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return None
    return done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else None


def uncommitted(repo_root: Path, untracked_under: Path, ignore: list[Path]) -> list[str] | None:
    """Paths where the tree's content is not HEAD's: tracked files that differ, and untracked ones under *untracked_under*.

    Paths under any of *ignore* are left out. None outside a repository or without git.
    """
    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], capture_output=True, text=True, cwd=str(repo_root), check=False)

    try:
        top = run("rev-parse", "--show-toplevel")
        status = run("-c", "core.quotePath=false", "status", "--porcelain", "-z", "--untracked-files=all")
    except FileNotFoundError:
        return None
    if top.returncode != 0 or status.returncode != 0:
        return None
    root = Path(top.stdout.strip())
    skipped = [p.resolve() for p in ignore]
    watched = untracked_under.resolve()
    entries = status.stdout.split("\0")
    changed: list[str] = []
    index = 0
    while index < len(entries) and entries[index]:
        code, path = entries[index][:2], entries[index][3:]
        paths = [path]
        if code[0] in "RC":
            index += 1
            paths.append(entries[index])
        index += 1
        for each in paths:
            absolute = (root / each).resolve()
            if any(absolute == s or s in absolute.parents for s in skipped):
                continue
            if code == "??" and watched not in absolute.parents:
                continue
            changed.append(each)
    return sorted(changed)


def uncommit_since(repo_root: Path, start: str | None) -> list[str]:
    """Undo commits made after ``start``, keeping their changes staged.

    Returns the commits undone, oldest first.
    """
    if not start:
        return []
    listed = subprocess.run(["git", "rev-list", "--reverse", f"{start}..HEAD"],
                            capture_output=True, text=True, cwd=str(repo_root), check=False)
    commits = listed.stdout.split() if listed.returncode == 0 else []
    if commits:
        subprocess.run(["git", "reset", "--soft", start], cwd=str(repo_root),
                       capture_output=True, check=True)
    return commits


def commit_and_push(repo_root: Path, message: str, branch: str) -> str | None:
    """Stage everything, commit it if anything changed, push to ``branch``.

    Returns why it failed, or None.
    """
    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              cwd=str(repo_root), check=False)

    run("add", "-A")
    if run("diff", "--cached", "--quiet").returncode != 0:
        committed = run("commit", "-m", message)
        if committed.returncode != 0:
            return (committed.stderr or committed.stdout).strip()
    pushed = run("push", "origin", f"HEAD:{branch}")
    return None if pushed.returncode == 0 else (pushed.stderr or pushed.stdout).strip()


def collect_path_changes(
    repo_root: Path,
    since_ref: str,
    *paths: str,
) -> dict[str, list[str]]:
    """Return ``{created, updated, deleted}`` lists of file paths the branch changed since it left ``since_ref``.

    Paths are relative to ``repo_root``, also when the repository's top is above it: without
    `--relative` git names tracked files from the top and untracked ones from ``repo_root``.
    Raises DiffUnavailable when git is missing or the diff fails — an unfetched
    ref in a shallow clone, or no remote at all — with git's own reason.
    """
    base = _branch_point(repo_root, since_ref)
    try:
        result = subprocess.run(
            ["git", *_PLAIN_PATHS, "diff", "--relative", "--name-status", "--no-renames", base, "--", *paths],
            capture_output=True,
            text=True,
            cwd=str(repo_root),
            check=False,
        )
    except FileNotFoundError as exc:
        raise DiffUnavailable("git is not installed") from exc
    if result.returncode != 0:
        reason = (result.stderr or "").strip().splitlines()
        raise DiffUnavailable(reason[0] if reason else f"git diff {since_ref} exited {result.returncode}")

    created: list[str] = []
    updated: list[str] = []
    deleted: list[str] = []
    # `git diff` compares tracked files only; a file an agent created and left
    # uncommitted is a change too.
    untracked = subprocess.run(
        ["git", *_PLAIN_PATHS, "ls-files", "--others", "--exclude-standard", "--", *paths],
        capture_output=True, text=True, cwd=str(repo_root), check=False,
    )
    created.extend(line for line in (untracked.stdout or "").splitlines() if line)
    for line in (result.stdout or "").splitlines():
        if not line:
            continue
        # Lines: "A\tpath", "M\tpath", "D\tpath". Renames are off: a file moved to another
        # name is the old item deleted and a new one created, and must read as both.
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status_code = parts[0]
        if status_code.startswith("A"):
            created.append(parts[1])
        elif status_code.startswith("M"):
            updated.append(parts[1])
        elif status_code.startswith("D"):
            deleted.append(parts[1])
    return {"created": created, "updated": updated, "deleted": deleted}


def added_line_counts(repo_root: Path, since_ref: str, *paths: str) -> dict[str, int]:
    """Lines each tracked file gained since the branch left ``since_ref``, working tree included."""
    base = _branch_point(repo_root, since_ref)
    result = subprocess.run(
        ["git", *_PLAIN_PATHS, "diff", "--relative", "--numstat", "--no-renames", base, "--", *paths],
        capture_output=True, text=True, cwd=str(repo_root), check=False,
    )
    if result.returncode != 0:
        raise DiffUnavailable((result.stderr or "").strip().splitlines()[0] if result.stderr else "git diff failed")
    counts: dict[str, int] = {}
    for line in result.stdout.splitlines():
        added, _, path = line.split("\t", 2)
        if added.isdigit():
            counts[path] = int(added)
    return counts


def file_at_branch_point(repo_root: Path, since_ref: str, path: str) -> str | None:
    """A file, *path* relative to ``repo_root``, as it was where the branch left ``since_ref``; None when it did not exist there."""
    base = _branch_point(repo_root, since_ref)
    result = subprocess.run(["git", "show", f"{base}:./{path}"], capture_output=True, text=True,
                            cwd=str(repo_root), check=False)
    return result.stdout if result.returncode == 0 else None


def committed_versions(directory: Path, name: str) -> list[str]:
    """Each content the file *name* in *directory* had in a commit reachable from HEAD, newest first."""
    try:
        log = subprocess.run(["git", "log", "--format=%H", "HEAD", "--", name], capture_output=True, text=True,
                             cwd=str(directory), check=False)
    except FileNotFoundError:
        return []
    shas = log.stdout.split() if log.returncode == 0 else []
    shown = (subprocess.run(["git", "show", f"{sha}:./{name}"], capture_output=True, text=True,
                            cwd=str(directory), check=False) for sha in shas)
    return [s.stdout for s in shown if s.returncode == 0]


def in_history(repo_root: Path, path: str) -> bool:
    """Whether any commit reachable from HEAD touched *path*: the branch's own history, no other ref needed."""
    result = subprocess.run(["git", *_PLAIN_PATHS, "log", "-1", "--format=%H", "HEAD", "--", path],
                            capture_output=True, text=True, cwd=str(repo_root), check=False)
    return result.returncode == 0 and bool(result.stdout.strip())


def first_commit(repo_root: Path, path: str) -> tuple[str, str] | None:
    """The commit reachable from HEAD that added *path*, and its date; None when no such commit exists."""
    try:
        done = subprocess.run(["git", *_PLAIN_PATHS, "log", "--diff-filter=A", "--format=%H %as", "HEAD", "--", path],
                              capture_output=True, text=True, cwd=str(repo_root), check=False)
    except FileNotFoundError:
        return None
    lines = done.stdout.split("\n") if done.returncode == 0 else []
    added = [line for line in lines if line.strip()]
    if not added:
        return None
    sha, date = added[-1].split(" ", 1)
    return sha, date


def collect_dhf_item_changes(repo_root: Path, since_ref: str, dhf_path: Path | str = "DHF") -> dict[str, list[str]]:
    """Return ``{created, updated, deleted}`` lists of DHF item IDs changed since ``since_ref``.

    Item IDs are extracted as the file stem (e.g. ``DHF/items/01_sys/SYS-001.yaml``
    becomes ``"SYS-001"``). Non-YAML files under ``DHF/items/`` are skipped.
    """
    raw = collect_path_changes(repo_root, since_ref, f"{Path(dhf_path).resolve().name}/items/")
    out: dict[str, list[str]] = {"created": [], "updated": [], "deleted": []}
    for bucket in out:
        for path in raw[bucket]:
            p = Path(path)
            if p.suffix.lower() != ".yaml":
                continue
            out[bucket].append(p.stem)
    return out


def collect_code_changes(repo_root: Path, since_ref: str, dhf_path: Path | str = "DHF") -> list[str]:
    """Every file the branch changed since ``since_ref`` outside the DHF, whatever the change."""
    dhf = os.path.relpath(Path(dhf_path).resolve(), repo_root.resolve())
    changes = collect_path_changes(repo_root, since_ref, ".", f":(exclude){dhf}", ":(exclude)docs/reviews")
    return sorted({path for paths in changes.values() for path in paths})


#: How far back `cr_history` reads, in first-parent commits of the base branch.
HISTORY_DEPTH = 500


def is_shallow(repo_root: Path) -> bool:
    done = subprocess.run(["git", "rev-parse", "--is-shallow-repository"],
                          capture_output=True, text=True, cwd=str(repo_root), check=False)
    return done.stdout.strip() == "true"


def cr_history(repo_root: Path, since_ref: str, dhf_path: Path | str, cr_code: str) -> dict[str, tuple[set[str], set[str]]]:
    """Per CR named in a commit subject on ``since_ref``'s first-parent history, the item IDs and code files it changed.

    A merge is read against its first parent, so a merged pull request is one change; a commit
    whose subject names no CR is left out. Empty when ``since_ref`` cannot be read.
    """
    import re

    dhf = os.path.relpath(Path(dhf_path).resolve(), repo_root.resolve())
    names = re.compile(rf"\b{re.escape(cr_code)}-\d+")
    done = subprocess.run(
        ["git", *_PLAIN_PATHS, "log", "--first-parent", "-m", "--name-only", "--format=\x1e%s",
         "-n", str(HISTORY_DEPTH), since_ref, "--"],
        capture_output=True, text=True, cwd=str(repo_root), check=False,
    )
    if done.returncode != 0:
        return {}
    history: dict[str, tuple[set[str], set[str]]] = {}
    for block in done.stdout.split("\x1e")[1:]:
        subject, *paths = block.split("\n")
        cr = names.search(subject)
        if cr is None:
            continue
        items, code = history.setdefault(cr.group(0), (set(), set()))
        for path in filter(None, paths):
            if path.startswith(f"{dhf}/items/") and path.endswith(".yaml"):
                items.add(Path(path).stem)
            elif not path.startswith((f"{dhf}/", "docs/reviews/")):
                code.add(path)
    return history


#: Said by every command that answers from the repository's diff.
FILES_IN_GIT = (
    "`{command}` compares files in Git, and this DHF keeps its items in the "
    "'{store}' store. Use a DHF whose store is 'yaml' for it."
)
