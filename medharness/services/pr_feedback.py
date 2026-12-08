"""What a reviewer asked for on a PR, putting a run's work back on it, and the session a revision resumes."""

from __future__ import annotations

import json
from pathlib import Path

from medharness.services import git
from medharness.services.gh import gh
from medharness.services.stage_run import _step, _warning


def _pr_base(pr_number: int) -> str | None:
    """The branch the PR targets, as a remote ref; None when GitHub will not say."""
    rc, base = gh(["pr", "view", str(pr_number), "--json", "baseRefName", "-q", ".baseRefName"])
    return f"origin/{base}" if rc == 0 and base else None


def _pr_feedback(pr_number: int, steps: list, warnings: list) -> dict | None:
    """The PR's review feedback, or None when it has none to act on.

    `--pr` says the run belongs to that PR; it revises only when a reviewer has
    asked for a change on the current commit, so a new or approved PR generates.
    """
    feedback = _get_pr_feedback(pr_number)
    warnings.extend(feedback["warnings"])
    steps.append(_step("fetch_pr_feedback", "warning" if feedback["warnings"] else "ok"))
    said = feedback["diagnostics"]["comments"] + feedback["diagnostics"]["reviews"]
    return feedback if said else None


def _push_to_pr(repo_root: Path, pr_number: int, message: str, errors: list[dict]) -> None:
    """Commit the run's work and push it to the PR's branch."""
    rc, branch = gh(["pr", "view", str(pr_number), "--json", "headRefName", "-q", ".headRefName"])
    if rc != 0 or not branch:
        errors.append({"field": "pr_push", "issue": f"pr: the branch of PR #{pr_number} could not be read: {branch}",
                       "fix": "Check GH_TOKEN and that the PR exists."})
        return
    problem = git.commit_and_push(repo_root, message, branch)
    if problem:
        errors.append({"field": "pr_push", "issue": f"pr: the run's work did not reach PR #{pr_number}: {problem}",
                       "fix": "Commit and push the working tree by hand; nothing was lost locally."})


def _json_pages(out: str) -> object:
    """`gh api --paginate` output: one JSON value, or one array per page written back to back."""
    decoder, values, at = json.JSONDecoder(), [], 0
    while (at := len(out) - len(out[at:].lstrip())) < len(out):
        value, at = decoder.raw_decode(out, at)
        values.append(value)
    if len(values) > 1 and all(isinstance(v, list) for v in values):
        return [entry for page in values for entry in page]
    return values[0] if values else []


#: Who may tell the agent what to change. A review is text a shell-capable agent acts on, and
#: on a public repository anyone can leave one.
_TRUSTED = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})


def _get_pr_feedback(pr_number: int) -> dict:
    """What reviewers asked to change on the PR's current commit, via gh.

    An approval asks for nothing, and a review of an earlier commit was about
    code that has since changed; neither is feedback to revise from. What is:
    a review requesting changes, or a review with something to say — a body or
    inline comments — on the commit the PR now points at.
    """

    def _fetch(kind: str, path: str, *paginate: str) -> tuple[object, dict | None]:
        rc, out = gh(["api", f"repos/{{owner}}/{{repo}}/pulls/{pr_number}{path}", *paginate])
        if rc != 0:
            return [], _warning(f"github_{kind}_unavailable", f"github: the {kind} fetch failed: {out}.")
        try:
            return _json_pages(out), None
        except json.JSONDecodeError as exc:
            return [], _warning(f"github_{kind}_decode_error",
                                f"github: the {kind} response could not be decoded: {exc}.")

    pull, pull_warning = _fetch("pull", "")
    # GitHub answers 30 per page, oldest first: unpaginated, a long PR's reviews of its head are cut off.
    comments, comments_warning = _fetch("comments", "/comments", "--paginate")
    reviews, reviews_warning = _fetch("reviews", "/reviews", "--paginate")
    head = pull.get("head", {}).get("sha") if isinstance(pull, dict) else None

    with_comments = {c.get("pull_request_review_id") for c in comments if isinstance(c, dict)}
    on_head = [r for r in reviews
               if isinstance(r, dict) and (head is None or r.get("commit_id") == head)]
    outsiders = [r for r in on_head if r.get("author_association") not in _TRUSTED]
    asked = [
        r for r in on_head
        if r.get("author_association") in _TRUSTED
        and (r.get("state") == "CHANGES_REQUESTED"
             or (r.get("state") == "COMMENTED"
                 and ((r.get("body") or "").strip() or r.get("id") in with_comments)))
    ]
    asked_ids = {r.get("id") for r in asked}
    asked_comments = [c for c in comments
                      if isinstance(c, dict) and c.get("pull_request_review_id") in asked_ids]
    return {
        "prompt_text": json.dumps({"reviews": asked, "comments": asked_comments}, indent=2),
        "diagnostics": {"comments": len(asked_comments), "reviews": len(asked)},
        "warnings": [w for w in (pull_warning, comments_warning, reviews_warning) if w] + ([_warning(
                         "untrusted_reviews_ignored",
                         f"github: {len(outsiders)} review(s) by someone who is not an owner, member or collaborator "
                         f"were not given to the agent.")] if outsiders else []),
    }


def _auto_post_pr_feedback(pr_number: int, cr_id: str, result: dict, *, token: str = "") -> list[str]:
    """Post warning and error comments to the PR. Returns list of posted comment URLs."""
    comments: list[str] = []

    warnings = result.get("warnings") or []
    if warnings:
        lines = "\n".join(
            f"- {w.get('message', '')}" for w in warnings
        )
        url = post_pr_comment(pr_number, f"⚠️ **Warnings for {cr_id}:**\n\n{lines}", token=token)
        if url:
            comments.append(url)

    errors = result.get("errors") or []
    if result.get("outcome") == "completed_with_errors" and errors:
        lines = "\n".join(
            f"- {e.get('issue', '')}\n  _Fix:_ {e.get('fix', '')}"
            for e in errors
        )
        url = post_pr_comment(
            pr_number,
            f"⚠️ **Validation errors for {cr_id}:**\n\n{lines}",
            token=token,
        )
        if url:
            comments.append(url)

    return comments


def post_pr_comment(pr_number: int | str, body: str, *, token: str = "") -> str:
    """Post a comment on a PR. Returns the comment URL or empty string on failure."""
    rc, out = gh(["pr", "comment", str(pr_number), "--body", body], token=token, timeout=15)
    return out if rc == 0 else ""


#: The account a workflow's GITHUB_TOKEN comments as, which is what `put_session` posts with in CI.
#: GitHub gives it no author association, yet only a workflow of the repository can post as it.
_HARNESS_LOGINS = frozenset({"github-actions", "github-actions[bot]"})

_MARKER_START = "<!-- claude-session:"
_MARKER_END = "-->"


def put_session(pr_number: int | str, session_id: str, *, token: str = "") -> str:
    """Store a Claude session ID as a PR comment marker.

    Returns the URL of the comment (or empty string on failure).
    """
    body = f"{_MARKER_START} {session_id} {_MARKER_END}"
    rc, out = gh(["pr", "comment", str(pr_number), "--body", body], token=token, timeout=15)
    return out if rc == 0 else ""


def get_session(pr_number: int | str, *, token: str = "") -> str:
    """Retrieve the last stored Claude session ID from PR comments.

    Returns the session ID string (empty if not found).
    """
    rc, out = gh(["pr", "view", str(pr_number), "--json", "comments"], token=token, timeout=15)
    try:
        comments = json.loads(out).get("comments") or [] if rc == 0 else []
    except (json.JSONDecodeError, AttributeError):
        return ""
    # Anyone can comment on a public PR; the session the agent resumes is not theirs to pick.
    markers = [
        body.strip() for c in comments if isinstance(c, dict)
        and (c.get("authorAssociation") in _TRUSTED or (c.get("author") or {}).get("login") in _HARNESS_LOGINS)
        and (body := str(c.get("body") or "")).startswith(_MARKER_START)
    ]
    if not markers:
        return ""
    return markers[-1].removeprefix(_MARKER_START).removesuffix(_MARKER_END).strip()
