# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""Request models for the app's options dataclasses.

A request for an operation that takes an options dataclass is validated by the pydantic
model :func:`request_model` derives from the dataclass's fields, and the handler gets the
dataclass (:func:`from_request`).
"""

import dataclasses
import typing
from typing import TYPE_CHECKING
from typing import Any
from typing import TypeVar

from ..app.options import description

if TYPE_CHECKING:
    import pydantic

T = TypeVar("T")

#: Fields a request may not set: a file on the client's side (``paths_file``), the
#: client's terminal (``console_style``), the test scripts' command lines
#: (``script_args``), and removing the workspace (``wipe``).
NOT_IN_REQUESTS = frozenset({"paths_file", "console_style", "script_args", "wipe"})


def request_model(cls: Any, name: str | None = None) -> "type[pydantic.BaseModel]":
    """The pydantic model of a request for the dataclass *cls*: its fields that a request
    may set, no others."""
    import pydantic  # only the API needs it, and it is slow to import

    hints = typing.get_type_hints(cls)
    fields: dict[str, Any] = {}
    for f in dataclasses.fields(cls):
        if f.name in NOT_IN_REQUESTS:
            continue
        info: dict[str, Any] = {"description": description(cls, f.name)}
        if f.default_factory is not dataclasses.MISSING:
            info["default_factory"] = f.default_factory
        elif f.default is not dataclasses.MISSING:
            info["default"] = f.default
        fields[f.name] = (hints[f.name], pydantic.Field(**info))
    return pydantic.create_model(
        name or cls.__name__,
        __config__=pydantic.ConfigDict(extra="forbid"),
        __doc__=cls.__doc__,
        **fields,
    )


def from_request(cls: type[T], request: "pydantic.BaseModel") -> T:
    """The *cls* a validated *request* (of :func:`request_model`'s model) asks for."""
    return cls(**{name: getattr(request, name) for name in type(request).model_fields})
