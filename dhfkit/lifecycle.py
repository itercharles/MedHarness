"""Lifecycle engine for DHF items.

Pure functions that operate on ProjectConfig and item dicts.
No dependency on MedHarness.
"""

import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from dhfkit.models.config import ProjectConfig


def get_state_info(config: ProjectConfig, state_id: str) -> Dict[str, Any]:
    """Return metadata for a global lifecycle state.

    Raises ValueError if the state is not found.
    """
    if config.global_lifecycle:
        for state in config.global_lifecycle.states:
            if state.id == state_id:
                return {
                    "id": state.id,
                    "label": state.label,
                    "action_label": state.action_label or state.label,
                    "is_stable": state.is_stable,
                }
    raise ValueError(f"State '{state_id}' not found in global lifecycle configuration.")


def get_initial_state(config: ProjectConfig, doc_type_code: str) -> Optional[str]:
    """Return the initial lifecycle state for a doc type code, or None."""
    dt = config.get_doc_type(doc_type_code)
    if not dt or not dt.lifecycle:
        return None
    for t in dt.lifecycle.get("transitions", []):
        if None in t.get("from_states", []) or "null" in t.get("from_states", []):
            return t["to_state"]
    return None


def is_stable(config: ProjectConfig, status: str) -> bool:
    """Return True if *status* is a stable (locked) state."""
    try:
        return get_state_info(config, status).get("is_stable", False)
    except ValueError:
        return False


#: ``listed_in(type_code, field, uid)``: whether any item of that type lists *uid* in *field*.
#: Only the store can answer it; a criterion that needs it is blocking without one.
ListedIn = Callable[[str, str, str], bool]


#: The fewest words a `field_written` text may have: it stops an empty answer ("x", "done"), no more.
MIN_WORDS = 3


def says_something(text: Any, placeholder_patterns: Sequence[str] = ()) -> bool:
    """Whether *text* is prose that is neither a placeholder nor shorter than `MIN_WORDS` words."""
    return (isinstance(text, str) and len(text.split()) >= MIN_WORDS
            and not any(re.search(p, text, re.IGNORECASE) for p in placeholder_patterns))


#: The `check_type`s a transition's criteria may use; any other value blocks the transition.
CHECK_TYPES = {
    "field_present": "The field is set, possibly to an empty list",
    "field_not_empty": "The field is set and not empty",
    "field_written": "The field is prose: not a placeholder, at least three words",
    "not_listed_in": "No item of the criterion's `type` lists this item in `field`",
}


def _validate_criteria(
    item: Dict[str, Any],
    criteria: List[Dict[str, Any]],
    listed_in: Optional[ListedIn] = None,
    placeholder_patterns: Sequence[str] = (),
) -> Tuple[bool, List[str]]:
    """Check transition criteria against an item dict.

    Returns (can_transition, list_of_blocking_criterion_ids).
    """
    blocking = []
    for criterion in criteria:
        if not criterion.get("required", False):
            continue
        check_type = criterion.get("check_type")
        field = criterion.get("field")
        if check_type == "field_not_empty":
            if not item.get(field):
                blocking.append(criterion["id"])
        elif check_type == "field_written":
            if not says_something(item.get(field), placeholder_patterns):
                blocking.append(criterion["id"])
        elif check_type == "not_listed_in":
            # The item may not be named by another: a CR in a release is part of what shipped.
            if listed_in is None or listed_in(criterion["type"], field, item["id"]):
                blocking.append(criterion["id"])
        elif check_type == "field_present":
            # Present but possibly empty: "assessed, nothing affected" is a
            # complete answer, and the checks above read [] as absent.
            if field not in item or item.get(field) is None:
                blocking.append(criterion["id"])
        else:
            # Fail closed: a typo in `check_type` must block the transition,
            # not fall off the end of this chain and approve everything.
            blocking.append(
                f"{criterion.get('id', '?')} (unknown check_type "
                f"{check_type!r})"
            )
    return (len(blocking) == 0, blocking)


def get_available_transitions(
    config: ProjectConfig,
    item: Dict[str, Any],
    listed_in: Optional[ListedIn] = None,
) -> List[Dict[str, Any]]:
    """Return the list of allowed transitions from the item's current state."""
    dt = config.doc_type_of(item["id"])
    if not dt or not dt.lifecycle:
        return []

    current_status = item.get("status")
    available = []
    for transition in dt.lifecycle.get("transitions", []):
        from_states = transition.get("from_states", [])
        if current_status not in from_states and not (
            current_status is None and None in from_states
        ):
            continue

        to_state = transition["to_state"]
        try:
            state_info = get_state_info(config, to_state)
        except ValueError:
            # global.yaml is project-owned and `upgrade` never rewrites it, so
            # a doc type can outgrow it. Report the missing state rather than
            # dropping the transition, which makes a config fault look like a
            # rule.
            available.append({
                "to_state": to_state,
                "action_label": to_state.title(),
                "can_transition": False,
                "blocking_criteria": [
                    f"state {to_state!r} is not defined in global_lifecycle.states"
                ],
            })
            continue

        can_transition, blocking = _validate_criteria(
            item, transition.get("criteria", []), listed_in, config.placeholder_patterns
        )
        available.append({
            "to_state": to_state,
            "action_label": state_info.get("action_label", to_state.title()),
            "criteria": transition.get("criteria", []),
            "can_transition": can_transition,
            "blocking_criteria": blocking,
        })
    return available


def unmet_criteria(config: ProjectConfig, item: Dict[str, Any], to_state: str,
                   listed_in: Optional[ListedIn] = None) -> List[Dict[str, Any]]:
    """The required criteria of the transition into *to_state* that *item* does not meet.

    Whatever state the item is in now: a gate that runs after the transition, on `main`, asks
    the same question the transition itself asked. Each is ``{id, name, field}``.
    """
    dt = config.doc_type_of(item["id"])
    unmet: Dict[str, Dict[str, Any]] = {}
    for transition in ((dt.lifecycle if dt else None) or {}).get("transitions", []):
        if transition.get("to_state") != to_state:
            continue
        criteria = transition.get("criteria", [])
        _, blocking = _validate_criteria(item, criteria, listed_in, config.placeholder_patterns)
        for criterion in criteria:
            if criterion.get("id") in blocking:
                unmet.setdefault(criterion["id"], {
                    "id": criterion["id"], "name": criterion.get("name", criterion["id"]),
                    "field": criterion.get("field", ""),
                })
    return list(unmet.values())


def execute_transition(
    config: ProjectConfig,
    get_item_fn,
    update_item_fn,
    item_id: str,
    to_state: str,
    listed_in: Optional[ListedIn] = None,
) -> Dict[str, Any]:
    """Execute a lifecycle transition.

    Args:
        config:         ProjectConfig instance.
        get_item_fn:    Callable(uid) -> Optional[dict] — load item from store.
        update_item_fn: Callable(uid, data) -> dict — persist item.
        item_id:        UID of the item to transition.
        to_state:       Target state ID.

    Raises:
        ValueError: if item not found, transition not allowed, or criteria unmet.
    """
    item = get_item_fn(item_id)
    if item is None:
        raise ValueError(f"Item '{item_id}' not found.")
    dt = config.doc_type_of(item_id)
    if dt and not dt.lifecycle:
        raise ValueError(f"{dt.code} has no lifecycle: {item_id} has no status to move.")

    available = get_available_transitions(config, item, listed_in)
    transition = next((t for t in available if t["to_state"] == to_state), None)
    if transition is None:
        raise ValueError(
            f"Transition to '{to_state}' is not allowed from state '{item.get('status')}'; "
            + (f"it can move to: {', '.join(t['to_state'] for t in available)}." if available
               else "it can move to no other state.")
        )
    if not transition["can_transition"]:
        unmet = unmet_criteria(config, item, to_state, listed_in)
        named = [f"{c['name']} ({c['field']})" if c["field"] else c["name"] for c in unmet]
        reason = "; ".join(named) or ", ".join(transition["blocking_criteria"])
        raise ValueError(f"{item_id} cannot move to '{to_state}': {reason}.")

    item["status"] = to_state
    return update_item_fn(item_id, item)
