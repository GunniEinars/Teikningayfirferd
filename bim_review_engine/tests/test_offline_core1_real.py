"""Offline Core 1 real-OCR proof through the normal source analysis path.

This test uses the pinned local RapidOCR/ONNX Runtime stack and the repository's
verified model manifest. It proves that a raster-only numeric annotation can be
recovered by real local inference, admitted into the existing dimension evidence
layer with provenance, and reported truthfully. It is skipped when the isolated
OCR stack is not installed.

Runtime is intentionally small (one synthetic raster page); the deterministic
suite proves routing/persistence breadth without paying model-load cost per case.
"""

from __future__ import annotations

import json

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

import fitz  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from bim_engine.config import Config  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.ocr_integration import OcrRuntime  # noqa: E402
from bim_engine.ocr_store import OcrStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from _ocr_network import block_python_network  # noqa: E402
from tests._pdf_save import save_deterministic  # noqa: E402
from tests._stage3_fixtures import seed_pdf_run  # noqa: E402


def _raster_number_pdf(path):
    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arialbd.ttf", 48)
    except OSError:  # pragma: no cover - platform dependent
        font = ImageFont.load_default()
    draw.text((160, 220), "1200", fill="black", font=font)
    png = path.with_suffix(".png")
    image.save(png)

    doc = fitz.open()
    page = doc.new_page(width=560.0, height=315.0)
    page.insert_image(fitz.Rect(0.0, 0.0, 560.0, 315.0), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path


def test_real_ocr_numeric_annotation_reaches_dimension_evidence(tmp_path):
    pdf = _raster_number_pdf(tmp_path / "raster-number.pdf")
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_region_dpi=200,
        ocr_engineering_min_confidence=0.50,
    )
    cfg.ensure_dirs()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        controller = IndexingController(db, cfg)
        from bim_engine.ocr_integration import build_ocr_runtime

        controller._ocr_runtime = build_ocr_runtime(
            db, cfg, analysis_run_id=run_id
        )
        with block_python_network():
            outcome = controller.index_run(run_id)

        evidence_rows = db.conn.execute(
            "SELECT printed_text, printed_value, status, comparison_eligible, "
            "evidence_json, text_bbox_json FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        ocr_rows = []
        for row in evidence_rows:
            evidence = json.loads(row["evidence_json"] or "{}")
            if evidence.get("evidence_origin") == "ocr":
                ocr_rows.append((row, evidence))

        assert ocr_rows, (
            "real local OCR did not produce an admitted numeric annotation; "
            f"coverage={outcome.analysis_coverage}"
        )
        row, evidence = ocr_rows[0]
        assert row["printed_text"].strip() in ("1200", "1,200")
        assert row["comparison_eligible"] == 0
        provenance = evidence["ocr_provenance"]
        assert provenance["engine"] == "rapidocr"
        assert provenance["model_sha256"]
        assert provenance["confidence"] > 0.0
        assert provenance["source_file_sha256"]
        assert provenance["raw_text"]
        stats = outcome.analysis_coverage["ocr_engineering_evidence"]
        assert stats["annotations_total"] >= 1
        # Real OCR text alone is advisory; no confirmed conclusion is derived.
        assert evidence["engineering_admission"] in (
            "advisory_ocr_text",
            "geometry_corroborated",
        )

def test_real_ocr_assisted_dimension_pair_reaches_v1_engineering_comparison(tmp_path):
    """Real local OCR supplies the only printed width; native geometry corroborates.

    This is the Offline Core 1R Level C path with the pinned real engine. The
    image text is the only source of the width number; the footprint, leader,
    extension ticks, scale, element mark and printed-mm declaration are native.
    The contradictory pair must yield exactly one OCR-assisted advisory finding.
    """

    import time

    from bim_engine.controller import ProcessingController
    from bim_engine.detection import DetectionController
    from bim_engine.ocr_integration import OcrRuntime, build_ocr_runtime
    from bim_engine.ocr_store import OcrStore
    from tests._offline_core1r_fixture import build_tagged_column_pdf

    source = tmp_path / "src"
    source.mkdir(parents=True, exist_ok=True)
    build_tagged_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        source / "b.pdf",
        number="21031-TC-902-20000-1-00-A42",
        size=550,
        raster_width=True,
    )
    cfg = Config(
        data_dir=tmp_path / "data",
        source_root=source,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_engineering_comparison_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=200,
        ocr_engineering_min_confidence=0.50,
    )
    cfg.ensure_dirs()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = ProcessingController(db, cfg).start_run(source).run_id
        controller = IndexingController(db, cfg)
        runtime = build_ocr_runtime(db, cfg, analysis_run_id=run_id)
        engine = runtime.engine
        calls = []
        original_recognize = engine.recognize

        def counting_recognize(request):
            calls.append(request.region_id)
            return original_recognize(request)

        engine.recognize = counting_recognize
        controller._ocr_runtime = runtime
        cold_started = time.perf_counter()
        with block_python_network():
            outcome = controller.index_run(run_id)
        cold_seconds = time.perf_counter() - cold_started
        assert calls, "the real engine must be invoked for the raster width"
        assert cold_seconds > 0.0

        detection = DetectionController(db, cfg).detect(run_id)
        report = detection.native_dimension_comparison
        assert report["status"] == "completed", report
        assert report["ocr_observations"] >= 1, report
        assert report["ocr_assisted_comparisons"] >= 1, report
        assert report["ocr_assisted_findings"] == 1, report

        b_page = db.conn.execute(
            "SELECT page_uid FROM run_pages rp JOIN run_files rf "
            "ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ? AND rf.rel_path = ?",
            (run_id, "b.pdf"),
        ).fetchone()["page_uid"]
        chain = db.conn.execute(
            "SELECT value, chain_json, footprint_json FROM dimension_chains "
            "WHERE run_id = ? AND page_uid = ? "
            "AND property_name = 'cross_section_width'",
            (run_id, b_page),
        ).fetchone()
        assert chain is not None
        payload = json.loads(chain["chain_json"] or "{}")
        assert payload["evidence_origin"] == "ocr"
        assert chain["value"] == 550.0
        # The OCR bbox mapped back into the same PDF coordinate frame: the
        # independently computed dimension boundaries must bracket the native
        # footprint within the existing 2 pt admission tolerance.
        footprint = json.loads(chain["footprint_json"] or "[]")
        boundaries = payload["boundaries"]
        assert abs(float(boundaries[0]) - float(footprint[0])) <= 2.0
        assert abs(float(boundaries[1]) - float(footprint[2])) <= 2.0
        provenance = payload["ocr_provenance"]
        assert provenance["ocr_engine"] == "rapidocr"
        assert provenance["ocr_model_sha256"]
        assert provenance["ocr_source_file_sha256"]
        assert float(provenance["ocr_confidence"]) > 0.0

        finding = db.conn.execute(
            "SELECT comparison_json FROM visual_findings WHERE run_id = ? "
            "AND comparison_json LIKE '%ocr_corroborated_candidate%'",
            (run_id,),
        ).fetchone()
        assert finding is not None
        comparison = json.loads(finding["comparison_json"] or "{}")
        assert comparison["ocr_assisted"] is True
        assert comparison["property_name"] == "cross_section_width"

        # Warm run: a fresh runtime with the *same* engine/manifest identity that
        # refuses to run must still complete from the durable OCR cache. A
        # different identity would be a cache miss and would not prove reuse.
        cold_engine = engine
        warm_call_count = 0

        class _SameIdentityRefusingEngine:
            def __init__(self, manifest) -> None:
                self.manifest = manifest
                self.engine_id = str(manifest.engine_id)
                self.engine_version = str(manifest.engine_version)

            def recognize(self, request):
                nonlocal warm_call_count
                warm_call_count += 1
                raise AssertionError("warm run performed a duplicate OCR inference")

            def close(self):
                pass

        warm_runtime = OcrRuntime(
            db=db,
            config=cfg,
            store=OcrStore(db),
            engine=_SameIdentityRefusingEngine(cold_engine.manifest),
            analysis_run_id=run_id,
        )
        controller._ocr_runtime = warm_runtime
        warm_started = time.perf_counter()
        with block_python_network():
            warm = controller.reindex(run_id)
        warm_seconds = time.perf_counter() - warm_started
        assert warm_call_count == 0, "the warm run must perform zero inference"
        assert warm.analysis_coverage["pages_evaluated"] == 2
        assert warm_seconds < cold_seconds, (cold_seconds, warm_seconds)

        # The warm pass must recover the OCR-derived chain, not merely leave the
        # old finding rows in place.
        warm_chain = db.conn.execute(
            "SELECT value, chain_json FROM dimension_chains "
            "WHERE run_id = ? AND page_uid = ? "
            "AND property_name = 'cross_section_width'",
            (run_id, b_page),
        ).fetchone()
        assert warm_chain is not None, "the warm cached pass lost the OCR chain"
        assert warm_chain["value"] == 550.0
        warm_payload = json.loads(warm_chain["chain_json"] or "{}")
        assert warm_payload["evidence_origin"] == "ocr"
        assert warm_payload["comparison_context_origin"] == "native"
        warm_annotation = db.conn.execute(
            "SELECT comparison_eligible, evidence_json FROM dimension_annotations "
            "WHERE run_id = ? AND page_uid = ? AND printed_value = 550.0",
            (run_id, b_page),
        ).fetchone()
        assert warm_annotation is not None
        assert warm_annotation["comparison_eligible"] == 1
        warm_evidence = json.loads(warm_annotation["evidence_json"] or "{}")
        assert warm_evidence["comparison_admission"].startswith("admitted_to_")
        assert warm_evidence["ocr_provenance"]["observation_id"]

        # A fresh detection pass must consume the warm chain and keep the same
        # advisory finding current (not a stale row from the cold run).
        warm_detection = DetectionController(db, cfg).detect(run_id)
        warm_report = warm_detection.native_dimension_comparison
        assert warm_report["status"] == "completed", warm_report
        assert warm_report["ocr_assisted_comparisons"] >= 1, warm_report
        assert warm_report["ocr_assisted_findings"] == 1, warm_report
        from bim_engine.review_contract import build_review_contract

        contract = build_review_contract(db, run_id)
        ocr_findings = [
            item
            for item in contract["findings"]
            if (item.get("provenance") or {}).get("producer") == "v1_ocr_assisted"
        ]
        assert len(ocr_findings) == 1
        assert ocr_findings[0]["machine_stale"] is False
        print(
            f"offline-core1r real: cold={cold_seconds:.3f}s warm={warm_seconds:.3f}s "
            f"ocr_calls={len(calls)} warm_inference={warm_call_count}"
        )
