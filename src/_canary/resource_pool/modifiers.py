# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The ``resource_pool`` configuration section and the modifiers it carries.

The section is a resource pool, in the shape :meth:`ResourcePool.fill` reads; when it
defines ``nodes``, that is the pool::

    resource_pool:
      nodes:
        - id: n0
          resources: {cpus: [{id: "0", slots: 1}, {id: "1", slots: 1}]}
      additional_properties:
        modifiers:               # applied once, when the pool is built
          gpus: 2                # TYPE: N instances of TYPE per node; nodes: N nodes
          slots_per_cpus: 2      # slots_per_TYPE: N multiplies each TYPE's slots
          oversubscribe: {cpus: 2}
          enable_hyperthreads: true

``-r TYPE=N``, ``-c resource_pool:TYPE:N``, ``--oversubscribe`` and
``--enable-hyperthreads`` set ``modifiers``; ``--resource-pool-file`` sets the pool.
Building the pool applies the modifiers to whichever pool was built (this one, a
plugin's, or the detected one) and moves them out of the configuration into the
pool's ``applied_modifiers``, so a process given a snapshot of this configuration or
of the pool does not apply them again.
"""

import copy
from typing import TYPE_CHECKING
from typing import Any

from .. import config
from ..config.config import PENDING_MODIFIERS as PENDING

if TYPE_CHECKING:
    from schema import Schema

    from .rpool import ResourcePool

#: Keys of the section that belong to the pool; any other ``-c resource_pool:KEY`` is a modifier.
POOL_KEYS = ("nodes", "allow_multinode", "additional_properties")
KEY = f"resource_pool:additional_properties:{PENDING}"
APPLIED = "applied_modifiers"
#: Modifier keys that are not resource counts.
SETTINGS = ("oversubscribe", "enable_hyperthreads")


def schema() -> "Schema":
    from schema import And
    from schema import Optional
    from schema import Schema
    from schema import Use

    from ..config.schemas import boolean
    from .schemas import node_schema

    count = And(int, lambda n: n >= 0)
    modifiers = {
        Optional("oversubscribe"): {str: count},
        Optional("enable_hyperthreads"): Use(boolean),
        Optional(str): count,
    }
    return Schema(
        And(
            Schema(Use(_normalize, error="resource_pool must be a mapping")),
            Schema(
                {
                    Optional("nodes"): [node_schema],
                    Optional("allow_multinode"): bool,
                    Optional("additional_properties"): {
                        Optional(PENDING): modifiers,
                        Optional(str): object,
                    },
                }
            ),
        )
    )


def _normalize(section: dict[str, Any]) -> dict[str, Any]:
    """Move ``resource_pool:TYPE`` keys, the ``-c resource_pool:TYPE:N`` shorthand for
    ``-r TYPE=N``, to the section's modifiers."""
    section = dict(section)
    shorthand = {k: section.pop(k) for k in list(section) if k not in POOL_KEYS}
    if shorthand:
        props = dict(section.get("additional_properties") or {})
        props[PENDING] = {**(props.get(PENDING) or {}), **shorthand}
        section["additional_properties"] = props
    return section


def pending() -> dict[str, Any]:
    """The modifiers not yet applied to a pool."""
    return dict(config.get(KEY) or {})


def counts(modifiers: dict[str, Any]) -> dict[str, int]:
    return {k: v for k, v in modifiers.items() if k not in SETTINGS}


def hyperthreads() -> bool:
    """Whether resource detection counts hyperthreads (logical CPUs)."""
    return bool(pending().get("enable_hyperthreads", False))


def configured_pool() -> dict[str, Any] | None:
    """The pool the configuration defines, without its pending modifiers, or ``None``."""
    section: dict[str, Any] = config.get("resource_pool") or {}
    if "nodes" not in section:
        return None
    pool = copy.deepcopy(section)
    pool.get("additional_properties", {}).pop(PENDING, None)
    return pool


def take(pool: "ResourcePool") -> dict[str, Any]:
    """Remove the pending modifiers from the configuration and record them on *pool*."""
    modifiers = pending()
    section = config.data.get("resource_pool") or {}
    (section.get("additional_properties") or {}).pop(PENDING, None)
    pool.additional_properties.pop(PENDING, None)
    if modifiers:
        pool.additional_properties[APPLIED] = modifiers
    return modifiers


def overrides() -> list[str]:
    """The overrides of the detected pool that are set, by the options that set them."""
    modifiers = pending()
    found: list[str] = []
    if counts(modifiers):
        found.append("-r/--resource-pool modifiers")
    if configured_pool() is not None:
        found.append("--resource-pool-file or a configured resource_pool")
    if modifiers.get("oversubscribe"):
        found.append("--oversubscribe")
    return found
