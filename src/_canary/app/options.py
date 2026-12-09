# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""Structured inputs to app operations.

An app operation takes a dataclass of options.  Each field is declared with
:func:`field`: its default and a description of what it asks for.  The dataclass knows
nothing of the interfaces that build it.  Each command adds the arguments for the
fields it offers, with :func:`description` as their help (:mod:`_canary.cli.options`),
and the API derives its request models from the fields' types (:mod:`_canary.api.options`);
both end with an instance of the dataclass and pass it to the app.
"""

import dataclasses
from typing import Any

from .. import config

_DESCRIPTION = "canary.description"


def field(
    *,
    description: str,
    default: Any = dataclasses.MISSING,
    default_factory: Any = dataclasses.MISSING,
) -> Any:
    """A dataclass field with a *description* of what it asks for."""
    return dataclasses.field(
        default=default, default_factory=default_factory, metadata={_DESCRIPTION: description}
    )


def description(cls: Any, name: str) -> str | None:
    """The description of the field *name* of the dataclass *cls*."""
    for f in dataclasses.fields(cls):
        if f.name == name:
            return f.metadata.get(_DESCRIPTION)
    raise KeyError(f"{cls.__name__} has no field {name!r}")


def install(options: Any) -> None:
    """Make the fields of the dataclass *options*, the running operation's, what
    ``config.getoption`` answers first.

    For a plugin command (``canary hpc run``, ...) whose plugin reads its options with
    ``config.getoption`` where no command line was parsed (the API); canary's own code
    takes its options as arguments.
    """
    config.set_operation({f.name: getattr(options, f.name) for f in dataclasses.fields(options)})


def request_record(options: Any) -> dict[str, Any]:
    """The fields of the dataclass *options* that are set, as plain data."""
    request = dataclasses.asdict(options)
    return {k: v for k, v in request.items() if v not in (None, False, [], {})}
