# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""``--oversubscribe TYPE=N``: N times the slots of each instance of TYPE in the pool.

It multiplies the slots of whichever pool was built, including an HPC backend's, where
the scheduler may refuse a batch that asks for more slots per node than it has.
"""

from typing import TYPE_CHECKING

from ..plugins.hookspec import hookimpl

if TYPE_CHECKING:
    from ..config import Config as CanaryConfig
    from ..config.argparsing import Parser
    from .rpool import ResourcePool


def add_oversubscribe_option(parser: "Parser", command: str | tuple[str, ...]) -> None:
    """Add ``--oversubscribe`` to the *command* subparser(s).

    For plugins whose run-like subcommands build their own parser.  Call it from a
    ``canary_addoption`` implementation.
    """
    from .hooks import resource_t
    from .hooks import update_action

    parser.add_argument(
        "--oversubscribe",
        dest="resource_pool_oversubscribe",
        action=update_action,
        type=resource_t,
        metavar="TYPE=N",
        command=command,
        group="resource control",
        help="Apply the multiplier N to the number of slots available "
        "per resource instance of type TYPE",
    )


@hookimpl
def canary_addoption(parser: "Parser") -> None:
    add_oversubscribe_option(parser, command=("run", "config"))


# trylast: the slots of every instance other plugins add (discovered GPUs) are multiplied.
@hookimpl(trylast=True)
def canary_resource_pool_update(config: "CanaryConfig", pool: "ResourcePool") -> None:
    factors: dict[str, int] = config.getoption("resource_pool_oversubscribe") or {}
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
