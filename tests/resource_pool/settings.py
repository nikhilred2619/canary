# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""The ``resource_pool`` configuration section, from each of the places that set it."""

import json

import pytest

from _canary import config
from _canary.config.argparsing import make_argument_parser
from _canary.resource_pool import settings
from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir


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


@pytest.fixture(autouse=True)
def fresh_config(monkeypatch, tmp_path):
    monkeypatch.delenv("CANARY_TESTING_CPUS", raising=False)
    monkeypatch.chdir(tmp_path)
    with config.override():
        yield


@pytest.mark.parametrize(
    "argv",
    [
        ["-r", "cpus=3", "run", "--oversubscribe", "cpus=2", "."],
        ["-c", "resource_pool:cpus:3", "-c", 'resource_pool:oversubscribe:{"cpus": 2}', "run"],
        ["-f", "pool.yaml", "run", "."],
    ],
    ids=["options", "dash-c", "dash-f"],
)
def test_each_source_sets_the_same_pool(tmp_path, argv):
    (tmp_path / "pool.yaml").write_text(
        "canary:\n  resource_pool:\n    cpus: 3\n    oversubscribe: {cpus: 2}\n"
    )
    _apply(*argv)
    assert settings.settings().counts == {"cpus": 3}
    assert settings.settings().oversubscribe == {"cpus": 2}
    pool = config.resource_manager.get_pool()
    assert pool.count("cpus") == 3
    assert sum(cpu["slots"] for cpu in pool.nodes[0].resources["cpus"]) == 6


def test_an_option_wins_over_dash_c_and_leaves_its_other_keys():
    _apply("-c", "resource_pool:cpus:3", "-c", "resource_pool:gpus:1", "-r", "cpus=5", "run", ".")
    assert settings.settings().counts == {"cpus": 5, "gpus": 1}


def test_options_left_at_their_defaults_set_nothing():
    _apply("run", ".")
    assert config.get("resource_pool") is None
    assert settings.overrides() == []
    assert settings.hyperthreads() is False


def test_settings_name_the_overrides_and_hyperthreads():
    _apply("-r", "gpus=1", "--resource-pool-file", "p.yaml", "--enable-hyperthreads", "run", ".")
    assert settings.overrides() == ["-r/--resource-pool modifiers", "--resource-pool-file"]
    assert settings.hyperthreads() is True


def test_hpc_refuses_overrides_from_a_configuration_file(tmp_path):
    from canary_hpc import _reject_canary_resource_overrides

    (tmp_path / "pool.yaml").write_text("canary:\n  resource_pool:\n    oversubscribe: {cpus: 2}\n")
    _apply("-f", "pool.yaml", "run", ".")
    with pytest.raises(ValueError, match="--oversubscribe"):
        _reject_canary_resource_overrides(config._config, "shell")  # ty: ignore[invalid-argument-type]


def test_a_new_workspace_keeps_dash_c_settings_but_not_resource_pool_overrides(tmp_path):
    (tmp_path / "t.pyt").write_text("")
    with working_dir(str(tmp_path)):
        run = CanaryCommand("run")
        run.add_default_args("-c", "resource_pool:cpus:2", "-c", "run:default_tag:mine")
        cp = run("-w", ".", check=False)
    assert cp.returncode == 0
    stored = json.loads((tmp_path / ".canary" / "config.json").read_text())["canary"]
    assert stored["run"]["default_tag"] == "mine"
    assert "resource_pool" not in stored
