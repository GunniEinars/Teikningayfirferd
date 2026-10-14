"""Honest visual-run status derivation (Checkpoint C).

A partially completed visual run (pending, failed or budget-skipped work) must
never be reported as a plain `completed` engineering review.
"""

from __future__ import annotations

from bim_engine.constants import (
    VIS_STATUS_COMPLETED,
    VIS_STATUS_COMPLETED_WITH_FAILURES,
    VIS_STATUS_RUNNING,
    VTASK_COMPLETED,
    VTASK_FAILED,
    VTASK_PENDING,
    VTASK_SKIPPED,
)
from bim_engine.visual_controller import derive_run_status, summarise_comparison_stages


def test_all_completed_is_completed() -> None:
    assert derive_run_status({VTASK_COMPLETED: 5}) == VIS_STATUS_COMPLETED


def test_pending_work_is_running() -> None:
    assert (
        derive_run_status({VTASK_COMPLETED: 2, VTASK_PENDING: 1})
        == VIS_STATUS_RUNNING
    )


def test_failed_task_is_completed_with_failures() -> None:
    assert (
        derive_run_status({VTASK_COMPLETED: 2, VTASK_FAILED: 1})
        == VIS_STATUS_COMPLETED_WITH_FAILURES
    )


def test_budget_skipped_task_is_not_completed() -> None:
    # A resumed run can leave skipped tasks with no pending work; it is still
    # not a completed review.
    assert (
        derive_run_status({VTASK_COMPLETED: 3, VTASK_SKIPPED: 2})
        == VIS_STATUS_COMPLETED_WITH_FAILURES
    )


def test_budget_hit_without_pending_is_completed_with_failures() -> None:
    assert (
        derive_run_status({VTASK_COMPLETED: 1}, budget_hit=True)
        == VIS_STATUS_COMPLETED_WITH_FAILURES
    )


def test_pending_dominates_budget_hit() -> None:
    assert (
        derive_run_status({VTASK_COMPLETED: 1, VTASK_PENDING: 1}, budget_hit=True)
        == VIS_STATUS_RUNNING
    )


# --------------------------------------------------------------------------
# Phase 5B.3 (Checkpoint D): cross-drawing comparison stage accounting.
# --------------------------------------------------------------------------


def _summary(**over):
    base = dict(
        relationships_present=0,
        pairs_resolved=0,
        pairs_fully_located=0,
        planned=0,
        completed=0,
        failed=0,
        skipped=0,
        pending=0,
        coverage_incomplete=False,
    )
    base.update(over)
    return summarise_comparison_stages(**base)


def test_no_relationships_is_not_a_successful_comparison() -> None:
    s = _summary()
    assert s["state"] == "no_relationships"
    # A run with nothing comparable must never claim all comparisons completed.
    assert s["all_planned_comparison_completed"] is False


def test_relationships_present_but_unresolved() -> None:
    s = _summary(relationships_present=3, pairs_resolved=0)
    assert s["state"] == "unresolved_relationships"
    assert s["all_planned_comparison_completed"] is False


def test_relationships_present_but_not_planned() -> None:
    s = _summary(relationships_present=2, pairs_resolved=2, planned=0)
    assert s["state"] == "relationships_not_planned"


def test_planned_with_pending_is_in_progress() -> None:
    s = _summary(relationships_present=2, pairs_resolved=2, planned=2, completed=1, pending=1)
    assert s["state"] == "planned_in_progress"


def test_failed_or_skipped_is_completed_with_failures() -> None:
    s = _summary(relationships_present=2, pairs_resolved=2, planned=2, completed=1, skipped=1)
    assert s["state"] == "completed_with_failures"
    assert s["all_planned_comparison_completed"] is False


def test_coverage_incomplete_downgrades_completion() -> None:
    s = _summary(
        relationships_present=2, pairs_resolved=2, planned=2, completed=2,
        coverage_incomplete=True,
    )
    assert s["state"] == "completed_coverage_incomplete"
    assert s["all_planned_comparison_completed"] is False


def test_all_planned_comparison_completed_successfully() -> None:
    s = _summary(
        relationships_present=2, pairs_resolved=2, pairs_fully_located=2,
        planned=2, completed=2,
    )
    assert s["state"] == "completed_successfully"
    assert s["all_planned_comparison_completed"] is True
