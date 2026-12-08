# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""``builtin.history``: the ``history`` configuration section and ``--history-mode``.

``history:mode`` says whether runs read and write the job history (``none``, ``r``,
``w`` or ``rw``, the default).  It comes from a configuration file, ``-c history:mode:M``,
the ``CANARY_HISTORY_MODE`` (or ``CANARY_DISABLE_HISTORY``) environment variable, or
``--history-mode`` for one run; :meth:`.store.HistoryMode.get` reads it.
"""

from typing import TYPE_CHECKING

from ..plugins.hookspec import hookimpl
from .store import MODES

if TYPE_CHECKING:
    from ..config.argparsing import Parser
    from ..config.config import Config


@hookimpl
def canary_addconfig(config: "Config") -> None:
    from schema import And
    from schema import Optional
    from schema import Schema

    mode = And(str, lambda m: m in MODES, error=f"history:mode must be one of {', '.join(MODES)}")
    config.add_section("history", Schema({Optional("mode"): mode}))


@hookimpl
def canary_addoption(parser: "Parser") -> None:
    parser.add_argument(
        "--history-mode",
        choices=MODES,
        command="run",
        config="history:mode",
        help="Job history mode. none=no access, r=read only, w=write only, rw=read/write "
        "[default: rw]",
    )
