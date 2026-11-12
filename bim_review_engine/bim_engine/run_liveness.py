"""Durable run-worker liveness and stale-run reconciliation.

A long analysis step (normally the ``extract`` step) runs as its own child
process. If that process is killed -- operator Stop, an application crash, Task
Manager, power loss -- the SQLite run row is left in ``running``. The UI must not
keep presenting that as an active analysis, but it also must never mark a
genuinely live worker as interrupted.

This module adds one small, bounded liveness artefact next to the engine data
directory: a JSON lease written by the worker process and refreshed by a daemon
heartbeat thread. The lease is *liveness metadata only*: it carries no
engineering result and no review state. Reconciliation changes only
``runs.status`` and appends one ``run_reconciled`` event; it never deletes or
rewrites pages, evidence, comparisons, findings or human review.

The process-liveness probe reuses the conservative Windows-safe approach from
:mod:`bim_engine.ocr_integration`: ``os.kill(pid, 0)`` is forbidden on Windows
because it can terminate the process.
"""

from __future__ import annotations

import json
import os
import platform
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .constants import (
    RUN_COMPLETED,
    RUN_FAILED,
    RUN_INTERRUPTED,
    RUN_PARTIAL,
    RUN_RUNNING,
    RUN_STOPPED,
)

RUN_LEASE_DIR_NAME = "run_leases"
RUN_LEASE_VERSION = "1.0.0"
RUN_LEASE_KIND = "run_worker_lease"

LEASE_STATE_RUNNING = "running"
LEASE_STATE_COMPLETED = "completed"
LEASE_STATE_FAILED = "failed"

# A live worker refreshes the lease every few seconds. The stale threshold is
# deliberately far above the heartbeat interval so a short scheduling pause is
# never mistaken for a dead worker.
DEFAULT_HEARTBEAT_SECONDS = 5.0
DEFAULT_STALE_AFTER_SECONDS = 90.0

# Reconciliation outcomes accepted by the shell. ``probe`` is the startup /
# project-open check; the others describe how the shell job ended.
RECONCILE_OUTCOMES = ("probe", "completed", "stopped", "interrupted", "failed")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _host() -> str:
    # ``platform.node()`` is the OS hostname. It replaces ``socket.gethostname``
    # so this deterministic module never imports a network transport (the
    # package audit forbids ``socket`` outside the provider adapters). It is
    # liveness metadata only and never a network call.
    try:
        return platform.node() or "unknown"
    except OSError:  # pragma: no cover - defensive
        return "unknown"


def lease_dir(data_dir: str | Path) -> Path:
    return Path(data_dir) / RUN_LEASE_DIR_NAME


def lease_path(data_dir: str | Path, run_id: str) -> Path:
    # The run id is app-generated; still refuse a path separator so a malformed
    # id can never escape the lease directory.
    safe = "".join(ch for ch in str(run_id) if ch.isalnum() or ch in "-_.")
    if not safe or safe != str(run_id):
        raise ValueError("invalid run id for a worker lease")
    return lease_dir(data_dir) / f"{safe}.json"


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    data = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    try:
        temporary.write_text(data, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        try:
            if temporary.exists():
                temporary.unlink()
        except OSError:
            pass


def read_lease(data_dir: str | Path, run_id: str) -> dict[str, Any] | None:
    """Read and validate one lease. An unreadable/invalid lease is ``None``."""

    try:
        path = lease_path(data_dir, run_id)
    except ValueError:
        return None
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    if not isinstance(value, dict):
        return None
    if value.get("kind") != RUN_LEASE_KIND:
        return None
    if str(value.get("version")) != RUN_LEASE_VERSION:
        return None
    if str(value.get("run_id")) != str(run_id):
        return None
    return value


def pid_alive(pid: int) -> bool:
    """Conservative process-liveness probe (Windows-safe)."""

    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            import ctypes

            process_query_limited_information = 0x1000
            still_active = 259
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(
                process_query_limited_information, False, int(pid)
            )
            if not handle:
                error = 0
                try:
                    error = int(ctypes.GetLastError())
                except Exception:
                    error = 0
                # ERROR_INVALID_PARAMETER means "no such process". Any other
                # failure (for example access denied) is preserved as alive.
                return error != 87
            try:
                exit_code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return True
                return int(exit_code.value) == still_active
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True


def _parse_time(value: Any) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def lease_liveness(
    lease: dict[str, Any] | None,
    *,
    now: datetime | None = None,
    stale_after: float = DEFAULT_STALE_AFTER_SECONDS,
    alive: Callable[[int], bool] | None = None,
    host: str | None = None,
) -> dict[str, Any]:
    """Classify a lease without mutating anything.

    Returns ``state`` in ``missing``/``live``/``stale``/``step_completed``/
    ``step_failed``/``unverifiable_foreign_host``/``unverifiable_time``.
    Only ``live`` is proof of an active worker; everything else is either safe
    to reconcile or deliberately left alone.
    """

    if lease is None:
        return {"state": "missing", "live": False, "reason": "no_worker_lease"}
    state = str(lease.get("state") or "")
    current_host = host or _host()
    lease_host = str(lease.get("host") or "")
    if lease_host and lease_host != current_host:
        return {
            "state": "unverifiable_foreign_host",
            "live": False,
            "reason": "worker lease belongs to another host",
            "pid": lease.get("pid"),
        }
    try:
        pid = int(lease.get("pid") or 0)
    except (TypeError, ValueError):
        pid = 0
    alive_fn = alive or pid_alive
    if state == LEASE_STATE_RUNNING:
        if pid <= 0 or not alive_fn(pid):
            return {
                "state": "stale",
                "live": False,
                "reason": "worker process is no longer running",
                "pid": pid,
            }
        heartbeat = _parse_time(lease.get("heartbeat_at"))
        moment = now or datetime.now(timezone.utc)
        if heartbeat is None:
            return {
                "state": "unverifiable_time",
                "live": True,
                "reason": "worker is alive but the lease heartbeat is unreadable",
                "pid": pid,
            }
        age = max(0.0, (moment - heartbeat).total_seconds())
        if age > max(0.0, float(stale_after)):
            return {
                "state": "stale",
                "live": False,
                "reason": "worker heartbeat is stale",
                "pid": pid,
                "heartbeat_age_s": round(age, 3),
            }
        return {
            "state": "live",
            "live": True,
            "reason": "worker is alive and its heartbeat is current",
            "pid": pid,
            "heartbeat_age_s": round(age, 3),
        }
    if state == LEASE_STATE_COMPLETED:
        return {"state": "step_completed", "live": False, "reason": "worker exited"}
    if state == LEASE_STATE_FAILED:
        return {"state": "step_failed", "live": False, "reason": "worker reported failure"}
    return {
        "state": "unverifiable_state",
        "live": False,
        "reason": f"unknown worker lease state {state!r}",
    }


class RunLease:
    """Own one worker lease for the lifetime of a pipeline step."""

    def __init__(
        self,
        data_dir: str | Path,
        run_id: str,
        *,
        step: str,
        heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.run_id = str(run_id)
        self.step = str(step)
        self.pid = os.getpid()
        self.host = _host()
        self.started_at = utcnow()
        self.heartbeat_seconds = max(1.0, float(heartbeat_seconds))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._finished = False
        self.path = lease_path(self.data_dir, self.run_id)

    def _payload(self, state: str, *, heartbeat_at: str | None = None, error: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "kind": RUN_LEASE_KIND,
            "version": RUN_LEASE_VERSION,
            "run_id": self.run_id,
            "step": self.step,
            "pid": self.pid,
            "host": self.host,
            "state": state,
            "started_at": self.started_at,
            "heartbeat_at": heartbeat_at or utcnow(),
        }
        if error:
            payload["error"] = str(error)[:500]
        return payload

    def __enter__(self) -> "RunLease":
        _atomic_write(self.path, self._payload(LEASE_STATE_RUNNING))
        self._thread = threading.Thread(
            target=self._heartbeat, name=f"run-lease-{self.run_id}", daemon=True
        )
        self._thread.start()
        return self

    def _heartbeat(self) -> None:
        while not self._stop.wait(self.heartbeat_seconds):
            if self._finished:
                return
            try:
                _atomic_write(self.path, self._payload(LEASE_STATE_RUNNING))
            except OSError:
                # A lease write failure must not abort analysis work. The
                # conservative reconciliation path treats an old heartbeat as
                # stale only after the full threshold, and an active shell job
                # is never reconciled in the first place.
                continue

    def finish(self, state: str, error: str | None = None) -> None:
        if self._finished:
            return
        self._finished = True
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        try:
            _atomic_write(
                self.path,
                self._payload(state, error=error),
            )
        except OSError:
            pass

    def __exit__(self, exc_type, exc, traceback) -> None:
        if exc_type is None:
            self.finish(LEASE_STATE_COMPLETED)
        else:
            self.finish(LEASE_STATE_FAILED, error=f"{exc_type.__name__}: {exc}")


def _unknown_run_error(run_id: str) -> Exception:
    from .controller import RunNotFoundError

    return RunNotFoundError(run_id)


def reconcile_run_status(
    db: Any,
    run_id: str,
    *,
    data_dir: str | Path,
    outcome: str = "probe",
    stale_after: float = DEFAULT_STALE_AFTER_SECONDS,
    now: datetime | None = None,
    alive: Callable[[int], bool] | None = None,
    host: str | None = None,
    lease: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Reconcile a stale ``running`` run to a truthful non-active status.

    The caller is responsible for the process-level ownership check (the desktop
    shell refuses recovery while its own job for the project is active). The
    engine adds the durable lease check so a live worker in any process is never
    marked interrupted.

    ``outcome`` describes how the shell job ended:

    * ``probe`` -- app restart / project open; only an abandoned run is changed;
    * ``completed`` -- the job ran all its steps; unresolved pages mean partial;
    * ``stopped`` -- the operator stopped the job;
    * ``interrupted``/``failed`` -- the worker/app terminated unexpectedly.

    Returns a small machine-readable result. No finding, comparison, page,
    evidence or human-review row is modified.
    """

    normalized = str(outcome or "probe").strip().lower()
    if normalized not in RECONCILE_OUTCOMES:
        raise ValueError(f"unsupported reconciliation outcome {outcome!r}")
    run = db.get_run(run_id)
    if run is None:
        raise _unknown_run_error(run_id)
    status = str(run["status"] or "")
    if status != RUN_RUNNING:
        return {
            "run_id": run_id,
            "outcome": normalized,
            "status": status,
            "changed": False,
            "reason": "run is not in the running state",
        }

    if lease is None:
        lease = read_lease(data_dir, run_id)
    liveness = lease_liveness(lease, now=now, stale_after=stale_after, alive=alive, host=host)
    if liveness.get("live"):
        return {
            "run_id": run_id,
            "outcome": normalized,
            "status": status,
            "changed": False,
            "reason": "an active worker owns this run",
            "liveness": liveness,
        }
    if liveness.get("state") == "unverifiable_foreign_host":
        return {
            "run_id": run_id,
            "outcome": normalized,
            "status": status,
            "changed": False,
            "reason": liveness.get("reason"),
            "liveness": liveness,
        }

    if normalized == "completed":
        target = RUN_PARTIAL
        reason = "job completed but unresolved extraction work remains"
    elif normalized == "stopped":
        target = RUN_STOPPED
        reason = "operator stopped the job before the run finished"
    elif normalized in ("interrupted", "failed"):
        target = RUN_INTERRUPTED
        reason = "worker or application terminated before the run finished"
    else:  # probe
        if liveness.get("state") in ("missing", "unverifiable_time", "unverifiable_state"):
            # A missing lease is a legacy/crashed worker. The shell has already
            # established that no job is active in this process, but there is no
            # durable heartbeat to prove it, so require an observable age gap
            # before changing the status. This is the conservative legacy path;
            # new runs always carry a lease.
            started = _parse_time(run["started_at"]) or _parse_time(run["created_at"])
            moment = now or datetime.now(timezone.utc)
            if started is not None:
                age = max(0.0, (moment - started).total_seconds())
                if age <= max(DEFAULT_STALE_AFTER_SECONDS, float(stale_after)):
                    return {
                        "run_id": run_id,
                        "outcome": normalized,
                        "status": status,
                        "changed": False,
                        "reason": "no lease; the run is too recent to auto-reconcile",
                        "liveness": liveness,
                    }
        target = RUN_INTERRUPTED
        reason = liveness.get("reason") or "the run has no active worker"

    db.update_run(run_id, status=target, completed_at=None)
    detail = json.dumps(
        {
            "from": status,
            "to": target,
            "outcome": normalized,
            "reason": reason,
            "liveness": {
                "state": liveness.get("state"),
                "reason": liveness.get("reason"),
                "pid": liveness.get("pid"),
                "heartbeat_age_s": liveness.get("heartbeat_age_s"),
            },
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    db.add_event(run_id, "run_reconciled", detail)
    return {
        "run_id": run_id,
        "outcome": normalized,
        "from_status": status,
        "status": target,
        "changed": True,
        "reason": reason,
        "liveness": liveness,
    }


__all__ = [
    "DEFAULT_HEARTBEAT_SECONDS",
    "DEFAULT_STALE_AFTER_SECONDS",
    "LEASE_STATE_COMPLETED",
    "LEASE_STATE_FAILED",
    "LEASE_STATE_RUNNING",
    "RECONCILE_OUTCOMES",
    "RUN_LEASE_DIR_NAME",
    "RUN_LEASE_KIND",
    "RUN_LEASE_VERSION",
    "RunLease",
    "lease_dir",
    "lease_liveness",
    "lease_path",
    "pid_alive",
    "read_lease",
    "reconcile_run_status",
]
