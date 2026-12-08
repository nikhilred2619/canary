# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

"""Public interface for the canary utility package.

Exposes ``cpu_count``, which queries ``psutil`` for the logical (hyperthreaded) or
physical cores.
"""


def cpu_count(logical: bool = False) -> int:
    """Return the number of CPUs available to canary.

    Args:
        logical: If ``True``, count logical (hyperthreaded) CPUs; else physical cores.

    Returns:
        CPU count as reported by ``psutil``.

    Raises:
        RuntimeError: If ``psutil`` cannot determine the CPU count.
    """
    import psutil  # ~17 ms; imported only when counted, not by every ``import canary``

    count = psutil.cpu_count(logical=logical)
    if count is None:
        raise RuntimeError("Unable to determine the number of CPUs")
    return count
