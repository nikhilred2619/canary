# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

import copy
from typing import Any

from ..util.schema import validate

# --- Resource pool schemas

ID: dict[str, Any] = {"type": ["string", "number"]}

RESOURCE_INSTANCE: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": ID,
        "slots": {"type": "number", "default": 1},
        "properties": {"type": "object"},
    },
    "required": ["id"],
    "additionalProperties": False,
}

#: Resources by type: ``{"cpus": [{"id": "0", "slots": 1}, ...], ...}``.
RESOURCE_SPEC: dict[str, Any] = {
    "type": "object",
    "additionalProperties": {"type": "array", "items": RESOURCE_INSTANCE},
}

NODE: dict[str, Any] = {
    "type": "object",
    "properties": {
        # A list of ids stands for one identical node per id.
        "id": {"anyOf": [ID, {"type": "array", "items": ID, "minItems": 1}]},
        "additional_properties": {"type": "object", "default": {}},
        "resources": RESOURCE_SPEC,
    },
    "required": ["id", "resources"],
    "additionalProperties": False,
}

RESOURCE_POOL: dict[str, Any] = {
    "type": "object",
    "properties": {
        "allow_multinode": {"type": "boolean", "default": True},
        "additional_properties": {"type": "object", "default": {}},
        "nodes": {"type": "array", "items": NODE},
    },
    "required": ["nodes"],
    "additionalProperties": False,
}


def normalize_node(node: dict[str, Any]) -> dict[str, Any]:
    """A valid :data:`NODE`, with its ids strings and its defaults filled in."""
    id = node["id"]
    resources = {
        type: [{"slots": 1, **instance, "id": str(instance["id"])} for instance in instances]
        for type, instances in node["resources"].items()
    }
    return {
        **node,
        "id": [str(i) for i in id] if isinstance(id, list) else str(id),
        "additional_properties": node.get("additional_properties", {}),
        "resources": resources,
    }


def validate_resource_pool(pool: Any) -> dict[str, Any]:
    """*pool* if it is a valid :data:`RESOURCE_POOL`, normalized; raises ``SchemaError``.

    Ids are strings, defaults are filled in and a node whose id is a list is one node per
    id (:func:`expand_nodes`).
    """
    validate(pool, RESOURCE_POOL, where="resource_pool")
    return {
        "allow_multinode": pool.get("allow_multinode", True),
        "additional_properties": copy.deepcopy(pool.get("additional_properties", {})),
        "nodes": expand_nodes([normalize_node(copy.deepcopy(n)) for n in pool["nodes"]]),
    }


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
