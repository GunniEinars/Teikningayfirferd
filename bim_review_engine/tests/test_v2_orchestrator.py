"""V2 Phase 4 — authoritative orchestrator, concurrency, synthesis, follow-up V3.

These tests drive *real* synthetic drawing PDFs through the production
extract → index path (``tests._pdf_fixture``) and then through the Phase 4
orchestrator: evidence snapshot → bounded dependency-ordered execution →
deterministic synthesis → recomputed coverage → follow-up policy V3 → planning
circuit breaker. No network/model call is made and no hand-seeded canonical
evidence is used (seeded model observations are a *model* input, not canonical
evidence).
"""

from __future__ import annotations

import json
from dataclasses import replace

from bim_engine.constants import (
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VALID_QUARANTINED,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import EVK_VISUAL_OBSERVATION
from bim_engine.orchestration import (
    SCOPE_COLLECTION,
    SCOPE_PAGE,
    CoverageStatus,
    SpecialistResult,
)
from bim_engine.orchestrator import (
    FOLLOWUP_POLICY_V3,
    STATUS_COMPLETED,
    V2_ORCHESTRATOR_ENABLED,
    build_evidence_snapshot,
    dependency_waves,
    orchestrate,
    planning_circuit_breaker,
    projection_truncation_questions,
    PlanRound,
    synthesize,
)
from bim_engine.specialist_planning import (
    plan_specialist_work,
    run_deterministic_specialists,
)
from bim_engine.visual_schema import ValidatedObservation
from bim_engine.visual_store import VisualStore
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"
ID_ABSENT = "77031-TC-902-20200-3-20-001"


def _two_sheets(
    tmp_path,
    *,
    dims_a=((297.0, "7200"), (537.0, "5400")),
    dims_b=((297.0, "7500"), (537.0, "5400")),
    target=ID_ABSENT,
    extra=None,
):
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=dims_a,
            callouts=({"target": target, "marker_label": "A12", "glyph": "SECT"},),
        ),
        "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=dims_b),
    }
    if extra:
        pdfs.update(extra)
    return run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))


class _Analysis:
    """A minimal stand-in for a DimensionAnalysis (synthesis unit tests)."""

    def __init__(self, *, equal_pairs=(), conflicts=()):
        self.equal_pairs = list(equal_pairs)
        self.conflicts = list(conflicts)


def _seed_visual_run(db, run_id, vrid):
    store = VisualStore(db)
    store.create_visual_run(
        vrid, run_id, "full_sheet", provider="fake", model="m",
        model_version="v1", prompt_version="1.0.0", response_schema_version="1.0.0",
        visual_rule_version="1.0.0", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config={}, manifest_fingerprint="fp",
        index_digest="dg", detection_id=None, authorized=True, is_live=False,
        budget={}, status="planned",
    )
    return store


def _record_observation(store, vrid, run_id, page_uid, obs):
    obs.compute_fingerprint(page_uid)
    store.record_observation(
        vrid, run_id, task_id=None, render_id=None, page_uid=page_uid,
        source_identifier=ID_A, obs=obs, provider="fake", model="m",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        input_fingerprint="f",
    )


# ---------------------------------------------------------------------------
# End-to-end workflow
# ---------------------------------------------------------------------------


def test_end_to_end_orchestration_on_real_pdfs(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=col)
    assert snapshot.run_id == run_id
    assert snapshot.envelopes, "the snapshot must pin the canonical evidence"
    assert snapshot.resolved_pairs

    ex = orchestrate(db, run_id, collection=col)
    # The workflow planned, executed, synthesized and evaluated coverage and
    # follow-ups with zero provider requests and no writes.
    assert ex.status == STATUS_COMPLETED
    assert ex.provider_requests == 0
    assert ex.snapshot_id == snapshot.fingerprint()
    assert ex.wave_count == 2  # reading wave then the dependent validation wave
    # One genuine conflicting dimension (7200 vs 7500) and its contradiction.
    conflicts = [c for c in ex.contradictions if c["kind"] == "conflicting_dimension"]
    assert len(conflicts) == 1
    assert {conflicts[0]["source"]["raw_value"], conflicts[0]["target"]["raw_value"]} == {
        "7200", "7500",
    }
    # Synthesis produced exactly one human-reviewable candidate, deterministically.
    assert len(ex.synthesis.candidates) == 1
    candidate = ex.synthesis.candidates[0]
    assert candidate.severity == "inquiry"
    assert candidate.evidence_class == "verified"
    assert candidate.supporting_skill_ids == (SKILL_DIMENSION_CONSISTENCY,)
    # The unresolved cross-drawing reference keeps coverage partial and visible.
    collection_cov = next(c for c in ex.coverage if c.scope_kind == SCOPE_COLLECTION)
    assert collection_cov.completeness != "complete"
    assert collection_cov.open_questions == 1
    assert any(
        q["origin"] == "reference_resolution" for q in ex.synthesis.unresolved_questions
    )
    # The follow-up for the absent target is a proposal, not a paid read.
    ref_follow = next(f for f in ex.follow_up if f.origin == "reference_resolution")
    assert ref_follow.necessary is False
    assert ref_follow.policy_version == FOLLOWUP_POLICY_V3
    # The contract artifact is populated.
    assert ex.orchestration.run_id == run_id
    assert ex.orchestration.unresolved_questions


def test_dependent_specialists_respect_wave_ordering(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    waves = dependency_waves(plan.requirements, plan.dependencies)
    by_req = {r.dedupe_key(): r for r in plan.requirements}
    # Every dependency edge points to a strictly earlier wave.
    wave_of = {k: w.index for w in waves for k in w.requirement_keys}
    for dep in plan.dependencies:
        for target in dep.depends_on:
            if target in wave_of:
                assert wave_of[target] < wave_of[dep.task_dedupe_key]
    validation_wave = next(
        w for w in waves
        if any(by_req[k].skill_id == SKILL_EVIDENCE_VALIDATION for k in w.requirement_keys)
    )
    dimension_wave = next(
        w for w in waves
        if any(by_req[k].skill_id == SKILL_DIMENSION_CONSISTENCY for k in w.requirement_keys)
    )
    assert dimension_wave.index < validation_wave.index
    ex = orchestrate(db, run_id, collection=col)
    validation = [
        r for r in ex.results if r.skill_id == SKILL_EVIDENCE_VALIDATION
    ]
    assert validation and all(r.status == STATUS_COMPLETED for r in validation)


def test_concurrent_and_sequential_aggregation_are_identical(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(
        tmp_path,
        extra={
            "c.pdf": lambda p: drawing_pdf(
                p, number="77031-TC-902-20300-3-00-001", dimensions=((297.0, "6000"),),
            ),
        },
    )
    col = build_collection_model(db, run_id)
    seq = orchestrate(db, run_id, collection=col, max_workers=1)
    two = orchestrate(db, run_id, collection=col, max_workers=2)
    four = orchestrate(db, run_id, collection=col, max_workers=4)
    assert seq.content_fingerprint() == two.content_fingerprint()
    assert seq.content_fingerprint() == four.content_fingerprint()
    assert seq.candidates == four.candidates
    assert seq.contradictions == four.contradictions
    assert [r.to_dict() for r in seq.results] == [r.to_dict() for r in four.results]
    assert seq.mode == "sequential" and four.mode == "concurrent"


def test_orchestrator_matches_phase3_sequential_content(tmp_path):
    """The orchestrator's structured results agree with the Phase 3 executor."""
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    legacy = run_deterministic_specialists(db, plan, collection=col)
    ex = orchestrate(db, run_id, collection=col, plan=plan)
    # Same candidate set, same structured results and same contradictions (the
    # orchestrator reuses the Phase 3 deterministic executors unchanged).
    assert legacy.candidates == ex.candidates
    assert legacy.contradictions == ex.contradictions
    assert sorted((r.to_dict() for r in legacy.results), key=json.dumps) == sorted(
        (r.to_dict() for r in ex.results), key=json.dumps
    )


def test_bytes_are_reproducible_across_calls(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    a = orchestrate(db, run_id, collection=col)
    b = orchestrate(db, run_id, collection=col)
    assert a.content_fingerprint() == b.content_fingerprint()
    assert json.dumps(a.to_dict(), sort_keys=True) == json.dumps(
        b.to_dict(), sort_keys=True
    )


# ---------------------------------------------------------------------------
# Shared evidence reuse
# ---------------------------------------------------------------------------


def test_shared_evidence_avoids_repeated_perception(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    from bim_engine import skill_dimension

    calls = {"n": 0}
    original = skill_dimension.extract_native_dimensions

    def _counting(*args, **kwargs):  # pragma: no cover - must not run
        calls["n"] += 1
        return original(*args, **kwargs)

    skill_dimension.extract_native_dimensions = _counting
    try:
        ex = orchestrate(db, run_id, collection=col)
    finally:
        skill_dimension.extract_native_dimensions = original
    assert calls["n"] == 0
    assert ex.orchestration.shared_evidence
    assert any(s.reuse_count >= 1 for s in ex.orchestration.shared_evidence)
    # The deterministic comparison is derived exactly once per orchestration and
    # shared by every specialist (not once per specialist).
    import bim_engine.orchestrator as orch

    derivations = {"n": 0}
    original_shared = orch.build_shared_analysis

    def _count(*args, **kwargs):
        derivations["n"] += 1
        return original_shared(*args, **kwargs)

    orch.build_shared_analysis = _count
    try:
        ex2 = orchestrate(db, run_id, collection=col)
    finally:
        orch.build_shared_analysis = original_shared
    assert derivations["n"] == 1
    assert ex2.content_fingerprint() == ex.content_fingerprint()


# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------


def _candidate(value_a, value_b, *, fingerprint="fp-1", element="GRID A-B"):
    return {
        "kind": "candidate",
        "category": "dimension_conflict",
        "canonical_category": "dimension_conflict",
        "severity": "inquiry",
        "source_page_uid": "page-a",
        "target_page_uids": ["page-b"],
        "summary_is": f"{value_a} vs {value_b}",
        "fingerprint": fingerprint,
        "comparison": {
            "element_identifier": element, "property_name": "span_length",
            "direction": "horizontal", "source": {"page_uid": "page-a"},
        },
    }


def test_synthesis_dedupes_candidates_and_unions_provenance(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    results = [
        SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0",
            status="completed", candidates=(_candidate("7200", "7500"),),
            evidence_refs=("k1",),
        ),
        SpecialistResult(
            skill_id="another_specialist", skill_version="1.0.0",
            status="completed", candidates=(_candidate("7200", "7500"),),
            evidence_refs=("k2",),
        ),
    ]
    report = synthesize(run_id, plan=plan, results=results, analysis=_Analysis())
    assert len(report.candidates) == 1
    assert report.input_candidate_count == 2
    assert report.duplicate_candidates_removed == 1
    merged = report.candidates[0]
    assert set(merged.supporting_skill_ids) == {
        "dimension_consistency", "another_specialist",
    }
    assert set(merged.evidence_refs) == {"k1", "k2"}


def test_synthesis_detects_unadmitted_candidate_contradiction(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    results = [
        SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0",
            status="completed", candidates=(_candidate("7200", "7500"),),
        ),
        SpecialistResult(
            skill_id="evidence_finding_validation", skill_version="1.0.0",
            status="completed",
            observations=(
                {
                    "kind": "evidence_assessment",
                    "candidate_page_uid": "page-a",
                    "candidate_element": "GRID A-B",
                    "candidate_property_name": "span_length",
                    "candidate_direction": "horizontal",
                    "materialize": False,
                },
            ),
        ),
    ]
    report = synthesize(run_id, plan=plan, results=results, analysis=_Analysis())
    kinds = {c["kind"] for c in report.contradictions}
    assert "unadmitted_candidate" in kinds
    # A candidate whose own validation did not admit it is neither reported
    # verified nor silently labelled "extracted": Phase 6 classifies it
    # explicitly as "unvalidated" and surfaces its additional-evidence question.
    assert report.candidates[0].evidence_class == "unvalidated"
    assert any(
        q.get("origin") == "additional_evidence_required"
        for q in report.unresolved_questions
    )


def test_synthesis_classifies_interpreted_evidence(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    results = [
        SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0",
            status="completed", candidates=(_candidate("7200", "7500"),),
            evidence_refs=("model-key",),
        ),
    ]
    report = synthesize(
        run_id, plan=plan, results=results, analysis=_Analysis(),
        model_keys=frozenset({"model-key"}),
    )
    assert report.candidates[0].evidence_class == "interpreted"


def test_synthesis_tracks_requirements_and_evidence_gaps(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    ex = orchestrate(db, run_id, collection=col)
    report = ex.synthesis
    assert set(report.fulfilled_requirement_ids) == set(
        a.requirement_id for a in ex.orchestration.availability if a.satisfied
    )
    # Every unsatisfied requirement is a named evidence gap, never dropped.
    assert set(report.unsatisfied_requirement_ids) == set(
        g["requirement_id"] for g in report.evidence_gaps
    )
    assert report.unresolved_questions


# ---------------------------------------------------------------------------
# Coverage boundary
# ---------------------------------------------------------------------------


def test_coverage_is_recomputed_not_trusted(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    # A caller who stamps a false 'complete' coverage cannot make it stick.
    fake = CoverageStatus(
        SCOPE_COLLECTION, run_id, 0, 0, 0, 0, 0, "complete", "rubber-stamped",
    )
    from bim_engine.orchestrator import run_from_plan

    ex = run_from_plan(db, plan, collection=col)
    ex_tampered = run_from_plan(
        db, replace(plan, coverage=(fake,)), collection=col
    )
    assert ex_tampered.coverage == ex.coverage
    collection_cov = next(
        c for c in ex_tampered.coverage if c.scope_kind == SCOPE_COLLECTION
    )
    assert collection_cov.completeness != "complete"
    assert collection_cov.reason != "rubber-stamped"


def test_projection_truncation_keeps_coverage_partial(tmp_path):
    # A dense sheet with more native spans than the canonical projection bound:
    # an unknown amount of native content is not represented, so the page must
    # not report complete.
    dense = tuple((100.0 + i * 1.5, str(1000 + i)) for i in range(600))
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"dense.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=dense)},
    )
    col = build_collection_model(db, run_id)
    page_uid = mapping["dense.pdf"]
    assert col.drawing(page_uid).native_text_truncated is True
    questions = projection_truncation_questions(col)
    assert len(questions) == 1 and questions[0]["page_uid"] == page_uid
    ex = orchestrate(db, run_id, collection=col)
    page_cov = next(
        c for c in ex.coverage if c.scope_kind == SCOPE_PAGE and c.scope_key == page_uid
    )
    assert page_cov.completeness != "complete"
    # The truncation gap is native-only: it never authorizes a paid perception.
    truncation = next(
        f for f in ex.follow_up if f.origin == "native_projection_truncated"
    )
    assert truncation.necessary is False
    assert "perception" in truncation.resolution_condition


# ---------------------------------------------------------------------------
# Follow-up policy V3
# ---------------------------------------------------------------------------


def test_follow_up_v3_records_every_ledger_field(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    ex = orchestrate(db, run_id, collection=col)
    proposal = next(f for f in ex.follow_up if f.origin == "reference_resolution")
    payload = proposal.to_dict()
    for field_name in (
        "question_id", "engineering_question", "origin", "policy_version",
        "source_ref", "region_key", "existing_evidence", "missing_information",
        "why_inspection_could_resolve", "expected_information_gain",
        "resolution_condition", "prior_investigation", "effect_on_coverage",
        "necessary",
    ):
        assert field_name in payload
    assert payload["policy_version"] == FOLLOWUP_POLICY_V3
    assert payload["resolution_condition"]


def test_follow_up_v3_dedupes_equivalent_regions(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    from bim_engine.orchestrator import plan_follow_ups_v3

    question = {
        "question_id": "q1", "statement": "s", "origin": "low_trust_observation",
        "status": "open", "existing_evidence": [], "why_insufficient": "w",
        "resolution_requirement": "r", "missing_kind": "insufficient_evidence",
        "page_uid": col.drawings[0].page_uid, "subject_key": "subject-1",
    }
    duplicate = {**question, "question_id": "q2"}
    proposals = plan_follow_ups_v3(db, col, [question, duplicate])
    assert len(proposals) == 2
    non_dup = next(p for p in proposals if p.question_id == "q1")
    dup = next(p for p in proposals if p.question_id == "q2")
    assert non_dup.region_key == dup.region_key
    assert dup.duplicate_of == "q1"
    assert dup.necessary is False


def test_follow_up_v3_suppresses_a_prior_round_region(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    from bim_engine.orchestrator import plan_follow_ups_v3, _region_key

    question = {
        "question_id": "q1", "statement": "s", "origin": "native_evidence_incomplete",
        "status": "open", "existing_evidence": [], "why_insufficient": "w",
        "resolution_requirement": "r", "missing_kind": "missing_evidence",
        "page_uid": col.drawings[0].page_uid, "subject_key": None,
    }
    proposals = plan_follow_ups_v3(
        db, col, [question], prior_region_keys=[_region_key(question)]
    )
    assert proposals[0].duplicate_of == "prior_round"
    assert proposals[0].necessary is False


# ---------------------------------------------------------------------------
# Planning circuit breaker
# ---------------------------------------------------------------------------


def test_circuit_breaker_trips_on_repeated_request():
    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1",)),
        PlanRound(1, necessary_question_ids=("q1",)),
    ])
    assert verdict.triggered is True
    assert "q1" in verdict.preserved_question_ids
    assert verdict.policy_version == FOLLOWUP_POLICY_V3


def test_circuit_breaker_trips_on_non_progressing_growth():
    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1",)),
        PlanRound(1, necessary_question_ids=("q2", "q3", "q4", "q5")),
    ])
    assert verdict.triggered is True
    assert "non-progressing" in verdict.reason or "expanded" in verdict.reason
    assert set(verdict.preserved_question_ids) == {"q1", "q2", "q3", "q4", "q5"}


def test_circuit_breaker_does_not_trip_on_genuine_progress():
    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("q1", "q2"), resolved_question_ids=()),
        PlanRound(
            1, necessary_question_ids=("q3", "q4"),
            resolved_question_ids=("q1", "q2"),
        ),
    ])
    assert verdict.triggered is False
    assert verdict.preserved_question_ids == ()


# ---------------------------------------------------------------------------
# Model-perception isolation
# ---------------------------------------------------------------------------


def test_low_trust_model_observation_is_not_reauthorized_e2e(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path, dims_a=((297.0, "7200"),), dims_b=((297.0, "5400"),)
    )
    store = _seed_visual_run(db, run_id, "vis-p4-lowtrust")
    _record_observation(
        store, "vis-p4-lowtrust", run_id, mapping["a.pdf"],
        ValidatedObservation(
            observation_type="dimension", text_seen="7200", evidence_text="e",
            pdf_x=297.0, pdf_y=697.0, element_identifier="GRID A-B",
            property_name="span_length", validation_status=VALID_QUARANTINED,
        ),
    )
    ex = orchestrate(db, run_id)
    low_trust = [f for f in ex.follow_up if f.origin == "low_trust_observation"]
    assert low_trust
    assert all(f.necessary is False for f in low_trust)
    assert any(f.already_investigated for f in low_trust)


# ---------------------------------------------------------------------------
# Adversarial-review regressions
# ---------------------------------------------------------------------------


def test_synthesis_surfaces_executed_conflicts(tmp_path):
    """F1: the synthesis report must carry the specialist-produced contradictions,
    not drop them."""
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    ex = orchestrate(db, run_id, collection=col)
    exec_kinds = sorted(c["kind"] for c in ex.contradictions)
    synth_kinds = sorted(c["kind"] for c in ex.synthesis.contradictions)
    assert "conflicting_dimension" in exec_kinds
    assert synth_kinds == exec_kinds


def test_evidence_class_never_contradicts_admission(tmp_path):
    """F2: a candidate must never be reported `verified` while its subject has a
    non-admitting assessment."""
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    results = [
        SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0",
            status="completed", candidates=(_candidate("7200", "7500"),),
        ),
        SpecialistResult(
            skill_id="evidence_finding_validation", skill_version="1.0.0",
            status="completed",
            observations=(
                {"kind": "evidence_assessment", "candidate_page_uid": "page-a",
                 "candidate_element": "GRID A-B",
                 "candidate_property_name": "span_length",
                 "candidate_direction": "horizontal", "materialize": True},
                {"kind": "evidence_assessment", "candidate_page_uid": "page-a",
                 "candidate_element": "GRID A-B",
                 "candidate_property_name": "span_length",
                 "candidate_direction": "horizontal", "materialize": False},
            ),
        ),
    ]
    report = synthesize(run_id, plan=plan, results=results, analysis=_Analysis())
    assert report.candidates[0].evidence_class != "verified"
    assert any(c["kind"] == "unadmitted_candidate" for c in report.contradictions)


def test_candidate_identity_is_subject_bound(tmp_path):
    """F7: two candidates that merely share a fingerprint string but concern
    different pages must not be false-merged."""
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    a = _candidate("7200", "7500", fingerprint="SAME")
    b = {**_candidate("100", "200", fingerprint="SAME"), "source_page_uid": "page-z"}
    report = synthesize(
        run_id, plan=plan,
        results=[SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0",
            status="completed", candidates=(a, b),
        )],
        analysis=_Analysis(),
    )
    assert len(report.candidates) == 2


def test_follow_up_region_dedupes_across_origins(tmp_path):
    """F3: page-level questions of different origin but the same region must
    de-duplicate to a single necessary inspection."""
    from bim_engine.orchestrator import plan_follow_ups_v3, _region_key

    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    col = build_collection_model(db, run_id)
    uid = mapping["blank.pdf"]
    base = {
        "statement": "s", "status": "open", "existing_evidence": [],
        "why_insufficient": "w", "resolution_requirement": "r",
        "missing_kind": "missing_evidence", "page_uid": uid, "subject_key": None,
    }
    q1 = {**base, "question_id": "q-identity", "origin": "identity_missing"}
    q2 = {**base, "question_id": "q-gap", "origin": "native_evidence_incomplete"}
    assert _region_key(q1) == _region_key(q2)
    proposals = plan_follow_ups_v3(db, col, [q1, q2])
    assert sum(1 for p in proposals if p.necessary) == 1
    assert any(p.duplicate_of for p in proposals)


def test_circuit_breaker_trips_on_sustained_runaway_after_progress():
    from bim_engine.orchestrator import planning_circuit_breaker, PlanRound

    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("a", "b"), resolved_question_ids=("a",)),
        PlanRound(1, necessary_question_ids=("c", "d")),
        PlanRound(2, necessary_question_ids=("e", "f", "g", "h")),
    ])
    assert verdict.triggered is True
    assert "non-progressing" in verdict.reason


def test_circuit_breaker_treats_new_evidence_as_progress():
    from bim_engine.orchestrator import planning_circuit_breaker, PlanRound

    verdict = planning_circuit_breaker([
        PlanRound(0, necessary_question_ids=("a", "b")),
        PlanRound(1, necessary_question_ids=("c", "d", "e", "f"), evidence_new=5),
    ])
    assert verdict.triggered is False


def test_empty_plan_with_open_question_is_not_completed(tmp_path):
    from bim_engine.orchestrator import run_from_plan

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    ex = run_from_plan(db, replace(plan, requirements=()), collection=col)
    assert ex.results == ()
    assert ex.status != "completed"


def test_duplicate_requirement_keys_run_once(tmp_path):
    from bim_engine.orchestration import TaskDependency
    from bim_engine.orchestrator import run_from_plan

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    rel = next(r for r in plan.requirements if r.scope == "relationship")
    augmented = replace(
        plan,
        requirements=(*plan.requirements, rel),
        dependencies=(
            *plan.dependencies,
            TaskDependency(task_dedupe_key=rel.dedupe_key(), depends_on=()),
        ),
    )
    ex = run_from_plan(db, augmented, collection=col)
    unique = len({r.dedupe_key() for r in augmented.requirements})
    assert len(ex.results) == unique
    conflicts = [c for c in ex.contradictions if c["kind"] == "conflicting_dimension"]
    assert len(conflicts) == 1
