"""Configuration models."""

from __future__ import annotations

import typing
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field, model_validator
from pydantic import ValidationError as SchemaError
from typing import List, Optional, Any

import yaml

from dhfkit.exceptions import DHFDataError, schema_message


def _read_mapping(path: Path) -> dict:
    """A config file's contents, or a DHFDataError that names the file."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise DHFDataError(f"{path} is not valid YAML: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise DHFDataError(
            f"{path} must be a mapping of keys to values, not a {type(data).__name__}"
        )
    return data


class PropertyFormat(str, Enum):
    """Property formats for schema validation and traceability link resolution."""
    SHORT_TEXT = "short_text"
    LONG_TEXT = "long_text"
    MARKDOWN = "markdown"
    URL = "url"
    SELECT = "select"
    MULTISELECT = "multiselect"
    CHECKBOX = "checkbox"
    NUMBER = "number"
    DATE = "date"
    DATETIME = "datetime"
    ITEM_REFERENCE = "item_reference"
    ITEM_MULTISELECT = "item_multiselect"
    RELATIONSHIP = "relationship"


class PropertyConfig(BaseModel):
    """Configuration for a single property."""
    name: str = Field(..., description="Property name (field name in data)")
    format: PropertyFormat = Field(PropertyFormat.SHORT_TEXT, description="Property format")
    label: Optional[str] = Field(None, description="Human-readable label")
    description: Optional[str] = Field(None, description="What the field means; `build plan` gives it to the model")
    required: bool = Field(False, description="Whether this field is required")
    options: Optional[List[str]] = Field(None, description="Allowed values for select/multiselect")
    target_types: Optional[List[str]] = Field(None, description="Target document types for item references")


class LifecycleState(BaseModel):
    """Global lifecycle state definition with action information."""
    id: str = Field(..., description="Unique state identifier (e.g., 'draft', 'approved')")
    label: str = Field(..., description="Human-readable label")
    action_label: Optional[str] = Field(None, description="Label for action to reach this state")
    is_initial: bool = Field(False, description="Whether this is an initial state for new items")
    is_stable: bool = Field(False, description="Whether items in this state are stable/locked")


class GlobalLifecycle(BaseModel):
    """Global lifecycle configuration with all states."""
    states: List[LifecycleState] = Field(default_factory=list, description="All available lifecycle states")


class DocTypeConfig(BaseModel):
    """Configuration for a document type.

    What a type is, and what it links to, is declared here and nowhere else.
    """

    code: str = Field(..., description="Document type code (e.g., 'SYS')")
    name: str = Field(..., description="Human-readable name")
    description: Optional[str] = Field(None, description="What belongs at this type's level, in the project's own words")
    prefix: str = Field(..., description="ID prefix (e.g., 'SYS-')")
    directory: Optional[str] = Field(None, description="Storage directory name")
    role: Optional[str] = Field(None, description="Semantic role: a type whose role ends in `_requirement` is a requirement")
    properties: Optional[List[Any]] = Field(None, description="Project-specific field schema")
    lifecycle: Optional[dict] = Field(None, description="`transitions`: each has `from_states`, `to_state`, an optional `label` and `criteria`; one starts `from_states: [null]`, the initial state; each criterion an `id`, `name`, `check_type` (see the check types below), `field` and `required`; `not_listed_in` also takes the `role` (or `type` code) of the items that must not list it. Without a lifecycle the type follows `global_lifecycle`")
    has_verification: bool = Field(False, description="Whether items of this type carry a verification status")

    @model_validator(mode="after")
    def _require_an_initial_state(self) -> typing.Self:
        # A new item starts in it, and an item edited in a stable state returns to it.
        transitions = (self.lifecycle or {}).get("transitions") or []
        if transitions and not any(None in (t.get("from_states") or []) or "null" in (t.get("from_states") or [])
                                   for t in transitions if isinstance(t, dict)):
            raise ValueError(f"the {self.code} lifecycle has no initial state: add a transition with "
                             "`from_states: [null]` to the state a new item starts in")
        return self


#: Keys `global.yaml` reads besides the fields of `ProjectConfig`.
GLOBAL_FILE_EXTRA_KEYS = {"omit_doc_types": "Item type codes of the defaults this project does not use"}


#: Property formats whose value is one or more item IDs.
_LINK_FORMATS = ('relationship', 'item_multiselect')


class TraceabilityMatrix(BaseModel):
    """Configuration for a traceability matrix."""
    name: str = Field(..., description="Matrix name")
    description: str = Field(..., description="Matrix description")
    path: List[str] = Field(..., description="List of doc type codes in trace order")


class RequiredTraceabilityRule(BaseModel):
    """Explicit required traceability rule.

    Each rule defines a mandatory link that must exist between items of two types.
    """
    source_type: str = Field(..., description="Source document type code (e.g., 'SRS')")
    direction: str = Field(..., description="'upstream' (source links to target) or 'downstream' (target links to source)")
    field: Optional[str] = Field(None, description="Field name on source item (required for upstream)")
    target_type: str = Field(..., description="Target document type code (e.g., 'SYS')")
    min_count: int = Field(1, description="Minimum required links")
    or_covered_by: Optional[str] = Field(None, description="Another type code: an item of that type linking to the source also satisfies this rule")
    or_target_type: Optional[str] = Field(None, description="Another type code: for an upstream rule, a link in `field` to an item of that type also counts")

    @model_validator(mode="after")
    def _require_upstream_field(self) -> typing.Self:
        if self.direction == "upstream" and (self.field is None or not self.field.strip()):
            raise ValueError("field is required for upstream traceability rules")
        return self


class ProjectConfig(BaseModel):
    """Project configuration."""

    project_name: str = Field("DHF Project", description="Product name, shown on generated documents")
    global_lifecycle: Optional[GlobalLifecycle] = Field(None, description="Global lifecycle configuration")
    doc_types: List[DocTypeConfig] = Field(..., description="Document type configurations")
    traceability_matrices: List[TraceabilityMatrix] = Field(default_factory=list, description="The chains coverage is checked along; none means no coverage is checked")
    required_traceability: List[RequiredTraceabilityRule] = Field(default_factory=list, description="Required traceability rules; none means no link is required")
    document_specifications: dict = Field(default_factory=dict, description="Per item type code, the specification rendered for it: `source` (a template file) and `doc_type_name`")
    impact_depth: int = Field(1, description="How many links from a changed item `verify impact` looks for dependents that were not reviewed; 0 turns it off")
    approval_roles: dict[str, List[str]] = Field(default_factory=dict, description="Per item type code, the roles whose signature the release's specification of that type needs, and under `PLAN` the plans in documents/plans/; a type with no entry needs none. Read only when DHF/config/approvers.yaml exists")
    release_role: str = Field("quality-lead", description="The role whose signature the release as a whole needs, over its manifest. Read only when DHF/config/approvers.yaml exists")
    unowned_paths: List[str] = Field(default_factory=list, description="Paths no MODULE has to own (docs, CI, lockfiles): a directory ends in '/', anything else is a file or glob")
    placeholder_patterns: List[str] = Field(default_factory=list, description="Regular expressions for text that stands in for content (TBD, the starter items' 'Replace with your own')")
    store: dict = Field(default_factory=lambda: {"type": "yaml"}, description="Where items are kept: `type`, and that adapter's settings")

    @classmethod
    def load(cls, config_dir: Path) -> "ProjectConfig":
        """The shipped defaults, overridden by the project's own config.

        ``global.yaml`` is required: it is what makes a directory a DHF. Each of
        its top-level keys replaces the default key, except ``document_specifications``,
        which is merged per type code. A file in ``doc_types/``
        replaces the default doc type with the same ``code``, or adds a type;
        ``omit_doc_types`` in ``global.yaml`` drops defaults the project does
        not use, along with their ``document_specifications``.
        """
        from dhfkit.paths import DEFAULT_CONFIG_DIR

        global_path = config_dir / "global.yaml"
        if not global_path.exists():
            raise FileNotFoundError(f"global.yaml not found at {global_path}")
        defaults, own = _read_mapping(DEFAULT_CONFIG_DIR / "global.yaml"), _read_mapping(global_path)
        if "doc_types" in own:
            raise DHFDataError(f"{global_path}: `doc_types` is not read from global.yaml; each item type is a "
                               f"file of its own in {config_dir / 'doc_types'}/, such as srs.yaml.")
        global_data = {**defaults, **own}
        if isinstance(own.get("document_specifications"), dict):
            global_data["document_specifications"] = {**defaults.get("document_specifications", {}),
                                                      **own["document_specifications"]}
        omitted = set(global_data.pop("omit_doc_types", None) or [])

        by_code: dict = {}
        for directory in (DEFAULT_CONFIG_DIR / "doc_types", config_dir / "doc_types"):
            if directory.is_dir():
                for f in sorted(directory.glob("*.yaml")):
                    data = _read_mapping(f)
                    by_code[data.get("code") or f.stem.upper()] = data
        doc_types = [data for code, data in by_code.items() if code not in omitted]
        if isinstance(global_data.get("document_specifications"), dict):
            global_data["document_specifications"] = {
                code: spec for code, spec in global_data["document_specifications"].items() if code not in omitted}

        try:
            return cls(**global_data, doc_types=doc_types)
        except SchemaError as exc:
            names = {("doc_types", i): f"doc type {data.get('code')}" for i, data in enumerate(doc_types)}
            raise DHFDataError(f"{config_dir} does not match the config schema: {schema_message(exc, names)}") from exc

    def requirement_types(self) -> list[str]:
        """Codes of the doc types that are requirements — each must be verified.

        A type is a requirement when its ``role`` ends in ``_requirement``. This is
        what `verify tests` checks, instead of a list kept in each gate. Design
        items (SWDD) track a verification status too, but are not requirements.
        """
        return [dt.code for dt in self.doc_types if (dt.role or "").endswith("_requirement")]

    def relationship_fields(self) -> set[str]:
        """Every field any doc type declares as a link, from the schema itself.

        Read from the project's doc types, never listed here, so a link field a project adds is checked too.
        """
        fields: set[str] = set()
        for doc_type in self.doc_types:
            # properties is optional on a doc type, and a config assembled in
            # code rather than loaded from YAML often leaves it unset.
            for prop in doc_type.properties or ():
                if isinstance(prop, dict) and prop.get("format") in _LINK_FORMATS:
                    name = prop.get("name")
                    if name:
                        fields.add(str(name))
        return fields

    def valid_states(self, code: str) -> Optional[set[str]]:
        """The `status` values an item of this type may carry, or None when nothing says.

        A type with a lifecycle takes the states its transitions name. A type without
        one takes the global lifecycle's states.
        """
        doc_type = self.get_doc_type(code)
        lifecycle = (doc_type.lifecycle if doc_type else None) or {}
        states: set[str] = set()
        for state in lifecycle.get("states") or []:
            states.add(state["id"] if isinstance(state, dict) else str(state))
        for transition in lifecycle.get("transitions") or []:
            states.update(s for s in transition.get("from_states") or [] if s)
            if transition.get("to_state"):
                states.add(transition["to_state"])
        if states:
            return states
        if self.global_lifecycle and self.global_lifecycle.states:
            return {s.id for s in self.global_lifecycle.states}
        return None

    def doc_type_of(self, uid: str) -> Optional[DocTypeConfig]:
        """The doc type an ID belongs to, by the longest prefix it starts with."""
        matches = [dt for dt in self.doc_types if uid.startswith(dt.prefix)]
        return max(matches, key=lambda dt: len(dt.prefix), default=None)

    def link_properties(self, code: str) -> dict[str, Optional[list[str]]]:
        """The link fields a doc type declares, each with the type codes it may point at.

        `None` means the field declares no restriction.
        """
        doc_type = self.get_doc_type(code)
        links: dict[str, Optional[list[str]]] = {}
        for prop in (doc_type.properties if doc_type else None) or ():
            if isinstance(prop, dict) and prop.get("format") in _LINK_FORMATS and prop.get("name"):
                links[str(prop["name"])] = list(prop["target_types"]) if prop.get("target_types") else None
        return links

    def links_to(self, code: str, targets: "set[str] | list[str]") -> list[str]:
        """The link fields of doc type *code* that point at one of the *targets* type codes."""
        return [field for field, allowed in self.link_properties(code).items()
                if allowed and set(allowed) & set(targets)]

    def get_doc_type(self, code: str) -> Optional[DocTypeConfig]:
        """Get document type configuration by code."""
        for dt in self.doc_types:
            if dt.code == code:
                return dt
        return None


def _submodel(annotation) -> tuple[type[BaseModel] | None, bool]:
    """The model a field holds, and whether it holds a list of them."""
    args = typing.get_args(annotation)
    if typing.get_origin(annotation) is list:
        return _submodel(args[0])[0], True
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation, False
    for arg in args:
        sub, many = _submodel(arg)
        if sub is not None:
            return sub, many
    return None, False


def _unknown_in(value, model: type[BaseModel], path: str, extra: tuple[str, ...] = ()) -> list[str]:
    if not isinstance(value, dict):
        return []
    found: list[str] = []
    for key, inner in value.items():
        field = model.model_fields.get(key)
        if field is None and key not in extra:
            found.append(f"{path}{key}")
        elif field is not None:
            sub, many = _submodel(field.annotation)
            if sub is not None:
                for i, entry in enumerate(inner if many and isinstance(inner, list) else [inner]):
                    found += _unknown_in(entry, sub, f"{path}{key}[{i}]." if many else f"{path}{key}.")
    return found


def unknown_config_keys(config_dir: Path) -> list[tuple[str, str]]:
    """Keys in the project's `global.yaml` and `doc_types/*.yaml` that nothing reads.

    ``(file relative to config_dir, key path)`` each, e.g. ``("global.yaml", "required_traceability[0].fild")``.
    A file that cannot be read gives nothing: loading reports it.
    """
    found: list[tuple[str, str]] = []
    files = [(config_dir / "global.yaml", ProjectConfig, ("omit_doc_types",))]
    files += [(f, DocTypeConfig, ()) for f in sorted((config_dir / "doc_types").glob("*.yaml"))]
    for path, model, extra in files:
        if not path.is_file():
            continue
        try:
            data = _read_mapping(path)
        except DHFDataError:
            continue
        name = path.relative_to(config_dir).as_posix()
        keys = _unknown_in(data, model, "", extra)
        if model is DocTypeConfig:
            for i, prop in enumerate(data.get("properties") or []):
                keys += _unknown_in(prop, PropertyConfig, f"properties[{i}].")
        found += [(name, key) for key in keys]
    return found
