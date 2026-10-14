"""V2 Phase 5 — lifecycle integration boundary.

The boundary adds no durable V2 runtime (no queue, no second scheduler). It
reuses the authoritative run/task database and the deterministic orchestrator.
These tests exercise the boundaries actually implemented: pause/resume
(re-derivation with fail-closed source/version checks), stop (cooperative
cancellation), idempotence, partial failure, snapshot consistency, progress
reporting and the no-provider/no-write guarantees — all on disposable databases.
"""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest

from bim_engine.v2_lifecycle import (
    V2_LIFECYCLE_ENABLED,
    V2LifecycleError,
    V2RunBoundary,
)
from tests import _v2_phase5_fixtures as fx


def test_lifecycle_boundary_is_off_by_default():
    assert V2_LIFECYCLE_ENABLED is False


def test_freeze_execute_checkpoint_resume_is_idempotent(tmp_path):
    """Pause/resume by re-derivation must reproduce the identical analysis."""
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    execution = boundary.execute()
    checkpoint = boundary.checkpoint(execution)
    assert checkpoint.snapshot_id and checkpoint.plan_digest
    assert checkpoint.provider_requests == 0

    resumed = boundary.resume(checkpoint)
    assert resumed.content_fingerprint() == checkpoint.content_fingerprint
    # Coverage and candidates are reproduced, not recomputed differently.
    assert resumed.coverage == execution.coverage
    assert resumed.synthesis.fingerprint() == execution.synthesis.fingerprint()


def test_progress_reporting_is_available_without_persistence(tmp_path):
    project = fx.project_many_unreadable(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    execution = boundary.execute()
    status = boundary.status(execution)
    assert status["run_id"] == project.run_id
    assert status["open_question_ids"]
    assert status["coverage"]
    assert status["provider_requests"] == 0
    assert status["running"] is False


def test_resume_fails_closed_when_source_evidence_changes(tmp_path):
    """A changed source must never be silently folded into a resume."""
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    checkpoint = boundary.checkpoint(boundary.execute())

    # Mutate the authoritative canonical evidence (a disposable test database).
    page_uid = project.mapping["plan-a.pdf"]
    project.db.conn.execute(
        "UPDATE text_spans SET text = text || '9' "
        "WHERE page_uid = ? AND span_id = (SELECT MIN(span_id) FROM text_spans "
        "WHERE page_uid = ?)",
        (page_uid, page_uid),
    )
    project.db.conn.commit()

    with pytest.raises(V2LifecycleError, match="source evidence changed"):
        boundary.resume(checkpoint)


def test_resume_fails_closed_on_incompatible_lifecycle_version(tmp_path):
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    checkpoint = boundary.checkpoint(boundary.execute())
    with pytest.raises(V2LifecycleError, match="lifecycle"):
        boundary.resume(replace(checkpoint, lifecycle_version="0.0.1"))


def test_resume_fails_closed_when_plan_inputs_change(tmp_path):
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    checkpoint = boundary.checkpoint(boundary.execute())
    with pytest.raises(V2LifecycleError, match="plan changed"):
        boundary.resume(replace(checkpoint, plan_digest="not-the-plan"))


def test_stop_cancels_before_any_task_runs(tmp_path):
    """A stop before execution cooperatively cancels; nothing is reported done."""
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    boundary.stop()
    execution = boundary.execute()
    assert execution.status == "cancelled"
    assert execution.synthesis.candidates == ()
    # A cancelled run never reports a scope complete.
    assert not any(c.completeness == "complete" for c in execution.coverage)


def test_resume_after_stop_still_verifies_reproducibility(tmp_path):
    """Adversarial review C3: a prior stop() must not let resume skip the
    byte-reproducibility guarantee. Resume re-derives with a fresh event and
    returns the identical completed analysis."""
    project = fx.project_clean_plans(tmp_path)
    boundary = V2RunBoundary(project.db, project.run_id)
    checkpoint = boundary.checkpoint(boundary.execute())
    boundary.stop()
    resumed = boundary.resume(checkpoint)
    assert resumed.status != "cancelled"
    assert resumed.content_fingerprint() == checkpoint.content_fingerprint


def test_partial_failure_is_surfaced_and_coverage_stays_incomplete(tmp_path, monkeypatch):
    """A failed specialist is isolated; dependents are blocked; coverage is not
    reported complete."""
    import bim_engine.orchestrator as orch

    project = fx.project_clean_plans(tmp_path)
    real = orch.execute_single_requirement

    def boom(db, *, run_id, collection, graph, requirement, availability, analysis,
             prior_contradictions=()):
        if requirement.skill_id == "dimension_consistency":
            raise RuntimeError("synthetic worker failure")
        return real(
            db, run_id=run_id, collection=collection, graph=graph,
            requirement=requirement, availability=availability, analysis=analysis,
            prior_contradictions=prior_contradictions,
        )

    monkeypatch.setattr(orch, "execute_single_requirement", boom)
    boundary = V2RunBoundary(project.db, project.run_id)
    execution = boundary.execute(max_workers=4)
    assert execution.status == "error"
    assert any(r.status == "error" for r in execution.results)
    assert execution.synthesis.candidates == ()
    assert not any(c.completeness == "complete" for c in execution.coverage)
    # The checkpoint records the unsatisfied requirement (progress is honest).
    checkpoint = boundary.checkpoint(execution)
    assert checkpoint.unsatisfied_requirement_ids


def test_boundary_makes_no_write_and_no_provider_request(tmp_path):
    project = fx.project_clean_plans(tmp_path)
    writes: list[int] = []

    def _authorizer(action, arg1, arg2, dbname, trigger):
        if action in (9, 18, 23):  # SQLITE_DELETE / INSERT / UPDATE
            writes.append(action)
        return 0

    boundary = V2RunBoundary(project.db, project.run_id)
    project.db.conn.set_authorizer(_authorizer)
    try:
        execution = boundary.execute()
        checkpoint = boundary.checkpoint(execution)
        boundary.resume(checkpoint)
    finally:
        project.db.conn.set_authorizer(None)
    assert writes == []
    assert execution.provider_requests == 0
