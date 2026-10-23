"""Focused regression tests for the Stage 3 review findings.

Each test pins one previously identified failure mode: frozen-build gating,
qualification path safety, source verification, OCR/native authority, plan
bounds, cancellation, warm-cache behavior and evidence/normalization contracts.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.drawing_identity import build_identity
from bim_engine.indexing import IndexingController
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_feature import (
    OcrFeatureDisabled,
    ocr_feature_enabled,
    ocr_fusion_enabled,
    require_ocr_fusion,
)
from bim_engine.ocr_fusion import fuse_native_and_ocr
from bim_engine.ocr_integration import (
    OcrRuntime,
    _adaptive_contrast,
    _preprocess,
    integrate_page_ocr,
)
from bim_engine.ocr_engine import OcrImage
from bim_engine.ocr_policy import PageSignals, normalize_observation_text, plan_ocr
from bim_engine.ocr_qualification import _assert_safe_workdir, run_qualification
from bim_engine.ocr_store import OcrStore
from bim_engine.profiles import CollectionIdentityHints, get_profile
from bim_engine.references import extract_markers_and_references
from bim_engine.storage import Database
from bim_engine.textgroups import SpanRef, group_text_runs
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_native_titleblock,
    build_raster_only,
    seed_pdf_run,
)


def _obs(text, bbox, *, region_id="r1", region_key="r1", confidence=0.9, orientation=0):
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    return OcrObservation(
        observation_id=f"obs-{text}-{region_id}",
        source_file_sha256="a" * 64,
        page_uid="p" * 64,
        page_index=0,
        region_id=region_id,
        region_key=region_key,
        role="title_block",
        raw_text=text,
        normalized_text=" ".join(text.split()),
        polygon=polygon,
        bbox=tuple(float(v) for v in bbox),
        pixel_polygon=polygon,
        confidence=confidence,
        engine="fake",
        engine_version="1.0",
        model_id="fake",
        model_sha256="0" * 64,
        manifest_id="fake",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="render-1",
        line_index=0,
        orientation=orientation,
    )


def _span(text, x0, y0, x1, y1, *, block=1, line=0, size=10.0):
    return SpanRef(
        block_no=block,
        line_no=line,
        span_no=0,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        font="Arial",
        size=size,
        direction_x=1.0,
        direction_y=0.0,
    )


def _titleblock_spans(number="A-101"):
    return [
        _span("Drawing No.", 2040, 1200, 2160, 1212, size=8, line=0),
        _span(number, 2040, 1214, 2100, 1226, size=11, line=1),
    ]


def _config(tmp_path, *, fusion=True):
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=fusion,
        ocr_max_image_pixels=4_000_000,
    )
    cfg.ensure_dirs()
    return cfg


# ---------------------------------------------------------------------------
# 1. Frozen-build gating
# ---------------------------------------------------------------------------


def test_frozen_build_env_alone_cannot_enable_ocr(monkeypatch):
    from bim_engine import ocr_feature

    monkeypatch.setattr(ocr_feature, "is_frozen_build", lambda: True)
    monkeypatch.setattr(ocr_feature, "qualification_build_authorized", lambda: False)
    env = {"BIM_OCR_EXPERIMENTAL": "1", "BIM_OCR_FUSION": "1"}
    assert ocr_feature_enabled(environ=env) is False
    assert ocr_fusion_enabled(environ=env) is False
    with pytest.raises(OcrFeatureDisabled):
        require_ocr_fusion(environ=env)


def test_frozen_qualification_marker_allows_explicit_flags(monkeypatch):
    from bim_engine import ocr_feature

    monkeypatch.setattr(ocr_feature, "is_frozen_build", lambda: True)
    monkeypatch.setattr(ocr_feature, "qualification_build_authorized", lambda: True)
    env = {"BIM_OCR_EXPERIMENTAL": "1", "BIM_OCR_FUSION": "1"}
    assert ocr_feature_enabled(environ=env) is True
    assert ocr_fusion_enabled(environ=env) is True


def test_bridge_strips_ocr_env_when_frozen(monkeypatch):
    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_ocr_remediation", bridge_path)
    bridge = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(bridge)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("BIM_OCR_EXPERIMENTAL", "1")
    monkeypatch.setenv("BIM_OCR_FUSION", "1")
    removed = bridge.strip_experimental_ocr_env()
    assert set(removed) == {"BIM_OCR_EXPERIMENTAL", "BIM_OCR_FUSION"}
    assert "BIM_OCR_EXPERIMENTAL" not in os.environ
    assert "BIM_OCR_FUSION" not in os.environ


# ---------------------------------------------------------------------------
# 2. Qualification path safety
# ---------------------------------------------------------------------------


def test_qualification_refuses_production_workdir_before_creation(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    target = tmp_path / "Teikningayfirferd" / "qual"
    assert not target.exists()
    with pytest.raises(RuntimeError):
        run_qualification(workdir=target)
    assert not target.exists(), "the guard must run before mkdir"


def test_qualification_refuses_traversal_path(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    target = tmp_path / "safe" / ".." / "Teikningayfirferd"
    with pytest.raises(RuntimeError):
        _assert_safe_workdir(target)


def test_qualification_refuses_symlinked_workdir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    forbidden = tmp_path / "Teikningayfirferd"
    forbidden.mkdir()
    link = tmp_path / "link-to-production"
    try:
        os.symlink(forbidden, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not available")
    with pytest.raises(RuntimeError):
        _assert_safe_workdir(link)


# ---------------------------------------------------------------------------
# 3. Source verification
# ---------------------------------------------------------------------------


def test_changed_source_fails_ocr_closed_before_inference(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        pdf.write_bytes(pdf.read_bytes() + b"\n%changed-after-discovery")
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        outcome = controller.index_run(run_id)

        assert engine.calls == []
        assert db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_lines WHERE page_uid = ?", (_puid,)
        ).fetchone()["n"] == 0
        assert outcome.coverage_status != "fully_analyzed"
        last = controller._last_ocr_outcome
        assert last is not None
        assert any(
            "changed since discovery" in error or "not verified" in error
            for error in last.errors
        )
        assert any(
            "changed since discovery" in reason or "not verified" in reason
            for reason in outcome.analysis_coverage["limitations"]
        )


# ---------------------------------------------------------------------------
# 4. Fusion / authority
# ---------------------------------------------------------------------------


def test_complete_line_is_kept_when_it_arrives_first():
    complete = _obs(
        "PRJ-2026-STR-DWG-1042",
        (100, 200, 450, 220),
        region_id="aaa",
        region_key="aaa",
    )
    fragment = _obs(
        "PRJ-2026-STR-DW",
        (100, 200, 300, 220),
        region_id="zzz",
        region_key="zzz",
    )
    result = fuse_native_and_ocr(
        [], [complete, fragment], page_width=2384, page_height=1684
    )
    assert [run.text for run in result.runs] == ["PRJ-2026-STR-DWG-1042"]
    assert result.duplicates[0]["kept_observation_id"] == complete.observation_id


def test_ocr_line_with_additional_identifier_is_not_suppressed():
    native = [_span("A-101", 500, 600, 560, 612)]
    ocr = [_obs("Sjá A-101 S-202", (500, 600, 700, 612), region_id="body")]
    result = fuse_native_and_ocr(
        native, ocr, page_width=2384, page_height=1684
    )
    assert any(run.text == "Sjá A-101 S-202" for run in result.runs)
    identity = build_identity(
        "p" * 64, "A-101.pdf", result.runs, get_profile("default"), 2384, 1684
    )
    references, _markers = extract_markers_and_references(
        result.runs, get_profile("default"), identity, 2384, 1684
    )
    assert any(ref.normalized_identifier == "S-202" for ref in references)


def test_native_conflict_wins_over_ocr_and_ocr_only_confidence_is_capped():
    native = _titleblock_spans("A-101")
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212), region_id="ocr-label"),
        _obs("A-1O1", (2040, 1214, 2100, 1226), region_id="ocr-value"),
    ]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    identity = build_identity(
        "p" * 64, "A-101.pdf", result.runs, get_profile("default"), 2384, 1684
    )
    assert identity.full_identifier == "A-101"

    ocr_only = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212), region_id="ocr-label"),
        _obs("S-201", (2040, 1214, 2100, 1226), region_id="ocr-value"),
    ]
    only_result = fuse_native_and_ocr(
        [], ocr_only, page_width=2384, page_height=1684
    )
    only_identity = build_identity(
        "p" * 64,
        "scan.pdf",
        only_result.runs,
        get_profile("default"),
        2384,
        1684,
    )
    assert only_identity.full_identifier == "S-201"
    assert only_identity.confidence < 0.85
    assert only_identity.evidence["ocr_only_titleblock_identity"] is True


def test_titleblock_field_and_identity_share_the_same_spatial_winner():
    spans = [
        _span("S-201", 2040, 1214, 2100, 1226, size=11, line=0),
        _span("C", 2040, 1254, 2060, 1266, size=11, line=1),
        _span("1:50", 2040, 1294, 2075, 1306, size=11, line=2),
    ]
    identity = build_identity(
        "p" * 64,
        "S-201.pdf",
        group_text_runs(spans, get_profile("default")),
        get_profile("default"),
        2384,
        1684,
        collection_hints=CollectionIdentityHints(
            known_identifiers=frozenset({"S-201"}),
            prefixes={"S": 1},
            file_count=1,
        ),
    )
    spatial = identity.titleblock.fields.get("drawing_number")
    assert spatial is not None
    assert identity.titleblock_identifier == spatial.value


# ---------------------------------------------------------------------------
# 5. Bounds / coverage / cancellation
# ---------------------------------------------------------------------------


def test_huge_page_tile_plan_is_bounded():
    page = PageSignals(
        page_uid="huge",
        page_width_pt=1_000_000.0,
        page_height_pt=1_000_000.0,
        native_char_count=0,
        native_span_count=0,
        image_block_count=1,
        image_coverage_ratio=1.0,
    )
    plan = plan_ocr(page, max_tiles=8)
    assert plan.mode.value == "tiled"
    assert len(plan.tiles) <= 8
    assert plan.truncated is True
    assert plan.tiles_requested > 8


def test_truncated_tile_plan_cannot_report_fully_analyzed(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    cfg.ocr_max_tiles = 1
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        outcome = controller.index_run(run_id)
        assert controller._last_ocr_outcome.truncated is True
        assert outcome.coverage_status != "fully_analyzed"
        assert controller._last_ocr_outcome.completeness.page_status != "fully_analyzed"


def test_in_page_cancel_leaves_page_pending_for_resume(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=engine
        )
        calls = {"n": 0}

        def cancel_check():
            calls["n"] += 1
            # First call is the page boundary; cancel before the second region.
            return calls["n"] > 2

        outcome = controller.index_run(run_id, cancel_check=cancel_check)
        state = db.conn.execute(
            "SELECT status, error FROM index_states WHERE run_id = ? AND page_uid = ?",
            (run_id, puid),
        ).fetchone()
        assert outcome.complete is False
        assert state["status"] == "pending"
        assert controller._last_ocr_outcome.cancelled is True


# ---------------------------------------------------------------------------
# 6. Performance / serialization / normalization contracts
# ---------------------------------------------------------------------------


def test_warm_cache_reuses_result_without_rendering(tmp_path, monkeypatch):
    import bim_engine.ocr_integration as integration

    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf)
        first = FakeOcrEngine(number="A-101", fill_body=True)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=first
        )
        controller.index_run(run_id)

        counts = {"render": 0}
        real_render = integration.render_region

        def counted(*args, **kwargs):
            counts["render"] += 1
            return real_render(*args, **kwargs)

        monkeypatch.setattr(integration, "render_region", counted)
        second = FakeOcrEngine(number="A-101", fill_body=True)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=second
        )
        outcome = controller.reindex(run_id)
        assert not second.calls
        assert counts["render"] == 0
        assert outcome.coverage_status == "fully_analyzed"
        assert controller._last_ocr_outcome.cache_hits > 0


def test_adaptive_contrast_returns_grayscale_without_rgb_roundtrip():
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    import numpy as np

    pixels = np.full((8, 8, 3), 128, dtype=np.uint8)
    gray = _adaptive_contrast(pixels)
    assert gray.ndim == 2
    image = OcrImage(pixels=pixels, clip=(0.0, 0.0, 10.0, 10.0))
    processed = _preprocess(image, "adaptive_contrast")
    assert processed.channel_order == "gray"
    assert processed.pixels.ndim == 2


def test_geometry_is_decoded_once_per_index_page(tmp_path, monkeypatch):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path, fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf)
        calls = {"n": 0}
        real = db.get_page_geometry

        def counted(page_uid):
            calls["n"] += 1
            return real(page_uid)

        monkeypatch.setattr(db, "get_page_geometry", counted)
        IndexingController(db, cfg).index_page(run_id, puid)
        assert calls["n"] == 1


def test_identity_evidence_has_one_hypothesis_array():
    identity = build_identity(
        "p" * 64,
        "A-101.pdf",
        group_text_runs(_titleblock_spans("A-101"), get_profile("default")),
        get_profile("default"),
        2384,
        1684,
    )
    assert "identifier_hypotheses" in identity.evidence
    assert "spatial_candidates" not in identity.evidence
    assert "rejected_candidates" not in identity.evidence


def test_ocr_engine_and_policy_share_normalization():
    from bim_engine.ocr_engine import _normalize_text

    samples = [" A-101 ", "Sjá\u00a0S-202", "PRJ-2026-STR-DWG-1042", "  x  y  "]
    for text in samples:
        assert _normalize_text(text) == normalize_observation_text(text)


def test_qualification_refuses_junction_workdir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    forbidden = tmp_path / "Teikningayfirferd"
    forbidden.mkdir()
    link = tmp_path / "junction-to-production"
    try:
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(forbidden)],
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("junction creation is not available")
    try:
        with pytest.raises(RuntimeError):
            _assert_safe_workdir(link)
    finally:
        try:
            link.rmdir()
        except OSError:
            pass


def test_bridge_payload_includes_separate_coverage(monkeypatch):
    import types

    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_coverage_remediation", bridge_path)
    bridge = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(bridge)

    class FakeOutcome:
        status = "completed"
        indexed = 1
        references = 2
        analysis_coverage = {"status": "fully_analyzed", "task_complete": True}
        coverage_status = "fully_analyzed"

    class FakeController:
        def __init__(self, db, cfg):
            pass

        def index_run(self, run_id, limit=None, do_reconcile=True):
            return FakeOutcome()

        def detect(self, run_id):
            return FakeOutcome()

    import bim_engine.indexing
    import bim_engine.detection

    monkeypatch.setattr(bim_engine.indexing, "IndexingController", FakeController)
    monkeypatch.setattr(bim_engine.detection, "DetectionController", FakeController)
    payload = bridge._run_index(
        object(), object(), "run-1", types.SimpleNamespace(limit=None)
    )
    assert payload["analysis_coverage"]["status"] == "fully_analyzed"
    assert payload["coverage_status"] == "fully_analyzed"
    detect_payload = bridge._run_detect(None, None, "run-1", types.SimpleNamespace())
    assert detect_payload["analysis_coverage"]["status"] == "fully_analyzed"
    assert detect_payload["coverage_status"] == "fully_analyzed"

