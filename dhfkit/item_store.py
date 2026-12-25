"""ItemStore — the item store: a DHF directory of YAML files."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from dhfkit.exceptions import RefusedWrite, ValidationError
from dhfkit.models.config import ProjectConfig, unknown_config_keys
from dhfkit.models.item import Item
from dhfkit.repository.loader import ItemLoader
from dhfkit.adapter import DHFAdapter, resolve_adapter

# What a branch changed, deleted items included: they stay named after they are gone.
_HISTORICAL_LINK_FIELDS = frozenset({"affected_items"})
_UID_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)*-\d+$")
_NOT_SET_BY_CALLER = ("type", "doc_type", "file_path", "timestamp")


def _id_order(uid: str) -> tuple[str, int, str]:
    """Prefix, then number, so SRS-2 comes before SRS-10 and TC-VER-001 sorts under TC-VER-."""
    prefix, _, number = uid.rpartition("-")
    return (prefix, int(number), uid) if number.isdigit() else (uid, -1, uid)


class ItemStore:
    """The item store for a DHF directory: the project's config and documents on
    disk, and its items wherever the configured adapter keeps them."""

    def __init__(self, dhf_root: Path, adapter: DHFAdapter | None = None):
        self._dhf_root = Path(dhf_root)
        self._config = ProjectConfig.load(self._dhf_root / "config")
        self._adapter = adapter or resolve_adapter(self._config, self._dhf_root)
        # Checks an item's fields against its doc type, whatever holds the item.
        self._loader = ItemLoader(self._dhf_root / "items", project_config=self._config)


        # document_specifications lives in global config
        self._doc_specs = self._config.document_specifications

        # Document index: stem → Path, built once at init to avoid per-call rglob scans
        self._doc_index: dict[str, Path] = {}
        self._rebuild_doc_index()

    def unknown_config_keys(self) -> list[tuple[str, str]]:
        """``(config file, key path)`` for each key in the project's config that nothing reads."""
        config_dir = self._dhf_root / "config"
        return [(str(config_dir / name), key) for name, key in unknown_config_keys(config_dir)]

    def _template_dirs(self) -> list[Path]:
        """Where specification templates are looked up: the project, then the defaults.

        A project overrides one template by putting a file of the same name in
        `documents/specs/`; everything else comes from the package.
        """
        from dhfkit.paths import DEFAULT_SPECS_DIR

        project = self._dhf_root / "documents" / "specs"
        return ([project] if project.is_dir() else []) + [DEFAULT_SPECS_DIR]

    # ------------------------------------------------------------------
    # Item type metadata
    # ------------------------------------------------------------------

    def _item_type_dict(self, dt) -> dict:
        return {
            "display_name": dt.name or dt.code,
            "description": dt.description or "",
            "code": dt.code,
            "prefix": dt.prefix,
            "role": dt.role or dt.code,
            "has_verification": dt.has_verification,
            "lifecycle": dt.lifecycle,
            "fields": dt.properties or [],
        }

    def list_item_types(self) -> List[dict]:
        return [self._item_type_dict(dt) for dt in self._config.doc_types]

    # ------------------------------------------------------------------
    # Items
    # ------------------------------------------------------------------

    def _enrich_item_dict(self, item) -> dict:
        """Add medharness domain fields (type, all_linked_ids) to an item dict.

        `all_linked_ids` is every ID the item links to, through the link fields its
        doc type declares: a project's own relationship field is one of them.
        """
        d = item.model_dump(by_alias=True, exclude_none=True)
        dt = self._config.doc_type_of(item.uid)
        d['type'] = dt.code if dt else item.uid.split('-')[0]
        linked = set()
        for field in (self._config.link_properties(dt.code) if dt else {}):
            # A link field may hold one bare ID; every reader gets a list, so none iterates the string.
            if isinstance(d.get(field), str):
                d[field] = [d[field]] if d[field] else []
            value = d.get(field)
            linked.update(v for v in value or [] if isinstance(v, str) and v)
        d['all_linked_ids'] = sorted(linked)
        return d

    def get_item(self, uid: str) -> Optional[dict]:
        item = self._adapter.load_by_uid(uid)
        if item is None:
            return None
        return self._enrich_item_dict(item)

    def list_items(self, doc_type: Optional[str] = None) -> List[dict]:
        """Items in ID order, whatever order the adapter yields them in."""
        items = sorted(self._adapter.load_all(), key=lambda item: _id_order(item.uid))
        result = []
        for item in items:
            if doc_type:
                dt_cfg = self._config.get_doc_type(doc_type)
                prefix = dt_cfg.prefix if dt_cfg else f"{doc_type}-"
                if not item.uid.startswith(prefix):
                    continue
            result.append(self._enrich_item_dict(item))
        return result

    def _validate_item_links(self, data: dict, written: set[str] | None = None) -> None:
        """Raise ValidationError if a link field holds something that is not an item.

        Checks all known link fields (derives_from, implements, mitigates, etc.): each
        value must be a UID of a known type, of an item that exists. This guards against
        malformed LLM output being persisted silently. ``written`` limits the existence
        check to the fields an update writes, so an old dangling link elsewhere on the
        item does not block an unrelated edit.
        """
        known_prefixes = {dt.prefix for dt in self._config.doc_types}
        uid = data.get("id") or data.get("uid") or ""
        doc_type = self._config.doc_type_of(uid) if uid else None
        declared = tuple(self._config.link_properties(doc_type.code)) if doc_type else ()
        errors = []
        existing: set[str] | None = None
        for field in declared:
            val = data.get(field)
            if not val:
                continue
            if isinstance(val, str):
                uids = [val]
            elif isinstance(val, (list, tuple)):
                uids = val
            else:
                errors.append(
                    f"{field}: expected list of UID strings, got {type(val).__name__} ({val!r})"
                )
                continue
            for uid in uids:
                if not isinstance(uid, str):
                    errors.append(f"{field}: expected string UID, got {type(uid).__name__} ({uid!r})")
                    continue
                if not _UID_PATTERN.match(uid):
                    errors.append(f"{field}: '{uid}' does not match expected UID pattern (e.g. SYS-001)")
                    continue
                prefix = uid.rsplit("-", 1)[0] + "-"
                if prefix not in known_prefixes:
                    errors.append(
                        f"{field}: '{uid}' has unknown prefix '{prefix}' "
                        f"(known: {sorted(known_prefixes)})"
                    )
                elif field not in _HISTORICAL_LINK_FIELDS and (written is None or field in written):
                    if existing is None:
                        existing = {item.uid for item in self._adapter.load_all()}
                    if uid not in existing:
                        errors.append(f"{field}: '{uid}' does not exist; create it first, or leave it out")
        errors += self._link_type_errors(data)
        errors += self._status_errors(data)
        if errors:
            raise ValidationError("Item link validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    def _status_errors(self, data: dict) -> list[str]:
        """A `status` that is not a state of the item's type (`banana`)."""
        status = data.get("status")
        uid = data.get("id") or data.get("uid") or ""
        doc_type = self._config.doc_type_of(uid) if uid else None
        allowed = self._config.valid_states(doc_type.code) if doc_type else None
        if status and allowed is not None and status not in allowed:
            return [f"status: '{status}' is not a state of {doc_type.code} (one of {', '.join(sorted(allowed))})"]
        return []

    def _link_type_errors(self, data: dict) -> list[str]:
        """Links whose target is of a type the field does not accept (`satisfies` → CRS only)."""
        uid = data.get("id") or data.get("uid") or ""
        doc_type = self._config.doc_type_of(uid) if uid else None
        errors = []
        for field, allowed in (self._config.link_properties(doc_type.code) if doc_type else {}).items():
            if not allowed:
                continue
            value = data.get(field)
            for target in [value] if isinstance(value, str) else value or []:
                target_type = self._config.doc_type_of(target) if isinstance(target, str) else None
                if target_type is not None and target_type.code not in allowed:
                    errors.append(
                        f"{field}: '{target}' is a {target_type.code}, and {doc_type.code}.{field} "
                        f"accepts only {', '.join(allowed)}"
                    )
        return errors

    def create_item(self, data: dict) -> dict:
        if 'id' in data:
            raise ValueError("IDs are assigned: leave 'id' out of the data.")
        data = dict(data)
        doc_type_code = data.pop('type', None)
        if not doc_type_code:
            raise ValueError("Cannot auto-generate ID: document type not specified")
        dt_cfg = self._config.get_doc_type(doc_type_code)
        if not dt_cfg:
            codes = ", ".join(dt.code for dt in self._config.doc_types)
            raise ValueError(f"Unknown doc type '{doc_type_code}'. Valid codes: {codes}.")
        # Every ID ever used, not only those present. Reusing a deleted ID makes
        # one identifier mean two different items over a project's life, and
        # every reference to it — a CR's affected_items, an approval record, a
        # test's dhf_links — silently retargets.
        prefix = dt_cfg.prefix
        numbers = [
            int(i[len(prefix):]) for i in self._adapter.used_ids()
            if i.startswith(prefix) and i[len(prefix):].isdigit()
        ]
        data['id'] = f"{prefix}{max(numbers, default=0) + 1:03d}"

        if dt_cfg.lifecycle:
            # Find initial state
            for t in dt_cfg.lifecycle.get('transitions', []):
                from_states = t.get('from_states', [])
                if None in from_states or 'null' in from_states:
                    data['status'] = t['to_state']
                    break

        self._validate_item_links(data)

        # Validate against doc-type schema before saving
        if self._loader.project_config:
            from pathlib import Path as _Path
            self._loader._validate_against_schema(data, _Path(f"{data['id']}.yaml"))

        item = Item.model_validate(data)
        self._adapter.save(item)
        return self.get_item(item.uid)

    def delete_item(self, uid: str) -> Optional[dict]:
        """Remove an item no other item links to; returns it as it was, or None when there is none."""
        existing = self.get_item(uid)
        if existing is None:
            return None
        linking = [it["id"] for it in self.list_items() if it["id"] != uid and uid in it.get("all_linked_ids", [])]
        if linking:
            raise RefusedWrite(f"{uid} not deleted: {', '.join(linking)} link to it. Remove those links first.")
        self._adapter.delete(uid)
        return existing

    def update_item(self, uid: str, data: dict) -> Optional[dict]:
        """Write the fields given. A lifecycle state is not one of them: it moves only by transition,
        which is what enforces the criteria on the way."""
        existing = self._adapter.load_by_uid(uid)
        if not existing:
            return None
        for field in _NOT_SET_BY_CALLER:
            if field in data:
                raise RefusedWrite(f"{uid} not updated: '{field}' is derived by the store and cannot be set.")
        dt = self._config.doc_type_of(uid)
        current = existing.model_dump().get("status")
        # A status that is no state of the type has no move out of it; writing a real state
        # over it is the repair `verify dhf` asks for, so that one write is allowed.
        broken = bool(current) and current not in (self._config.valid_states(dt.code) or ()) if dt else False
        if dt and dt.lifecycle and "status" in data and data["status"] != current and not broken:
            raise RefusedWrite(
                f"{uid} not updated: its status moves only by `item transition {uid} <state>`, "
                f"which checks the criteria of the move; it is '{current}'."
            )
        return self._update_item(uid, data)

    def _update_item(self, uid: str, data: dict) -> Optional[dict]:
        from dhfkit.lifecycle import get_initial_state, is_stable

        existing = self._adapter.load_by_uid(uid)
        if not existing:
            return None

        # Guard: ID is immutable — reject any attempt to change it
        incoming_id = data.get('id')
        if incoming_id is not None and incoming_id != existing.uid:
            raise ValidationError("Item ID is immutable and cannot be changed")

        # Editing an item in a stable state returns it to the initial state for re-approval.
        # Editing one mid-lifecycle keeps its progress, and a write that moves the status
        # (a transition) lands where it was sent.
        dt = self._config.doc_type_of(uid)
        if dt and dt.lifecycle:
            old_status = existing.model_dump().get("status")
            moves = data.get("status", old_status) != old_status
            if old_status and is_stable(self._config, old_status) and not moves:
                initial = get_initial_state(self._config, dt.code)
                approval_fields = [
                    "approved_by", "approved_date", "reviewer", "review_date",
                    "verified_by", "verified_date", "released_by", "released_date",
                ]
                data = {k: v for k, v in data.items() if k not in approval_fields}
                data = {**data, "status": initial}
                for field in approval_fields:
                    data[field] = None

        updated_data = existing.model_dump(exclude_unset=True)
        # Strip computed/non-model keys that should not be persisted
        data = {k: v for k, v in data.items() if k != "all_linked_ids"}
        updated_data.update(data)
        # Remove keys explicitly set to None (signal to clear the field)
        updated_data = {k: v for k, v in updated_data.items() if v is not None}
        self._validate_item_links(updated_data, written=set(data))
        # What the loader would refuse must not be written: one unreadable item
        # makes the whole DHF unreadable, this command included.
        try:
            self._loader._validate_against_schema(
                {("id" if k == "uid" else k): v for k, v in updated_data.items()},
                Path(existing.file_path))
        except ValidationError as exc:
            raise RefusedWrite(f"{uid} not updated: {exc}") from exc
        item = Item.model_validate(updated_data)
        self._adapter.save(item)
        return self.get_item(item.uid)

    def get_available_transitions(self, item_id: str) -> List[Dict]:
        """Return available lifecycle transitions for an item."""
        from dhfkit.lifecycle import get_available_transitions
        item = self.get_item(item_id)
        if item is None:
            return []
        return get_available_transitions(self._config, item, self._listed_in)

    def unmet_criteria(self, item_id: str, to_state: str) -> List[Dict]:
        """The required criteria of the transition into *to_state* the item does not meet."""
        from dhfkit.lifecycle import unmet_criteria
        item = self.get_item(item_id)
        return unmet_criteria(self._config, item, to_state) if item is not None else []

    def execute_transition(self, item_id: str, to_state: str) -> Dict:
        """Execute a lifecycle state transition for an item."""
        from dhfkit.lifecycle import execute_transition
        return execute_transition(
            config=self._config,
            get_item_fn=self.get_item,
            update_item_fn=self._update_item,
            item_id=item_id,
            to_state=to_state,
            listed_in=self._listed_in,
        )

    def _listed_in(self, criterion: dict, uid: str) -> bool:
        """Whether any item of the criterion's `role` or `type` names *uid* in its `field` (a release listing a CR)."""
        role = criterion.get("role")
        codes = [dt.code for dt in self._config.doc_types if dt.role == role] if role else [criterion.get("type")]
        return any(
            uid in (item.get(criterion.get("field")) or [])
            for code in codes for item in self.list_items(code)
        )

    def validate_schema(self) -> dict:
        """Validate all YAML files; returns {'valid': bool, 'errors': [...]}."""
        errors = []
        items = []
        try:
            items = self._adapter.load_all()
        except ValidationError as e:
            errors.append(str(e))
        errors.extend(self._adapter.integrity_errors())
        return {'valid': len(errors) == 0, 'errors': errors,
                'item_count': len(items) if not errors else 0}

    @property
    def store_type(self) -> str:
        """The `type` in `store:` of global.yaml."""
        return str((self._config.store or {}).get("type", "yaml"))

    @property
    def tracks_files(self) -> bool:
        """Whether items are files in Git, which `verify impact` and the build stages read."""
        return bool(getattr(self._adapter, "tracks_files", False))

    @property
    def config(self):
        """The project configuration this adapter was opened against."""
        return self._config

    # ------------------------------------------------------------------
    # Document generation
    # ------------------------------------------------------------------

    def get_available_doc_types(self) -> List[str]:
        return list(self._doc_specs.keys())

    def _generator(self):
        from dhfkit.document_generation import DocumentGenerator
        return DocumentGenerator(self._adapter, self._config, self._template_dirs())

    def render_spec(self, doc_type_code: str, fmt: str, out_dir: Path, version: str, notice: str = "") -> dict:
        """Render a specification into ``out_dir`` at ``version``; the DHF is not written.

        ``notice`` is one line the specification prints under its metadata table.
        """
        gen = self._generator()
        content = gen.render_markdown_spec(doc_type_code, self._doc_specs, version, notice)
        path = gen.export(doc_type_code, content, fmt, out_dir, version)
        return {"doc_type": doc_type_code, "path": str(path), "version": version}

    def render_document(self, template: str, context: dict, fmt: str, output: Path, version: str | None = None) -> Path:
        """Render a specification template with a caller's data to ``output``; the DHF is not written."""
        gen = self._generator()
        return gen.write(gen.render_template(template, context), fmt, output, version)

    def render_markdown(self, text: str, fmt: str, output: Path, version: str | None = None) -> Path:
        """Render a Markdown document, such as a plan, to ``output`` as the specifications are rendered."""
        return self._generator().write(text, fmt, output, version)

    def page_marks(self, version: str | None = None) -> str:
        """The running header and footer a printed document of this project carries."""
        return self._generator().page_marks(version)

    # ------------------------------------------------------------------
    # Document access
    # ------------------------------------------------------------------

    def _rebuild_doc_index(self) -> None:
        """Scan documents/ once and populate self._doc_index (stem → Path)."""
        self._doc_index = {}
        docs_dir = self._dhf_root / "documents"
        if not docs_dir.exists():
            return
        for candidate in docs_dir.rglob("*"):
            if candidate.is_file() and not candidate.name.startswith("."):
                self._doc_index[candidate.stem] = candidate

    def get_document(self, doc_id: str) -> Optional[str]:
        """Return the text content of a DHF document by its logical ID (filename stem).

        Looks up doc_id in the pre-built index (no rglob per call).
        For example, get_document("development_plan") finds
        documents/plans/development_plan.md.

        Args:
            doc_id: Logical document identifier — the filename without extension
                    (e.g. 'development_plan', 'verification_plan', 'release_notes').

        Returns:
            File text content, or None if no matching document is found.
        """
        path = self._doc_index.get(doc_id)
        if path is None or not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def list_documents(self, category: Optional[str] = None) -> List[str]:
        """Logical document IDs (filename stems) under documents/.

        `category` narrows to one subdirectory: `list_documents("plans")` gives the plans.
        """
        if category is None:
            return list(self._doc_index.keys())
        root = (self._dhf_root / "documents" / category).resolve()
        return [
            doc_id for doc_id, path in self._doc_index.items()
            if root in path.resolve().parents
        ]

    def document_path(self, doc_id: str) -> Optional[Path]:
        """Where a document lives, for a caller that needs the file rather than its text."""
        return self._doc_index.get(doc_id)
