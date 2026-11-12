"""CONSTRUCTION REVIEW-26 raster engineering-coverage truth.

CR26 established that a genuine archival raster sheet can yield OCR numbers
without any independent dimension apparatus, scale agreement or engineering
subject. The rule set completing is not an engineering review. This regression
proves the coverage projection says so, without changing an annotation, finding,
comparison or admission.

The OCR engine is the existing deterministic fixture engine. It proves the
production indexing-to-coverage path; it is not an OCR accuracy claim.
"""

from __future__ import annotations

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_native_titleblock,
    seed_pdf_run,
)

NUMBER_BOX = (80.0, 80.0, 140.0, 87.0)
TEXT_ONLY_LIMITATION = "required a raster/OCR read but"


def _config(tmp_path) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_engineering_min_confidence=0.80,
    )
    cfg.ensure_dirs()
    return cfg


def _controller(db: Database, cfg: Config, engine) -> IndexingController:
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=engine
    )
    return controller


def test_text_only_raster_value_is_not_engineering_complete(tmp_path):
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf",
        number="A-101",
        body_image=(30.0, 30.0, 360.0, 280.0),
    )
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(
            number="A-101",
            absolute_lines=(("1200", NUMBER_BOX, 0.91),),
        )
        _controller(db, cfg, engine).index_run(run_id)

        # The production indexing path admitted a numeric OCR observation but
        # cannot establish independent apparatus, scale or a subject for it.
        rows = db.conn.execute(
            "SELECT status, evidence_json FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["status"] in ("observed", "ambiguous", "partial", "refused")

        summary = build_coverage_summary(
            db,
            run_id,
            task_complete=True,
            engineering_rules="complete",
            findings_total=0,
        )
        assert summary.engineering_rules == "partial"
        assert summary.engineering_analysis_status == "partial"
        assert summary.overall_status == "partially_analyzed"
        assert any(TEXT_ONLY_LIMITATION in reason for reason in summary.limitations)
        assert summary.findings_total == 0


def test_native_page_without_ocr_keeps_complete_engineering_coverage(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101")
        _controller(db, cfg, engine).index_run(run_id)
        assert engine.calls == []

        summary = build_coverage_summary(
            db,
            run_id,
            task_complete=True,
            engineering_rules="complete",
            findings_total=0,
        )
        assert summary.engineering_rules == "complete"
        assert not any(TEXT_ONLY_LIMITATION in reason for reason in summary.limitations)
