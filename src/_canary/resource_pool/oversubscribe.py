# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""``--oversubscribe TYPE=N``: N times the slots of each instance of TYPE in the pool.

It multiplies the slots of whichever pool was built, including an HPC backend's, where
the scheduler may refuse a batch that asks for more slots per node than it has.  The
option and its hook are in :mod:`_canary.resource_pool.hooks`.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .rpool import ResourcePool


def oversubscribe(pool: "ResourcePool", factors: dict[str, int]) -> None:
    """Multiply the slots of each instance of each type in *factors* by its factor."""
    errors: list[str] = []
    for key, count in factors.items():
        rtype = key if key.endswith("s") else f"{key}s"
        if rtype == "nodes":
            errors.append("--oversubscribe cannot be applied to nodes")
        elif not any(rtype in node.resources for node in pool.nodes):
            errors.append(
                f"Cannot define --oversubscribe={key}:{count} since {rtype} "
                "is not a defined resource pool member"
            )
    if errors:
        raise ValueError("; ".join(errors))
    for key, count in factors.items():
        rtype = key if key.endswith("s") else f"{key}s"
        for node in pool.nodes:
            for instance in node.resources.get(rtype, []):
                instance["slots"] *= count
            node._recompute_slots()
    if factors:
        pool.additional_properties["oversubscribe"] = dict(factors)
