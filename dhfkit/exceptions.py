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
