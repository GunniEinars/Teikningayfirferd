"""V2 durable lifecycle + complete question-ledger durability."""

from __future__ import annotations

from bim_engine.storage import Database
from bim_engine.v2_durable import (
    RUN_COMPLETED,
    RUN_ERROR,
    RUN_INSUFFICIENT,
    RUN_PAUSED,
    RUN_RUNNING,
    RUN_STOPPED,
    V2DurableRun,
)


def _run(db, run_id="run-lifecycle"):
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest="digest-1",
        snapshot_id="snapshot-1",
        orchestrator_version="test",
        requirements=[],
    )
    return durable


def _status(db, run_id="run-lifecycle"):
    return db.conn.execute(
        "SELECT status FROM v2_orchestration_runs WHERE run_id = ?", (run_id,)
    ).fetchone()["status"]


def test_lifecycle_transitions_through_running_to_truthful_terminal(tmp_path):
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    durable = _run(db)
    assert _status(db) == "planned"

    durable.begin_execution()
    assert _status(db) == RUN_RUNNING
    assert durable.finish_execution(
        execution_status="completed", engineering_complete=True
    ) == RUN_COMPLETED
    assert _status(db) == RUN_COMPLETED

    # A localized escalation pass legitimately reopens execution, then records
    # that engineering coverage is still incomplete (not a completed review).
    durable.begin_execution()
    assert _status(db) == RUN_RUNNING
    assert durable.finish_execution(
        execution_status="completed", engineering_complete=False
    ) == RUN_INSUFFICIENT
    assert _status(db) == RUN_INSUFFICIENT

    # A pass-level failure is its own truthful terminal state.
    durable.mark_run_failed("boom")
    assert _status(db) == RUN_ERROR
    db.close()


def test_pause_and_stop_are_not_overwritten_by_a_finishing_pass(tmp_path):
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    durable = _run(db)

    durable.begin_execution()
    durable.pause()
    assert durable.finish_execution(
        execution_status="completed", engineering_complete=True
     ) == RUN_PAUSED
    row = db.conn.execute(
        "SELECT status, paused FROM v2_orchestration_runs WHERE run_id = ?",
        ("run-lifecycle",),
    ).fetchone()
    assert row["status"] == RUN_PAUSED and int(row["paused"]) == 1

    durable.begin_execution()  # an explicit resume clears the flag
    durable.pause()
    durable.stop()  # a later stop supersedes the pause
    assert durable.finish_execution(
        execution_status="completed", engineering_complete=False
    ) == RUN_STOPPED
    row = db.conn.execute(
        "SELECT status, stopped, paused FROM v2_orchestration_runs WHERE run_id = ?",
        ("run-lifecycle",),
    ).fetchone()
    assert row["status"] == RUN_STOPPED
    assert int(row["stopped"]) == 1
    assert int(row["paused"]) == 0
    db.close()


def test_complete_question_set_is_durably_retrievable(tmp_path):
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    durable = _run(db)
    questions = [
        {
            "question_id": f"q-{i:03d}",
            "origin": "model_requested_followup" if i % 7 == 0 else "mandatory_evidence_gap",
            "status": "open",
            "page_uid": f"page-{i % 11}",
            "statement": f"unresolved question {i}",
            "subject_key": f"subject-{i}",
        }
        for i in range(342)
    ]
    assert durable.persist_questions(questions) == 342
    stored = durable.questions()
    assert len(stored) == 342
    assert {q["question_id"] for q in stored} == {q["question_id"] for q in questions}

    counts = durable.question_counts()
    assert counts["total"] == 342
    assert counts["open"] == 342
    assert counts["advisory"] == 49  # i % 7 == 0, i in [0, 342)
    assert counts["mandatory"] == 293

    # A replay replaces the canonical set atomically; no duplicate rows survive.
    assert durable.persist_questions(questions[:10]) == 10
    assert len(durable.questions()) == 10
    db.close()
