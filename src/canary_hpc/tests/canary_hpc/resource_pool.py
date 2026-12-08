# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The resource pool of an HPC backend: one entry for its identical nodes."""

import json

import hpc_connect

import canary_hpc
from _canary.resource_pool import ResourcePool


class FakeBackend:
    name = "fake"
    node_count = 1000

    def resource_types(self):
        return ["cpus", "gpus"]

    def count_per_node(self, rtype):
        return {"cpus": 112, "gpus": 4}.get(rtype, 0)


def test_identical_nodes_are_one_entry(monkeypatch):
    monkeypatch.setattr(hpc_connect, "get_backend", lambda name, **kwargs: FakeBackend())

    data = canary_hpc.fill_hpc_resource_pool("fake")
    assert len(data["nodes"]) == 1
    assert data["nodes"][0]["id"] == [str(i) for i in range(1000)]

    pool = ResourcePool(data)
    assert [node.id for node in pool.nodes] == [str(i) for i in range(1000)]
    assert pool.count("cpus") == 112 * 1000

    # The saved pool, which the session's config.json holds, lists each node's id once.
    state = pool.getstate()
    assert len(state["nodes"]) == 1
    assert len(json.dumps(state)) < 20_000
    assert ResourcePool(state).getstate() == state
