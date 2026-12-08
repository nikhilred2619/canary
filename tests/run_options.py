# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""Run options: ``-- ARGS`` on each job, settings in the session, the summary's ``--durations``."""

import json
import os
from pathlib import Path

from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir

ARGS = """\
import sys
if __name__ == "__main__":
    open("argv.json", "w").write(__import__("json").dumps(sys.argv[1:]))
"""

LINKED = """\
import canary
canary.directives.link("data.txt")
if __name__ == "__main__":
    pass
"""


def _job_dir(root: Path, name: str) -> Path:
    (session,) = (root / ".canary" / "sessions").iterdir()
    return session / name


def test_script_args_reach_each_job_and_its_lock(tmp_path):
    (tmp_path / "args.pyt").write_text(ARGS)
    with working_dir(str(tmp_path)):
        cp = CanaryCommand("run")("-w", ".", "--", "--foo", "bar", check=False)
    assert cp.returncode == 0
    job_dir = _job_dir(tmp_path, "args")
    assert json.loads((job_dir / "argv.json").read_text())[-2:] == ["--foo", "bar"]
    assert json.loads((job_dir / "testcase.lock").read_text())["script_args"] == ["--foo", "bar"]


def test_copy_all_resources_is_a_setting(tmp_path):
    (tmp_path / "linked.pyt").write_text(LINKED)
    (tmp_path / "data.txt").write_text("data")
    with working_dir(str(tmp_path)):
        assert CanaryCommand("run")("-w", ".", check=False).returncode == 0
        assert os.path.islink(_job_dir(tmp_path, "linked") / "data.txt")
        run = CanaryCommand("run")
        run.add_default_args("-c", "copy_all_resources:true")
        assert run("-w", ".", check=False).returncode == 0
    copied = _job_dir(tmp_path, "linked") / "data.txt"
    assert copied.is_file() and not copied.is_symlink()


def test_durations_lists_the_slowest_jobs(tmp_path):
    for name in ("a", "b", "c"):
        (tmp_path / f"{name}.pyt").write_text("if __name__ == '__main__':\n    pass\n")
    with working_dir(str(tmp_path)):
        cp = CanaryCommand("run")("-w", "--durations", "2", ".", capture_output=True, text=True)
    assert cp.returncode == 0, cp.stderr
    (header,) = [line for line in cp.stderr.splitlines() if "Slowest" in line]
    assert "Slowest 2 durations" in header
    listed = cp.stderr.split(header, 1)[1].splitlines()
    assert sum(1 for line in listed[:3] if line.split()[-1:] in (["a"], ["b"], ["c"])) == 2
