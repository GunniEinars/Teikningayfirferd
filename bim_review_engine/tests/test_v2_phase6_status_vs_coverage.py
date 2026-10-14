"""V2 Phase 6 — the ``status`` (execution) vs ``coverage`` (completeness) contract.

Governing rule (``PHASE6_V2_REPORT.md`` §K.1):

* ``OrchestratorExecution.status`` is the *execution* outcome. ``completed``
  means every planned requirement ran to the end — it does **not** mean the
  engineering review is complete.
* Engineering completeness is carried **only** by the coverage ledger, exposed
  authoritatively as ``OrchestratorExecution.engineering_complete``.

Therefore a run with unresolved mandatory engineering questions must never be
presented to a user as a fully completed engineering review, and no consumer may
derive completeness from ``status``. These tests lock that separation on the
production code path (real synthetic PDFs through extract → index → orchestrator)
and on the consumers that materialise, report or gate on the two signals:
qualification, the durable lifecycle ledger and the run-status view.

No network/model call is made and no hand-seeded canonical evidence is used.
"""

from __future__ import annotations

from dataclasses import replace

from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import COVERAGE_COMPLETE, QUESTION_OPEN
from bim_engine.orchestrator import orchestrate, run_from_plan
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.v2_durable import V2DurableRun
from bim_engine.v2_lifecycle import V2RunBoundary
from bim_engine.v2_qualification import run_v2_engineering_analysis
from tests._pdf_fixture import drawing_pdf, run_pdf_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"
ID_ABSENT = "77031-TC-902-20200-3-20-001"


def _run(tmp_path, *, target: str):
    """A two-sheet collection with a resolved cross-drawing edge.

    ``target=ID_B`` resolves the cross reference (the collection coverage *can*
    be complete); ``target=ID_ABSENT`` leaves it unresolved, which is a genuine
    mandatory open question.
    """
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=((297.0, "7200"), (537.0, "5400")),
            callouts=({"target": target, "marker_label": "A12", "glyph": "SECT"},),
        ),
        "b.pdf": lambda p: drawing_pdf(
            p, number=ID_B, dimensions=((297.0, "7500"), (537.0, "5400")),
        ),
    }
    return run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))


# ---------------------------------------------------------------------------
# Engine: status and coverage are orthogonal signals
# ---------------------------------------------------------------------------


def test_completed_execution_with_open_question_is_not_engineering_complete(tmp_path):
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_ABSENT)
    ex = orchestrate(db, run_id)

    # The planned work ran to the end, so the *execution* completed ...
    assert ex.status == "completed"
    # ... but a mandatory engineering question is still open, so engineering is
    # NOT complete and the coverage ledger says so.
    assert any(q.get("status") == QUESTION_OPEN for q in ex.questions)
    assert ex.engineering_complete() is False
    collection = next(c for c in ex.coverage if c.scope_kind == "collection")
    assert collection.completeness != COVERAGE_COMPLETE
    assert collection.open_questions >= 1
    # Both signals are materialised on the durable artifact so a consumer can
    # tell them apart rather than infer one from the other.
    materialised = ex.to_dict()
    assert materialised["status"] == "completed"
    assert materialised["coverage"]


def test_resolved_collection_is_both_completed_and_engineering_complete(tmp_path):
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    ex = orchestrate(db, run_id)
    assert ex.status == "completed"
    assert ex.engineering_complete() is True


def test_engineering_complete_is_independent_of_status(tmp_path):
    """Completeness never reads ``status``; the two labels are not
    interchangeable."""
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_ABSENT)
    ex = orchestrate(db, run_id)
    assert ex.engineering_complete() is False
    # Re-labelling the execution outcome cannot make an incomplete review
    # "complete", because completeness is derived from coverage only.
    for label in ("completed", "insufficient", "error", "cancelled"):
        assert replace(ex, status=label).engineering_complete() is False


def test_open_question_changes_coverage_but_never_status(tmp_path):
    """Adding a mandatory open question must move coverage (partial) without
    moving the execution outcome."""
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)

    clean = run_from_plan(db, plan, collection=col)
    assert clean.status == "completed"
    assert clean.engineering_complete() is True

    page_uid = col.drawings[0].page_uid
    open_q = {
        "question_id": "synthetic-mandatory-open",
        "statement": "is the unresolved reading resolved?",
        "origin": "native_evidence_incomplete",
        "status": QUESTION_OPEN,
        "existing_evidence": [f"page:{page_uid}"],
        "why_insufficient": "test-injected mandatory gap",
        "resolution_requirement": "a complete read of the page",
        "missing_kind": "missing_evidence",
        "page_uid": page_uid,
        "subject_key": None,
    }
    with_gap = run_from_plan(
        db, replace(plan, questions=(*plan.questions, open_q)), collection=col
    )
    assert with_gap.status == clean.status == "completed"
    assert with_gap.engineering_complete() is False


def test_empty_plan_execution_status_does_not_depend_on_questions(tmp_path):
    """A run that executes no requirement is a non-completed *execution*
    outcome whether or not a question is open (review D D2 reconciliation: the
    question set never selects the execution status)."""
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_ABSENT)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)

    # With an open question present ...
    with_question = run_from_plan(
        db, replace(plan, requirements=()), collection=col
    )
    # ... and with no question at all (the planner's questions are dropped and
    # this synthetic collection has no truncated projection).
    without_question = run_from_plan(
        db, replace(plan, requirements=(), questions=()), collection=col
    )
    assert with_question.results == () == without_question.results
    # The no-question case genuinely carries no question (guards this test from
    # being vacuous), so the previous implementation reported it ``completed``.
    assert without_question.questions == ()
    assert with_question.questions
    # The execution status is identical in both cases: it reflects only the
    # execution outcome, not the engineering question set.
    assert with_question.status == without_question.status
    assert with_question.status != "completed"
    # Completeness remains a coverage statement, not a status statement.
    assert with_question.engineering_complete() is False


# ---------------------------------------------------------------------------
# Consumer: comparative qualification / reporting
# ---------------------------------------------------------------------------


def test_qualification_reports_completeness_via_coverage_not_status(tmp_path):
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_ABSENT)
    outcome, execution = run_v2_engineering_analysis(db, run_id)

    # The execution finished ...
    assert execution.status == "completed"
    # ... yet the qualification outcome records the still-open question and a
    # non-complete coverage ledger. It does not expose the execution status at
    # all, so a reporter cannot mistake it for an engineering-completeness flag.
    assert outcome.open_questions >= 1
    assert outcome.coverage
    assert any(v != COVERAGE_COMPLETE for v in outcome.coverage.values())
    assert "status" not in outcome.to_dict()


# ---------------------------------------------------------------------------
# Consumer: durable lifecycle materialisation
# ---------------------------------------------------------------------------


def test_durable_coverage_is_satisfied_only_by_committed_requirements(tmp_path):
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    execution = orchestrate(db, run_id)
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest=execution.plan_digest,
        snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version,
        requirements=[(0, r) for r in execution.orchestration.requirements],
    )
    # Commit one requirement and fail another: the materialised ledger reports a
    # requirement satisfied only when it is durably ``completed``, so it can
    # never claim a scope complete while work failed or did not run.
    first = durable.next_pending()
    durable.claim(first.requirement_id)
    durable.commit(first.requirement_id, {"by": "test"})
    second = durable.next_pending()
    durable.claim(second.requirement_id)
    durable.mark_failed(second.requirement_id, "synthetic failure")

    cov = durable.coverage()
    by_id = {c["requirement_id"]: c for c in cov}
    assert by_id[first.requirement_id]["satisfied"] is True
    assert by_id[second.requirement_id]["satisfied"] is False
    assert not all(c["satisfied"] for c in cov)


# ---------------------------------------------------------------------------
# Consumer: run lifecycle / status view
# ---------------------------------------------------------------------------


def test_lifecycle_status_view_exposes_coverage_separately_from_status(tmp_path):
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_ABSENT)
    boundary = V2RunBoundary(db, run_id)
    boundary.freeze()
    execution = boundary.execute()
    view = boundary.status(execution)

    # The view carries both signals; ``running`` is a lifecycle question (is the
    # in-process run still executing?), never an engineering-completeness claim.
    assert view["status"] == "completed"
    assert view["running"] is False
    assert view["open_question_ids"]  # unresolved work stays visible
    assert any(v != COVERAGE_COMPLETE for v in view["coverage"].values())


# ---------------------------------------------------------------------------
# Regression: a missing mandatory analysis is never reported as covered
# ---------------------------------------------------------------------------


def test_skipped_analysis_requirement_is_not_engineering_complete(tmp_path):
    """Regression (Phase 6 final review): a requirement whose analysis skill has
    no deterministic executor reaches the terminal ``skipped`` state. That is a
    *missing mandatory analysis*, so the requirement must not count as satisfied
    and the run must never be presented as a completed engineering review.

    Companion to ``test_satisfied_evidence_gap_is_not_demoted_by_skipped_result``
    (which pins that a satisfied *evidence-gap* requirement — one with no analysis
    skill — legitimately stays satisfied when skipped)."""
    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    reqs = list(plan.requirements)
    broken_page = reqs[0].page_uid
    # Resolve one *analysis* requirement to a skill with no registered executor.
    reqs[0] = replace(
        reqs[0],
        skill_id="skill.with.no.executor",
        requirement_id="unregistered-executor-skill",
    )
    ex = run_from_plan(db, replace(plan, requirements=tuple(reqs)), collection=col)

    # The analysis did not run, so the execution outcome cannot be ``completed``.
    assert ex.status != "completed"
    skipped = [r for r in ex.results if r.status == "skipped" and r.skill_id]
    assert skipped, "the unregistered skill requirement must be skipped"
    # The page owning the skipped analysis is no longer complete, so the run is
    # not engineering-complete and must never be presented as a finished review.
    page_scope = next(c for c in ex.coverage if c.scope_key == broken_page)
    assert page_scope.completeness != COVERAGE_COMPLETE
    assert page_scope.resolved < page_scope.planned
    assert ex.engineering_complete() is False


# ---------------------------------------------------------------------------
# Regression: uncertainty is never silently dropped from the coverage ledger
# ---------------------------------------------------------------------------


def test_partly_ambiguous_page_is_not_engineering_complete(tmp_path):
    """A page with *one* comparable token and *one* quarantined/combined token
    must stay partial: the ambiguous reading is an open question, not a silent
    pass. (Previously the question was raised only when *every* token on the page
    was non-comparable.)"""
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=((297.0, "7200"), (537.0, "5200/5300")),
            callouts=({"target": ID_B, "marker_label": "A12", "glyph": "SECT"},),
        ),
        "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=((297.0, "7200"),)),
    }
    db, _cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))
    ex = orchestrate(db, run_id)
    origins = {q.get("origin") for q in ex.questions if q.get("status") == QUESTION_OPEN}
    assert "dimensions_not_comparable" in origins
    assert ex.engineering_complete() is False


def test_suspended_run_is_not_engineering_complete(tmp_path):
    """A circuit-breaker suspension preserves unresolved questions; they must
    reach the ledger so a suspended run can never read as engineering-complete."""
    from bim_engine.orchestrator import PlanRound, planning_circuit_breaker

    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    prior = (
        PlanRound(0, necessary_question_ids=("a", "b"), resolved_question_ids=("a",)),
        PlanRound(1, necessary_question_ids=("c", "d")),
        PlanRound(2, necessary_question_ids=("e", "f", "g", "h")),
    )
    assert planning_circuit_breaker(prior).triggered is True
    ex = run_from_plan(db, plan, collection=col, prior_rounds=prior)
    assert ex.suspended is True
    assert "planning_suspended" in {
        q.get("origin") for q in ex.questions if q.get("status") == QUESTION_OPEN
    }
    assert ex.engineering_complete() is False


def test_truncated_question_set_keeps_coverage_partial(tmp_path):
    """A page whose derived question set hit the per-page bound must surface an
    explicit open question (the surplus questions must not disappear silently)."""
    from bim_engine.orchestrator import question_truncation_questions

    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    col = build_collection_model(db, run_id)
    truncated = replace(col.drawings[0], questions_truncated=True)
    patched = replace(col, drawings=(truncated, *col.drawings[1:]))
    questions = question_truncation_questions(patched)
    assert len(questions) == 1
    assert questions[0]["origin"] == "questions_truncated"
    assert questions[0]["status"] == QUESTION_OPEN
    assert questions[0]["page_uid"] == truncated.page_uid


def test_suspension_with_an_empty_preserved_set_is_not_engineering_complete(tmp_path):
    """A triggered suspension must *always* keep coverage partial.

    The duplicate-request and re-inspection signals can trigger on a question that
    is already resolved, leaving an empty preserved set. Previously the suspension
    then folded in no question, so a ``suspended`` run could still read
    ``engineering_complete() == True`` (Phase 6 final review)."""
    from bim_engine.orchestrator import PlanRound, planning_circuit_breaker

    db, _cfg, run_id, _mapping = _run(tmp_path, target=ID_B)
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    # The same question requested twice in one round; it is also resolved, so the
    # breaker triggers with an EMPTY preserved set.
    prior = (
        PlanRound(
            0, necessary_question_ids=("dup", "dup"), resolved_question_ids=("dup",)
        ),
    )
    assert planning_circuit_breaker(prior).triggered is True
    assert planning_circuit_breaker(prior).preserved_question_ids == ()

    ex = run_from_plan(db, plan, collection=col, prior_rounds=prior)
    assert ex.suspended is True
    assert ex.engineering_complete() is False
    assert "planning_suspended" in {
        q.get("origin") for q in ex.questions if q.get("status") == QUESTION_OPEN
    }
    collection = next(c for c in ex.coverage if c.scope_kind == "collection")
    assert collection.completeness != COVERAGE_COMPLETE

