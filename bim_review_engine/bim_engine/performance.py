"""Opt-in, lightweight runtime performance counters.

This module is **inert by default**.  It exists so a synthetic benchmark (and a
future diagnosis) can observe the engine's own transaction boundaries without
adding a profiler, a database table, a log stream or any content to production
state.

Only aggregate numbers are recorded: transaction counts and durations.  Nothing
here stores SQL text, parameters, drawing content, paths, identifiers or
credentials.

Enable it explicitly for one isolated process::

    from bim_engine import performance
    performance.reset()
    performance.enable()
    ...
    counters = performance.snapshot()

One ``threading.Lock`` guards the counters so worker threads can record
concurrently.  When disabled, :func:`record_transaction` is a single boolean
check and returns immediately.
"""

from __future__ import annotations

import threading
from typing import Any

_LOCK = threading.Lock()
_ENABLED = False
_COUNTERS: dict[str, float | int] = {}


def _blank() -> dict[str, float | int]:
    return {
        "transactions": 0,
        "begin_wait_ms_total": 0.0,
        "begin_wait_ms_max": 0.0,
        "hold_ms_total": 0.0,
        "hold_ms_max": 0.0,
        "failed_transactions": 0,
    }


def reset() -> None:
    """Clear every counter (does not change the enabled flag)."""
    global _COUNTERS
    with _LOCK:
        _COUNTERS = _blank()


def enable() -> None:
    """Turn recording on for this process."""
    global _ENABLED, _COUNTERS
    with _LOCK:
        _ENABLED = True
        if not _COUNTERS:
            _COUNTERS = _blank()


def disable() -> None:
    """Turn recording off (counters are retained for a final :func:`snapshot`)."""
    global _ENABLED
    with _LOCK:
        _ENABLED = False


def enabled() -> bool:
    return _ENABLED


def record_transaction(
    *, begin_wait_ms: float, hold_ms: float, failed: bool = False
) -> None:
    """Record one ``Database.transaction`` boundary.

    ``begin_wait_ms`` is the time spent acquiring the SQLite write lock (the
    ``BEGIN IMMEDIATE`` call).  ``hold_ms`` is the time from acquiring the lock
    to commit/rollback.  Both are wall-clock measurements.
    """
    if not _ENABLED:
        return
    with _LOCK:
        _COUNTERS["transactions"] = int(_COUNTERS["transactions"]) + 1
        _COUNTERS["begin_wait_ms_total"] = float(
            _COUNTERS["begin_wait_ms_total"]
        ) + float(begin_wait_ms)
        _COUNTERS["begin_wait_ms_max"] = max(
            float(_COUNTERS["begin_wait_ms_max"]), float(begin_wait_ms)
        )
        _COUNTERS["hold_ms_total"] = float(_COUNTERS["hold_ms_total"]) + float(
            hold_ms
        )
        _COUNTERS["hold_ms_max"] = max(
            float(_COUNTERS["hold_ms_max"]), float(hold_ms)
        )
        if failed:
            _COUNTERS["failed_transactions"] = (
                int(_COUNTERS["failed_transactions"]) + 1
            )


def snapshot() -> dict[str, Any]:
    """A copy of the current counters (safe to call without the profiler)."""
    with _LOCK:
        out: dict[str, Any] = dict(_COUNTERS) or _blank()
        out["enabled"] = bool(_ENABLED)
        return {
            key: (round(value, 3) if isinstance(value, float) else value)
            for key, value in out.items()
        }


__all__ = [
    "enable",
    "disable",
    "enabled",
    "record_transaction",
    "reset",
    "snapshot",
]
