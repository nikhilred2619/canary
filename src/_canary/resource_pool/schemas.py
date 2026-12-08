# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

import copy
from typing import Any

from schema import And
from schema import Optional
from schema import Or
from schema import Schema
from schema import Use

# --- Resource pool schemas

resource_instance_schema = {
    "id": Use(str),
    Optional("slots", default=1): Or(int, float),
    Optional("properties"): dict,
}

empty_resource_spec_schema = Schema({})

typed_resource_spec_schema = Schema(
    {
        str: [resource_instance_schema]  # type: ignore
    }
)

resource_spec_schema = Schema(Or(empty_resource_spec_schema, typed_resource_spec_schema))


def _node_id(value: Any) -> str | list[str]:
    """A node's id, or a list of ids standing for one identical node per id."""
    if not isinstance(value, list):
        return str(value)
    if not value:
        raise ValueError("a node's id list must not be empty")
    return [str(id) for id in value]


node_schema = Schema(
    {
        "id": Use(_node_id),
        Optional("additional_properties", default={}): dict,
        "resources": resource_spec_schema,
    }
)


def expand_nodes(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return *nodes* with each entry whose id is a list replaced by one node per id."""
    expanded: list[dict[str, Any]] = []
    for node in nodes:
        if not isinstance(node["id"], list):
            expanded.append(node)
            continue
        for node_id in node["id"]:
            expanded.append({**copy.deepcopy(node), "id": node_id})
    return expanded


def group_nodes(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return *nodes* with each run of consecutive nodes alike but for their ids as one entry.

    The entry's id is the list of the run's ids; :func:`expand_nodes` reverses it.
    """
    grouped: list[dict[str, Any]] = []
    last: dict[str, Any] = {}
    for node in nodes:
        body = {k: v for k, v in node.items() if k != "id"}
        if grouped and body == last:
            ids = grouped[-1]["id"]
            grouped[-1]["id"] = [*(ids if isinstance(ids, list) else [ids]), node["id"]]
        else:
            grouped.append(dict(node))
            last = body
    return grouped


resource_pool_schema = Schema(
    {
        Optional("allow_multinode", default=True): bool,
        Optional("additional_properties", default={}): dict,
        "nodes": And(Schema([node_schema]), Schema(Use(expand_nodes))),
    }
)
