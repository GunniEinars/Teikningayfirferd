"""V2 Phase 6 — engineering-quality policy and candidate-gating investigations.

These tests resolve the two engineering-quality uncertainties Phase 5 left open
(`PHASE5_V2_REPORT.md` §K) with **executable** evidence, not speculation:

1. the suspected **candidate-gating asymmetry** between the shipped V1 stage and
   the V2 orchestrator;
2. the **V1/V2 unresolved-relationship divergence**, and the consistent policy
   that governs it.

They also pin the *evidence-authority* defect the investigation found: the V2
evidence validator asserted native corroboration unconditionally, which would
promote a model-localised reading to a *verified fact*.
"""

from __future__ import annotations

from bim_engine.constants import (
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_AXIS_SPAN,
    DIM_BASIS_NATIVE_LEVEL,
    DIM_BASIS_NATIVE_MEASUREMENT,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from bim_engine.orchestration import SCOPE_PAGE, AnalysisRequirement
from bim_engine.orchestrator import synthesize
from bim_engine.skill_evidence import (
    EVID_VERIFIED_FACT,
    assess_evidence,
)
from bim_engine.specialist_planning import (
    _ExecContext,
    _execute_evidence_validation,
)
from bim_engine.v2_engineering_policy import (
    EVIDENCE_CLASS_UNVALIDATED,
    V2_ENGINEERING_POLICY_ENABLED,
    native_corroboration_for_basis,
    relationship_permits_comparison,
)

from tests._v2_phase5_fixtures import (
    AB,
    ident,
    project_unresolved_relationship,
)
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from bim_engine.orchestrator import orchestrate


# ---------------------------------------------------------------------------
# Policy module surface
# ---------------------------------------------------------------------------


def test_policy_module_is_off_by_default():
    assert V2_ENGINEERING_POLICY_ENABLED is False


def test_native_corroboration_is_a_property_of_the_reading_basis():
    assert native_corroboration_for_basis(DIM_BASIS_NATIVE_AXIS_SPAN) is True
    assert native_corroboration_for_basis(DIM_BASIS_NATIVE_MEASUREMENT) is True
    assert native_corroboration_for_basis(DIM_BASIS_NATIVE_LEVEL) is True
    assert native_corroboration_for_basis(DIM_BASIS_MODEL_LOCALIZED) is False
    # Fail closed: a missing or unknown basis is never assumed native.
    assert native_corroboration_for_basis(None) is False
    assert native_corroboration_for_basis("unknown_basis") is False


def test_relationship_policy_requires_a_resolved_relationship():
    # The engine's real resolved statuses permit the deterministic comparison.
    assert relationship_permits_comparison(resolution_status="resolved_unique") is True
    assert relationship_permits_comparison(resolution_status="resolved_self") is True
    # An unconfirmed relationship can never support a confirmed contradiction.
    assert relationship_permits_comparison(
        resolution_status="target_absent", basis="inferred"
    ) is False
    assert relationship_permits_comparison(resolution_status="ambiguous") is False
    assert relationship_permits_comparison(resolution_status="insufficient") is False
    assert relationship_permits_comparison(resolution_status=None) is False
    # A resolved status contradicted by an inferred basis is not confirmed.
    assert relationship_permits_comparison(
        resolution_status="resolved_unique", basis="inferred"
    ) is False
    assert relationship_permits_comparison(
        resolution_status="resolved_unique", evidence_on_both_endpoints=False
    ) is False


# ---------------------------------------------------------------------------
# Evidence-authority defect: unconditional native corroboration
# ---------------------------------------------------------------------------


def _model_localized_conflict(page_uid: str = "page-a") -> dict:
    """A conflict whose *source* reading was localised by a model.

    ``basis=DIM_BASIS_MODEL_LOCALIZED`` means the reading is not corroborated by
    the drawing's own native text, so it must never be a verified fact.
    """
    return {
        "kind": "conflicting_dimension",
        "element_identifier": "GRID A-B",
        "property_name": "span_length",
        "direction": "horizontal",
        "source": {
            "page_uid": page_uid,
            "source_identifier": "X-AR-902-1",
            "raw_value": "7200",
            "pdf_x": 10.0,
            "pdf_y": 20.0,
            "basis": DIM_BASIS_MODEL_LOCALIZED,
        },
        "target": {
            "page_uid": "page-b",
            "source_identifier": "X-ST-902-2",
            "raw_value": "7500",
            "pdf_x": 11.0,
            "pdf_y": 21.0,
            "basis": DIM_BASIS_NATIVE_AXIS_SPAN,
        },
    }


def test_model_localized_conflict_is_not_promoted_to_verified_fact():
    """Regression: the V2 validator must not assert corroboration it does not have.

    Before the Phase 6 fix ``_execute_evidence_validation`` passed
    ``native_text_corroborated=True`` unconditionally, so ``assess_evidence``
    returned ``verified_fact`` (materialize ``True``) for a *model-localised*
    reading. That is an evidence-authority defect: model evidence would be
    recorded as a verified native fact.
    """
    conflict = _model_localized_conflict()
    requirement = AnalysisRequirement(
        requirement_id="req-evidence",
        question="validate the evidence for the page's candidates",
        scope=SCOPE_PAGE,
        skill_id=SKILL_EVIDENCE_VALIDATION,
        skill_version="1.0.0",
        page_uid="page-a",
    )
    ctx = _ExecContext(
        db=None, run_id="run", collection=None, graph=None,
        requirement=requirement, availability=None, analysis=None,
        prior_contradictions=(conflict,),
    )
    outcome = _execute_evidence_validation(ctx)
    assert len(outcome.observations) == 1
    assessment = outcome.observations[0]
    assert assessment["materialize"] is False
    assert assessment["classification"] != EVID_VERIFIED_FACT


def test_basis_derived_corroboration_is_the_root_fix():
    """The same inputs that produced a verified fact now do not (unit-level)."""
    kwargs = dict(
        source_page_uid="page-a",
        source_identifier="X-AR-902-1",
        pdf_x=10.0,
        pdf_y=20.0,
        observed_value="7200",
        evidence_text="7200 vs 7500",
        explanation_is="GRID A-B er 7200 her en 7500 a moti.",
        related_drawings=["X-ST-902-2"],
        validation_status="ok",
    )
    # Unconditional corroboration (the pre-fix behaviour) => verified fact.
    assert assess_evidence(native_text_corroborated=True, **kwargs).classification == (
        EVID_VERIFIED_FACT
    )
    # Basis-derived corroboration for a model-localised reading => not a fact.
    assert assess_evidence(
        native_text_corroborated=native_corroboration_for_basis(
            DIM_BASIS_MODEL_LOCALIZED
        ),
        **kwargs,
    ).classification != EVID_VERIFIED_FACT


# ---------------------------------------------------------------------------
# Candidate-gating asymmetry (V1 suppresses / V2 surfaces)
# ---------------------------------------------------------------------------


def test_candidate_gating_asymmetry_is_explicit_and_bounded(tmp_path):
    """Executable counterexample of the Phase 5 §K asymmetry.

    Given one and the same conflict that fails the evidence-materialisation bar:

    * the shipped V1 stage drops it silently (a ``continue`` in
      ``VisualController._run_engineering_skills``; only a suppression event is
      recorded);
    * V2 keeps the candidate, classifies it ``unvalidated`` and surfaces an
      ``unadmitted_candidate`` contradiction plus an explicit
      additional-evidence question.

    The divergence is reproduced at the production-function boundary. It is
    **latent on the current native path** (both paths share ``assess_evidence``,
    native dimensions always carry coordinates and both historically hardcoded
    native corroboration) — recorded here so it cannot silently reappear.
    """
    # A conflict with no usable location and no corroboration fails the bar.
    conflict = _model_localized_conflict()
    conflict["source"]["pdf_x"] = None
    conflict["source"]["pdf_y"] = None
    conflict["target"]["source_identifier"] = None

    # -- V1 shipped gate: assess, and suppress when it does not materialize ----
    v1_assessment = assess_evidence(
        source_page_uid=conflict["source"]["page_uid"],
        source_identifier=conflict["source"]["source_identifier"],
        pdf_x=conflict["source"]["pdf_x"],
        pdf_y=conflict["source"]["pdf_y"],
        observed_value=conflict["source"]["raw_value"],
        evidence_text="7200 vs 7500",
        explanation_is="GRID A-B er 7200 her en 7500 a moti.",
        related_drawings=[],
        native_text_corroborated=True,
        validation_status="ok",
    )
    v1_suppressed = not v1_assessment.materialize
    assert v1_suppressed is True

    # -- V2 path: the candidate is preserved and explicitly flagged -------------
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "plan-a.pdf": lambda p: drawing_pdf(
                p, number=ident("20000"), dimensions=((AB, "7200"),)
            ),
            "plan-b.pdf": lambda p: drawing_pdf(
                p, number=ident("20100", discipline="ST"), dimensions=((AB, "7500"),)
            ),
        },
        edges=(("plan-a.pdf", "plan-b.pdf"),),
    )
    from bim_engine.specialist_planning import plan_specialist_work
    from bim_engine.orchestration import SpecialistResult

    plan = plan_specialist_work(db, run_id)
    candidate = {
        "kind": "candidate",
        "category": "dimension_conflict",
        "canonical_category": "dimension_conflict",
        "severity": "inquiry",
        "fingerprint": "fp-not-admitted",
        "source_page_uid": "page-a",
        "target_page_uids": ["page-b"],
        "comparison": {
            "element_identifier": "GRID A-B",
            "property_name": "span_length",
            "direction": "horizontal",
            "source": {"page_uid": "page-a", "source_identifier": "X", "raw_value": "7200"},
            "target": {"page_uid": "page-b", "source_identifier": "Y", "raw_value": "7500"},
        },
    }
    results = [
        SpecialistResult(
            skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
            status="completed", candidates=(candidate,),
        ),
        SpecialistResult(
            skill_id=SKILL_EVIDENCE_VALIDATION, skill_version="1.0.0",
            status="completed",
            observations=(
                {
                    "kind": "evidence_assessment",
                    "candidate_page_uid": "page-a",
                    "candidate_element": "GRID A-B",
                    "candidate_property_name": "span_length",
                    "candidate_direction": "horizontal",
                    "candidate_target_page_uid": "page-b",
                    "materialize": False,
                },
            ),
        ),
    ]
    report = synthesize(run_id, plan=plan, results=results, analysis=_EmptyAnalysis())
    assert len(report.candidates) == 1
    assert report.candidates[0].evidence_class == EVIDENCE_CLASS_UNVALIDATED
    assert any(c["kind"] == "unadmitted_candidate" for c in report.contradictions)
    assert any(
        q.get("origin") == "additional_evidence_required"
        for q in report.unresolved_questions
    )


class _EmptyAnalysis:
    conflicts = ()
    equal_pairs = ()


def _candidate_result(element, *, evidence_refs=()):
    from bim_engine.orchestration import SpecialistResult

    candidate = {
        "kind": "candidate",
        "category": "dimension_conflict",
        "canonical_category": "dimension_conflict",
        "severity": "inquiry",
        "fingerprint": "fp-x",
        "source_page_uid": "page-a",
        "target_page_uids": ["page-b"],
        "comparison": {
            "element_identifier": element,
            "property_name": "span_length",
            "direction": "horizontal",
            "source": {"page_uid": "page-a", "source_identifier": "X", "raw_value": "7200"},
            "target": {"page_uid": "page-b", "source_identifier": "Y", "raw_value": "7500"},
        },
    }
    return SpecialistResult(
        skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
        status="completed", candidates=(candidate,), evidence_refs=tuple(evidence_refs),
    )


def _assessing_result(materialize, element):
    from bim_engine.orchestration import SpecialistResult

    return SpecialistResult(
        skill_id=SKILL_EVIDENCE_VALIDATION, skill_version="1.0.0",
        status="completed",
        observations=(
            {
                "kind": "evidence_assessment",
                "candidate_page_uid": "page-a",
                "candidate_element": element,
                "candidate_property_name": "span_length",
                "candidate_direction": "horizontal",
                "candidate_target_page_uid": "page-b",
                "materialize": materialize,
            },
        ),
    )


def _two_sheet_run(tmp_path):
    return run_pdf_run(
        tmp_path,
        {
            "plan-a.pdf": lambda p: drawing_pdf(
                p, number=ident("20000"), dimensions=((AB, "7200"),)
            ),
            "plan-b.pdf": lambda p: drawing_pdf(
                p, number=ident("20100", discipline="ST"), dimensions=((AB, "7500"),)
            ),
        },
        edges=(("plan-a.pdf", "plan-b.pdf"),),
    )


def test_element_less_nonadmitted_candidate_is_unvalidated_and_explained(tmp_path):
    """Regression (review A F2): a non-admitted candidate is never silently
    ``extracted``, even when it carries no element label."""
    db, _cfg, run_id, _mapping = _two_sheet_run(tmp_path)
    from bim_engine.specialist_planning import plan_specialist_work

    plan = plan_specialist_work(db, run_id)
    report = synthesize(
        run_id, plan=plan,
        results=[_candidate_result(None), _assessing_result(False, None)],
        analysis=_EmptyAnalysis(),
    )
    assert report.candidates[0].evidence_class == EVIDENCE_CLASS_UNVALIDATED
    assert any(
        q.get("origin") == "additional_evidence_required"
        for q in report.unresolved_questions
    )


def test_model_evidence_does_not_shadow_the_additional_evidence_question(tmp_path):
    """Regression (review A F3): model provenance never hides a non-admission."""
    db, _cfg, run_id, _mapping = _two_sheet_run(tmp_path)
    from bim_engine.specialist_planning import plan_specialist_work

    plan = plan_specialist_work(db, run_id)
    report = synthesize(
        run_id, plan=plan,
        results=[
            _candidate_result("GRID A-B", evidence_refs=("model-key",)),
            _assessing_result(False, "GRID A-B"),
        ],
        analysis=_EmptyAnalysis(),
        model_keys=frozenset({"model-key"}),
    )
    assert report.candidates[0].evidence_class == "interpreted"
    # Even model-interpreted evidence must surface the additional-evidence need.
    assert any(
        q.get("origin") == "additional_evidence_required"
        for q in report.unresolved_questions
    )


# ---------------------------------------------------------------------------
# Unresolved-relationship divergence and policy
# ---------------------------------------------------------------------------


def test_unresolved_relationship_stays_visible_and_authorizes_no_comparison(tmp_path):
    project = project_unresolved_relationship(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    origins = {q.get("origin") for q in execution.questions if q.get("status") == "open"}
    assert "relationship_unresolved" in origins
    # No confirmed contradiction is materialised across an unconfirmed edge.
    assert execution.synthesis.candidates == ()
    # The uncertainty is traceable: the question names the missing relationship.
    question = next(
        q for q in execution.questions if q.get("origin") == "relationship_unresolved"
    )
    assert question["resolution_requirement"]


def test_orchestrate_is_deterministic_after_policy_change(tmp_path):
    project = project_unresolved_relationship(tmp_path)
    first = orchestrate(project.db, project.run_id).content_fingerprint()
    second = orchestrate(project.db, project.run_id).content_fingerprint()
    assert first == second
    # The observed divergence is measured, not merely asserted: V1 finds the
    # conflict across the inferred edge, V2 does not.
    from bim_engine.v2_qualification import run_v1_engineering_analysis

    v1 = run_v1_engineering_analysis(project.db, project.config, project.run_id)
    assert len(v1.findings) == 1


def test_nonadmitted_candidate_keeps_coverage_partial(tmp_path, monkeypatch):
    """Regression (review D D1): the additional-evidence question must reach the
    coverage ledger, so coverage can never report `complete` while it is open."""
    import bim_engine.specialist_planning as sp
    from bim_engine.skill_evidence import EvidenceAssessment
    from tests._v2_phase5_fixtures import project_clean_plans

    def _nonadmitting(**kwargs):
        return EvidenceAssessment("uncertain_observation", False, ("forced",), {})

    monkeypatch.setattr(sp, "assess_evidence", _nonadmitting)
    project = project_clean_plans(tmp_path)
    execution = orchestrate(project.db, project.run_id)

    assert any(
        c.evidence_class == "unvalidated" for c in execution.synthesis.candidates
    )
    additional = next(
        q for q in execution.questions
        if q.get("origin") == "additional_evidence_required"
    )
    assert additional.get("status") == "open"
    # The page owning the non-admitted candidate can no longer be complete.
    page_scope = next(
        (c for c in execution.coverage if c.scope_key == additional.get("page_uid")),
        None,
    )
    assert page_scope is not None
    assert page_scope.completeness != "complete"
