"""CONSTRUCTION REVIEW-6 OCR documentary qualification and reviewer action.

The tests prove the authority boundary and the evidence-to-action path, not
merely an extra counter:

* two explicit high-confidence OCR observations on *distinct* source pages are
  required; one page, a low confidence or an implicit cue is refused;
* the target must be unique and its identity authority is reported separately
  (native or OCR), never collapsed into native;
* a not-present code stays advisory and is never qualified as a missing drawing;
* the R-D2 reviewer inquiry is created through the existing findings lifecycle
  with exact source page/bbox provenance and a candidate target;
* the finding creates no reference, relationship or comparison;
* the review contract labels the OCR evidence as approximate (not a native PDF
  text layer) and the adaptive plan selects R-D2 only where OCR body text exists.

OCR rows are written through the real ``OcrStore`` writers.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.adaptive_analysis import build_adaptive_plan
from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.detection import DetectionController
from bim_engine.extraction import PdfInfo
from bim_engine.findings_store import FindingsStore
from bim_engine.ocr_documentary_evidence import build_ocr_documentary_evidence
from bim_engine.ocr_documentary_qualification import (
    AUTHORITY as QUAL_AUTHORITY,
    build_ocr_documentary_qualification,
    summarise_for_coverage as qualification_for_coverage,
)
from bim_engine.ocr_engine import OcrLine, OcrResult
from bim_engine.ocr_evidence import (
    ENGINEERING_NOT_EVALUATED,
    PAGE_PARTIALLY_ANALYZED,
)
from bim_engine.ocr_store import OcrStore, region_id_for, storage_region_key
from bim_engine.review_contract import build_review_contract
from bim_engine.report_pdf import _limitations as report_limitations
from bim_engine.storage import Database

SHA = "a" * 64
RUN = "run-cr6-test"
PAGE_A = "a" * 64
PAGE_B = "b" * 64  # target
PAGE_C = "c" * 64  # second source
PAGE_D = "d" * 64  # competing target (used only in the ambiguity test)
GEN = "gen-current"
MODEL_SHA = "f" * 64
TARGET_ID = "A2 007"


def _seed_run(db: Database) -> None:
    info = PdfInfo(
        valid=True,
        page_count=3,
        metadata={"format": "PDF 1.4"},
        is_pdf=True,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(SHA, 1234, info, "valid")
    for index, page in enumerate((PAGE_A, PAGE_B, PAGE_C)):
        db.ensure_page(page, SHA, index)
    db.create_run(RUN, "C:/synthetic", "0.4.0", 20)
    run_file_id = db.add_run_file(
        RUN, "synthetic.pdf", SHA, 1234, 0.0, 3, "extracted"
    )
    for index, page in enumerate((PAGE_A, PAGE_B, PAGE_C)):
        db.add_run_page(RUN, run_file_id, page, index, "extracted")
    db.conn.execute(
        "INSERT INTO drawing_identities(run_id, page_uid, identity_key, "
        "full_identifier, normalized_identifier, filename_identifier, "
        "titleblock_identifier, identifier_source, agreement, evidence_json, "
        "method, rule_version, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            RUN,
            PAGE_B,
            "k1",
            TARGET_ID,
            "A2007",
            "uuid-b",
            TARGET_ID,
            "titleblock",
            "titleblock_only",
            json.dumps({"identifier_authority": "native_printed"}),
            "filename+titleblock",
            "1.0.0",
            "2026-11-09T00:00:00Z",
        ),
    )
    db.conn.commit()


def _ocr(
    db: Database,
    store: OcrStore,
    *,
    page_uid: str,
    text: str,
    confidence: float = 0.97,
    role: str = "body",
    generation_id: str = GEN,
    region_key: str | None = None,
) -> None:
    region_key = region_key or f"body-{page_uid[:4]}"
    storage_key = storage_region_key(region_key, generation_id)
    run_id = store.start_run(
        page_uid=page_uid,
        source_file_sha256=SHA,
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
        model_sha256=MODEL_SHA,
        analysis_run_id=RUN,
        generation_id=generation_id,
    )
    store.upsert_region(
        run_id=run_id,
        page_uid=page_uid,
        source_file_sha256=SHA,
        region_key=storage_key,
        role=role,
        clip=(0.0, 0.0, 1000.0, 700.0),
        bbox=(0.0, 0.0, 1000.0, 700.0),
        rotation=0,
        dpi=200.0,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="render-1",
        generation_id=generation_id,
    )
    rid = region_id_for(page_uid, storage_key)
    line = OcrLine(
        raw_text=text,
        normalized_text=text,
        polygon=((10.0, 20.0), (300.0, 20.0), (300.0, 40.0), (10.0, 40.0)),
        bbox=(10.0, 20.0, 300.0, 40.0),
        pixel_polygon=((20.0, 40.0), (600.0, 40.0), (600.0, 80.0), (20.0, 80.0)),
        confidence=confidence,
        line_index=0,
        orientation=0,
        region_id=rid,
    )
    result = OcrResult(
        region_id=rid,
        page_uid=page_uid,
        source_file_sha256=SHA,
        render_id="render-1",
        lines=(line,),
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
        model_sha256=MODEL_SHA,
        model_id="PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        elapsed_ms=12.0,
        image_width=500,
        image_height=600,
        rotation=0,
        status="completed",
    )
    store.save_result(run_id, result, region_key=storage_key, role=role)


def _complete(
    store: OcrStore,
    *,
    page_uid: str,
    generation_id: str = GEN,
    pass_id: str,
) -> None:
    from bim_engine.ocr_evidence import AnalysisCompleteness

    store.record_completeness(
        AnalysisCompleteness(
            page_uid=page_uid,
            source_file_sha256=SHA,
            native_complete=False,
            ocr_required=True,
            ocr_complete=True,
            regions_total=1,
            regions_completed=1,
            regions_unread=0,
            page_status=PAGE_PARTIALLY_ANALYZED,
            engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
        ),
        analysis_run_id=RUN,
        generation_id=generation_id,
        pass_id=pass_id,
    )


def _setup(make_config, pages=(PAGE_A, PAGE_C)):
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    _seed_run(db)
    store = OcrStore(db)
    pass_id = store.start_coverage_pass(
        analysis_run_id=RUN, feature_enabled=True, policy_version="ocr-test"
    )
    for page in pages:
        _ocr(db, store, page_uid=page, text=f"Sjá teikn. {TARGET_ID}")
        _complete(store, page_uid=page, pass_id=pass_id)
    return cfg, db, store, pass_id


@pytest.fixture
def seeded(make_config):
    cfg, db, store, pass_id = _setup(make_config)
    try:
        yield cfg, db, store, pass_id
    finally:
        db.close()


def test_repeat_observation_qualifies_and_preserves_ocr_tier(seeded):
    cfg, db, store, pass_id = seeded
    projection = build_ocr_documentary_qualification(db, RUN)
    assert projection["status"] == "evaluated"
    assert projection["authority"] == QUAL_AUTHORITY
    assert projection["admission"] == "qualified_for_reviewer_confirmation"
    assert projection["creates_reference"] is False
    assert projection["creates_relationship"] is False
    assert projection["creates_finding"] is False
    assert projection["comparison_admitted"] is False
    assert len(projection["qualified"]) == 1
    entry = projection["qualified"][0]
    assert entry["normalized_code"] == "A2007"
    assert entry["target_page_uid"] == PAGE_B
    assert entry["target_identity_authority"] == "native"
    assert entry["distinct_source_pages"] == 2
    assert set(entry["source_page_uids"]) == {PAGE_A, PAGE_C}
    assert entry["observation_count"] == 2
    assert "repeat_observations_on_2_distinct_pages" in entry["qualification_basis"]

    # No production authority object was written by qualification.
    assert db.conn.execute('SELECT COUNT(*) FROM "references"').fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM relationship_edges").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 0


def test_single_page_is_not_qualified(make_config):
    cfg, db, store, pass_id = _setup(make_config, pages=(PAGE_A,))
    try:
        projection = build_ocr_documentary_qualification(db, RUN)
        assert projection["qualified"] == []
        assert any(
            item["reason"] == "single_page_observation"
            for item in projection["not_qualified"]
        )
    finally:
        db.close()


def test_low_confidence_is_not_qualified(make_config):
    cfg, db, store, pass_id = _setup(make_config, pages=())
    try:
        for page in (PAGE_A, PAGE_C):
            _ocr(
                db,
                store,
                page_uid=page,
                text=f"Sjá teikn. {TARGET_ID}",
                confidence=0.85,
            )
            _complete(store, page_uid=page, pass_id=pass_id)
        projection = build_ocr_documentary_qualification(db, RUN)
        assert projection["qualified"] == []
        assert any(
            item["reason"] == "confidence_below_qualification_floor"
            for item in projection["not_qualified"]
        )
    finally:
        db.close()


def test_ocr_supported_target_is_reported_as_ocr_not_native(seeded):
    cfg, db, store, pass_id = seeded
    db.conn.execute(
        "UPDATE drawing_identities SET evidence_json=? WHERE run_id=? AND page_uid=?",
        (
            json.dumps(
                {
                    "identifier_authority": "ocr_supported",
                    "ocr_only_titleblock_identity": True,
                }
            ),
            RUN,
            PAGE_B,
        ),
    )
    db.conn.commit()
    project = build_ocr_documentary_evidence(db, RUN)
    assert project["candidates"][0]["classification"] == (
        "corroborated_imported_identity_ocr"
    )
    entry = build_ocr_documentary_qualification(db, RUN)["qualified"][0]
    assert entry["target_identity_authority"] == "ocr"
    assert entry["classification"] == "corroborated_imported_identity_ocr"


def test_not_present_code_is_never_qualified_as_missing_drawing(make_config):
    cfg, db, store, pass_id = _setup(make_config, pages=())
    try:
        for page in (PAGE_A, PAGE_C):
            _ocr(db, store, page_uid=page, text="Sjá teikn. Z9 999")
            _complete(store, page_uid=page, pass_id=pass_id)
        projection = build_ocr_documentary_qualification(db, RUN)
        assert projection["qualified"] == []
        assert any(
            item["reason"] == "not_present_target_not_qualified"
            for item in projection["not_qualified"]
        )
        assert db.conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 0
    finally:
        db.close()


def test_competing_target_is_refused(make_config):
    cfg, db, store, pass_id = _setup(make_config, pages=())
    try:
        info = PdfInfo(
            valid=True,
            page_count=1,
            metadata={"format": "PDF 1.4"},
            is_pdf=True,
            is_encrypted=False,
            needs_pass=False,
        )
        sha_d = "d" * 64
        db.upsert_source_file(sha_d, 1234, info, "valid")
        db.ensure_page(PAGE_D, sha_d, 0)
        db.conn.execute(
            "INSERT INTO drawing_identities(run_id, page_uid, identity_key, "
            "full_identifier, normalized_identifier, filename_identifier, "
            "titleblock_identifier, identifier_source, agreement, evidence_json, "
            "method, rule_version, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                RUN,
                PAGE_D,
                "k2",
                TARGET_ID,
                "A2007",
                "uuid-d",
                TARGET_ID,
                "titleblock",
                "titleblock_only",
                json.dumps({"identifier_authority": "native_printed"}),
                "filename+titleblock",
                "1.0.0",
                "2026-11-09T00:00:00Z",
            ),
        )
        db.conn.commit()
        for page in (PAGE_A, PAGE_C):
            _ocr(db, store, page_uid=page, text=f"Sjá teikn. {TARGET_ID}")
            _complete(store, page_uid=page, pass_id=pass_id)
        projection = build_ocr_documentary_qualification(db, RUN)
        assert projection["qualified"] == []
        assert any(
            item["reason"] == "ambiguous_or_competing_target"
            for item in projection["not_qualified"]
        )
    finally:
        db.close()


def test_rule_creates_one_reviewer_inquiry_with_source_evidence(seeded):
    cfg, db, store, pass_id = seeded
    outcome = DetectionController(db, cfg).detect(RUN, rule_ids=["R-D2"])
    findings = FindingsStore(db).list_findings(RUN)
    r_d2 = [f for f in findings if f["rule_id"] == "R-D2"]
    assert len(r_d2) == 1
    finding = r_d2[0]
    assert finding["category"] == "ocr_documentary_coordination"
    assert finding["severity"] == "inquiry"
    assert finding["review_status"] == "unreviewed"
    assert TARGET_ID in finding["summary_is"]

    evidence = FindingsStore(db).get_evidence(finding["finding_id"])
    source = [e for e in evidence if e["side"] == "source"]
    target = [e for e in evidence if e["side"] == "target"]
    assert len(source) == 2
    assert {e["page_uid"] for e in source} == {PAGE_A, PAGE_C}
    assert all(e["role"] == "ocr_documentary_reference" for e in source)
    assert all(e["x0"] is not None and e["x1"] is not None for e in source)
    assert len(target) == 1
    assert target[0]["page_uid"] == PAGE_B

    # The rule is advisory: no reference, relationship or comparison is created.
    assert db.conn.execute('SELECT COUNT(*) FROM "references"').fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM relationship_edges").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM visual_comparisons").fetchone()[0] == 0
    assert outcome.rules_failed == 0


def test_no_ocr_evidence_is_not_applicable(make_config):
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        _seed_run(db)
        outcome = DetectionController(db, cfg).detect(RUN, rule_ids=["R-D2"])
        findings = FindingsStore(db).list_findings(RUN)
        assert [f for f in findings if f["rule_id"] == "R-D2"] == []
        evals = FindingsStore(db).evaluation_counts(outcome.detection_id, "R-D2")
        assert evals.get("not_applicable", 0) >= 1
    finally:
        db.close()


def test_evaluated_ocr_without_candidates_is_could_not_check(make_config):
    # EV-9A-F: OCR was evaluated but no documentary candidate existed on a run
    # that DOES have a raster/scanned page. The rule examined nothing, so it
    # must report insufficient evidence ("could not check"), never a clean
    # result. The coverage contract carries the same state and a limitation
    # that the Results/PDF coverage wording renders.
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    _seed_run(db)
    with db.transaction() as cur:
        cur.execute(
            "UPDATE pages SET requires_alternative = 1 WHERE page_uid = ?",
            (PAGE_A,),
        )
    store = OcrStore(db)
    try:
        pass_id = store.start_coverage_pass(
            analysis_run_id=RUN, feature_enabled=True, policy_version="ocr-test"
        )
        _ocr(
            db,
            store,
            page_uid=PAGE_A,
            text="Almennar skýringar án tilvísunar",
            role="body",
        )
        _complete(store, page_uid=PAGE_A, pass_id=pass_id)

        summary = qualification_for_coverage(db, RUN)
        assert summary["status"] == "evaluated"
        assert summary["candidate_codes"] == 0
        assert summary["state"] == "could_not_check"

        outcome = DetectionController(db, cfg).detect(RUN, rule_ids=["R-D2"])
        assert [f for f in FindingsStore(db).list_findings(RUN) if f["rule_id"] == "R-D2"] == []
        evals = FindingsStore(db).evaluation_counts(outcome.detection_id, "R-D2")
        assert evals.get("insufficient_evidence", 0) >= 1
        assert "evaluated_clean" not in evals

        coverage = build_coverage_summary(db, RUN, pass_id=pass_id).to_dict()
        nested = coverage["ocr_documentary_qualification"]
        assert nested["state"] == "could_not_check"
        assert any("R-D2" in item for item in coverage["limitations"])
    finally:
        db.close()


def test_evaluated_ocr_without_raster_pages_is_not_applicable(make_config):
    # EV-9A-F: a native-only run (no raster/scanned page) has nothing for the
    # OCR documentary check to examine. It must persist `not_applicable` and
    # emit no coverage limitation, not a "could not check" line on every run.
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    _seed_run(db)
    store = OcrStore(db)
    try:
        pass_id = store.start_coverage_pass(
            analysis_run_id=RUN, feature_enabled=True, policy_version="ocr-test"
        )
        _ocr(
            db,
            store,
            page_uid=PAGE_A,
            text="Almennar skýringar án tilvísunar",
            role="body",
        )
        _complete(store, page_uid=PAGE_A, pass_id=pass_id)

        summary = qualification_for_coverage(db, RUN)
        assert summary["status"] == "evaluated"
        assert summary["candidate_codes"] == 0
        assert summary["state"] == "not_applicable"
        assert summary.get("limitation") is None

        outcome = DetectionController(db, cfg).detect(RUN, rule_ids=["R-D2"])
        assert [f for f in FindingsStore(db).list_findings(RUN) if f["rule_id"] == "R-D2"] == []
        evals = FindingsStore(db).evaluation_counts(outcome.detection_id, "R-D2")
        assert evals.get("not_applicable", 0) >= 1
        assert "insufficient_evidence" not in evals

        coverage = build_coverage_summary(db, RUN, pass_id=pass_id).to_dict()
        nested = coverage["ocr_documentary_qualification"]
        assert nested["state"] == "not_applicable"
        assert not any("R-D2" in item for item in coverage["limitations"])
    finally:
        db.close()


def test_report_limitations_carry_the_rd2_could_not_check_state():
    # EV-9A-F: the concise coverage section truncates to its leading items, so
    # the report data must carry the R-D2 could-not-check boundary explicitly.
    # The trigger is the contract state, not a substring in the limitation list.
    line = (
        "OCR-tilvísanir í meginmáli (R-D2) voru ekki metnar: engar "
        "OCR-athuganir á teikningum lágu fyrir í þessari keyrslu."
    )
    data = {
        "analysis_coverage": {
            "limitations": ["routine gap"],
            "ocr_documentary_qualification": {
                "state": "could_not_check",
                "limitation": line,
            },
        },
        "review_history": {"audit_events_available": True},
        "ai": {},
    }
    rendered = report_limitations(data)
    assert line in rendered
    data["analysis_coverage"]["ocr_documentary_qualification"] = {
        "state": "not_applicable"
    }
    assert line not in report_limitations(data)


def test_review_contract_labels_ocr_location_as_approximate(seeded):
    cfg, db, store, pass_id = seeded
    DetectionController(db, cfg).detect(RUN, rule_ids=["R-D2"])
    finding = [
        f for f in FindingsStore(db).list_findings(RUN) if f["rule_id"] == "R-D2"
    ][0]
    contract = build_review_contract(db, RUN)
    contract_finding = next(
        f for f in contract["findings"] if f["finding_id"] == finding["finding_id"]
    )
    source = contract_finding["evidence"]["source_locations"][0]
    assert source["location"]["status"] == "approximate"
    assert "OCR observation" in source["location"]["reason"]
    assert source["location"]["provenance"]["evidence_origin"] == "ocr"
    assert source["location"]["provenance"]["native_span_verified"] is False


def test_adaptive_plan_selects_rd2_only_where_ocr_body_text_exists(seeded):
    cfg, db, store, pass_id = seeded
    plan = build_adaptive_plan(
        db,
        RUN,
        engine_version=cfg.engine_version,
        min_native_text_chars=cfg.min_native_text_chars,
        ocr_requested=True,
        ocr_feature_requested=True,
    )
    by_page = {p.page_uid: p for p in plan.pages}
    assert by_page[PAGE_A].checks["R-D2"] == "selected"
    assert by_page[PAGE_C].checks["R-D2"] == "selected"
    # The target has no OCR body text in this fixture.
    assert by_page[PAGE_B].checks["R-D2"] == "not_applicable"
