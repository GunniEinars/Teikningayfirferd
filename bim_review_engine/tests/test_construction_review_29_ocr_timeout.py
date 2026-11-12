"""CONSTRUCTION REVIEW-29: hard OCR inference boundary and safe recovery.

The tests use a fake backend whose ``recognize`` call is the exact boundary that
would call ONNX Runtime. One request stalls; the parent must terminate the
actual child process, reject the result, and allow a later request/region to
run. This is a controlled failure injection, not a claim that a natural ONNX
hang was reproduced.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from bim_engine.config import Config
from bim_engine.ocr_engine import (
    OCR_STATUS_COMPLETED,
    OcrErrorCode,
    OcrEngineError,
    OcrImage,
    OcrLine,
    OcrResult,
)
from bim_engine.ocr_integration import (
    MAX_ROTATION_ATTEMPTS,
    OcrRuntime,
    _PlannedRegion,
    _RegionCacheContext,
    _run_region_ocr,
    integrate_page_ocr,
)
from bim_engine.ocr_store import OcrStore
from bim_engine.profiles import get_profile, titleblock_label_lookup
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from tests._cr29_inference_backend import (
    STALL_ALWAYS_ENV,
    STALL_HARD_ENV,
    STALL_ONCE_ENV,
)
from tests._cr29_worker_support import make_isolated, make_request
from tests._stage3_fixtures import build_native_titleblock, build_raster_only, seed_pdf_run

from bim_engine.ocr_worker import _pid_alive

ENV_PROBE_BACKEND = "tests._cr29_inference_backend:make_env_probe_backend"
FAILING_BACKEND = "tests._cr29_inference_backend:make_failing_backend"
SLOW_START_BACKEND = "tests._cr29_inference_backend:make_slow_start_backend"
BREAKAWAY_BACKEND = "tests._cr29_inference_backend:make_breakaway_probe_backend"



def _teardown_engine(engine) -> None:
    try:
        engine.close()
    except Exception:
        pass


def _weak_result(request) -> OcrResult:
    clip = request.image.clip
    bbox = (clip[0] + 1.0, clip[1] + 1.0, clip[0] + 8.0, clip[1] + 8.0)
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    line = OcrLine(
        raw_text="x",
        normalized_text="x",
        polygon=polygon,
        bbox=bbox,
        pixel_polygon=polygon,
        confidence=0.10,
        line_index=0,
        orientation=request.pre_rotation_degrees,
        region_id=request.region_id,
    )
    return OcrResult(
        region_id=request.region_id,
        page_uid=request.image.page_uid,
        source_file_sha256=request.source_file_sha256,
        render_id=request.image.render_id,
        lines=(line,),
        engine="fake",
        engine_version="1.0",
        manifest_id="fake",
        model_sha256="0" * 64,
        preprocessing=request.preprocessing,
        preprocessing_version=request.preprocessing_version,
        elapsed_ms=0.1,
        image_width=int(request.image.pixels.shape[1]),
        image_height=int(request.image.pixels.shape[0]),
        rotation=request.pre_rotation_degrees,
        deskew_degrees=request.deskew_degrees,
        status=OCR_STATUS_COMPLETED,
    )


class _WeakThenTimeoutEngine:
    """First attempt is weak; every later attempt is a hard timeout."""

    engine_id = "fake"
    engine_version = "1.0"

    def __init__(self) -> None:
        self.calls: list = []
        self.closed = False

    def recognize(self, request):
        self.calls.append(request)
        if len(self.calls) >= 2:
            raise OcrEngineError(
                OcrErrorCode.INFERENCE_TIMEOUT,
                "controlled deskew timeout",
                detail={"worker_terminated": True},
            )
        return _weak_result(request)

    def close(self) -> None:
        self.closed = True


def test_hard_timeout_terminates_actual_worker_and_next_request_succeeds(
    tmp_path, monkeypatch
):
    sentinel = tmp_path / "stall.once"
    monkeypatch.setenv(STALL_ONCE_ENV, str(sentinel))
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=0.8,
        startup_timeout_s=30.0,
        max_timeouts_per_page=2,
        max_timeouts_per_run=4,
    )
    second_pid = 0
    second_child_pid = 0
    try:
        started = time.perf_counter()
        with pytest.raises(OcrEngineError) as info:
            engine.recognize(make_request(page_uid="p1", region_id="stall-region"))
        elapsed = time.perf_counter() - started
        assert info.value.code == OcrErrorCode.INFERENCE_TIMEOUT
        assert info.value.detail.get("worker_terminated") is True
        first_pid = int(info.value.detail.get("worker_pid") or 0)
        first_child_pid = int(info.value.detail.get("worker_child_pid") or 0)
        assert first_pid > 0
        assert first_child_pid > 0
        assert elapsed < 30.0
        # The timeout must have terminated the actual inference interpreter,
        # not merely the venv launcher and not merely stopped waiting.
        assert not _pid_alive(first_pid)
        assert not _pid_alive(first_child_pid)

        metrics = engine.worker_metrics()
        assert metrics["worker_starts"] == 1
        assert metrics["worker_timeouts"] == 1
        assert metrics["worker_kills"] == 1
        assert metrics["last_worker_exitcode"] is not None
        assert metrics["last_worker_child_alive"] is False

        result = engine.recognize(make_request(page_uid="p1", region_id="ok-region"))
        assert result.region_id == "ok-region"
        assert result.lines
        metrics = engine.worker_metrics()
        assert metrics["worker_starts"] == 2
        second_pid = int(metrics.get("worker_pid") or 0)
        second_child_pid = int(metrics.get("worker_child_pid") or 0)
        assert second_pid > 0 and second_pid != first_pid
        assert second_child_pid > 0 and second_child_pid != first_child_pid
        assert _pid_alive(second_pid)
        assert _pid_alive(second_child_pid)
    finally:
        _teardown_engine(engine)
    assert not _pid_alive(second_pid)
    assert not _pid_alive(second_child_pid)


def test_repeated_timeouts_are_bounded_and_do_not_retry_without_limit(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(STALL_ALWAYS_ENV, "1")
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=0.4,
        startup_timeout_s=30.0,
        max_timeouts_per_page=1,
        max_timeouts_per_run=2,
    )
    second_child_pid = 0
    try:
        with pytest.raises(OcrEngineError) as first:
            engine.recognize(make_request(page_uid="p1", region_id="r1"))
        assert first.value.code == OcrErrorCode.INFERENCE_TIMEOUT
        first_pid = int(first.value.detail.get("worker_pid") or 0)
        first_child_pid = int(first.value.detail.get("worker_child_pid") or 0)
        assert first_child_pid > 0
        assert not _pid_alive(first_child_pid)

        # The per-page cap is exhausted: no new worker is spawned for the same
        # page, so a pathological region cannot cause an unlimited restart loop.
        with pytest.raises(OcrEngineError) as second:
            engine.recognize(make_request(page_uid="p1", region_id="r2"))
        assert second.value.code == OcrErrorCode.BACKEND_UNAVAILABLE

        # A new page gets its own bounded page budget, but the run-level cap
        # still applies.
        with pytest.raises(OcrEngineError) as third:
            engine.recognize(make_request(page_uid="p2", region_id="r3"))
        assert third.value.code == OcrErrorCode.INFERENCE_TIMEOUT
        second_pid = int(third.value.detail.get("worker_pid") or 0)
        second_child_pid = int(third.value.detail.get("worker_child_pid") or 0)
        assert second_child_pid > 0
        assert not _pid_alive(second_child_pid)
        with pytest.raises(OcrEngineError) as fourth:
            engine.recognize(make_request(page_uid="p2", region_id="r4"))
        assert fourth.value.code == OcrErrorCode.BACKEND_UNAVAILABLE

        metrics = engine.worker_metrics()
        assert metrics["worker_starts"] == 2
        assert metrics["worker_timeouts"] == 2
        assert metrics["worker_kills"] == 2
        assert not _pid_alive(first_pid)
        assert not _pid_alive(first_child_pid)
        assert not _pid_alive(second_pid)
        assert not _pid_alive(second_child_pid)
    finally:
        _teardown_engine(engine)


def test_worker_exits_when_its_parent_process_is_killed(tmp_path):
    helper = Path(__file__).with_name("_cr29_parent_process.py")
    engine_root = Path(__file__).resolve().parent.parent
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(engine_root) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env.pop(STALL_ONCE_ENV, None)
    env.pop(STALL_ALWAYS_ENV, None)
    root = tmp_path / "parent"
    root.mkdir()
    process = subprocess.Popen(
        [sys.executable, str(helper), str(root)],
        cwd=str(engine_root),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    worker_pid = 0
    worker_child_pid = 0
    try:
        payload = None
        deadline = time.monotonic() + 60.0
        assert process.stdout is not None
        while time.monotonic() < deadline:
            line = process.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue
            try:
                candidate = json.loads(line)
            except ValueError:
                continue
            if isinstance(candidate, dict) and candidate.get("ok"):
                payload = candidate
                break
        assert payload is not None, "parent helper did not report its worker"
        worker_pid = int(payload.get("worker_pid") or 0)
        worker_child_pid = int(payload.get("worker_child_pid") or 0)
        assert worker_pid > 0
        assert worker_child_pid > 0
        assert _pid_alive(worker_pid)
        assert _pid_alive(worker_child_pid)

        process.kill()
        process.wait(timeout=15)
        stop_at = time.monotonic() + 20.0
        while time.monotonic() < stop_at and (
            _pid_alive(worker_pid) or _pid_alive(worker_child_pid)
        ):
            time.sleep(0.25)
        assert not _pid_alive(worker_pid), "inference worker launcher outlived its parent"
        assert not _pid_alive(worker_child_pid), "inference interpreter outlived its parent"
    finally:
        if process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        for pid in (worker_pid, worker_child_pid):
            if pid and _pid_alive(pid):
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    check=False,
                )


def _child_pids(parent_pid: int) -> list[int]:
    """Return direct child PIDs on Windows using Toolhelp, without psutil."""

    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel32.CreateToolhelp32Snapshot.argtypes = (
        wintypes.DWORD,
        wintypes.DWORD,
    )
    kernel32.Process32First.restype = wintypes.BOOL
    kernel32.Process32First.argtypes = (
        ctypes.c_void_p,
        ctypes.POINTER(PROCESSENTRY32),
    )
    kernel32.Process32Next.restype = wintypes.BOOL
    kernel32.Process32Next.argtypes = (
        ctypes.c_void_p,
        ctypes.POINTER(PROCESSENTRY32),
    )
    kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snapshot:
        return []
    children: list[int] = []
    try:
        entry = PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
        ok = kernel32.Process32First(ctypes.c_void_p(snapshot), ctypes.byref(entry))
        while ok:
            if int(entry.th32ParentProcessID) == int(parent_pid):
                children.append(int(entry.th32ProcessID))
            ok = kernel32.Process32Next(
                ctypes.c_void_p(snapshot), ctypes.byref(entry)
            )
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(snapshot))
    return children


def test_actual_interpreter_is_in_owned_job(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows process containment")
    from bim_engine.ocr_worker import _is_process_in_job

    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=30.0,
        startup_timeout_s=30.0,
    )
    try:
        result = engine.recognize(make_request(page_uid="job", region_id="probe"))
        assert result.lines
        metrics = engine.worker_metrics()
        worker = engine._worker
        assert worker is not None and worker.job is not None
        assert metrics["job_object"] is True
        assert metrics["launcher_in_job"] is True
        assert metrics["interpreter_in_job"] is True
        assert metrics["termination_authority"] == "job_object"
        assert metrics["interpreter_pid"] == metrics["worker_pid"]
        pid = int(metrics["interpreter_pid"])
        assert _is_process_in_job(pid, worker.job.handle) is True
        assert _is_process_in_job(int(metrics["worker_pid"]), worker.job.handle) is True
    finally:
        _teardown_engine(engine)


def test_worker_is_created_suspended_before_job_assignment(tmp_path, monkeypatch):
    if os.name != "nt":
        pytest.skip("Windows suspended creation")
    import bim_engine.ocr_worker as ocr_worker

    observed: dict = {}
    real_assign = ocr_worker._WindowsJob.assign

    def assign(self, pid):
        observed["pid"] = int(pid)
        observed["children_before_assign"] = _child_pids(int(pid))
        allowed = real_assign(self, pid)
        observed["assigned"] = bool(allowed)
        observed["children_after_assign"] = _child_pids(int(pid))
        return allowed

    monkeypatch.setattr(ocr_worker._WindowsJob, "assign", assign)
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=30.0,
        startup_timeout_s=30.0,
    )
    try:
        assert engine.recognize(make_request(page_uid="race", region_id="r")).lines
        assert observed.get("assigned") is True
        # The child cannot have spawned the real interpreter before assignment,
        # because it was created suspended. This is the launcher/interpreter
        # race that CR29-R2 reproduced.
        assert observed.get("children_before_assign") == []
        assert observed.get("children_after_assign") == []
    finally:
        _teardown_engine(engine)


def test_job_assignment_failure_is_fail_closed(tmp_path, monkeypatch):
    if os.name != "nt":
        pytest.skip("Windows Job containment")
    import bim_engine.ocr_worker as ocr_worker

    monkeypatch.setattr(
        ocr_worker._WindowsJob, "assign", lambda self, pid: False
    )
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=5.0,
        startup_timeout_s=5.0,
    )
    launcher_pid = 0
    try:
        with pytest.raises(OcrEngineError) as info:
            engine.recognize(make_request(page_uid="contain", region_id="r"))
        assert info.value.code == OcrErrorCode.BACKEND_UNAVAILABLE
        detail = info.value.detail or {}
        assert detail.get("phase") == "containment"
        assert detail.get("job_assigned") is False
        assert detail.get("hard_timeout_available") is False
        launcher_pid = int(detail.get("launcher_pid") or 0)
        assert launcher_pid > 0
        metrics = engine.worker_metrics()
        assert metrics["worker_starts"] == 0
        assert metrics["engine_initializations"] == 0
        assert metrics["job_object"] is False
        assert metrics["termination_authority"] == "none"
    finally:
        _teardown_engine(engine)
    assert not _pid_alive(launcher_pid)


def test_gil_holding_native_stall_is_terminated_by_the_job(tmp_path, monkeypatch):
    if os.name != "nt":
        pytest.skip("Windows Job termination")
    sentinel = tmp_path / "hard-stall.once"
    monkeypatch.setenv(STALL_ONCE_ENV, str(sentinel))
    monkeypatch.setenv(STALL_HARD_ENV, "1")
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=0.8,
        startup_timeout_s=30.0,
        max_timeouts_per_page=2,
        max_timeouts_per_run=4,
    )
    try:
        started = time.perf_counter()
        with pytest.raises(OcrEngineError) as info:
            engine.recognize(make_request(page_uid="gil", region_id="hard-stall"))
        elapsed = time.perf_counter() - started
        assert info.value.code == OcrErrorCode.INFERENCE_TIMEOUT
        detail = info.value.detail or {}
        assert detail.get("worker_terminated") is True
        assert detail.get("launcher_in_job") is True
        assert detail.get("interpreter_in_job") is True
        assert detail.get("termination_authority") == "job_object"
        child_pid = int(detail.get("worker_child_pid") or 0)
        assert child_pid > 0
        assert not _pid_alive(child_pid)
        assert elapsed < 30.0
    finally:
        _teardown_engine(engine)


def test_job_refuses_breakaway(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows Job breakaway")
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        backend_spec=BREAKAWAY_BACKEND,
        timeout_s=30.0,
        startup_timeout_s=30.0,
    )
    try:
        result = engine.recognize(make_request(page_uid="breakaway", region_id="r"))
        text = "\n".join(line.raw_text for line in result.lines)
        assert text.startswith("BREAKAWAY:")
        _, allowed, winerror = text.split(":")
        assert allowed == "0", "the worker escaped the Job with CREATE_BREAKAWAY_FROM_JOB"
        assert int(winerror) != 0
    finally:
        _teardown_engine(engine)


def test_concurrent_engines_own_independent_jobs(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows concurrent Job ownership")
    first, _scratch_a = make_isolated(
        tmp_path / "a", timeout_s=30.0, startup_timeout_s=30.0
    )
    second, _scratch_b = make_isolated(
        tmp_path / "b", timeout_s=30.0, startup_timeout_s=30.0
    )
    first_pid = second_pid = 0
    try:
        assert first.recognize(make_request(page_uid="a", region_id="a")).lines
        assert second.recognize(make_request(page_uid="b", region_id="b")).lines
        first_pid = int(first.worker_metrics().get("interpreter_pid") or 0)
        second_pid = int(second.worker_metrics().get("interpreter_pid") or 0)
        assert first_pid > 0 and second_pid > 0 and first_pid != second_pid
        assert first._worker.job.handle != second._worker.job.handle
        # Killing engine A's worker must not affect engine B's worker.
        first.close()
        assert not _pid_alive(first_pid)
        assert _pid_alive(second_pid)
        assert second.recognize(make_request(page_uid="b", region_id="b2")).lines
    finally:
        _teardown_engine(first)
        _teardown_engine(second)
    assert not _pid_alive(first_pid)
    assert not _pid_alive(second_pid)


def test_secret_values_do_not_appear_in_errors_or_scratch(tmp_path, monkeypatch):
    secret = "cr29-dynamic-credential-value-0123456789"
    for name in (
        "MY_PROVIDER_CREDENTIAL",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "MY_PROVIDER_AUTH",
        "AWS_ACCESS_KEY_ID",
    ):
        monkeypatch.setenv(name, secret)
    engine, scratch = make_isolated(
        tmp_path / "iso",
        backend_spec=FAILING_BACKEND,
        timeout_s=1.0,
        startup_timeout_s=5.0,
        max_timeouts_per_page=1,
        max_timeouts_per_run=2,
    )
    try:
        with pytest.raises(OcrEngineError) as info:
            engine.recognize(make_request(page_uid="leak", region_id="r"))
        blob = json.dumps(info.value.to_dict(), ensure_ascii=False)
        for entry in scratch.glob("*"):
            if entry.is_file():
                blob += "\n" + entry.read_text(encoding="utf-8", errors="replace")
        assert secret not in blob
    finally:
        _teardown_engine(engine)


def test_win32_handle_prototypes_are_pointer_sized():
    if os.name != "nt":
        pytest.skip("Windows handle prototypes")
    import ctypes

    from bim_engine.ocr_worker import _kernel32

    kernel32 = _kernel32()
    assert kernel32.OpenProcess.restype is ctypes.c_void_p
    assert kernel32.CreateJobObjectW.restype is ctypes.c_void_p
    assert kernel32.OpenThread.restype is ctypes.c_void_p
    assert kernel32.CloseHandle.argtypes[0] is ctypes.c_void_p
    assert kernel32.WaitForSingleObject.argtypes[0] is ctypes.c_void_p
    assert kernel32.IsProcessInJob.argtypes[0] is ctypes.c_void_p


def _config(tmp_path) -> Config:
    cfg = Config(

        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_max_regions=8,
        ocr_max_tiles=8,
        ocr_inference_timeout_s=1.0,
        ocr_inference_max_timeouts_per_page=2,
        ocr_inference_max_timeouts_per_run=4,
    )
    cfg.ensure_dirs()
    return cfg


def test_page_timeout_withholds_one_region_and_a_later_region_still_runs(
    tmp_path, monkeypatch
):
    # A raster-only page is planned as bounded tiles. The first inference stalls;
    # a later tile must still be inspected by a fresh worker.
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    sentinel = tmp_path / "stall.once"
    monkeypatch.setenv(STALL_ONCE_ENV, str(sentinel))
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine, _scratch = make_isolated(
            tmp_path / "iso",
            timeout_s=1.0,
            startup_timeout_s=30.0,
            max_timeouts_per_page=2,
            max_timeouts_per_run=4,
        )
        runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        try:
            db.add_event(run_id, "cr29_test_marker", "human history must survive")
            outcome = integrate_page_ocr(
                db,
                cfg,
                run_id,
                puid,
                runtime=runtime,
            )
            assert outcome.executed is True
            assert outcome.inference_timeouts == 1
            assert outcome.completeness.page_status != "fully_analyzed"
            assert any(
                "hard wall-clock budget" in reason
                for reason in outcome.completeness.reasons
            )
            statuses = runtime.store.region_status_counts(puid)
            assert statuses.get("failed", 0) >= 1
            assert statuses.get("completed", 0) >= 1
            assert outcome.observations

            # The user-facing projection must carry the limitation, not just
            # the internal outcome object.
            contract = build_review_contract(db, run_id)
            contract_text = json.dumps(contract, ensure_ascii=False)
            assert "hard wall-clock budget" in contract_text

            run = db.conn.execute(
                "SELECT status, error FROM ocr_runs WHERE page_uid = ? "
                "ORDER BY started_at DESC LIMIT 1",
                (puid,),
            ).fetchone()
            assert run is not None
            assert run["status"] in ("completed", "interrupted")
            assert "inference" in str(run["error"] or "").lower()

            failed_rows = db.conn.execute(
                "SELECT region_key FROM ocr_regions WHERE page_uid = ? AND status = 'failed'",
                (puid,),
            ).fetchall()
            assert failed_rows
            failed_keys = {str(row["region_key"]) for row in failed_rows}

            # A rerun with a non-stalling backend retries the withheld region
            # and keeps the already-committed evidence and human event.
            monkeypatch.delenv(STALL_ONCE_ENV, raising=False)
            rerun = integrate_page_ocr(
                db,
                cfg,
                run_id,
                puid,
                runtime=runtime,
            )
            assert rerun.inference_timeouts == 0
            statuses = runtime.store.region_status_counts(puid)
            assert statuses.get("failed", 0) == 0
            for key in failed_keys:
                row = db.conn.execute(
                    "SELECT status FROM ocr_regions WHERE page_uid = ? AND region_key = ?",
                    (puid, key),
                ).fetchone()
                assert row is not None and str(row["status"]) != "failed"
            events = db.get_events(run_id)
            assert any(
                str(row["kind"]) == "cr29_test_marker"
                and "human history" in str(row["detail"])
                for row in events
            )
        finally:
            _teardown_engine(engine)


def test_source_change_after_timeout_is_refused_without_stale_writes(
    tmp_path, monkeypatch
):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    sentinel = tmp_path / "stall.once"
    monkeypatch.setenv(STALL_ONCE_ENV, str(sentinel))
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine, _scratch = make_isolated(
            tmp_path / "iso",
            timeout_s=0.8,
            startup_timeout_s=30.0,
            max_timeouts_per_page=2,
            max_timeouts_per_run=4,
        )
        runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        try:
            first = integrate_page_ocr(
                db,
                cfg,
                run_id,
                puid,
                runtime=runtime,
            )
            # The page budget is 2, so a slow environment may surface a second
            # timed-out region. The contract this test proves is that the page
            # was interrupted by a timeout and that a later source change is
            # refused without stale writes; the exact count must stay inside
            # the configured per-page cap.
            assert 1 <= first.inference_timeouts <= 2
            old_hash = db.conn.execute(
                "SELECT source_file_sha256 FROM ocr_regions WHERE page_uid = ? LIMIT 1",
                (puid,),
            ).fetchone()["source_file_sha256"]
            observations_before = db.conn.execute(
                "SELECT COUNT(*) AS n FROM ocr_lines WHERE page_uid = ?",
                (puid,),
            ).fetchone()["n"]

            # A genuinely changed source invalidates the interrupted OCR work.
            with open(pdf, "ab") as handle:
                handle.write(b"\n%CR29 source changed after an interrupted OCR\n")
            monkeypatch.delenv(STALL_ONCE_ENV, raising=False)
            second = integrate_page_ocr(
                db,
                cfg,
                run_id,
                puid,
                runtime=runtime,
            )
            assert second.executed is False
            assert any(
                "source" in str(err).lower()
                and (
                    "changed" in str(err).lower()
                    or "not verified" in str(err).lower()
                    or "mismatch" in str(err).lower()
                )
                for err in second.errors
            )
            observations_after = db.conn.execute(
                "SELECT COUNT(*) AS n FROM ocr_lines WHERE page_uid = ?",
                (puid,),
            ).fetchone()["n"]
            assert observations_after == observations_before
            hashes = {
                str(row["source_file_sha256"])
                for row in db.conn.execute(
                    "SELECT source_file_sha256 FROM ocr_regions WHERE page_uid = ?",
                    (puid,),
                )
            }
            assert old_hash in hashes
        finally:
            _teardown_engine(engine)


def test_native_fast_path_does_not_start_the_inference_worker(tmp_path):
    width, height = 842.0, 1191.0
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf", number="A-101", width=width, height=height
    )
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine, _scratch = make_isolated(
            tmp_path / "iso",
            timeout_s=5.0,
            startup_timeout_s=30.0,
        )
        runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        try:
            outcome = integrate_page_ocr(
                db,
                cfg,
                run_id,
                puid,
                runtime=runtime,
            )
            assert outcome.executed is False
            assert runtime.inferences == 0
            metrics = engine.worker_metrics()
            assert metrics["worker_starts"] == 0
            assert metrics["worker_pid"] is None
        finally:
            _teardown_engine(engine)



def test_worker_environment_removes_provider_secrets(tmp_path, monkeypatch):
    secret_names = (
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
    )
    for name in secret_names:
        monkeypatch.setenv(name, "cr29-secret-value-0123456789")
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        backend_spec=ENV_PROBE_BACKEND,
        timeout_s=30.0,
        startup_timeout_s=30.0,
    )
    try:
        result = engine.recognize(make_request(page_uid="secrets", region_id="probe"))
        text = "\n".join(line.raw_text for line in result.lines)
        assert "ENVPROBE:" in text
        for name in secret_names:
            assert f"{name}=0" in text, name
        # The allowlisted runtime values remain available.
        assert "SYSTEMROOT=1" in text
        assert "PATH=1" in text
        # An application data root is not needed by inference.
        assert "LOCALAPPDATA=0" in text
    finally:
        _teardown_engine(engine)



def test_failed_startups_are_bounded_and_stderr_is_explicit(tmp_path):
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        backend_spec=FAILING_BACKEND,
        timeout_s=1.0,
        startup_timeout_s=5.0,
        max_timeouts_per_page=1,
        max_timeouts_per_run=2,
    )
    try:
        errors = []
        for index in range(6):
            with pytest.raises(OcrEngineError) as info:
                engine.recognize(
                    make_request(page_uid="p1", region_id=f"r{index}")
                )
            errors.append(info.value)
        assert all(
            error.code == OcrErrorCode.BACKEND_UNAVAILABLE for error in errors
        )
        assert any(
            isinstance((error.detail or {}).get("stderr"), str)
            for error in errors
        )
        metrics = engine.worker_metrics()
        assert metrics["worker_start_attempts"] == 3
        assert metrics["worker_starts"] == 0
        assert metrics["worker_crashes"] >= 3
    finally:
        _teardown_engine(engine)


def test_startup_timeout_is_public_error_and_counts_once(tmp_path):
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        backend_spec=SLOW_START_BACKEND,
        timeout_s=5.0,
        startup_timeout_s=0.5,
        max_timeouts_per_page=1,
        max_timeouts_per_run=2,
    )
    try:
        started = time.perf_counter()
        with pytest.raises(OcrEngineError) as info:
            engine.recognize(make_request(page_uid="p1", region_id="slow-start"))
        elapsed = time.perf_counter() - started
        assert info.value.code == OcrErrorCode.INFERENCE_TIMEOUT
        assert info.value.detail.get("phase") == "startup"
        assert info.value.detail.get("worker_terminated") is True
        pid = int(info.value.detail.get("worker_pid") or 0)
        assert pid > 0
        assert not _pid_alive(pid)
        metrics = engine.worker_metrics()
        assert metrics["worker_start_attempts"] == 1
        assert metrics["worker_starts"] == 0
        assert metrics["worker_timeouts"] == 1
        assert elapsed < 30.0
    finally:
        _teardown_engine(engine)


def test_deskew_timeout_retains_earlier_read_and_counts_once(tmp_path):
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
    )
    cfg.ensure_dirs()
    with Database(cfg.db_path) as db:
        db.init_schema()
        engine = _WeakThenTimeoutEngine()
        runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        image = make_request(page_uid="deskew", region_id="r").image
        entry = _PlannedRegion(
            region_key="r",
            role="body",
            bbox=(0.0, 0.0, 100.0, 100.0),
            dpi=72.0,
            preprocessing="none",
            preprocessing_version="ocr-preprocess-1",
            rotation_candidates=(0,),
            reason="cr29 deskew test",
        )
        context = _RegionCacheContext(
            keys={(0, 0.0): "k0", (0, -5.0): "k1", (0, 5.0): "k2"},
            candidates=((0, 0.0), (0, -5.0), (0, 5.0)),
            engine_id="fake",
            engine_version="1.0",
            manifest_id="fake",
            model_sha256="0" * 64,
            params_hash="cr29",
        )
        # Isolate the deskew policy from the cache-table foreign-key setup.
        runtime.store.cache_put = lambda *args, **kwargs: None
        result, error, _rotation, _deskew = _run_region_ocr(
            runtime=runtime,
            entry=entry,
            image=image,
            region_id="r",
            source_sha256="a" * 64,
            context=context,
            lookup=titleblock_label_lookup(get_profile(None)),
            rotations_override=None,
            allow_deskew=True,
            profile=get_profile(None),
            page_rotation=0,
        )
        assert result is not None and result.lines
        assert len(engine.calls) == 2
        assert runtime.inference_timeouts_total == 1
        assert runtime.inference_timeout_this_region is True
        assert "controlled deskew timeout" in (error or "")


def test_page_keeps_validated_read_and_notes_timeout(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = _WeakThenTimeoutEngine()
        runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        outcome = integrate_page_ocr(db, cfg, run_id, puid, runtime=runtime)
        assert outcome.executed is True
        assert outcome.inference_timeouts >= 1
        assert any("retained" in str(err) for err in outcome.errors)
        statuses = runtime.store.region_status_counts(puid)
        assert statuses.get("completed", 0) >= 1
        assert outcome.completeness.page_status != "fully_analyzed"


def test_same_image_is_staged_once(tmp_path):
    engine, scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=30.0,
        startup_timeout_s=30.0,
    )
    try:
        request = make_request(page_uid="staging", region_id="same")
        for _ in range(4):
            result = engine.recognize(request)
            assert result.lines
        metrics = engine.worker_metrics()
        assert metrics["staged_images"] == 1
        assert metrics["staged_reuses"] == 3
    finally:
        _teardown_engine(engine)
    assert not list(scratch.glob("request-*.npy"))


def test_missing_direct_base_interpreter_fails_closed_without_worker(
    tmp_path, monkeypatch
):
    """CR30 F1: never silently fall back to the venv/Store redirector."""

    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=5.0,
        startup_timeout_s=10.0,
    )
    missing_base = tmp_path / "no-base-prefix"
    missing_base.mkdir()
    venv_prefix = tmp_path / "venv-prefix"
    venv_prefix.mkdir()
    monkeypatch.setattr(sys, "base_prefix", str(missing_base), raising=False)
    monkeypatch.setattr(sys, "prefix", str(venv_prefix), raising=False)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    try:
        with pytest.raises(OcrEngineError) as excinfo:
            engine.recognize(make_request(page_uid="no-base"))
        assert excinfo.value.code == OcrErrorCode.BACKEND_UNAVAILABLE
        text = str(excinfo.value)
        assert "direct base interpreter" in text
        assert "redirector" in text
        metrics = engine.worker_metrics()
        assert metrics["worker_starts"] == 0
        assert metrics["worker_start_attempts"] == 1
        assert metrics["job_object"] is False
        assert metrics.get("disabled_reason")
        assert engine._worker is None
    finally:
        _teardown_engine(engine)


def test_poisoned_child_pid_cannot_terminate_unrelated_process(tmp_path):
    sentinel = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    engine, _scratch = make_isolated(
        tmp_path / "iso",
        timeout_s=5.0,
        startup_timeout_s=30.0,
    )
    actual_child_pid = 0
    try:
        result = engine.recognize(make_request(page_uid="sentinel", region_id="first"))
        assert result.lines
        metrics = engine.worker_metrics()
        actual_child_pid = int(metrics.get("worker_child_pid") or 0)
        assert actual_child_pid > 0
        assert _pid_alive(actual_child_pid)
        worker = engine._worker
        assert worker is not None
        real_creation = int(worker.interpreter_creation_time or 0)
        assert real_creation > 0
        # CR30 F4: poison the *actual termination authority* (interpreter_pid)
        # while retaining the real interpreter's creation token. The guarded
        # fallback must open a handle to the sentinel, see a mismatched
        # creation-time identity, and refuse to terminate it. Poisoning only the
        # unused ``child_pid`` mirror never exercised that path.
        worker.child_pid = int(sentinel.pid)
        worker.interpreter_pid = int(sentinel.pid)
        worker.interpreter_creation_time = real_creation
        worker.interpreter_image_path = None
        engine.close()
        assert _pid_alive(int(sentinel.pid))
        assert not _pid_alive(actual_child_pid)
        assert engine.worker_metrics()["termination_authority"] != "job_object"
    finally:
        _teardown_engine(engine)
        if actual_child_pid and _pid_alive(actual_child_pid):
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(actual_child_pid)],
                capture_output=True,
                check=False,
            )
        if sentinel.poll() is None:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(sentinel.pid)],
                capture_output=True,
                check=False,
            )
            try:
                sentinel.wait(timeout=5)
            except subprocess.TimeoutExpired:
                sentinel.kill()



