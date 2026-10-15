"""V2 Phase 9 — explicit per-question engineering coverage (offline, real path).

These tests demonstrate the per-question coverage contract the Phase 9 completion
added (``PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md`` §H was not complete):

1. a page can carry several independent unresolved engineering questions;
2. evidence resolving one question does not resolve the others;
3. a localized crop only satisfies the requirement its own source region supports;
4. a page-overview observation does not grant page-wide engineering completeness;
5. a weak/quarantined observation remains visible and unresolved;
6. a valid observation unrelated to an outstanding question cannot close it;
7. a source-mismatched observation never closes a question (fail closed);
8. an unresolved relationship stays unresolved even when a dimension was read;
9. coverage is reconstructed consistently after persistence/restart;
10. ``engineering_complete()`` is true only when every mandatory question is
    genuinely addressed.

They build **real** synthetic PDFs through the production extract → index path and
seed canonical observations through the shipped :class:`VisualStore` (the same
store the V2 materializer writes). No provider call, no network, no hand-edited
coverage.
"""

from __future__ import annotations

from bim_engine.constants import SCHEMA_VERSION, VALID_OK, VALID_QUARANTINED
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import run_from_plan
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.visual_schema import ValidatedObservation
from bim_engine.visual_store import VisualStore
from bim_engine.v2_question_coverage import STATUS_UNRESOLVED
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._v2_phase5_fixtures import project_unresolved_relationship

A = "77031-AR-902-30000-1-00-A41"
B = "77031-ST-902-30100-1-00-A41"
VRID = "phase9-qcov-vis"


def _seed_obs(
    db, run_id, page_uid, sid, *, text, x, y, status,
    render_kind="page_overview", src="MATCH", element="GRID A-B",
):
    """Record one canonical observation with explicit acquisition provenance."""
    store = VisualStore(db)
    if store.get_visual_run(VRID) is None:
        store.create_visual_run(
            VRID, run_id, "full_sheet", provider="fake", model="m",
            model_version="v1", prompt_version="1.0.0", response_schema_version="1.0.0",
            visual_rule_version="1.0.0", engine_version="phase9-qcov",
            schema_version=SCHEMA_VERSION, visual_config={}, manifest_fingerprint="fp",
            index_digest="dg", detection_id=None, authorized=False, is_live=False,
            budget={}, status="planned", skills_enabled=True,
        )
    obs = ValidatedObservation(
        observation_type="dimension", text_seen=text, evidence_text=text,
        pdf_x=x, pdf_y=y, element_identifier=element, property_name="span_length",
        validation_status=status,
    )
    obs.compute_fingerprint(page_uid)
    obs.fingerprint = f"{obs.fingerprint}-{sid}"
    row = db.conn.execute(
        "SELECT sha256 FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    real_sha = row["sha256"] if row else ""
    crop = [x - 15.0, y - 15.0, x + 15.0, y + 15.0]
    region = {
        "acquisition": {
            "render_kind": render_kind, "region_key": f"rk-{sid}",
            "source_content_fingerprint": real_sha if src == "MATCH" else "MISMATCHED",
            "crop_x0": crop[0], "crop_y0": crop[1], "crop_x1": crop[2], "crop_y1": crop[3],
        }
    }
    store.record_observation(
        VRID, run_id, task_id=None, render_id=None, page_uid=page_uid,
        source_identifier=A, obs=obs, provider="fake", model="m",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        input_fingerprint=f"f{sid}", region_json=region,
    )


def _run(tmp_path, *, seeds=(), pdfs=None, edges=(("a.pdf", "b.pdf"),), name="qc"):
    pdfs = pdfs or {
        "a.pdf": lambda p: drawing_pdf(p, number=A, dimensions=((297.0, "7200"),)),
        "b.pdf": lambda p: drawing_pdf(p, number=B, dimensions=((297.0, "7200"),)),
    }
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(root, pdfs, edges=edges)
    for spec in seeds:
        spec = dict(spec)
        _seed_obs(db, run_id, mapping[spec.pop("page")], **spec)
    collection = build_collection_model(db, run_id, visual_run_id=VRID)
    plan = plan_specialist_work(db, run_id, collection=collection)
    execution = run_from_plan(db, plan, collection=collection)
    return db, run_id, mapping, collection, execution


def _page_state(execution, page_uid):
    return next(c for c in execution.coverage if c.scope_key == page_uid)


def _ledger_statuses(execution):
    ledger = execution.question_coverage
    assert ledger is not None
    return {q.question_id: q.status for q in ledger.questions}


# ---------------------------------------------------------------------------
# 1, 2, 5, 6 — several questions; one resolution does not settle the others
# ---------------------------------------------------------------------------


def test_a_page_carries_several_independent_questions(tmp_path):
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="q1", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        dict(page="a.pdf", sid="q2", text="5400", x=500.0, y=600.0,
             status=VALID_QUARANTINED, element="GRID B-C"),
    ])
    open_q = [q for q in ex.questions if q.get("status") == "open"]
    subjects = {q.get("subject_key") for q in open_q if q.get("origin") == "low_trust_observation"}
    assert len(subjects) == 2, f"two independent subjects expected; got {subjects}"
    assert len(open_q) >= 2


def test_resolving_one_question_does_not_resolve_the_others(tmp_path):
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="q1", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        dict(page="a.pdf", sid="q2", text="5400", x=500.0, y=600.0,
             status=VALID_QUARANTINED, element="GRID B-C"),
        # A trusted localized read that genuinely resolves only the FIRST subject.
        dict(page="a.pdf", sid="ok1", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
    ])
    open_origins = [q.get("origin") for q in ex.questions if q.get("status") == "open"]
    assert "low_trust_observation" in open_origins  # the other subject stays open
    assert not ex.engineering_complete()


def test_weak_observation_stays_visible_and_unresolved(tmp_path):
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED),
    ])
    ledger = ex.question_coverage
    subject = [s for s in ledger.subjects if s.page_uid]
    assert any(s.status == STATUS_UNRESOLVED and s.weak_acquisitions for s in subject)
    assert any(
        q.origin == "low_trust_observation" and q.status == STATUS_UNRESOLVED
        for q in ledger.questions
    )
    assert not ex.engineering_complete()


def test_unrelated_valid_observation_cannot_close_a_question(tmp_path):
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        # A trusted read of a DIFFERENT element at a different coordinate.
        dict(page="a.pdf", sid="ok", text="5400", x=500.0, y=600.0,
             status=VALID_OK, render_kind="region", element="GRID B-C"),
    ])
    assert any(
        q.get("origin") == "low_trust_observation"
        for q in ex.questions if q.get("status") == "open"
    )
    assert not ex.engineering_complete()


# ---------------------------------------------------------------------------
# 3, 4 — localized/overview scope honesty
# ---------------------------------------------------------------------------


def test_localized_crop_only_satisfies_its_own_region(tmp_path):
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="far", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        # A trusted localized crop of a *different* region reading the same text.
        dict(page="a.pdf", sid="ok", text="7200", x=900.0, y=600.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
    ])
    ledger = ex.question_coverage
    assert any(
        q.origin == "low_trust_observation" and q.status == STATUS_UNRESOLVED
        for q in ledger.questions
    )
    assert not ex.engineering_complete()


def test_subject_resolution_is_not_row_order_dependent(tmp_path):
    """Regression (Phase 9 review F1): a trusted read of the *same text at a
    different coordinate* must not resolve a weak reading, whatever the insertion
    order. The earlier implementation picked the first observation with the shared
    identity key as the anchor, so seeding the trusted read first wrongly reported
    the weak subject resolved.
    """
    # Same physical scenario as above, but the TRUSTED read is inserted first.
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, name="swapped", seeds=[
        dict(page="a.pdf", sid="ok", text="7200", x=900.0, y=600.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
        dict(page="a.pdf", sid="weak", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
    ])
    ledger = ex.question_coverage
    assert any(
        q.origin == "low_trust_observation" and q.status == STATUS_UNRESOLVED
        for q in ledger.questions
    ), "insertion order must not change the subject resolution"
    assert any(
        s.status == STATUS_UNRESOLVED and s.weak_acquisitions >= 1
        for s in ledger.subjects
    )
    assert not ex.engineering_complete()


def test_stale_trusted_duplicate_does_not_keep_a_resolved_subject_open(tmp_path):
    """Regression (Phase 9 review F3): a source-mismatched (stale) duplicate of a
    subject that a valid trusted read already resolves must not raise a spurious
    open question.
    """
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, name="stale", seeds=[
        dict(page="a.pdf", sid="valid", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
        dict(page="a.pdf", sid="stale", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", src="MISMATCH", element="GRID A-B"),
    ])
    assert not any(
        q.get("origin") == "low_trust_observation"
        for q in ex.questions if q.get("status") == "open"
    ), "a stale duplicate must not keep a resolved subject open"
    assert ex.engineering_complete() is True


def test_ledger_flags_a_question_its_evidence_actually_addresses(tmp_path):
    """The ledger's fail-closed audit: a question the derivation kept open while
    canonical evidence genuinely addresses it is an inconsistency, not a pass.
    (Exercised directly, because the derivation normally omits such a question.)
    """
    from bim_engine.v2_question_coverage import build_question_coverage_ledger

    _db, _run_id, _mapping, _col, _ex = _run(tmp_path, name="audit", seeds=[
        dict(page="a.pdf", sid="ok", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
    ])
    page = next(d for d in _col.drawings if d.observations)
    subject_key = next(o.identity_key for o in page.observations if o.pdf_x is not None)
    fabricated = {
        "question_id": "audit-question",
        "origin": "low_trust_observation",
        "statement": "does the reading resolve?",
        "status": "open",
        "page_uid": page.page_uid,
        "subject_key": subject_key,
    }
    ledger = build_question_coverage_ledger(_col, (fabricated,))
    assert ledger.questions[0].status == "resolved"
    assert ledger.resolved_but_open, (
        "the ledger must surface a question its own evidence already addresses"
    )
    assert ledger.complete is False


def test_page_overview_does_not_grant_page_wide_completeness(tmp_path):
    """A whole-page overview read cannot grant a *page-wide* completeness verdict.

    A trusted overview read of one subject does not close a *different* subject's
    question: the page stays partial and engineering is not complete. (The shipped
    validator independently quarantines small text read from an overview — see
    ``test_weak_observation_stays_visible_and_unresolved``.)
    """
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        # A trusted whole-page overview read of a DIFFERENT subject.
        dict(page="a.pdf", sid="ov", text="5400", x=500.0, y=600.0,
             status=VALID_OK, render_kind="page_overview", element="GRID B-C"),
    ])
    ledger = ex.question_coverage
    assert any(
        q.origin == "low_trust_observation" and q.status == STATUS_UNRESOLVED
        for q in ledger.questions
    ), "a page overview must not close a different subject's question"
    assert not ex.engineering_complete()


# ---------------------------------------------------------------------------
# 7 — source mismatch fails closed (confirmed defect, regression)
# ---------------------------------------------------------------------------


def test_source_mismatched_observation_never_closes_a_question(tmp_path):
    """Regression for a confirmed Phase 9 coverage defect.

    A trusted reading whose acquisition was taken from a *different* source
    revision (its recorded source-content fingerprint disagrees with the page's
    current source SHA-256) previously closed the question and completed coverage.
    It must fail closed: a reading of an old revision is not evidence about the
    current one.
    """
    _db, _run_id, _mapping, _col, ex = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        dict(page="a.pdf", sid="mismatch", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", src="MISMATCH",
             element="GRID A-B"),
    ])
    assert any(
        q.get("origin") == "low_trust_observation"
        for q in ex.questions if q.get("status") == "open"
    ), "a source-mismatched reading must not close the question"
    assert not ex.engineering_complete()
    page = next(d for d in _col.drawings if d.observations)
    completeness = next(c for c in ex.coverage if c.scope_key == page.page_uid)
    assert completeness.completeness != "complete"


# ---------------------------------------------------------------------------
# 8 — an unresolved relationship stays unresolved
# ---------------------------------------------------------------------------


def test_unresolved_relationship_stays_unresolved_after_dimension_read(tmp_path):
    project = project_unresolved_relationship(tmp_path)
    collection = build_collection_model(project.db, project.run_id)
    plan = plan_specialist_work(project.db, project.run_id, collection=collection)
    ex = run_from_plan(project.db, plan, collection=collection)
    origins = {q.get("origin") for q in ex.questions if q.get("status") == "open"}
    assert "relationship_unresolved" in origins
    ledger = ex.question_coverage
    rel = [q for q in ledger.questions if q.origin == "relationship_unresolved"]
    assert rel and rel[0].status == STATUS_UNRESOLVED
    assert not ex.engineering_complete()


# ---------------------------------------------------------------------------
# 9 — restart consistency
# ---------------------------------------------------------------------------


def test_coverage_is_reconstructed_consistently_after_restart(tmp_path):
    db, run_id, _mapping, _col, first = _run(tmp_path, seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        dict(page="a.pdf", sid="ok", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
    ])
    # Re-open the durable database in a fresh connection (a restart-equivalent)
    # and rebuild the whole pipeline from persisted evidence.
    from bim_engine.storage import Database

    db2 = Database(db.db_path)
    collection = build_collection_model(db2, run_id, visual_run_id=VRID)
    plan = plan_specialist_work(db2, run_id, collection=collection)
    second = run_from_plan(db2, plan, collection=collection)
    # The question coverage is a deterministic function of persisted evidence.
    assert second.question_coverage.to_dict() == first.question_coverage.to_dict()
    assert second.content_fingerprint() == first.content_fingerprint()


# ---------------------------------------------------------------------------
# 10 — engineering completeness is question-specific
# ---------------------------------------------------------------------------


def test_engineering_complete_requires_all_mandatory_questions_addressed(tmp_path):
    # A page with only a weak question is not engineering-complete ...
    _db, _run_id, _mapping, _col, weak = _run(tmp_path, name="weak", seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
    ])
    assert weak.engineering_complete() is False
    # ... and the ledger names the unaddressed mandatory question.
    assert weak.question_coverage.unresolved_mandatory
    # ... once genuinely addressed, it becomes complete.

    _db2, _run_id2, _mapping2, _col2, resolved = _run(tmp_path, name="resolved", seeds=[
        dict(page="a.pdf", sid="w", text="7200", x=100.0, y=200.0,
             status=VALID_QUARANTINED, element="GRID A-B"),
        dict(page="a.pdf", sid="ok", text="7200", x=100.0, y=200.0,
             status=VALID_OK, render_kind="region", element="GRID A-B"),
    ])
    assert resolved.question_coverage.complete is True
    assert resolved.engineering_complete() is True

# 11 � advisory model suggestions are not mandatory blockers (corrected backlog)
def test_model_requested_followup_is_advisory_not_a_mandatory_blocker():
    from bim_engine.v2_question_coverage import build_question_coverage_ledger

    class _Col:
        drawings = ()

    questions = [
        {"question_id": "q-advisory", "origin": "model_requested_followup",
         "status": "open", "page_uid": "p"},
        {"question_id": "q-mandatory", "origin": "additional_evidence_required",
         "status": "open", "page_uid": "p"},
    ]
    ledger = build_question_coverage_ledger(_Col(), questions)
    by_id = {q.question_id: q for q in ledger.questions}
    assert by_id["q-advisory"].advisory is True
    assert by_id["q-advisory"].mandatory is False
    assert by_id["q-mandatory"].advisory is False
    assert by_id["q-mandatory"].mandatory is True
    assert {q.question_id for q in ledger.unresolved_mandatory} == {"q-mandatory"}
    assert {q.question_id for q in ledger.unresolved_advisory} == {"q-advisory"}
    # A mandatory open question still fails closed.
    assert ledger.complete is False


def test_advisory_question_does_not_block_scope_completeness():
    from bim_engine.orchestration import SCOPE_PAGE, build_coverage

    advisory_only = build_coverage(
        SCOPE_PAGE, "p", (), (),
        [{"origin": "model_requested_followup", "status": "open"}],
    )
    assert advisory_only.completeness == "complete"
    assert advisory_only.advisory_questions == 1
    # An independently justified (mandatory) open question still blocks.
    blocking = build_coverage(
        SCOPE_PAGE, "p", (), (),
        [{"origin": "additional_evidence_required", "status": "open"}],
    )
    assert blocking.completeness != "complete"
    # An unknown origin fails closed (treated as mandatory).
    unknown = build_coverage(
        SCOPE_PAGE, "p", (), (), [{"origin": "totally_unknown", "status": "open"}],
    )
    assert unknown.completeness != "complete"
