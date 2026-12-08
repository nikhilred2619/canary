# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""A session's configuration file: what the session's processes load."""

import json
import os

from _canary import config
from _canary.config.config import read_snapshot_file
from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir

JOB = """\
import json
import os
from pathlib import Path

if __name__ == "__main__":
    file = Path(os.environ["CANARYCFGFILE"])
    assert "CANARYCFG64" not in os.environ, "the configuration is passed by file"
    assert file.name == "config.json" and file.parent.parent.name == "sessions", file
    assert json.loads(file.read_text())["data"]["run"]["default_tag"] == "mine"
"""


def test_a_job_loads_its_session_configuration_file(tmp_path):
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "env.pyt").write_text(JOB)
    with working_dir(str(tmp_path)):
        run = CanaryCommand("run")
        run.add_default_args("-c", "run:default_tag:mine")
        cp = run("-w", "t", check=False, capture_output=True, text=True)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    (session,) = (tmp_path / ".canary" / "sessions").iterdir()
    assert json.loads((session / "session.lock").read_text())["config"] == "config.json"
    assert (session / "config.json").exists()


def test_a_layer_is_its_base_with_its_data_merged_over(tmp_path, monkeypatch):
    monkeypatch.setenv("CANARY_TESTING_CPUS", "2")
    base = tmp_path / "session" / "config.json"
    base.parent.mkdir()
    with config.override():
        config.set("run:default_tag", "base")
        config.save(base)
    pool = {"nodes": [{"id": "b0", "resources": {"cpus": [{"id": "0", "slots": 1}]}}]}
    layer = tmp_path / "session" / "batches" / "1" / "config.json"
    layer.parent.mkdir(parents=True)
    rel = os.path.relpath(base, layer.parent)
    layer.write_text(json.dumps({"layer_of": rel, "data": {"resource_pool": pool}}))

    snapshot = read_snapshot_file(layer)
    assert snapshot["data"]["run"]["default_tag"] == "base"
    assert snapshot["data"]["resource_pool"]["nodes"][0]["id"] == "b0"
    assert "resource_manager" not in snapshot  # the pool is built from the layer's
    with config.override():
        config._config._apply_snapshot(snapshot)  # ty: ignore[unresolved-attribute]
        assert config.resource_manager.get_pool().node_ids() == ["b0"]
