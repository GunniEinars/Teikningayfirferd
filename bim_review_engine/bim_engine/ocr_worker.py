"""Hard-bounded isolated OCR inference worker (CONSTRUCTION REVIEW-29).

The Stage 3 OCR adapter (``ocr_engine``) runs RapidOCR/ONNX Runtime in the
review process.  ONNX Runtime inference is a native call: a page/region budget
can only be checked *between* inference calls, so a single pathological region
could otherwise hold the whole review (and the bridge process) indefinitely.

This module is the narrow containment boundary:

* one persistent child process owns the OCR engine and its ONNX sessions;
* every inference is a small request/response over the child's stdin/stdout;
* the parent enforces a hard per-inference wall-clock deadline;
* on expiry the parent calls ``TerminateProcess`` (Python ``Popen.kill``),
  reaps the child and reports an explicit timeout -- the terminated inference is
  never accepted as a result;
* the next region may start a fresh child, so one bad region does not prevent a
  later region from being inspected;
* start/timeout counts are bounded per page and per run, so a permanently
  broken inference cannot cause an unlimited restart loop;
* the child has no database handle, no provider credential and no network
  transport. It returns raw OCR evidence only.

The child is deliberately a plain ``subprocess`` rather than a thread: a Python
thread timeout or a timed-out ``Future.result`` cannot stop a native call.  The
child additionally watches the parent process handle and exits if the parent
dies, so a killed bridge cannot leave an orphaned inference process behind.

On a frozen (PyInstaller) engine the same executable is re-entered through the
bridge's private ``--ocr-inference-worker`` command, so no new packaged
interpreter or model copy is required.
"""

from __future__ import annotations

import argparse
import ctypes
import importlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Mapping

from .ocr_engine import (
    OCR_STATUS_COMPLETED,
    OCR_STATUS_EMPTY,
    OcrEngine,
    OcrEngineConfig,
    OcrEngineError,
    OcrErrorCode,
    OcrImage,
    OcrModelManifest,
    OcrRequest,
    OcrResult,
)
from .redaction import is_secret_name

OCR_INFERENCE_WORKER_VERSION = "1.1.0"
OCR_INFERENCE_PROTOCOL_VERSION = "1.1.0"
OCR_INFERENCE_PROTOCOL_PREFIX = "@BIM-OCR-INFERENCE-WORKER@"

# Dedicated child exit codes (diagnostics, never a result).
WORKER_EXIT_PARENT_GONE = 70
WORKER_EXIT_DEADLINE = 75
WORKER_EXIT_PROTOCOL = 76

_DEFAULT_TIMEOUT_S = 90.0
_DEFAULT_STARTUP_TIMEOUT_S = 120.0
_DEFAULT_MAX_TIMEOUTS_PER_PAGE = 2
_DEFAULT_MAX_TIMEOUTS_PER_RUN = 4
_DEADLINE_GRACE_S = 15.0


# ---------------------------------------------------------------------------
# Parent-side exception helpers
# ---------------------------------------------------------------------------


class _WorkerTimeout(RuntimeError):
    """The inference deadline expired and the child was terminated."""

    def __init__(self, pid: int | None, timeout_s: float, exitcode: int | None) -> None:
        self.pid = pid
        self.timeout_s = float(timeout_s)
        self.exitcode = exitcode
        super().__init__("OCR inference worker deadline expired")


class _WorkerUnavailable(RuntimeError):
    """The child could not be started or has been disabled."""


def _worker_error(
    code: OcrErrorCode,
    message: str,
    *,
    detail: Mapping[str, Any] | None = None,
) -> OcrEngineError:
    return OcrEngineError(code, message, detail=detail)


def _pid_alive(pid: int) -> bool:
    """Conservative Windows process-liveness probe (no ``socket`` import)."""

    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        kernel32 = _kernel32()
        if kernel32 is None:
            return True
        handle = _open_process(pid, _PROCESS_QUERY_LIMITED_INFORMATION)
        if not handle:
            # Treat only a provably invalid PID as dead. Access-denied and
            # other failures are preserved conservatively.
            try:
                return int(ctypes.get_last_error()) != 87
            except Exception:
                return True
        try:
            exit_code = ctypes.c_uint32()
            if not kernel32.GetExitCodeProcess(
                ctypes.c_void_p(handle), ctypes.byref(exit_code)
            ):
                return True
            return int(exit_code.value) == _STILL_ACTIVE
        finally:
            _close_handle(handle)
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True


# ---------------------------------------------------------------------------
# Parent-side worker process
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Win32 containment primitives
# ---------------------------------------------------------------------------

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_PROCESS_SET_QUOTA = 0x0100
_PROCESS_TERMINATE = 0x0001
_SYNCHRONIZE = 0x00100000
_THREAD_SUSPEND_RESUME = 0x0002
_THREAD_QUERY_LIMITED_INFORMATION = 0x0800
_RESUME_THREAD_FAILED = 0xFFFFFFFF
_CREATE_SUSPENDED = 0x00000004
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
_TH32CS_SNAPTHREAD = 0x00000004
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_STILL_ACTIVE = 259
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

_KERNEL32: Any = None


class _FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", ctypes.c_uint32),
        ("dwHighDateTime", ctypes.c_uint32),
    ]


class _THREADENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", ctypes.c_uint32),
        ("cntUsage", ctypes.c_uint32),
        ("th32ThreadID", ctypes.c_uint32),
        ("th32OwnerProcessID", ctypes.c_uint32),
        ("tpBasePri", ctypes.c_int32),
        ("tpDeltaPri", ctypes.c_int32),
        ("dwFlags", ctypes.c_uint32),
    ]


def _kernel32() -> Any:
    """Return ``kernel32`` with pointer-sized prototypes configured once.

    A 64-bit Windows HANDLE is pointer-sized. Leaving the default ``c_int``
    restype truncates high handle bits and can turn a valid handle into a small
    unrelated value. Every API used for process ownership/termination is given
    an explicit ``c_void_p``/``DWORD``/``BOOL`` prototype here.
    """

    global _KERNEL32
    if _KERNEL32 is not None:
        return _KERNEL32
    if os.name != "nt":
        return None
    try:
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.GetExitCodeProcess.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.DWORD),
        )
        kernel32.TerminateProcess.restype = wintypes.BOOL
        kernel32.TerminateProcess.argtypes = (ctypes.c_void_p, wintypes.UINT)
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.WaitForSingleObject.argtypes = (
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        kernel32.GetProcessTimes.restype = wintypes.BOOL
        kernel32.GetProcessTimes.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
        )
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.QueryFullProcessImageNameW.argtypes = (
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        )
        kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        kernel32.CreateJobObjectW.argtypes = (
            ctypes.c_void_p,
            wintypes.LPCWSTR,
        )
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.SetInformationJobObject.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
        )
        kernel32.TerminateJobObject.restype = wintypes.BOOL
        kernel32.TerminateJobObject.argtypes = (ctypes.c_void_p, wintypes.UINT)
        kernel32.IsProcessInJob.restype = wintypes.BOOL
        kernel32.IsProcessInJob.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.BOOL),
        )
        kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        kernel32.CreateToolhelp32Snapshot.argtypes = (
            wintypes.DWORD,
            wintypes.DWORD,
        )
        kernel32.Thread32First.restype = wintypes.BOOL
        kernel32.Thread32First.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(_THREADENTRY32),
        )
        kernel32.Thread32Next.restype = wintypes.BOOL
        kernel32.Thread32Next.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(_THREADENTRY32),
        )
        kernel32.OpenThread.restype = ctypes.c_void_p
        kernel32.OpenThread.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        kernel32.GetThreadTimes.restype = wintypes.BOOL
        kernel32.GetThreadTimes.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
        )
        kernel32.ResumeThread.restype = wintypes.DWORD
        kernel32.ResumeThread.argtypes = (ctypes.c_void_p,)
        _KERNEL32 = kernel32
        return kernel32
    except Exception:
        return None


def _close_popen_streams(process: subprocess.Popen) -> None:
    for stream in (getattr(process, "stdin", None), getattr(process, "stdout", None)):
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass


def _handle_value(handle: Any) -> int:
    try:
        return int(ctypes.cast(handle, ctypes.c_void_p).value or 0)
    except Exception:
        try:
            return int(handle or 0)
        except Exception:
            return 0


def _valid_handle(handle: Any) -> bool:
    value = _handle_value(handle)
    return value not in (0, _INVALID_HANDLE_VALUE)


def _open_process(pid: int, access: int) -> int:
    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0:
        return 0
    try:
        handle = kernel32.OpenProcess(access, False, int(pid))
        return _handle_value(handle) if _valid_handle(handle) else 0
    except Exception:
        return 0


def _close_handle(handle: Any) -> None:
    kernel32 = _kernel32()
    if kernel32 is None or not _valid_handle(handle):
        return
    try:
        kernel32.CloseHandle(ctypes.c_void_p(_handle_value(handle)))
    except Exception:
        pass


def _filetime_to_100ns(value: _FILETIME) -> int:
    return (int(value.dwHighDateTime) << 32) | int(value.dwLowDateTime)


def _process_creation_time_from_handle(handle: Any) -> int | None:
    """Return the creation FILETIME of an already-open process handle.

    The handle is retained by the caller so identity verification and
    termination can use the exact same kernel object (no second PID-based
    ``OpenProcess`` that a recycled PID could satisfy between the two calls).
    """

    kernel32 = _kernel32()
    if kernel32 is None or not _valid_handle(handle):
        return None
    try:
        created = _FILETIME()
        exited = _FILETIME()
        kernel = _FILETIME()
        user = _FILETIME()
        ok = kernel32.GetProcessTimes(
            ctypes.c_void_p(_handle_value(handle)),
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        return _filetime_to_100ns(created) if ok else None
    except Exception:
        return None


def _process_image_path_from_handle(handle: Any) -> str | None:
    kernel32 = _kernel32()
    if kernel32 is None or not _valid_handle(handle):
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint32(len(buffer))
        ok = kernel32.QueryFullProcessImageNameW(
            ctypes.c_void_p(_handle_value(handle)),
            0,
            buffer,
            ctypes.byref(size),
        )
        return str(buffer.value) if ok else None
    except Exception:
        return None


def _thread_creation_time_from_handle(handle: Any) -> int | None:
    kernel32 = _kernel32()
    if kernel32 is None or not _valid_handle(handle):
        return None
    try:
        created = _FILETIME()
        exited = _FILETIME()
        kernel = _FILETIME()
        user = _FILETIME()
        ok = kernel32.GetThreadTimes(
            ctypes.c_void_p(_handle_value(handle)),
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        return _filetime_to_100ns(created) if ok else None
    except Exception:
        return None


def _process_creation_time_100ns(pid: int) -> int | None:
    """Return the Windows creation FILETIME of ``pid`` (identity token)."""

    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0:
        return None
    handle = _open_process(pid, _PROCESS_QUERY_LIMITED_INFORMATION)
    if not handle:
        return None
    try:
        return _process_creation_time_from_handle(handle)
    finally:
        _close_handle(handle)


def _own_creation_time_100ns() -> int | None:
    kernel32 = _kernel32()
    if kernel32 is None:
        return None
    try:
        created = _FILETIME()
        exited = _FILETIME()
        kernel = _FILETIME()
        user = _FILETIME()
        ok = kernel32.GetProcessTimes(
            kernel32.GetCurrentProcess(),
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        return _filetime_to_100ns(created) if ok else None
    except Exception:
        return None


def _process_image_path(pid: int) -> str | None:
    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0:
        return None
    handle = _open_process(pid, _PROCESS_QUERY_LIMITED_INFORMATION)
    if not handle:
        return None
    try:
        return _process_image_path_from_handle(handle)
    finally:
        _close_handle(handle)


def _own_image_path() -> str | None:
    kernel32 = _kernel32()
    if kernel32 is None:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint32(len(buffer))
        ok = kernel32.QueryFullProcessImageNameW(
            kernel32.GetCurrentProcess(),
            0,
            buffer,
            ctypes.byref(size),
        )
        return str(buffer.value) if ok else None
    except Exception:
        return None


def _same_path(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    return os.path.normcase(os.path.normpath(left)) == os.path.normcase(
        os.path.normpath(right)
    )


def _verify_process_identity(
    pid: int,
    creation_time_100ns: int,
    image_path: str | None = None,
) -> bool:
    """Verify a reported PID still denotes the process that reported it.

    The creation FILETIME is a kernel value with sub-millisecond resolution, so a
    recycled PID does not reproduce it. When the child also reports the actual
    image path, it must match too. A PID alone never grants terminate authority.
    """

    if pid <= 0 or int(creation_time_100ns or 0) <= 0:
        return False
    actual = _process_creation_time_100ns(pid)
    if actual is None or int(actual) != int(creation_time_100ns):
        return False
    if image_path:
        queried = _process_image_path(pid)
        if queried and not _same_path(queried, image_path):
            return False
    return True


def _terminate_process_verified(
    pid: int,
    creation_time_100ns: int,
    image_path: str | None = None,
) -> bool:
    """Terminate ``pid`` only after verifying identity on the same handle.

    Identity verification and termination use one retained kernel handle. A
    second PID-based ``OpenProcess`` would create a check-then-use window in
    which a recycled PID could be terminated instead of the intended process.
    """

    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0 or int(creation_time_100ns or 0) <= 0:
        return False
    handle = _open_process(
        pid,
        _PROCESS_TERMINATE | _PROCESS_QUERY_LIMITED_INFORMATION | _SYNCHRONIZE,
    )
    if not handle:
        return False
    try:
        actual = _process_creation_time_from_handle(handle)
        if actual is None or int(actual) != int(creation_time_100ns):
            return False
        if image_path:
            queried = _process_image_path_from_handle(handle)
            if queried and not _same_path(queried, image_path):
                return False
        if not kernel32.TerminateProcess(ctypes.c_void_p(handle), 1):
            return False
        kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 5000)
        return True
    except Exception:
        return False
    finally:
        _close_handle(handle)


def _is_process_in_job(pid: int, job_handle: Any) -> bool | None:
    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0 or not _valid_handle(job_handle):
        return None
    handle = _open_process(pid, _PROCESS_QUERY_LIMITED_INFORMATION)
    if not handle:
        return None
    try:
        result = ctypes.c_int(0)
        ok = kernel32.IsProcessInJob(
            ctypes.c_void_p(handle),
            ctypes.c_void_p(_handle_value(job_handle)),
            ctypes.byref(result),
        )
        if not ok:
            return None
        return bool(result.value)
    except Exception:
        return None
    finally:
        _close_handle(handle)


def _resume_process(pid: int) -> bool:
    """Resume the intended primary thread of a ``CREATE_SUSPENDED`` process.

    ``CREATE_SUSPENDED`` suspends only the initial (primary) thread. The primary
    thread is identified as the earliest-created thread owned by the process,
    with the lowest thread id as a deterministic tie-break. Resuming every
    enumerated thread is avoided because it could resume a thread the child
    never intended to start before ownership is established.

    ``ResumeThread`` returns ``0xFFFFFFFF`` on failure; the previous suspend
    count is otherwise returned. A failure sentinel must never be treated as a
    successful resume.
    """

    kernel32 = _kernel32()
    if kernel32 is None or pid <= 0:
        return False
    snapshot = 0
    primary_handle = 0
    primary_key: tuple[int, int] | None = None
    try:
        snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPTHREAD, 0)
        if not _valid_handle(snapshot):
            return False
        entry = _THREADENTRY32()
        entry.dwSize = ctypes.sizeof(_THREADENTRY32)
        ok = kernel32.Thread32First(
            ctypes.c_void_p(_handle_value(snapshot)), ctypes.byref(entry)
        )
        while ok:
            if int(entry.th32OwnerProcessID) == int(pid):
                thread_id = int(entry.th32ThreadID)
                thread = kernel32.OpenThread(
                    _THREAD_SUSPEND_RESUME | _THREAD_QUERY_LIMITED_INFORMATION,
                    False,
                    thread_id,
                )
                if _valid_handle(thread):
                    created = _thread_creation_time_from_handle(thread)
                    key = (
                        created if created is not None else (1 << 63),
                        thread_id,
                    )
                    if primary_key is None or key < primary_key:
                        if _valid_handle(primary_handle):
                            _close_handle(primary_handle)
                        primary_handle = thread
                        primary_key = key
                    else:
                        _close_handle(thread)
            ok = kernel32.Thread32Next(
                ctypes.c_void_p(_handle_value(snapshot)), ctypes.byref(entry)
            )
        if not _valid_handle(primary_handle):
            return False
        try:
            previous_count = int(
                kernel32.ResumeThread(
                    ctypes.c_void_p(_handle_value(primary_handle))
                )
            )
        finally:
            _close_handle(primary_handle)
            primary_handle = 0
        # 0xFFFFFFFF is the documented failure sentinel. 0 means the primary
        # thread was already running, which is still a truthful resume.
        return previous_count != _RESUME_THREAD_FAILED
    except Exception:
        return False
    finally:
        if _valid_handle(primary_handle):
            _close_handle(primary_handle)
        if _valid_handle(snapshot):
            _close_handle(snapshot)


class _WindowsJob:
    """One owned Windows Job object for a worker process.

    A Job handle is kernel-owned authority: it cannot be redirected by PID
    reuse, and ``KILL_ON_JOB_CLOSE`` makes the whole worker tree die with the
    parent. The production path creates the child suspended, assigns it to this
    job **before it can run or spawn anything**, then resumes it. A launcher
    inherited from a venv/Store installation therefore cannot spawn an
    uncontained interpreter behind our back.

    Assignment failure is fail-closed. ``job_object`` is only reported true when
    the actual reported interpreter PID was verified inside this job.
    """

    def __init__(self, handle: Any = None) -> None:
        self.handle = _handle_value(handle) if _valid_handle(handle) else 0

    @classmethod
    def create(cls) -> "_WindowsJob | None":
        if os.name != "nt":
            return None
        kernel32 = _kernel32()
        if kernel32 is None:
            return None
        try:
            job = kernel32.CreateJobObjectW(None, None)
            if not _valid_handle(job):
                return None

            class _BasicLimits(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32),
                ]

            class _IoCounters(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_uint64),
                    ("WriteOperationCount", ctypes.c_uint64),
                    ("OtherOperationCount", ctypes.c_uint64),
                    ("ReadTransferCount", ctypes.c_uint64),
                    ("WriteTransferCount", ctypes.c_uint64),
                    ("OtherTransferCount", ctypes.c_uint64),
                ]

            class _ExtendedLimits(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _BasicLimits),
                    ("IoInfo", _IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            info = _ExtendedLimits()
            info.BasicLimitInformation.LimitFlags = (
                _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            )
            if not kernel32.SetInformationJobObject(
                ctypes.c_void_p(_handle_value(job)),
                _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(info),
                ctypes.sizeof(info),
            ):
                _close_handle(job)
                return None
            return cls(job)
        except Exception:
            return None

    @property
    def assigned(self) -> bool:
        return bool(self.handle)

    def assign(self, pid: int) -> bool:
        if not self.assigned or pid <= 0:
            return False
        handle = _open_process(pid, _PROCESS_SET_QUOTA | _PROCESS_TERMINATE)
        if not handle:
            return False
        try:
            return bool(
                _kernel32().AssignProcessToJobObject(
                    ctypes.c_void_p(self.handle), ctypes.c_void_p(handle)
                )
            )
        except Exception:
            return False
        finally:
            _close_handle(handle)

    def contains(self, pid: int) -> bool | None:
        if not self.assigned:
            return False
        return _is_process_in_job(pid, self.handle)

    def terminate(self) -> bool:
        if not self.assigned:
            return False
        try:
            return bool(
                _kernel32().TerminateJobObject(
                    ctypes.c_void_p(self.handle), 1
                )
            )
        except Exception:
            return False

    def close(self) -> None:
        if not self.handle:
            return
        _close_handle(self.handle)
        self.handle = 0



def _engine_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _worker_interpreter() -> tuple[str, dict[str, str]]:
    """Return the executable that will be the *actual* OCR interpreter.

    On Windows a venv ``python.exe`` is a redirector and the Store
    ``WindowsApps`` alias is a reparse-point launcher. Both start a second
    process, and that second process is the real interpreter. Assigning only
    the launcher to a Job object therefore does not contain inference.

    Launching ``sys.base_prefix\\python.exe`` directly avoids the split. For a
    venv, CPython's own ``__PYVENV_LAUNCHER__`` contract makes the base
    interpreter adopt the venv prefix and site-packages, exactly as the venv
    redirector would. A frozen (PyInstaller) engine has no split and keeps its
    own executable.
    """

    if os.name != "nt" or getattr(sys, "frozen", False):
        return sys.executable, {}
    base = Path(sys.base_prefix) / "python.exe"
    if not base.is_file():
        # The venv/Store ``python.exe`` is a redirector that starts a *second*
        # process. Assigning only that redirector to the Job would leave the
        # real interpreter uncontained. A missing direct base interpreter is a
        # hard environment failure: fail closed rather than silently launch an
        # interpreter that can escape the owned Job.
        raise _WorkerUnavailable(
            "the OCR inference worker requires the direct base interpreter "
            f"({base}) so the actual inference process can be placed inside "
            "the owned Windows Job; refusing to launch the venv/Store "
            "redirector at "
            f"{sys.executable}"
        )
    extra: dict[str, str] = {}
    try:
        is_venv = os.path.normcase(str(Path(sys.prefix).resolve())) != os.path.normcase(
            str(Path(sys.base_prefix).resolve())
        )
    except OSError:
        is_venv = str(sys.prefix) != str(sys.base_prefix)
    if is_venv:
        extra["__PYVENV_LAUNCHER__"] = sys.executable
    return str(base), extra


def _worker_command(
    backend_spec: str | None,
) -> tuple[list[str], str | None, Path | None, dict[str, str]]:
    """Return ``(command, cwd, engine_root_for_pythonpath, extra_env)``."""

    if getattr(sys, "frozen", False):
        command = [sys.executable, "--ocr-inference-worker"]
        cwd = None
        engine_root = None
        extra_env: dict[str, str] = {}
    else:
        engine_root = _engine_root()
        interpreter, extra_env = _worker_interpreter()
        command = [interpreter, "-m", "bim_engine.ocr_worker"]
        cwd = str(engine_root)
    if backend_spec:
        command.extend(["--backend-spec", backend_spec])
    return command, cwd, engine_root, extra_env


# The child needs only what the OS/Python/ONNX runtime require to start. It
# never needs provider, consent, V2, data-root or application configuration.
# This is an allowlist, not a denylist: a dynamically configured credential
# such as ``MY_PROVIDER_CREDENTIAL``, ``GOOGLE_APPLICATION_CREDENTIALS``,
# ``MY_PROVIDER_AUTH`` or ``AWS_ACCESS_KEY_ID`` cannot leak because its name is
# never copied in the first place.
_CHILD_ENV_ALLOW = frozenset(
    {
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "PATH",
        "PATHEXT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "COMSPEC",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "PROCESSOR_IDENTIFIER",
        "OS",
    }
)

_CHILD_ENV_FORBIDDEN_PREFIXES = (
    "BIM_V2_",
    "BIM_VISUAL_",
    "BIM_CLOUD_",
    "BIM_TEST_VISUAL_",
)

_CHILD_ENV_FORBIDDEN_TOKENS = (
    "API_KEY",
    "APIKEY",
    "API-KEY",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "TOKEN",
    "CREDENTIAL",
    "AUTHORIZATION",
    "BEARER",
    "ACCESS_KEY",
    "PRIVATE_KEY",
    "AUTH",
)


def _child_env_name_forbidden(name: str) -> bool:
    upper = name.upper()
    if is_secret_name(name):
        return True
    if upper.endswith(("_KEY", "_KEY_ID", "_SECRET", "_TOKEN", "_PASSWORD")):
        return True
    return any(token in upper for token in _CHILD_ENV_FORBIDDEN_TOKENS)


def _worker_environment(
    engine_root: Path | None,
    extra_env: Mapping[str, str] | None = None,
    overrides: Mapping[str, str] | None = None,
) -> dict[str, str]:
    env: dict[str, str] = {}
    for name, value in os.environ.items():
        if str(name).upper() in _CHILD_ENV_ALLOW:
            env[name] = value
    if extra_env:
        env.update({str(k): str(v) for k, v in extra_env.items()})
    # Only a narrowly scoped, explicitly non-secret override is accepted. The
    # production caller supplies none; tests may pass dedicated control flags or
    # an explicit backend module path.
    pythonpath_override: str | None = None
    for name, value in (overrides or {}).items():
        key = str(name)
        upper = key.upper()
        if _child_env_name_forbidden(key):
            continue
        if any(upper.startswith(prefix) for prefix in _CHILD_ENV_FORBIDDEN_PREFIXES):
            continue
        if upper == "PYTHONPATH":
            pythonpath_override = str(value)
            continue
        env[key] = str(value)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONNOUSERSITE"] = "1"
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONSTARTUP", None)
    # Do not inherit an arbitrary parent PYTHONPATH: the child only needs the
    # engine root (which also contains the test package). A test/qualification
    # caller may explicitly add one through ``worker_env``.
    pythonpath_parts = []
    if engine_root is not None:
        pythonpath_parts.append(str(engine_root))
    if pythonpath_override:
        pythonpath_parts.append(pythonpath_override)
    if pythonpath_parts:
        env["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
    return env


class _WorkerHandle:
    """One live child process and its protocol reader."""

    def __init__(
        self,
        process: subprocess.Popen,
        reader: threading.Thread,
        responses: "queue.Queue[dict | None]",
        stderr_path: Path,
        stderr_handle: Any,
        engine_root: Path | None,
        job: _WindowsJob | None = None,
    ) -> None:
        self.process = process
        self.reader = reader
        self.responses = responses
        self.stderr_path = stderr_path
        self.stderr_handle = stderr_handle
        self.engine_root = engine_root
        self.job = job
        self.pid = int(process.pid or 0)
        # With the direct-interpreter launch path the Popen process *is* the
        # real interpreter. A frozen one-file or an unusual redirector can still
        # report a distinct PID; that PID is accepted only after its creation
        # token and Job membership are verified.
        self.child_pid: int | None = None
        self.interpreter_pid: int | None = None
        self.interpreter_creation_time: int | None = None
        self.interpreter_image_path: str | None = None
        self.launcher_in_job: bool | None = None
        self.interpreter_in_job: bool | None = None
        self.termination_authority: str = "none"
        self.noise_tail: list[str] = []

    @property
    def alive(self) -> bool:
        # Once the handshake has identified the actual interpreter, its
        # liveness is authoritative. This also covers a frozen one-file
        # bootloader that exits early while the real Python child continues.
        if self.interpreter_pid:
            return _pid_alive(int(self.interpreter_pid))
        return self.process.poll() is None

    def read_response(self, timeout_s: float) -> dict:
        deadline = time.monotonic() + max(0.0, float(timeout_s))
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise _WorkerTimeout(
                    self.pid, float(timeout_s), self.process.poll()
                )
            try:
                item = self.responses.get(timeout=remaining)
            except queue.Empty:
                raise _WorkerTimeout(
                    self.pid, float(timeout_s), self.process.poll()
                ) from None
            if item is None:
                raise _WorkerUnavailable(
                    f"OCR inference worker {self.pid} exited unexpectedly "
                    f"(exit code {self.process.poll()})"
                )
            return item

    def stderr_tail(self, limit: int = 1200) -> str:
        try:
            if self.stderr_handle is not None:
                try:
                    self.stderr_handle.flush()
                except ValueError:
                    # The cleanup path may have closed the handle; the file on
                    # disk is still the authoritative retained log.
                    pass
            data = self.stderr_path.read_bytes()
        except (OSError, ValueError):
            data = b""
        text = data.decode("utf-8", "replace").strip()
        return text[-limit:]


def _reader_thread(
    pipe: Any, responses: "queue.Queue[dict | None]", noise: list[str]
) -> None:
    """Read protocol lines; ignore unrelated stdout noise.

    RapidOCR/ONNX Runtime occasionally writes diagnostics after the worker has
    captured ``sys.stdout``. A library line must never be parsed as a protocol
    answer, and a protocol line must never be mistaken for library noise.
    """

    try:
        while True:
            raw = pipe.readline()
            if not raw:
                break
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            prefix = OCR_INFERENCE_PROTOCOL_PREFIX
            if not line.startswith(prefix):
                noise.append(line[:300])
                if len(noise) > 20:
                    del noise[:-20]
                continue
            try:
                payload = json.loads(line[len(prefix) :])
            except (TypeError, ValueError):
                responses.put(
                    {
                        "ok": False,
                        "kind": "error",
                        "error": {
                            "code": OcrErrorCode.INFERENCE_FAILED.value,
                            "message": "OCR inference worker returned an invalid protocol line",
                            "detail": {"line": line[:300]},
                        },
                    }
                )
                continue
            if isinstance(payload, dict):
                responses.put(payload)
    finally:
        responses.put(None)
        try:
            pipe.close()
        except OSError:
            pass


class IsolatedOcrEngine:
    """Parent-side engine facade backed by a hard-bounded child process.

    The wrapped ``inner`` engine is used only for manifest/doctor/verification
    metadata.  It is never initialized for inference in the parent, so the ONNX
    session lives exclusively in the child.
    """

    def __init__(
        self,
        inner: OcrEngine,
        *,
        timeout_s: float = _DEFAULT_TIMEOUT_S,
        startup_timeout_s: float = _DEFAULT_STARTUP_TIMEOUT_S,
        max_timeouts_per_page: int = _DEFAULT_MAX_TIMEOUTS_PER_PAGE,
        max_timeouts_per_run: int = _DEFAULT_MAX_TIMEOUTS_PER_RUN,
        backend_spec: str | None = None,
        scratch_dir_factory: Callable[[], Path] | None = None,
        worker_env: Mapping[str, str] | None = None,
    ) -> None:
        if timeout_s <= 0:
            raise ValueError("OCR inference timeout must be positive")
        if startup_timeout_s <= 0:
            raise ValueError("OCR inference startup timeout must be positive")
        self.inner = inner
        self.timeout_s = float(timeout_s)
        self.startup_timeout_s = float(startup_timeout_s)
        self.max_timeouts_per_page = max(1, int(max_timeouts_per_page))
        self.max_timeouts_per_run = max(1, int(max_timeouts_per_run))
        self.backend_spec = backend_spec
        self._scratch_dir_factory = scratch_dir_factory
        self._worker_env_overrides = dict(worker_env or {})
        self._lock = threading.RLock()
        self._worker: _WorkerHandle | None = None
        self._scratch_root: Path | None = None
        self._owns_scratch = scratch_dir_factory is None
        self._page_uid: str | None = None
        self._page_timeouts = 0
        self._page_starts = 0
        self._page_start_attempts = 0
        self._page_disabled = False
        self._disabled_reason: str | None = None
        self._staged_image: OcrImage | None = None
        self._staged_path: Path | None = None
        self._closed = False
        self._metrics: dict[str, Any] = {
            "version": OCR_INFERENCE_WORKER_VERSION,
            "protocol_version": OCR_INFERENCE_PROTOCOL_VERSION,
            "enabled": True,
            "worker_pid": None,
            "worker_pid_history": [],
            "worker_child_pid": None,
            "worker_child_pid_history": [],
            "worker_starts": 0,
            "worker_start_attempts": 0,
            # ``job_object`` is true only when the actual interpreter was
            # verified inside the owned Job object. Launcher-only containment is
            # reported separately and never presented as hard containment.
            "job_object": False,
            "launcher_in_job": None,
            "interpreter_in_job": None,
            "termination_authority": "none",
            "interpreter_pid": None,
            "staged_images": 0,
            "staged_reuses": 0,
            "worker_kills": 0,
            "worker_timeouts": 0,
            "worker_crashes": 0,
            "worker_restarts": 0,
            "last_worker_startup_ms": None,
            "last_inference_wall_ms": None,
            "last_worker_exitcode": None,
            "last_timeout_pid": None,
            "last_timeout_exitcode": None,
            "timeouts_page": 0,
            "timeouts_run": 0,
            "disabled_reason": None,
            "engine_initializations": 0,
        }

    # -- delegated metadata -------------------------------------------------
    @property
    def config(self) -> OcrEngineConfig:
        return self.inner.config

    @property
    def manifest(self) -> OcrModelManifest:
        return self.inner.manifest

    @property
    def engine_id(self) -> str:
        return str(getattr(self.inner, "engine_id", "rapidocr"))

    @property
    def engine_version(self) -> str:
        return str(getattr(self.inner, "engine_version", ""))

    @property
    def initialized(self) -> bool:
        if self._worker is not None and self._worker.alive:
            return True
        return bool(getattr(self.inner, "initialized", False))

    def verify_models(self):
        return self.inner.verify_models()

    def doctor(self) -> dict:
        return self.inner.doctor()

    # -- lifecycle ----------------------------------------------------------
    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._kill_worker("runtime_closed")
            self._cleanup_scratch()
            close = getattr(self.inner, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass

    def __enter__(self) -> "IsolatedOcrEngine":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # -- metrics ------------------------------------------------------------
    def worker_metrics(self) -> dict:
        with self._lock:
            out = dict(self._metrics)
            out["timeouts_page"] = int(self._page_timeouts)
            out["timeouts_run"] = int(self._metrics.get("worker_timeouts") or 0)
            out["page_uid"] = self._page_uid
            out["page_disabled"] = bool(self._page_disabled)
            out["current_worker_alive"] = bool(
                self._worker is not None and self._worker.alive
            )
            out["scratch_dir"] = str(self._scratch_root) if self._scratch_root else None
            return out

    # -- page budget --------------------------------------------------------
    def _begin_page(self, page_uid: str) -> None:
        token = str(page_uid or "")
        if token == self._page_uid:
            return
        self._page_uid = token
        self._page_timeouts = 0
        self._page_starts = 0
        self._page_start_attempts = 0
        self._page_disabled = False

    def _remaining_run_timeouts(self) -> int:
        return max(
            0,
            self.max_timeouts_per_run
            - int(self._metrics.get("worker_timeouts") or 0),
        )

    def _page_start_limit(self) -> int:
        return self.max_timeouts_per_page + 2

    # -- scratch ------------------------------------------------------------
    def _ensure_scratch(self) -> Path:
        if self._scratch_root is not None:
            return self._scratch_root
        try:
            if self._scratch_dir_factory is not None:
                root = Path(self._scratch_dir_factory())
                root.mkdir(parents=True, exist_ok=True)
            else:
                root = Path(tempfile.mkdtemp(prefix="bim-ocr-inference-"))
        except Exception as exc:
            raise _WorkerUnavailable(
                "the OCR inference scratch directory is unavailable: "
                f"{exc.__class__.__name__}: {exc}"
            ) from exc
        self._scratch_root = root
        return root

    def _cleanup_scratch(self) -> None:
        root = self._scratch_root
        self._scratch_root = None
        self._staged_image = None
        self._staged_path = None
        if root is None:
            return
        if self._owns_scratch:
            shutil.rmtree(root, ignore_errors=True)
            return
        # A runtime-owned scratch directory is removed with its snapshot root.
        # Only remove the files this wrapper created so an unexpected entry is
        # never deleted.
        try:
            for entry in root.iterdir():
                if entry.is_file() and (
                    entry.name.startswith("request-")
                    or entry.name.startswith("worker-")
                ):
                    try:
                        entry.unlink()
                    except OSError:
                        pass
        except OSError:
            pass

    # -- worker process -----------------------------------------------------
    def _start_worker(self) -> _WorkerHandle:
        if self._page_start_attempts >= self._page_start_limit():
            self._page_disabled = True
            raise _WorkerUnavailable(
                "the OCR inference worker restart budget for this page is exhausted"
            )
        # Bound crash loops as well as timeouts. A child can die in a native
        # backend without timing out, or fail during startup; that must not
        # allow unlimited restarts.
        max_starts_run = self.max_timeouts_per_run + 4
        if int(self._metrics.get("worker_start_attempts") or 0) >= max_starts_run:
            self._disabled_reason = (
                "the OCR inference worker was disabled after repeated worker "
                f"starts in this run ({max_starts_run})"
            )
            self._metrics["disabled_reason"] = self._disabled_reason
            raise _WorkerUnavailable(self._disabled_reason)
        if self._remaining_run_timeouts() <= 0:
            self._disabled_reason = (
                "the OCR inference worker was disabled after "
                f"{self.max_timeouts_per_run} hard timeout(s) in this run"
            )
            raise _WorkerUnavailable(self._disabled_reason)
        # Count the attempt before spawn so a failed handshake still consumes
        # the page/run budget. `worker_starts` remains the successful-start
        # metric; `worker_start_attempts` is the cap/evidence metric.
        self._page_start_attempts += 1
        self._metrics["worker_start_attempts"] = int(
            self._metrics.get("worker_start_attempts") or 0
        ) + 1

        try:
            command, cwd, engine_root, interpreter_env = _worker_command(
                self.backend_spec
            )
        except _WorkerUnavailable as exc:
            # No Job, process or request is created. The caller reports
            # backend_unavailable and the page is truthfully limited.
            self._disabled_reason = str(exc)
            self._metrics["disabled_reason"] = self._disabled_reason
            raise
        command.extend(
            [
                "--parent-pid",
                str(os.getpid()),
                # The direct-interpreter path has no separate launcher. Keep the
                # optional argument for the frozen/legacy protocol but do not
                # watch an unrelated ancestor process.
                "--launcher-pid",
                "0",
                "--timeout-s",
                f"{self.timeout_s:.6f}",
                "--deadline-grace-s",
                f"{_DEADLINE_GRACE_S:.6f}",
                "--model-dir",
                str(self.inner.config.resolved_model_dir()),
                "--manifest-path",
                str(self.inner.config.resolved_manifest_path()),
                "--num-threads",
                str(int(self.inner.config.num_threads)),
                "--inter-op-threads",
                str(int(self.inner.config.inter_op_threads)),
                "--max-image-pixels",
                str(int(self.inner.config.max_image_pixels)),
                "--min-confidence",
                f"{float(self.inner.config.min_confidence):.6f}",
                "--max-lines",
                str(int(self.inner.config.max_lines)),
                "--use-cls",
                "1" if self.inner.config.use_cls else "0",
                "--verify-assets",
                "1" if self.inner.config.verify_assets else "0",
            ]
        )
        env = _worker_environment(
            engine_root,
            extra_env=interpreter_env,
            overrides=self._worker_env_overrides,
        )

        scratch = self._ensure_scratch()
        stderr_path = scratch / f"worker-{uuid.uuid4().hex}.log"
        stderr_handle = stderr_path.open("ab")
        started = time.perf_counter()

        # Containment is mandatory on Windows. Create the Job before the child,
        # create the child suspended, assign it to the Job, and only then resume
        # it. The real interpreter therefore cannot run (or spawn a second
        # process) before ownership is established.
        job: _WindowsJob | None = None
        launcher_in_job: bool | None = None
        if os.name == "nt":
            job = _WindowsJob.create()
            if job is None:
                stderr_handle.close()
                self._metrics["job_object"] = False
                self._metrics["termination_authority"] = "none"
                raise _worker_error(
                    OcrErrorCode.BACKEND_UNAVAILABLE,
                    "the OCR inference worker could not be placed under verified "
                    "Windows process containment; inference was not started",
                    detail={
                        "phase": "containment",
                        "job_assigned": False,
                        "hard_timeout_available": False,
                        "attempt": int(self._page_start_attempts),
                    },
                )
        creationflags = int(_CREATE_NO_WINDOW) if os.name == "nt" else 0
        if job is not None:
            creationflags |= _CREATE_SUSPENDED
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr_handle,
                cwd=cwd,
                env=env,
                bufsize=0,
                creationflags=creationflags,
            )
        except Exception as exc:
            stderr_handle.close()
            if job is not None:
                job.close()
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference worker process could not be created",
                detail={
                    "error": f"{exc.__class__.__name__}: {exc}",
                    "attempt": int(self._page_start_attempts),
                },
            ) from exc
        if job is not None:
            assigned = job.assign(int(process.pid or 0))
            launcher_in_job = job.contains(int(process.pid or 0))
            if not assigned or launcher_in_job is not True:
                self._metrics["job_object"] = False
                self._metrics["launcher_in_job"] = launcher_in_job
                self._metrics["termination_authority"] = "none"
                try:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10.0)
                except Exception:
                    pass
                _close_popen_streams(process)
                job.close()
                stderr_handle.close()
                raise _worker_error(
                    OcrErrorCode.BACKEND_UNAVAILABLE,
                    "the OCR inference worker could not be placed under verified "
                    "Windows process containment; inference was not started",
                    detail={
                        "phase": "containment",
                        "job_assigned": False,
                        "launcher_pid": int(process.pid or 0),
                        "launcher_in_job": launcher_in_job,
                        "hard_timeout_available": False,
                        "attempt": int(self._page_start_attempts),
                    },
                )
            if not _resume_process(int(process.pid or 0)):
                self._metrics["job_object"] = False
                self._metrics["launcher_in_job"] = launcher_in_job
                self._metrics["termination_authority"] = "none"
                job.terminate()
                try:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10.0)
                except Exception:
                    pass
                _close_popen_streams(process)
                job.close()
                stderr_handle.close()
                raise _worker_error(
                    OcrErrorCode.BACKEND_UNAVAILABLE,
                    "the suspended OCR inference worker could not be resumed "
                    "under verified Windows process containment",
                    detail={
                        "phase": "containment",
                        "job_assigned": True,
                        "launcher_pid": int(process.pid or 0),
                        "launcher_in_job": launcher_in_job,
                        "hard_timeout_available": False,
                        "attempt": int(self._page_start_attempts),
                    },
                )
        self._metrics["launcher_in_job"] = launcher_in_job
        noise: list[str] = []
        responses: "queue.Queue[dict | None]" = queue.Queue()
        reader = threading.Thread(
            target=_reader_thread,
            args=(process.stdout, responses, noise),
            name=f"ocr-worker-reader-{process.pid}",
            daemon=True,
        )
        reader.start()
        handle = _WorkerHandle(
            process,
            reader,
            responses,
            stderr_path,
            stderr_handle,
            engine_root,
            job=job,
        )
        handle.launcher_in_job = self._metrics["launcher_in_job"]
        handle.noise_tail = noise
        try:
            ready = handle.read_response(self.startup_timeout_s)
        except _WorkerTimeout as exc:
            stderr_text = handle.stderr_tail()
            self._terminate_handle(handle, "startup_timeout")
            self._record_timeout_accounting(
                pid=exc.pid,
                exitcode=self._metrics.get("last_worker_exitcode"),
            )
            interpreter_alive = bool(
                self._metrics.get("last_interpreter_alive")
            )
            raise _worker_error(
                OcrErrorCode.INFERENCE_TIMEOUT,
                "OCR inference worker startup exceeded the hard wall-clock budget "
                f"({self.startup_timeout_s:.1f} s); "
                + (
                    "the actual interpreter could not be verified as terminated; "
                    if interpreter_alive
                    else (
                        f"the actual interpreter was terminated "
                        f"({self._metrics.get('termination_authority')}, exit code "
                        f"{self._metrics.get('last_worker_exitcode')}); "
                    )
                )
                + "the region is withheld and the page must not be reported as fully reviewed",
                detail={
                    "worker_terminated": not interpreter_alive,
                    "phase": "startup",
                    "worker_pid": exc.pid,
                    "worker_child_pid": handle.interpreter_pid or handle.child_pid,
                    "launcher_in_job": handle.launcher_in_job,
                    "interpreter_in_job": handle.interpreter_in_job,
                    "termination_authority": self._metrics.get(
                        "termination_authority"
                    ),
                    "worker_child_alive": interpreter_alive,
                    "worker_exitcode": self._metrics.get("last_worker_exitcode"),
                    "timeout_s": self.startup_timeout_s,
                    "attempt": int(self._page_start_attempts),
                    "stderr": stderr_text,
                },
            ) from exc
        except _WorkerUnavailable as exc:
            stderr_text = handle.stderr_tail()
            self._terminate_handle(handle, "startup_failed")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference worker exited before becoming ready",
                detail={
                    "error": str(exc),
                    "attempt": int(self._page_start_attempts),
                    "stderr": stderr_text,
                },
            ) from exc
        except Exception as exc:
            stderr_text = handle.stderr_tail()
            self._terminate_handle(handle, "startup_failed")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference worker failed during startup",
                detail={
                    "error": f"{exc.__class__.__name__}: {exc}",
                    "attempt": int(self._page_start_attempts),
                    "stderr": stderr_text,
                },
            ) from exc
        if not ready.get("ok") or ready.get("kind") != "ready":
            stderr_text = handle.stderr_tail()
            error = ready.get("error") or {}
            self._terminate_handle(handle, "startup_refused")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference worker refused to start",
                detail={
                    "error": error,
                    "attempt": int(self._page_start_attempts),
                    "stderr": stderr_text,
                    "noise": list(handle.noise_tail),
                },
            )
        if str(ready.get("protocol_version") or "") != OCR_INFERENCE_PROTOCOL_VERSION:
            self._terminate_handle(handle, "protocol_mismatch")
            raise _worker_error(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                "the OCR inference worker uses an incompatible protocol",
                detail={"ready": ready},
            )
        # The child must describe exactly the bundle the parent selected.
        try:
            expected = self.inner.manifest
            mismatches = []
            for child_key, parent_key in (
                ("engine_id", "engine_id"),
                ("engine_version", "engine_version"),
                ("manifest_id", "manifest_id"),
                ("composite_model_sha256", "composite_model_sha256"),
            ):
                if str(ready.get(child_key) or "") != str(
                    getattr(expected, parent_key) or ""
                ):
                    mismatches.append(child_key)
            if mismatches:
                raise ValueError("mismatched keys: " + ", ".join(mismatches))
            if ready.get("engine_initializations") != 1:
                raise ValueError("worker did not initialize exactly one engine")
        except Exception as exc:
            self._terminate_handle(handle, "identity_mismatch")
            raise _worker_error(
                OcrErrorCode.MODEL_BUNDLE_UNAPPROVED,
                "the OCR inference worker identity does not match the selected model bundle",
                detail={"ready": ready, "error": str(exc)},
            ) from exc

        child_pid = int(ready.get("pid") or 0)
        if child_pid <= 0:
            self._terminate_handle(handle, "startup_refused")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference worker did not report its interpreter PID",
                detail={"ready": ready},
            )
        reported_creation = int(ready.get("creation_time_100ns") or 0)
        reported_image = str(ready.get("image_path") or "") or None
        # A PID from the handshake is not terminate authority. Verify the
        # reported process still has the creation-time identity it reported and,
        # on Windows, that it is inside the Job created before it was resumed.
        if os.name == "nt" and not _verify_process_identity(
            child_pid, reported_creation, reported_image
        ):
            self._terminate_handle(handle, "containment_failed")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the OCR inference interpreter identity could not be verified; "
                "inference was not accepted",
                detail={
                    "phase": "containment",
                    "reason": "interpreter_identity_unverified",
                    "worker_pid": handle.pid,
                    "worker_child_pid": child_pid,
                    "launcher_in_job": handle.launcher_in_job,
                    "interpreter_in_job": False,
                    "termination_authority": "none",
                },
            )
        interpreter_in_job = (
            handle.job.contains(child_pid) if handle.job is not None else None
        )
        handle.interpreter_pid = child_pid
        handle.interpreter_creation_time = reported_creation
        handle.interpreter_image_path = reported_image
        handle.interpreter_in_job = interpreter_in_job
        if os.name == "nt" and interpreter_in_job is not True:
            self._metrics["interpreter_in_job"] = interpreter_in_job
            self._metrics["termination_authority"] = "none"
            self._terminate_handle(handle, "containment_failed")
            raise _worker_error(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "the actual OCR inference interpreter was not placed in the owned "
                "Windows Job; inference was not started under a false hard-timeout claim",
                detail={
                    "phase": "containment",
                    "reason": "interpreter_not_in_job",
                    "worker_pid": handle.pid,
                    "worker_child_pid": child_pid,
                    "launcher_in_job": handle.launcher_in_job,
                    "interpreter_in_job": interpreter_in_job,
                    "termination_authority": "none",
                },
            )
        handle.termination_authority = (
            "job_object"
            if handle.job is not None and interpreter_in_job is True
            else "process_handle"
        )
        handle.child_pid = child_pid
        self._metrics["interpreter_pid"] = child_pid
        self._metrics["interpreter_in_job"] = interpreter_in_job
        self._metrics["launcher_in_job"] = handle.launcher_in_job
        self._metrics["termination_authority"] = handle.termination_authority
        # Only now, with the actual interpreter verified, is hard containment
        # truthfully reported.
        self._metrics["job_object"] = bool(
            handle.job is not None and interpreter_in_job is True
        )
        self._worker = handle
        self._page_starts += 1
        self._metrics["worker_starts"] = int(self._metrics["worker_starts"]) + 1
        self._metrics["worker_pid"] = handle.pid
        history = list(self._metrics.get("worker_pid_history") or [])
        history.append(handle.pid)
        self._metrics["worker_pid_history"] = history[-20:]
        self._metrics["worker_child_pid"] = child_pid
        child_history = list(self._metrics.get("worker_child_pid_history") or [])
        child_history.append(child_pid)
        self._metrics["worker_child_pid_history"] = child_history[-20:]
        self._metrics["last_worker_startup_ms"] = round(
            (time.perf_counter() - started) * 1000.0, 3
        )
        self._metrics["engine_initializations"] = int(
            ready.get("engine_initializations") or 1
        )
        if self._metrics["worker_starts"] > 1:
            self._metrics["worker_restarts"] = int(
                self._metrics["worker_restarts"]
            ) + 1
        return handle

    def _ensure_worker(self) -> _WorkerHandle:
        if self._page_disabled:
            raise _WorkerUnavailable(
                "the OCR inference worker is disabled after repeated hard "
                f"timeouts on this page ({self._page_timeouts})"
            )
        if self._disabled_reason is not None:
            raise _WorkerUnavailable(self._disabled_reason)
        worker = self._worker
        if worker is not None and worker.alive:
            return worker
        if worker is not None:
            self._terminate_handle(worker, "worker_died")
        return self._start_worker()

    def _terminate_handle(self, worker: _WorkerHandle, reason: str) -> None:
        process = worker.process
        exitcode: int | None = None
        interpreter_pid = int(
            worker.interpreter_pid or worker.child_pid or 0
        )
        job_assigned = bool(worker.job is not None and worker.job.assigned)
        verified_fallback = False
        try:
            # The Job owns the real interpreter. Terminating it kills the whole
            # contained tree; closing it then enforces KILL_ON_JOB_CLOSE even if
            # TerminateJobObject itself failed.
            if job_assigned:
                worker.job.terminate()
            if process.poll() is None:
                process.kill()
            try:
                process.wait(timeout=10.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5.0)
            if worker.job is not None:
                worker.job.close()
            # Final verification. If the interpreter somehow survived, terminate
            # it only through a process handle whose creation-time identity
            # matches the handshake. Never kill a bare recycled PID.
            if interpreter_pid and _pid_alive(interpreter_pid):
                stop_at = time.monotonic() + 3.0
                while time.monotonic() < stop_at and _pid_alive(interpreter_pid):
                    time.sleep(0.05)
            if (
                interpreter_pid
                and _pid_alive(interpreter_pid)
                and worker.interpreter_creation_time
            ):
                verified_fallback = _terminate_process_verified(
                    interpreter_pid,
                    int(worker.interpreter_creation_time),
                    worker.interpreter_image_path,
                )
                stop_at = time.monotonic() + 3.0
                while time.monotonic() < stop_at and _pid_alive(interpreter_pid):
                    time.sleep(0.05)
            exitcode = process.poll()
        except Exception:
            exitcode = process.poll()
        finally:
            try:
                if worker.job is not None:
                    worker.job.close()
            except Exception:
                pass
            try:
                if process.stdin is not None:
                    process.stdin.close()
            except OSError:
                pass
            try:
                if process.stdout is not None:
                    process.stdout.close()
            except OSError:
                pass
            try:
                worker.stderr_handle.close()
            except OSError:
                pass
            try:
                worker.reader.join(timeout=2.0)
            except Exception:
                pass
        interpreter_alive = bool(
            interpreter_pid and _pid_alive(interpreter_pid)
        )
        # ``job_object`` means the actual interpreter was verified inside the
        # owned Job when it started. It is never set from launcher-only
        # assignment. ``termination_authority`` records what actually ended the
        # process (or "none" when that could not be verified).
        established = bool(
            job_assigned and worker.interpreter_in_job is True
        )
        self._metrics["job_object"] = established
        self._metrics["launcher_in_job"] = worker.launcher_in_job
        self._metrics["interpreter_in_job"] = worker.interpreter_in_job
        self._metrics["termination_authority"] = (
            "job_object"
            if established and not interpreter_alive
            else ("verified_process_handle" if verified_fallback and not interpreter_alive else "none")
        )
        self._metrics["last_worker_child_alive"] = interpreter_alive
        self._metrics["last_interpreter_alive"] = interpreter_alive
        if self._worker is worker:
            self._worker = None
        self._metrics["last_worker_exitcode"] = exitcode
        if reason in (
            "deadline",
            "startup_failed",
            "startup_refused",
            "worker_died",
            "worker_io",
            "protocol_mismatch",
            "identity_mismatch",
            "decode_error",
            "containment_failed",
        ):
            if reason not in ("deadline", "startup_timeout"):
                self._metrics["worker_crashes"] = int(
                    self._metrics.get("worker_crashes") or 0
                ) + 1
        self._metrics["last_termination_reason"] = reason
        # A stderr log is retained only for a failure so evidence is available
        # in the CR29 acceptance record without accumulating logs.
        if reason == "runtime_closed":
            try:
                worker.stderr_path.unlink()
            except OSError:
                pass

    def _kill_worker(self, reason: str) -> None:
        worker = self._worker
        if worker is None:
            return
        self._terminate_handle(worker, reason)
        self._metrics["worker_kills"] = int(self._metrics["worker_kills"]) + 1

    # -- inference ----------------------------------------------------------
    def recognize(self, request: OcrRequest) -> OcrResult:
        with self._lock:
            if self._closed:
                raise _worker_error(
                    OcrErrorCode.BACKEND_UNAVAILABLE,
                    "the isolated OCR engine is closed",
                )
            self._begin_page(request.image.page_uid)
            try:
                worker = self._ensure_worker()
            except _WorkerUnavailable as exc:
                raise _worker_error(
                    OcrErrorCode.BACKEND_UNAVAILABLE,
                    str(exc),
                    detail={
                        "page_uid": request.image.page_uid,
                        "timeouts_page": self._page_timeouts,
                        "timeouts_run": self._metrics.get("worker_timeouts"),
                        "max_timeouts_per_page": self.max_timeouts_per_page,
                        "max_timeouts_per_run": self.max_timeouts_per_run,
                        "worker_pids": list(self._metrics.get("worker_pid_history") or []),
                    },
                ) from exc

            request_path = self._stage_request_image(request)
            started = time.perf_counter()
            try:
                payload = self._send_request(worker, request, request_path)
            except _WorkerTimeout as exc:
                self._handle_timeout(worker, request, exc)
                exitcode = self._metrics.get("last_worker_exitcode")
                interpreter_alive = bool(
                    self._metrics.get("last_interpreter_alive")
                )
                authority = str(
                    self._metrics.get("termination_authority") or "none"
                )
                if interpreter_alive:
                    message = (
                        "OCR inference exceeded the hard wall-clock budget "
                        f"({exc.timeout_s:.1f} s); the actual interpreter could "
                        "not be verified as terminated and the inference is withheld"
                    )
                else:
                    message = (
                        "OCR inference exceeded the hard wall-clock budget "
                        f"({exc.timeout_s:.1f} s); the actual interpreter was "
                        f"terminated ({authority}, exit code {exitcode}); the "
                        "inference is withheld and the page must not be reported "
                        "as fully reviewed"
                    )
                raise _worker_error(
                    OcrErrorCode.INFERENCE_TIMEOUT,
                    message,
                    detail={
                        "worker_terminated": not interpreter_alive,
                        "worker_pid": exc.pid,
                        "worker_child_pid": self._metrics.get("interpreter_pid"),
                        "launcher_in_job": self._metrics.get("launcher_in_job"),
                        "interpreter_in_job": self._metrics.get("interpreter_in_job"),
                        "termination_authority": authority,
                        "job_object": bool(self._metrics.get("job_object")),
                        "worker_child_alive": interpreter_alive,
                        "worker_exitcode": exitcode,
                        "timeout_s": exc.timeout_s,
                        "region_id": request.region_id,
                        "page_uid": request.image.page_uid,
                        "timeouts_page": self._page_timeouts,
                        "timeouts_run": self._metrics.get("worker_timeouts"),
                    },
                ) from exc
            except _WorkerUnavailable as exc:
                self._kill_worker("worker_io")
                raise _worker_error(
                    OcrErrorCode.INFERENCE_FAILED,
                    f"OCR inference worker terminated unexpectedly: {exc}",
                    detail={
                        "worker_terminated": True,
                        "region_id": request.region_id,
                        "page_uid": request.image.page_uid,
                        "worker_pids": list(self._metrics.get("worker_pid_history") or []),
                    },
                ) from exc
            except (BrokenPipeError, EOFError, OSError) as exc:
                self._kill_worker("worker_io")
                raise _worker_error(
                    OcrErrorCode.INFERENCE_FAILED,
                    f"OCR inference worker I/O failed: {exc.__class__.__name__}: {exc}",
                    detail={
                        "worker_terminated": True,
                        "region_id": request.region_id,
                        "page_uid": request.image.page_uid,
                    },
                ) from exc

            self._metrics["last_inference_wall_ms"] = round(
                (time.perf_counter() - started) * 1000.0, 3
            )
            try:
                return self._decode_result(payload, request, worker)
            except OcrEngineError:
                raise
            except Exception as exc:
                self._kill_worker("decode_error")
                raise _worker_error(
                    OcrErrorCode.INFERENCE_FAILED,
                    "the OCR inference worker returned an unusable result",
                    detail={
                        "worker_pid": worker.pid,
                        "region_id": request.region_id,
                        "error": f"{exc.__class__.__name__}: {exc}",
                    },
                ) from exc

    def _stage_request_image(self, request: OcrRequest) -> Path:
        """Stage the rendered pixels once per image, reusing rotation attempts.

        A region tries up to four quarter turns (plus deskew) against the same
        ``OcrImage``. Re-encoding that full image for every attempt is avoidable
        disk I/O; the staged file is valid for the image's lifetime and is
        replaced only when a different image arrives or the engine closes.
        """

        scratch = self._ensure_scratch()
        if (
            self._staged_image is request.image
            and self._staged_path is not None
            and self._staged_path.is_file()
        ):
            self._metrics["staged_reuses"] = int(
                self._metrics.get("staged_reuses") or 0
            ) + 1
            return self._staged_path
        path = scratch / f"request-{uuid.uuid4().hex}.npy"
        self._write_request_image(path, request)
        previous = self._staged_path
        self._staged_image = request.image
        self._staged_path = path
        self._metrics["staged_images"] = int(
            self._metrics.get("staged_images") or 0
        ) + 1
        if previous is not None:
            try:
                previous.unlink()
            except OSError:
                pass
        return path

    def _write_request_image(self, path: Path, request: OcrRequest) -> None:
        try:
            import numpy as np

            np.save(path, request.image.pixels, allow_pickle=False)
        except Exception as exc:
            raise _worker_error(
                OcrErrorCode.IMAGE_INVALID,
                "could not stage the rendered OCR image for the inference worker",
                detail={"error": f"{exc.__class__.__name__}: {exc}"},
            ) from exc

    def _request_payload(self, request: OcrRequest, image_path: Path) -> dict:
        image = request.image
        return {
            "kind": "recognize",
            "protocol_version": OCR_INFERENCE_PROTOCOL_VERSION,
            "region_id": request.region_id,
            "role": request.role,
            "source_file_sha256": request.source_file_sha256,
            "preprocessing": request.preprocessing,
            "preprocessing_version": request.preprocessing_version,
            "pre_rotation_degrees": int(request.pre_rotation_degrees),
            "deskew_degrees": float(request.deskew_degrees),
            "language": request.language,
            "image": {
                "pixels_path": str(image_path),
                "clip": [float(v) for v in image.clip],
                "page_uid": image.page_uid,
                "page_index": image.page_index,
                "page_width_pt": image.page_width_pt,
                "page_height_pt": image.page_height_pt,
                "rotation": int(image.rotation),
                "dpi": float(image.dpi),
                "render_id": image.render_id,
                "channel_order": image.channel_order,
                "image_sha256": image.image_sha256,
            },
        }

    def _send_request(
        self, worker: _WorkerHandle, request: OcrRequest, image_path: Path
    ) -> dict:
        line = json.dumps(
            self._request_payload(request, image_path),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        assert worker.process.stdin is not None
        worker.process.stdin.write(
            (OCR_INFERENCE_PROTOCOL_PREFIX + line + "\n").encode("utf-8")
        )
        worker.process.stdin.flush()
        return worker.read_response(self.timeout_s)

    def _record_timeout_accounting(
        self, *, pid: int | None, exitcode: int | None
    ) -> None:
        self._metrics["worker_kills"] = int(self._metrics["worker_kills"]) + 1
        self._page_timeouts += 1
        self._metrics["worker_timeouts"] = int(
            self._metrics.get("worker_timeouts") or 0
        ) + 1
        self._metrics["last_timeout_pid"] = pid
        self._metrics["last_timeout_exitcode"] = exitcode
        if self._page_timeouts >= self.max_timeouts_per_page:
            self._page_disabled = True
        if int(self._metrics["worker_timeouts"]) >= self.max_timeouts_per_run:
            self._disabled_reason = (
                "the OCR inference worker was disabled after "
                f"{self.max_timeouts_per_run} hard timeout(s) in this run"
            )
            self._metrics["disabled_reason"] = self._disabled_reason

    def _handle_timeout(
        self, worker: _WorkerHandle, request: OcrRequest, exc: _WorkerTimeout
    ) -> None:
        pid = worker.pid
        self._terminate_handle(worker, "deadline")
        self._record_timeout_accounting(
            pid=pid, exitcode=self._metrics.get("last_worker_exitcode")
        )

    def _decode_result(
        self, payload: dict, request: OcrRequest, worker: _WorkerHandle
    ) -> OcrResult:
        if not payload.get("ok"):
            error = payload.get("error") or {}
            code = str(error.get("code") or OcrErrorCode.INFERENCE_FAILED.value)
            message = str(error.get("message") or "OCR inference failed")
            detail = dict(error.get("detail") or {})
            detail.setdefault("worker_pid", worker.pid)
            detail.setdefault("region_id", request.region_id)
            try:
                exc = OcrEngineError(code, message, detail=detail)
            except ValueError:
                exc = OcrEngineError(
                    OcrErrorCode.INFERENCE_FAILED,
                    message,
                    detail={**detail, "unknown_worker_code": code},
                )
            raise exc
        row = payload.get("result")
        if not isinstance(row, dict):
            raise _worker_error(
                OcrErrorCode.INFERENCE_FAILED,
                "OCR inference worker returned no result",
                detail={"worker_pid": worker.pid, "payload_keys": sorted(payload)},
            )
        result = OcrResult.from_dict(row)
        mismatches = []
        if result.region_id != request.region_id:
            mismatches.append("region_id")
        if result.page_uid != request.image.page_uid:
            mismatches.append("page_uid")
        if (
            request.source_file_sha256
            and result.source_file_sha256
            and result.source_file_sha256 != request.source_file_sha256
        ):
            mismatches.append("source_file_sha256")
        if (
            request.image.render_id
            and result.render_id
            and result.render_id != request.image.render_id
        ):
            mismatches.append("render_id")
        if result.status not in (OCR_STATUS_COMPLETED, OCR_STATUS_EMPTY):
            mismatches.append("status")
        if mismatches:
            raise _worker_error(
                OcrErrorCode.INFERENCE_FAILED,
                "OCR inference worker returned a result for a different request",
                detail={
                    "worker_pid": worker.pid,
                    "mismatches": mismatches,
                    "result": {
                        "region_id": result.region_id,
                        "page_uid": result.page_uid,
                        "source_file_sha256": result.source_file_sha256,
                        "render_id": result.render_id,
                        "status": result.status,
                    },
                    "request": {
                        "region_id": request.region_id,
                        "page_uid": request.image.page_uid,
                        "source_file_sha256": request.source_file_sha256,
                        "render_id": request.image.render_id,
                    },
                },
            )
        return result


# ---------------------------------------------------------------------------
# Child process
# ---------------------------------------------------------------------------


def _send(handle: Any, payload: dict) -> None:
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    handle.write(OCR_INFERENCE_PROTOCOL_PREFIX + line + "\n")
    handle.flush()


def _load_backend_factory(spec: str | None) -> Callable | None:
    if not spec:
        return None
    module_name, _, attribute = spec.partition(":")
    if not module_name or not attribute:
        raise RuntimeError("backend spec must be module:attribute")
    module = importlib.import_module(module_name)
    factory = getattr(module, attribute)
    if not callable(factory):
        raise RuntimeError("backend spec is not callable")
    return factory


def _request_from_payload(payload: Mapping[str, Any]) -> OcrRequest:
    image_row = payload.get("image") or {}
    pixels_path = Path(str(image_row.get("pixels_path") or ""))
    if not pixels_path.is_file():
        raise OcrEngineError(
            OcrErrorCode.IMAGE_INVALID,
            "the staged OCR image is missing",
            detail={"path": str(pixels_path)},
        )
    try:
        import numpy as np

        pixels = np.load(pixels_path, allow_pickle=False)
    except Exception as exc:
        raise OcrEngineError(
            OcrErrorCode.IMAGE_INVALID,
            "the staged OCR image could not be decoded",
            detail={"error": f"{exc.__class__.__name__}: {exc}"},
        ) from exc
    image = OcrImage(
        pixels=pixels,
        clip=tuple(float(v) for v in image_row.get("clip") or ()),
        page_uid=str(image_row.get("page_uid") or ""),
        page_index=image_row.get("page_index"),
        page_width_pt=image_row.get("page_width_pt"),
        page_height_pt=image_row.get("page_height_pt"),
        rotation=int(image_row.get("rotation") or 0),
        dpi=float(image_row.get("dpi") or 200.0),
        render_id=str(image_row.get("render_id") or ""),
        channel_order=str(image_row.get("channel_order") or "rgb"),
        image_sha256=str(image_row.get("image_sha256") or ""),
    )
    return OcrRequest(
        image=image,
        region_id=str(payload.get("region_id") or ""),
        role=str(payload.get("role") or "unknown"),
        source_file_sha256=str(payload.get("source_file_sha256") or ""),
        preprocessing=str(payload.get("preprocessing") or "none"),
        preprocessing_version=str(payload.get("preprocessing_version") or "ocr-preprocess-1"),
        pre_rotation_degrees=int(payload.get("pre_rotation_degrees") or 0),
        deskew_degrees=float(payload.get("deskew_degrees") or 0.0),
        language=str(payload.get("language") or "ch"),
    )


def _open_parent_watch(pid: int) -> Callable[[threading.Event], None] | None:
    """Return a watcher that exits the child when the parent process dies.

    This is a secondary lifetime guard. The primary guarantee is the parent's
    owned Job handle with ``KILL_ON_JOB_CLOSE``. All Win32 handle APIs here use
    pointer-sized prototypes; a default ``c_int`` restype can truncate a 64-bit
    HANDLE and make a valid handle look like a small unrelated value.
    """

    if pid <= 0:
        return None
    if os.name == "nt":
        kernel32 = _kernel32()
        if kernel32 is None:
            return None
        try:
            handle = _open_process(pid, _SYNCHRONIZE)
            if handle:
                def watch_held(stop: threading.Event) -> None:
                    try:
                        while not stop.wait(0.5):
                            if (
                                int(
                                    kernel32.WaitForSingleObject(
                                        ctypes.c_void_p(handle), 0
                                    )
                                )
                                == 0
                            ):
                                os._exit(WORKER_EXIT_PARENT_GONE)
                    finally:
                        _close_handle(handle)

                return watch_held

            # A handle could not be retained (for example a transient access
            # error). Poll instead of silently leaving no watch at all. A
            # provably invalid PID means the parent no longer exists.
            def watch_retry(stop: threading.Event) -> None:
                while not stop.wait(0.5):
                    candidate = _open_process(pid, _SYNCHRONIZE)
                    if not candidate:
                        if int(ctypes.get_last_error()) == 87:  # invalid parameter
                            os._exit(WORKER_EXIT_PARENT_GONE)
                        continue
                    try:
                        if (
                            int(
                                kernel32.WaitForSingleObject(
                                    ctypes.c_void_p(candidate), 0
                                )
                            )
                            == 0
                        ):
                            os._exit(WORKER_EXIT_PARENT_GONE)
                    finally:
                        _close_handle(candidate)

            return watch_retry
        except Exception:
            return None

    def watch_posix(stop: threading.Event) -> None:
        while not stop.wait(0.5):
            try:
                os.kill(int(pid), 0)
            except ProcessLookupError:
                os._exit(WORKER_EXIT_PARENT_GONE)
            except PermissionError:
                continue
            except OSError:
                continue

    return watch_posix


def _start_deadline(timeout_s: float, grace_s: float) -> threading.Timer:
    delay = max(0.001, float(timeout_s) + max(0.0, float(grace_s)))
    timer = threading.Timer(delay, lambda: os._exit(WORKER_EXIT_DEADLINE))
    timer.daemon = True
    timer.start()
    return timer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bim-ocr-inference-worker")
    parser.add_argument("--parent-pid", type=int, default=0)
    # The bridge can be launched through a venv/Store launcher. If the desktop
    # shell kills only that launcher on Stop, the real bridge interpreter may
    # briefly remain; the child must not outlive the launcher either.
    parser.add_argument("--launcher-pid", type=int, default=0)
    parser.add_argument("--timeout-s", type=float, default=_DEFAULT_TIMEOUT_S)
    parser.add_argument("--deadline-grace-s", type=float, default=_DEADLINE_GRACE_S)
    parser.add_argument("--backend-spec", default=None)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--manifest-path", required=True)
    parser.add_argument("--num-threads", type=int, default=4)
    parser.add_argument("--inter-op-threads", type=int, default=1)
    parser.add_argument("--max-image-pixels", type=int, default=16_000_000)
    parser.add_argument("--min-confidence", type=float, default=0.0)
    parser.add_argument("--max-lines", type=int, default=4000)
    parser.add_argument("--use-cls", type=int, default=1)
    parser.add_argument("--verify-assets", type=int, default=1)
    args = parser.parse_args(argv)

    real_stdout = sys.__stdout__
    if real_stdout is None:
        # A frozen bridge may have redirected ``sys.stdout`` to stderr before
        # this module runs. fd 1 is still the real protocol pipe.
        try:
            real_stdout = os.fdopen(
                os.dup(1), "w", encoding="utf-8", buffering=1, closefd=True
            )
        except OSError:
            real_stdout = sys.stdout
    try:
        sys.stdout = sys.stderr
    except Exception:
        pass

    stop = threading.Event()
    watch_pids = sorted(
        {
            int(pid)
            for pid in (args.parent_pid, args.launcher_pid, os.getppid())
            if int(pid) > 0 and int(pid) != os.getpid()
        }
    )
    for index, watch_pid in enumerate(watch_pids):
        watcher = _open_parent_watch(watch_pid)
        if watcher is not None:
            thread = threading.Thread(
                target=watcher,
                args=(stop,),
                name=f"ocr-worker-parent-watch-{index}",
                daemon=True,
            )
            thread.start()

    engine: OcrEngine | None = None
    try:
        config = OcrEngineConfig(
            model_dir=Path(args.model_dir),
            manifest_path=Path(args.manifest_path),
            num_threads=max(1, int(args.num_threads)),
            inter_op_threads=max(1, int(args.inter_op_threads)),
            max_image_pixels=max(1, int(args.max_image_pixels)),
            min_confidence=float(args.min_confidence),
            max_lines=max(1, int(args.max_lines)),
            use_cls=bool(int(args.use_cls)),
            verify_assets=bool(int(args.verify_assets)),
        )
        factory = _load_backend_factory(args.backend_spec)
        engine = OcrEngine(config, backend_factory=factory)
        engine.initialize()
        manifest = engine.manifest
        _send(
            real_stdout,
            {
                "ok": True,
                "kind": "ready",
                "protocol_version": OCR_INFERENCE_PROTOCOL_VERSION,
                "worker_version": OCR_INFERENCE_WORKER_VERSION,
                "pid": os.getpid(),
                "creation_time_100ns": int(_own_creation_time_100ns() or 0),
                "image_path": str(_own_image_path() or ""),
                "parent_pid": int(args.parent_pid),
                "launcher_pid": int(args.launcher_pid),
                "engine_id": str(manifest.engine_id),
                "engine_version": str(manifest.engine_version),
                "manifest_id": str(manifest.manifest_id),
                "composite_model_sha256": str(manifest.composite_model_sha256),
                "model_id": str(manifest.bundle_model_id),
                "engine_initializations": 1,
                "deadline_s": float(args.timeout_s),
            },
        )
        assert sys.stdin is not None
        while True:
            raw = sys.stdin.buffer.readline()
            if not raw:
                break
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            if not line.startswith(OCR_INFERENCE_PROTOCOL_PREFIX):
                _send(
                    real_stdout,
                    {
                        "ok": False,
                        "kind": "error",
                        "error": {
                            "code": OcrErrorCode.INVALID_REQUEST.value,
                            "message": "unexpected request framing",
                            "detail": {"line": line[:300]},
                        },
                    },
                )
                continue
            try:
                payload = json.loads(line[len(OCR_INFERENCE_PROTOCOL_PREFIX) :])
            except (TypeError, ValueError) as exc:
                _send(
                    real_stdout,
                    {
                        "ok": False,
                        "kind": "error",
                        "error": {
                            "code": OcrErrorCode.INVALID_REQUEST.value,
                            "message": "invalid request JSON",
                            "detail": {"error": str(exc)},
                        },
                    },
                )
                continue
            timer = _start_deadline(float(args.timeout_s), float(args.deadline_grace_s))
            try:
                request = _request_from_payload(payload)
                result = engine.recognize(request)
                _send(
                    real_stdout,
                    {"ok": True, "kind": "result", "result": result.to_dict()},
                )
            except OcrEngineError as exc:
                _send(
                    real_stdout,
                    {"ok": False, "kind": "error", "error": exc.to_dict()},
                )
            except Exception as exc:  # fail closed; never a fabricated result
                _send(
                    real_stdout,
                    {
                        "ok": False,
                        "kind": "error",
                        "error": {
                            "code": OcrErrorCode.INFERENCE_FAILED.value,
                            "message": "OCR inference failed",
                            "detail": {
                                "exception": exc.__class__.__name__,
                                "error": str(exc),
                            },
                        },
                    },
                )
            finally:
                timer.cancel()
        return 0
    except OcrEngineError as exc:
        _send(
            real_stdout,
            {"ok": False, "kind": "error", "error": exc.to_dict()},
        )
        return 1
    except Exception as exc:  # startup failure is explicit, never a silent empty OCR
        _send(
            real_stdout,
            {
                "ok": False,
                "kind": "error",
                "error": {
                    "code": OcrErrorCode.BACKEND_UNAVAILABLE.value,
                    "message": "the OCR inference worker could not start",
                    "detail": {
                        "exception": exc.__class__.__name__,
                        "error": str(exc),
                    },
                },
            },
        )
        return 1
    finally:
        stop.set()
        if engine is not None:
            try:
                engine.close()
            except Exception:
                pass


__all__ = [
    "OCR_INFERENCE_PROTOCOL_PREFIX",
    "OCR_INFERENCE_PROTOCOL_VERSION",
    "OCR_INFERENCE_WORKER_VERSION",
    "IsolatedOcrEngine",
    "main",
]

if __name__ == "__main__":
    raise SystemExit(main())
