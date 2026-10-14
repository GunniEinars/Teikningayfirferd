"""V2 Phase 5 — follow-up policy V3 and non-progressing amplification.

The DEMO21 mechanism is reproduced synthetically and adversarially: a large
population of model-flagged observations and sustained non-progressing planning
growth. A correct planner must (a) authorize **zero** paid reads for model flags,
(b) keep every genuine engineering question visible, and (c) detect and suspend
non-progressing expansion without a hard per-drawing limit. Two independently
routed specialists must never be able to authorize equivalent provider work.
"""

from __future__ import annotations

from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import (
    FOLLOWUP_POLICY_V3,
    PlanRound,
    orchestrate,
    plan_follow_ups_v3,
    planning_circuit_breaker,
)
from tests import _v2_phase5_fixtures as fx


# ---------------------------------------------------------------------------
# DEMO21 adversarial: model-flagged amplification
# ---------------------------------------------------------------------------


def test_demo21_model_amplification_yields_zero_authorized_reads(tmp_path):
    """80 model-flagged observations: every question stays visible, none is
    re-authorized, and coverage stays partial."""
    project = fx.project_model_amplification(tmp_path, count=80)
    execution = orchestrate(project.db, project.run_id)

    open_questions = [q for q in execution.questions if q.get("status") == "open"]
    assert len(open_questions) >= 80
    assert all(q["origin"] == "low_trust_observation" for q in open_questions)
    # Not one model flag authorizes a paid read.
    necessary = [f for f in execution.follow_up if f.necessary]
    assert necessary == []
    assert all(f.policy_version == FOLLOWUP_POLICY_V3 for f in execution.follow_up)
    assert execution.provider_requests == 0
    # The flagged page's coverage stays partial; the review is not silently
    # "complete" for the scope the model flags concern.
    flagged_page = project.mapping["plan-a.pdf"]
    page_cov = next(
        (c for c in execution.coverage if c.scope_key == flagged_page), None
    )
    assert page_cov is not None and page_cov.completeness != "complete"
    collection_cov = next(
        c for c in execution.coverage if c.scope_kind == "collection"
    )
    assert collection_cov.completeness != "complete"


def test_model_observed_equivalent_regions_never_double_dispatch(tmp_path):
    """Even a large population of model flags cannot schedule two reads for the
    same region: region identity is enforced."""
    project = fx.project_model_amplification(tmp_path, count=40)
    execution = orchestrate(project.db, project.run_id)
    necessary_regions = [f.region_key for f in execution.follow_up if f.necessary]
    assert necessary_regions == []
    # No region is proposed twice as a necessary inspection.
    assert len(necessary_regions) == len(set(necessary_regions))


# ---------------------------------------------------------------------------
# Independent specialists cannot authorize equivalent work
# ---------------------------------------------------------------------------


def test_two_specialists_cannot_authorize_equivalent_provider_work(tmp_path):
    """Two questions from *different* specialists about the same region yield
    exactly one authorizable inspection; the other is recorded as a duplicate."""
    project = fx.project_many_unreadable(tmp_path)
    collection = build_collection_model(project.db, project.run_id)
    execution = orchestrate(project.db, project.run_id)
    gap_q = next(
        q for q in execution.questions
        if q.get("origin") == "native_evidence_incomplete"
    )
    # A second, independent specialist asks the same question about the region.
    second_q = {
        **gap_q,
        "question_id": "q-other-specialist",
        "origin": "dimension_consistency",
        "statement": "an independent specialist asks about the same region",
    }
    proposals = plan_follow_ups_v3(project.db, collection, [gap_q, second_q])
    necessary = [p for p in proposals if p.necessary]
    duplicates = [p for p in proposals if p.duplicate_of]
    assert len(necessary) == 1
    assert len(duplicates) == 1
    # The duplicate is bound to the authoritative necessary member of the region.
    assert duplicates[0].region_key == necessary[0].region_key
    # Only one inspection of that region is authorizable.
    assert len({p.region_key for p in necessary}) == 1


# ---------------------------------------------------------------------------
# Non-progressing expansion detection (no hard per-drawing limit)
# ---------------------------------------------------------------------------


def test_sustained_non_progressing_expansion_is_detected_and_suspended():
    """A plan that keeps *growing* new inspections while resolving nothing and
    adding no evidence trips the breaker (accelerating or steady-amplitude)."""
    accelerating = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1",)),
        PlanRound(1, necessary_question_ids=("q2", "q3", "q4", "q5")),
        PlanRound(2, necessary_question_ids=tuple(f"q{i}" for i in range(6, 16))),
    ])
    assert accelerating.triggered is True
    assert accelerating.preserved_question_ids  # every question preserved

    steady = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("a1", "a2", "a3")),
        PlanRound(1, necessary_question_ids=("b1", "b2", "b3")),
        PlanRound(2, necessary_question_ids=("c1", "c2", "c3")),
    ])
    assert steady.triggered is True


def test_genuine_progress_does_not_trip_the_breaker():
    """A complex collection that resolves questions each round is not suppressed."""
    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1", "q2")),
        PlanRound(1, necessary_question_ids=("q3",),
                  resolved_question_ids=("q1", "q2")),
        PlanRound(2, necessary_question_ids=("q4",),
                  resolved_question_ids=("q3",)),
    ])
    assert verdict.triggered is False


def test_suspension_never_declares_the_review_complete():
    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1",)),
        PlanRound(1, necessary_question_ids=("q2", "q3", "q4", "q5")),
    ])
    assert verdict.triggered is True
    assert "partial" in verdict.coverage_effect
    assert verdict.preserved_question_ids


def test_dense_genuine_unreadability_is_not_suppressed_by_any_limit(tmp_path):
    """Six genuinely unreadable pages produce six necessary inspections — no
    hidden per-drawing cap may masquerade as a coverage rule."""
    project = fx.project_many_unreadable(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    necessary = [f for f in execution.follow_up if f.necessary]
    assert len(necessary) == 6
    assert execution.circuit_breaker.triggered is False
    # Coverage stays partial for the unreadable pages (nothing silently closed).
    assert any(c.completeness != "complete" for c in execution.coverage)
    assert len([q for q in execution.questions if q.get("status") == "open"]) == 6


def test_necessary_reads_are_not_reissued_in_a_later_round(tmp_path):
    """A region already planned in an earlier round is not re-authorized."""
    project = fx.project_many_unreadable(tmp_path)
    collection = build_collection_model(project.db, project.run_id)
    first = orchestrate(project.db, project.run_id)
    planned_regions = [f.region_key for f in first.follow_up if f.necessary]
    assert planned_regions
    second = plan_follow_ups_v3(
        project.db, collection, first.questions,
        prior_region_keys=planned_regions,
    )
    assert all(not f.necessary for f in second)
    assert all(f.duplicate_of == "prior_round" for f in second)
