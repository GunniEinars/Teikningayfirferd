"""Stage 3 integration tests: policy, cache, durability, coverage and fusion.

The OCR engine is a deterministic fake. That proves orchestration and failure
semantics only. Real local OCR inference is verified separately in
``test_ocr_stage3_real.py`` when RapidOCR is installed.
"""

from __future__ import annotations

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime, integrate_page_ocr
from bim_engine.ocr_store import OCR_RUN_INTERRUPTED, OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_native_titleblock,
    build_raster_only,
    seed_pdf_run,
    title_positions,
)


def _config(tmp_path, *, fusion: bool = True) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=fusion,
        ocr_max_image_pixels=4_000_000,
    )
    cfg.ensure_dirs()
    return cfg


def _controller(db: Database, cfg: Config, engine) -> IndexingController:
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=engine
    )
    return controller


def _identity(db: Database, run_id: str):
    return db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
    ).fetchone()


def _reference(db: Database, run_id: str, normalized: str):
    return db.conn.execute(
        'SELECT * FROM "references" WHERE run_id = ? AND normalized_identifier = ?',
        (run_id, normalized),
    ).fetchone()


def test_raster_only_page_is_ocred_and_fully_covered(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert outcome.complete is True
        assert outcome.coverage_status == "fully_analyzed"
        assert outcome.analysis_coverage["task_complete"] is True
        assert outcome.analysis_coverage["ocr_required_pages"] == 1
        assert outcome.analysis_coverage["ocr_regions_completed"] > 0
        assert engine.calls, "raster-only page must invoke local OCR"

        row = _identity(db, run_id)
        assert row is not None and row["full_identifier"] == "A-101"
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
        assert completeness is not None
        assert completeness.page_status == "fully_analyzed"
        assert completeness.engineering_analysis_status == "not_evaluated"

        # Engineering-rule completion is separate from read coverage.
        # CONSTRUCTION REVIEW-26: a raster-only page that merely completed OCR
        # and the rule set is not an engineering-complete review. Read coverage
        # remains full, but engineering coverage is partial because no
        # scale-corroborated annotation or qualified engineering subject exists.
        no_findings = build_coverage_summary(
            db, run_id, task_complete=True, engineering_rules="complete", findings_total=0
        )
        assert no_findings.status == "fully_analyzed"
        assert no_findings.engineering_rules == "partial"
        assert no_findings.engineering_analysis_status == "partial"
        assert no_findings.overall_status == "partially_analyzed"
        assert any(
            "required a raster/OCR read but" in reason
            for reason in no_findings.limitations
        )
        with_findings = build_coverage_summary(
            db, run_id, task_complete=True, engineering_rules="complete", findings_total=3
        )
        assert with_findings.status == "fully_analyzed"
        assert with_findings.engineering_rules == "partial"
        assert with_findings.overall_status == "partially_analyzed"


def test_unread_raster_page_never_reports_full_analysis(tmp_path):
    pdf = build_raster_only(tmp_path / "blank.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(empty=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        # The task ran to completion; the drawing was not read.
        assert outcome.complete is True
        assert outcome.coverage_status == "not_analyzed"
        assert outcome.analysis_coverage["status"] == "not_analyzed"
        identity = _identity(db, run_id)
        assert identity is not None
        assert identity["full_identifier"] is None
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
        assert completeness is not None
        assert completeness.page_status == "unread"
        assert completeness.regions_unread > 0
        assert any("no text" in reason.lower() for reason in completeness.reasons)


def test_ocr_only_reference_enters_existing_reference_pipeline(tmp_path):
    width, height = 842.0, 1191.0
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf",
        number="A-101",
        width=width,
        height=height,
        body_image=(30.0, 30.0, 360.0, 280.0),
    )
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", body_text="Sjá S-202")
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert outcome.coverage_status == "fully_analyzed"
        identity = _identity(db, run_id)
        assert identity is not None and identity["full_identifier"] == "A-101"
        reference = _reference(db, run_id, "S-202")
        assert reference is not None
        assert reference["resolution_status"] != "resolved_unique"
        assert outcome.references >= 1


def test_native_and_ocr_duplicate_identifier_is_not_duplicated(tmp_path):
    width, height = 842.0, 1191.0
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf",
        number="A-101",
        width=width,
        height=height,
        body_image=(width * 0.60, height * 0.60, width, height),
    )
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(
            number="A-101", positions=title_positions(width, height, "A-101")
        )
        controller = _controller(db, cfg, engine)
        controller.index_run(run_id)

        rows = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        assert [row["full_identifier"] for row in rows] == ["A-101"]
        outcome = controller._last_ocr_outcome
        assert outcome is not None and outcome.fusion is not None
        assert outcome.fusion.agreements
        group_count = db.conn.execute(
            "SELECT COUNT(*) AS n FROM text_groups WHERE run_id = ? AND text = 'A-101'",
            (run_id,),
        ).fetchone()["n"]
        assert group_count == 1


def test_second_index_uses_ocr_cache_without_new_inference(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        first = FakeOcrEngine(number="A-101", fill_body=True)
        controller = _controller(db, cfg, first)
        controller.index_run(run_id)
        assert first.calls

        second = FakeOcrEngine(number="A-101", fill_body=True)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=second
        )
        outcome = controller.reindex(run_id)
        assert not second.calls, "completed OCR evidence must be reused from cache"
        assert outcome.coverage_status == "fully_analyzed"
        last = controller._last_ocr_outcome
        assert last is not None and last.cache_hits > 0


def test_ocr_failure_keeps_native_evidence_and_reports_partial_coverage(tmp_path):
    width, height = 842.0, 1191.0
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf",
        number="A-101",
        width=width,
        height=height,
        body_image=(30.0, 30.0, 360.0, 280.0),
    )
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(fail=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert outcome.complete is True  # indexing task completed
        assert outcome.coverage_status == "partially_analyzed"
        assert outcome.analysis_coverage["status"] == "partially_analyzed"
        identity = _identity(db, run_id)
        assert identity is not None and identity["full_identifier"] == "A-101"
        assert any(
            "synthetic OCR failure" in reason
            for reason in outcome.analysis_coverage["limitations"]
        )


def test_page_time_budget_leaves_work_pending_and_reports_partial(tmp_path):
    """A pathological page is bounded at a safe region boundary.

    The budget is checked before the first region in this test, so no inference
    is paid. The important contract is that the page is *not* reported as fully
    analyzed and the remaining regions stay pending for a later pass.
    """

    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    cfg.ocr_page_time_budget_s = 0.0001
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        runtime = OcrRuntime(db=db, config=cfg, store=OcrStore(db), engine=engine)
        outcome = integrate_page_ocr(
            db,
            cfg,
            run_id,
            puid,
            runtime=runtime,
        )
        assert outcome.timed_out is True
        assert any("time budget" in error.lower() for error in outcome.errors)
        assert outcome.completeness.page_status in ("partially_analyzed", "unread")
        assert outcome.completeness.page_status != "fully_analyzed"
        statuses = runtime.store.region_status_counts(puid)
        assert statuses.get("pending", 0) > 0
        run = db.conn.execute(
            "SELECT status FROM ocr_runs WHERE page_uid = ? ORDER BY started_at DESC LIMIT 1",
            (puid,),
        ).fetchone()
        assert run["status"] == OCR_RUN_INTERRUPTED
        assert engine.calls == [], "the budget must stop work before inference"


def test_cancellation_leaves_work_pending_and_never_completes_it(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        runtime = OcrRuntime(db=db, config=cfg, store=OcrStore(db), engine=engine)
        checks = {"count": 0}

        def cancel_check():
            checks["count"] += 1
            return checks["count"] > 1

        outcome = integrate_page_ocr(
            db,
            cfg,
            run_id,
            puid,
            runtime=runtime,
            cancel_check=cancel_check,
        )
        assert outcome.completeness.page_status == "partially_analyzed"
        statuses = runtime.store.region_status_counts(puid)
        assert statuses.get("pending", 0) > 0
        run = db.conn.execute(
            "SELECT status FROM ocr_runs WHERE page_uid = ? ORDER BY started_at DESC LIMIT 1",
            (puid,),
        ).fetchone()
        assert run["status"] == OCR_RUN_INTERRUPTED
        assert any("cancelled" in error.lower() for error in outcome.errors)


def test_fusion_flag_off_does_not_invoke_ocr_or_claim_coverage(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path, fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101")
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert engine.calls == []
        assert outcome.coverage_status == "fully_analyzed"
        assert outcome.analysis_coverage["status"] == "fully_analyzed"
        assert _identity(db, run_id)["full_identifier"] == "A-101"


def test_index_run_cancel_check_leaves_pages_pending(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101")
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id, cancel_check=lambda: True)
        state = db.conn.execute(
            "SELECT status FROM index_states WHERE run_id = ? AND page_uid = ?",
            (run_id, puid),
        ).fetchone()
        assert outcome.complete is False
        assert state["status"] == "pending"
        assert outcome.coverage_status in ("not_evaluated", "not_analyzed")
        assert engine.calls == []
