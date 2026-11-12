"""CONSTRUCTION REVIEW-28 real local OCR raster-to-engineering check.

Skipped unless the isolated RapidOCR/ONNX Runtime stack is installed. This is
the real production-boundary proof: a native chain sheet and a verified
image-only derivative of the same sheet are processed through the existing
paths; the native path produces a native R-J1 chain and the image-only path
produces a narrow raster-qualified R-J1 chain with the same arithmetic result.
"""

from __future__ import annotations

import json

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

import fitz  # noqa: E402

from bim_engine.config import Config  # noqa: E402
from bim_engine.dimension_chain import (  # noqa: E402
    AUTHORITY_NATIVE,
    AUTHORITY_RASTER,
    detect_dimension_chains,
)
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.ocr_integration import build_ocr_runtime  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from _ocr_network import block_python_network  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402
from tests._stage3_fixtures import seed_pdf_run  # noqa: E402

W, H = 1191.0, 842.0
MM_PER_PT_1_10 = 25.4 / 72.0 * 10.0
UNIT_TEXT = "All dimensions in mm."


def _insert(page, x, baseline, text, size=10.0):
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _dimension(page, x0, x1, y, value):
    page.draw_line((x0, y), (x1, y), width=0.6)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.6)
    _insert(page, (x0 + x1) / 2.0 - 14.0, y - 4.0, value, 10.0)


def _native_sheet(path, *, overall=800):
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 120.0, UNIT_TEXT, 9.0)
    _insert(page, 60.0, 160.0, "1:10", 10.0)
    x = 200.0
    xs = [x]
    for value in (300, 200, 300):
        x += value / MM_PER_PT_1_10
        xs.append(x)
    for index, value in enumerate((300, 200, 300)):
        _dimension(page, xs[index], xs[index + 1], 300.0, str(value))
    _dimension(page, xs[0], xs[-1], 330.0, str(overall))
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, "CR28-REAL-01", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:10", 12.0)
    doc.save(str(path))
    doc.close()


def _image_only(native, image_only, *, dpi=300):
    src = fitz.open(str(native))
    pix = src[0].get_pixmap(dpi=dpi, alpha=False)
    png = image_only.with_suffix(".png")
    pix.save(str(png))
    out = fitz.open()
    page = out.new_page(width=W, height=H)
    page.insert_image(fitz.Rect(0.0, 0.0, W, H), filename=str(png))
    out.save(str(image_only), deflate=True, garbage=4)
    out.close()
    src.close()
    check = fitz.open(str(image_only))
    assert check[0].get_text("text").strip() == ""
    assert check[0].get_drawings() == []
    check.close()


def _cfg(tmp_path, name):
    cfg = Config(
        data_dir=tmp_path / name,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=12_000_000,
        ocr_region_dpi=200,
        ocr_engineering_min_confidence=0.50,
        raster_apparatus_enabled=True,
        raster_apparatus_dpi=200,
        raster_apparatus_max_candidates=16,
    )
    cfg.ensure_dirs()
    return cfg


def _raster_run(tmp_path, image_only, name):
    cfg = _cfg(tmp_path, name)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _page_uid = seed_pdf_run(db, image_only)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = build_ocr_runtime(db, cfg, analysis_run_id=run_id)
        with block_python_network():
            controller.index_run(run_id)
        return run_id, detect_dimension_chains(db, run_id)


def test_real_ocr_image_only_chain_completes_like_native(tmp_path):
    native = tmp_path / "native.pdf"
    image_only = tmp_path / "imageonly.pdf"
    _native_sheet(native)
    _image_only(native, image_only)

    db, _cfg_native, run_id, _mapping = run_pdf_run(
        tmp_path / "native-run", {"native.pdf": _native_sheet}
    )
    try:
        native_result = detect_dimension_chains(db, run_id)
        assert native_result.qualified_chains == 1
        assert native_result.chains[0].evidence_authority == AUTHORITY_NATIVE
        assert native_result.chains[0].outcome == "consistent_exact"
        assert native_result.chains[0].total_value == 800.0
    finally:
        db.close()

    run_id, raster_result = _raster_run(tmp_path, image_only, "raster-run")
    assert raster_result.qualified_chains == 1
    chain = raster_result.chains[0]
    assert chain.evidence_authority == AUTHORITY_RASTER
    assert chain.outcome == "consistent_exact"
    assert chain.total_value == 800.0
    assert chain.overall_value == 800.0
    assert raster_result.raster_qualified_segments == 3
    # Every raster reading carries its own render/provenance record.
    assert all(
        segment.raster_provenance and segment.raster_provenance["render_sha256"]
        for segment in chain.segments
    )
    assert chain.overall.raster_provenance


def test_real_ocr_image_only_changed_value_is_an_advisory_inquiry(tmp_path):
    native = tmp_path / "native-changed.pdf"
    image_only = tmp_path / "imageonly-changed.pdf"
    _native_sheet(native, overall=810)
    _image_only(native, image_only)
    run_id, result = _raster_run(tmp_path, image_only, "raster-changed")
    assert result.qualified_chains == 1
    assert result.arithmetic_disagreements == 1
    chain = result.chains[0]
    assert chain.total_value == 800.0
    assert chain.overall_value == 810.0
    assert chain.difference_mm == -10.0
    assert chain.evidence_authority == AUTHORITY_RASTER
    # The persisted annotation remains advisory; only the rule reading is
    # qualified. No comparison or subject is fabricated.
    cfg = _cfg(tmp_path, "raster-changed")
    with Database(cfg.db_path) as db:
        row = db.conn.execute(
            "SELECT status, comparison_eligible, evidence_json FROM dimension_annotations "
            "WHERE run_id = ? AND printed_value = 810 LIMIT 1",
            (run_id,),
        ).fetchone()
        assert row is not None
        assert row["status"] == "observed"
        assert row["comparison_eligible"] == 0
        evidence = json.loads(row["evidence_json"])
        assert evidence["raster_apparatus"]["status"] == "corroborated_advisory"
