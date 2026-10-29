"""Stage 3 correctness/performance closure regressions (2026-10-23).

Covers F1 (same-run pass coverage), F2 (non-drawing classification), F3 (blank
pre-check), F4/F8 (source-generation observation scope), F7 (identity
provenance) and F10 (narrow consistency cleanup). These tests use production
functions and persisted SQLite state; OCR engines are deterministic local fakes
so the tests run in the base environment.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from bim_engine.analysis_coverage import (
    APPLICABILITY_APPLICABLE,
    IDENTITY_RESOLVED,
    build_coverage_summary,
)
from bim_engine.config import Config
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.ocr_evidence import (
    IDENTITY_INSUFFICIENT,
    IDENTITY_NOT_APPLICABLE,
    IDENTITY_UNRESOLVED,
)
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    append_pdf_run,
    build_native_titleblock,
    build_pdf,
    build_raster_only,
    seed_pdf_run,
)


def _config(root: Path, *, fusion: bool = True) -> Config:
    cfg = Config(
        data_dir=root,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=fusion,
        ocr_max_image_pixels=4_000_000,
        ocr_region_dpi=150,
    )
    cfg.ensure_dirs()
    return cfg


def _controller(db: Database, cfg: Config, engine) -> IndexingController:
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=engine
    )
    return controller


def _pass_rows(db: Database, run_id: str) -> list:
    return list(
        db.conn.execute(
            "SELECT * FROM analysis_run_passes WHERE analysis_run_id = ? "
            "ORDER BY started_at, rowid",
            (run_id,),
        ).fetchall()
    )


def _completeness_rows(db: Database, run_id: str, pass_id: str) -> list:
    return list(
        db.conn.execute(
            "SELECT * FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? AND pass_id = ?",
            (run_id, pass_id),
        ).fetchall()
    )


# ---------------------------------------------------------------------------
# F1 — same-run pass coverage
# ---------------------------------------------------------------------------


def test_same_run_enabled_then_disabled_reindex_does_not_inherit_full(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-same")
        enabled = _controller(db, cfg, FakeOcrEngine(fill_body=True))
        first = enabled.index_run(run_id)
        assert first.coverage_status == "fully_analyzed"
        first_pass = first.coverage_pass_id
        assert first_pass
        historical = _completeness_rows(db, run_id, first_pass)
        assert historical and historical[0]["page_status"] == "fully_analyzed"

        disabled = IndexingController(db, _config(tmp_path / "data", fusion=False))
        second = disabled.reindex(run_id)
        assert second.coverage_status != "fully_analyzed"
        assert second.coverage_pass_id and second.coverage_pass_id != first_pass
        current = _completeness_rows(db, run_id, second.coverage_pass_id)
        assert current and current[0]["page_status"] == "unread"
        assert current[0]["pass_id"] == second.coverage_pass_id
        # The earlier pass remains immutable and auditable.
        assert _completeness_rows(db, run_id, first_pass)[0]["page_status"] == "fully_analyzed"
        assert build_coverage_summary(db, run_id).status == second.coverage_status


def test_same_run_failed_page_reindex_does_not_inherit_full(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")

    class Failing(IndexingController):
        def index_page(self, run_id, page_uid, **kwargs):
            raise RuntimeError("synthetic page failure")

    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-fail")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        assert first.coverage_status == "fully_analyzed"
        failed = Failing(db, cfg).reindex(run_id)
        assert failed.coverage_status != "fully_analyzed"
        current = _completeness_rows(db, run_id, failed.coverage_pass_id)
        assert current and current[0]["page_status"] == "unread"
        assert "did not complete" in current[0]["reasons_json"]
        # The failed pass cannot overwrite the earlier successful pass.
        assert (
            _completeness_rows(db, run_id, first.coverage_pass_id)[0]["page_status"]
            == "fully_analyzed"
        )
        assert db.conn.execute(
            "SELECT status FROM index_states WHERE run_id = ? AND page_uid = ?",
            (run_id, puid),
        ).fetchone()["status"] == "failed"


def test_incremental_completed_pass_keeps_unchanged_page_coverage(tmp_path):
    """A completed revalidation subset must not hide unchanged page coverage.

    The final acceptance re-index pass re-extracted only four geometry-cleanup
    pages. Selecting only that pass reported "4 of 44 pages assessed" even
    though all 44 pages had a completed result in the preceding same-policy
    pass. The run-level projection merges the newest completed pass row per
    page; an explicit pass request stays strict.
    """
    pdf_a = build_native_titleblock(tmp_path / "a.pdf", number="A-101")
    pdf_b = build_native_titleblock(tmp_path / "b.pdf", number="A-102")
    with Database(_config(tmp_path / "data").db_path) as db:
        db.init_schema()
        run_id, p1 = seed_pdf_run(db, pdf_a, run_id="run-incremental")
        p2 = append_pdf_run(db, run_id, pdf_b)
        shas = {
            str(row["page_uid"]): str(row["sha256"])
            for row in db.conn.execute(
                "SELECT page_uid, sha256 FROM pages WHERE page_uid IN (?, ?)",
                (p1, p2),
            )
        }
        store = IndexStore(db)
        first = _record_coverage_pass(
            store,
            run_id,
            pages=[(p1, shas[p1], "A-101"), (p2, shas[p2], "A-102")],
            policy_version="index:2.7.0",
        )
        assert build_coverage_summary(db, run_id).status == "fully_analyzed"

        second = _record_coverage_pass(
            store,
            run_id,
            pages=[(p1, shas[p1], "A-101")],
            policy_version="index:2.7.0",
        )
        summary = build_coverage_summary(db, run_id)
        assert summary.pages_evaluated == 2
        assert summary.status == "fully_analyzed"
        assert summary.pass_id == second
        # An explicit pass request keeps the strict single-pass history.
        strict = build_coverage_summary(db, run_id, pass_id=second)
        assert strict.pages_evaluated == 1
        assert strict.pass_id == second
        # The first pass remains immutable and auditable.
        assert _completeness_rows(db, run_id, first)[0]["page_status"] == (
            "fully_analyzed"
        )


def test_incremental_pass_does_not_merge_past_changed_source_or_disabled(tmp_path):
    """Carried-forward rows fail closed on a changed source and a disabled pass."""
    pdf_a = build_native_titleblock(tmp_path / "a.pdf", number="A-101")
    pdf_b = build_native_titleblock(tmp_path / "b.pdf", number="A-102")
    with Database(_config(tmp_path / "data").db_path) as db:
        db.init_schema()
        run_id, p1 = seed_pdf_run(db, pdf_a, run_id="run-incremental-fail")
        p2 = append_pdf_run(db, run_id, pdf_b)
        shas = {
            str(row["page_uid"]): str(row["sha256"])
            for row in db.conn.execute(
                "SELECT page_uid, sha256 FROM pages WHERE page_uid IN (?, ?)",
                (p1, p2),
            )
        }
        store = IndexStore(db)
        _record_coverage_pass(
            store,
            run_id,
            pages=[(p1, shas[p1], "A-101"), (p2, shas[p2], "A-102")],
            policy_version="index:2.7.0",
        )
        # The source bytes changed after the full pass; p2's old row is no
        # longer current and must not be carried forward.
        db.conn.execute(
            "UPDATE analysis_run_pass_completeness "
            "SET source_file_sha256 = ? "
            "WHERE analysis_run_id = ? AND page_uid = ?",
            ("deadbeef" * 8, run_id, p2),
        )
        db.conn.commit()
        _record_coverage_pass(
            store,
            run_id,
            pages=[(p1, shas[p1], "A-101")],
            policy_version="index:2.7.0",
        )
        summary = build_coverage_summary(db, run_id)
        assert summary.pages_evaluated == 1
        assert summary.status != "fully_analyzed"

        # A completed but OCR-feature-disabled pass cannot inherit the earlier
        # enabled pass's full coverage.
        _record_coverage_pass(
            store,
            run_id,
            pages=[(p1, shas[p1], "A-101")],
            policy_version="index:2.7.0",
            feature_enabled=False,
            page_status="unread",
            identity_status="not_evaluated",
            identity_applicability="not_evaluated",
        )
        disabled = build_coverage_summary(db, run_id)
        assert disabled.pages_evaluated == 1
        assert disabled.status != "fully_analyzed"


def _record_coverage_pass(
    store: IndexStore,
    run_id: str,
    *,
    pages,
    policy_version: str,
    feature_enabled: bool = True,
    page_status: str = "fully_analyzed",
    identity_status: str = IDENTITY_RESOLVED,
    identity_applicability: str = APPLICABILITY_APPLICABLE,
) -> str:
    pass_id = store.start_coverage_pass(
        run_id, feature_enabled=feature_enabled, policy_version=policy_version
    )
    for page_uid, source_sha256, identifier in pages:
        snapshot = (
            {
                "coverage_pass_id": pass_id,
                "full_identifier": identifier,
                "titleblock_identifier": identifier,
                "filename_identifier": identifier,
                "normalized_identifier": identifier,
                "identifier_source": "titleblock",
                "agreement": "agree",
                "confidence": 1.0,
                "source_sha256": source_sha256,
                "evidence_json": json.dumps(
                    {
                        "coverage_pass_id": pass_id,
                        "identifier_hypotheses": [],
                        "ocr_only_titleblock_identity": False,
                        "source_sha256": source_sha256,
                        "titleblock_evidence_origin": "native",
                    },
                    sort_keys=True,
                ),
            }
            if identity_status == IDENTITY_RESOLVED
            else {}
        )
        store.record_page_coverage(
            run_id=run_id,
            pass_id=pass_id,
            page_uid=page_uid,
            source_sha256=source_sha256,
            native_complete=page_status != "unread",
            ocr_required=False,
            ocr_complete=False,
            page_status=page_status,
            reasons=["test coverage row"],
            identity_status=identity_status,
            identity_applicability=identity_applicability,
            identity_snapshot=snapshot,
        )
    store.finish_coverage_pass(pass_id, status="completed")
    return pass_id


def test_cached_rerun_creates_a_new_pass_with_current_provenance(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-cache")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        engine = FakeOcrEngine(fill_body=True)
        second = _controller(db, cfg, engine).index_run(run_id, force=True)
        assert first.coverage_status == second.coverage_status == "fully_analyzed"
        assert first.coverage_pass_id != second.coverage_pass_id
        assert engine.calls == []  # warm cache, no inference
        last = db.conn.execute(
            "SELECT pass_id, page_status FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? ORDER BY updated_at DESC",
            (run_id,),
        ).fetchone()
        assert last["pass_id"] == second.coverage_pass_id
        assert last["page_status"] == "fully_analyzed"


def test_interrupted_pass_is_not_reported_as_full_and_history_is_preserved(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-interrupt")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        interrupted = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(
            run_id, force=True, cancel_check=lambda: True
        )
        assert interrupted.coverage_status != "fully_analyzed"
        assert interrupted.coverage_pass_id
        pass_row = db.conn.execute(
            "SELECT status FROM analysis_run_passes WHERE pass_id = ?",
            (interrupted.coverage_pass_id,),
        ).fetchone()
        assert pass_row["status"] == "interrupted"
        assert (
            _completeness_rows(db, run_id, first.coverage_pass_id)[0]["page_status"]
            == "fully_analyzed"
        )


# ---------------------------------------------------------------------------
# F2 — non-drawing classification
# ---------------------------------------------------------------------------


def test_readable_native_cover_does_not_downgrade_the_collection(tmp_path):
    drawing = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cover = build_pdf(
        tmp_path / "00-cover.pdf",
        native_lines=(
            ("DRAWING INDEX", 60, 100, 22),
            ("A-101 STRUCTURAL PLAN", 60, 140, 12),
            ("S-202 SECTION", 60, 162, 12),
        ),
    )
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, drawing, run_id="run-collection")
        cover_puid = append_pdf_run(db, run_id, cover)
        outcome = IndexingController(db, cfg).index_run(run_id)
        cover_completeness = OcrStore(db).get_completeness(
            cover_puid, analysis_run_id=run_id
        )
        summary = build_coverage_summary(db, run_id)
    assert cover_completeness is not None
    assert cover_completeness.identity_applicability == "not_applicable"
    assert cover_completeness.identity_status == IDENTITY_NOT_APPLICABLE
    assert cover_completeness.page_status == "fully_analyzed"
    assert outcome.coverage_status == "fully_analyzed"
    assert summary.identity_coverage["not_applicable_pages"] == 1
    assert summary.identity_coverage["unresolved_pages"] == 0


def test_raster_cover_page_is_not_treated_as_an_unresolved_drawing(tmp_path):
    pdf = build_raster_only(tmp_path / "00-cover.pdf")

    class CoverEngine(FakeOcrEngine):
        def recognize(self, request):
            result = super().recognize(request)
            if request.role == "title_block":
                return _empty_result(request)
            return _text_result(request, "EFNISYFIRLIT")

    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-cover")
        outcome = _controller(db, cfg, CoverEngine()).index_run(run_id)
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
    assert completeness is not None
    assert completeness.identity_applicability == "not_applicable"
    assert completeness.identity_status == IDENTITY_NOT_APPLICABLE
    assert completeness.page_status == "fully_analyzed"
    assert outcome.coverage_status == "fully_analyzed"


def test_page_without_number_is_not_assumed_non_drawing(tmp_path):
    pdf = build_raster_only(tmp_path / "no-number.pdf")

    class BodyEngine(FakeOcrEngine):
        def recognize(self, request):
            return _text_result(request, "PLAN VIEW")

    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-unclassified")
        outcome = _controller(db, cfg, BodyEngine()).index_run(run_id)
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
    assert completeness is not None
    assert completeness.identity_applicability == "insufficient"
    assert completeness.identity_status == IDENTITY_INSUFFICIENT
    assert completeness.page_status == "partially_analyzed"
    assert outcome.coverage_status == "partially_analyzed"


# ---------------------------------------------------------------------------
# F3 — blank/sparse local pre-check
# ---------------------------------------------------------------------------


def test_confidently_blank_page_skips_inference_and_is_accounted_for(tmp_path):
    pdf = build_raster_only(tmp_path / "blank.pdf")
    # Remove the fixture's border/lines so every tile is genuinely blank.
    from tests._stage3_fixtures import build_pdf

    blank = build_pdf(
        tmp_path / "blank.pdf",
        image_rect=(0.0, 0.0, 842.0, 1191.0),
        image_pixels=(1000, 1400),
    )
    # The generic helper draws lines; build a truly white raster instead.
    import fitz
    from PIL import Image
    png = tmp_path / "white.png"
    Image.new("RGB", (900, 1270), "white").save(png)
    doc = fitz.open()
    page = doc.new_page(width=842.0, height=1191.0)
    page.insert_image(fitz.Rect(0, 0, 842.0, 1191.0), filename=str(png))
    from tests._pdf_save import save_deterministic

    save_deterministic(doc, blank)
    doc.close()

    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, blank, run_id="run-blank")
        engine = FakeOcrEngine(empty=True)
        outcome = _controller(db, cfg, engine).index_run(run_id)
        regions = list(
            db.conn.execute(
                "SELECT status, inspection_status, inspection_json FROM ocr_regions "
                "WHERE page_uid = ? AND generation_id != ''",
                (puid,),
            ).fetchall()
        )
        completeness = OcrStore(db).get_completeness(puid, analysis_run_id=run_id)
        summary = build_coverage_summary(db, run_id)
    assert engine.calls == []
    assert outcome.coverage_status == "not_analyzed"
    assert completeness is not None and completeness.page_status == "unread"
    assert any(r["status"] == "inspected_no_text" for r in regions)
    assert all(r["inspection_json"] for r in regions)
    assert summary.ocr_regions_inspected_no_text >= 1


# ---------------------------------------------------------------------------
# F4/F8 — source generation and observation scope
# ---------------------------------------------------------------------------


class _MutatingEngine(FakeOcrEngine):
    def __init__(self, path: Path, mutate_at: int, **kwargs):
        super().__init__(**kwargs)
        self.path = path
        self.mutate_at = mutate_at

    def recognize(self, request):
        result = super().recognize(request)
        if len(self.calls) == self.mutate_at:
            self.path.write_bytes(self.path.read_bytes() + b"\n%in-place-change")
        return result


@pytest.mark.parametrize("mutate_at", [1, 3, 5])
def test_source_replacement_during_ocr_admits_zero_invalid_observations(
    tmp_path, mutate_at
):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id=f"run-src-{mutate_at}")
        engine = _MutatingEngine(pdf, mutate_at, fill_body=True)
        controller = _controller(db, cfg, engine)
        outcome = controller.index_run(run_id)
        generation_id = controller._last_ocr_outcome.generation_id
        store = OcrStore(db)
        persisted = db.conn.execute(
            "SELECT COUNT(*) n FROM ocr_lines WHERE page_uid = ?", (puid,)
        ).fetchone()["n"]
        valid = store.get_observations(generation_id=generation_id)
        audit = store.get_observations(
            generation_id=generation_id, include_invalidated=True
        )
        with pytest.raises(Exception):
            store.get_observations(page_uid=puid)
        completeness = store.get_completeness(puid, analysis_run_id=run_id)
        identity = db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, identifier_source "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    assert persisted > 0  # raw audit rows are preserved
    assert valid == ()
    assert len(audit) == persisted
    assert outcome.analysis_coverage["ocr_regions_completed"] == 0
    assert outcome.coverage_status != "fully_analyzed"
    assert completeness is not None and completeness.page_status != "fully_analyzed"
    # Filename identity is independent evidence and may still be present; no
    # title-block identity may be admitted from the invalidated OCR generation.
    assert identity["titleblock_identifier"] is None
    assert identity["identifier_source"] != "titleblock"


def test_observation_queries_are_generation_scoped_and_exclude_failed_regions(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-scope")
        # A genuinely separate analysis run for cross-run contamination evidence.
        seed_pdf_run(db, pdf, run_id="other-run")
        store = OcrStore(db)
        run_a = store.start_run(
            page_uid=puid,
            source_file_sha256="a" * 64,
            engine="fake",
            engine_version="1.0",
            manifest_id="m-a",
            model_sha256="a" * 64,
            analysis_run_id=run_id,
            generation_id="gen-a",
        )
        region_a = store.upsert_region(
            run_id=run_a,
            page_uid=puid,
            source_file_sha256="a" * 64,
            region_key="region-a",
            role="title_block",
            clip=(0, 0, 100, 50),
            bbox=(0, 0, 100, 50),
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="1",
            render_id="render-a",
            generation_id="gen-a",
        )
        store.save_result(run_a, _result_for(puid, "gen-a"), region_key="region-a", role="title_block")
        run_b = store.start_run(
            page_uid=puid,
            source_file_sha256="a" * 64,
            engine="fake",
            engine_version="1.1",
            manifest_id="m-b",
            model_sha256="b" * 64,
            analysis_run_id=run_id,
            generation_id="gen-b",
        )
        region_b = store.upsert_region(
            run_id=run_b,
            page_uid=puid,
            source_file_sha256="a" * 64,
            region_key="region-b",
            role="title_block",
            clip=(0, 0, 100, 50),
            bbox=(0, 0, 100, 50),
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="1",
            render_id="render-b",
            generation_id="gen-b",
        )
        store.save_result(run_b, _result_for(puid, "gen-b"), region_key="region-b", role="title_block")
        store.mark_region(region_b, status="failed", error="superseded")
        run_c = store.start_run(
            page_uid=puid,
            source_file_sha256="a" * 64,
            engine="other",
            engine_version="2.0",
            manifest_id="m-c",
            model_sha256="c" * 64,
            analysis_run_id="other-run",
            generation_id="gen-c",
        )
        store.upsert_region(
            run_id=run_c,
            page_uid=puid,
            source_file_sha256="a" * 64,
            region_key="region-c",
            role="title_block",
            clip=(0, 0, 100, 50),
            bbox=(0, 0, 100, 50),
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="1",
            render_id="render-c",
            generation_id="gen-c",
        )
        store.save_result(run_c, _result_for(puid, "gen-c"), region_key="region-c", role="title_block")

        valid_run = store.get_observations(analysis_run_id=run_id)
        valid_a = store.get_observations(generation_id="gen-a")
        valid_b = store.get_observations(generation_id="gen-b")
        failed_b_audit = store.get_observations(
            generation_id="gen-b", include_invalidated=True
        )
    assert len(valid_run) == 1
    assert len(valid_a) == 1
    assert valid_b == ()
    assert len(failed_b_audit) == 1


# ---------------------------------------------------------------------------
# F7 / F10 — provenance and narrow cleanup
# ---------------------------------------------------------------------------


def test_filename_only_identity_is_reported_without_fake_titleblock_origin(tmp_path):
    pdf = build_pdf(
        tmp_path / "A-101.pdf",
        native_lines=(("PLAN VIEW", 60, 100, 14), ("DIMENSIONS IN MM", 60, 124, 10)),
    )
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-filename")
        outcome = IndexingController(db, cfg).index_run(run_id)
        identity = db.conn.execute(
            "SELECT full_identifier, identifier_source, agreement, evidence_json "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        summary = build_coverage_summary(db, run_id)
    import json

    evidence = json.loads(identity["evidence_json"])
    assert identity["full_identifier"] == "A-101"
    assert identity["agreement"] == "filename_only"
    assert evidence["titleblock_evidence_origin"] == "none"
    assert evidence["ocr_only_titleblock_identity"] is False
    assert summary.identity_coverage["filename_only_pages"] == 1
    assert summary.identity_coverage["title_block_confirmed_pages"] == 0
    assert outcome.coverage_status == "fully_analyzed"


def test_ordinary_words_are_not_identifier_ambiguity_candidates():
    from bim_engine.ocr_policy import contains_ambiguous_identifier, identifier_like_text

    assert identifier_like_text("S-201")
    assert contains_ambiguous_identifier("A-1O1")
    assert not identifier_like_text("NOTES")
    assert not identifier_like_text("SCALE")
    assert not contains_ambiguous_identifier("REVISION")
    assert not contains_ambiguous_identifier("SCALE")
    assert not contains_ambiguous_identifier("NOTES")


def test_blank_precheck_preserves_faint_low_contrast_marks():
    import numpy as np

    from bim_engine.ocr_engine import OcrImage
    from bim_engine.ocr_integration import _region_precheck

    blank = np.full((400, 600, 3), 255, dtype=np.uint8)
    blank_result = _region_precheck(OcrImage(pixels=blank, clip=(0, 0, 300, 200)))
    assert blank_result["classification"] == "blank"

    faint = blank.copy()
    # Faint low-contrast engineering marks (~225 on white) must not be treated
    # as blank merely because they are low contrast.
    faint[180:260, 80:520:3] = 225
    faint_result = _region_precheck(OcrImage(pixels=faint, clip=(0, 0, 300, 200)))
    assert faint_result["classification"] != "blank"


# ---------------------------------------------------------------------------
# Local result helpers (no OCR inference)
# ---------------------------------------------------------------------------


def _result_for(page_uid: str, generation_id: str):
    from bim_engine.ocr_engine import OcrLine, OcrResult

    line = OcrLine(
        raw_text="A-101",
        normalized_text="A-101",
        polygon=((10.0, 10.0), (50.0, 10.0), (50.0, 20.0), (10.0, 20.0)),
        bbox=(10.0, 10.0, 50.0, 20.0),
        pixel_polygon=((10.0, 10.0), (50.0, 10.0), (50.0, 20.0), (10.0, 20.0)),
        confidence=0.99,
        line_index=0,
        orientation=0,
        region_id="",
    )
    return OcrResult(
        region_id="",
        page_uid=page_uid,
        source_file_sha256="a" * 64,
        render_id=f"render-{generation_id}",
        lines=(line,),
        engine="fake",
        engine_version="1.0",
        manifest_id="m",
        model_sha256="a" * 64,
        preprocessing="none",
        preprocessing_version="1",
        elapsed_ms=0.1,
        image_width=100,
        image_height=50,
        rotation=0,
    )


def _empty_result(request):
    from bim_engine.ocr_engine import OcrResult

    return OcrResult(
        region_id=request.region_id,
        page_uid=request.image.page_uid,
        source_file_sha256=request.source_file_sha256,
        render_id=request.image.render_id,
        lines=(),
        engine="fake",
        engine_version="1.0",
        manifest_id="m",
        model_sha256="a" * 64,
        preprocessing=request.preprocessing,
        preprocessing_version=request.preprocessing_version,
        elapsed_ms=0.1,
        image_width=int(request.image.pixels.shape[1]),
        image_height=int(request.image.pixels.shape[0]),
        rotation=request.pre_rotation_degrees,
        status="empty",
    )


def _text_result(request, text: str):
    from bim_engine.ocr_engine import OcrLine, OcrResult

    clip = request.image.clip
    bbox = (
        clip[0] + 0.1 * (clip[2] - clip[0]),
        clip[1] + 0.4 * (clip[3] - clip[1]),
        clip[0] + 0.9 * (clip[2] - clip[0]),
        clip[1] + 0.5 * (clip[3] - clip[1]),
    )
    line = OcrLine(
        raw_text=text,
        normalized_text=text,
        polygon=((bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3])),
        bbox=bbox,
        pixel_polygon=((bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3])),
        confidence=0.95,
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
        engine="fake",
        engine_version="1.0",
        manifest_id="m",
        model_sha256="a" * 64,
        preprocessing=request.preprocessing,
        preprocessing_version=request.preprocessing_version,
        elapsed_ms=0.1,
        image_width=int(request.image.pixels.shape[1]),
        image_height=int(request.image.pixels.shape[0]),
        rotation=request.pre_rotation_degrees,
    )


