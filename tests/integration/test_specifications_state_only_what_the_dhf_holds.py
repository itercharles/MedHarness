"""A generated specification says what the items hold, and invents nothing.

The templates counted `approved`/`draft`/`retired` items, though no requirement
type has a lifecycle, so every document reported zero of each and an approval rate
of 0%. They listed a requirement's links from a field that does not exist, so the
traceability they promised never appeared, and the CR specification summarised
statuses no CR can have.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dhfkit.store import open_store
from medharness.scaffold import replace_placeholders, scaffold_dhf


@pytest.fixture
def store(tmp_path: Path):
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Specs")
    return open_store(tmp_path / "DHF")


def _render(store, code: str) -> str:
    return store._generator().render_markdown_spec(code, store._doc_specs, "1.0")


def test_no_specification_reports_states_its_items_cannot_have(store) -> None:
    for code in store.get_available_doc_types():
        md = _render(store, code)
        for invented in ("Retired", "Approval Rate", "Document Owner", "Next Review", "UNKNOWN"):
            assert invented not in md, f"{code} specification says {invented!r}"


def test_a_requirement_lists_the_items_it_links_to(store) -> None:
    md = _render(store, "SRS")
    assert "#### Linked Items" in md and "- SYS-001: " in md


@pytest.mark.parametrize("code", ["CRS", "SYS", "SRS"])
def test_a_verification_method_is_printed_as_text(store, code: str) -> None:
    store.update_item(f"{code}-001", {"verification_method": ["Test", "Inspection"]})
    assert "**Verification Method**: Test, Inspection" in _render(store, code)


def test_the_cr_specification_summarises_the_statuses_the_crs_have(store) -> None:
    md = _render(store, "CR")
    assert "- **NEW**: 1 change request(s)" in md
    assert "Draft" not in md, "a specification cannot say whether its release is approved; the approval sheet does"


def test_a_specification_for_a_type_of_its_own_keeps_the_defaults(tmp_path: Path) -> None:
    """`document_specifications` is merged per type: naming one did not used to keep the other twelve."""
    scaffold_dhf(tmp_path)
    replace_placeholders(tmp_path, "Specs")
    config = tmp_path / "DHF" / "config"
    (config / "doc_types").mkdir(exist_ok=True)
    (config / "doc_types" / "haz.yaml").write_text(
        "code: HAZ\nname: Hazard\nprefix: HAZ-\ndirectory: 05_haz\nproperties:\n- id\n"
        "- name: title\n  format: short_text\n  label: Title\n")
    (config / "global.yaml").write_text((config / "global.yaml").read_text() +
        "document_specifications:\n  HAZ:\n    source: requirements_specification.md.j2\n    doc_type_name: Hazard\n")

    store = open_store(tmp_path / "DHF")

    assert {"HAZ", "SRS", "CR"} <= set(store.get_available_doc_types())
    assert "Hazard" in _render(store, "HAZ")
