"""V2 Phase 3 — evidence-driven specialist planning, routing and execution.

These tests drive *real* synthetic drawing PDFs through the production
extract → index path (``tests._pdf_fixture``) and then through the Phase 3
workflow: requirement derivation, prerequisite resolution, routing, deterministic
execution, coverage and the decision record. No network/model call is made and no
hand-seeded canonical evidence is used (the model observations seeded for the
anti-amplification case are a *model* input, not canonical evidence).
"""

from __future__ import annotations

import inspect
import json
from dataclasses import replace

from bim_engine.constants import (
    EVID_VERIFIED_FACT,
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import (
    EVK_NATIVE_DIMENSION,
    EVK_VECTOR_GEOMETRY,
    EVK_VISUAL_OBSERVATION,
    PRODUCER_MODEL,
    ProducerIdentity,
)
from bim_engine.orchestration import (
    SCOPE_RELATIONSHIP,
    AnalysisRequirement,
    resolve_requirements,
)
from bim_engine.semantic_corroboration import (
    semantic_promotion_allowed,
    verify_collection,
    verify_evidence_claim,
)
from bim_engine.specialist_planning import (
    STATUS_BLOCKED,
    STATUS_INSUFFICIENT,
    V2_SPECIALIST_PLANNING_ENABLED,
    assemble_decision_record,
    derive_requirements,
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


def _plan(db, run_id, collection=None):
    col = collection or build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    execution = run_deterministic_specialists(db, plan, collection=col)
    return col, plan, execution


def _follow_up(plan, origin):
    return next((f for f in plan.follow_up if f.origin == origin), None)


def _seed_model_observation(
    db, run_id, page_uid, *, validation_status="validated",
    element=None, property_name=None, text="9999", pdf_x=100.0, pdf_y=100.0,
    normalized_value=None, requires_further_inspection=False, vrid="vis-p3",
):
    """Seed one real model observation for a page (a model input, not canonical
    evidence). Reuses the production visual store."""
    store = VisualStore(db)
    store.create_visual_run(
        vrid, run_id, "full_sheet", provider="fake", model="m",
        model_version="v1", prompt_version="1.0.0", response_schema_version="1.0.0",
        visual_rule_version="1.0.0", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config={}, manifest_fingerprint="fp",
        index_digest="dg", detection_id=None, authorized=True, is_live=False,
        budget={}, status="planned",
    )
    obs = ValidatedObservation(
        observation_type="dimension", text_seen=text, evidence_text="e",
        pdf_x=pdf_x, pdf_y=pdf_y, element_identifier=element,
        property_name=property_name, validation_status=validation_status,
        normalized_value=normalized_value,
        requires_further_inspection=requires_further_inspection,
    )
    obs.compute_fingerprint(page_uid)
    store.record_observation(
        vrid, run_id, task_id=None, render_id=None, page_uid=page_uid,
        source_identifier=ID_A, obs=obs, provider="fake", model="m",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        input_fingerprint="f",
    )
    return store


# ---------------------------------------------------------------------------
# Routing and prerequisites
# ---------------------------------------------------------------------------


def test_routing_is_evidence_driven_not_page_existence(tmp_path):
    # A page with no evidence must not route a specialist; a blank page must not
    # route anything at all.
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(
                p, number=ID_A, dimensions=((297.0, "7200"),),
            ),
            "blank.pdf": lambda p: blank_pdf(p),
        },
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    routed_pages = {r.page_uid for r in plan.requirements if r.skill_id is not None}
    assert mapping["a.pdf"] in routed_pages
    # No specialist is routed for the blank page; it only yields an explicit
    # evidence-gap requirement (skill_id None).
    assert mapping["blank.pdf"] not in routed_pages
    gap_pages = {r.page_uid for r in plan.requirements if r.skill_id is None}
    assert gap_pages == {mapping["blank.pdf"]}
    # No skill is scheduled for the blank page merely because it exists.
    blank_decisions = [
        d for d in plan.routing.selected if d.page_uid == mapping["blank.pdf"]
    ]
    assert blank_decisions == []


def test_relationship_requirement_needs_evidence_on_both_endpoints(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    page_a = mapping["a.pdf"]
    page_b = mapping["b.pdf"]
    index = col.evidence_index()

    req = AnalysisRequirement(
        requirement_id="r1",
        question="q",
        scope=SCOPE_RELATIONSHIP,
        skill_id=SKILL_DIMENSION_CONSISTENCY,
        skill_version="1.0.0",
        page_uid=page_a,
        target_page_uid=page_b,
        required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
    )
    # Evidence on only one endpoint is insufficient for a cross-drawing analysis.
    only_a = {
        k: e for k, e in index.items() if e.page_uid == page_a
    }
    (availability,) = resolve_requirements([req], only_a)
    assert availability.satisfied is False
    assert EVK_NATIVE_DIMENSION in availability.missing_kinds

    # With both endpoints present the requirement is satisfied.
    (both,) = resolve_requirements([req], index)
    assert both.satisfied is True
    assert {m.page_uid for m in both.matched} == {page_a, page_b}


def test_routing_and_dependencies_are_declared(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    _col, plan, _ex = _plan(db, run_id)
    skills = {(r.skill_id, r.scope) for r in plan.requirements}
    assert (SKILL_DIMENSION_CONSISTENCY, "page") in skills
    assert (SKILL_EVIDENCE_VALIDATION, "page") in skills
    assert (SKILL_DIMENSION_CONSISTENCY, "relationship") in skills

    # The two page-scope readings on different pages are genuinely independent;
    # the validation specialist is dependency-ordered after the dimension output.
    deps = {d.task_dedupe_key: set(d.depends_on) for d in plan.dependencies}
    by_req = {r.dedupe_key(): r for r in plan.requirements}
    dim_keys = {
        k for k, r in by_req.items() if r.skill_id == SKILL_DIMENSION_CONSISTENCY
    }
    val_keys = {
        k for k, r in by_req.items() if r.skill_id == SKILL_EVIDENCE_VALIDATION
    }
    assert dim_keys <= set(plan.independent_requirement_ids)
    assert val_keys.isdisjoint(set(plan.independent_requirement_ids))
    for key in val_keys:
        assert deps[key] & dim_keys


# ---------------------------------------------------------------------------
# Engineering correctness and coverage
# ---------------------------------------------------------------------------


def test_contradictory_dimensions_become_a_candidate_and_contradiction(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    _col, plan, execution = _plan(db, run_id)
    conflicts = [
        c for c in execution.contradictions if c["kind"] == "conflicting_dimension"
    ]
    assert len(conflicts) == 1
    pair = {conflicts[0]["source"]["raw_value"], conflicts[0]["target"]["raw_value"]}
    assert pair == {"7200", "7500"}

    candidates = [c for c in execution.candidates if c["kind"] == "candidate"]
    assert len(candidates) == 1
    cand = candidates[0]
    assert cand["canonical_category"] == VCAT_DIMENSION_CONFLICT
    assert cand["severity"] == "inquiry"  # advisory, never a confirmed defect
    assert cand["skill_id"] == SKILL_DIMENSION_CONSISTENCY
    assert cand["source_page_uid"] in {mapping["a.pdf"], mapping["b.pdf"]}
    # No duplicated target identifier (F6).
    assert len(cand["target_identifiers"]) == len(set(cand["target_identifiers"]))

    # The decision record preserves the candidate with its source evidence.
    record = assemble_decision_record(plan, execution)
    assert record["candidates"] and record["contradictions"]
    assert record["coverage"]


def test_equivalent_measurements_in_different_units_are_not_a_conflict(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(
        tmp_path,
        dims_a=((297.0, "7200"), (537.0, "5400")),
        dims_b=((297.0, "7.2 m"), (537.0, "5400")),
    )
    _col, plan, execution = _plan(db, run_id)
    assert execution.contradictions == ()
    assert execution.candidates == ()
    dim_result = next(
        r for r in execution.results
        if r.skill_id == SKILL_DIMENSION_CONSISTENCY and r.detail.get("equal_pairs")
    )
    assert dim_result.detail["equal_pairs"] >= 1
    assert plan is not None


def test_correct_reference_resolves_and_the_run_can_be_complete(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path, target=ID_B)
    _col, plan, execution = _plan(db, run_id)
    # No unresolved reference question; the collection can report complete.
    assert all(q["origin"] != "reference_resolution" for q in plan.questions)
    collection_coverage = next(
        c for c in plan.coverage if c.scope_kind == "collection"
    )
    assert collection_coverage.completeness == "complete"
    assert collection_coverage.resolved == collection_coverage.planned


def test_incorrect_reference_stays_an_open_question_and_coverage_partial(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path, target=ID_ABSENT)
    _col, plan, execution = _plan(db, run_id)
    question = next(
        q for q in plan.questions if q["origin"] == "reference_resolution"
    )
    assert question["status"] == "open"
    assert question["missing_kind"] == "missing_evidence"
    # The unresolved question is preserved, not discarded.
    assert any(
        q["origin"] == "reference_resolution" for q in execution.unresolved_questions
    )
    page_coverage = next(
        c for c in plan.coverage
        if c.scope_kind == "page" and c.scope_key == mapping["a.pdf"]
    )
    assert page_coverage.completeness != "complete"
    collection_coverage = next(
        c for c in plan.coverage if c.scope_kind == "collection"
    )
    assert collection_coverage.completeness != "complete"
    assert collection_coverage.open_questions == 1

    proposal = _follow_up(plan, "reference_resolution")
    assert proposal is not None
    assert proposal.decision is not None and proposal.decision.necessary is False
    # The ledger fields required before any spend are all present.
    assert proposal.engineering_question
    assert proposal.missing_information
    assert proposal.why_inspection_could_resolve
    assert proposal.effect_on_coverage
    assert proposal.existing_evidence


def test_incomplete_extraction_is_flagged_with_a_justified_followup(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    col, plan, execution = _plan(db, run_id)
    # Nothing is fabricated: no *skill* is scheduled for a page with no evidence,
    # but the planner records an explicit evidence-gap requirement so the page can
    # never be reported as covered.
    routed = [r for r in plan.requirements if r.skill_id is not None]
    assert not routed
    gap = [r for r in plan.requirements if r.skill_id is None]
    assert gap and gap[0].page_uid == mapping["blank.pdf"]
    assert EVK_VISUAL_OBSERVATION in gap[0].required_evidence_kinds
    gap_availability = next(
        a for a in plan.availability if a.requirement_id == gap[0].requirement_id
    )
    assert gap_availability.satisfied is False
    assert EVK_VISUAL_OBSERVATION in gap_availability.missing_kinds
    # The page is demonstrably not covered.
    page_coverage = next(
        c for c in plan.coverage
        if c.scope_kind == "page" and c.scope_key == mapping["blank.pdf"]
    )
    assert page_coverage.completeness != "complete"

    question = next(
        q for q in plan.questions if q["origin"] == "native_evidence_incomplete"
    )
    proposal = _follow_up(plan, "native_evidence_incomplete")
    assert proposal is not None and proposal.decision is not None
    assert proposal.decision.necessary is True
    assert "higher-resolution" in proposal.why_inspection_could_resolve
    # A follow-up is *proposed*, never executed: no candidate or observation was
    # fabricated for the unreadable page.
    assert execution.candidates == ()
    gap_result = next(
        r for r in execution.results if r.status == STATUS_INSUFFICIENT
    )
    assert gap_result.skill_id == ""
    assert question["missing_kind"] == "missing_evidence"
    assert col is not None


def test_ambiguous_combined_label_is_preserved_but_not_compared(tmp_path):
    # Both pages carry *only* combined/ambiguous tokens: nothing is comparable.
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path,
        dims_a=((297.0, "7200,5400 mm"),),
        dims_b=((297.0, "7500,5400 mm"),),
    )
    _col, plan, execution = _plan(db, run_id)
    readings = [
        o
        for r in execution.results
        for o in r.observations
        if o.get("kind") == "dimension_reading"
    ]
    ambiguous = [o for o in readings if o["raw_value"] == "7200,5400 mm"]
    assert ambiguous and ambiguous[0]["comparable"] is False
    # The combined tokens produced no false conflict.
    assert execution.contradictions == ()
    # A page with dimension tokens but no comparable reading is not reported as
    # covered: the ambiguity stays visible as an open question.
    questions = [
        q for q in plan.questions if q["origin"] == "dimensions_not_comparable"
    ]
    assert {q["page_uid"] for q in questions} == {mapping["a.pdf"], mapping["b.pdf"]}
    for page_uid in (mapping["a.pdf"], mapping["b.pdf"]):
        cov = next(
            c for c in plan.coverage if c.scope_kind == "page" and c.scope_key == page_uid
        )
        assert cov.completeness != "complete"
    collection = next(c for c in plan.coverage if c.scope_kind == "collection")
    assert collection.completeness != "complete"


# ---------------------------------------------------------------------------
# Model assertions, conflicting conclusions, anti-amplification
# ---------------------------------------------------------------------------


def test_model_assertion_never_becomes_a_verified_fact(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    index = col.evidence_index()
    dim = next(
        e for e in index.values()
        if e.evidence_kind == EVK_NATIVE_DIMENSION and e.page_uid == mapping["a.pdf"]
    )
    model_claim = replace(
        dim, producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="p", model="m")
    )
    assert semantic_promotion_allowed(db, run_id, model_claim) is False
    verification = verify_evidence_claim(db, run_id, model_claim)
    assert verification.verified is False
    assert verification.outcome == "unsupported"
    # A conflicting deterministic specialist conclusion remains corroborated.
    idx = verify_collection(db, col)
    assert idx.get(dim.identity_key).verified is True
    assert dim.evidence_level == EVID_VERIFIED_FACT


def test_model_flagged_followup_is_not_reauthorized(tmp_path):
    """DEMO21 negative regression: a model request for more inspection is not a
    licence for a paid follow-up."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    store = VisualStore(db)
    store.create_visual_run(
        "vis-p3", run_id, "full_sheet", provider="fake", model="m",
        model_version="v1", prompt_version="1.0.0", response_schema_version="1.0.0",
        visual_rule_version="1.0.0", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config={}, manifest_fingerprint="fp",
        index_digest="dg", detection_id=None, authorized=True, is_live=False,
        budget={}, status="planned",
    )
    obs = ValidatedObservation(
        observation_type="dimension", text_seen="9999", evidence_text="e",
        pdf_x=297.0, pdf_y=697.0, requires_further_inspection=True,
    )
    obs.compute_fingerprint(mapping["a.pdf"])
    store.record_observation(
        "vis-p3", run_id, task_id=None, render_id=None, page_uid=mapping["a.pdf"],
        source_identifier=ID_A, obs=obs, provider="fake", model="m",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        input_fingerprint="f",
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    proposal = _follow_up(plan, "model_requested_followup")
    assert proposal is not None
    assert proposal.decision is not None
    assert proposal.decision.necessary is False
    assert proposal.decision.already_investigated is True


# ---------------------------------------------------------------------------
# Shared evidence, determinism, fail-closed, isolation
# ---------------------------------------------------------------------------


def test_specialists_share_one_canonical_evidence_without_re_extraction(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    from bim_engine.cross_drawing import build_cross_drawing_graph
    from bim_engine import skill_dimension

    graph = build_cross_drawing_graph(db, run_id)

    calls = {"n": 0}
    original = skill_dimension.extract_native_dimensions

    def _counting(*args, **kwargs):  # pragma: no cover - must not run
        calls["n"] += 1
        return original(*args, **kwargs)

    skill_dimension.extract_native_dimensions = _counting
    try:
        plan = plan_specialist_work(db, run_id, collection=col, graph=graph)
        execution = run_deterministic_specialists(
            db, plan, collection=col, graph=graph
        )
    finally:
        skill_dimension.extract_native_dimensions = original

    # Neither planning nor execution re-extracted a page from the database.
    assert calls["n"] == 0
    # Two eligible specialists consumed the same canonical evidence identity.
    shared = {
        s.identity_key: s for s in plan.shared_evidence
    }
    dim = next(
        e for e in col.evidence_index().values()
        if e.evidence_kind == EVK_NATIVE_DIMENSION
    )
    assert dim.identity_key in shared
    assert shared[dim.identity_key].reuse_count >= 1
    assert shared[dim.identity_key].avoids_duplicate_perception is True
    assert execution.status == "completed"


def test_plan_and_execution_are_byte_reproducible(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    _col, plan1, ex1 = _plan(db, run_id)
    _col2, plan2, ex2 = _plan(db, run_id)
    assert plan1.fingerprint() == plan2.fingerprint()
    assert ex1.fingerprint() == ex2.fingerprint()
    assert plan1.to_dict() == plan2.to_dict()
    rec1 = assemble_decision_record(plan1, ex1)
    rec2 = assemble_decision_record(plan2, ex2)
    assert json.dumps(rec1, sort_keys=True) == json.dumps(rec2, sort_keys=True)


def test_unsatisfied_and_blocked_requirements_fail_closed(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col, plan, _ex = _plan(db, run_id)
    # Force every requirement's prerequisites to be unmet by resolving against an
    # empty evidence index.
    forced = resolve_requirements(plan.requirements, {}, known_envelopes={})
    assert all(not a.satisfied for a in forced)
    plan2 = replace(plan, availability=forced)
    execution = run_deterministic_specialists(db, plan2, collection=col)
    statuses = {r.skill_id: r.status for r in execution.results}
    assert STATUS_INSUFFICIENT in {r.status for r in execution.results}
    # The validation specialist is released fail-closed, never runs on empty input.
    validation = [
        r for r in execution.results if r.skill_id == SKILL_EVIDENCE_VALIDATION
    ]
    assert validation and all(r.status == STATUS_BLOCKED for r in validation)
    assert execution.candidates == ()
    assert statuses


def test_different_collections_produce_different_digests(tmp_path):
    db1, _cfg, run_id1, _m1 = _two_sheets(tmp_path / "x")
    db2, _cfg2, run_id2, _m2 = _two_sheets(
        tmp_path / "y", dims_a=((297.0, "6000"), (537.0, "5400"))
    )
    _c1, plan1, _e1 = _plan(db1, run_id1)
    _c2, plan2, _e2 = _plan(db2, run_id2)
    assert plan1.input_digest != plan2.input_digest
    assert plan1.fingerprint() != plan2.fingerprint()


def test_phase3_module_is_read_only_offline_and_off_by_default(tmp_path):
    import bim_engine.specialist_planning as sp

    assert V2_SPECIALIST_PLANNING_ENABLED is False
    low = inspect.getsource(sp).lower()
    for forbidden in (
        "insert into", "update ", "delete from", "drop table", "create table",
        "executescript", ".commit(", "requests", "httpx", "urllib", "socket",
        "locals" + "appdata", "teikning" + "ayfirferd",
    ):
        assert forbidden not in low, f"specialist_planning contains {forbidden!r}"

    # No production module imports the Phase 3 workflow. The Phase 4
    # orchestrator (also off by default and imported by no production module) and
    # the Phase 5 qualification/integration modules (qualification-only, off by
    # default, imported by no production module) are the only allowed V2
    # consumers.
    import pathlib

    engine = pathlib.Path(sp.__file__).parent
    importers = []
    for path in engine.glob("*.py"):
        if path.name == "specialist_planning.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "specialist_planning" in text:
            importers.append(path.name)
    assert set(importers) <= {
        "orchestrator.py", "v2_qualification.py", "v2_lifecycle.py",
        # Phase 7: the DEV-only integrated runtime (off by default, inert unless
        # BIM_V2_DEV=1) consumes the planner through the real engine.
        "v2_dev_runtime.py",
    }

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    before = db.get_meta("schema_version")
    _plan(db, run_id)
    assert db.get_meta("schema_version") == before == str(SCHEMA_VERSION)


# ---------------------------------------------------------------------------
# Adversarial-review regressions
# ---------------------------------------------------------------------------


def test_low_trust_observation_does_not_crash_and_is_not_reauthorized(tmp_path):
    """F1: a low-trust model observation whose element/property bind a native
    dimension must not crash the planner. F2: a model low-trust read is not a
    fresh paid follow-up."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    _seed_model_observation(
        db, run_id, mapping["a.pdf"], validation_status=VALID_QUARANTINED,
        element="GRID A-B", property_name="span_length", text="7200",
        pdf_x=297.0, pdf_y=697.0,
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)  # must not raise
    proposal = _follow_up(plan, "low_trust_observation")
    assert proposal is not None and proposal.decision is not None
    assert proposal.decision.necessary is False
    assert proposal.decision.already_investigated is True
    assert proposal.equivalent_evidence_exists is True


def test_evidence_gap_is_not_satisfied_by_unsupported_model_evidence(tmp_path):
    """F3: the evidence-gap prerequisite must not be closed by an
    ``unsupported_claim`` model envelope."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    _seed_model_observation(
        db, run_id, mapping["blank.pdf"], validation_status=VALID_REJECTED,
        text="9999",
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    gap = next(r for r in plan.requirements if r.skill_id is None)
    availability = next(
        a for a in plan.availability if a.requirement_id == gap.requirement_id
    )
    assert availability.satisfied is False
    assert EVK_VISUAL_OBSERVATION in availability.missing_kinds
    page_coverage = next(
        c for c in plan.coverage
        if c.scope_kind == "page" and c.scope_key == mapping["blank.pdf"]
    )
    assert page_coverage.completeness != "complete"


class _FakeGraph:
    """A graph whose router-candidate set and resolved set disagree (F4)."""

    def __init__(self, real, resolved):
        self.relationships = real.relationships
        self.unresolved = real.unresolved
        self._candidates = real.candidate_pairs()
        self._resolved = resolved

    def candidate_pairs(self):
        return self._candidates

    def resolved_page_pairs(self):
        return self._resolved

    def relationships_between(self, a, b):
        return ()


def test_routed_but_unresolved_pair_is_surfaced_not_reported_covered(tmp_path):
    """F4: a pair the router schedules but whose edge is unresolved must not be
    silently reported as a covered cross-drawing comparison."""
    from bim_engine.cross_drawing import build_cross_drawing_graph

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    real = build_cross_drawing_graph(db, run_id)
    assert real.candidate_pairs()
    plan = plan_specialist_work(
        db, run_id, collection=col, graph=_FakeGraph(real, frozenset())
    )
    assert not [r for r in plan.requirements if r.scope == SCOPE_RELATIONSHIP]
    questions = [
        q for q in plan.questions if q["origin"] == "relationship_unresolved"
    ]
    assert questions
    collection_coverage = next(
        c for c in plan.coverage if c.scope_kind == "collection"
    )
    assert collection_coverage.completeness != "complete"


def test_selected_skill_without_declared_evidence_kinds_does_not_run(tmp_path):
    """F7: fail closed instead of emitting a vacuous (trivially satisfied)
    requirement."""
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    _col, plan, _ex = _plan(db, run_id)
    assert plan.routing.selected
    # A mapping that declares no kinds for the shipped skills yields no
    # requirement (rather than a trivially-satisfied one).
    assert derive_requirements(
        run_id, plan.routing, evidence_kinds={"unrelated_skill": ("native_text",)}
    ) == ()


def test_native_reading_binding_is_value_aware_not_arbitrary(tmp_path):
    """N1: several native dimensions can share an element/property pair; the
    binding must use the observed value, never pick an arbitrary candidate."""
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path,
        dims_a=((250.0, "7100"), (300.0, "7200"), (350.0, "7300")),
        dims_b=((297.0, "5400"),),
    )
    _seed_model_observation(
        db, run_id, mapping["a.pdf"], validation_status=VALID_QUARANTINED,
        element="GRID A-B", property_name="span_length", text="7300",
        normalized_value={"family": "length", "unit": "mm", "value": 7300.0},
        pdf_x=350.0, pdf_y=697.0,
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    proposal = _follow_up(plan, "low_trust_observation")
    assert proposal is not None and proposal.decision is not None
    # The observation exactly agrees with the 7300 native dimension: no conflict.
    assert proposal.conflicting_evidence == ()
    assert proposal.decision.native_answer_available is True
    assert proposal.decision.necessary is False


def test_real_graph_relationship_sets_are_consistent(tmp_path):
    """N3: on a real run the compared (resolved) pair set is a subset of the
    routed candidate set, so no legitimate comparison is dropped and the compared
    set is not widened."""
    """N3: on a real run the compared (resolved) pair set is a subset of the
    routed candidate set, so no legitimate comparison is dropped and the compared
    set is not widened."""
    from bim_engine.cross_drawing import build_cross_drawing_graph

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    graph = build_cross_drawing_graph(db, run_id)
    candidates = {frozenset(p) for p in graph.candidate_pairs()}
    resolved = set(graph.resolved_page_pairs())
    assert resolved
    assert resolved <= candidates


def test_quarantined_native_dimension_is_not_a_comparison_candidate(tmp_path):
    """Review W1: a quarantined/ambiguous native token (value 0.0 placeholder,
    comparable False) must never bind as a conflict or a native answer."""
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path,
        dims_a=((297.0, "7200,5400 mm"),),
        dims_b=((297.0, "5400"),),
    )
    _seed_model_observation(
        db, run_id, mapping["a.pdf"], validation_status=VALID_QUARANTINED,
        element="GRID A-B", property_name="measurement", text="7300",
        normalized_value={"family": "length", "unit": "mm", "value": 7300.0},
        pdf_x=297.0, pdf_y=697.0,
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    proposal = _follow_up(plan, "low_trust_observation")
    assert proposal is not None and proposal.decision is not None
    assert proposal.conflicting_evidence == ()
    assert proposal.decision.native_answer_available is False
    assert proposal.decision.necessary is False


def test_satisfied_evidence_gap_leaves_no_false_open_question(tmp_path):
    """Review W2: a trusted visual read closes the readability gap, so there must
    be no contradictory open gap question and no paid follow-up proposal."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    _seed_model_observation(
        db, run_id, mapping["blank.pdf"], validation_status="validated", text="9999"
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    gap = next(r for r in plan.requirements if r.skill_id is None)
    availability = next(
        a for a in plan.availability if a.requirement_id == gap.requirement_id
    )
    assert availability.satisfied is True
    assert not [q for q in plan.questions if q["origin"] == "native_evidence_incomplete"]
    assert _follow_up(plan, "native_evidence_incomplete") is None
    # No *question* remains open for the page: the satisfied gap does not leave a
    # contradictory open question behind. (Any remaining page partiality would be
    # a separate, unsatisfied requirement, not a stale gap question.)
    assert plan.questions == ()
    collection_coverage = next(
        c for c in plan.coverage if c.scope_kind == "collection"
    )
    assert collection_coverage.open_questions == 0


def test_weak_visual_evidence_does_not_close_the_gap_but_suppresses_a_re_read(tmp_path):
    """A merely-present but semantically insufficient observation (uncertain,
    and even a rejected one) must not close the readability gap; a further read is
    nonetheless suppressed because the region was already inspected."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    # VALID_APPROXIMATE is trusted but the level is a plain candidate; use an
    # *inference-only* weak observation by marking it rejected for the strongest
    # case: unsupported evidence must never close the gap.
    _seed_model_observation(
        db, run_id, mapping["blank.pdf"], validation_status=VALID_REJECTED, text="9999"
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    gap = next(r for r in plan.requirements if r.skill_id is None)
    availability = next(
        a for a in plan.availability if a.requirement_id == gap.requirement_id
    )
    assert availability.satisfied is False
    assert [q for q in plan.questions if q["origin"] == "native_evidence_incomplete"]
    proposal = _follow_up(plan, "native_evidence_incomplete")
    assert proposal is not None and proposal.decision is not None
    # The unusable observation does not close the gap and is not *equivalent
    # evidence*; the region was nonetheless already inspected, so no redundant
    # paid read is proposed.
    assert proposal.decision.necessary is False
    assert proposal.equivalent_evidence_exists is False
    assert proposal.existing_evidence == ()


def test_stale_evidence_generation_fails_closed(tmp_path):
    """A previously-accepted envelope from an old producer generation must not be
    silently reused (the fail-closed boundary lives in ``resolve_requirements``)."""
    from dataclasses import replace as _replace

    from bim_engine.evidence_envelope import PRODUCER_DETERMINISTIC, ProducerIdentity
    from bim_engine.orchestration import SCOPE_PAGE

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    index = col.evidence_index()
    env = next(
        e for e in index.values() if e.evidence_kind == EVK_NATIVE_DIMENSION
    )
    req = AnalysisRequirement(
        requirement_id="r-stale", question="q", scope=SCOPE_PAGE,
        skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
        page_uid=env.page_uid, required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
    )
    (current,) = resolve_requirements([req], index)
    assert current.satisfied is True

    matched_key = current.matched[0].identity_key
    matched_env = index[matched_key]
    stale = _replace(
        matched_env,
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC, prompt_version="old"),
    )
    (stale_availability,) = resolve_requirements(
        [req], index, known_envelopes={matched_key: stale}
    )
    assert stale_availability.satisfied is False
    assert "generation" in stale_availability.reason


def test_multiple_cross_drawing_dependencies_are_ordered(tmp_path):
    id_c = "77031-TC-902-20300-3-00-001"
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(
                p, number=ID_A, dimensions=((297.0, "7200"),),
                callouts=({"target": ID_B, "marker_label": "A11", "glyph": "SECT"},),
            ),
            "b.pdf": lambda p: drawing_pdf(
                p, number=ID_B, dimensions=((297.0, "7500"),),
                callouts=({"target": id_c, "marker_label": "A12", "glyph": "SECT"},),
            ),
            "c.pdf": lambda p: drawing_pdf(p, number=id_c, dimensions=((297.0, "9900"),)),
        },
        edges=(("a.pdf", "b.pdf"), ("b.pdf", "c.pdf")),
    )
    col, plan, execution = _plan(db, run_id)
    rel = [r for r in plan.requirements if r.scope == SCOPE_RELATIONSHIP]
    assert len(rel) == 2
    assert all(a.satisfied for a in plan.availability)
    # The middle page participates in two relationships; its validation
    # requirement is dependency-ordered after both, and is not independent.
    b_val = next(
        r for r in plan.requirements
        if r.skill_id == SKILL_EVIDENCE_VALIDATION and r.page_uid == mapping["b.pdf"]
    )
    deps = {d.task_dedupe_key: set(d.depends_on) for d in plan.dependencies}
    rel_keys = {r.dedupe_key() for r in rel}
    assert len(deps[b_val.dedupe_key()] & rel_keys) == 2
    assert b_val.dedupe_key() not in set(plan.independent_requirement_ids)
    # Both relationships produced a structured result.
    rel_results = [
        r for r in execution.results if r.skill_id == SKILL_DIMENSION_CONSISTENCY
        and r.detail.get("observations_compared")
    ]
    assert len(rel_results) >= 2


def test_optimized_coverage_matches_direct_computation(tmp_path):
    """The indexed `_coverage` must equal the public contract applied directly."""
    from bim_engine.orchestration import SCOPE_COLLECTION, SCOPE_PAGE, build_coverage

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col, plan, _ex = _plan(db, run_id)

    expected_collection = build_coverage(
        SCOPE_COLLECTION, run_id, plan.requirements, plan.availability, plan.questions
    )
    actual_collection = next(
        c for c in plan.coverage if c.scope_kind == SCOPE_COLLECTION
    )
    assert actual_collection.to_dict() == expected_collection.to_dict()

    page_uid = col.drawings[0].page_uid
    page_reqs = [r for r in plan.requirements if r.page_uid == page_uid]
    page_ids = {r.requirement_id for r in page_reqs}
    page_avail = [
        a for a in plan.availability if a.requirement_id in page_ids
    ]
    page_qs = [q for q in plan.questions if q.get("page_uid") == page_uid]
    expected_page = build_coverage(SCOPE_PAGE, page_uid, page_reqs, page_avail, page_qs)
    actual_page = next(
        c for c in plan.coverage
        if c.scope_kind == SCOPE_PAGE and c.scope_key == page_uid
    )
    assert actual_page.to_dict() == expected_page.to_dict()


def test_equal_measurements_in_different_units_are_not_a_false_conflict(tmp_path):
    """R1: a native ``7200`` (mm) and an observation ``7.2 m`` agree; the shared
    unit rule must be used, never a raw magnitude comparison."""
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path,
        dims_a=((297.0, "7200"),),
        dims_b=((297.0, "5400"),),
    )
    _seed_model_observation(
        db, run_id, mapping["a.pdf"], validation_status=VALID_QUARANTINED,
        element="GRID A-B", property_name="span_length", text="7.2 m",
        normalized_value={"family": "length", "unit": "m", "value": 7.2},
        pdf_x=297.0, pdf_y=697.0,
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    proposal = _follow_up(plan, "low_trust_observation")
    assert proposal is not None and proposal.decision is not None
    assert proposal.conflicting_evidence == ()
    assert proposal.decision.native_answer_available is True


def test_assemble_plan_derives_coverage_from_availability(tmp_path):
    """R2: `assemble_plan` must derive collection coverage from the resolved
    availability, so a caller cannot rubber-stamp a false `complete`."""
    import inspect

    from bim_engine.orchestration import SCOPE_PAGE, assemble_plan, resolve_requirements

    assert "collection_coverage" not in inspect.signature(assemble_plan).parameters

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    index = col.evidence_index()
    req = AnalysisRequirement(
        requirement_id="r", question="q", scope=SCOPE_PAGE,
        skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
        page_uid=col.drawings[0].page_uid,
        required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
    )
    unsatisfied = resolve_requirements([req], {})
    plan = assemble_plan(
        run_id,
        requirements=[req],
        evidence_index=index,
        questions=[{"question_id": "q1", "status": "open"}],
        availability=unsatisfied,
    )
    assert plan.availability[0].satisfied is False
    assert plan.coverage[0].completeness != "complete"
    assert plan.unresolved_questions


def test_relationship_coverage_aggregates_by_pair(tmp_path):
    """R3: two relationship-scope requirements on the same pair yield one row."""
    from dataclasses import replace as _replace

    from bim_engine.orchestration import SCOPE_RELATIONSHIP
    from bim_engine.specialist_planning import _coverage

    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    a, b = mapping["a.pdf"], mapping["b.pdf"]
    r1 = AnalysisRequirement(
        requirement_id="r1", question="q", scope=SCOPE_RELATIONSHIP,
        skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
        page_uid=a, target_page_uid=b, required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
    )
    r2 = _replace(r1, requirement_id="r2", skill_id="another_relationship_skill")
    # A requirement covering the same unordered pair with reversed endpoints must
    # not create a second row (N4).
    r3 = _replace(r1, requirement_id="r3", page_uid=b, target_page_uid=a)
    availability = resolve_requirements([r1, r2, r3], col.evidence_index())
    coverage = _coverage(col, [r1, r2, r3], availability, [])
    relationship_rows = [c for c in coverage if c.scope_kind == SCOPE_RELATIONSHIP]
    assert len(relationship_rows) == 1
    assert relationship_rows[0].planned == 3


def test_native_reading_refuses_non_finite_and_unknown_units():
    """N1/N2: an unlisted length unit or a non-finite magnitude is refused (never
    a crash, never a false conflict)."""
    from bim_engine.specialist_planning import _normalized_reading_key

    assert _normalized_reading_key(3.0, "ft", "length") is None
    assert _normalized_reading_key(7200.0, "", "length") is None
    assert _normalized_reading_key(float("nan"), "mm", "length") is None
    assert _normalized_reading_key(float("inf"), "mm", "length") is None
    assert _normalized_reading_key(7200.0, "mm", "length") == ("length", 7200.0)
    assert _normalized_reading_key(7.2, "m", "length") == ("length", 7200.0)


def test_unknown_length_unit_observation_does_not_crash_planning(tmp_path):
    """N1: a length-family observation with an unlisted unit must not crash."""
    db, _cfg, run_id, mapping = _two_sheets(
        tmp_path,
        dims_a=((297.0, "7200"),),
        dims_b=((297.0, "5400"),),
    )
    _seed_model_observation(
        db, run_id, mapping["a.pdf"], validation_status=VALID_QUARANTINED,
        element="GRID A-B", property_name="span_length", text="3 ft",
        normalized_value={"family": "length", "unit": "ft", "value": 3.0},
        pdf_x=297.0, pdf_y=697.0,
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)  # must not raise
    proposal = _follow_up(plan, "low_trust_observation")
    assert proposal is not None and proposal.decision is not None
    assert proposal.conflicting_evidence == ()
    assert proposal.decision.native_answer_available is False
