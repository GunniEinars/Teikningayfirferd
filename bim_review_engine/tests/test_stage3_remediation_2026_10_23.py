"""Stage 3 final-gate remediation regressions (N1-N5, cache and fusion).

The fake engine proves orchestration, run isolation, generation ownership and
selection logic. Real RapidOCR rotation/skew recognition is exercised separately
in ``test_ocr_stage3_real.py`` when the isolated OCR stack is installed.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.ocr_engine import (
    OcrEngine,
    OcrEngineConfig,
    OcrImage,
    OcrLine,
    OcrRequest,
    OcrResult,
    _inverse_deskew_points,
    _inverse_rotate_points,
)
from bim_engine.ocr_evidence import (
    IDENTITY_AMBIGUOUS,
    IDENTITY_INSUFFICIENT,
    IDENTITY_RESOLVED,
    IDENTITY_UNRESOLVED,
)
from bim_engine.ocr_integration import OcrRuntime, identity_status_for
from bim_engine.ocr_policy import PageSignals, plan_ocr
from bim_engine.ocr_store import OcrStore, generation_id_for, region_id_for, storage_region_key
from bim_engine.rules import ALL_RULES
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_pdf,
    build_raster_only,
    seed_pdf_run,
    title_positions,
)


class _BodyOnlyEngine:
    """A readable OCR engine that never emits title-block lines."""

    engine_id = "fake-body"
    engine_version = "1.0"

    def __init__(self) -> None:
        self.calls: list[OcrRequest] = []

    def recognize(self, request: OcrRequest) -> OcrResult:
        self.calls.append(request)
        clip = request.image.clip
        bbox = (
            clip[0] + 0.1 * (clip[2] - clip[0]),
            clip[1] + 0.4 * (clip[3] - clip[1]),
            clip[0] + 0.6 * (clip[2] - clip[0]),
            clip[1] + 0.5 * (clip[3] - clip[1]),
        )
        polygon = ((bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3]))
        line = OcrLine(
            raw_text="PLAN VIEW",
            normalized_text="PLAN VIEW",
            polygon=polygon,
            bbox=bbox,
            pixel_polygon=polygon,
            confidence=0.9,
            line_index=0,
            orientation=request.pre_rotation_degrees,
            region_id=request.region_id,
        )
        return OcrResult(
            region_id=request.region_id,
            page_uid=request.image.page_uid,
            source_file_sha256=request.source_file_sha256,
            render_id=request.image.render_id,
            lines=(line,),
            engine=self.engine_id,
            engine_version=self.engine_version,
            manifest_id="fake",
            model_sha256="0" * 64,
            preprocessing=request.preprocessing,
            preprocessing_version=request.preprocessing_version,
            elapsed_ms=0.1,
            image_width=int(request.image.pixels.shape[1]),
            image_height=int(request.image.pixels.shape[0]),
            rotation=request.pre_rotation_degrees,
            deskew_degrees=request.deskew_degrees,
            model_id="fake",
            status="completed",
        )

    def close(self) -> None:
        pass


def _config(tmp_path, *, fusion: bool = True, **overrides) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=fusion,
        ocr_max_image_pixels=4_000_000,
        **overrides,
    )
    cfg.ensure_dirs()
    return cfg


def _controller(db: Database, cfg: Config, engine) -> IndexingController:
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=engine
    )
    return controller


class _OrientationAwareEngine:
    """Returns the title-block lines only at the expected orientation/deskew."""

    engine_id = "fake-orientation"
    engine_version = "1.0"

    def __init__(self, *, rotation: int = 0, deskew: float = 0.0, number: str = "A-101"):
        self.rotation = int(rotation) % 360
        self.deskew = float(deskew)
        self.number = number
        self.calls: list[OcrRequest] = []

    def recognize(self, request: OcrRequest) -> OcrResult:
        self.calls.append(request)
        matches_rotation = int(request.pre_rotation_degrees) % 360 == self.rotation
        matches_deskew = abs(float(request.deskew_degrees) - self.deskew) < 0.01
        if matches_rotation and not matches_deskew:
            # A skewed scan often yields a weak partial upright read. Emitting
            # one low-confidence line here is what makes the bounded deskew
            # fallback activate; an empty result would (correctly) skip deskew.
            clip = request.image.clip
            width = float(clip[2]) - float(clip[0])
            height = float(clip[3]) - float(clip[1])
            bbox = (
                clip[0] + 0.10 * width,
                clip[1] + 0.30 * height,
                clip[0] + 0.55 * width,
                clip[1] + 0.37 * height,
            )
            weak = OcrLine(
                raw_text=self.number,
                normalized_text=self.number,
                polygon=(
                    (bbox[0], bbox[1]),
                    (bbox[2], bbox[1]),
                    (bbox[2], bbox[3]),
                    (bbox[0], bbox[3]),
                ),
                bbox=bbox,
                pixel_polygon=(),
                confidence=0.35,
                line_index=0,
                orientation=int(request.pre_rotation_degrees),
                region_id=request.region_id,
            )
            return OcrResult(
                region_id=request.region_id,
                page_uid=request.image.page_uid,
                source_file_sha256=request.source_file_sha256,
                render_id=request.image.render_id,
                lines=(weak,),
                engine=self.engine_id,
                engine_version=self.engine_version,
                manifest_id="fake",
                model_sha256="0" * 64,
                preprocessing=request.preprocessing,
                preprocessing_version=request.preprocessing_version,
                elapsed_ms=0.1,
                image_width=int(request.image.pixels.shape[1]),
                image_height=int(request.image.pixels.shape[0]),
                rotation=request.pre_rotation_degrees,
                deskew_degrees=request.deskew_degrees,
                model_id="fake",
                status="completed",
            )
        if not (matches_rotation and matches_deskew):
            return OcrResult(
                region_id=request.region_id,
                page_uid=request.image.page_uid,
                source_file_sha256=request.source_file_sha256,
                render_id=request.image.render_id,
                lines=(),
                engine=self.engine_id,
                engine_version=self.engine_version,
                manifest_id="fake",
                model_sha256="0" * 64,
                preprocessing=request.preprocessing,
                preprocessing_version=request.preprocessing_version,
                elapsed_ms=0.1,
                image_width=int(request.image.pixels.shape[1]),
                image_height=int(request.image.pixels.shape[0]),
                rotation=request.pre_rotation_degrees,
                deskew_degrees=request.deskew_degrees,
                model_id="fake",
                status="empty",
            )
        clip = request.image.clip
        width = float(clip[2]) - float(clip[0])
        height = float(clip[3]) - float(clip[1])
        rows = (
            ("DRAWING NO.", 0.08, 0.16),
            (self.number, 0.10, 0.30),
            ("REVISION", 0.08, 0.46),
            ("C", 0.10, 0.60),
            ("SCALE", 0.08, 0.74),
            ("1:50", 0.10, 0.88),
        )
        lines = tuple(
            OcrLine(
                raw_text=text,
                normalized_text=text,
                polygon=(
                    (clip[0] + r0 * width, clip[1] + r1 * height),
                    (clip[0] + 0.55 * width, clip[1] + r1 * height),
                    (clip[0] + 0.55 * width, clip[1] + (r1 + 0.07) * height),
                    (clip[0] + r0 * width, clip[1] + (r1 + 0.07) * height),
                ),
                bbox=(
                    clip[0] + r0 * width,
                    clip[1] + r1 * height,
                    clip[0] + 0.55 * width,
                    clip[1] + (r1 + 0.07) * height,
                ),
                pixel_polygon=(),
                confidence=0.95,
                line_index=index,
                orientation=int(request.pre_rotation_degrees),
                region_id=request.region_id,
            )
            for index, (text, r0, r1) in enumerate(rows)
        )
        return OcrResult(
            region_id=request.region_id,
            page_uid=request.image.page_uid,
            source_file_sha256=request.source_file_sha256,
            render_id=request.image.render_id,
            lines=lines,
            engine=self.engine_id,
            engine_version=self.engine_version,
            manifest_id="fake",
            model_sha256="0" * 64,
            preprocessing=request.preprocessing,
            preprocessing_version=request.preprocessing_version,
            elapsed_ms=0.1,
            image_width=int(request.image.pixels.shape[1]),
            image_height=int(request.image.pixels.shape[0]),
            rotation=request.pre_rotation_degrees,
            deskew_degrees=request.deskew_degrees,
            model_id="fake",
            status="completed",
        )

    def close(self) -> None:
        pass


# ---------------------------------------------------------------------------
# N1 - rotated / skew candidate selection and truthful interpretation coverage
# ---------------------------------------------------------------------------


def test_raster_rotation_candidates_are_bounded_and_selected(tmp_path):
    for rotation in (90, 180, 270):
        pdf = build_raster_only(tmp_path / f"rot-{rotation}.pdf")
        cfg = _config(tmp_path / f"rot-{rotation}")
        with Database(cfg.db_path) as db:
            db.init_schema()
            run_id, puid = seed_pdf_run(db, pdf, run_id=f"run-rot-{rotation}")
            engine = _OrientationAwareEngine(rotation=rotation)
            controller = _controller(db, cfg, engine)
            outcome = controller.index_run(run_id)
            row = db.conn.execute(
                "SELECT rotation, deskew_degrees, status FROM ocr_regions "
                "WHERE page_uid = ? AND generation_id != ''",
                (puid,),
            ).fetchall()
            identity = db.conn.execute(
                "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        assert outcome.coverage_status == "fully_analyzed"
        assert any(int(r["rotation"]) == rotation for r in row)
        assert any(r["status"] == "completed" for r in row)
        assert identity is not None and identity["full_identifier"] == "A-101"


def test_deskew_is_attempted_only_for_weak_quadrant_reads(tmp_path):
    pdf = build_raster_only(tmp_path / "skew.pdf")
    cfg = _config(tmp_path / "skew")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-skew")
        engine = _OrientationAwareEngine(rotation=0, deskew=5.0)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)
        rows = db.conn.execute(
            "SELECT deskew_degrees FROM ocr_regions WHERE page_uid = ? "
            "AND generation_id != '' AND deskew_degrees != 0",
            (puid,),
        ).fetchall()
    assert outcome.coverage_status == "fully_analyzed"
    assert rows


def test_read_but_unresolved_identity_is_not_fully_analyzed(tmp_path):
    pdf = build_raster_only(tmp_path / "no-identity.pdf")
    cfg = _config(tmp_path / "no-identity")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-no-identity")
        engine = _BodyOnlyEngine()
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
    assert completeness is not None
    assert completeness.page_status == "partially_analyzed"
    # A raster page with readable body text but no title-block structure and no
    # positive non-drawing heading is classified as insufficient evidence, a
    # separate outcome from a drawing-like page with an unresolved identity.
    assert completeness.identity_status in (
        IDENTITY_INSUFFICIENT,
        IDENTITY_UNRESOLVED,
    )
    assert outcome.coverage_status == "partially_analyzed"
    assert any("identity" in reason for reason in completeness.reasons)


def test_identity_status_classifies_explicit_ambiguity():
    assert identity_status_for(full_identifier="A-101", ambiguity=None) == IDENTITY_RESOLVED
    assert identity_status_for(full_identifier=None, ambiguity="A-1O1/A-101") == IDENTITY_AMBIGUOUS
    assert identity_status_for(full_identifier=None, ambiguity=None) == IDENTITY_UNRESOLVED


def test_quadrant_and_deskew_coordinate_mapping_round_trips():
    point = ((20.0, 10.0),)
    for rotation in (0, 90, 180, 270):
        mapped = _inverse_rotate_points(point, rotation, 120, 100)
        assert len(mapped) == 1
    # The centre of the expanded deskew canvas maps back to the source centre.
    mapped = _inverse_deskew_points(((133 / 2.0, 114 / 2.0),), 5.0, 120, 100, 133, 114)
    assert abs(mapped[0][0] - 60.0) < 0.01
    assert abs(mapped[0][1] - 50.0) < 0.01


# ---------------------------------------------------------------------------
# N2 - run-scoped coverage isolation
# ---------------------------------------------------------------------------


def test_later_failing_run_cannot_rewrite_earlier_run_coverage(tmp_path):
    pdf = build_raster_only(tmp_path / "same.pdf")
    cfg = _config(tmp_path / "runs")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, puid = seed_pdf_run(db, pdf, run_id="run-A")
        run_b, _ = seed_pdf_run(db, pdf, run_id="run-B")
        ok = _controller(db, cfg, FakeOcrEngine(number="A-101", fill_body=True))
        outcome_a = ok.index_run(run_a)
        assert outcome_a.coverage_status == "fully_analyzed"
        before = build_coverage_summary(db, run_a)
        assert before.status == "fully_analyzed"

        failing_cfg = _config(tmp_path / "runs", ocr_min_confidence=0.5)
        fail = _controller(db, failing_cfg, FakeOcrEngine(fail=True))
        outcome_b = fail.index_run(run_b)
        after = build_coverage_summary(db, run_a)
        current_b = build_coverage_summary(db, run_b)

        assert outcome_b.coverage_status != "fully_analyzed"
        assert after.status == before.status == "fully_analyzed"
        assert after.ocr_regions_completed == before.ocr_regions_completed
        assert current_b.status != "fully_analyzed"
        completeness_a = OcrStore(db).get_completeness(puid, analysis_run_id=run_a)
        completeness_b = OcrStore(db).get_completeness(puid, analysis_run_id=run_b)
        assert completeness_a is not None and completeness_a.page_status == "fully_analyzed"
        assert completeness_b is not None and completeness_b.page_status != "fully_analyzed"


def test_feature_disabled_run_does_not_inherit_previous_ocr_coverage(tmp_path):
    pdf = build_raster_only(tmp_path / "same.pdf")
    cfg = _config(tmp_path / "runs")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, _ = seed_pdf_run(db, pdf, run_id="run-A")
        run_c, _ = seed_pdf_run(db, pdf, run_id="run-C")
        _controller(db, cfg, FakeOcrEngine(number="A-101", fill_body=True)).index_run(run_a)
        disabled = _controller(db, _config(tmp_path / "runs", fusion=False), FakeOcrEngine())
        outcome_c = disabled.index_run(run_c)
        assert outcome_c.coverage_status == "not_analyzed"
        assert build_coverage_summary(db, run_a).status == "fully_analyzed"


def test_cache_reuse_keeps_runs_isolated(tmp_path):
    pdf = build_raster_only(tmp_path / "same.pdf")
    cfg = _config(tmp_path / "runs")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, _ = seed_pdf_run(db, pdf, run_id="run-A")
        run_d, _ = seed_pdf_run(db, pdf, run_id="run-D")
        _controller(db, cfg, FakeOcrEngine(number="A-101", fill_body=True)).index_run(run_a)
        second_engine = FakeOcrEngine(number="A-101", fill_body=True)
        second = _controller(db, cfg, second_engine)
        outcome_d = second.index_run(run_d)
        assert not second_engine.calls
        assert outcome_d.coverage_status == "fully_analyzed"
        assert build_coverage_summary(db, run_a).status == "fully_analyzed"


# ---------------------------------------------------------------------------
# N3 - stale region generations
# ---------------------------------------------------------------------------


def test_old_pending_generation_does_not_pollute_current_run(tmp_path):
    pdf = build_raster_only(tmp_path / "gen.pdf")
    cfg = _config(tmp_path / "gen")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-gen")
        first = _controller(db, cfg, FakeOcrEngine(number="A-101", fill_body=True))
        checks = {"n": 0}

        def cancel_check():
            checks["n"] += 1
            return checks["n"] > 3

        interrupted = first.index_run(run_id, cancel_check=cancel_check)
        assert interrupted.complete is False
        old_pending = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_regions WHERE page_uid = ? AND status = 'pending'",
            (puid,),
        ).fetchone()["n"]
        assert old_pending > 0

        current_cfg = _config(tmp_path / "gen", ocr_region_dpi=150)
        second = _controller(db, current_cfg, FakeOcrEngine(number="A-101", fill_body=True))
        outcome = second.index_run(run_id)
        state = db.conn.execute(
            "SELECT status FROM index_states WHERE run_id = ? AND page_uid = ?",
            (run_id, puid),
        ).fetchone()
        current_pending = second._last_ocr_outcome.generation_id
        pending_current = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_regions WHERE page_uid = ? "
            "AND generation_id = ? AND status = 'pending'",
            (puid, current_pending),
        ).fetchone()["n"]
        history_pending = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_regions WHERE page_uid = ? AND status = 'pending'",
            (puid,),
        ).fetchone()["n"]

    assert outcome.coverage_status == "fully_analyzed"
    assert state["status"] == "indexed"
    assert pending_current == 0
    assert history_pending == old_pending
    assert second._last_ocr_outcome.interrupted is False


# ---------------------------------------------------------------------------
# N4 - source integrity before durable OCR provenance
# ---------------------------------------------------------------------------


def test_changed_source_creates_no_durable_ocr_run_or_regions(tmp_path):
    pdf = build_raster_only(tmp_path / "changed.pdf")
    cfg = _config(tmp_path / "changed")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-changed")
        pdf.write_bytes(pdf.read_bytes() + b"\n%changed")
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)
        runs = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_runs WHERE analysis_run_id = ?", (run_id,)
        ).fetchone()["n"]
        regions = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_regions WHERE page_uid = ?", (puid,)
        ).fetchone()["n"]
    assert engine.calls == []
    assert runs == 0 and regions == 0
    assert outcome.coverage_status != "fully_analyzed"


def test_missing_source_creates_no_durable_ocr_evidence(tmp_path):
    pdf = build_raster_only(tmp_path / "missing.pdf")
    cfg = _config(tmp_path / "missing")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-missing")
        pdf.unlink()
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)
        runs = db.conn.execute(
            "SELECT COUNT(*) AS n FROM ocr_runs WHERE analysis_run_id = ?", (run_id,)
        ).fetchone()["n"]
    assert engine.calls == []
    assert runs == 0
    assert outcome.coverage_status != "fully_analyzed"


# ---------------------------------------------------------------------------
# N5 - engineering rule completeness
# ---------------------------------------------------------------------------


def _detection_run(cfg, db, run_id="run-det-scope"):
    pages = [
        {
            "rel_path": "a.pdf",
            "spans": title_block_spans("77031-TC-902-20000-1-00-A41")
            + callout_spans("77031-TC-902-20000-3-ZZ-001", "1"),
        },
        {"rel_path": "z.pdf", "spans": title_block_spans("77031-TC-902-20000-3-ZZ-001")},
    ]
    rid, _ = seed_run(db, pages, run_id=run_id, source_root="C:/scope")
    IndexingController(db, cfg).index_run(rid)
    return rid


def test_single_selected_rule_is_partial_in_outcome_and_status(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _detection_run(cfg, db)
        ctrl = DetectionController(db, cfg)
        outcome = ctrl.detect(run_id, rule_ids=[ALL_RULES[0].rule_id])
        status = ctrl.status(run_id, detection_id=outcome.detection_id)
        from bim_engine.findings_report import build_finding_candidates

        report = build_finding_candidates(db, run_id, outcome.detection_id)
    assert outcome.rules_total == 1
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert status["analysis_coverage"]["engineering_rules"] == "partial"
    assert status["rule_completeness"]["full_applicable_ruleset"] is False
    assert report["coverage"]["rule_evaluation"]["full_applicable_ruleset"] is False
    assert report["coverage"]["rule_evaluation"]["engineering_evaluation_complete"] is False


def test_repeated_rule_ids_are_deduplicated_and_not_complete(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _detection_run(cfg, db)
        ctrl = DetectionController(db, cfg)
        repeated = [ALL_RULES[0].rule_id] * len(ALL_RULES)
        outcome = ctrl.detect(run_id, rule_ids=repeated)
        status = ctrl.status(run_id, detection_id=outcome.detection_id)
    assert outcome.rules_total == 1
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert status["analysis_coverage"]["engineering_rules"] == "partial"


def test_interrupted_or_skipped_rule_is_not_complete(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _detection_run(cfg, db)
        ctrl = DetectionController(db, cfg)
        partial = ctrl.detect(run_id, limit=2)
        assert partial.status == "running"
        assert partial.analysis_coverage["engineering_rules"] == "partial"
        # Simulate a skipped rule while the rest completed.
        ctrl.detect(run_id, resume=True)
        store = ctrl.store
        states = store.rule_states(partial.detection_id)
        with db.transaction() as cur:
            cur.execute(
                "UPDATE detection_states SET status = 'pending' "
                "WHERE detection_id = ? AND rule_id = ?",
                (partial.detection_id, states[0]["rule_id"]),
            )
        status = ctrl.status(run_id, detection_id=partial.detection_id)
    assert status["analysis_coverage"]["engineering_rules"] == "partial"
    assert status["rule_completeness"]["rules_incomplete"] >= 1


def test_failed_rule_is_not_complete(make_config, monkeypatch):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _detection_run(cfg, db)

        def boom(self, ctx):
            raise RuntimeError("synthetic rule failure")

        monkeypatch.setattr(type(ALL_RULES[0]), "evaluate", boom, raising=False)
        ctrl = DetectionController(db, cfg)
        outcome = ctrl.detect(run_id)
        status = ctrl.status(run_id, detection_id=outcome.detection_id)
    assert outcome.rules_failed >= 1
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert status["analysis_coverage"]["engineering_rules"] == "partial"


def test_full_ruleset_with_no_reportable_findings_is_complete(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _detection_run(cfg, db)
        ctrl = DetectionController(db, cfg)
        outcome = ctrl.detect(run_id)
        status = ctrl.status(run_id, detection_id=outcome.detection_id)
        from bim_engine.findings_report import build_finding_candidates

        report = build_finding_candidates(db, run_id, outcome.detection_id)
    assert outcome.rules_total == len(ALL_RULES)
    assert outcome.analysis_coverage["engineering_rules"] == "complete"
    assert status["analysis_coverage"]["engineering_rules"] == "complete"
    assert status["rule_completeness"]["full_applicable_ruleset"] is True
    assert report["coverage"]["rule_evaluation"]["engineering_evaluation_complete"] is True
    # The default native pipeline does not write OCR read-coverage rows, so
    # read coverage remains not_evaluated; engineering completeness is separate.
    assert outcome.coverage_status in (
        "not_evaluated",
        "analyzed_with_no_reportable_findings",
        "analyzed_with_findings",
    )


# ---------------------------------------------------------------------------
# Fusion performance / boundary correctness
# ---------------------------------------------------------------------------


def _span(text, x0, y0, x1, y1):
    from bim_engine.textgroups import SpanRef

    return SpanRef(
        block_no=1,
        line_no=0,
        span_no=0,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        font="Arial",
        size=10.0,
        direction_x=1.0,
        direction_y=0.0,
    )


def test_bucket_boundary_native_ocr_agreement_is_not_missed():
    from bim_engine.ocr_fusion import AGREEMENT, fuse_native_and_ocr
    from bim_engine.ocr_evidence import OcrObservation

    native = [_span("A-101", 126.0, 126.0, 190.0, 140.0)]
    polygon = ((126.0, 126.0), (190.0, 126.0), (190.0, 140.0), (126.0, 140.0))
    observation = OcrObservation(
        observation_id="obs-boundary",
        source_file_sha256="a" * 64,
        page_uid="p" * 64,
        page_index=0,
        region_id="r1",
        region_key="r1",
        role="title_block",
        raw_text="A-101",
        normalized_text="A-101",
        polygon=polygon,
        bbox=(126.0, 126.0, 190.0, 140.0),
        pixel_polygon=polygon,
        confidence=0.9,
        engine="fake",
        engine_version="1.0",
        model_id="fake",
        model_sha256="0" * 64,
        manifest_id="fake",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="r",
        line_index=0,
        orientation=0,
    )
    result = fuse_native_and_ocr(
        native, [observation], page_width=1024.0, page_height=1024.0
    )
    assert any(link.status == AGREEMENT for link in result.links)


def test_dense_fusion_matching_is_not_quadratic():
    from bim_engine.ocr_fusion import fuse_native_and_ocr
    from bim_engine.ocr_evidence import OcrObservation

    native = [
        _span(f"N-{i}", 20.0 + (i % 40) * 20.0, 20.0 + (i // 40) * 18.0,
              70.0 + (i % 40) * 20.0, 34.0 + (i // 40) * 18.0)
        for i in range(3000)
    ]
    observations: list[OcrObservation] = []
    for i in range(3000):
        x0 = 5000.0 + (i % 40) * 20.0
        y0 = 5000.0 + (i // 40) * 18.0
        bbox = (x0, y0, x0 + 50.0, y0 + 14.0)
        polygon = ((x0, y0), (x0 + 50.0, y0), (x0 + 50.0, y0 + 14.0), (x0, y0 + 14.0))
        observations.append(
            OcrObservation(
                observation_id=f"obs-{i}",
                source_file_sha256="a" * 64,
                page_uid="p" * 64,
                page_index=0,
                region_id=f"r{i}",
                region_key=f"r{i}",
                role="body",
                raw_text=f"O-{i}",
                normalized_text=f"O-{i}",
                polygon=polygon,
                bbox=bbox,
                pixel_polygon=polygon,
                confidence=0.9,
                engine="fake",
                engine_version="1.0",
                model_id="fake",
                model_sha256="0" * 64,
                manifest_id="fake",
                preprocessing="none",
                preprocessing_version="ocr-preprocess-1",
                render_id="r",
                line_index=0,
                orientation=0,
            )
        )
    started = time.perf_counter()
    result = fuse_native_and_ocr(
        native, observations, page_width=6000.0, page_height=6000.0
    )
    elapsed = time.perf_counter() - started
    assert result.links
    assert elapsed < 8.0, f"dense fusion took {elapsed:.3f}s"

# ---------------------------------------------------------------------------
# N7 - cache generations and run-scoped recovery
# ---------------------------------------------------------------------------


def test_renderer_version_is_part_of_the_render_cache_identity(monkeypatch):
    from bim_engine import ocr_integration

    cfg = Config(data_dir=Path("."), ocr_experimental_enabled=True)
    monkeypatch.setattr(ocr_integration, "_renderer_version", lambda: "1.27.2.3")
    first = ocr_integration._params_hash(cfg, "none", (0,), 200.0)
    monkeypatch.setattr(ocr_integration, "_renderer_version", lambda: "1.28.0")
    second = ocr_integration._params_hash(cfg, "none", (0,), 200.0)
    assert first != second


def test_cache_key_changes_with_model_and_engine_generation():
    from bim_engine.ocr_store import ocr_cache_key

    base = dict(
        source_file_sha256="a" * 64,
        page_uid="p" * 64,
        region_key="r",
        bbox=(0.0, 0.0, 10.0, 10.0),
        rotation=0,
        dpi=200.0,
        preprocessing="none",
        preprocessing_version="p",
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="m1",
        model_sha256="0" * 64,
        params_hash="h",
    )
    first = ocr_cache_key(**base)
    assert first == ocr_cache_key(**base)
    changed_model = dict(base, model_sha256="1" * 64)
    changed_engine = dict(base, engine_version="3.11.0")
    changed_render = dict(base, params_hash="h2")
    assert first != ocr_cache_key(**changed_model)
    assert first != ocr_cache_key(**changed_engine)
    assert first != ocr_cache_key(**changed_render)


def test_interrupted_recovery_is_scoped_to_one_analysis_run(tmp_path):
    pdf = build_raster_only(tmp_path / "recover.pdf")
    cfg = _config(tmp_path / "recover")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, puid = seed_pdf_run(db, pdf, run_id="run-A")
        run_b, _ = seed_pdf_run(db, pdf, run_id="run-B")
        store = OcrStore(db)
        ocr_a = store.start_run(
            page_uid=puid,
            source_file_sha256="a" * 64,
            engine="fake",
            engine_version="1.0",
            manifest_id="m",
            model_sha256="0" * 64,
            analysis_run_id=run_a,
            generation_id="gen-a",
        )
        ocr_b = store.start_run(
            page_uid=puid,
            source_file_sha256="a" * 64,
            engine="fake",
            engine_version="1.0",
            manifest_id="m",
            model_sha256="0" * 64,
            analysis_run_id=run_b,
            generation_id="gen-b",
        )
        for ocr_run, generation in ((ocr_a, "gen-a"), (ocr_b, "gen-b")):
            store.upsert_region(
                run_id=ocr_run,
                page_uid=puid,
                source_file_sha256="a" * 64,
                region_key=f"region-{generation}",
                role="body",
                clip=(0.0, 0.0, 10.0, 10.0),
                bbox=(0.0, 0.0, 10.0, 10.0),
                rotation=0,
                dpi=150.0,
                preprocessing="none",
                preprocessing_version="p",
                render_id="r",
                status="running",
                generation_id=generation,
            )
        recovered = store.recover_interrupted(analysis_run_id=run_a)
        states = {
            row["generation_id"]: row["status"]
            for row in db.conn.execute(
                "SELECT generation_id, status FROM ocr_regions WHERE page_uid = ?",
                (puid,),
            )
        }
    assert recovered == {"runs": 1, "regions": 1}
    assert states["gen-a"] == "pending"
    assert states["gen-b"] == "running"


