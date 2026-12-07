# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT
"""Decoding key presses read from the TUI's terminal."""

import os
import queue
import sys
import threading
import time

import pytest

from _canary.tui import app as tui_app
from _canary.tui.app import _read_keys
from _canary.tui.app import _split_keys


@pytest.mark.parametrize(
    "text,keys",
    [
        ("\x1b[A\x1b[B\x1b[C\x1b[D", ["up", "down", "right", "left"]),
        ("\x1bOA\x1bOH\x1bOF", ["up", "home", "end"]),
        ("\x1b[5~\x1b[6~\x1b[3~\x1b[2~", ["pageup", "pagedown", "delete", "insert"]),
        ("\x1b[1~\x1b[4~\x1b[H\x1b[F", ["home", "end", "home", "end"]),
        ("\x1b[1;5A", ["up"]),
        ("\x1b[15~j", ["j"]),
        ("ab\x7fc\b", ["a", "b", "backspace", "c", "backspace"]),
        ("\x1bq", ["escape", "q"]),
    ],
    ids=[
        "arrows",
        "ss3",
        "tilde",
        "home-end",
        "modified-arrow",
        "unknown-function-key",
        "text",
        "escape-then-key",
    ],
)
def test_complete_sequences_become_keys(text, keys):
    assert _split_keys(text) == (keys, "")


@pytest.mark.parametrize("tail", ["\x1b", "\x1b[", "\x1b[5", "\x1bO"])
def test_an_unfinished_sequence_is_kept_for_the_next_read(tail):
    assert _split_keys("j" + tail) == (["j"], tail)


def _start_reader(stop, keys, fd) -> threading.Thread:
    """Start _read_keys on *fd*, returning once it has the terminal in cbreak mode."""
    import termios

    reader = threading.Thread(target=_read_keys, args=(stop, keys, fd), daemon=True)
    reader.start()
    # Setting cbreak mode discards input already queued, so write only after it.
    deadline = time.monotonic() + 5
    while termios.tcgetattr(fd)[3] & termios.ICANON:
        assert time.monotonic() < deadline, "the reader never set cbreak mode"
        time.sleep(0.005)
    return reader


@pytest.mark.skipif(sys.platform == "win32", reason="needs a pty")
def test_keys_written_at_once_on_a_terminal_are_all_read():
    import pty

    master, slave = pty.openpty()
    keys: queue.Queue[str] = queue.Queue()
    stop = threading.Event()
    reader = _start_reader(stop, keys, slave)
    try:
        os.write(master, "\x1b[B\x1b[5~\x1b[3~abc é".encode())
        received = [keys.get(timeout=5) for _ in range(8)]
        os.write(master, b"\x1b")
        received.append(keys.get(timeout=5))
    finally:
        stop.set()
        reader.join(5)
        os.close(master)
        os.close(slave)
    assert received == ["down", "pageup", "delete", "a", "b", "c", " ", "é", "escape"]


@pytest.mark.skipif(sys.platform == "win32", reason="needs a pty")
def test_a_sequence_split_across_reads_is_one_key(monkeypatch):
    import pty

    monkeypatch.setattr(tui_app, "_ESCAPE_WAIT", 2.0)
    master, slave = pty.openpty()
    keys: queue.Queue[str] = queue.Queue()
    stop = threading.Event()
    reader = _start_reader(stop, keys, slave)
    try:
        os.write(master, b"\x1b[")
        time.sleep(0.2)
        os.write(master, b"B")
        assert keys.get(timeout=5) == "down"
    finally:
        stop.set()
        reader.join(5)
        os.close(master)
        os.close(slave)
    assert keys.empty()
