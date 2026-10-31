"""R1 regression tests: durable run liveness and stale-run reconciliation.

These exercise the production ``run_liveness`` module and the production
``ProcessingController.process`` retry path. Reconciliation must:

* never touch a run with a live worker lease;
* mark a dead/stale worker ``interrupted`` (never ``completed``);
* distinguish a clean partial job (``partial``) from an operator Stop
  (``stopped``);
* be idempotent and preserve every page/evidence/review row;
* leave a recent legacy run alone when no lease exists.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    RUN_INTERRUPTED,
    RUN_PARTIAL,
    RUN_RUNNING,
    RUN_STOPPED,
)
from bim_engine.controller import ProcessingController
from bim_engine.run_liveness import (
    LEASE_STATE_FAILED,
    LEASE_STATE_RUNNING,
    RunLease,
    lease_path,
    read_lease,
    reconcile_run_status,
)
from bim_engine.storage import Database
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run


def _new_run(tmp_path: Path, *, status: str = RUN_RUNNING, started_at: str | None = None, run_id: str = "run-r1"):
    data = tmp_path / "data"
    data.mkdir(parents=True, exist_ok=True)
    db = Database(data / "bim_review.sqlite3")
    db.init_schema()
    db.create_run(
        run_id=run_id,
        source_root=str(tmp_path / "src"),
        engine_version="test",
        min_native_text_chars=20,
    )
    db.update_run(
        run_id,
        status=status,
        started_at=started_at or datetime.now(timezone.utc).isoformat(),
    )
    return db, data, run_id


def _write_lease(data: Path, run_id: str, payload: dict) -> None:
    path = lease_path(data, run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _event_kinds(db: Database, run_id: str) -> list[str]:
    return [str(row["kind"]) for row in db.get_events(run_id)]


def test_run_lease_heartbeat_and_completion(tmp_path):
    data = tmp_path / "data"
    with RunLease(data, "run-lease", step="extract", heartbeat_seconds=0.2) as lease:
        first = read_lease(data, "run-lease")
        assert first is not None
        assert first["state"] == LEASE_STATE_RUNNING
        time.sleep(0.55)
        second = read_lease(data, "run-lease")
        assert second is not None
        assert second["heartbeat_at"] >= first["heartbeat_at"]
        assert lease.path.is_file()
    final = read_lease(data, "run-lease")
    assert final is not None
    assert final["state"] == "completed"


def test_live_worker_lease_is_never_reconciled(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    _write_lease(
        data,
        run_id,
        {
            "kind": "run_worker_lease",
            "version": "1.0.0",
            "run_id": run_id,
            "step": "extract",
            "pid": 1234,
            "host": "test-host",
            "state": LEASE_STATE_RUNNING,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "heartbeat_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="probe",
        alive=lambda pid: True, host="test-host",
    )
    assert result["changed"] is False
    assert result["reason"] == "an active worker owns this run"
    assert db.get_run(run_id)["status"] == RUN_RUNNING
    assert "run_reconciled" not in _event_kinds(db, run_id)
    db.close()


def test_dead_worker_lease_marks_interrupted_not_completed(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    _write_lease(
        data,
        run_id,
        {
            "kind": "run_worker_lease",
            "version": "1.0.0",
            "run_id": run_id,
            "step": "extract",
            "pid": 999999,
            "host": "test-host",
            "state": LEASE_STATE_RUNNING,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "heartbeat_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="probe",
        alive=lambda pid: False, host="test-host",
    )
    assert result["changed"] is True
    assert result["status"] == RUN_INTERRUPTED
    assert db.get_run(run_id)["status"] == RUN_INTERRUPTED
    assert db.get_run(run_id)["completed_at"] is None
    assert "run_reconciled" in _event_kinds(db, run_id)
    db.close()


def test_stale_heartbeat_marks_interrupted(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    _write_lease(
        data,
        run_id,
        {
            "kind": "run_worker_lease",
            "version": "1.0.0",
            "run_id": run_id,
            "step": "extract",
            "pid": 1234,
            "host": "test-host",
            "state": LEASE_STATE_RUNNING,
            "started_at": old,
            "heartbeat_at": old,
        },
    )
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="probe",
        alive=lambda pid: True, host="test-host", stale_after=90.0,
    )
    assert result["changed"] is True
    assert result["status"] == RUN_INTERRUPTED
    db.close()


@pytest.mark.parametrize(
    "outcome,expected",
    [
        ("completed", RUN_PARTIAL),
        ("stopped", RUN_STOPPED),
        ("interrupted", RUN_INTERRUPTED),
        ("failed", RUN_INTERRUPTED),
    ],
)
def test_shell_outcome_selects_truthful_status(tmp_path, outcome, expected):
    db, data, run_id = _new_run(tmp_path)
    _write_lease(
        data,
        run_id,
        {
            "kind": "run_worker_lease",
            "version": "1.0.0",
            "run_id": run_id,
            "step": "extract",
            "pid": 999999,
            "host": "test-host",
            "state": LEASE_STATE_RUNNING,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "heartbeat_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome=outcome,
        alive=lambda pid: False, host="test-host",
    )
    assert result["status"] == expected
    assert db.get_run(run_id)["status"] == expected
    db.close()


def test_recent_legacy_run_without_lease_is_left_alone(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    result = reconcile_run_status(db, run_id, data_dir=data, outcome="probe")
    assert result["changed"] is False
    assert db.get_run(run_id)["status"] == RUN_RUNNING
    db.close()


def test_old_legacy_run_without_lease_is_reconciled(tmp_path):
    old = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    db, data, run_id = _new_run(tmp_path, started_at=old)
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="probe", stale_after=90.0
    )
    assert result["changed"] is True
    assert result["status"] == RUN_INTERRUPTED
    db.close()


def test_foreign_host_is_not_reconciled(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    _write_lease(
        data,
        run_id,
        {
            "kind": "run_worker_lease",
            "version": "1.0.0",
            "run_id": run_id,
            "step": "extract",
            "pid": 1234,
            "host": "another-host",
            "state": LEASE_STATE_RUNNING,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "heartbeat_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="interrupted",
        alive=lambda pid: False, host="test-host",
    )
    assert result["changed"] is False
    assert db.get_run(run_id)["status"] == RUN_RUNNING
    db.close()


def test_reconciliation_clears_a_previous_completion_timestamp(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    db.update_run(run_id, completed_at=datetime.now(timezone.utc).isoformat())
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="interrupted",
        alive=lambda pid: False, host="test-host",
    )
    assert result["changed"] is True
    row = db.get_run(run_id)
    assert row["status"] == RUN_INTERRUPTED
    assert row["completed_at"] is None, "an interrupted run must not keep a completion timestamp"
    db.close()


def test_reconciliation_is_idempotent_and_adds_one_event(tmp_path):
    db, data, run_id = _new_run(tmp_path)
    first = reconcile_run_status(
        db, run_id, data_dir=data, outcome="interrupted",
        alive=lambda pid: False, host="test-host",
    )
    second = reconcile_run_status(
        db, run_id, data_dir=data, outcome="interrupted",
        alive=lambda pid: False, host="test-host",
    )
    assert first["changed"] is True
    assert second["changed"] is False
    assert _event_kinds(db, run_id).count("run_reconciled") == 1
    db.close()


def test_non_running_run_is_never_rewritten(tmp_path):
    db, data, run_id = _new_run(tmp_path, status="completed")
    result = reconcile_run_status(
        db, run_id, data_dir=data, outcome="interrupted",
        alive=lambda pid: False, host="test-host",
    )
    assert result["changed"] is False
    assert db.get_run(run_id)["status"] == "completed"
    db.close()


def test_interrupted_run_can_be_retried_without_duplicating_pages(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(
        db,
        tmp_path,
        [{"rel_path": "plan.pdf", "spans": title_block_spans("C50.001")}],
        run_id="run-retry",
    )
    # Simulate a worker that claimed the page and died before extraction.
    with db.transaction() as cur:
        cur.execute("UPDATE runs SET status = ? WHERE run_id = ?", (RUN_INTERRUPTED, run_id))
        cur.execute(
            "UPDATE run_pages SET status = 'pending', claimed_at = NULL, completed_at = NULL"
        )
        cur.execute("UPDATE pages SET extraction_status = 'pending'")
        cur.execute("UPDATE run_files SET status = 'pending'")
    before_pages = db.conn.execute("SELECT COUNT(*) n FROM run_pages").fetchone()["n"]
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    outcome = ProcessingController(db, cfg).process(run_id)
    after_pages = db.conn.execute("SELECT COUNT(*) n FROM run_pages").fetchone()["n"]
    assert after_pages == before_pages, "retry must never duplicate page rows"
    assert outcome.status in ("completed", "failed")
    assert db.get_run(run_id)["status"] in ("completed", "failed")
    db.close()
