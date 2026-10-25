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
