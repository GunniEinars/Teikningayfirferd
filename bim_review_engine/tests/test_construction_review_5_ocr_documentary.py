"""CONSTRUCTION REVIEW-5 advisory OCR drawing-body documentary evidence.

These tests prove the authority boundary, not merely extraction:

* an OCR body reference becomes an *advisory candidate*, never a reference,
  relationship, finding, identity or comparison;
* a candidate that matches an independently printed identity is corroborated
  only as the target's existence in the set;
* a candidate that matches nothing is never reported as a missing drawing;
* the current coverage-pass generation is the only observation scope;
* the title block, low confidence and unit/grade guards are respected.

The OCR rows are inserted through the real ``OcrStore`` writers, so the test
proves the production persistence/read path rather than a copied fixture.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.extraction import PdfInfo
from bim_engine.ocr_documentary_evidence import (
    AUTHORITY,
    build_ocr_documentary_evidence,
    summarise_for_coverage,
)
from bim_engine.ocr_engine import OcrLine, OcrResult
from bim_engine.ocr_evidence import (
    ENGINEERING_NOT_EVALUATED,
    PAGE_PARTIALLY_ANALYZED,
)
from bim_engine.ocr_store import OcrStore, region_id_for, storage_region_key
from bim_engine.storage import Database

SHA = "a" * 64
RUN = "run-cr5-test"
PAGE_A = "p" * 64
PAGE_B = "b" * 64
GEN = "gen-current"
OLD_GEN = "gen-old"
REGION = "body-tile-1"
MODEL_SHA = "f" * 64


def _seed_run(db: Database) -> None:
    info = PdfInfo(
        valid=True,
        page_count=2,
        metadata={"format": "PDF 1.4"},
        is_pdf=True,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(SHA, 1234, info, "valid")
    db.ensure_page(PAGE_A, SHA, 0)
    db.ensure_page(PAGE_B, SHA, 1)
    db.create_run(RUN, "C:/synthetic", "0.4.0", 20)
    db.conn.execute(
        "INSERT INTO drawing_identities(run_id, page_uid, identity_key, "
        "full_identifier, normalized_identifier, filename_identifier, "
        "titleblock_identifier, identifier_source, agreement, evidence_json, "
        "method, rule_version, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            RUN,
            PAGE_B,
            "k1",
            "A2 007",
            "A2007",
            "uuid-b",
            "A2 007",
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
    generation_id: str,
    text: str,
    confidence: float = 0.97,
    role: str = "body",
    region_key: str = REGION,
) -> None:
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
    generation_id: str,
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


def _setup(make_config):
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    _seed_run(db)
    store = OcrStore(db)
    pass_id = store.start_coverage_pass(
        analysis_run_id=RUN, feature_enabled=True, policy_version="ocr-test"
    )
    return db, store, pass_id


@pytest.fixture
def seeded(make_config):
    db, store, pass_id = _setup(make_config)
    try:
        yield db, store, pass_id
    finally:
        db.close()


def test_ocr_body_reference_is_advisory_and_corroborated(seeded):
    db, store, pass_id = seeded
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=GEN,
        text="Sjá teikn. A2 007",
    )
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    projection = build_ocr_documentary_evidence(db, RUN)
    assert projection["status"] == "evaluated"
    assert projection["authority"] == AUTHORITY
    assert projection["creates_reference"] is False
    assert projection["creates_finding"] is False
    assert projection["creates_relationship"] is False
    assert projection["comparison_admitted"] is False
    assert projection["summary"]["candidates_total"] == 1
    candidate = projection["candidates"][0]
    assert candidate["printed_code"] == "A2 007"
    assert candidate["normalized_code"] == "A2007"
    assert candidate["classification"] == "corroborated_imported_identity_native"
    assert candidate["admission"] == "not_admitted"
    assert candidate["creates_reference"] is False
    assert candidate["creates_finding"] is False
    assert candidate["creates_relationship"] is False
    assert candidate["comparison_admitted"] is False
    assert candidate["matched_page_uids"] == [PAGE_B]
    assert candidate["cue_kind"] == "explicit"
    assert candidate["engine"] == "rapidocr"

    # No production authority object was written by the projection.
    assert db.conn.execute('SELECT COUNT(*) FROM "references"').fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM relationship_edges").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM visual_comparisons").fetchone()[0] == 0


def test_ocr_supported_identity_is_not_labelled_native(seeded):
    """An OCR title-block identity also stores source=titleblock; authority wins."""

    db, store, pass_id = seeded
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
    _ocr(db, store, page_uid=PAGE_A, generation_id=GEN, text="Sjá teikn. A2 007")
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    candidate = build_ocr_documentary_evidence(db, RUN)["candidates"][0]
    assert candidate["classification"] == "corroborated_imported_identity_ocr"
    assert candidate["matched_authorities"] == ["ocr"]


def test_candidate_without_imported_identity_is_not_a_missing_drawing(seeded):
    db, store, pass_id = seeded
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=GEN,
        text="Sjá teikn. Z9 999",
    )
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    projection = build_ocr_documentary_evidence(db, RUN)
    candidate = projection["candidates"][0]
    assert candidate["classification"] == "not_present_in_imported_set"
    assert projection["summary"]["not_present_total"] == 1
    joined = " ".join(projection["limitations"])
    assert "NOT reported as missing drawings" in joined
    assert db.conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 0


def test_ocr_tolerant_cue_recovers_real_misread(seeded):
    db, store, pass_id = seeded
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=GEN,
        text="Snið tekið af telikningu R201",
    )
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    projection = build_ocr_documentary_evidence(db, RUN)
    assert projection["summary"]["candidates_total"] == 1
    candidate = projection["candidates"][0]
    assert candidate["printed_code"] == "R201"
    assert candidate["cue_kind"] == "ocr_tolerant"
    assert candidate["classification"] == "not_present_in_imported_set"


def test_title_block_and_low_confidence_are_ignored(seeded):
    db, store, pass_id = seeded
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=GEN,
        text="Sjá teikn. A2 007",
        role="title_block",
        region_key="title_block",
    )
    _ocr(
        db,
        store,
        page_uid=PAGE_B,
        generation_id=GEN,
        text="Sjá teikn. A2 007",
        confidence=0.5,
    )
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)
    _complete(store, page_uid=PAGE_B, generation_id=GEN, pass_id=pass_id)

    projection = build_ocr_documentary_evidence(db, RUN)
    assert projection["summary"]["candidates_total"] == 0


def test_only_the_current_generation_is_read(seeded):
    db, store, pass_id = seeded
    # An older generation contains a candidate; the current generation does not.
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=OLD_GEN,
        text="Sjá teikn. Z9 999",
    )
    _ocr(
        db,
        store,
        page_uid=PAGE_A,
        generation_id=GEN,
        text="Almennar skýringar án tilvísunar",
    )
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    projection = build_ocr_documentary_evidence(db, RUN)
    assert projection["summary"]["candidates_total"] == 0
    assert projection["scope"]["generation_scoped"] is True


def test_no_current_pass_is_explicitly_not_evaluated(make_config):
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        _seed_run(db)
        projection = build_ocr_documentary_evidence(db, RUN)
        assert projection["status"] == "not_evaluated"
        assert projection["summary"]["candidates_total"] == 0
        assert any("no current OCR coverage pass" in item for item in projection["limitations"])
    finally:
        db.close()


def test_coverage_summary_exposes_counts_and_advisory_limitation(seeded):
    db, store, pass_id = seeded
    _ocr(db, store, page_uid=PAGE_A, generation_id=GEN, text="Sjá teikn. A2 007")
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    summary = build_coverage_summary(db, RUN, pass_id=pass_id)
    coverage = summary.to_dict()["ocr_documentary_coverage"]
    assert coverage["version"] == "1.0.0"
    assert coverage["candidates_total"] == 1
    assert coverage["pages_with_candidates"] == 1
    assert coverage["corroborated_total"] == 1
    # The advisory note stays in the nested record and must not be promoted into
    # the engineering-gap list (which would downgrade the coverage status).
    assert any(
        "advisory and create no reference" in item
        for item in coverage["limitations"]
    )
    assert not any(
        "OCR-only drawing-body documentary candidate" in item
        for item in summary.limitations
    )


def test_summary_projection_matches_full_projection_counts(seeded):
    db, store, pass_id = seeded
    _ocr(db, store, page_uid=PAGE_A, generation_id=GEN, text="Sjá teikn. A2 007")
    _complete(store, page_uid=PAGE_A, generation_id=GEN, pass_id=pass_id)

    full = build_ocr_documentary_evidence(db, RUN)
    compact = summarise_for_coverage(db, RUN)
    assert compact["candidates_total"] == full["summary"]["candidates_total"]
    assert compact["by_classification"] == full["summary"]["by_classification"]
