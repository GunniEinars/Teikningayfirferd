"""V2 foundation — orchestrator / worker / Skill execution contracts.

These are pure contract tests: no scheduling, no database, no provider.
"""

from __future__ import annotations

from bim_engine.evidence_envelope import (
    EVK_NATIVE_DIMENSION,
    EVK_VISUAL_OBSERVATION,
    PRODUCER_DETERMINISTIC,
    QUESTION_DEFERRED,
    QUESTION_NEEDS_HUMAN,
    QUESTION_OPEN,
    CorroborationProof,
    EvidenceEnvelope,
    ProducerIdentity,
)
from bim_engine.orchestration import (
    SCOPE_COLLECTION,
    SCOPE_PAGE,
    AnalysisRequirement,
    SpecialistResult,
    assemble_plan,
    build_coverage,
    build_page_requirements,
    decide_follow_up,
    resolve_requirements,
    shared_evidence_use,
)
from bim_engine.skills import SkillContext


def _env(page_uid: str, value: str, *, kind: str = EVK_NATIVE_DIMENSION) -> EvidenceEnvelope:
    return EvidenceEnvelope(
        run_id="r", page_uid=page_uid, evidence_kind=kind, source_file_sha256=f"sha-{page_uid}",
        claim={"value": value},
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC),
        normalized_value=value,
        corroboration_proofs=(
            CorroborationProof(
                page_uid=page_uid, source_file_sha256=f"sha-{page_uid}",
                matched_text=value, method="deterministic_native_span",
            ),
        ),
        evidence_level="verified_fact",
    )


def _req(rid: str, *, page_uid: str, kinds, skill_id="dimension_consistency") -> AnalysisRequirement:
    return AnalysisRequirement(
        requirement_id=rid, question="q", scope=SCOPE_PAGE, skill_id=skill_id,
        skill_version="1.0.0", page_uid=page_uid, required_evidence_kinds=tuple(kinds),
    )


def test_requirement_dedupe_key_is_stable_and_order_independent():
    a = _req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))
    b = _req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))
    assert a.dedupe_key() == b.dedupe_key()


def test_resolution_reports_missing_kinds_honestly():
    env = _env("p1", "7200")
    index = {env.identity_key: env}
    req = _req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION, EVK_VISUAL_OBSERVATION))
    (availability,) = resolve_requirements([req], index)
    assert not availability.satisfied
    assert availability.missing_kinds == (EVK_VISUAL_OBSERVATION,)
    assert availability.new_work_required


def test_two_requirements_share_one_canonical_evidence_object():
    env = _env("p1", "7200")
    index = {env.identity_key: env}
    reqs = [
        _req("dim", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,)),
        _req("ev", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,),
             skill_id="evidence_finding_validation"),
    ]
    availability = resolve_requirements(reqs, index)
    assert all(a.satisfied for a in availability)
    shared = shared_evidence_use(reqs, availability)
    assert len(shared) == 1
    assert shared[0].identity_key == env.identity_key
    assert shared[0].reuse_count == 1
    assert shared[0].avoids_duplicate_perception is True
    assert shared[0].requirement_ids == ("dim", "ev")


def test_changed_generation_is_not_silently_reused():
    env = _env("p1", "7200")
    index = {env.identity_key: env}
    req = _req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))
    # The consumer previously accepted a different generation of the same identity.
    stale = EvidenceEnvelope(
        run_id=env.run_id, page_uid=env.page_uid, evidence_kind=env.evidence_kind,
        source_file_sha256=env.source_file_sha256, claim=env.claim,
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC, prompt_version="old"),
        normalized_value=env.normalized_value,
        corroboration_proofs=env.corroboration_proofs, evidence_level="verified_fact",
        identity_key=env.identity_key,
    )
    (availability,) = resolve_requirements([req], index, known_envelopes={env.identity_key: stale})
    # Fail closed: evidence is present but must be re-derived, so the requirement
    # is NOT satisfied and new work is required.
    assert availability.satisfied is False
    assert availability.new_work_required is True
    assert availability.matched[0].reuse.reusable is False
    assert "generation" in availability.reason


def test_follow_up_necessity_predicate_matrix():
    q = {"question_id": "q1", "status": QUESTION_OPEN}
    # A native answer exists -> never re-perceive.
    assert not decide_follow_up(
        q, native_answer_available=True, marginal_resolution_gain=True,
        already_investigated=False,
    ).necessary
    # No marginal resolution gain -> unjustified.
    assert not decide_follow_up(
        q, native_answer_available=False, marginal_resolution_gain=False,
        already_investigated=False,
    ).necessary
    # Already investigated -> dedupe.
    assert not decide_follow_up(
        q, native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=True,
    ).necessary
    # Budget exceeded -> stays visible, no crop.
    not_budget = decide_follow_up(
        q, native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=False, budget_exceeded=True,
    )
    assert not not_budget.necessary and not_budget.budget_exceeded
    # Only a genuine gap with a marginal gain and no native answer is necessary.
    assert decide_follow_up(
        q, native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=False,
    ).necessary
    # A non-open question is never re-scheduled.
    assert not decide_follow_up(
        {"question_id": "q1", "status": QUESTION_DEFERRED},
        native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=False,
    ).necessary


def test_coverage_never_reports_complete_while_a_question_is_open():
    reqs = [_req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))]
    env = _env("p1", "7200")
    avail = resolve_requirements(reqs, {env.identity_key: env})
    status = build_coverage(
        SCOPE_PAGE, "p1", reqs, avail, [{"question_id": "q", "status": QUESTION_OPEN}]
    )
    assert status.completeness == "partial"
    assert status.open_questions == 1
    assert "open" in status.reason


def test_coverage_is_complete_only_when_everything_resolves():
    reqs = [_req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))]
    env = _env("p1", "7200")
    avail = resolve_requirements(reqs, {env.identity_key: env})
    status = build_coverage(SCOPE_PAGE, "p1", reqs, avail, [])
    assert status.completeness == "complete" and status.resolved == status.planned


def test_build_page_requirements_uses_registry_applicability():
    contexts = [
        SkillContext(page_uid="p1", dimension_token_count=2,
                     comparable_dimension_count=2, relationship_edge_count=1),
        SkillContext(page_uid="p2"),  # no evidence -> no skill applies
    ]
    reqs = build_page_requirements(
        "r", contexts,
        kinds_by_skill={"dimension_consistency": (EVK_NATIVE_DIMENSION,)},
    )
    pages = {r.page_uid for r in reqs}
    assert pages == {"p1"}
    assert any(r.skill_id == "dimension_consistency" for r in reqs)


def test_assemble_plan_is_deterministic_and_flags_shared_evidence():
    env = _env("p1", "7200")
    index = {env.identity_key: env}
    reqs = [
        _req("dim", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,)),
        _req("ev", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,),
             skill_id="evidence_finding_validation"),
    ]
    result = SpecialistResult(
        skill_id="dimension_consistency", skill_version="1.0.0", status="completed",
        candidates=({"category": "conflicting_dimension"},),
        evidence_refs=(env.identity_key,),
    )
    p1 = assemble_plan(
        "r", requirements=reqs, evidence_index=index,
        questions=[{"question_id": "q", "status": QUESTION_OPEN}],
        specialist_results=[result],
    )
    p2 = assemble_plan(
        "r", requirements=reqs, evidence_index=index,
        questions=[{"question_id": "q", "status": QUESTION_OPEN}],
        specialist_results=[result],
    )
    assert p1.to_dict() == p2.to_dict()
    assert p1.orchestrator_version == "1.0.0"
    assert len(p1.shared_evidence) == 1
    assert p1.coverage[0].scope_kind == SCOPE_COLLECTION
    assert p1.unresolved_questions

def test_coverage_is_not_complete_with_deferred_or_needs_human_questions():
    reqs = [_req("r1", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,))]
    env = _env("p1", "7200")
    avail = resolve_requirements(reqs, {env.identity_key: env})
    for status in (QUESTION_DEFERRED, QUESTION_NEEDS_HUMAN, QUESTION_OPEN):
        status_obj = build_coverage(
            SCOPE_PAGE, "p1", reqs, avail, [{"question_id": "q", "status": status}]
        )
        assert status_obj.completeness != "complete", status
        assert status_obj.reason


def test_stale_generation_is_not_reported_as_shared_reuse():
    env = _env("p1", "7200")
    index = {env.identity_key: env}
    reqs = [
        _req("dim", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,)),
        _req("ev", page_uid="p1", kinds=(EVK_NATIVE_DIMENSION,),
             skill_id="evidence_finding_validation"),
    ]
    stale = EvidenceEnvelope(
        run_id=env.run_id, page_uid=env.page_uid, evidence_kind=env.evidence_kind,
        source_file_sha256=env.source_file_sha256, claim=env.claim,
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC, prompt_version="old"),
        normalized_value=env.normalized_value,
        corroboration_proofs=env.corroboration_proofs, evidence_level="verified_fact",
    )
    avail = resolve_requirements(reqs, index, known_envelopes={env.identity_key: stale})
    assert all(not a.satisfied for a in avail)
    assert shared_evidence_use(reqs, avail) == ()


def test_coverage_is_not_complete_for_a_non_resolved_question_status():
    # Any question that is not explicitly resolved is unresolved work; an
    # unknown/blank status must never let a scope report 'complete'.
    for status in ("open", "deferred", "needs_human_review", "weird", None, ""):
        status_obj = build_coverage(
            SCOPE_PAGE, "p1", [], [], [{"question_id": "q", "status": status}]
        )
        assert status_obj.completeness != "complete", status
    # An explicitly resolved question does not block completeness.
    ok = build_coverage(
        SCOPE_PAGE, "p1", [], [], [{"question_id": "q", "status": "resolved"}]
    )
    assert ok.completeness == "complete"
