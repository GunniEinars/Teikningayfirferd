"""Phase 7 safety correction — crash recovery and safe resumption.

An unexpected termination of the desktop shell kills the engine child mid-run.
The engine must then be able to reconcile the interrupted work and resume
without repeating (or losing) any durably completed task. This is exercised
offline with a deterministic scripted provider as an isolated synthetic fixture:

1. a concurrent pass completes a few tasks and leaves the rest pending;
2. a *simulated hard kill* claims additional tasks (marks them ``running``) with
   no durable response, then closes the database as process death would;
3. a brand-new database connection / controller (as a fresh process) must report
   the interrupted work honestly and recover it;
4. resuming completes the run without re-executing completed work.
"""

from __future__ import annotations

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_COMPLETED,
    VIS_STATUS_FAILED,
    VIS_STATUS_INTERRUPTED,
    VIS_STATUS_STOPPED,
)
from bim_engine.storage import Database
from bim_engine.visual_controller import VisualController

from tests.test_phase7_concurrency import _controller, _responses, _setup


def test_hard_kill_recovery_preserves_completed_and_resumes_without_repeats(
    tmp_path,
) -> None:
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=8)
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=4)

    # 1. A first pass completes a bounded amount of work and leaves the rest
    #    pending (as an interrupted run does).
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=3, budget=budget)
    vrid = first.visual_run_id
    assert vc.store.task_counts(vrid).get("completed", 0) == 3

    # 2. Simulate the hard kill: the dispatcher had claimed two more tasks
    #    (marked `running`) but persisted no response for them.
    rows = vc.store.pending_tasks(vrid, limit=2)
    assert len(rows) == 2
    for row in rows:
        vc.store.claim_task(int(row["task_id"]))
    assert vc.store.task_counts(vrid).get("running", 0) == 2
    interrupted_ids = vc.store.interrupted_task_ids(vrid)
    assert len(interrupted_ids) == 2

    # Process death: drop the connection and reopen a brand-new one.
    db.close()
    db2 = Database(tmp_path / "data" / "bim_review.sqlite3")
    cfg2 = Config(data_dir=tmp_path / "data", source_root=src)
    vc2, budget2 = _controller(db2, cfg2, _responses(mapping), concurrency=4)

    # 3. The fresh process reports the interruption honestly, not as success.
    status = vc2.status(run_id, vrid)
    assert status["status"] != VIS_STATUS_COMPLETED
    assert status["task_states"]["completed"] == 3
    assert status["task_states"]["running"] == 2
    assert status["interrupted_task_count"] == 2
    assert sorted(status["interrupted_task_ids"]) == sorted(interrupted_ids)
    assert status["progress"]["resumable"] is True

    # Reconcile the interrupted tasks (no model call), preserving completed work.
    recovered = vc2.recover_interrupted(run_id, vrid)
    assert recovered["recovered"] == 2
    assert recovered["status"] == VIS_STATUS_INTERRUPTED
    assert vc2.store.task_counts(vrid).get("running", 0) == 0
    assert vc2.store.task_counts(vrid).get("completed", 0) == 3

    # 4. Resume completes the run without repeating the three completed tasks.
    resumed = vc2.run(run_id, visual_run_id=vrid, resume=True, budget=budget2)
    assert resumed.status == VIS_STATUS_COMPLETED
    assert vc2.store.task_counts(vrid).get("completed", 0) == 8

    # Exactly one provider response per task: no completed work was re-sent.
    responses = db2.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses WHERE visual_run_id = ?",
        (vrid,),
    ).fetchone()["n"]
    assert int(responses) == 8, f"expected 8 provider responses, got {responses}"
    db2.close()


def test_unexpected_visual_failure_is_persisted_as_failed(tmp_path, monkeypatch) -> None:
    """D-5: an exception after the run starts must not leave it durably running."""
    db, cfg, run_id, mapping, _src = _setup(tmp_path, n=4)
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=1)

    def _boom(*_a, **_k):
        raise RuntimeError("induced visual materialisation failure")

    monkeypatch.setattr(vc, "_materialize_discovery", _boom)
    with pytest.raises(RuntimeError, match="induced"):
        vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget)
    row = db.conn.execute(
        "SELECT status, completed_at FROM visual_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    assert row is not None
    assert row["status"] == VIS_STATUS_FAILED
    assert row["completed_at"] is None
    db.close()


def test_operator_stop_is_durably_stopped_and_resumable(tmp_path) -> None:
    """D-5: a user stop must not be persisted as a still-running/goal-less run."""
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=8)
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=2)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=3, budget=budget)
    vrid = first.visual_run_id
    db.close()

    db2 = Database(tmp_path / "data" / "bim_review.sqlite3")
    vc2, _budget2 = _controller(db2, cfg, _responses(mapping), concurrency=2)
    recovered = vc2.recover_interrupted(run_id, vrid, reason="stopped")
    assert recovered["status"] == VIS_STATUS_STOPPED
    assert recovered["reason"] == "stopped"
    status = vc2.status(run_id, vrid)
    assert status["status"] == VIS_STATUS_STOPPED
    assert status["status"] != VIS_STATUS_COMPLETED
    assert status["progress"]["resumable"] is True
    assert vc2.store.task_counts(vrid).get("pending", 0) >= 1
    db2.close()
