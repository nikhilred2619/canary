# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The ``resource_pool`` configuration section: a pool, and the modifiers applied to it."""

import json

import pytest

from _canary import config
from _canary.config.argparsing import make_argument_parser
from _canary.config.config import merge_config
from _canary.resource_pool import modifiers
from _canary.resource_pool.rpool import ResourcePool
from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir

POOL = """\
canary:
  resource_pool:
    allow_multinode: false
    nodes:
      - id: n0
        resources:
          cpus: [{id: "0"}, {id: "1"}]
          gpus: [{id: "0"}]
"""


def _parse(*argv: str):
    parser = make_argument_parser()
    config.pluginmanager.hook.canary_addcommand(parser=parser)
    config.pluginmanager.hook.canary_addoption(parser=parser)
    return parser, parser.parse_args(list(argv))


def _apply(*argv: str) -> None:
    """Apply *argv*'s main options and option settings, as ``canary`` does."""
    parser, args = _parse(*argv)
    config.set_main_options(args)
    for key, value in parser.config_settings(args):
        config.set(key, value)
    config.resource_manager.clear()


def _slots(pool: ResourcePool, rtype: str) -> list[int]:
    return [r["slots"] for r in pool.nodes[0].resources[rtype]]


@pytest.fixture(autouse=True)
def fresh_config(monkeypatch, tmp_path):
    monkeypatch.setenv("CANARY_TESTING_CPUS", "2")
    monkeypatch.chdir(tmp_path)
    with config.override():
        yield


@pytest.mark.parametrize(
    "argv",
    [
        ["-r", "cpus=3", "run", "--oversubscribe", "cpus=2", "."],
        ["-c", "resource_pool:cpus:3", "-c", 'resource_pool:oversubscribe:{"cpus": 2}', "run"],
        ["-f", "mods.yaml", "run", "."],
    ],
    ids=["options", "dash-c", "dash-f"],
)
def test_each_source_sets_the_same_modifiers(tmp_path, argv):
    (tmp_path / "mods.yaml").write_text(
        "canary:\n  resource_pool:\n    additional_properties:\n"
        "      modifiers: {cpus: 3, oversubscribe: {cpus: 2}}\n"
    )
    _apply(*argv)
    assert modifiers.pending() == {"cpus": 3, "oversubscribe": {"cpus": 2}}
    pool = config.resource_manager.get_pool()
    assert _slots(pool, "cpus") == [2, 2, 2]


def test_an_option_wins_over_dash_c_and_leaves_its_other_keys():
    _apply("-c", "resource_pool:cpus:3", "-c", "resource_pool:gpus:1", "-r", "cpus=5", "run", ".")
    assert modifiers.counts(modifiers.pending()) == {"cpus": 5, "gpus": 1}


def test_options_left_at_their_defaults_set_nothing():
    _apply("run", ".")
    assert config.get("resource_pool") is None
    assert modifiers.overrides() == []
    assert modifiers.hyperthreads() is False


def test_a_configured_pool_is_the_pool_and_the_modifiers_adjust_it(tmp_path):
    (tmp_path / "pool.yaml").write_text(POOL)
    _apply("-f", "pool.yaml", "run", "--oversubscribe", "gpus=4", ".")
    pool = config.resource_manager.get_pool()
    assert pool.node_ids() == ["n0"]
    assert (_slots(pool, "cpus"), _slots(pool, "gpus")) == ([1, 1], [4])
    assert pool.allow_multinode is False


def test_resource_pool_file_sets_the_pool_and_replaces_a_configured_one(tmp_path):
    (tmp_path / "pool.yaml").write_text(POOL)
    (tmp_path / "other.yaml").write_text(
        "resource_pool:\n  nodes:\n    - id: m0\n      resources: {cpus: [{id: '0'}]}\n"
    )
    _apply("-f", "pool.yaml", "--resource-pool-file", "other.yaml", "run", ".")
    pool = config.resource_manager.get_pool()
    assert pool.node_ids() == ["m0"]
    assert pool.get_property("resource_pool_file") == str(tmp_path / "other.yaml")


def test_an_unreadable_resource_pool_file_is_a_usage_error(tmp_path):
    (tmp_path / "bad.yaml").write_text("nodes: 3\n")
    with pytest.raises(SystemExit):
        _parse("--resource-pool-file", "bad.yaml", "run", ".")


def test_a_higher_source_pool_replaces_the_lower_and_keeps_its_modifiers():
    lower = {
        "resource_pool": {
            "nodes": [{"id": "a", "resources": {}}],
            "additional_properties": {"source": "lower", "modifiers": {"cpus": 2}},
        }
    }
    upper = {"resource_pool": {"nodes": [{"id": "b", "resources": {}}]}}
    merged = merge_config(lower, upper)
    assert merged["resource_pool"] == {
        "nodes": [{"id": "b", "resources": {}}],
        "additional_properties": {"modifiers": {"cpus": 2}},
    }


def test_building_the_pool_moves_the_modifiers_to_applied_modifiers():
    _apply("-r", "cpus=3", "run", "--oversubscribe", "cpus=2", ".")
    pool = config.resource_manager.get_pool()
    assert modifiers.pending() == {}
    assert pool.get_property("applied_modifiers") == {"cpus": 3, "oversubscribe": {"cpus": 2}}
    assert "modifiers" not in pool.additional_properties


def test_a_process_given_the_snapshot_does_not_apply_the_modifiers_again():
    _apply("run", "--oversubscribe", "cpus=2", ".")
    assert _slots(config.resource_manager.get_pool(), "cpus") == [2, 2]
    snapshot = config.snapshot()
    with config.override():
        config._config._apply_snapshot(snapshot)  # ty: ignore[unresolved-attribute]
        _apply("run", ".")  # a child: its own command line; the pool is detected again
        assert _slots(config.resource_manager.get_pool(), "cpus") == [1, 1]


def test_a_saved_pool_keeps_allow_multinode():
    pool = ResourcePool({"nodes": [{"id": "a", "resources": {}}]}, allow_multinode=False)
    assert ResourcePool(pool.getstate()).allow_multinode is False


def test_hpc_refuses_a_configured_pool_or_modifiers(tmp_path):
    from canary_hpc import _reject_canary_resource_overrides

    (tmp_path / "pool.yaml").write_text(POOL)
    _apply("-f", "pool.yaml", "run", "--oversubscribe", "cpus=2", ".")
    with pytest.raises(ValueError, match="--oversubscribe") as e:
        _reject_canary_resource_overrides(config._config, "shell")  # ty: ignore[invalid-argument-type]
    assert "configured resource_pool" in str(e.value)


def test_a_new_workspace_keeps_dash_c_settings_but_not_resource_pool_modifiers(tmp_path):
    (tmp_path / "t.pyt").write_text("")
    with working_dir(str(tmp_path)):
        run = CanaryCommand("run")
        run.add_default_args("-c", "resource_pool:cpus:2", "-c", "run:default_tag:mine")
        cp = run("-w", ".", check=False)
    assert cp.returncode == 0
    stored = json.loads((tmp_path / ".canary" / "config.json").read_text())["canary"]
    assert stored["run"]["default_tag"] == "mine"
    assert "resource_pool" not in stored
