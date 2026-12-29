"""`verify dhf` names the parts of the project `verify impact` cannot see (SRS-076)."""

from __future__ import annotations

from pathlib import Path

import yaml

from dhfkit.paths import DEFAULTS_DIR
from medharness.validation.case import Case, check, invoke
from medharness.validation.project import edit, item_path, starter


def verified_starter(root: Path) -> None:
    starter(root, "Blind")


def _blind(root: Path, *flags: str) -> tuple[int, dict, list[str]]:
    code, answer, stderr = invoke(root, "verify", "dhf", *flags)
    return code, answer, [line for line in stderr.splitlines() if line.startswith("WARN [blind] ")]


def _says(lines: list[str], *needles: str) -> None:
    for needle in needles:
        check(any(needle in line for line in lines), f"no [blind] line says {needle!r}: {lines}")


def _global(root: Path, text: str) -> None:
    path = root / "DHF" / "config" / "global.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\n" + text + "\n", encoding="utf-8")


def code_is_not_checked(root: Path) -> None:
    code, _, lines = _blind(root)
    check(code == 0, f"exited {code}")
    _says(lines, "code: not checked, as no MODULE declares `paths`")


def module_reaches_nothing(root: Path) -> None:
    edit(root, "MODULE-001", paths=["src/dose/"])
    edit(root, "SWDD-001", module=[])
    _, _, lines = _blind(root)
    _says(lines, "MODULE-001: owns src/dose/, but no design item links to it")
    check(not any("code: not checked" in line for line in lines), f"code is called unchecked: {lines}")


def item_linked_to_nothing(root: Path) -> None:
    source = item_path(root, "UC-001")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data.update(id="UC-002", title="Export a dose report")
    (source.parent / "UC-002.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    _, _, lines = _blind(root)
    _says(lines, "links: 1 UC item(s) linked to nothing in a traceability chain (UC-002)")


def type_outside_every_chain(root: Path) -> None:
    global_yaml = root / "DHF" / "config" / "global.yaml"
    config = yaml.safe_load(global_yaml.read_text(encoding="utf-8")) or {}
    defaults = yaml.safe_load((DEFAULTS_DIR / "config" / "global.yaml").read_text(encoding="utf-8"))
    config["traceability_matrices"] = [m for m in defaults["traceability_matrices"] if "RCM" not in m["path"]]
    global_yaml.write_text(yaml.safe_dump(config), encoding="utf-8")
    _, _, lines = _blind(root)
    _says(lines, "RCM is in no traceability chain")


def dependents_are_not_checked(root: Path) -> None:
    _global(root, "impact_depth: 0")
    _, _, lines = _blind(root)
    _says(lines, "config: dependents and code are not checked: `impact_depth` is 0")
    check(not any("code: not checked" in line for line in lines), f"reported twice: {lines}")


def never_blocks_under_strict(root: Path) -> None:
    code, answer, lines = _blind(root, "--strict")
    check(lines, "no [blind] line under --strict")
    check(code == 0 and answer["passed"] is True, f"exited {code}: {answer['errors']}")
    check(any("code: not checked" in w for w in answer["warnings"]), f"not a warning: {answer['warnings']}")


def _source(root: Path) -> None:
    (root / "src" / "dose").mkdir(parents=True)
    (root / "src" / "dose" / "scale.py").write_text("SCALE = 1\n", encoding="utf-8")


def mapped_project_has_none(root: Path) -> None:
    _source(root)
    edit(root, "MODULE-001", paths=["src/dose/"])
    _, _, lines = _blind(root)
    check(lines == [], f"a mapped project has [blind] lines: {lines}")


def module_path_that_names_nothing(root: Path) -> None:
    _source(root)
    for entry in ("src/dose", "src\\dose\\", "./src/dose/", "SRC/dose/", "src/dosing/"):
        edit(root, "MODULE-001", paths=[entry])
        code, _, lines = _blind(root)
        check(code == 0, f"exited {code}")
        _says(lines, f"MODULE-001: owns {entry}, which matches no file")


def design_path_that_names_nothing(root: Path) -> None:
    for folder in ("src", "lib"):
        (root / folder).mkdir()
        (root / folder / "dose.py").write_text("DOSE = 1\n", encoding="utf-8")
    edit(root, "MODULE-001", paths=["src/"])
    edit(root, "SWDD-001", paths=["src/dose.py"])
    check(_blind(root)[2] == [], f"a right path is reported: {_blind(root)[2]}")
    edit(root, "SWDD-001", paths=["src/dose.py", "lib/dose.py", "src/moved.py"])
    _, _, lines = _blind(root)
    _says(lines, "SWDD-001: describes lib/dose.py, which no module owns",
          "SWDD-001: describes src/moved.py, which matches no file")


def design_with_paths_and_no_module(root: Path) -> None:
    edit(root, "MODULE-001", paths=["src/"])
    edit(root, "SWDD-001", paths=["src/dose.py"], module=[])
    _, _, lines = _blind(root)
    _says(lines, "SWDD-001: lists `paths` but links to no module")


CASES = [
    Case("code_is_not_checked", "SRS-076", ("T1",), verified_starter, code_is_not_checked, tools=()),
    Case("module_reaches_nothing", "SRS-076", ("T2",), verified_starter, module_reaches_nothing, tools=()),
    Case("item_linked_to_nothing", "SRS-076", ("T3",), verified_starter, item_linked_to_nothing, tools=()),
    Case("type_outside_every_chain", "SRS-076", ("T4",), verified_starter, type_outside_every_chain, tools=()),
    Case("dependents_are_not_checked", "SRS-076", ("T5",), verified_starter, dependents_are_not_checked, tools=()),
    Case("blind_spots_never_block", "SRS-076", ("T6",), verified_starter, never_blocks_under_strict, tools=()),
    Case("mapped_project_has_none", "SRS-076", ("T7",), verified_starter, mapped_project_has_none, tools=()),
    Case("design_path_that_names_nothing", "SRS-076", ("T8",), verified_starter, design_path_that_names_nothing, tools=()),
    Case("module_path_that_names_nothing", "SRS-076", ("T10",), verified_starter, module_path_that_names_nothing, tools=()),
    Case("design_with_paths_and_no_module", "SRS-076", ("T9",), verified_starter, design_with_paths_and_no_module, tools=()),
]
