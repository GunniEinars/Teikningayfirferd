"""Stage 4C-2 — bounded concurrent V2 worker pilot (synthetic only).

These tests exercise the *production* durable ledger, the real orchestrator, the
real renderer and the existing provider boundary.  No live provider is used and
no production data directory is touched.

The pilot is an explicit development-only execution mode.  Its central contract
is that changing the provider-dispatch worker count changes **timing only**: the
plan, requests, committed evidence, findings and accounting must remain
equivalent.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.constants import PROVIDER_SCRIPTED
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_PRODUCTION,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevError,
    WORKER_PILOT_COUNTS,
    WORKER_PILOT_STRESS_MAX,
    pilot_content_fingerprint,
    validate_worker_pilot,
    run_v2_dev_analysis,
)
from bim_engine.v2_live_pilot import LivePilotAuthorization
from bim_engine.v2_durable import (
    RUN_PAUSED,
    STATE_UNCERTAIN,
    V2DurableError,
    V2DurableRun,
)
from bim_engine.visual_controller import AnalysisControl

from tests._v2_phase5_fixtures import project_many_unreadable
from tests._v2_phase6_fixtures import project_visual_only_conflict

ENV = {
    ENV_V2_DEV: "1",
    ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir(),
}
VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "8200",
            "evidence_text": "8200 mm malikvardi",
        }
    ]
}
RESPONSES = {"native_evidence_incomplete": json.dumps(VALID_BODY)}
REPO_ROOT = Path(__file__).resolve().parents[2]
CRASH_HELPER = REPO_ROOT / "bim_review_engine" / "tools" / "v2_stage4c2_worker_crash.py"


class TrackingProvider(InstrumentedMockProvider):
    """Deterministic mock that records real in-flight overlap."""

    def __init__(self, delay_s: float = 0.03):
        super().__init__(responses=dict(RESPONSES))
        self.delay_s = delay_s
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self.delay_s:
                time.sleep(self.delay_s)
            return InstrumentedMockProvider.analyze(self, request)
        finally:
            with self._lock:
                self.active -= 1


class FakeLiveProvider(InstrumentedMockProvider):
    """A deterministic *declared-live* provider used only to test the ceiling.

    It never contacts the network.  Its purpose is to exercise the same
    authorization and accounting branches a real live provider would use.
    """

    kind = PROVIDER_SCRIPTED
    is_live = True
    requires_authorization = True


class BlockingProvider(InstrumentedMockProvider):
    """Holds in-flight calls until the test explicitly releases them."""

    def __init__(self, expected_active: int):
        super().__init__(responses=dict(RESPONSES))
        self.expected_active = expected_active
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()
        self._all_active = threading.Event()
        self.release = threading.Event()

    def analyze(self, request):
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            if self.active >= self.expected_active:
                self._all_active.set()
        try:
            if not self.release.wait(timeout=30):
                raise RuntimeError("test did not release the blocking provider")
            return InstrumentedMockProvider.analyze(self, request)
        finally:
            with self._lock:
                self.active -= 1

    def wait_for_active(self, count: int, timeout: float = 15.0) -> bool:
        return self._all_active.wait(timeout=timeout)


def _clone_db(project, destination: Path) -> tuple[Database, Config]:
    """Clone the project database *including* WAL content, preserving page ids."""
    destination.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(project.db.db_path))
    target = sqlite3.connect(str(destination / "bim_review.sqlite3"))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    config = Config(
        data_dir=destination,
        source_root=project.config.source_root,
        min_native_text_chars=project.config.min_native_text_chars,
    )
    config.ensure_dirs()
    return Database(config.db_path), config


def _run(project, *, provider, workers: int, resume: bool = False, **kwargs):
    return run_v2_dev_analysis(
        project.db,
        project.config,
        project.run_id,
        provider=provider,
        max_workers=1,
        worker_pilot=workers,
        env=ENV,
        resume=resume,
        **kwargs,
    )


def test_pilot_configuration_is_explicit_and_dev_only(tmp_path):
    config = Config(data_dir=tmp_path / "data")
    config.ensure_dirs()
    assert validate_worker_pilot(1, config=config, env={}) == 1
    assert validate_worker_pilot(1, config=config, env={ENV_V2_PRODUCTION: "1"}) == 1
    with pytest.raises(V2DevError):
        validate_worker_pilot(2, config=config, env={ENV_V2_PRODUCTION: "1"})
    with pytest.raises(V2DevError):
        validate_worker_pilot(4, config=config, env={})
    assert validate_worker_pilot(2, config=config, env=ENV) == 2
    assert validate_worker_pilot(4, config=config, env=ENV) == 4
    with pytest.raises(V2DevError):
        validate_worker_pilot(3, config=config, env=ENV)
    assert (
        validate_worker_pilot(
            3, allow_stress=True, config=config, env=ENV
        )
        == 3
    )
    with pytest.raises(V2DevError):
        validate_worker_pilot(
            WORKER_PILOT_STRESS_MAX + 1,
            allow_stress=True,
            config=config,
            env=ENV,
        )


def test_explicit_zero_negative_and_non_integer_worker_counts_are_refused(tmp_path):
    """An explicit invalid count is refused, never coerced to the default 1."""
    config = Config(data_dir=tmp_path / "data")
    config.ensure_dirs()

    # Omitted means absent, not falsy: None and the default argument both mean 1.
    assert validate_worker_pilot(None, config=config, env={}) == 1
    assert validate_worker_pilot(1, config=config, env={}) == 1

    for invalid in (0, -1, -4):
        with pytest.raises(V2DevError, match="must be >= 1"):
            validate_worker_pilot(invalid, config=config, env=ENV)

    # Strings are not parsed at this layer (the CLI uses argparse type=int), and
    # floats/booleans are not silently truncated or treated as 1/2.
    for invalid in ("2", "not-a-count", 2.0, 1.0, True, False):
        with pytest.raises(V2DevError, match="must be an integer"):
            validate_worker_pilot(invalid, config=config, env=ENV)

    # A valid explicit count still follows the existing authorization rules.
    assert validate_worker_pilot(2, config=config, env=ENV) == 2
    assert validate_worker_pilot(4, config=config, env=ENV) == 4


def test_environment_alone_does_not_select_a_worker_count(tmp_path):
    """The pilot count is never read from the environment, even when DEV is on."""
    config = Config(data_dir=tmp_path / "data")
    config.ensure_dirs()
    env = {
        **ENV,
        # Not a supported variable: proves no environment switch is consulted.
        "BIM_V2_WORKER_PILOT": "4",
        "BIM_V2_WORKER_COUNT": "4",
    }
    assert validate_worker_pilot(None, config=config, env=env) == 1
    assert validate_worker_pilot(1, config=config, env=env) == 1


def test_installed_shell_does_not_forward_the_worker_pilot_argument():
    """The installed Rust shell has no worker-pilot activation surface."""
    shell_sources = [
        REPO_ROOT / "desktop" / "src-tauri" / "src" / "commands.rs",
        REPO_ROOT / "desktop" / "src-tauri" / "src" / "jobs.rs",
    ]
    for path in shell_sources:
        text = path.read_text(encoding="utf-8")
        for token in (
            "v2-worker-pilot",
            "v2-worker-stress",
            "worker-pilot",
            "worker_pilot",
        ):
            assert token not in text, f"{path.name} unexpectedly forwards {token!r}"


def test_worker_counts_are_engineering_equivalent_and_provider_work_is_not_duplicated(
    tmp_path,
):
    """1/2/4 workers over the same cloned run persist the same engineering content."""
    project = project_many_unreadable(tmp_path / "fixture")
    results = []
    for workers in (1, 2, 4):
        db, config = _clone_db(project, tmp_path / f"clone-{workers}")
        provider = TrackingProvider()
        report = run_v2_dev_analysis(
            db,
            config,
            project.run_id,
            provider=provider,
            max_workers=1,
            worker_pilot=workers,
            env=ENV,
        )
        durable = V2DurableRun(db, project.run_id)
        results.append(
            {
                "workers": workers,
                "reported_workers": report.worker_pilot,
                "fingerprint": report.content_fingerprint,
                "findings": [f.to_dict() for f in report.findings],
                "provider_outcomes": dict(report.provider_outcomes),
                "durable_counts": dict(report.durable_counts),
                "provider_calls": provider.telemetry["calls"],
                "distinct_fingerprints": provider.telemetry["distinct_fingerprints"],
                "max_active": provider.max_active,
                "provider_rows": durable.provider_row_count(),
                "provider_requests": durable.provider_request_count(),
                "run_status": report.run_status,
            }
        )
        db.close()

    baseline = results[0]
    assert baseline["max_active"] == 1
    assert baseline["provider_calls"] == 6
    assert baseline["distinct_fingerprints"] == 6
    assert baseline["provider_rows"] == 6
    assert baseline["provider_requests"] == 6
    for row in results:
        assert row["reported_workers"] == row["workers"]
        assert row["fingerprint"] == baseline["fingerprint"]
        assert row["findings"] == baseline["findings"]
        assert row["provider_outcomes"] == baseline["provider_outcomes"]
        assert row["durable_counts"] == baseline["durable_counts"]
        assert row["provider_calls"] == 6
        assert row["distinct_fingerprints"] == 6
        assert row["provider_rows"] == 6
        assert row["provider_requests"] == 6
        assert row["run_status"] == baseline["run_status"]
        assert 1 <= row["max_active"] <= row["workers"]
    assert results[1]["max_active"] >= 2
    assert results[2]["max_active"] >= 2


def test_concurrent_request_ceiling_is_atomic(tmp_path):
    """Four simultaneous reservations cannot exceed a ceiling of two."""
    config = Config(data_dir=tmp_path / "data")
    config.ensure_dirs()
    db = Database(config.db_path)
    db.init_schema()
    run_id = "run-atomic-ceiling"
    V2DurableRun(db, run_id).plan(
        plan_digest="plan-ceiling",
        snapshot_id="snapshot-ceiling",
        orchestrator_version="test",
        requirements=[],
    )
    results: list[tuple[int, str]] = []
    lock = threading.Lock()
    barrier = threading.Barrier(4)

    def reserve(index: int) -> None:
        worker_db = Database.open_worker(config.db_path)
        try:
            worker = V2DurableRun(worker_db, run_id, ensure_schema=False)
            barrier.wait(timeout=30)
            state = worker.begin_provider_attempt(
                f"ceiling-request-{index}",
                content_key=f"ceiling-content-{index}",
                provider_live=True,
                request_ceiling=2,
                request_ceiling_baseline=0,
            )
            with lock:
                results.append((index, state))
        finally:
            worker_db.close()

    threads = [threading.Thread(target=reserve, args=(i,)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    states = sorted(state for _i, state in results)
    assert states == ["ceiling_exhausted", "ceiling_exhausted", "started", "started"]
    durable = V2DurableRun(db, run_id, ensure_schema=False)
    assert durable.live_external_attempts_experiment_wide() == 2
    db.close()


def test_concurrent_content_attempt_ceiling_is_atomic(tmp_path):
    """Four simultaneous same-content requests cannot exceed the retry budget."""
    config = Config(data_dir=tmp_path / "data")
    config.ensure_dirs()
    db = Database(config.db_path)
    db.init_schema()
    run_id = "run-atomic-content"
    V2DurableRun(db, run_id).plan(
        plan_digest="plan-content",
        snapshot_id="snapshot-content",
        orchestrator_version="test",
        requirements=[],
    )
    results: list[tuple[int, str]] = []
    lock = threading.Lock()
    barrier = threading.Barrier(4)

    def reserve(index: int) -> None:
        worker_db = Database.open_worker(config.db_path)
        try:
            worker = V2DurableRun(worker_db, run_id, ensure_schema=False)
            barrier.wait(timeout=30)
            state = worker.begin_provider_attempt(
                f"content-request-{index}",
                content_key="the-same-pixels",
                provider_live=False,
                content_attempt_ceiling=2,
            )
            with lock:
                results.append((index, state))
        finally:
            worker_db.close()

    threads = [threading.Thread(target=reserve, args=(i,)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    states = sorted(state for _i, state in results)
    assert states == ["content_exhausted", "content_exhausted", "started", "started"]
    db.close()


def test_concurrent_live_request_ceiling_is_not_overrun(tmp_path):
    project = project_many_unreadable(tmp_path / "live-ceiling")
    snapshot = build_evidence_snapshot(project.db, project.run_id)
    authorization = LivePilotAuthorization(
        pilot_id="stage4c2-ceiling",
        content_fingerprint=pilot_content_fingerprint(snapshot),
        max_requests=2,
        provider_kind=PROVIDER_SCRIPTED,
    )
    provider = FakeLiveProvider(responses=dict(RESPONSES))
    report = run_v2_dev_analysis(
        project.db,
        project.config,
        project.run_id,
        provider=provider,
        max_workers=1,
        worker_pilot=4,
        env=ENV,
        live_authorization=authorization,
    )
    assert report.provider_live is True
    assert report.live_requests == 2
    assert provider.telemetry["calls"] == 2
    assert report.provider_outcomes.get("pilot_budget_exhausted", 0) >= 1
    durable = V2DurableRun(project.db, project.run_id)
    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 2
    assert durable.provider_request_count() == 2


def test_pause_before_concurrent_dispatch_starts_no_worker_call(tmp_path):
    project = project_many_unreadable(tmp_path / "pause-before")
    control = AnalysisControl.for_run(project.config.data_dir, project.run_id)
    control.path.write_text(
        json.dumps({"action": "pause", "requested_at": "2026-10-25T00:00:00Z"}),
        encoding="utf-8",
    )
    provider = TrackingProvider(delay_s=0.0)
    report = _run(project, provider=provider, workers=4)
    assert report.paused is True
    assert report.run_status == RUN_PAUSED
    assert provider.telemetry["calls"] == 0
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.provider_row_count() == 0
    assert durable.task_counts()["running"] == 0


def test_pause_with_active_workers_settles_and_resume_reuses_committed_work(tmp_path):
    project = project_many_unreadable(tmp_path / "paused")
    blocking = BlockingProvider(expected_active=4)
    outcome: dict[str, object] = {}

    def run_first_pass() -> None:
        # A sqlite3.Connection is thread-affine.  Production runs the pass and
        # owns its connection on the same job thread; this test mirrors that by
        # opening the connection inside the worker thread.
        db = Database(project.config.db_path)
        try:
            class _ProjectView:
                pass

            view = _ProjectView()
            view.db = db
            view.config = project.config
            view.run_id = project.run_id
            outcome["report"] = _run(view, provider=blocking, workers=4)
        except BaseException as exc:  # surfaced in the test thread below
            outcome["error"] = exc
        finally:
            db.close()

    thread = threading.Thread(target=run_first_pass, name="v2-pause-test")
    thread.start()
    assert blocking.wait_for_active(4), "four workers did not become active"
    control = AnalysisControl.for_run(project.config.data_dir, project.run_id)
    control.path.write_text(
        json.dumps({"action": "pause", "requested_at": "2026-10-25T00:00:00Z"}),
        encoding="utf-8",
    )
    blocking.release.set()
    thread.join(timeout=60)
    assert not thread.is_alive()
    if "error" in outcome:
        raise outcome["error"]

    report = outcome["report"]
    assert report.paused is True
    assert report.run_status == RUN_PAUSED
    # Only the four workers that had already reserved an attempt may have called.
    assert blocking.telemetry["calls"] == 4
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.task_counts()["running"] == 0
    assert durable.provider_uncertain_count() == 0
    committed_after_pause = durable.provider_row_count()
    assert committed_after_pause == 4

    first_pass_fingerprints = {
        call.request_fingerprint for call in blocking.calls
    }
    resumed_provider = TrackingProvider(delay_s=0.0)
    resumed = _run(
        project, provider=resumed_provider, workers=2, resume=True
    )
    assert resumed.run_status != RUN_PAUSED
    durable = V2DurableRun(project.db, project.run_id)
    resumed_fingerprints = {
        call.request_fingerprint for call in resumed_provider.calls
    }
    # The four committed reads were reused; the unstarted regions (and any newly
    # justified follow-up) were dispatched once.  A committed request is never
    # repeated after the pause.
    assert resumed_fingerprints
    assert not (first_pass_fingerprints & resumed_fingerprints)
    assert len(resumed_fingerprints) >= 2
    assert (
        durable.provider_row_count()
        == committed_after_pause + len(resumed_fingerprints)
    )
    assert (
        durable.provider_request_count()
        == committed_after_pause + len(resumed_fingerprints)
    )


def test_crash_with_active_worker_reservations_recovers_without_retry(tmp_path):
    data_dir = tmp_path / "crash"
    config = Config(data_dir=data_dir)
    config.ensure_dirs()
    db = Database(config.db_path)
    db.init_schema()
    run_id = "run-concurrent-crash"
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest="plan-crash",
        snapshot_id="snapshot-crash",
        orchestrator_version="test",
        requirements=[],
    )
    durable.begin_execution()
    durable.commit_provider_result(
        "completed-before-crash",
        {
            "status": "dispatched",
            "observations": [{"text_seen": "8200"}],
            "resolved_question": True,
            "provider_live": False,
        },
    )
    db.close()

    child_env = os.environ.copy()
    child_env.update(ENV)
    completed = subprocess.run(
        [sys.executable, str(CRASH_HELPER), str(data_dir), run_id],
        capture_output=True,
        text=True,
        timeout=120,
        env=child_env,
    )
    assert completed.returncode == 0, completed.stderr
    assert "reserved" in completed.stdout

    fresh = Database(config.db_path)
    fresh.init_schema()
    recovered = V2DurableRun(fresh, run_id, ensure_schema=False)
    recovered.recover()
    assert recovered.provider_result("completed-before-crash") is not None
    assert recovered.provider_uncertain_count() == 4
    # Recovery leaves the run stopped (resumable).  A stopped run admits no new
    # external attempt before an explicit resume.
    for index in range(4):
        assert (
            recovered.begin_provider_attempt(f"crash-reservation-{index}")
            == "not_running"
        )
    recovered.resume(recovered.checkpoint())
    # After the explicit resume the recovered rows are still ``uncertain``: they
    # are never retried automatically.
    for index in range(4):
        assert (
            recovered.begin_provider_attempt(f"crash-reservation-{index}")
            == "uncertain"
        )
    accounting = recovered.provider_accounting()
    assert accounting["unresolved_uncertain_requests"] == 4
    assert accounting["external_requests"] >= 4
    assert accounting["not_dispatched_attempts"] == 0
    fresh.close()


def test_wrong_run_isolation_and_changed_source_refusal(tmp_path):
    project = project_many_unreadable(tmp_path / "isolation")
    # A first deterministic-only pass fixes the source/plan identity.
    _run(project, provider=None, workers=2)

    # The same durable tables must not answer a different run id.
    other = V2DurableRun(project.db, "run-does-not-exist", ensure_schema=False)
    with pytest.raises(V2DurableError):
        other.begin_provider_attempt("any-request")

    # Simulate a re-extraction of changed source bytes: repoint one page at a
    # different existing source file (valid FK) so the persisted source
    # fingerprint no longer matches the durable checkpoint.
    page = project.db.conn.execute(
        "SELECT page_uid, sha256 FROM pages ORDER BY page_uid LIMIT 1"
    ).fetchone()
    other = project.db.conn.execute(
        "SELECT sha256 FROM source_files WHERE sha256 != ? LIMIT 1",
        (page["sha256"],),
    ).fetchone()
    assert other is not None
    project.db.conn.execute(
        "UPDATE pages SET sha256 = ?, page_index = 999 WHERE page_uid = ?",
        (other["sha256"], page["page_uid"]),
    )
    project.db.conn.commit()
    provider = TrackingProvider()
    with pytest.raises(V2DevError) as excinfo:
        _run(project, provider=provider, workers=2, resume=True)
    assert "source evidence changed" in str(excinfo.value)
    assert provider.telemetry["calls"] == 0
