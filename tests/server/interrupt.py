# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT
"""Interrupting a request, and stopping the server, while the server stays responsive."""

import os
import signal
import threading
import time

from _canary.service.fs import server
from _canary.service.fs.testing import cancel
from _canary.service.fs.testing import drop
from _canary.service.fs.testing import request_dir
from _canary.service.fs.testing import run
from _canary.service.fs.testing import status
from _canary.service.fs.testing import wait_for
from _canary.service.fs.testing import wait_result

STUBBORN = """\
import os, signal, sys, time
if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    with open({ready!r}, "w") as fh:
        fh.write(str(os.getpid()))
    time.sleep(60)
"""


def _start_stubborn(root, request_id) -> int:
    """Run a test that ignores SIGINT and SIGTERM; return its pid once it ignores them."""
    ready = root.parent / f"{request_id}.ready"
    (root.parent / "stubborn").mkdir(exist_ok=True)
    (root.parent / "stubborn" / "stubborn.pyt").write_text(STUBBORN.format(ready=str(ready)))
    drop(root, request_id, run(["stubborn"]))
    return int(wait_for(lambda: ready.exists() and ready.read_text(), 60))


def _exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_the_server_keeps_beating_while_a_cancelled_request_resists(root, serving, monkeypatch):
    monkeypatch.setattr(server, "INTERRUPT_GRACE", 2.0)
    monkeypatch.setattr(server, "STALE_AFTER", 1.0)
    pid = _start_stubborn(root, "stubborn")
    cancel(root, "stubborn")
    wait_for(lambda: (request_dir(root, "stubborn") / "cancel").exists(), 10)
    drop(root, "read", {"path": "/canary/status"})
    alive = []
    while status(root, "stubborn").get("state") == "running":
        alive.append(server.live_server(root) is not None)
        time.sleep(0.1)
    result = wait_result(root, "stubborn")
    assert result["state"] == "cancelled"
    assert result["finished"] - result["started"] >= 2.0  # it outlasted SIGINT
    assert all(alive)
    wait_for(lambda: not _exists(pid), 10)  # reaped once killed
    assert wait_result(root, "read")["finished"] < result["finished"]


def test_the_server_keeps_beating_while_it_stops_a_resisting_request(root, serving, monkeypatch):
    monkeypatch.setattr(server, "INTERRUPT_GRACE", 2.0)
    monkeypatch.setattr(server, "STALE_AFTER", 1.0)
    pid = _start_stubborn(root, "stubborn")
    stopper = threading.Thread(target=serving.stop)
    stopper.start()
    alive = []
    while stopper.is_alive():
        alive.append(server.live_server(root) is not None)
        time.sleep(0.1)
    result = wait_result(root, "stubborn")
    assert (result["state"], result["error"]) == ("failed", "server stopped")
    assert all(alive[:-3])  # the last checks may follow the server's exit
    wait_for(lambda: not _exists(pid), 10)  # reaped once killed


def test_the_signal_handler_takes_no_lock(root):
    """A signal landing while the main thread holds the stop event's lock must not block."""
    srv = server.Server(root)
    previous = srv._install_signal_handlers()
    try:
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        with srv._stop._cond:  # ty: ignore[unresolved-attribute]
            thread = threading.Thread(target=handler, args=(signal.SIGTERM, None), daemon=True)
            thread.start()
            thread.join(2)
            blocked = thread.is_alive()
    finally:
        srv._restore_signal_handlers(previous)
    assert not blocked
    assert srv.stopping()
