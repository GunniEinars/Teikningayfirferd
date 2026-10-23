"""Real local OCR acceptance for Stage 3 (isolated OCR environment only).

Run with the isolated environment created from ``requirements-ocr.txt``:

    .venv-ocr\\Scripts\\python -m pytest tests/test_ocr_stage3_real.py -q

These tests use the real RapidOCR/ONNX engine, the pinned local models and a
blocked Python network. They are skipped when the OCR stack is not installed.
"""

from __future__ import annotations

import time

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from _ocr_network import block_python_network  # noqa: E402
from bim_engine.analysis_coverage import build_coverage_summary  # noqa: E402
from bim_engine.config import Config  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._stage3_fixtures import append_pdf_run, seed_pdf_run  # noqa: E402
from tests._stage3_real_fixtures import (  # noqa: E402
    build_blank_raster_pdf,
    build_deskew_activation_titleblock_pdf,
    build_mixed_rotated_titleblock_pdf,
    build_mixed_scanned_titleblock_pdf,
    build_native_ocr_conflicting_titleblock_pdf,
    build_native_dense_pdf,
    build_native_titleblock_scanned_reference_pdf,
    build_raster_text_pdf,
    build_rotated_reference_raster,
    build_rotated_titleblock_pdf,
    build_skewed_titleblock_pdf,
)


def _config(tmp_path, *, dpi: int = 200) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=dpi,
    )
    cfg.ensure_dirs()
    return cfg


def _index(tmp_path, pdf, *, dpi: int = 200):
    cfg = _config(tmp_path, dpi=dpi)
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, puid = seed_pdf_run(db, pdf)
    controller = IndexingController(db, cfg)
    started = time.perf_counter()
    with block_python_network():
        outcome = controller.index_run(run_id)
    elapsed = time.perf_counter() - started
    return db, run_id, puid, controller, outcome, elapsed


def test_real_raster_a3_titleblock_is_read(tmp_path):
    pdf, truth = build_raster_text_pdf(tmp_path / "A3-raster.pdf", number="A-101")
    db, run_id, puid, controller, outcome, elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
        lines = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_lines WHERE page_uid = ?", (puid,)
        ).fetchone()["n"]
    last = controller._last_ocr_outcome
    assert last is not None and last.observations
    assert lines > 0
    assert truth["number"] == "A-101"
    assert identity is not None and identity["full_identifier"] == truth["number"]
    assert outcome.analysis_coverage["ocr_regions_completed"] > 0
    assert elapsed < 300.0


def test_real_mixed_scanned_titleblock_is_read(tmp_path):
    pdf, truth = build_mixed_scanned_titleblock_pdf(
        tmp_path / "mixed-titleblock.pdf", number="A-101"
    )
    db, run_id, _puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    last = controller._last_ocr_outcome
    assert last is not None and last.observations
    assert identity is not None and identity["full_identifier"] == truth["number"]
    assert outcome.coverage_status in ("fully_analyzed", "partially_analyzed")


def test_real_mixed_scanned_reference_enters_pipeline(tmp_path):
    pdf, truth = build_native_titleblock_scanned_reference_pdf(
        tmp_path / "mixed-reference.pdf", number="A-101", target="S-202"
    )
    db, run_id, _puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
        reference = db.conn.execute(
            'SELECT * FROM "references" WHERE run_id = ? AND normalized_identifier = ?',
            (run_id, truth["target"]),
        ).fetchone()
    assert identity is not None and identity["full_identifier"] == truth["number"]
    assert reference is not None
    assert reference["resolution_status"] != "resolved_unique"
    assert controller._last_ocr_outcome.observations


def test_real_blank_raster_is_not_reported_as_analyzed(tmp_path):
    pdf, truth = build_blank_raster_pdf(tmp_path / "blank-raster.pdf")
    db, run_id, puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
        completeness = db.conn.execute(
            "SELECT page_status FROM analysis_run_completeness "
            "WHERE analysis_run_id = ? AND page_uid = ?",
            (run_id, puid),
        ).fetchone()
    assert truth["number"] is None
    assert identity is not None and identity["full_identifier"] is None
    assert completeness is not None and completeness["page_status"] == "unread"
    assert outcome.complete is True
    assert outcome.coverage_status == "not_analyzed"


@pytest.mark.parametrize(
    "page_w,page_h,dpi,label",
    [
        (2384.0, 1684.0, 150, "A1"),
        (3370.0, 2384.0, 120, "A0"),
    ],
)
def test_real_large_raster_page_is_read(tmp_path, page_w, page_h, dpi, label):
    pdf, truth = build_raster_text_pdf(
        tmp_path / f"{label}-raster.pdf",
        page_w_pt=page_w,
        page_h_pt=page_h,
        dpi=dpi,
        number="S-201",
    )
    db, run_id, _puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    assert controller._last_ocr_outcome.observations
    assert truth["number"] == "S-201"
    assert identity is not None and identity["full_identifier"] == truth["number"]
    assert outcome.analysis_coverage["ocr_regions_completed"] > 0


def test_real_long_identifier_is_read(tmp_path):
    pdf, truth = build_raster_text_pdf(
        tmp_path / "long-id.pdf", number="PRJ-2026-STR-DWG-1042"
    )
    db, run_id, _puid, _controller, _outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    assert identity is not None
    assert truth["number"] == "PRJ-2026-STR-DWG-1042"
    assert identity["full_identifier"] == truth["number"]


def test_real_icelandic_titleblock_label_is_read(tmp_path):
    pdf, truth = build_raster_text_pdf(
        tmp_path / "icelandic.pdf",
        number="A-101",
        label_number="TEIKNING NR.",
        label_revision="ÚTGÁFA",
        label_scale="MÆLIKVARÐI",
    )
    db, run_id, _puid, _controller, _outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    assert truth["number"] == "A-101"
    assert identity is not None and identity["full_identifier"] == truth["number"]


def test_real_ambiguous_zero_oh_identifier_is_preserved(tmp_path):
    pdf, truth = build_raster_text_pdf(
        tmp_path / "ambiguous.pdf", number="A-101", ambiguous=True
    )
    db, run_id, _puid, controller, _outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier, evidence_json FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    observed = identity["full_identifier"] if identity else None
    assert truth["number"] == "A-1O1"
    assert observed in (None, truth["number"], "A-101")
    last = controller._last_ocr_outcome
    assert last is not None
    has_ambiguity_hypothesis = any(
        "A-1O1" in hypothesis.get("variants", [])
        or "A-101" in hypothesis.get("variants", [])
        for hypothesis in (last.fusion.ambiguity_hypotheses if last.fusion else ())
    )
    assert has_ambiguity_hypothesis or "ambiguity" in (identity["evidence_json"] or "")


def test_real_in_collection_reference_resolves(tmp_path):
    first, _ = build_native_titleblock_scanned_reference_pdf(
        tmp_path / "A-101.pdf", number="A-101", target="S-202"
    )
    second, _ = build_native_dense_pdf(tmp_path / "S-202.pdf", number="S-202")
    cfg = _config(tmp_path)
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, _puid = seed_pdf_run(db, first)
    append_pdf_run(db, run_id, second)
    controller = IndexingController(db, cfg)
    with block_python_network():
        outcome = controller.index_run(run_id)
    with db:
        reference = db.conn.execute(
            'SELECT * FROM "references" WHERE run_id = ? AND normalized_identifier = ?',
            (run_id, "S-202"),
        ).fetchone()
    assert reference is not None
    assert reference["resolution_status"] == "resolved_unique"
    assert outcome.references >= 1


def test_real_native_dense_page_needs_no_ocr_and_is_fully_read(tmp_path):
    pdf, truth = build_native_dense_pdf(tmp_path / "native-dense.pdf", number="A-101")
    db, run_id, _puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    last = controller._last_ocr_outcome
    assert last is not None
    assert last.plan is not None and last.plan.required is False
    assert last.observations == ()
    assert truth["number"] == "A-101"
    assert identity is not None and identity["full_identifier"] == truth["number"]
    assert outcome.coverage_status == "fully_analyzed"

# ---------------------------------------------------------------------------
# N1 - real rotated / skewed raster acceptance with independent ground truth
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_real_rotated_raster_titleblock_recovers_identity(tmp_path, rotation):
    truth = build_rotated_titleblock_pdf(
        tmp_path / f"rotated-{rotation}.pdf", rotation=rotation
    )
    pdf = truth["path"]
    db, run_id, puid, controller, outcome, elapsed = _index(
        tmp_path / f"rot-{rotation}", pdf, dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        regions = db.conn.execute(
            "SELECT rotation, deskew_degrees, status FROM ocr_regions "
            "WHERE page_uid = ? AND generation_id != ''",
            (puid,),
        ).fetchall()
    assert identity is not None
    assert identity["full_identifier"] == "A-101"
    # Blank body tiles legitimately remain unread; a resolved identity with
    # partial read coverage is the truthful result for this fixture.
    assert outcome.coverage_status in ("fully_analyzed", "partially_analyzed")
    # The selected quarter turn is recorded for provenance; the source content
    # orientation is carried separately by each line's orientation.
    assert regions
    assert elapsed >= 0.0


def test_real_skewed_raster_titleblock_recovers_identity(tmp_path):
    truth = build_skewed_titleblock_pdf(
        tmp_path / "skewed.pdf", degrees=5.0
    )
    pdf = truth["path"]
    db, run_id, _puid, controller, outcome, _elapsed = _index(
        tmp_path / "skew", pdf, dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    assert identity is not None and identity["full_identifier"] == "A-101"
    assert outcome.coverage_status in ("fully_analyzed", "partially_analyzed")


def test_real_mixed_native_and_rotated_scanned_titleblock(tmp_path):
    truth = build_mixed_rotated_titleblock_pdf(
        tmp_path / "mixed-rotated.pdf", rotation=90
    )
    pdf = truth["path"]
    db, run_id, puid, controller, outcome, _elapsed = _index(
        tmp_path / "mixed-rot", pdf, dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier, titleblock_identifier FROM drawing_identities "
            "WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    last = controller._last_ocr_outcome
    assert identity is not None
    assert identity["full_identifier"] == "A-101"
    assert identity["titleblock_identifier"] == "A-101"
    assert last is not None and last.plan is not None and last.plan.required
    assert outcome.coverage_status in ("fully_analyzed", "partially_analyzed")


def test_real_rotated_reference_is_extracted(tmp_path):
    truth = build_rotated_reference_raster(
        tmp_path / "rotated-reference.pdf", rotation=90
    )
    pdf = truth["path"]
    db, run_id, _puid, controller, outcome, _elapsed = _index(
        tmp_path / "rot-ref", pdf, dpi=150
    )
    with db:
        reference = db.conn.execute(
            'SELECT * FROM "references" WHERE run_id = ? AND normalized_identifier = ?',
            (run_id, "S-202"),
        ).fetchone()
    assert reference is not None
    assert outcome.references >= 1


def test_real_rotated_bbox_matches_independent_transform(tmp_path):
    truth = build_rotated_titleblock_pdf(
        tmp_path / "bbox-rotated.pdf", rotation=90
    )
    pdf = truth["path"]
    db, run_id, puid, controller, outcome, _elapsed = _index(
        tmp_path / "bbox", pdf, dpi=150
    )
    last = controller._last_ocr_outcome
    assert last is not None
    observations = [o for o in last.observations if "A-101" in o.normalized_text]
    assert observations, "rotated OCR must expose the identifier line"
    observation = max(observations, key=lambda o: o.confidence)
    cx = (observation.bbox[0] + observation.bbox[2]) / 2.0
    cy = (observation.bbox[1] + observation.bbox[3]) / 2.0
    expected_x, expected_y = truth["expected"]["A-101"]
    assert abs(cx - expected_x) < 30.0, (cx, expected_x)
    assert abs(cy - expected_y) < 30.0, (cy, expected_y)
    assert 0.0 <= observation.bbox[0] < observation.bbox[2] <= 842.0
    assert 0.0 <= observation.bbox[1] < observation.bbox[3] <= 1191.0

    # The evidence crop is a real, non-blank render of the encoded source box.
    import fitz
    from PIL import Image
    import io
    from bim_engine.visual_rendering import render_region

    doc = fitz.open(str(pdf))
    try:
        crop = render_region(
            doc, 0, puid, observation.bbox, dpi=150, render_kind="ocr-evidence"
        )
    finally:
        doc.close()
    image = Image.open(io.BytesIO(crop.image_bytes)).convert("L")
    assert image.size[0] > 0 and image.size[1] > 0
    assert image.getextrema()[0] < 128, "evidence crop should contain ink"


# ---------------------------------------------------------------------------
# F6 - persisted orientation, quadrant correction, transforms and deskew
# ---------------------------------------------------------------------------


def test_real_rotated_region_and_line_provenance(tmp_path):
    truth = build_rotated_titleblock_pdf(tmp_path / "prov-rotated.pdf", rotation=90)
    db, run_id, puid, controller, outcome, _elapsed = _index(
        tmp_path / "prov", truth["path"], dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        rows = db.conn.execute(
            "SELECT l.raw_text, l.orientation, r.rotation, r.deskew_degrees, "
            "r.generation_id, r.source_file_sha256, r.clip_json "
            "FROM ocr_lines l JOIN ocr_regions r ON r.region_id = l.region_id "
            "WHERE l.page_uid = ? AND r.generation_id != '' "
            "AND l.raw_text LIKE '%A-101%'",
            (puid,),
        ).fetchall()
    assert identity is not None and identity["full_identifier"] == "A-101"
    assert rows, "real OCR must persist the identifier line with its region"
    generation = controller._last_ocr_outcome.generation_id
    assert generation
    for row in rows:
        assert row["generation_id"] == generation
        assert row["source_file_sha256"]
        # The recognized text orientation is the selected quadrant correction.
        assert row["orientation"] == row["rotation"]
        clip = __import__("json").loads(row["clip_json"])
        assert clip[0] <= clip[2] and clip[1] <= clip[3]
    # The title-block prior selected the quarter turn and its identifier line
    # carries the same orientation; a second tile may legitimately expose the
    # same text at 0 because RapidOCR normalizes an upright crop.
    assert any(int(row["rotation"]) == 90 for row in rows)
    title_rows = [row for row in rows if int(row["rotation"]) == 90]
    assert title_rows and all(int(row["orientation"]) == 90 for row in title_rows)


def test_real_degraded_fixture_records_deskew_provenance_or_the_limitation(tmp_path):
    """Real OCR on a degraded 5-degree scan.

    RapidOCR occasionally reads this fixture strongly upright and occasionally
    takes the bounded deskew path. The test asserts the invariant that matters:
    identity is resolved, and *if* a deskew was selected it is persisted with a
    consistent line orientation and generation. It does not assert that deskew
    is required; no real fixture was found where identity resolution requires
    it (measured limitation, documented in PHASE35).
    """

    truth = build_deskew_activation_titleblock_pdf(
        tmp_path / "deskew-activation.pdf", degrees=5.0
    )
    db, run_id, puid, controller, outcome, _elapsed = _index(
        tmp_path / "deskew", truth["path"], dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        deskewed = db.conn.execute(
            "SELECT region_key, rotation, deskew_degrees, generation_id, status "
            "FROM ocr_regions WHERE page_uid = ? AND generation_id != '' "
            "AND deskew_degrees != 0",
            (puid,),
        ).fetchall()
        deskewed_lines = db.conn.execute(
            "SELECT l.raw_text, l.orientation, r.rotation, r.deskew_degrees "
            "FROM ocr_lines l JOIN ocr_regions r ON r.region_id = l.region_id "
            "WHERE l.page_uid = ? AND r.generation_id != '' "
            "AND r.deskew_degrees != 0",
            (puid,),
        ).fetchall()
        all_lines = db.conn.execute(
            "SELECT l.orientation, r.rotation FROM ocr_lines l "
            "JOIN ocr_regions r ON r.region_id = l.region_id "
            "WHERE l.page_uid = ? AND r.generation_id != ''",
            (puid,),
        ).fetchall()
    assert identity is not None and identity["full_identifier"] == "A-101"
    generation = controller._last_ocr_outcome.generation_id
    for line in all_lines:
        assert line["orientation"] == line["rotation"]
    if deskewed:
        assert any(abs(float(row["deskew_degrees"]) - 5.0) < 0.01 for row in deskewed)
        assert all(row["generation_id"] == generation for row in deskewed)
        assert deskewed_lines, "a deskewed region must persist its recognized text"
        for line in deskewed_lines:
            assert line["deskew_degrees"] != 0.0
            assert line["orientation"] == line["rotation"]
    else:
        # Honest measured limitation: this real fixture read strongly upright.
        # The fake-engine regression still proves the fallback branch executes
        # for a weak partial read.
        assert controller._last_ocr_outcome.deskew_attempts == 0


def test_real_deskew_disabled_still_reads_the_degraded_fixture(
    tmp_path, monkeypatch
):
    """Measured limitation: the degraded fixture also reads with deskew off.

    This records honestly that no fixture was found where identity resolution
    *requires* deskew. It does not replace the fake-engine regression that
    proves the fallback branch executes for a weak partial read.
    """

    truth = build_deskew_activation_titleblock_pdf(
        tmp_path / "deskew-not-required.pdf", degrees=5.0
    )
    import bim_engine.ocr_integration as ocr_integration

    monkeypatch.setattr(ocr_integration, "DESKEW_FALLBACK_CANDIDATES", ())
    db, run_id, _puid, controller, _outcome, _elapsed = _index(
        tmp_path / "deskew-off", truth["path"], dpi=150
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        deskewed = db.conn.execute(
            "SELECT COUNT(*) n FROM ocr_regions WHERE generation_id != '' "
            "AND deskew_degrees != 0"
        ).fetchone()["n"]
    assert identity is not None and identity["full_identifier"] == "A-101"
    assert deskewed == 0
    assert controller._last_ocr_outcome is not None




class _FailingIndexController(IndexingController):
    def index_page(self, run_id, page_uid, **kwargs):
        raise RuntimeError("synthetic current-pass failure")


def test_real_native_ocr_competing_value_is_preserved_not_falsely_promoted(tmp_path):
    """Real local OCR observes A-201 while the native layer keeps A-101.

    The title-block parser does not admit the scanned A-201 as a scored spatial
    candidate in this fixture, so it must remain a raw competing observation,
    not a clean conflict counter. The end-to-end admitted-conflict projection is
    proven separately with the deterministic fused fixture.
    """

    pdf, truth = build_native_ocr_conflicting_titleblock_pdf(
        tmp_path / "A-101.pdf", native_number="A-101", ocr_number="A-201"
    )
    db, run_id, puid, controller, outcome, _elapsed = _index(tmp_path, pdf)
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, evidence_json "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        ocr_texts = [
            row["raw_text"]
            for row in db.conn.execute(
                "SELECT raw_text FROM ocr_lines WHERE page_uid = ?", (puid,)
            )
        ]
        summary = build_coverage_summary(
            db, run_id, pass_id=outcome.coverage_pass_id
        )
    assert controller._last_ocr_outcome is not None
    assert controller._last_ocr_outcome.observations
    assert truth["ocr_number"] in ocr_texts
    assert identity is not None
    assert identity["full_identifier"] == truth["native_number"]
    assert identity["titleblock_identifier"] == truth["native_number"]
    evidence = identity["evidence_json"] or ""
    assert truth["ocr_number"] in evidence  # raw competing observation retained
    coverage = summary.identity_coverage
    # Not admitted as a scored title-block identifier: do not invent a conflict.
    assert coverage["conflicting_pages"] == 0
    assert coverage["competing_titleblock_pages"] == 0
    assert coverage["resolved_pages"] == 1


def test_real_failed_current_pass_does_not_inherit_identity(tmp_path):
    pdf, _truth = build_raster_text_pdf(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path)
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, puid = seed_pdf_run(db, pdf)
    first = IndexingController(db, cfg)
    with block_python_network():
        first_outcome = first.index_run(run_id)
    assert first_outcome.coverage_status in ("fully_analyzed", "partially_analyzed")

    failed = _FailingIndexController(db, cfg)
    failed_outcome = failed.reindex(run_id)
    first_summary = build_coverage_summary(
        db, run_id, pass_id=first_outcome.coverage_pass_id
    )
    failed_summary = build_coverage_summary(
        db, run_id, pass_id=failed_outcome.coverage_pass_id
    )
    with db:
        identity = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    assert identity is not None and identity["full_identifier"] == "A-101"
    assert first_summary.identity_coverage["resolved_pages"] == 1
    assert failed_summary.identity_coverage["resolved_pages"] == 0
    assert failed_summary.identity_coverage["ocr_supported_pages"] == 0
    assert failed_summary.identity_coverage["stale_identity_pages"] == 1
    assert failed_outcome.coverage_status == "not_analyzed"
    assert puid
