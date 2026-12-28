"""YAML file loader for items."""

import copy
import functools
import re
from pathlib import Path
import yaml
from typing import Any, Dict, List, Optional
from dhfkit.models.item import Item
from pydantic import ValidationError as PydanticError

from dhfkit.exceptions import ValidationError


# Fields that are always valid regardless of doc-type config.
# These are written exclusively by the saver — NOT user-defined business fields.
# All other allowed fields (lifecycle tracking, verification, etc.) are derived
# dynamically from the doc type's lifecycle config in _build_lifecycle_fields().
_SYSTEM_FIELDS = {
    # Written by the saver
    'id', 'doc_type', 'type', 'status', 'file_path', 'timestamp',
    # Explicit fields on the Item model — available for any doc type
    'reviewer', 'review_date',
}


# One command reads the DHF many times over; parsing is what costs, so it is done once per
# distinct file content, with libyaml when it is installed.
@functools.lru_cache(maxsize=8192)
def _parse(raw: bytes) -> Any:
    return yaml.load(raw, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


class ItemLoader:
    """Load items from YAML files."""

    def __init__(self, specs_dir: Path, project_config=None):
        """
        Initialize loader.

        Args:
            specs_dir:      Path to the items directory.
            project_config: Optional ProjectConfig used for strict schema
                            validation.  When provided, every YAML file is
                            validated against the doc-type definition before
                            being parsed by Pydantic.
        """
        self.specs_dir = specs_dir
        self.project_config = project_config

    def load_all(self) -> List[Item]:
        """Load all items from the specifications directory."""
        items = []

        if not self.specs_dir.exists():
            return items

        # Items are `.yaml` files, and only those: every other reader (the duplicate-ID check,
        # the branch diff) looks for that suffix, so a `.yml` item would escape them.
        stray = sorted(self.specs_dir.rglob("*.yml"))
        if stray:
            raise ValidationError(f"{stray[0]}: an item file ends in .yaml; rename it")

        for yaml_file in self.specs_dir.rglob("*.yaml"):
            items.append(self.load_file(yaml_file))

        return items

    def load_file(self, file_path: Path) -> Optional[Item]:
        """
        Load a single item from a YAML file.

        Raises:
            ValidationError: If strict schema validation is enabled and the
                             file does not conform to its doc-type schema.
        """
        # A file that will not load is an error, never a skipped item: dropping
        # it silently shrinks every coverage denominator it would have been in.
        try:
            # The Item keeps references into what it is built from, and the parse is shared.
            raw = file_path.read_bytes()
            data = copy.deepcopy(_parse(raw))
        except (OSError, yaml.YAMLError) as exc:
            if isinstance(exc, yaml.YAMLError) and re.search(rb"^<<<<<<< ", raw, re.M):
                raise ValidationError(f"{file_path} could not be read: it holds an unresolved merge conflict. Keep what is "
                                      "right of both sides and remove the lines Git added (`<<<<<<<`, `=======`, `>>>>>>>`)") from exc
            raise ValidationError(f"{file_path} could not be read: {exc}") from exc

        if not data:
            # An emptied requirement would otherwise vanish from every coverage count.
            raise ValidationError(f"{file_path} is empty: an item file holds at least its id")
        if not isinstance(data, dict):
            raise ValidationError(
                f"{file_path} must be a mapping of fields to values, "
                f"not a {type(data).__name__}"
            )

        if self.project_config:
            self._validate_against_schema(data, file_path)

        try:
            item = Item.model_validate(data)
        except PydanticError as exc:
            raise ValidationError(f"{file_path}: {exc}") from exc
        item.file_path = str(file_path.absolute())  # type: ignore
        return item

    def load_by_prefix(self, prefix: str) -> List[Item]:
        """Load items whose UID starts with *prefix*."""
        return [item for item in self.load_all() if item.uid.startswith(prefix)]

    def load_by_uid(self, uid: str) -> Optional[Item]:
        """Load a specific item by UID, or None if not found."""
        for item in self.load_all():
            if item.uid == uid:
                return item
        return None

    # ------------------------------------------------------------------
    # Schema validation helpers
    # ------------------------------------------------------------------

    def _validate_against_schema(self, data: Dict[str, Any], file_path: Path) -> None:
        """
        Validate raw YAML data against the doc-type definition in project_config.

        Checks:
          1. 'id' field is present.
          2. The doc type is recognised.
          3. No unknown fields are present.
          4. All required fields are present and non-empty.
          5. Field values conform to their format (select, multiselect, relationship).

        Raises:
            ValidationError: on the first violation found.
        """
        item_id = data.get('id')
        if not item_id:
            raise ValidationError(f"{file_path.name}: Missing required 'id' field")

        doc_type = self.project_config.doc_type_of(item_id)
        if not doc_type:
            raise ValidationError(
                f"{file_path.name}: No doc type has a prefix that '{item_id}' starts with"
            )
        doc_type_code = doc_type.code

        # Build allowed / required field sets from the property definitions
        allowed_fields = set(_SYSTEM_FIELDS)
        allowed_fields |= self._build_lifecycle_fields(doc_type)
        required_fields: set = set()
        field_configs: Dict[str, Dict] = {}

        for prop in doc_type.properties:
            if isinstance(prop, dict):
                name = prop['name']
                allowed_fields.add(name)
                field_configs[name] = prop
                if prop.get('required'):
                    required_fields.add(name)
            elif isinstance(prop, str):
                allowed_fields.add(prop)
            else:
                # PropertyConfig object
                name = prop.name
                allowed_fields.add(name)

        # 3. Unknown fields
        for field in data:
            if field not in allowed_fields:
                raise ValidationError(
                    f"{file_path.name}: Unknown field '{field}' for doc type "
                    f"'{doc_type_code}'. Allowed: {sorted(allowed_fields)}"
                )

        # 4. Required fields
        for field in required_fields:
            if not data.get(field):
                options = field_configs.get(field, {}).get('options')
                raise ValidationError(
                    f"{file_path.name}: Required field '{field}' is missing or empty"
                    + (f". Must be one of: {options}" if options else "")
                )

        # 5. Field value formats
        for field_name, field_cfg in field_configs.items():
            if field_name in data and data[field_name] is not None:
                self._validate_field_value(data[field_name], field_cfg, file_path)

    def _build_lifecycle_fields(self, doc_type) -> set:
        """
        Derive the set of fields that the lifecycle engine and UI may write for
        this doc type, based on its lifecycle config.

        Covers:
          - {state}_by / {state}_date for every transition target state
          - review_by / review_date for the in_review state
          - field names referenced by field_not_empty and field_written criteria
        """
        fields: set = set()
        lifecycle = doc_type.lifecycle
        if lifecycle:
            for transition in lifecycle.get('transitions', []) or []:
                to_state = transition.get('to_state')
                if to_state:
                    if to_state == 'in_review':
                        fields.add('review_by')
                        fields.add('review_date')
                    else:
                        fields.add(f'{to_state}_by')
                        fields.add(f'{to_state}_date')

                for criterion in transition.get('criteria', []) or []:
                    check_type = criterion.get('check_type')
                    if check_type in ('field_not_empty', 'field_written'):
                        field_name = criterion.get('field')
                        if field_name:
                            fields.add(field_name)

        return fields

    def _validate_field_value(
        self, value: Any, field_config: Dict[str, Any], file_path: Path
    ) -> None:
        """Validate a single field value against its format configuration."""
        field_name = field_config['name']
        field_format = field_config.get('format', 'short_text')

        if field_config.get('format') in ('short_text', 'long_text'):
            # Readers treat a text field as a string. A field that declares no format may hold a
            # structure (`triage_result`), so only a declared text format is checked.
            if not isinstance(value, (str, int, float)):
                raise ValidationError(
                    f"{file_path.name}: Field '{field_name}' must be text, got {type(value).__name__}"
                )

        elif field_format == 'select':
            options = field_config.get('options', [])
            if options and value not in options:
                raise ValidationError(
                    f"{file_path.name}: Invalid value '{value}' for field "
                    f"'{field_name}'. Must be one of: {options}"
                )

        elif field_format in ('multiselect', 'item_multiselect'):
            if not isinstance(value, list):
                options = field_config.get('options') or []
                raise ValidationError(
                    f"{file_path.name}: Field '{field_name}' must be a list, "
                    f"got {type(value).__name__}" + (f". Write it as [\"{options[0]}\"]" if options else "")
                )
            if field_format == 'multiselect':
                options = field_config.get('options', [])
                for v in value:
                    if options and v not in options:
                        raise ValidationError(
                            f"{file_path.name}: Invalid value '{v}' in field "
                            f"'{field_name}'. Must be one of: {options}"
                        )

        elif field_format == 'relationship':
            if not isinstance(value, (list, str)):
                raise ValidationError(
                    f"{file_path.name}: Field '{field_name}' must be a list or "
                    f"string, got {type(value).__name__}"
                )
