"""V2 Phase 4 — orchestrator reliability, lifecycle safety and isolation.

Real synthetic PDFs through the production extract → index path, then the Phase 4
orchestrator under adversarial conditions: worker failure, cancellation,
dependency cycles, missing prerequisites, stale evidence, cross-project
isolation, read-only/provider-free execution, and the DEMO21 amplification
negative regression. No provider call and no production write occurs.
"""

from __future__ import annotations

import pathlib
import threading
from dataclasses import replace

import pytest

from bim_engine.constants import (
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import EVK_VECTOR_GEOMETRY
from bim_engine.orchestration import (
    AnalysisRequirement,
    TaskDependency,
)
from bim_engine.orchestrator import (
    V2_ORCHESTRATOR_ENABLED,
    SnapshotStaleError,
    assert_snapshot_current,
    build_evidence_snapshot,
    dependency_waves,
    orchestrate,
    run_from_plan,
)
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.visual_schema import ValidatedObservation
from bim_engine.visual_store import VisualStore
from tests._pdf_fixture import (
    add_page_relationships,
    blank_pdf,
    drawing_pdf,
    run_pdf_run,
)

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"
ID_ABSENT = "77031-TC-902-20200-3-20-001"


def _two_sheets(
    tmp_path,
    *,
    dims_a=((297.0, "7200"), (537.0, "5400")),
    dims_b=((297.0, "7500"), (537.0, "5400")),
    target=ID_ABSENT,
):
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=dims_a,
            callouts=({"target": target, "marker_label": "A12", "glyph": "SECT"},),
        ),
        "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=dims_b),
    }
    return run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))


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


def _record(store, vrid, run_id, page_uid, obs):
    obs.compute_fingerprint(page_uid)
    store.record_observation(
        vrid, run_id, task_id=None, render_id=None, page_uid=page_uid,
        source_identifier=ID_A, obs=obs, provider="fake", model="m",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        input_fingerprint="f",
    )


# ---------------------------------------------------------------------------
# Failure isolation and cancellation
# ---------------------------------------------------------------------------


def test_worker_exception_is_isolated_and_dependent_blocks(tmp_path, monkeypatch):
    import bim_engine.orchestrator as orch

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    real = orch.execute_single_requirement

    def boom(db, *, run_id, collection, graph, requirement, availability, analysis,
             prior_contradictions=()):
        if requirement.skill_id == SKILL_DIMENSION_CONSISTENCY:
            raise RuntimeError("synthetic worker failure")
        return real(
            db, run_id=run_id, collection=collection, graph=graph,
            requirement=requirement, availability=availability, analysis=analysis,
            prior_contradictions=prior_contradictions,
        )

    monkeypatch.setattr(orch, "execute_single_requirement", boom)
    ex = orch.orchestrate(db, run_id, collection=col)
    # The failure is isolated and visible; the run does not crash.
    assert ex.status == "error"
    assert any(r.status == "error" for r in ex.results)
    # The dependent validation is released fail-closed, never run on bad input.
    validation = [r for r in ex.results if r.skill_id == SKILL_EVIDENCE_VALIDATION]
    assert validation and all(r.status == "blocked" for r in validation)
    # No candidate is fabricated for the failed specialist.
    assert ex.synthesis.candidates == ()


def test_cancellation_stops_scheduling(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    cancel = threading.Event()
    cancel.set()
    ex = orchestrate(db, run_id, collection=col, cancel_event=cancel, max_workers=2)
    assert ex.status == "cancelled"
    assert any(r.status == "cancelled" for r in ex.results)
    assert ex.synthesis.candidates == ()


def test_dependency_cycle_fails_open_deterministically():
    from bim_engine.orchestration import SCOPE_PAGE

    reqs = [
        AnalysisRequirement(requirement_id="r1", question="q", scope=SCOPE_PAGE,
                            page_uid="p1"),
        AnalysisRequirement(requirement_id="r2", question="q", scope=SCOPE_PAGE,
                            page_uid="p2"),
    ]
    deps = [
        TaskDependency(task_dedupe_key=reqs[0].dedupe_key(),
                       depends_on=(reqs[1].dedupe_key(),)),
        TaskDependency(task_dedupe_key=reqs[1].dedupe_key(),
                       depends_on=(reqs[0].dedupe_key(),)),
    ]
    first = dependency_waves(reqs, deps)
    second = dependency_waves(reqs, deps)
    assert first == second  # deterministic, no infinite loop
    keys = {k for w in first for k in w.requirement_keys}
    assert keys == {r.dedupe_key() for r in reqs}


def test_missing_prerequisite_blocks_dependent(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    # A requirement whose evidence can never be present (vector geometry is a
    # declared-but-unpersisted extension point) plus a dependent that must never
    # run on empty input.
    missing = AnalysisRequirement(
        requirement_id="missing-evi", question="q", page_uid=col.drawings[0].page_uid,
        skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
        required_evidence_kinds=(EVK_VECTOR_GEOMETRY,),
    )
    dependent = AnalysisRequirement(
        requirement_id="dep", question="q", page_uid=col.drawings[0].page_uid,
        skill_id=SKILL_EVIDENCE_VALIDATION, skill_version="1.0.0",
        required_evidence_kinds=(EVK_VECTOR_GEOMETRY,),
    )
    augmented = replace(
        plan,
        requirements=(*plan.requirements, missing, dependent),
        dependencies=(
            *plan.dependencies,
            TaskDependency(task_dedupe_key=missing.dedupe_key(), depends_on=()),
            TaskDependency(
                task_dedupe_key=dependent.dedupe_key(),
                depends_on=(missing.dedupe_key(),),
            ),
        ),
    )
    ex = run_from_plan(db, augmented, collection=col)
    statuses = {r.status for r in ex.results}
    assert "insufficient" in statuses
    assert "blocked" in statuses
    # Coverage is not complete while a requirement is unsatisfied.
    collection_cov = next(c for c in ex.coverage if c.scope_kind == "collection")
    assert collection_cov.completeness != "complete"


# ---------------------------------------------------------------------------
# Evidence snapshot / source revision
# ---------------------------------------------------------------------------


def test_stale_snapshot_fails_closed(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=col)
    assert_snapshot_current(snapshot, col)  # current evidence is fine
    stale = replace(snapshot, collection_digest="0" * 64)
    with pytest.raises(SnapshotStaleError):
        assert_snapshot_current(stale, col)
    plan = plan_specialist_work(db, run_id, collection=col)
    with pytest.raises(SnapshotStaleError):
        run_from_plan(db, plan, collection=col, snapshot=stale)


def test_different_collections_have_disjoint_evidence(tmp_path):
    db1, _c1, run1, _m1 = _two_sheets(tmp_path / "x")
    db2, _c2, run2, _m2 = _two_sheets(
        tmp_path / "y", dims_a=((297.0, "6000"),), dims_b=((297.0, "6100"),)
    )
    snap1 = build_evidence_snapshot(db1, run1)
    snap2 = build_evidence_snapshot(db2, run2)
    assert snap1.run_id != snap2.run_id
    assert set(snap1.index()).isdisjoint(set(snap2.index()))
    assert snap1.fingerprint() != snap2.fingerprint()


# ---------------------------------------------------------------------------
# Read-only / provider-free / off-by-default isolation
# ---------------------------------------------------------------------------


def test_orchestrator_is_read_only_and_makes_no_provider_request(tmp_path):
    import inspect

    import bim_engine.orchestrator as orch

    assert V2_ORCHESTRATOR_ENABLED is False
    source = inspect.getsource(orch)
    for forbidden in (
        "import requests", "httpx", "urllib", "socket.socket",
        "locals" + "appdata", "teikning" + "ayfirferd",
        "insert into", "delete from", "drop table", "create table",
        "executescript", ".commit(",
    ):
        assert forbidden not in source.lower(), f"orchestrator contains {forbidden!r}"

    # No production module imports the Phase 4 orchestrator (off by default). The
    # Phase 5 qualification/integration modules (qualification-only, off by
    # default) are the only allowed V2 consumers.
    engine = pathlib.Path(orch.__file__).parent
    importers = []
    for path in engine.glob("*.py"):
        if path.name == "orchestrator.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "orchestrator import" in text or "import orchestrator" in text:
            importers.append(path.name)
    assert set(importers) <= {
        "v2_qualification.py", "v2_lifecycle.py",
        # Phase 7: the DEV-only integrated runtime (off by default).
        "v2_dev_runtime.py",
    }

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    writes: list[int] = []

    def _authorizer(action, arg1, arg2, dbname, trigger):
        if action in (9, 18, 23):  # SQLITE_DELETE / INSERT / UPDATE
            writes.append(action)
        return 0  # SQLITE_OK

    db.conn.set_authorizer(_authorizer)
    try:
        ex = orchestrate(db, run_id)
    finally:
        db.conn.set_authorizer(None)
    assert writes == [], f"the orchestrator wrote to the database: {writes}"
    assert ex.provider_requests == 0
    assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
    # No visual task was queued (no provider dispatch path was reached).
    tables = {
        r[0] for r in db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    if "visual_tasks" in tables:
        queued = db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_tasks"
        ).fetchone()["n"]
        assert queued == 0


# ---------------------------------------------------------------------------
# DEMO21 amplification negative regression
# ---------------------------------------------------------------------------


def test_large_population_of_flagged_observations_does_not_amplify(tmp_path):
    """DEMO21: a large population of already-supported observations must not
    automatically create thousands of necessary new inspections."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    store = _seed_visual_run(db, run_id, "vis-p4-stress")
    for i in range(80):
        _record(
            store, "vis-p4-stress", run_id, mapping["a.pdf"],
            ValidatedObservation(
                observation_type="dimension", text_seen=str(9000 + i),
                evidence_text="e", pdf_x=100.0 + i, pdf_y=200.0,
                requires_further_inspection=True,
            ),
        )
    ex = orchestrate(db, run_id)
    flagged = [
        f for f in ex.follow_up if f.origin == "model_requested_followup"
    ]
    assert len(flagged) >= 80
    # Not one model-flagged observation is re-authorized as a paid inspection.
    assert all(f.necessary is False for f in flagged)
    assert sum(1 for f in ex.follow_up if f.necessary) == 0
    # The uncertainty remains visible (not silently discarded).
    assert len(ex.synthesis.unresolved_questions) >= 80
    assert ex.provider_requests == 0


def test_dense_genuine_unresolved_questions_are_not_suppressed(tmp_path):
    """A genuinely dense/unreadable collection must still get the necessary
    review: the planner must not suppress legitimate analysis."""
    pdfs = {f"blank{i}.pdf": (lambda p: blank_pdf(p)) for i in range(6)}
    pdfs["a.pdf"] = lambda p: drawing_pdf(
        p, number=ID_A, dimensions=((297.0, "7200"),),
    )
    db, _cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs)
    ex = orchestrate(db, run_id)
    necessary = [
        f for f in ex.follow_up
        if f.necessary and f.origin in ("identity_missing", "native_evidence_incomplete")
    ]
    necessary_pages = {f.source_ref for f in necessary}
    # Six genuinely unreadable pages each get exactly one necessary inspection
    # (the page-level questions de-duplicate by region, so a second question about
    # the same page does not request a second read), and none is suppressed.
    assert len(necessary_pages) == 6
    assert len(necessary) == 6
    assert ex.suspended is False
    collection_cov = next(c for c in ex.coverage if c.scope_kind == "collection")
    assert collection_cov.completeness != "complete"
    assert collection_cov.open_questions >= 6


# ---------------------------------------------------------------------------
# Stable identity, no loss, duplicate suppression
# ---------------------------------------------------------------------------


def test_plan_and_question_identities_are_stable(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    p1 = plan_specialist_work(db, run_id, collection=col)
    p2 = plan_specialist_work(db, run_id, collection=col)
    assert p1.fingerprint() == p2.fingerprint()
    assert [r.dedupe_key() for r in p1.requirements] == [
        r.dedupe_key() for r in p2.requirements
    ]
    ex1 = orchestrate(db, run_id, collection=col)
    ex2 = orchestrate(db, run_id, collection=col)
    assert ex1.plan_digest == ex2.plan_digest
    assert [f.question_id for f in ex1.follow_up] == [
        f.question_id for f in ex2.follow_up
    ]


def test_no_valid_evidence_or_question_is_lost(tmp_path):
    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    ex = orchestrate(db, run_id, collection=col)
    planned_ids = {str(q.get("question_id")) for q in plan.questions}
    orchestrator_ids = {str(q.get("question_id")) for q in ex.questions}
    # The orchestrator never drops a planner question (it may add coverage ones).
    assert planned_ids <= orchestrator_ids
    unresolved_ids = {
        str(q.get("question_id")) for q in ex.synthesis.unresolved_questions
    }
    assert planned_ids <= unresolved_ids  # none were silently resolved
    # Every proposal attaches to a preserved question, and the orchestrator's
    # added coverage questions are visible.
    assert {f.question_id for f in ex.follow_up} <= orchestrator_ids
    assert len(orchestrator_ids) >= len(planned_ids)
    assert ex.results  # every requirement produced a structured result
    assert len(ex.results) == len({r.dedupe_key() for r in plan.requirements})


def test_coverage_not_complete_when_specialist_errors(tmp_path, monkeypatch):
    """F2 (coverage): a scope must not report complete when its specialist failed."""
    import bim_engine.orchestrator as orch

    db, _cfg, run_id, _mapping = _two_sheets(tmp_path)
    col = build_collection_model(db, run_id)
    real = orch.execute_single_requirement

    def boom(db, *, run_id, collection, graph, requirement, availability, analysis,
             prior_contradictions=()):
        if requirement.skill_id == SKILL_DIMENSION_CONSISTENCY:
            raise RuntimeError("synthetic worker failure")
        return real(
            db, run_id=run_id, collection=collection, graph=graph,
            requirement=requirement, availability=availability, analysis=analysis,
            prior_contradictions=prior_contradictions,
        )

    monkeypatch.setattr(orch, "execute_single_requirement", boom)
    ex = orch.orchestrate(db, run_id, collection=col, max_workers=4)
    assert ex.status == "error"
    collection_cov = next(c for c in ex.coverage if c.scope_kind == "collection")
    assert collection_cov.completeness != "complete"
    assert not collection_cov.resolved == collection_cov.planned
    assert ex.synthesis.unsatisfied_requirement_ids


def test_snapshot_staleness_covers_relationships(tmp_path):
    """F8: a relationship-edge change after the snapshot must fail closed."""
    from bim_engine.cross_drawing import build_cross_drawing_graph

    id_c = "77031-TC-902-20300-3-00-001"
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=((297.0, "7200"),)),
            "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=((297.0, "7500"),)),
            "c.pdf": lambda p: drawing_pdf(p, number=id_c, dimensions=((297.0, "9900"),)),
        },
        edges=(("a.pdf", "b.pdf"),),
    )
    col = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=col, graph=graph)
    assert_snapshot_current(snapshot, col, graph=graph)
    # A new relationship edge appears after the snapshot was taken.
    add_page_relationships(db, run_id, [(mapping["b.pdf"], mapping["c.pdf"])])
    live = build_cross_drawing_graph(db, run_id)
    with pytest.raises(SnapshotStaleError):
        assert_snapshot_current(snapshot, col, graph=live)


def test_satisfied_evidence_gap_is_not_demoted_by_skipped_result(tmp_path):
    """A satisfied evidence-gap requirement (closed by a conclusive visual read)
    has no deterministic executor; its `skipped` result must not be treated as a
    failure, and the page must still be able to report covered."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    store = _seed_visual_run(db, run_id, "vis-p4-gap")
    _record(
        store, "vis-p4-gap", run_id, mapping["blank.pdf"],
        ValidatedObservation(
            observation_type="note", text_seen="x", evidence_text="e",
            pdf_x=10.0, pdf_y=10.0, validation_status="validated",
        ),
    )
    ex = orchestrate(db, run_id)
    gap_results = [r for r in ex.results if r.skill_id == ""]
    assert gap_results and gap_results[0].status == "skipped"
    # The skipped result did not demote the satisfied gap requirement: it stays
    # resolved (only a real error/block/cancel would demote it).
    gap_ids = {r.requirement_id for r in ex.orchestration.requirements
               if r.skill_id is None}
    gap_avail = [a for a in ex.orchestration.availability
                 if a.requirement_id in gap_ids]
    assert gap_avail and all(a.satisfied for a in gap_avail)
    # The conclusive read closed the readability gap: no gap question remains.
    assert not [q for q in ex.questions
                if q.get("origin") == "native_evidence_incomplete"]
