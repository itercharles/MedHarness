"""
Shared test data fixtures for API tests.

Provides a pre-populated StubDHFAdapter.
"""

from typing import Dict, List


def get_test_dataset() -> List[Dict]:
    """
    Get minimal test dataset for API tests.

    Returns complete traceability chain and supporting items.
    """
    from tests.fixtures.shared_test_data import get_common_test_dataset

    items = get_common_test_dataset()

    # Extended items only needed by medharness API tests
    items.extend([
        {
            'id': 'CR-002',
            'title': 'Approved Change Request with PR',
            'description': 'Change request that has been approved and has linked PRs',
            'justification': 'Demonstrates CR-git-evidence policy check',
            'status': 'approved',
            'affected_items': ['SYS-001'],
            'implementation_prs': ['https://github.com/org/repo/pull/42'],
        },
        {
            'id': 'DEF-001',
            'title': 'Closed High Defect',
            'description': 'A high-severity defect that has been resolved and closed.',
            'severity': 'High',
            'status': 'closed',
        },
        {
            'id': 'DEF-002',
            'title': 'Closed Low Defect',
            'description': 'A low-severity defect that has been closed.',
            'severity': 'Low',
            'status': 'closed',
        },
    ])

    return items


def build_test_adapter():
    """
    Build a StubDHFAdapter pre-populated with the standard test dataset.

    Returns a fully configured in-memory adapter. IDs are stable and
    cross-reference
    each other.
    """
    from tests.fixtures.stub_adapter import StubDHFAdapter

    adapter = StubDHFAdapter()
    for item in get_test_dataset():
        _add_all_linked_ids(item)
        adapter._items[item['id']] = item

    # Standard test document for document_content checks
    adapter._documents['test_plan'] = (
        "# Test Plan\n\nThis document describes testing and verification procedures.\n"
    )

    return adapter


def _add_all_linked_ids(item: dict) -> None:
    _LINK_FIELDS = ("derives_from", "implements", "mitigates", "satisfies", "guided_by", "informs", "design", "verifies", "validates")
    linked = []
    for field in _LINK_FIELDS:
        vals = item.get(field)
        if isinstance(vals, list):
            linked.extend(vals)
    item["all_linked_ids"] = linked
