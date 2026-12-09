"""
StubDHFAdapter — an in-memory item store for medharness unit tests.

It answers the calls medharness makes of the DHFStore interface, with no filesystem.
Use build_test_adapter() from tests/fixtures/data.py for a pre-populated instance.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional


def _default_item_types() -> list[dict]:
    return [
        {"display_name": "Use Case", "code": "UC", "prefix": "UC-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Customer Requirement", "code": "CRS", "prefix": "CRS-", "parent_types": ["UC"], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "System Requirement", "code": "SYS", "prefix": "SYS-", "parent_types": ["CRS"], "has_verification": True, "lifecycle": None, "fields": []},
        {"display_name": "Software Requirement", "code": "SRS", "prefix": "SRS-", "parent_types": ["SYS"], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "System Architecture", "code": "SYSARCH", "prefix": "SYSARCH-", "parent_types": ["SYS"], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Risk Analysis", "code": "RISK", "prefix": "RISK-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Risk Control Measure", "code": "RCM", "prefix": "RCM-", "parent_types": ["RISK"], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Release", "code": "REL", "prefix": "REL-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Defect", "code": "DEF", "prefix": "DEF-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Change Request", "code": "CR", "prefix": "CR-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
        {"display_name": "Test Case", "code": "TC", "prefix": "TC-", "parent_types": [], "has_verification": False, "lifecycle": None, "fields": []},
    ]


class StubDHFAdapter:
    """An in-memory store for testing."""

    def __init__(self) -> None:
        self._items: Dict[str, dict] = {}
        self._documents: Dict[str, str] = {}
        self._item_types: list[dict] = _default_item_types()
        # The shipped defaults, as the real store would load them.
        from dhfkit.models.config import ProjectConfig
        from dhfkit.paths import DEFAULTS_DIR as _TEMPLATES_DIR

        self.config = ProjectConfig.load(_TEMPLATES_DIR / "config")

    # ------------------------------------------------------------------
    # Item CRUD

    def get_item(self, uid: str) -> Optional[dict]:
        return self._items.get(uid)

    def list_items(self, doc_type: Optional[str] = None) -> List[dict]:
        items = list(self._items.values())
        if doc_type:
            prefix = f"{doc_type}-"
            items = [i for i in items if i["id"].startswith(prefix)]
        return items

    def create_item(self, data: dict, author: str = "system", cr_id: Optional[str] = None) -> dict:
        uid = data.get("id")
        if uid is None:
            prefix = f"{data.get('type', 'UNK')}-"
            uid = self._next_id(prefix)
            data = {**data, "id": uid}
        self._items[uid] = dict(data)
        if "type" not in self._items[uid]:
            doc_type = self.config.doc_type_of(uid)
            self._items[uid]["type"] = doc_type.code if doc_type else uid.split("-")[0]
        _add_all_linked_ids(self._items[uid])
        return self._items[uid]

    def update_item(self, uid: str, data: dict, author: Optional[str] = None, cr_id: Optional[str] = None) -> Optional[dict]:
        if uid not in self._items:
            return None
        self._items[uid] = {**self._items[uid], **data}
        return self._items[uid]

    # ------------------------------------------------------------------
    # Lifecycle

    def get_available_transitions(self, item_id: str) -> List[Dict]:
        return []

    def execute_transition(self, item_id: str, to_state: str, performed_by: Optional[str] = None) -> dict:
        if item_id not in self._items:
            raise ValueError(f"Item not found: {item_id}")
        self._items[item_id] = {**self._items[item_id], "status": to_state, f"{to_state}_by": performed_by}
        return self._items[item_id]

    # ------------------------------------------------------------------
    # Item type metadata

    def list_item_types(self) -> List[dict]:
        return [dict(t) for t in self._item_types]

    # ------------------------------------------------------------------
    # Validation

    def validate_schema(self) -> dict:
        return {"valid": True, "errors": []}

    # ------------------------------------------------------------------
    # Documents

    def get_document(self, doc_id: str) -> Optional[str]:
        return self._documents.get(doc_id)

    def list_documents(self) -> List[str]:
        return list(self._documents.keys())

    def page_marks(self, version: Optional[str] = None) -> str:
        return ""

    def render_markdown(self, text: str, fmt: str, output: Path, version: Optional[str] = None) -> Path:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        return output

    # ------------------------------------------------------------------
    # Document types

    def get_available_doc_types(self) -> List[str]:
        return ["SYS", "CRS", "SRS", "SWDD"]

    # ------------------------------------------------------------------
    # Internal

    def _next_id(self, type_prefix: str) -> str:
        n = 1
        while f"{type_prefix}{n:03d}" in self._items:
            n += 1
        return f"{type_prefix}{n:03d}"


def _add_all_linked_ids(item: dict) -> None:
    _LINK_FIELDS = ("derives_from", "implements", "mitigates", "satisfies", "guided_by", "informs", "design", "verifies", "validates")
    linked = []
    for field in _LINK_FIELDS:
        vals = item.get(field)
        if isinstance(vals, list):
            linked.extend(vals)
    item["all_linked_ids"] = linked
