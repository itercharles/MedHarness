"""Custom exceptions for DHF."""


class ValidationError(Exception):
    """Raised when an item YAML file fails schema validation against doc-type config."""
    pass


class RefusedWrite(ValidationError):
    """A write was refused because the item would not load; nothing was written."""


class DHFDataError(Exception):
    """The DHF's own data could not be read.

    Distinct from a finding: a gate cannot run at all against a DHF whose items do not load.
    """


def schema_message(exc, names: dict[tuple, str] | None = None) -> str:
    """A pydantic ValidationError in one line: each field with what is wrong with it.

    *names* gives the start of a location, such as ``("doc_types", 8)``, the name a reader knows it by.
    """
    said = []
    for error in exc.errors(include_url=False):
        at, shown = error["loc"], ""
        for start, name in (names or {}).items():
            if at[:len(start)] == start:
                at, shown = at[len(start):], f"{name}: "
        path = "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in at).lstrip(".")
        what = {"missing": "is missing", "extra_forbidden": "is not a key it has"}.get(error["type"])
        if what is None:
            what = f"{error['msg'].removeprefix('Value error, ')[:1].lower()}{error['msg'].removeprefix('Value error, ')[1:]}"
            if isinstance(error["input"], (str, int, float, bool)):
                what += f", not {error['input']!r}"
        said.append(f"{shown}`{path}` {what}" if path else f"{shown}{what}")
    return "; ".join(said)
