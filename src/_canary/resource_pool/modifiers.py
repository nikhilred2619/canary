# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The ``resource_pool`` configuration section, and the ``-r`` options that request a pool.

The section is a resource pool, in the shape :meth:`ResourcePool.fill` reads; when it
defines ``nodes``, that is the pool::

    resource_pool:
      nodes:
        - id: n0
          resources: {cpus: [{id: "0", slots: 1}, {id: "1", slots: 1}]}

``-r``/``--resource-pool`` (``TYPE=N``, ``nodes=N``, ``slots_per_TYPE=N`` or ``file=PATH``)
and ``--enable-hyperthreads`` are options of the resource-pool plugin, not settings: they
request the pool of the invocation that gives them, which the plugin builds in place of
the configured one (:mod:`_canary.resource_pool.hooks`).  ``--oversubscribe`` is
registered there too and multiplies the slots of the pool built
(:mod:`_canary.resource_pool.oversubscribe`).
"""

import copy
from typing import TYPE_CHECKING
from typing import Any

from .. import config

if TYPE_CHECKING:
    from schema import Schema

#: Keys of the ``resource_pool`` section.
POOL_KEYS = ("nodes", "allow_multinode", "additional_properties")


def schema() -> "Schema":
    from schema import And
    from schema import Optional
    from schema import Schema
    from schema import Use

    from .schemas import node_schema

    return Schema(
        And(
            Schema(dict, error="resource_pool must be a mapping"),
            Schema(Use(_reject_requests)),
            Schema(
                {
                    Optional("nodes"): [node_schema],
                    Optional("allow_multinode"): bool,
                    Optional("additional_properties"): dict,
                }
            ),
        )
    )


def _reject_requests(section: dict[str, Any]) -> dict[str, Any]:
    if keys := [k for k in section if k not in POOL_KEYS]:
        names = ", ".join(repr(k) for k in keys)
        raise ValueError(
            f"resource_pool: {names} is not a setting of the pool; request a pool with -r TYPE=N"
        )
    return section


def configured_pool() -> dict[str, Any] | None:
    """The pool the configuration defines, or ``None``."""
    section: dict[str, Any] = config.get("resource_pool") or {}
    if "nodes" not in section:
        return None
    return copy.deepcopy(section)


def hyperthreads() -> bool:
    """Whether ``--enable-hyperthreads`` asks resource detection to count logical CPUs."""
    return bool(config.getoption("resource_pool_enable_hyperthreads"))
