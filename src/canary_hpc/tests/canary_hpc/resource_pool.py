# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The resource pool of an HPC backend: one entry for its identical nodes."""

import json

import hpc_connect

import canary_hpc
from _canary.resource_pool import ResourcePool
from _canary.testing import CanaryCommand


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


class DescribedBackend(FakeBackend):
    def describe(self):
        return "Name: fake\n"


def test_info_describes_the_backend_and_its_pool(monkeypatch):
    monkeypatch.setattr(hpc_connect, "get_backend", lambda name, **kwargs: DescribedBackend())

    text = canary_hpc.describe_backend("fake")
    assert text.splitlines() == [
        "Name: fake",
        "",
        "Resource pool:",
        "  1000 nodes, each with cpus=112, gpus=4",
    ]


def test_hpc_info_takes_the_backend_as_an_option_or_an_argument(tmp_path):
    hpc = CanaryCommand("hpc")
    for args in (["--backend", "shell"], ["shell"]):
        cp = hpc("info", *args, cwd=tmp_path, capture_output=True, text=True)
        assert cp.returncode == 0, cp.stderr
        assert "Resource pool:\n  1 node, each with cpus=" in cp.stdout


def test_canary_takes_no_hpc_backend_option(tmp_path):
    config = CanaryCommand("config")
    cp = config("show", cwd=tmp_path, capture_output=True, text=True)
    assert cp.returncode == 0, cp.stderr
    config.add_default_args("--hpc-backend=shell")
    cp = config("show", cwd=tmp_path, capture_output=True, text=True)
    assert cp.returncode != 0
    assert "--hpc-backend" in cp.stderr
