"""Test-only backend for the CR29 isolated OCR inference boundary.

This module is imported by the OCR inference *child* process, so it must have
no pytest dependency. It is never imported by production code.

The stall is injected at the exact backend call that ONNX Runtime would make
(``RapidOcrBackend.recognize``). A one-shot sentinel file makes the first child
stall and every later child succeed, proving that the parent terminated the
first inference process and that a later region can still be inspected.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time

from bim_engine.ocr_engine import RawOcrLine

STALL_ONCE_ENV = "BIM_CR29_STALL_ONCE_PATH"
STALL_ALWAYS_ENV = "BIM_CR29_STALL_ALWAYS"
STALL_SECONDS_ENV = "BIM_CR29_STALL_SECONDS"
STALL_HARD_ENV = "BIM_CR29_STALL_HARD"
DEFAULT_STALL_SECONDS = 300.0


def _hard_stall(seconds: float) -> None:
    """Block inside a native call while holding the Python GIL.

    ``time.sleep`` releases the GIL, so it cannot prove that the hard timeout
    survives an uncooperative interpreter whose watcher threads never run.
    ``ctypes.PyDLL`` keeps the GIL held for the duration of the foreign call;
    the test-only native ``Sleep`` is therefore the uncooperative case. The
    production timeout must terminate the OS process regardless.
    """

    if os.name == "nt":
        kernel32 = ctypes.PyDLL("kernel32", use_last_error=True)
        kernel32.Sleep.argtypes = [ctypes.c_uint32]
        kernel32.Sleep.restype = None
        kernel32.Sleep(max(1, int(float(seconds) * 1000.0)))
        return
    # Non-Windows controlled tests use a C-level busy loop through libc.
    libc = ctypes.PyDLL(None)
    libc.usleep(max(1, int(float(seconds) * 1_000_000.0)))


def _should_stall() -> bool:
    if os.environ.get(STALL_ALWAYS_ENV) == "1":
        return True
    sentinel = os.environ.get(STALL_ONCE_ENV, "").strip()
    if not sentinel:
        return False
    try:
        # O_CREAT|O_EXCL is atomic on Windows: exactly one process can create
        # the sentinel and therefore stall.
        handle = os.open(sentinel, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    except OSError:
        return False
    else:
        try:
            os.write(handle, b"stalled")
        finally:
            os.close(handle)
        return True


def _line(pixels) -> RawOcrLine:
    shape = getattr(pixels, "shape", (100, 200))
    height = int(shape[0]) if len(shape) >= 1 else 100
    width = int(shape[1]) if len(shape) >= 2 else 200
    y0 = max(1, min(height - 2, height // 3))
    x0 = max(1, min(width - 2, width // 8))
    x1 = max(x0 + 1, min(width - 1, width - x0))
    return RawOcrLine(
        text="NOTES",
        confidence=0.95,
        box=((x0, y0), (x1, y0), (x1, min(height - 1, y0 + 24)), (x0, min(height - 1, y0 + 24))),
    )


class StallBackend:
    engine_id = "rapidocr"
    engine_version = "3.10.0"

    def recognize(self, pixels):
        if _should_stall():
            seconds = float(os.environ.get(STALL_SECONDS_ENV, DEFAULT_STALL_SECONDS))
            if os.environ.get(STALL_HARD_ENV) == "1":
                _hard_stall(seconds)
            else:
                time.sleep(max(1.0, seconds))
        return [_line(pixels)]

    def close(self) -> None:
        return None


def make_backend(manifest, config):
    """Backend factory used through ``IsolatedOcrEngine(backend_spec=...)``."""

    return StallBackend()


class EnvProbeBackend:
    """Return a line describing which credentials/control values the child sees.

    The names deliberately include dynamically configured provider credentials
    that do not end in ``_API_KEY`` or ``_TOKEN``. Windows environment names are
    case-insensitive; the probe asks for both upper and lower forms.
    """

    engine_id = "rapidocr"
    engine_version = "3.10.0"

    _NAMES = (
        "DEEPSEEK_API_KEY",
        "BIM_VISUAL_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GITHUB_TOKEN",
        "MY_PROVIDER_CREDENTIAL",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "MY_PROVIDER_AUTH",
        "AWS_ACCESS_KEY_ID",
        "CUSTOM_SECRET_THING",
        "MY_APIKEY",
        "BIM_V2_LIVE_CONSENT",
        "BIM_DATA_DIR",
        "LOCALAPPDATA",
        "SYSTEMROOT",
        "PATH",
    )

    def recognize(self, pixels):
        flags = ";".join(
            f"{name}={1 if os.environ.get(name) or os.environ.get(name.lower()) else 0}"
            for name in self._NAMES
        )
        line = _line(pixels)
        return [
            RawOcrLine(
                text=f"ENVPROBE:{flags}",
                confidence=0.99,
                box=line.box,
            )
        ]

    def close(self) -> None:
        return None


def make_env_probe_backend(manifest, config):
    return EnvProbeBackend()


class BreakawayProbeBackend:
    """Try to escape the Job with ``CREATE_BREAKAWAY_FROM_JOB``.

    A resulting process means the Job permitted breakaway, which would make the
    hard timeout untrustworthy. The production Job must refuse it.
    """

    engine_id = "rapidocr"
    engine_version = "3.10.0"

    def recognize(self, pixels):
        import subprocess
        import sys

        allowed = 0
        winerror = 0
        try:
            child = subprocess.Popen(
                [sys.executable, "-c", "pass"],
                creationflags=0x01000000,  # CREATE_BREAKAWAY_FROM_JOB
            )
            child.wait(timeout=20)
            allowed = 1
        except OSError as exc:
            winerror = int(getattr(exc, "winerror", 0) or 0)
        line = _line(pixels)
        return [
            RawOcrLine(
                text=f"BREAKAWAY:{allowed}:{winerror}",
                confidence=0.99,
                box=line.box,
            )
        ]

    def close(self) -> None:
        return None


def make_breakaway_probe_backend(manifest, config):
    return BreakawayProbeBackend()


def make_failing_backend(manifest, config):
    raise RuntimeError("CR29 controlled startup failure")


def make_slow_start_backend(manifest, config):
    time.sleep(300.0)
    return StallBackend()
