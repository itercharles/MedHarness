"""Regenerate the parts of docs/interface.md that the code already states.

The command list is read from the Click tree, the gate table from
`services/gates.py`, and what each command answers with from the models in
`medharness/results.py`, so none of them can
drift from the code. The prose around them is written by hand.

The configuration reference in docs/configuration.md is rendered from the
config models, and docs/public-surface.json (names and types only) is the list
`scripts/check_breaking.py` compares across releases.

    python scripts/generate_interface.py           # rewrite the generated parts
    python scripts/generate_interface.py --check   # exit 1 if any is out of date
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import re
import sys
import types
import typing
from enum import Enum
from pathlib import Path

import click
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "interface.md"
SURFACE = ROOT / "docs" / "public-surface.json"

#: How the reference lists the groups; a group not named here is appended.
GROUP_ORDER = ("item", "verify", "build", "init")


def _summary(cmd: click.Command) -> str:
    """The first paragraph of the command's help, on one line."""
    paragraph = inspect.cleandoc(cmd.help or "").split("\n\n")[0]
    return " ".join(paragraph.split())


def _commands(main: click.Group) -> list[tuple[str, click.Command]]:
    """Every command as (`group name`, command); a top-level command has no group."""
    found: list[tuple[str, click.Command]] = []
    names = [n for n in GROUP_ORDER if n in main.commands]
    names += [n for n in main.commands if n not in names]
    for name in names:
        node = main.commands[name]
        if isinstance(node, click.Group):
            found += [(f"{name} {sub}", cmd) for sub, cmd in node.commands.items()]
        else:
            found.append((name, node))
    return found


def render_reference() -> str:
    """Every command but the checks, which the gate table describes; options are `--help`'s."""
    from medharness.cli import main

    lines = ["| Command | What it does |", "|---|---|"]
    lines += [f"| `{path}` | {_summary(cmd)} |" for path, cmd in _commands(main) if not path.startswith("verify ")]
    return "\n".join(lines)


def render_gate_table() -> str:
    from medharness.services.gates import GATES

    lines = ["| Gate | Checks | Network | Blocking |", "|---|---|---|---|"]
    for gate in GATES:
        lines.append(
            f"| `{gate['command']}` | {gate['checks']} | {'yes' if gate['needs_network'] else 'no'} | `{gate['blocking']}` |"
        )
    return "\n".join(lines)


def _type_name(annotation) -> str:
    """A type as a caller reads it: `string`, `list of strings`, `integer or null`."""
    origin, args = typing.get_origin(annotation), typing.get_args(annotation)
    if origin in (typing.Union, types.UnionType):
        rest = [a for a in args if a is not type(None)]
        name = " or ".join(_type_name(a) for a in rest)
        return f"{name} or null" if len(rest) < len(args) else name
    if origin is typing.Literal:
        return " · ".join(f"`{v}`" for v in args)
    if origin is list:
        inner = _type_name(args[0])
        return "list of strings" if inner == "string" else f"list of {inner}"
    if origin is dict or annotation in (dict, typing.Any):
        return "object"
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return f"`{annotation.__name__}`"
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return " · ".join(f"`{m.value}`" for m in annotation)
    return {str: "string", bool: "boolean", int: "integer"}.get(annotation, getattr(annotation, "__name__", str(annotation)))


def _models_in(annotation) -> list[type[BaseModel]]:
    found = []
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        found.append(annotation)
    for arg in typing.get_args(annotation):
        found += _models_in(arg)
    return found


def _field_table(model: type[BaseModel], first: str) -> list[str]:
    rows = [f"| {first} | Type | Meaning |", "|---|---|---|"]
    for name, field in model.model_fields.items():
        rows.append(f"| `{name}` | {_type_name(field.annotation)} | {field.description or ''} |")
    return rows


def render_envelope() -> str:
    from medharness.results import GateResult

    return "\n".join(_field_table(GateResult, "Key"))


def render_shapes() -> str:
    from medharness.results import SHAPES

    lines: list[str] = []
    shown: set[type[BaseModel]] = set()
    for command, models in SHAPES:
        for model in models:
            lines += [f"#### {command}", ""]
            lines += _field_table(model, "Field")
            nested: list[type[BaseModel]] = []
            queue = [model]
            while queue:
                for field in queue.pop(0).model_fields.values():
                    for sub in _models_in(field.annotation):
                        if sub not in nested:
                            nested.append(sub)
                            queue.append(sub)
            reused = [sub for sub in nested if sub in shown]
            for sub in nested:
                if sub in shown:
                    continue
                shown.add(sub)
                lines += ["", f"`{sub.__name__}`:", ""] + _field_table(sub, "Field")
            if reused:
                names = ", ".join(f"`{sub.__name__}`" for sub in reused)
                lines += ["", f"{names} are as listed above."]
            lines.append("")
    return "\n".join(lines).rstrip()


def _seeded_omissions() -> list[tuple[str, str | None, str]]:
    """(what was left out, the gate that stopped it or None, why it was not) for each case of the seeded-omission test."""
    path = ROOT / "tests" / "integration" / "test_seeded_omissions_are_stopped.py"
    spec = importlib.util.spec_from_file_location("seeded_omissions_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    for param in module.OMISSIONS:
        omit, gate = param.values
        missed = [m for m in param.marks if m.name == "xfail"]
        why = missed[0].kwargs["reason"].split(": ", 1)[1] if missed else ""
        rows.append((inspect.cleandoc(omit.__doc__), gate, why))
    return rows


def render_seeded_table() -> str:
    lines = ["| Left out of an honest change | Result |", "|---|---|"]
    for left_out, gate, why in _seeded_omissions():
        lines.append(f"| {left_out} | {f'Stopped by `{gate}`' if gate else f'**Not stopped:** {why}'} |")
    return "\n".join(lines)


def render_seeded_count() -> str:
    rows = _seeded_omissions()
    stopped = sum(1 for _, gate, _ in rows if gate)
    return f"The seeded-omission set stops {stopped} of {len(rows)} ways of leaving something out of a change."


#: `soup-sources.yaml` has no model: `load_soup_sources` reads these keys from each entry of `sources`.
SOUP_SOURCES = (
    ("type", "`manifest`, `command` or `manual`; what the other keys of the entry are"),
    ("path", "`manifest`: a lockfile or manifest, relative to the project"),
    ("run", "`command`: a shell command that prints one JSON object per line, each with `name` and `version`"),
    ("ecosystem", "`command`: the ecosystem of a line that names none"),
    ("items", "`manual`: a list of packages, each with `name` and `version`, and optionally `ecosystem` and `manufacturer`"),
)


def _plain(text: str) -> str:
    return text.replace("`", "").replace(" · ", "|")


def _config_models() -> list[tuple[str, type[BaseModel]]]:
    from dhfkit.approvers import Approver
    from dhfkit.models.config import (
        DocTypeConfig, GlobalLifecycle, LifecycleState, ProjectConfig, PropertyConfig,
        RequiredTraceabilityRule, TraceabilityMatrix,
    )

    return [("global.yaml", ProjectConfig), ("global_lifecycle", GlobalLifecycle), ("global_lifecycle.states", LifecycleState),
            ("traceability_matrices", TraceabilityMatrix), ("required_traceability", RequiredTraceabilityRule),
            ("doc_types/*.yaml", DocTypeConfig), ("doc_types/*.yaml, properties", PropertyConfig),
            ("approvers.yaml, each entry", Approver)]


def render_config() -> str:
    from dhfkit.lifecycle import CHECK_TYPES
    from dhfkit.models.config import GLOBAL_FILE_EXTRA_KEYS

    lines: list[str] = []
    for where, model in _config_models():
        lines += [f"#### {_heading(where)}", ""]
        rows = _field_table(model, "Key")
        if model.__name__ == "ProjectConfig":
            rows = [r for r in rows if not r.startswith("| `doc_types`")]
            rows += [f"| `{k}` | list of strings | {v} |" for k, v in GLOBAL_FILE_EXTRA_KEYS.items()]
        lines += rows + [""]
    lines += ["#### `doc_types/*.yaml`, lifecycle `check_type`", "", "| Check type | Passes when |", "|---|---|"]
    lines += [f"| `{name}` | {meaning} |" for name, meaning in CHECK_TYPES.items()]
    lines += ["", "#### `soup-sources.yaml`, each entry of `sources`", "", "| Key | Meaning |", "|---|---|"]
    lines += [f"| `{key}` | {meaning} |" for key, meaning in SOUP_SOURCES]
    return "\n".join(lines)


def render_item_fields() -> str:
    import yaml

    lines: list[str] = []
    for path in sorted((ROOT / "dhfkit" / "templates" / "config" / "doc_types").glob("*.yaml")):
        doc_type = yaml.safe_load(path.read_text(encoding="utf-8"))
        lines += [f"#### {doc_type['code']}: {doc_type['name']}", "", "| Field | Holds |", "|---|---|"]
        for prop in doc_type["properties"]:
            if prop == "id":
                continue
            options, targets, kind = prop.get("options"), prop.get("target_types"), prop.get("format")
            if options:
                holds = ("a list of " if kind == "multiselect" else "one of ") + ", ".join(f"`{o}`" for o in options)
            elif kind in ("relationship", "item_multiselect"):
                holds = "a list of " + (" or ".join(targets) + " IDs" if targets else "item IDs")
            else:
                holds = {"list": "a list", "checkbox": "`true` or `false`", None: "structured data"}.get(kind, "text")
            lines.append(f"| `{prop['name']}` | {holds}{' (required)' if prop.get('required') else ''} |")
        lines.append("")
    return "\n".join(lines).rstrip()


def _heading(where: str) -> str:
    return {
        "global.yaml": "`global.yaml`",
        "global_lifecycle": "`global.yaml`, `global_lifecycle`",
        "global_lifecycle.states": "`global.yaml`, each of `global_lifecycle.states`",
        "traceability_matrices": "`global.yaml`, each of `traceability_matrices`",
        "required_traceability": "`global.yaml`, each of `required_traceability`",
        "doc_types/*.yaml": "`doc_types/*.yaml`",
        "doc_types/*.yaml, properties": "`doc_types/*.yaml`, each of `properties`",
        "approvers.yaml, each entry": "`approvers.yaml`, each entry",
    }[where]


def _surface_fields(model: type[BaseModel], required: bool) -> dict:
    return {name: ({"type": _plain(_type_name(f.annotation)), "required": f.is_required()} if required
                   else _plain(_type_name(f.annotation)))
            for name, f in model.model_fields.items()}


def _reachable(model: type[BaseModel]) -> list[type[BaseModel]]:
    found, queue = [], [model]
    while queue:
        current = queue.pop(0)
        if current in found:
            continue
        found.append(current)
        queue += [sub for f in current.model_fields.values() for sub in _models_in(f.annotation)]
    return found


def _command_surface(cmd: click.Command) -> dict:
    arguments, options = {}, {}
    for param in cmd.params:
        if isinstance(param, click.Argument):
            arguments[param.name] = {"required": param.required}
        elif isinstance(param, click.Option) and not param.hidden and param.name != "help":
            entry = {"required": param.required, "flag": param.is_flag, "multiple": param.multiple}
            if isinstance(param.type, click.Choice):
                entry["choices"] = {c: True for c in param.type.choices}
            options[param.opts[0]] = entry
    return {"arguments": arguments, "options": options}


def build_surface() -> dict:
    """What a caller may rely on, as names and types only."""
    from dhfkit.lifecycle import CHECK_TYPES
    from dhfkit.models.config import GLOBAL_FILE_EXTRA_KEYS
    from medharness.cli import main as cli
    from medharness.results import SHAPES, GateResult
    from medharness.services.envelope import SUBJECT_WORDS

    commands = {"medharness": _command_surface(cli)}
    commands.update({path: _command_surface(cmd) for path, cmd in _commands(cli)})

    reports: dict[str, dict] = {}
    for model in [GateResult] + [m for _, models in SHAPES for model in models for m in _reachable(model)]:
        reports[model.__name__] = _surface_fields(model, required=False)

    config: dict[str, dict] = {where: _surface_fields(model, required=True) for where, model in _config_models()}
    del config["global.yaml"]["doc_types"]
    config["global.yaml"].update({k: {"type": "list of strings", "required": False} for k in GLOBAL_FILE_EXTRA_KEYS})
    config["soup-sources.yaml"] = {key: {"type": "string", "required": False} for key, _ in SOUP_SOURCES}

    return {
        "commands": commands,
        "reports": reports,
        "config": config,
        "lifecycle_check_types": {name: True for name in CHECK_TYPES},
        "subject_words": {word: True for word in SUBJECT_WORDS},
        "defaults": _default_surface(),
    }


def _default_surface() -> dict:
    import yaml

    base = ROOT / "dhfkit" / "templates" / "config"
    required_properties, required_checks = {}, {}
    for path in sorted((base / "doc_types").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for prop in data.get("properties") or []:
            if isinstance(prop, dict) and prop.get("required"):
                required_properties[f"{data['code']}.{prop['name']}"] = True
        for transition in (data.get("lifecycle") or {}).get("transitions") or []:
            for criterion in transition.get("criteria") or []:
                if criterion.get("required"):
                    key = f"{data['code']}: {transition['to_state']}: {criterion['id']}"
                    required_checks[key] = criterion["check_type"]
    global_config = yaml.safe_load((base / "global.yaml").read_text(encoding="utf-8"))
    rules = {
        f"{r['source_type']} {r['direction']} {r.get('field') or '-'} to {r['target_type']}": r.get("min_count", 1)
        for r in global_config.get("required_traceability") or []
    }
    return {"required_properties": required_properties, "required_lifecycle_checks": required_checks,
            "required_traceability": rules}


def render_records() -> str:
    from medharness.services.bundle_index import render_all

    return render_all()


def render_surface() -> str:
    return json.dumps(build_surface(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


BLOCKS = {"reference": render_reference, "gates": render_gate_table,
          "envelope": render_envelope, "shapes": render_shapes}

#: Other documents with generated blocks.
OTHER_BLOCKS = {
    ROOT / "docs" / "for-quality.md": {"records": render_records},
    ROOT / "docs" / "configuration.md": {"config": render_config, "item-fields": render_item_fields},
    ROOT / "docs" / "trust.md": {"seeded-count": render_seeded_count, "seeded-table": render_seeded_table},
    ROOT / "README.md": {"seeded-count": render_seeded_count},
}


def update(text: str, blocks: dict = BLOCKS) -> str:
    """`text` with every generated block replaced by a fresh rendering."""
    for name, render in blocks.items():
        pattern = re.compile(
            rf"(<!-- BEGIN GENERATED: {name} [^>]*-->)\n.*?\n?(<!-- END GENERATED: {name} -->)", re.S
        )
        if not pattern.search(text):
            raise SystemExit(f"the document has no GENERATED block named {name!r}")
        text = pattern.sub(lambda m: f"{m.group(1)}\n{render()}\n{m.group(2)}", text)
    return text


def main() -> int:
    status = 0
    for path, blocks in {DOC: BLOCKS, **OTHER_BLOCKS}.items():
        current = path.read_text(encoding="utf-8")
        fresh = update(current, blocks)
        if "--check" in sys.argv:
            if fresh != current:
                print(f"{path.relative_to(ROOT)} is out of date: run python scripts/generate_interface.py",
                      file=sys.stderr)
                status = 1
        else:
            path.write_text(fresh, encoding="utf-8")
    if "--check" in sys.argv:
        if not SURFACE.exists() or SURFACE.read_text(encoding="utf-8") != render_surface():
            print("docs/public-surface.json is out of date: run python scripts/generate_interface.py", file=sys.stderr)
            status = 1
    else:
        SURFACE.write_text(render_surface(), encoding="utf-8")
    return status


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
