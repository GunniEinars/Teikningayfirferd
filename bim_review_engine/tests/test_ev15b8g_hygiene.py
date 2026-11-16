"""EV-15B-8G: child environment allowlist and bounded start() failure paths.

Two defects found by EV-15B-8A are reproduced here without a real model or a
real child process:

* F4 — ``LocalLlamaServer.start()`` gave the local runtime the whole process
  environment, including ``DEEPSEEK_API_KEY``. The child now receives only an
  allowlist (the same rule ``ocr_worker`` applies to its inference child).
* The ``start()`` failure paths called ``stop()`` while holding the non-reentrant
  ``self._lock``, so a child that exits or never becomes ready hung the caller.

The tests intercept ``Popen`` and the readiness probe; nothing is started, no
model is read and no network call is made.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from bim_engine import local_vlm as local_vlm_module
from bim_engine.local_vlm import LocalLlamaServer, LocalVlmAssets, LocalVlmUnavailable


def _assets(tmp_path: Path) -> LocalVlmAssets:
    for name in ("model.gguf", "mmproj.gguf", "llama-server.exe"):
        (tmp_path / name).write_bytes(b"probe")
    return LocalVlmAssets(
        model_id="probe",
        revision="r1",
        quantization="q4",
        model_path=tmp_path / "model.gguf",
        model_sha256="a" * 64,
        model_bytes=5,
        mmproj_path=tmp_path / "mmproj.gguf",
        mmproj_sha256="b" * 64,
        mmproj_bytes=5,
        runtime_build="probe",
        llama_server_path=tmp_path / "llama-server.exe",
        llama_server_sha256="c" * 64,
    )


class _ExitedProcess:
    """A child that has already exited."""

    pid = 4321
    returncode = 1

    def __init__(self) -> None:
        self.terminate_calls = 0
        self.kill_calls = 0

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminate_calls += 1

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.kill_calls += 1


class _NeverReadyProcess:
    """A child that stays alive but never answers ``/health``."""

    pid = 4322

    def __init__(self) -> None:
        self.terminated = False
        self.killed = False

    def poll(self):
        return None

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.killed = True


def _intercept(monkeypatch, process, captured: dict | None = None) -> None:
    def fake_popen(_command, **kwargs):
        if captured is not None:
            captured.update(kwargs)
        return process

    def no_health(*_args, **_kwargs):
        raise OSError("no server")

    monkeypatch.setattr(local_vlm_module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(local_vlm_module.urllib.request, "urlopen", no_health)
    monkeypatch.setattr(local_vlm_module.time, "sleep", lambda _seconds: None)


def _run_bounded(server: LocalLlamaServer, timeout_s: float = 10.0) -> tuple[float, BaseException | None]:
    """Run ``start()`` in a thread and fail instead of hanging on a deadlock."""

    outcome: dict = {}

    def target() -> None:
        try:
            server.start()
        except BaseException as exc:  # noqa: BLE001 - recorded for the assertion
            outcome["error"] = exc

    started = time.monotonic()
    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(timeout_s)
    elapsed = time.monotonic() - started
    assert not worker.is_alive(), "start() did not return: the failure path blocked"
    return elapsed, outcome.get("error")


# ---------------------------------------------------------------------------
# F4 — the child environment is an allowlist
# ---------------------------------------------------------------------------


def test_local_vlm_child_environment_excludes_every_secret_name(tmp_path, monkeypatch):
    secret_names = (
        "DEEPSEEK_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "MY_PROVIDER_TOKEN",
        "SOME_OTHER_SECRET",
    )
    for name in secret_names:
        monkeypatch.setenv(name, "sk-probe-never-send")
    monkeypatch.setenv("PATH", "C:\\probe-path")
    process = _ExitedProcess()
    captured: dict = {}
    _intercept(monkeypatch, process, captured)
    server = LocalLlamaServer(assets=_assets(tmp_path), load_timeout_s=0.05)

    with pytest.raises(LocalVlmUnavailable):
        server.start()

    env = captured.get("env") or {}
    for name in secret_names:
        assert name not in env
    assert env.get("PATH") == "C:\\probe-path"


def test_local_vlm_extra_environment_cannot_add_a_secret(tmp_path, monkeypatch):
    process = _ExitedProcess()
    captured: dict = {}
    _intercept(monkeypatch, process, captured)
    server = LocalLlamaServer(
        assets=_assets(tmp_path),
        load_timeout_s=0.05,
        env={"BIM_LOCAL_VLM_PROBE": "1", "ANTHROPIC_API_KEY": "never"},
    )

    with pytest.raises(LocalVlmUnavailable):
        server.start()

    env = captured.get("env") or {}
    assert env.get("BIM_LOCAL_VLM_PROBE") == "1"
    assert "ANTHROPIC_API_KEY" not in env


def test_local_vlm_child_environment_never_copies_unlisted_names(monkeypatch):
    monkeypatch.setenv("UNLISTED_PROBE_VARIABLE", "x")
    env = local_vlm_module._server_environment()
    assert set(env) <= set(local_vlm_module._CHILD_ENV_ALLOW)
    assert "UNLISTED_PROBE_VARIABLE" not in env
    for name in env:
        assert not local_vlm_module._forbidden_env_name(name), name


# ---------------------------------------------------------------------------
# start() failure paths return instead of deadlocking
# ---------------------------------------------------------------------------


def test_start_returns_when_the_child_exits_at_once(tmp_path, monkeypatch):
    process = _ExitedProcess()
    _intercept(monkeypatch, process)
    server = LocalLlamaServer(assets=_assets(tmp_path), load_timeout_s=0.05)

    elapsed, error = _run_bounded(server)

    assert elapsed < 5.0
    assert isinstance(error, LocalVlmUnavailable)
    assert error.code == "llama_server_exited"
    assert server.pid is None
    assert process.terminate_calls == 0


def test_start_returns_when_the_child_never_becomes_ready(tmp_path, monkeypatch):
    process = _NeverReadyProcess()
    _intercept(monkeypatch, process)
    server = LocalLlamaServer(assets=_assets(tmp_path), load_timeout_s=0.05)

    elapsed, error = _run_bounded(server)

    assert elapsed < 5.0
    assert isinstance(error, LocalVlmUnavailable)
    assert error.code == "llama_server_load_timeout"
    assert server.pid is None
    assert process.terminated is True


def test_stop_after_a_failed_start_is_safe(tmp_path, monkeypatch):
    process = _ExitedProcess()
    _intercept(monkeypatch, process)
    server = LocalLlamaServer(assets=_assets(tmp_path), load_timeout_s=0.05)

    with pytest.raises(LocalVlmUnavailable):
        server.start()
    # The lock must be released and a second stop must stay a no-op.
    server.stop()
    assert not server.is_running()
    assert server.log_path is None
