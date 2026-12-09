# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""A job that asks for nodes gets them whole; one that only needs more than one does not."""

import json
import os

from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir

POOL = """\
resource_pool:
  nodes:
    - id: [n0, n1]
      resources:
        cpus: [{id: "0"}, {id: "1"}, {id: "2"}, {id: "3"}]
        gpus: [{id: "0"}, {id: "1"}]
"""

TEST = """\
import json, os
import canary
{directive}
def test():
    c = canary.get_instance()
    seen = {{"cpus": c.cpus, "gpus": c.gpus, "cpu_ids": c.cpu_ids, "gpu_ids": c.gpu_ids}}
    with open(os.path.join(os.environ["OUT"], c.name + ".json"), "w") as fh:
        json.dump(seen, fh)
if __name__ == "__main__":
    test()
"""


def test_whole_nodes_only_for_a_job_that_asks_for_nodes(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (tmp_path / "pool.yaml").write_text(POOL)
    tests = tmp_path / "tests"
    tests.mkdir()
    # Five CPUs and three GPUs need both nodes, but the test asks for no nodes.
    (tests / "spread.pyt").write_text(
        TEST.format(directive='canary.directives.parameterize("cpus,gpus", [(5, 3)])')
    )
    (tests / "one.pyt").write_text(TEST.format(directive="canary.directives.nodes(1)"))
    (tests / "two.pyt").write_text(TEST.format(directive="canary.directives.nodes(2)"))
    run = CanaryCommand("run")
    run.add_default_args("--resource-pool-file", str(tmp_path / "pool.yaml"))
    with working_dir(str(tmp_path)):
        cp = run("tests", env={**os.environ, "OUT": str(out)})
    assert cp.returncode == 0, cp.stdout + cp.stderr

    seen = {f.stem: json.loads(f.read_text()) for f in out.glob("*.json")}
    spread = seen["spread.cpus=5.gpus=3"]
    assert (spread["cpus"], spread["gpus"]) == (5, 3)
    assert (len(spread["cpu_ids"]), len(spread["gpu_ids"])) == (5, 3)
    one = seen["one"]
    assert (one["cpus"], one["gpus"]) == (4, 2)
    assert (len(one["cpu_ids"]), len(one["gpu_ids"])) == (4, 2)
    two = seen["two"]
    assert (two["cpus"], two["gpus"]) == (8, 4)
    assert (len(two["cpu_ids"]), len(two["gpu_ids"])) == (8, 4)
