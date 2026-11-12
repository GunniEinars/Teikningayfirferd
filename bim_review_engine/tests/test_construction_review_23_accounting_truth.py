"""CONSTRUCTION REVIEW-23 accounting-truth regression.

A deferred V2 task is local outstanding work (for example missing visual
evidence), not an external provider request whose transmission is uncertain.
Only the durable provider accounting may report an uncertain external request.
"""

from __future__ import annotations

from bim_engine.input_accountability import merge_visual_completeness
from bim_engine.review_contract import _v2_uncertain_external_requests


def _visual(**overrides):
    base = {
        "available": True,
        "status": "insufficient",
        "engineering_complete": False,
        "partial_coverage": True,
        "task_states": {"deferred": 10},
        "uncertain_external_requests": 0,
        "unresolved_mandatory": 24,
        "unresolved_advisory": 0,
    }
    base.update(overrides)
    return base


def test_deferred_local_tasks_are_not_external_requests():
    merged = merge_visual_completeness({}, _visual())
    assert merged["v2"]["uncertain_tasks"] == 34
    assert merged["v2"]["uncertain_external_requests"] == 0
    assert merged["work_disposition"]["uncertain_external_requests"] == 0


def test_explicit_external_uncertainty_is_preserved():
    merged = merge_visual_completeness(
        {}, _visual(uncertain_external_requests=2)
    )
    assert merged["v2"]["uncertain_external_requests"] == 2
    assert merged["work_disposition"]["uncertain_external_requests"] == 2


def test_provider_usage_is_authoritative_for_external_uncertainty():
    assert (
        _v2_uncertain_external_requests(
            {
                "provider_usage": {"unresolved_uncertain_requests": 0},
                "task_states": {"deferred": 10, "uncertain": 3},
            }
        )
        == 0
    )
    assert (
        _v2_uncertain_external_requests(
            {
                "provider_usage": {"unresolved_uncertain_requests": 2},
                "task_states": {"uncertain": 3},
            }
        )
        == 2
    )
    # A legacy record without provider accounting keeps the explicit external
    # `uncertain` task state, but never counts a deferred local task.
    assert (
        _v2_uncertain_external_requests(
            {"task_states": {"deferred": 10, "uncertain": 3}}
        )
        == 3
    )
