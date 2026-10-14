"""V2 Phase 6 — durable task and evidence lifecycle tests (disposable DBs only).

These tests exercise the *durable lifecycle interface* on isolated, temporary
SQLite databases built from **real synthetic PDFs** through the production
extract → index path. They never touch ``%LOCALAPPDATA%`` or any installed
database, and they never call a provider.

The distinction the Phase 6 report must keep explicit: these tests prove the
tested lifecycle **interface** (identity, idempotency, crash recovery, fail-closed
resume, deterministic coverage) on disposable data. They do **not** prove
restart-durable execution of a live provider run, which remains gated.
"""

from __future__ import annotations

import pytest

from bim_engine.orchestrator import dependency_waves
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.v2_durable import (
    STATE_BLOCKED,
    STATE_CANCELLED,
    STATE_COMPLETED,
    STATE_DEFERRED,
    STATE_FAILED,
    STATE_PENDING,
    STATE_RUNNING,
    RUN_PAUSED,
    RUN_STOPPED,
    RUN_CANCELLED,
    V2_DURABLE_ENABLED,
    V2DurableError,
    V2DurableRun,
    ensure_v2_durable_schema,
)

from tests._v2_phase5_fixtures import AB, ident
from tests._pdf_fixture import drawing_pdf, run_pdf_run


@pytest.fixture()
def run(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "plan-a.pdf": lambda p: drawing_pdf(
                p, number=ident("30000"), dimensions=((AB, "7200"),)
            ),
            "plan-b.pdf": lambda p: drawing_pdf(
                p, number=ident("30100", discipline="ST"), dimensions=((AB, "7500"),)
            ),
        },
        edges=(("plan-a.pdf", "plan-b.pdf"),),
    )
    plan = plan_specialist_work(db, run_id)
    waves = dependency_waves(plan.requirements, plan.dependencies)
    level: dict[str, int] = {}
    for w in waves:
        for k in w.requirement_keys:
            level[k] = w.index
    pairs = [(level.get(r.dedupe_key(), 0), r) for r in plan.requirements]
    return db, run_id, plan, pairs


def _runtime(db, run_id, plan, pairs) -> V2DurableRun:
    rt = V2DurableRun(db, run_id)
    rt.plan(
        plan_digest=plan.fingerprint(),
        snapshot_id="snap-1",
        orchestrator_version="1.0.0",
        requirements=pairs,
    )
    return rt


def test_durable_runtime_is_off_by_default():
    assert V2_DURABLE_ENABLED is False


def test_schema_is_additive_and_does_not_change_schema_version(run):
    db, run_id, _plan, _pairs = run
    before = db.get_meta("schema_version")
    ensure_v2_durable_schema(db)
    assert db.get_meta("schema_version") == before
    # The additive tables exist but are independent of the frozen production schema.
    names = {
        r["name"]
        for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"v2_orchestration_runs", "v2_requirement_results"} <= names


def test_plan_is_idempotent(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    assert rt.plan(
        plan_digest=plan.fingerprint(), snapshot_id="snap-1",
        orchestrator_version="1.0.0", requirements=pairs,
    ) == 0
    assert rt.task_counts()[STATE_PENDING] == len(pairs)


def test_claim_is_exactly_once(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    first = rt.next_pending()
    assert first is not None
    claimed = rt.claim(first.requirement_id)
    assert claimed is not None and claimed.status == STATE_RUNNING
    # A second claim of the same task cannot succeed.
    assert rt.claim(first.requirement_id) is None


def test_commit_is_exactly_once_and_idempotent(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    task = rt.next_pending()
    rt.claim(task.requirement_id)
    fp1 = rt.commit(task.requirement_id, {"candidates": [], "note": "first"})
    # A second commit must not overwrite the committed result.
    fp2 = rt.commit(task.requirement_id, {"candidates": [], "note": "changed"})
    assert fp1 == fp2
    assert rt.results()[task.requirement_id]["note"] == "first"


def test_crash_recovery_requeues_running_without_duplicating_completed(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    done = rt.next_pending()
    rt.claim(done.requirement_id)
    rt.commit(done.requirement_id, {"ok": True})
    crash = rt.next_pending()
    rt.claim(crash.requirement_id)  # simulates a crash: claimed, never committed

    requeued = rt.recover()
    assert requeued == 1
    counts = rt.task_counts()
    assert counts[STATE_COMPLETED] == 1          # committed work untouched
    assert counts[STATE_RUNNING] == 0
    assert counts[STATE_PENDING] == len(pairs) - 1

    # Re-running the recovered task does not duplicate the committed work.
    again = rt.claim(crash.requirement_id)
    assert again is not None
    rt.commit(crash.requirement_id, {"ok": True})
    assert rt.task_counts()[STATE_COMPLETED] == 2


def test_restart_durability_across_a_new_connection(run, tmp_path):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    task = rt.next_pending()
    rt.claim(task.requirement_id)
    rt.commit(task.requirement_id, {"ok": True})
    fingerprint = rt.content_fingerprint()

    # Simulate a process restart: a brand-new Database object over the same file.
    db2 = Database(db.db_path)
    rt2 = V2DurableRun(db2, run_id)
    assert task.requirement_id in rt2.completed_ids()
    assert rt2.content_fingerprint() == fingerprint
    # Re-planning after restart inserts nothing and does not reset committed work.
    assert rt2.plan(
        plan_digest=plan.fingerprint(), snapshot_id="snap-1",
        orchestrator_version="1.0.0", requirements=pairs,
    ) == 0
    assert rt2.task_counts()[STATE_COMPLETED] == 1


def test_resume_fails_closed_on_changed_snapshot_or_plan(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    checkpoint = rt.checkpoint()

    changed_snapshot = V2DurableRun(db, run_id)
    # Simulate the canonical evidence advancing: the stored snapshot id changes.
    with db.transaction() as cur:
        cur.execute(
            "UPDATE v2_orchestration_runs SET snapshot_id = 'snap-2' WHERE run_id = ?",
            (run_id,),
        )
    with pytest.raises(V2DurableError):
        changed_snapshot.resume(checkpoint)

    # Restore the snapshot but change the plan digest.
    with db.transaction() as cur:
        cur.execute(
            "UPDATE v2_orchestration_runs SET snapshot_id = 'snap-1', "
            "plan_digest = 'other-plan' WHERE run_id = ?",
            (run_id,),
        )
    with pytest.raises(V2DurableError):
        changed_snapshot.resume(checkpoint)


def test_resume_fails_closed_on_incompatible_lifecycle_version(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    checkpoint = rt.checkpoint()
    incompatible = V2DurableRun(db, run_id, lifecycle_version="2.0.0")
    with pytest.raises(V2DurableError):
        incompatible.resume(checkpoint)


def test_pause_stop_and_resume_semantics(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    done = rt.next_pending()
    rt.claim(done.requirement_id)
    rt.commit(done.requirement_id, {"ok": True})
    checkpoint = rt.checkpoint()

    rt.pause()
    assert rt.checkpoint().status == RUN_PAUSED
    # Resume re-derives unfinished work but keeps committed work.
    result = rt.resume(checkpoint)
    assert result["completed"] == (done.requirement_id,)
    assert rt.checkpoint().status != RUN_PAUSED

    # A stop is non-destructive: unfinished work is re-queued as pending and can
    # still be completed after a resume (nothing is stranded).
    rt.claim(rt.next_pending().requirement_id)
    rt.stop()
    assert rt.checkpoint().status == RUN_STOPPED
    counts = rt.task_counts()
    assert counts[STATE_COMPLETED] == 1          # committed work preserved
    assert counts[STATE_CANCELLED] == 0          # stop never cancels
    assert counts[STATE_PENDING] == len(pairs) - 1  # in-flight reset to pending
    rt.resume(rt.checkpoint())
    assert rt.next_pending() is not None


def test_cancel_is_terminal_and_not_committable(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    committed = rt.next_pending()
    rt.claim(committed.requirement_id)
    rt.commit(committed.requirement_id, {"ok": True})
    rt.cancel()
    counts = rt.task_counts()
    assert counts[STATE_COMPLETED] == 1
    assert counts[STATE_CANCELLED] == len(pairs) - 1
    # A cancelled task can never be committed afterwards (fail closed).
    cancelled = next(
        c["requirement_id"] for c in rt.coverage() if c["status"] == STATE_CANCELLED
    )
    with pytest.raises(V2DurableError):
        rt.commit(cancelled, {"late": True})


def test_committed_result_cannot_be_demoted_by_a_late_terminal_marker(run):
    """Regression (review C D1): a completed row is immutable."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    task = rt.next_pending()
    rt.claim(task.requirement_id)
    fp1 = rt.commit(task.requirement_id, {"v": 1})
    # A late failure/block/defer must not demote the committed row.
    for marker in (rt.mark_failed, rt.mark_blocked, rt.defer):
        with pytest.raises(V2DurableError):
            marker(task.requirement_id, "late")
    assert rt.task_counts()[STATE_COMPLETED] == 1
    fp2 = rt.commit(task.requirement_id, {"v": 2})
    assert fp1 == fp2
    assert rt.results()[task.requirement_id] == {"v": 1}


def test_replan_with_a_changed_digest_fails_closed(run):
    """Regression (review C D4): a changed plan cannot orphan committed work."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    task = rt.next_pending()
    rt.claim(task.requirement_id)
    rt.commit(task.requirement_id, {"ok": True})
    with pytest.raises(V2DurableError):
        rt.plan(
            plan_digest="different", snapshot_id="snap-1",
            orchestrator_version="1.0.0", requirements=pairs,
        )
    with pytest.raises(V2DurableError):
        rt.plan(
            plan_digest=plan.fingerprint(), snapshot_id="different",
            orchestrator_version="1.0.0", requirements=pairs,
        )
    # The original committed work is intact.
    assert rt.task_counts()[STATE_COMPLETED] == 1


def test_durable_operations_are_run_scoped(tmp_path):
    """Regression (review C D5): two runs cannot contaminate one another."""
    from bim_engine.config import Config
    from bim_engine.storage import Database

    cfg = Config(data_dir=tmp_path / "d", source_root=tmp_path / "s")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()

    class _Req:
        def __init__(self, rid):
            self.requirement_id = rid
            self.skill_id = "s"
            self.skill_version = "1.0.0"

    run1 = V2DurableRun(db, "run-1")
    run1.plan(plan_digest="D", snapshot_id="S", orchestrator_version="1",
              requirements=[(0, _Req("R0"))])
    run2 = V2DurableRun(db, "run-2")
    run2.plan(plan_digest="D", snapshot_id="S", orchestrator_version="1",
              requirements=[(0, _Req("R0"))])
    # Both runs own their own row (run-scoped identity).
    assert run1.task_counts()[STATE_PENDING] == 1
    assert run2.task_counts()[STATE_PENDING] == 1
    run1.claim("R0")
    run1.commit("R0", {"by": "run-1"})
    # run-2's identical-id row is untouched by run-1's commit.
    assert run2.task_counts()[STATE_PENDING] == 1
    assert run2.task_counts()[STATE_COMPLETED] == 0
    assert run2.results() == {}
    run2.claim("R0")
    run2.commit("R0", {"by": "run-2"})
    assert run1.results()["R0"] == {"by": "run-1"}
    assert run2.results()["R0"] == {"by": "run-2"}


def test_explicit_failed_and_deferred_states_keep_coverage_unsatisfied(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    a = rt.next_pending()
    rt.claim(a.requirement_id)
    rt.mark_failed(a.requirement_id, "boom")
    b = rt.next_pending()
    rt.claim(b.requirement_id)
    rt.defer(b.requirement_id, "needs more evidence")

    coverage = {c["requirement_id"]: c for c in rt.coverage()}
    assert coverage[a.requirement_id]["status"] == STATE_FAILED
    assert coverage[a.requirement_id]["satisfied"] is False
    assert coverage[b.requirement_id]["status"] == STATE_DEFERRED
    assert coverage[b.requirement_id]["satisfied"] is False


def test_coverage_reconstruction_is_deterministic_and_content_stable(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    # Commit every task out of order; coverage/content must be order-independent.
    tasks = []
    while True:
        t = rt.next_pending()
        if t is None:
            break
        rt.claim(t.requirement_id)
        tasks.append(t.requirement_id)
    for rid in reversed(tasks):
        rt.commit(rid, {"rid": rid})
    first = rt.content_fingerprint()
    second = rt.content_fingerprint()
    assert first == second
    assert all(c["satisfied"] for c in rt.coverage())


def test_provider_result_is_idempotent_no_duplicate_work(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    assert rt.provider_result("req-fp-1") is None
    rt.commit_provider_result("req-fp-1", {"observations": [{"text": "7200"}]})
    stored = rt.provider_result("req-fp-1")
    assert stored == {"observations": [{"text": "7200"}]}
    # A second identical dispatch result is not re-applied.
    fp = rt.commit_provider_result("req-fp-1", {"observations": [{"text": "9999"}]})
    assert rt.provider_result("req-fp-1")["observations"][0]["text"] == "7200"
    assert fp  # a stable fingerprint is returned


def test_committing_an_unknown_requirement_fails_closed(run):
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    with pytest.raises(V2DurableError):
        rt.commit("does-not-exist", {"ok": True})


# ---------------------------------------------------------------------------
# Regression (Phase 6 final review): terminal cancel, resume, version, retry
# ---------------------------------------------------------------------------


def test_cancel_cancels_every_unfinished_task_including_failed_and_blocked(run):
    """A terminal ``cancel()`` must cover *all* unfinished work, not only
    pending/running/deferred: a leftover ``failed``/``blocked`` task must not stay
    committable (which would let a cancelled run be silently completed)."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    a = rt.next_pending(); rt.claim(a.requirement_id)
    rt.mark_failed(a.requirement_id, "boom")
    b = rt.next_pending(); rt.claim(b.requirement_id)
    rt.mark_blocked(b.requirement_id, "missing evidence")
    c = rt.next_pending(); rt.claim(c.requirement_id)
    rt.defer(c.requirement_id, "needs more")

    rt.cancel()
    counts = rt.task_counts()
    assert counts[STATE_FAILED] == 0
    assert counts[STATE_BLOCKED] == 0
    assert counts[STATE_DEFERRED] == 0
    assert counts[STATE_CANCELLED] == len(pairs)
    for rid in (a.requirement_id, b.requirement_id, c.requirement_id):
        with pytest.raises(V2DurableError):
            rt.commit(rid, {"late": True})


def test_resume_refuses_a_terminally_cancelled_run(run):
    """``cancel()`` is a terminal abandon: a cancelled run can never be resumed."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    done = rt.next_pending(); rt.claim(done.requirement_id)
    rt.commit(done.requirement_id, {"ok": True})
    checkpoint = rt.checkpoint()
    rt.cancel()
    with pytest.raises(V2DurableError):
        rt.resume(checkpoint)


def test_lifecycle_version_mismatch_fails_closed_on_claim_and_commit(run):
    """A runtime constructed with a different lifecycle version must not claim or
    commit into another version's run."""
    db, run_id, plan, pairs = run
    _runtime(db, run_id, plan, pairs)  # planned at the default lifecycle version
    foreign = V2DurableRun(db, run_id, lifecycle_version="9.9.9")
    rid = pairs[0][1].requirement_id
    with pytest.raises(V2DurableError):
        foreign.claim(rid)
    with pytest.raises(V2DurableError):
        foreign.commit(rid, {"ok": True})


def test_failed_task_is_reclaimable_for_retry(run):
    """``next_pending(include_failed=True)`` returns a task the claim path can
    actually re-claim, so a transient failure is retryable (not stranded)."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    t = rt.next_pending()
    rt.claim(t.requirement_id)
    rt.mark_failed(t.requirement_id, "transient")
    failed = rt.next_pending(include_failed=True)
    assert failed is not None and failed.requirement_id == t.requirement_id
    assert failed.status == STATE_FAILED
    reclaimed = rt.claim(failed.requirement_id)
    assert reclaimed is not None and reclaimed.status == STATE_RUNNING
    rt.commit(failed.requirement_id, {"ok": True})
    assert rt.task_counts()[STATE_COMPLETED] == 1


# ---------------------------------------------------------------------------
# Regression (final acceptance review): a terminally cancelled run accepts no
# new work at all, and its terminal status can never be reopened.
# ---------------------------------------------------------------------------


def test_cancelled_run_refuses_new_provider_work(run):
    """A cancelled run must accept no *new* work: a provider result/attempt
    inserted after ``cancel()`` previously committed, silently completing a
    cancelled run."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    rt.cancel()
    with pytest.raises(V2DurableError):
        rt.commit_provider_result("late-provider-fp", {"observations": [{"text": "7200"}]})
    with pytest.raises(V2DurableError):
        rt.record_provider_attempt("late-provider-fp", {"status": "unusable"})
    # No such work is even offered, and no row leaked into the run.
    assert rt.next_pending(include_failed=True) is None
    assert rt.task_counts()[STATE_COMPLETED] == 0
    assert rt.task_counts()[STATE_FAILED] == 0
    assert rt.provider_result("late-provider-fp") is None


def test_stop_and_pause_cannot_reopen_a_cancelled_run(run):
    """``stop()``/``pause()`` must not overwrite a terminal ``cancelled`` run
    status (which previously re-enabled ``resume()``)."""
    db, run_id, plan, pairs = run
    rt = _runtime(db, run_id, plan, pairs)
    rt.cancel()
    checkpoint = rt.checkpoint()
    for action in (rt.stop, rt.pause):
        with pytest.raises(V2DurableError):
            action()
    assert rt.checkpoint().status == RUN_CANCELLED
    with pytest.raises(V2DurableError):
        rt.resume(checkpoint)


def test_foreign_lifecycle_version_cannot_inspect_a_run(run):
    """Public reads (``checkpoint()``) fail closed on a lifecycle-version
    mismatch, like ``claim()``/``commit()`` already did."""
    db, run_id, plan, pairs = run
    _runtime(db, run_id, plan, pairs)
    foreign = V2DurableRun(db, run_id, lifecycle_version="9.9.9")
    with pytest.raises(V2DurableError):
        foreign.checkpoint()


def test_provider_rows_record_the_runtime_lifecycle_version(run):
    """A provider row is stamped with the runtime's lifecycle version, not the
    module default, so provenance is consistent with the run."""
    from bim_engine.v2_durable import _provider_requirement_id

    db, run_id, _plan, _pairs = run
    rt = V2DurableRun(db, run_id, lifecycle_version="2.0.0")
    rt.plan(plan_digest="d", snapshot_id="s", orchestrator_version="1", requirements=[])
    rt.commit_provider_result("fp", {"ok": True})
    rid = _provider_requirement_id("fp")
    row = db.conn.execute(
        "SELECT skill_version FROM v2_requirement_results WHERE run_id = ? "
        "AND requirement_id = ?",
        (run_id, rid),
    ).fetchone()
    assert row["skill_version"] == "2.0.0"


def test_concurrent_cancel_cannot_be_raced_by_resume(run):
    """Regression (final acceptance review): ``resume()`` reads the run state,
    checks it and writes inside ONE transaction, so a concurrent ``cancel()``
    cannot slip into the read->write window and resurrect a cancelled run. Whatever
    the interleaving, the run ends terminally cancelled and accepts no new work."""
    import threading

    db, _run_id, plan, pairs = run
    db_path = db.db_path

    def _race(i: int) -> None:
        rid = f"run-race-{i}"
        rt = V2DurableRun(db, rid)
        rt.plan(plan_digest=plan.fingerprint(), snapshot_id="snap-1",
                orchestrator_version="1.0.0", requirements=pairs)
        checkpoint = rt.checkpoint()
        barrier = threading.Barrier(2)
        errors: list[str] = []

        def do_resume() -> None:
            conn = Database(db_path)
            try:
                local = V2DurableRun(conn, rid)
                barrier.wait()
                try:
                    local.resume(checkpoint)
                except V2DurableError:
                    pass
            except Exception as exc:  # pragma: no cover - diagnostic
                errors.append(repr(exc))
            finally:
                conn.close()

        def do_cancel() -> None:
            conn = Database(db_path)
            try:
                local = V2DurableRun(conn, rid)
                barrier.wait()
                local.cancel()
            except Exception as exc:  # pragma: no cover - diagnostic
                errors.append(repr(exc))
            finally:
                conn.close()

        t1 = threading.Thread(target=do_resume)
        t2 = threading.Thread(target=do_cancel)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        assert not errors, errors
        # Terminally cancelled regardless of who won the race...
        assert rt.checkpoint().status == RUN_CANCELLED
        # ...and no new work can enter it afterwards.
        with pytest.raises(V2DurableError):
            rt.commit_provider_result(f"late-{i}", {"ok": True})

    for i in range(25):
        _race(i)



