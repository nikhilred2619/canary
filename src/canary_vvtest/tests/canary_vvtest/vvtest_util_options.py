# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""What ``vvtest_util.OPTIONS`` and ``vvtest_util.is_baseline`` tell a VVT test."""

from _canary.testing import CanaryCommand
from _canary.util.filesystem import working_dir

TEST = """\
#VVT: enable (options="dbg")
import vvtest_util as vvt
assert vvt.OPTIONS == ["dbg"], vvt.OPTIONS
assert vvt.OPTIONS_OFF == [], vvt.OPTIONS_OFF
assert vvt.is_baseline is False
"""


def test_options_are_those_the_test_was_generated_with_on_every_run(tmp_path):
    (tmp_path / "t.vvt").write_text(TEST)
    with working_dir(str(tmp_path)):
        first = CanaryCommand("run")("-o", "dbg", "-w", ".", check=False)
        assert first.returncode == 0, first.stderr
        rerun = CanaryCommand("run")("--only", "all", check=False)  # the default tag: no -o
    assert rerun.returncode == 0, rerun.stderr
