# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT
"""Interrupting a request, and stopping the server, while the server stays responsive."""

import signal
import threading

from _canary.service.fs import server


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
