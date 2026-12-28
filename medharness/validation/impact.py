"""`verify impact`: the CR's record settles everything the branch reaches (SRS-007 to SRS-015, SRS-075, SRS-107, SRS-113).

The seeded project covers SRS-007 T4, SRS-008 T2, SRS-009 T2 and T3, SRS-010 T4, SRS-011 T3, SRS-012 T3, SRS-013 T5 and T6, SRS-075 T5.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from medharness.validation.case import Case, check, invoke
from medharness.validation.project import commit_base, dimensions, edit, edit_on_main, git, init_repo, item_path, starter

REVIEWED = ["CRS-001", "SRS-001", "SYSARCH-001", "RCM-001"]


def _analysis(anchors: list[str], unchanged: list[str]) -> dict:
    return {
        "assumptions": ["the request means what it says"],
        "anchors": [{"id": uid, "evidence": "named in the request"} for uid in anchors],
        "unchanged": [{"id": uid, "reason": "still holds after the change"} for uid in unchanged],
        "created": [],
        "dimensions": dimensions(*anchors, *unchanged),
    }


def item_branch(root: Path) -> None:
    """The starter on `main`, and a branch with nothing changed yet."""
    starter(root, "Impact")
    commit_base(root)


def sys_change(root: Path) -> None:
    """SYS-001 changed on the branch, with a CR whose record settles everything it reaches."""
    item_branch(root)
    edit(root, "SYS-001", content="The dose is scaled by the calibration factor.")
    edit(root, "CR-001", affected_items=["SYS-001"], reviewed_items=REVIEWED,
         affected_risk_items=["RCM-001", "RISK-001"], impact_analysis=_analysis(["SYS-001"], REVIEWED))


def code_change(root: Path) -> None:
    """MODULE-001 owns src/dose.py; the branch changes that file and nothing in the DHF."""
    starter(root, "Impact")
    edit(root, "MODULE-001", paths=["src/dose.py"])
    (root / "src").mkdir()
    (root / "src" / "dose.py").write_text("DOSE = 1\n", encoding="utf-8")
    commit_base(root)
    (root / "src" / "dose.py").write_text("DOSE = 2\n", encoding="utf-8")
    _review(root, [])


def _review(root: Path, reviewed: list[str], changed: tuple[str, ...] = ()) -> None:
    record = _analysis([], reviewed)
    record["dimensions"] = dimensions(*changed, *reviewed)
    edit(root, "CR-001", reviewed_items=reviewed, impact_analysis=record)


def _impact(root: Path, cr: str = "CR-001", since: str = "main") -> tuple[int, dict, str]:
    return invoke(root, "verify", "impact", "--cr", cr, "--since-ref", since)


def _impact_without_a_cr(root: Path) -> tuple[int, dict, str]:
    return invoke(root, "verify", "impact", "--since-ref", "main")


def _fails(root: Path, *needles: str) -> dict:
    code, answer, _ = _impact(root)
    check(code == 1 and answer["passed"] is False, f"exited {code} with passed={answer['passed']}: {answer['errors']}")
    for needle in needles:
        check(any(needle in e for e in answer["errors"]), f"no error says {needle!r}: {answer['errors']}")
    return answer


def _passes(root: Path) -> None:
    code, answer, _ = _impact(root)
    check(code == 0 and answer["passed"] is True and answer["errors"] == [], f"exited {code}; errors: {answer['errors']}")


def _unsettled(answer: dict) -> list[str]:
    return sorted(e.split(":")[0] for e in answer["errors"] if ": depends on " in e)


# --- SRS-007: dependents -------------------------------------------------------------------------

def _change_sys_only(root: Path, **cr) -> None:
    edit(root, "SYS-001", content="The dose is scaled by the calibration factor.")
    edit(root, "CR-001", affected_items=["SYS-001"], **cr)


def dependents_are_named(root: Path) -> None:
    _change_sys_only(root)
    answer = _fails(root, "SRS-001: depends on SYS-001, which this branch changes")
    check(_unsettled(answer) == ["RCM-001", "SRS-001", "SYSARCH-001"], f"unsettled: {_unsettled(answer)}")


def changed_dependent_reaches_its_own(root: Path) -> None:
    _change_sys_only(root, reviewed_items=["SYSARCH-001", "RCM-001"])
    edit(root, "SRS-001", content="Followed the change.")
    edit(root, "CR-001", affected_items=["SYS-001", "SRS-001"])
    answer = _fails(root)
    check(_unsettled(answer) == ["SWDD-001"], f"unsettled: {_unsettled(answer)}")


def depth_is_configurable(root: Path) -> None:
    _change_sys_only(root, reviewed_items=["SRS-001", "SYSARCH-001", "RCM-001"])
    global_yaml = root / "DHF" / "config" / "global.yaml"
    original = global_yaml.read_text(encoding="utf-8")
    global_yaml.write_text(original + "\nimpact_depth: 2\n", encoding="utf-8")
    deeper = _fails(root)
    check(_unsettled(deeper) == ["SWDD-001"], f"depth 2 reached {_unsettled(deeper)}")
    global_yaml.write_text(original + "\nimpact_depth: 0\n", encoding="utf-8")
    _, off, _ = _impact(root)
    check(_unsettled(off) == [], f"depth 0 reached {_unsettled(off)}")


# --- SRS-008, SRS-009: parents and risk controls -------------------------------------------------

def unsettled_parent(root: Path) -> None:
    git(root, "checkout", "main", "--", str(item_path(root, "SYS-001").relative_to(root)))
    edit(root, "SRS-001", content="The module applies the calibration factor.")
    edit(root, "CR-001", affected_items=["SRS-001"], reviewed_items=["SWDD-001"],
         impact_analysis=_analysis(["SRS-001"], ["SWDD-001"]))
    answer = _fails(root)
    check(any("SRS-001 changed but its parent SYS-001" in e
              for e in answer["errors"]), f"the parent is not named: {answer['errors']}")


def risk_control_left_out(root: Path) -> None:
    edit(root, "CR-001", affected_risk_items=[])
    _fails(root, "RCM-001 controls SYS-001, which changed, but RCM-001 is not in `affected_risk_items`",
           "RISK-001 is mitigated by RCM-001")


# --- SRS-010, SRS-011: code reaches its module ---------------------------------------------------

def two_designs(root: Path) -> None:
    """MODULE-001 owns src/; SWDD-001 describes dose.py, SWDD-002 export.py, for a requirement each."""
    _two_designs(root)
    commit_base(root)
    _review(root, [])


def _two_designs(root: Path, **second) -> None:
    starter(root, "Impact")
    edit(root, "MODULE-001", paths=["src/"])
    edit(root, "SWDD-001", paths=["src/dose.py"])
    for uid, extra in (("MODULE-002", {"paths": ["lib/"]}), ("SRS-002", {}),
                       ("SWDD-002", {"implements": ["SRS-002"], "paths": ["src/export.py"], **second})):
        source = item_path(root, uid.replace("002", "001"))
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
        data.update(id=uid, title=f"Export the dose report, {uid}", **extra)
        (source.parent / f"{uid}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    (root / "src").mkdir()
    for name in ("dose", "export", "shared"):
        (root / "src" / f"{name}.py").write_text("VALUE = 1\n", encoding="utf-8")


def _reached(root: Path, *files: str) -> set[str]:
    git(root, "checkout", "--", "src")
    for name in files:
        (root / "src" / f"{name}.py").write_text("VALUE = 2\n", encoding="utf-8")
    errors = _fails(root)["errors"]
    asked = [(e.split(" and through ")[1].split()[0], e.split(" it reaches ")[1].split(":")[0].split(", ")) for e in errors]
    check(len({design for design, _ in asked}) == len(asked), f"a design has more than one finding: {errors}")
    items = [uid for _, reached in asked for uid in reached]
    check(len(items) == len(set(items)), f"an item is asked about more than once: {errors}")
    return set(items)


def file_reaches_the_design_that_names_it(root: Path) -> None:
    check(_reached(root, "dose") == {"SWDD-001", "SRS-001"}, "dose.py reaches other than its own design")
    check(_reached(root, "dose", "export") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"}, "a design is left out")
    edit_on_main(root, "SWDD-002", paths=[])
    check(_reached(root, "dose") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"},
          "a design that names no file is left out")


def another_module(root: Path) -> None:
    """As `two_designs`, with SWDD-002 in MODULE-002, which owns lib/, though it describes dose.py."""
    _two_designs(root, module=["MODULE-002"], paths=["src/dose.py"])
    commit_base(root)
    _review(root, [])


def file_reaches_a_design_of_another_module_that_names_it(root: Path) -> None:
    check(_reached(root, "dose") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"}, "a design of another module is left out")
    check(_reached(root, "shared") == {"SWDD-001", "SRS-001"}, "a file it does not name reaches it")
    edit_on_main(root, "SWDD-001", paths=["src/export.py"])
    check(_reached(root, "dose") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"},
          "a design of another module narrowed what the file reaches in its own")


def design_that_names_only_another_module_describes_its_own(root: Path) -> None:
    edit_on_main(root, "SWDD-002", module=["MODULE-001"], paths=["lib/report.py"])
    check(_reached(root, "dose") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"}, "the design dropped out of its own module")


def change_git_reports_otherwise_reaches_its_module(root: Path) -> None:
    """A file that became a link, one whose name git quotes, and a submodule at another commit."""
    dose = root / "src" / "dose.py"
    dose.unlink()
    dose.symlink_to("export.py")
    _fails(root, "src/dose.py: changed")
    git(root, "checkout", "--", "src")
    quoted = root / "src" / 'dose"2.py'
    quoted.write_text("VALUE = 1\n", encoding="utf-8")
    _fails(root, 'src/dose"2.py: changed')
    quoted.unlink()
    vendored = root / "lib" / "vendor"
    vendored.mkdir(parents=True)
    init_repo(vendored)
    git(vendored, "config", "user.email", "validation@medharness.invalid")
    git(vendored, "config", "user.name", "MedHarness validation")
    git(vendored, "commit", "-q", "--allow-empty", "-m", "1")
    git(root, "stash", "-q")
    git(root, "checkout", "-q", "main")
    edit(root, "MODULE-001", paths=["src/", "lib/vendor/"])
    git(root, "add", "lib/vendor", "DHF")
    git(root, "commit", "-qm", "vendor")
    git(root, "checkout", "-q", "feat")
    git(root, "merge", "-q", "--no-edit", "main")
    git(root, "stash", "pop", "-q")
    git(vendored, "commit", "-q", "--allow-empty", "-m", "2")
    _fails(root, "lib/vendor: changed, and through")


def file_no_design_names_reaches_them_all(root: Path) -> None:
    check(_reached(root, "shared") == {"SWDD-001", "SRS-001", "SWDD-002", "SRS-002"}, "a design is left out")

def changed_file_reaches_its_module(root: Path) -> None:
    answer = _fails(root)
    check(len(answer["errors"]) == 1 and answer["errors"][0].startswith("src/dose.py: "), f"errors: {answer['errors']}")
    said = " ".join(answer["errors"])
    check(all(uid in said for uid in ("MODULE-001", "SWDD-001", "SRS-001")), f"errors: {answer['errors']}")


def deleted_file_reaches_its_module(root: Path) -> None:
    (root / "src" / "dose.py").unlink()
    answer = _fails(root)
    check(answer["errors"][0].startswith("src/dose.py: "), f"errors: {answer['errors']}")


def directory_and_glob_own_their_files(root: Path) -> None:
    (root / "src" / "export.py").write_text("EXPORT = 1\n", encoding="utf-8")
    _review(root, ["SWDD-001", "SRS-001"])
    _fails(root, "src/export.py: changed, but it belongs to no module")
    for paths in (["src/"], ["src/*.py"]):
        edit_on_main(root, "MODULE-001", paths=paths)
        _passes(root)


def unowned_file(root: Path) -> None:
    _review(root, ["SWDD-001", "SRS-001"])
    (root / "src" / "export.py").write_text("EXPORT = 1\n", encoding="utf-8")
    answer = _fails(root)
    check(len(answer["errors"]) == 1 and answer["errors"][0].startswith("src/export.py: ")
          and "belongs to no module" in answer["errors"][0], f"errors: {answer['errors']}")


def unowned_files_of_a_folder(root: Path) -> None:
    _review(root, ["SWDD-001", "SRS-001"])
    names = [f"extra{n}.py" for n in range(7)]
    for path in [*(f"src/{name}" for name in names), "lib/report.py"]:
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_text("VALUE = 1\n", encoding="utf-8")
    errors = _fails(root)["errors"]
    check([e.split(":")[0] for e in errors] == ["lib/report.py", "src/extra0.py"], f"errors: {errors}")
    check(all(name in errors[1] for name in names) and "report.py" not in errors[1], f"a file is left out: {errors}")


def exemptions_can_be_taken_away(root: Path) -> None:
    _review(root, ["SWDD-001", "SRS-001"])
    (root / "README.md").write_text("changed\n", encoding="utf-8")
    _passes(root)
    global_yaml = root / "DHF" / "config" / "global.yaml"
    global_yaml.write_text(global_yaml.read_text(encoding="utf-8") + "\nunowned_paths: []\n", encoding="utf-8")
    answer = _fails(root)
    check(answer["errors"][0].startswith("README.md: ") and "belongs to no module" in answer["errors"][0],
          f"errors: {answer['errors']}")


# --- SRS-012: a CR marked rejected ---------------------------------------------------------------

def _reject(root: Path, *, drop_analysis: bool) -> None:
    path = item_path(root, "CR-001")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if drop_analysis:
        data.pop("impact_analysis", None)
    data["triage_result"] = {"verdict": "rejected", "notes": "duplicate"}
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def rejected_cr_changing_items(root: Path) -> None:
    _reject(root, drop_analysis=True)
    answer = _fails(root)
    check("marked rejected" in answer["errors"][0], f"the first error is not the rejection: {answer['errors']}")
    check(any("`impact_analysis`" in e for e in answer["errors"]), f"the missing record is not reported: {answer['errors']}")


def rejected_cr_changing_code(root: Path) -> None:
    _reject(root, drop_analysis=False)
    answer = _fails(root)
    check("marked rejected" in answer["errors"][0] and any(e.startswith("src/dose.py: ") for e in answer["errors"]),
          f"errors: {answer['errors']}")


# --- SRS-013, SRS-014: the record itself, and what cannot be judged ------------------------------

def no_impact_analysis(root: Path) -> None:
    path = item_path(root, "CR-001")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["impact_analysis"]
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    answer = _fails(root)
    check(any("`impact_analysis`" in e for e in answer["errors"]), f"errors: {answer['errors']}")


def unsettled_anchor(root: Path) -> None:
    record = _analysis(["SYS-001", "UC-001"], REVIEWED)
    edit(root, "CR-001", impact_analysis=record)
    _fails(root, "anchor UC-001 is neither changed nor in `reviewed_items`")


def dimension_denies_the_change(root: Path) -> None:
    record = _analysis(["SYS-001"], REVIEWED)
    record["dimensions"] = dimensions(*REVIEWED)
    edit(root, "CR-001", impact_analysis=record)
    _fails(root, "SYS-001 changed, but dimension 'requirements' does not list it")
    record["dimensions"] = dimensions()
    edit(root, "CR-001", impact_analysis=record)
    _fails(root, "SYS-001 changed, but dimension 'requirements' says not_required")


def reason_says_nothing(root: Path) -> None:
    record = _analysis(["SYS-001"], REVIEWED)
    record["anchors"][0]["evidence"] = "TODO"
    record["unchanged"][0]["reason"] = "x"
    record["dimensions"][-1]["reason"] = "no effect"
    edit(root, "CR-001", impact_analysis=record)
    _fails(root, "anchor SYS-001 `evidence` says nothing: 'TODO'", "unchanged CRS-001 `reason` says nothing: 'x'",
           "dimension 'usability' `reason` says nothing: 'no effect'")


def cr_not_in_the_dhf(root: Path) -> None:
    code, answer, _ = _impact(root, cr="CR-099")
    check(code == 1 and answer["errors"][0].startswith("CR-099: not in the DHF"), f"exited {code}: {answer['errors']}")


def unreachable_ref(root: Path) -> None:
    code, answer, _ = _impact(root, since="origin/nowhere")
    check(code == 1 and answer["errors"][0].startswith("diff: "), f"exited {code}: {answer['errors']}")


# --- SRS-075: a branch with no CR ---------------------------------------------------------------

def _needs_a_cr(root: Path, *needles: str) -> None:
    code, answer, _ = _impact_without_a_cr(root)
    check(code == 1 and answer["passed"] is False, f"exited {code} with passed={answer['passed']}")
    check(len(answer["errors"]) == 1 and all(n in answer["errors"][0] for n in ("names no CR", *needles)),
          f"errors: {answer['errors']}")


def _needs_no_cr(root: Path) -> None:
    code, answer, _ = _impact_without_a_cr(root)
    check(code == 0 and answer["passed"] is True and answer["errors"] == [],
          f"exited {code}; errors: {answer['errors']}")
    check(answer["summary"] == "No change on this branch needs a CR.", f"summary: {answer['summary']}")


def changed_item_needs_a_cr(root: Path) -> None:
    edit(root, "SYS-001", content="Rewritten with no CR.")
    _needs_a_cr(root, "SYS-001")


def changed_owned_file_needs_a_cr(root: Path) -> None:
    _needs_a_cr(root, "src/dose.py")


def only_a_cr_needs_no_cr(root: Path) -> None:
    edit(root, "CR-001", description="Reworded.")
    _needs_no_cr(root)
    shutil.copy(item_path(root, "CR-001"), item_path(root, "CR-001").with_name("REL-001.yaml"))
    _needs_no_cr(root)


def only_docs_and_lockfile_need_no_cr(root: Path) -> None:
    for name in ("README.md", "uv.lock"):
        (root / name).write_text("changed\n", encoding="utf-8")
    _needs_no_cr(root)


def code_no_module_owns_needs_no_cr(root: Path) -> None:
    (root / "src").mkdir()
    (root / "src" / "dose.py").write_text("DOSE = 3\n", encoding="utf-8")
    _needs_no_cr(root)


# --- SRS-015: a record that settles everything passes --------------------------------------------

def complete_record_passes(root: Path) -> None:
    _passes(root)


def reviewing_dependents_settles_them(root: Path) -> None:
    edit(root, "CR-001", reviewed_items=["CRS-001"], impact_analysis=_analysis(["SYS-001"], ["CRS-001"]))
    _fails(root, "SRS-001: depends on")
    edit(root, "CR-001", reviewed_items=REVIEWED, impact_analysis=_analysis(["SYS-001"], REVIEWED))
    _passes(root)


def reviewing_or_changing_what_a_file_reaches(root: Path) -> None:
    _review(root, ["SWDD-001", "SRS-001"])
    _passes(root)
    edit(root, "SWDD-001", content="Applies the new dose constant.")
    edit(root, "SRS-001", content="The dose constant is 2.")
    edit(root, "CR-001", affected_items=["SWDD-001", "SRS-001"])
    _review(root, ["SYS-001", "CRS-001", "SYSARCH-001", "RCM-001"], changed=("SRS-001",))
    _passes(root)


def docs_ci_and_lockfiles_need_no_module(root: Path) -> None:
    _review(root, ["SWDD-001", "SRS-001"])
    for name in ("tests/test_dose.py", "README.md", "docs/guide.md", ".github/workflows/ci.yml", "uv.lock", "web/pnpm-lock.yaml"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("changed\n", encoding="utf-8")
    _passes(root)


def rejected_cr_changing_only_itself(root: Path) -> None:
    git(root, "checkout", "main", "--", str(item_path(root, "SYS-001").relative_to(root)))
    _reject(root, drop_analysis=True)
    _passes(root)


def work_on_main_after_the_fork(root: Path) -> None:
    git(root, "commit", "-qam", "branch work")
    git(root, "checkout", "-q", "main")
    edit(root, "UC-001", content="Landed on main.")
    git(root, "commit", "-qam", "main moved on")
    git(root, "checkout", "-q", "feat")
    _passes(root)


# --- SRS-107: a design's reason covers what it implements ------------------------------------------

def _cover(root: Path, covers: list[str], *, design: str = "SWDD-001", reason: str = "still holds after the change",
           reviewed: tuple[str, ...] = ("SWDD-001", "SRS-001"), own: tuple[str, ...] = ()) -> None:
    _review(root, list(reviewed))
    record = _analysis([], [design, *own])
    record["unchanged"][0].update(reason=reason, covers=covers)
    edit(root, "CR-001", impact_analysis={**record, "dimensions": dimensions(*reviewed)})


def design_covers_what_it_implements(root: Path) -> None:
    _cover(root, [])
    _fails(root, "SRS-001 is in `reviewed_items` but has no `unchanged` entry with a reason")
    stderr = _impact(root)[2]
    check("`covers` of SWDD-001" in stderr, f"stderr: {stderr}")
    _cover(root, ["SRS-001"])
    _passes(root)


def only_a_design_covers(root: Path) -> None:
    _cover(root, ["SWDD-001"], design="SRS-001")
    _fails(root, "unchanged SRS-001 `covers` SWDD-001, but only a design item can cover others")


def design_covers_nothing_else(root: Path) -> None:
    _cover(root, ["SRS-001", "SYS-001"], reviewed=("SWDD-001", "SRS-001", "SYS-001"))
    _fails(root, "unchanged SWDD-001 `covers` SYS-001, which SWDD-001 does not implement")


def changed_design_covers_nothing(root: Path) -> None:
    edit(root, "SWDD-001", content="Applies the new dose constant.")
    edit(root, "CR-001", affected_items=["SWDD-001"])
    _cover(root, ["SRS-001"], reviewed=("SRS-001",))
    _fails(root, "unchanged SWDD-001 `covers` SRS-001, but the branch changes SWDD-001")


def covered_item_is_still_listed(root: Path) -> None:
    _cover(root, ["SRS-001"], reviewed=("SWDD-001",))
    _fails(root, "SRS-001")


def covering_reason_says_something(root: Path) -> None:
    _cover(root, ["SRS-001"], reason="TODO")
    _fails(root, "unchanged SWDD-001 `reason` says nothing: 'TODO'")
    _cover(root, ["SRS-001"], reason="")
    _fails(root, "SWDD-001 is in `reviewed_items` but has no", "SRS-001 is in `reviewed_items` but has no")


def _risk_warnings(root: Path) -> list[str]:
    code, answer, _ = _impact(root)
    check(code == 0, f"exited {code}: {answer['errors']}")
    return [w for w in answer["warnings"] if "the changed code reaches" in w]


def _names_the_control(root: Path, requirement: str) -> None:
    _review(root, ["SRS-001", "SWDD-001"])
    warned = _risk_warnings(root)
    check(len(warned) == 1 and f"reaches {requirement}, controlled by RCM-001 (for RISK-001)" in warned[0], f"warned: {warned}")


def code_reaches_a_controlled_requirement(root: Path) -> None:
    edit_on_main(root, "RCM-001", implements=["SRS-001"])
    _names_the_control(root, "SRS-001")


def code_reaches_a_requirement_under_a_controlled_one(root: Path) -> None:
    _names_the_control(root, "SYS-001")


def naming_a_control_or_a_risk_settles_the_code(root: Path) -> None:
    _review(root, ["SRS-001", "SWDD-001"])
    for risk_item in ("RCM-001", "RISK-001"):
        edit(root, "CR-001", affected_risk_items=[risk_item])
        check(not (warned := _risk_warnings(root)), f"{risk_item} is named, and it warned: {warned}")
    edit(root, "CR-001", affected_risk_items=[])
    _review(root, ["SRS-001", "SWDD-001", "RCM-001"])
    check(not (warned := _risk_warnings(root)), f"RCM-001 is reviewed, and it warned: {warned}")


def changed_requirement_is_asked_about_once(root: Path) -> None:
    edit(root, "SRS-001", content="The software applies the new dose constant.")
    edit(root, "CR-001", affected_items=["SRS-001"], reviewed_items=["SYS-001", "SWDD-001"],
         impact_analysis=_analysis(["SRS-001"], ["SYS-001", "SWDD-001"]))
    code, answer, _ = _impact(root)
    asked = [w for w in answer["warnings"] if "RCM-001" in w]
    check(code == 0 and len(asked) == 1 and "the changed code reaches" not in asked[0], f"exited {code}, warned: {asked}")


def code_beside_a_controlled_part(root: Path) -> None:
    """SRS-001 and SRS-002 are both under SYS-001; the code is SRS-001's, and the control is linked to SYS-001 and SRS-002."""
    starter(root, "Impact")
    edit(root, "MODULE-001", paths=["src/dose.py"])
    path = item_path(root, "SRS-001")
    other = {**yaml.safe_load(path.read_text(encoding="utf-8")), "id": "SRS-002"}
    path.with_name("SRS-002.yaml").write_text(yaml.safe_dump(other), encoding="utf-8")
    edit(root, "RCM-001", implements=["SYS-001", "SRS-002"])
    (root / "src").mkdir()
    (root / "src" / "dose.py").write_text("DOSE = 1\n", encoding="utf-8")
    commit_base(root)
    (root / "src" / "dose.py").write_text("DOSE = 2\n", encoding="utf-8")


def control_of_another_part_is_not_named(root: Path) -> None:
    _review(root, ["SRS-001", "SWDD-001"])
    check(not (warned := _risk_warnings(root)), f"RCM-001 is about SRS-002, and it warned: {warned}")


CASES = [
    Case("code_reaches_a_controlled_requirement", "SRS-113", ("T1",), code_change, code_reaches_a_controlled_requirement),
    Case("code_reaches_a_requirement_under_a_controlled_one", "SRS-113", ("T2",), code_change,
         code_reaches_a_requirement_under_a_controlled_one),
    Case("naming_a_control_or_a_risk_settles_the_code", "SRS-113", ("T3",), code_change,
         naming_a_control_or_a_risk_settles_the_code),
    Case("changed_requirement_is_asked_about_once", "SRS-113", ("T4",), code_change, changed_requirement_is_asked_about_once),
    Case("control_of_another_part_is_not_named", "SRS-113", ("T5",), code_beside_a_controlled_part,
         control_of_another_part_is_not_named),
    Case("design_covers_what_it_implements", "SRS-107", ("T1",), code_change, design_covers_what_it_implements),
    Case("only_a_design_covers", "SRS-107", ("T2",), code_change, only_a_design_covers),
    Case("design_covers_nothing_else", "SRS-107", ("T3",), code_change, design_covers_nothing_else),
    Case("changed_design_covers_nothing", "SRS-107", ("T4",), code_change, changed_design_covers_nothing),
    Case("covered_item_is_still_listed", "SRS-107", ("T5",), code_change, covered_item_is_still_listed),
    Case("covering_reason_says_something", "SRS-107", ("T6",), code_change, covering_reason_says_something),
    Case("dependents_are_named", "SRS-007", ("T1",), item_branch, dependents_are_named),
    Case("changed_dependent_reaches_its_own", "SRS-007", ("T2",), item_branch, changed_dependent_reaches_its_own),
    Case("depth_is_configurable", "SRS-007", ("T3",), item_branch, depth_is_configurable),
    Case("unsettled_parent", "SRS-008", ("T1",), sys_change, unsettled_parent),
    Case("risk_control_left_out_of_the_record", "SRS-009", ("T1",), sys_change, risk_control_left_out),
    Case("changed_file_reaches_its_module", "SRS-010", ("T1",), code_change, changed_file_reaches_its_module),
    Case("deleted_file_reaches_its_module", "SRS-010", ("T2",), code_change, deleted_file_reaches_its_module),
    Case("directory_and_glob_own_their_files", "SRS-010", ("T3",), code_change, directory_and_glob_own_their_files),
    Case("file_reaches_the_design_that_names_it", "SRS-010", ("T5",), two_designs, file_reaches_the_design_that_names_it),
    Case("file_no_design_names_reaches_them_all", "SRS-010", ("T6",), two_designs, file_no_design_names_reaches_them_all),
    Case("change_git_reports_otherwise_reaches_its_module", "SRS-010", ("T9",), two_designs,
         change_git_reports_otherwise_reaches_its_module),
    Case("file_reaches_a_design_of_another_module_that_names_it", "SRS-010", ("T7",), another_module,
         file_reaches_a_design_of_another_module_that_names_it),
    Case("design_that_names_only_another_module_describes_its_own", "SRS-010", ("T8",), another_module,
         design_that_names_only_another_module_describes_its_own),
    Case("unowned_file", "SRS-011", ("T1",), code_change, unowned_file),
    Case("unowned_files_of_a_folder", "SRS-011", ("T4",), code_change, unowned_files_of_a_folder),
    Case("exemptions_can_be_taken_away", "SRS-011", ("T2",), code_change, exemptions_can_be_taken_away),
    Case("rejected_cr_changing_items", "SRS-012", ("T1",), sys_change, rejected_cr_changing_items),
    Case("rejected_cr_changing_code", "SRS-012", ("T2",), code_change, rejected_cr_changing_code),
    Case("no_impact_analysis", "SRS-013", ("T1",), sys_change, no_impact_analysis),
    Case("unsettled_anchor", "SRS-013", ("T2",), sys_change, unsettled_anchor),
    Case("dimension_denies_the_change", "SRS-013", ("T3",), sys_change, dimension_denies_the_change),
    Case("reason_says_nothing", "SRS-013", ("T4",), sys_change, reason_says_nothing),
    Case("cr_not_in_the_dhf_for_impact", "SRS-014", ("T1",), sys_change, cr_not_in_the_dhf),
    Case("unreachable_ref_for_impact", "SRS-014", ("T2",), sys_change, unreachable_ref),
    Case("changed_item_needs_a_cr", "SRS-075", ("T1",), item_branch, changed_item_needs_a_cr),
    Case("changed_owned_file_needs_a_cr", "SRS-075", ("T2",), code_change, changed_owned_file_needs_a_cr),
    Case("only_a_cr_or_release_needs_no_cr", "SRS-075", ("T3",), item_branch, only_a_cr_needs_no_cr),
    Case("only_docs_and_lockfile_need_no_cr", "SRS-075", ("T4",), item_branch, only_docs_and_lockfile_need_no_cr),
    Case("code_no_module_owns_needs_no_cr", "SRS-075", ("T4",), item_branch, code_no_module_owns_needs_no_cr),
    Case("complete_record_passes", "SRS-015", ("T1",), sys_change, complete_record_passes),
    Case("reviewing_dependents_settles_them", "SRS-015", ("T2",), sys_change, reviewing_dependents_settles_them),
    Case("reviewing_or_changing_what_a_file_reaches", "SRS-015", ("T3",), code_change,
         reviewing_or_changing_what_a_file_reaches),
    Case("docs_ci_and_lockfiles_need_no_module", "SRS-015", ("T4",), code_change, docs_ci_and_lockfiles_need_no_module),
    Case("rejected_cr_changing_only_itself", "SRS-015", ("T5",), sys_change, rejected_cr_changing_only_itself),
    Case("work_on_main_after_the_fork", "SRS-015", ("T6",), sys_change, work_on_main_after_the_fork),
]
