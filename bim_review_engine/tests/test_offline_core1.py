"""Offline Core 1 integrated tests: OCR routing, evidence bridge and coverage.

The OCR engine here is the deterministic fixture engine. That proves the normal
analysis path, evidence admission and persistence. Real pinned-model inference is
exercised separately in ``test_offline_core1_real.py`` inside the isolated OCR
environment.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.extraction import PdfInfo
from bim_engine.indexing import IndexingController
from bim_engine.ocr_engineering_evidence import admitted_dimension_spans
from bim_engine.ocr_evidence import (
    APPLICABILITY_APPLICABLE,
    IDENTITY_UNRESOLVED,
    OcrObservation,
    compute_completeness,
)
from bim_engine.ocr_fusion import AGREEMENT, OCR_ONLY, FusionLink, FusionResult
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_native_titleblock,
    build_raster_only,
    seed_pdf_run,
)

NUMBER_BOX = (80.0, 80.0, 140.0, 87.0)


def _config(tmp_path, *, fusion: bool = True, min_confidence: float = 0.80) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=fusion,
        ocr_max_image_pixels=4_000_000,
        ocr_engineering_min_confidence=min_confidence,
    )
    cfg.ensure_dirs()
    return cfg


def _controller(db: Database, cfg: Config, engine) -> IndexingController:
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=engine
    )
    return controller


def _annotations(db: Database, run_id: str) -> list:
    return db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? "
        "ORDER BY annotation_key",
        (run_id,),
    ).fetchall()


def _ocr_annotations(db: Database, run_id: str) -> list:
    out = []
    for row in _annotations(db, run_id):
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except (TypeError, ValueError):
            evidence = {}
        if evidence.get("evidence_origin") == "ocr":
            out.append((row, evidence))
    return out


def test_native_sufficient_page_does_not_invoke_ocr(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101")
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert engine.calls == [], "a native-sufficient page must not be OCRed"
        assert outcome.coverage_status == "fully_analyzed"
        assert outcome.analysis_coverage["ocr_required_pages"] == 0


def test_mixed_raster_numeric_annotation_is_persisted_with_ocr_provenance(tmp_path):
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
        engine = FakeOcrEngine(
            number="A-101",
            absolute_lines=(("1200", NUMBER_BOX, 0.91),),
        )
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)

        assert engine.calls, "mixed image content must receive selective OCR"
        rows = _ocr_annotations(db, run_id)
        assert len(rows) == 1
        row, evidence = rows[0]
        assert row["printed_text"] == "1200"
        assert row["printed_value"] == 1200.0
        assert row["status"] in ("observed", "ambiguous", "partial", "refused")
        assert row["comparison_eligible"] == 0
        provenance = evidence["ocr_provenance"]
        assert evidence["span_source"] == "local_ocr"
        assert evidence["engineering_admission"] in (
            "advisory_ocr_text",
            "geometry_corroborated",
        )
        assert provenance["observation_id"]
        assert provenance["confidence"] == pytest.approx(0.91, abs=1e-6)
        assert provenance["engine"] == "fake"
        assert provenance["source_file_sha256"]
        assert provenance["page_uid"]
        # Exact stored PDF coordinates survive the bridge.
        assert json.loads(row["text_bbox_json"]) == pytest.approx(list(NUMBER_BOX))

        ocr_stats = outcome.analysis_coverage["ocr_engineering_evidence"]
        assert ocr_stats["annotations_total"] == 1
        assert ocr_stats["pages"] == 1
        assert any(
            "recovered by local OCR" in reason
            for reason in outcome.analysis_coverage["limitations"]
        )
        # An OCR-only numeric observation is not a confirmed engineering finding.
        assert outcome.analysis_coverage["status"] != "analyzed_with_findings"
        assert evidence["ocr_comparison_eligible"] is False


def test_low_confidence_numeric_ocr_is_refused(tmp_path):
    width, height = 842.0, 1191.0
    pdf = build_native_titleblock(
        tmp_path / "A-101.pdf",
        number="A-101",
        width=width,
        height=height,
        body_image=(30.0, 30.0, 360.0, 280.0),
    )
    cfg = _config(tmp_path, min_confidence=0.80)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(
            number="A-101",
            absolute_lines=(("1200", NUMBER_BOX, 0.42),),
        )
        controller = _controller(db, cfg, engine)
        controller.index_run(run_id)

        assert _ocr_annotations(db, run_id) == []
        identity = db.conn.execute(
            "SELECT evidence_json FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        evidence = json.loads(identity["evidence_json"] or "{}")
        bridge = evidence["ocr_engineering"]
        assert bridge["admitted_total"] == 0
        assert bridge["refused"]["refused_low_confidence"] >= 1
        assert puid


def test_agreement_observation_is_not_readmitted(tmp_path):
    observation = _observation("1200", confidence=0.95)
    fusion = FusionResult(
        runs=(),
        links=(
            FusionLink(
                run_id=0,
                status=AGREEMENT,
                text="1200",
                ocr_observation_ids=(observation.observation_id,),
            ),
        ),
    )
    spans, summary = admitted_dimension_spans(
        (observation,),
        fusion=fusion,
        page_uid=observation.page_uid,
        min_confidence=0.80,
    )
    assert spans == []
    assert summary["refused"]["refused_native_agreement"] == 1


def test_unclassified_ocr_observation_is_refused(tmp_path):
    observation = _observation("1200", confidence=0.95)
    spans, summary = admitted_dimension_spans(
        (observation,),
        fusion=None,
        page_uid=observation.page_uid,
        min_confidence=0.80,
    )
    assert spans == []
    assert summary["refused"]["refused_unclassified"] == 1


def test_title_block_role_is_not_admitted_as_dimension_evidence():
    # GENERALIZATION-3R: a title-block prior contains numbers, but it must not
    # consume the bounded dimension-span budget (the annotation detector rejects
    # it later anyway). Returning it as an engineering span starves real body
    # dimensions when the cap is reached.
    observation = replace(
        _observation("1200", confidence=0.95), role="title_block"
    )
    fusion = FusionResult(
        runs=(),
        links=(
            FusionLink(
                run_id=0,
                status=OCR_ONLY,
                text="1200",
                ocr_observation_ids=(observation.observation_id,),
            ),
        ),
    )
    spans, summary = admitted_dimension_spans(
        (observation,),
        fusion=fusion,
        page_uid=observation.page_uid,
        min_confidence=0.80,
    )
    assert spans == []
    assert summary["refused"]["refused_non_dimension_role"] == 1


def test_suppressed_body_duplicate_adopts_overlapping_ocr_status():
    # A body tile and a title-block prior can recognise the same printed token
    # at the same location. Fusion links only the canonical observation, so the
    # body duplicate has no individual status. It must inherit the overlapping
    # OCR-only evidence rather than being refused as unclassified while the
    # title-block copy is refused by role (which together lost the value).
    block = replace(
        _observation("610", confidence=0.95),
        observation_id="ocr-block",
        role="title_block",
        region_key="titleblock-prior-top",
    )
    body = replace(
        _observation("610", confidence=0.95),
        observation_id="ocr-body",
        role="body",
        region_key="tile-1",
    )
    fusion = FusionResult(
        runs=(),
        links=(
            FusionLink(
                run_id=0,
                status=OCR_ONLY,
                text="610",
                ocr_observation_ids=(block.observation_id,),
            ),
        ),
    )
    spans, summary = admitted_dimension_spans(
        (block, body),
        fusion=fusion,
        page_uid=body.page_uid,
        min_confidence=0.80,
    )
    assert len(spans) == 1
    assert spans[0]["evidence_origin"] == "ocr"
    assert summary["admitted_total"] == 1
    assert summary["refused"]["refused_non_dimension_role"] == 1
    assert summary["refused"]["refused_unclassified"] == 0


def test_native_complete_unresolved_identity_is_partial_even_without_ocr():
    completeness = compute_completeness(
        page_uid="page-1",
        source_file_sha256="a" * 64,
        native_complete=True,
        ocr_required=False,
        regions=(),
        identity_required=True,
        identity_status=IDENTITY_UNRESOLVED,
        identity_applicability=APPLICABILITY_APPLICABLE,
    )
    assert completeness.page_status == "partially_analyzed"
    assert any("drawing identity was not resolved" in r for r in completeness.reasons)


def test_record_interpretation_downgrades_even_when_ocr_not_required(tmp_path):
    from bim_engine.ocr_store import OcrStore

    with Database(tmp_path / "ocr.sqlite3") as db:
        db.init_schema()
        db.create_run(
            run_id="run-1",
            source_root=str(tmp_path),
            engine_version="test",
            min_native_text_chars=20,
        )
        db.upsert_source_file(
            "a" * 64,
            10,
            PdfInfo(
                valid=True,
                page_count=1,
                metadata={},
                is_pdf=True,
                is_encrypted=False,
                needs_pass=False,
            ),
            "valid",
        )
        db.ensure_page("page-1", "a" * 64, 0)
        run_file_id = db.add_run_file(
            "run-1", "native.pdf", "a" * 64, 10, 0.0, 1, "extracted"
        )
        db.add_run_page("run-1", run_file_id, "page-1", 0, "extracted")
        store = OcrStore(db)
        completeness = compute_completeness(
            page_uid="page-1",
            source_file_sha256="a" * 64,
            native_complete=True,
            ocr_required=False,
            regions=(),
            identity_status="not_evaluated",
        )
        store.record_completeness(completeness, analysis_run_id="run-1")
        updated = store.record_interpretation(
            analysis_run_id="run-1",
            page_uid="page-1",
            identity_status=IDENTITY_UNRESOLVED,
            identity_applicability=APPLICABILITY_APPLICABLE,
        )
        assert updated is not None
        assert updated.page_status == "partially_analyzed"


def test_alternative_required_page_is_never_full_analysis(tmp_path):
    with Database(tmp_path / "cov.sqlite3") as db:
        db.init_schema()
        db.create_run(
            run_id="run-1",
            source_root=str(tmp_path),
            engine_version="test",
            min_native_text_chars=20,
        )
        # Register one page whose extraction status is alternative_required.
        db.upsert_source_file(
            "b" * 64,
            10,
            PdfInfo(
                valid=True,
                page_count=1,
                metadata={},
                is_pdf=True,
                is_encrypted=False,
                needs_pass=False,
            ),
            "valid",
        )
        db.ensure_page("page-alt", "b" * 64, 0)
        run_file_id = db.add_run_file(
            "run-1", "alt.pdf", "b" * 64, 10, 0.0, 1, "extracted"
        )
        db.add_run_page("run-1", run_file_id, "page-alt", 0, "alternative_required")
        db.conn.execute(
            "UPDATE pages SET extraction_status = 'alternative_required' WHERE page_uid = ?",
            ("page-alt",),
        )
        db.conn.commit()

        summary = build_coverage_summary(db, "run-1", task_complete=True)
        assert summary.status != "fully_analyzed"
        assert any("alternative read" in reason for reason in summary.limitations)


def test_cli_offline_ocr_switch_enables_both_existing_flags(tmp_path):
    from bim_engine.cli import _make_config, build_parser

    parser = build_parser()
    on = parser.parse_args(
        ["--data-dir", str(tmp_path), "--offline-ocr", "index", "--run-id", "r1"]
    )
    cfg_on = _make_config(on)
    assert cfg_on.ocr_experimental_enabled is True
    assert cfg_on.ocr_fusion_enabled is True
    assert cfg_on.ocr_engineering_min_confidence == pytest.approx(0.80)

    off = parser.parse_args(["--data-dir", str(tmp_path), "index", "--run-id", "r1"])
    cfg_off = _make_config(off)
    assert cfg_off.ocr_experimental_enabled is False
    assert cfg_off.ocr_fusion_enabled is False


def _observation(
    text: str,
    *,
    confidence: float,
    box: tuple[float, float, float, float] = NUMBER_BOX,
    page_uid: str = "page-1",
) -> OcrObservation:
    return OcrObservation(
        observation_id=f"ocr-test-{text}-{confidence}",
        source_file_sha256="c" * 64,
        page_uid=page_uid,
        page_index=0,
        region_id="region-1",
        region_key="region-1",
        role="body",
        raw_text=text,
        normalized_text=text,
        polygon=(
            (box[0], box[1]),
            (box[2], box[1]),
            (box[2], box[3]),
            (box[0], box[3]),
        ),
        bbox=box,
        pixel_polygon=(),
        confidence=confidence,
        engine="fake",
        engine_version="1.0",
        model_id="fake",
        model_sha256="0" * 64,
        manifest_id="fake",
        preprocessing="none",
        preprocessing_version="1",
        render_id="render-1",
        line_index=0,
        orientation=0,
    )
