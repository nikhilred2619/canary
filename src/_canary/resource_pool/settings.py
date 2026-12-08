# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The ``resource_pool`` configuration section: overrides of the detected resource pool.

``-r TYPE=N``, ``--resource-pool-file``, ``--oversubscribe`` and ``--enable-hyperthreads``
set its keys for one invocation, as ``-c resource_pool:KEY:VALUE`` does; a configuration
file may set them too::

    resource_pool:
      cpus: 8                  # TYPE: N instances of TYPE per node; nodes: N nodes;
      slots_per_gpus: 2        # slots_per_TYPE: N multiplies each TYPE's slots
      file: pool.yaml          # read the pool from this file
      oversubscribe: {cpus: 2} # as slots_per_TYPE
      enable_hyperthreads: true
"""

import dataclasses
from typing import TYPE_CHECKING
from typing import Any

from .. import config

if TYPE_CHECKING:
    from schema import Schema

#: Keys of the section that are not resource counts.
SETTINGS = ("file", "oversubscribe", "enable_hyperthreads")


@dataclasses.dataclass(frozen=True)
class ResourcePoolSettings:
    counts: dict[str, int]
    file: str | None
    oversubscribe: dict[str, int]
    enable_hyperthreads: bool


def schema() -> "Schema":
    from schema import And
    from schema import Optional
    from schema import Schema
    from schema import Use

    from ..config.schemas import boolean

    count = And(int, lambda n: n >= 0)
    return Schema(
        {
            Optional("file"): str,
            Optional("oversubscribe"): {str: count},
            Optional("enable_hyperthreads"): Use(boolean),
            Optional(str): count,
        }
    )


def settings() -> ResourcePoolSettings:
    section: dict[str, Any] = config.get("resource_pool") or {}
    return ResourcePoolSettings(
        counts={k: v for k, v in section.items() if k not in SETTINGS},
        file=section.get("file"),
        oversubscribe=dict(section.get("oversubscribe") or {}),
        enable_hyperthreads=bool(section.get("enable_hyperthreads", False)),
    )


def hyperthreads() -> bool:
    """Whether resource detection counts hyperthreads (logical CPUs)."""
    return settings().enable_hyperthreads


def overrides() -> list[str]:
    """The overrides of the detected pool that are set, by the options that set them."""
    s = settings()
    found: list[str] = []
    if s.counts:
        found.append("-r/--resource-pool modifiers")
    if s.file:
        found.append("--resource-pool-file")
    if s.oversubscribe:
        found.append("--oversubscribe")
    return found
