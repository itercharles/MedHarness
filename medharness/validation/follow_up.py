"""`verify dhf` keeps a CR's follow-up in view until a CR takes it up (SRS-088)."""

from __future__ import annotations

from pathlib import Path

import yaml

from medharness.validation import impact
from medharness.validation.case import Case, check, invoke
from medharness.validation.project import dimensions, edit, item_path, starter

REASON = "the plans' intended use belongs in a documentation change"


def handed_on(root: Path) -> None:
    """The starter with CR-001 completed, its regulatory dimension handed on to a later change."""
    starter(root, "FollowUp")
    record = [dict(d, verdict="follow_up", reason=REASON) if d["dimension"] == "regulatory" else d
              for d in dimensions()]
    edit(root, "CR-001", status="completed", impact_analysis={"dimensions": record})


def _follow_up_lines(root: Path) -> tuple[int, list[str]]:
    code, _, stderr = invoke(root, "verify", "dhf")
    return code, [line for line in stderr.splitlines() if line.startswith("WARN [follow-up] ")]


def follow_up_stays_in_view(root: Path) -> None:
    code, lines = _follow_up_lines(root)
    check(code == 0, f"verify dhf exited {code}; a follow-up never blocks")
    want = f"CR-001: its regulatory follow-up is taken up by no CR: {REASON}"
    check(any(want in line for line in lines), f"no warning says {want!r}: {lines}")


def taking_it_up_clears_it(root: Path) -> None:
    source = item_path(root, "CR-001")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    taken = [dict(d, verdict="required", reason="the plans are aligned here", follows_up=["CR-001"])
             if d["dimension"] == "regulatory" else d for d in dimensions()]
    data.update(id="CR-002", impact_analysis={"dimensions": taken})
    source.with_name("CR-002.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    code, lines = _follow_up_lines(root)
    check(code == 0 and lines == [], f"verify dhf exited {code} and still warns: {lines}")


def follows_up_must_name_a_follow_up(root: Path) -> None:
    path = item_path(root, "CR-001")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for entry in data["impact_analysis"]["dimensions"]:
        if entry["dimension"] == "regulatory":
            entry["follows_up"] = ["CR-001"]
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    code, answer, _ = invoke(root, "verify", "impact", "--cr", "CR-001", "--since-ref", "main")
    want = "CR-001: its regulatory dimension follows up CR-001, which has no regulatory follow_up to take up."
    check(code == 1 and want in answer["errors"], f"exited {code}; errors: {answer['errors']}")


CASES = [
    Case("follow_up_stays_in_view", "SRS-088", ("T1",), handed_on, follow_up_stays_in_view, tools=()),
    Case("taking_it_up_clears_it", "SRS-088", ("T2",), handed_on, taking_it_up_clears_it, tools=()),
    Case("follows_up_must_name_a_follow_up", "SRS-088", ("T3",), impact.sys_change, follows_up_must_name_a_follow_up),
]
