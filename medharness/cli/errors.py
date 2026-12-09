"""Turn a DHF data fault into a message instead of a traceback.

A hand-edited item with a mistyped field is the likeliest mistake a DHF user makes, and
every command, `verify dhf` included, must report it rather than crash.

A DHF that cannot be read exits 1 with nothing on stdout, which `docs/interface.md`
defines as "the gate never ran".
"""

from __future__ import annotations

import click

from dhfkit.exceptions import DHFDataError, ValidationError


class DHFAwareGroup(click.Group):
    """A Click group that reports DHF data faults as errors."""

    def invoke(self, ctx: click.Context):
        try:
            return super().invoke(ctx)
        except (ValidationError, DHFDataError) as exc:
            raise click.ClickException(f"The DHF could not be read: {exc}") from exc
        except FileNotFoundError as exc:
            # A missing global.yaml is the common case: running outside the
            # project, or a DHF that does not live at ./DHF.
            raise click.ClickException(
                f"The DHF could not be read: {exc}. Run from the project root, "
                f"or pass --dhf PATH before the command."
            ) from exc


