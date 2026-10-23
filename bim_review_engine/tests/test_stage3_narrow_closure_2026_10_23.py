"""Stage 3 narrow-closure regressions (2026-10-23).

Focused proof for the two remaining review findings:

* F1 — a failed or disabled re-index must not report an earlier pass's resolved
  identity/provenance as the current pass's result.
* Conflicting title-block evidence — a native and an OCR title block that retain
  different identifiers must be exposed as a conflict/ambiguity while native
  authority and both observations are preserved.

The tests use production controller/coverage functions and persisted SQLite
state. OCR is a deterministic local fake; no provider or production database is
touched.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_pdf,
    build_raster_only,
    seed_pdf_run,
    title_positions,
)


def _config(root, *, fusion: bool = True) -> Config:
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
        db=db,
        config=cfg,
        store=OcrStore(db),
        engine=engine,
        analysis_run_id=None,
    )
    return controller


class FailingController(IndexingController):
    def index_page(self, run_id, page_uid, **kwargs):
        raise RuntimeError("synthetic page failure")


def _scanned_titleblock_pdf(path, *, number: str = "A-101"):
    """Native title block plus an overlapping image block.

    The image block makes the title region image-dominant, so the OCR policy
    requests a title-block verification even though native text exists. That is
    exactly the mixed native/OCR condition the review exercised.
    """

    width, height = 842.0, 1191.0
    x, y = width * 0.62, height * 0.64
    lines = (
        ("Drawing No.", x, y, 8.0),
        (number, x, y + 14, 11.0),
        ("Revision", x, y + 34, 8.0),
        ("C", x, y + 48, 11.0),
        ("Scale", x, y + 68, 8.0),
        ("1:50", x, y + 82, 11.0),
    )
    return build_pdf(
        path,
        width=width,
        height=height,
        native_lines=lines,
        image_rect=(490.0, 735.0, width, height),
        image_pixels=(900, 1100),
    )


def _identity_row(db: Database, run_id: str):
    return db.conn.execute(
        "SELECT full_identifier, titleblock_identifier, normalized_identifier, "
        "agreement, evidence_json FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ).fetchone()


def _evidence(db: Database, run_id: str) -> dict:
    row = _identity_row(db, run_id)
    assert row is not None
    return json.loads(row["evidence_json"])


# ---------------------------------------------------------------------------
# F1 — current-pass identity and provenance
# ---------------------------------------------------------------------------


def test_failed_current_pass_has_zero_current_identity_provenance(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-f1-failed")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        first_summary = build_coverage_summary(
            db, run_id, pass_id=first.coverage_pass_id
        )
        assert first_summary.identity_coverage["resolved_pages"] == 1
        assert first_summary.identity_coverage["ocr_supported_pages"] == 1

        failed = FailingController(db, cfg).reindex(run_id)
        failed_summary = build_coverage_summary(
            db, run_id, pass_id=failed.coverage_pass_id
        )
        assert failed.coverage_status == "not_analyzed"
        assert failed_summary.identity_coverage["selected_pages"] == 0
        assert failed_summary.identity_coverage["resolved_pages"] == 0
        assert failed_summary.identity_coverage["ocr_supported_pages"] == 0
        assert failed_summary.identity_coverage["title_block_confirmed_pages"] == 0
        assert failed_summary.identity_coverage["stale_identity_pages"] == 1

        # The historical identity row is not deleted; it is simply not credited
        # to the failed pass, and pass A still reports its own resolution.
        row = _identity_row(db, run_id)
        assert row is not None and row["full_identifier"] == "A-101"
        assert _evidence(db, run_id)["coverage_pass_id"] == first.coverage_pass_id
        after = build_coverage_summary(db, run_id, pass_id=first.coverage_pass_id)
        assert after.identity_coverage["resolved_pages"] == 1
        assert after.status == "fully_analyzed"


def test_enabled_then_disabled_reindex_is_evaluated_for_the_current_pass(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-f1-disabled")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        second = IndexingController(
            db, _config(tmp_path / "data", fusion=False)
        ).reindex(run_id)
        summary = build_coverage_summary(db, run_id, pass_id=second.coverage_pass_id)
        # OCR is no longer enabled: the current pass cannot claim OCR-supported
        # title-block evidence from pass A. The filename identity is independent
        # current-pass evidence and may legitimately remain resolved.
        assert summary.identity_coverage["ocr_supported_pages"] == 0
        assert summary.identity_coverage["title_block_confirmed_pages"] == 0
        assert summary.identity_coverage["filename_only_pages"] == 1
        assert summary.identity_coverage["resolved_pages"] == 1
        assert _evidence(db, run_id)["coverage_pass_id"] == second.coverage_pass_id
        # Pass A retains its own original result.
        historical = build_coverage_summary(
            db, run_id, pass_id=first.coverage_pass_id
        )
        assert historical.identity_coverage["ocr_supported_pages"] == 1
        assert historical.status == "fully_analyzed"


def test_cached_rerun_revalidates_identity_for_the_new_pass(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-f1-cache")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        engine = FakeOcrEngine(fill_body=True)
        second = _controller(db, cfg, engine).index_run(run_id, force=True)
        assert engine.calls == []  # warm cache: no new inference
        summary = build_coverage_summary(db, run_id, pass_id=second.coverage_pass_id)
        assert summary.identity_coverage["resolved_pages"] == 1
        assert summary.identity_coverage["selected_pages"] == 1
        assert summary.identity_coverage["ocr_supported_pages"] == 1
        assert summary.identity_coverage["stale_identity_pages"] == 0
        assert _evidence(db, run_id)["coverage_pass_id"] == second.coverage_pass_id
        assert first.coverage_pass_id != second.coverage_pass_id


def test_same_run_retry_after_failure_restores_current_resolution(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id="run-f1-retry")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        failed = FailingController(db, cfg).reindex(run_id)
        db.conn.execute(
            "UPDATE index_states SET status = 'pending', error = NULL "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, puid),
        )
        retried = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(
            run_id, force=True
        )
        failed_summary = build_coverage_summary(
            db, run_id, pass_id=failed.coverage_pass_id
        )
        retried_summary = build_coverage_summary(
            db, run_id, pass_id=retried.coverage_pass_id
        )
        assert failed_summary.identity_coverage["resolved_pages"] == 0
        assert failed_summary.identity_coverage["stale_identity_pages"] == 1
        assert retried_summary.identity_coverage["resolved_pages"] == 1
        assert retried_summary.identity_coverage["stale_identity_pages"] == 0
        assert retried_summary.status == "fully_analyzed"
        assert _evidence(db, run_id)["coverage_pass_id"] == retried.coverage_pass_id
        assert first.coverage_pass_id not in (
            failed.coverage_pass_id,
            retried.coverage_pass_id,
        )


# ---------------------------------------------------------------------------
# Conflicting title-block evidence
# ---------------------------------------------------------------------------


def _ocr_positions(number: str) -> dict[str, tuple[float, float, float, float]]:
    positions = title_positions(842.0, 1191.0, number="A-101")
    return {
        "Drawing No.": positions["Drawing No."],
        number: positions["A-101"],
    }


def test_native_and_ocr_titleblock_conflict_is_exposed(tmp_path):
    pdf = _scanned_titleblock_pdf(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-conflict")
        engine = FakeOcrEngine(number="A-201", positions=_ocr_positions("A-201"))
        outcome = _controller(db, cfg, engine).index_run(run_id)
        row = _identity_row(db, run_id)
        evidence = _evidence(db, run_id)
        coverage = outcome.analysis_coverage["identity_coverage"]

    # Native authority and the selected title-block identifier are preserved.
    assert row["full_identifier"] == "A-101"
    assert row["titleblock_identifier"] == "A-101"
    assert row["normalized_identifier"].replace("-", "").upper() == "A101"
    assert evidence["ambiguity"] and "A-201" in evidence["ambiguity"]
    admitted = [
        hypothesis
        for hypothesis in evidence["identifier_hypotheses"]
        if hypothesis.get("admitted")
        and str(hypothesis.get("source", "")).startswith("titleblock")
    ]
    normalized_candidates = {
        str(hypothesis["normalized"]).replace("-", "").upper()
        for hypothesis in admitted
    }
    assert normalized_candidates >= {"A101", "A201"}
    # Both observations survive; the competing value is not promoted to the
    # drawing identity that would drive graph relationships/findings.
    assert "A201" not in {
        row["normalized_identifier"],
        row["titleblock_identifier"].replace("-", "").casefold(),
    }
    # The conflict is visible, and the page is not reported as cleanly resolved.
    assert coverage["conflicting_pages"] == 1
    assert coverage["competing_titleblock_pages"] == 1
    assert coverage["ambiguous_pages"] == 1
    assert coverage["selected_pages"] == 1
    assert coverage["resolved_pages"] == 0
    assert coverage["title_block_confirmed_pages"] == 0
    assert coverage["native_supported_pages"] == 1
    assert outcome.coverage_status == "partially_analyzed"


def test_native_and_ocr_titleblock_agreement_is_resolved(tmp_path):
    pdf = _scanned_titleblock_pdf(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-agree")
        engine = FakeOcrEngine(number="A-101", positions=_ocr_positions("A-101"))
        outcome = _controller(db, cfg, engine).index_run(run_id)
        evidence = _evidence(db, run_id)
        coverage = outcome.analysis_coverage["identity_coverage"]

    assert evidence["ambiguity"] is None
    assert coverage["conflicting_pages"] == 0
    assert coverage["competing_titleblock_pages"] == 0
    assert coverage["ambiguous_pages"] == 0
    assert coverage["resolved_pages"] == 1
    assert coverage["title_block_confirmed_pages"] == 1
    assert outcome.coverage_status == "fully_analyzed"


def test_same_source_competing_titleblock_is_ambiguous_not_cross_source_conflict(tmp_path):
    width, height = 842.0, 1191.0
    x, y = width * 0.62, height * 0.64
    pdf = build_pdf(
        tmp_path / "two-titleblocks.pdf",
        width=width,
        height=height,
        native_lines=(
            ("Drawing No.", x, y, 8.0),
            ("A-101", x, y + 14, 11.0),
            ("Drawing No.", x, y + 120, 8.0),
            ("A-201", x, y + 134, 11.0),
            ("Revision", x, y + 160, 8.0),
            ("C", x, y + 174, 11.0),
            ("Scale", x, y + 194, 8.0),
            ("1:50", x, y + 208, 11.0),
        ),
    )
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-two-native")
        outcome = IndexingController(db, cfg).index_run(run_id)
        row = _identity_row(db, run_id)
        coverage = outcome.analysis_coverage["identity_coverage"]

    assert row["full_identifier"] == "A-101"
    assert coverage["competing_titleblock_pages"] == 1
    assert coverage["ambiguous_pages"] == 1
    assert coverage["resolved_pages"] == 0
    assert coverage["conflicting_pages"] == 0
    assert outcome.coverage_status == "partially_analyzed"


def test_pass_identity_snapshot_source_hash_is_rechecked(tmp_path):
    from tests._stage3_fixtures import build_native_titleblock

    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-hash-mismatch")
        outcome = IndexingController(db, cfg).index_run(run_id)
        row = db.conn.execute(
            "SELECT identity_snapshot_json FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? AND pass_id = ?",
            (run_id, outcome.coverage_pass_id),
        ).fetchone()
        snapshot = json.loads(row["identity_snapshot_json"])
        evidence = json.loads(snapshot["evidence_json"])
        evidence["source_sha256"] = "0" * 64
        snapshot["source_sha256"] = "0" * 64
        snapshot["evidence_json"] = json.dumps(evidence)
        db.conn.execute(
            "UPDATE analysis_run_pass_completeness SET identity_snapshot_json = ? "
            "WHERE analysis_run_id = ? AND pass_id = ?",
            (json.dumps(snapshot), run_id, outcome.coverage_pass_id),
        )
        summary = build_coverage_summary(
            db, run_id, pass_id=outcome.coverage_pass_id
        )

    assert summary.identity_coverage["selected_pages"] == 0
    assert summary.identity_coverage["resolved_pages"] == 0
    assert summary.identity_coverage["stale_identity_pages"] == 1
    assert summary.status != "fully_analyzed"


def test_genuine_single_titleblock_identity_is_clean(tmp_path):
    from tests._stage3_fixtures import build_native_titleblock

    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-clean")
        outcome = IndexingController(db, cfg).index_run(run_id)
        coverage = outcome.analysis_coverage["identity_coverage"]

    assert coverage["conflicting_pages"] == 0
    assert coverage["competing_titleblock_pages"] == 0
    assert coverage["ambiguous_pages"] == 0
    assert coverage["resolved_pages"] == 1
    assert coverage["title_block_confirmed_pages"] == 1
    assert coverage["native_supported_pages"] == 1
    assert outcome.coverage_status == "fully_analyzed"


def test_filename_only_identity_has_no_titleblock_conflict(tmp_path):
    pdf = build_pdf(
        tmp_path / "A-101.pdf",
        native_lines=(("PLAN VIEW", 60, 100, 14), ("DIMENSIONS IN MM", 60, 124, 10)),
    )
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-filename")
        outcome = IndexingController(db, cfg).index_run(run_id)
        row = _identity_row(db, run_id)
        coverage = outcome.analysis_coverage["identity_coverage"]

    assert row["full_identifier"] == "A-101"
    assert row["agreement"] == "filename_only"
    assert coverage["filename_only_pages"] == 1
    assert coverage["conflicting_pages"] == 0
    assert coverage["competing_titleblock_pages"] == 0
    assert coverage["ambiguous_pages"] == 0
    assert coverage["resolved_pages"] == 1
    assert coverage["title_block_confirmed_pages"] == 0


@pytest.mark.parametrize("fusion", [False])
def test_unrelated_identifier_outside_titleblock_does_not_create_conflict(tmp_path, fusion):
    """A body reference is not a competing title-block identity."""

    width, height = 842.0, 1191.0
    pdf = build_pdf(
        tmp_path / "A-101.pdf",
        width=width,
        height=height,
        native_lines=(
            ("Drawing No.", width * 0.62, height * 0.64, 8.0),
            ("A-101", width * 0.62, height * 0.64 + 14, 11.0),
            ("Revision", width * 0.62, height * 0.64 + 34, 8.0),
            ("C", width * 0.62, height * 0.64 + 48, 11.0),
            ("Scale", width * 0.62, height * 0.64 + 68, 8.0),
            ("1:50", width * 0.62, height * 0.64 + 82, 11.0),
            ("See S-202", 60.0, 100.0, 10.0),
        ),
    )
    cfg = _config(tmp_path / "data", fusion=fusion)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-body-ref")
        IndexingController(db, cfg).index_run(run_id)
        coverage = build_coverage_summary(db, run_id).identity_coverage

    assert coverage["competing_titleblock_pages"] == 0
    assert coverage["conflicting_pages"] == 0
    assert coverage["ambiguous_pages"] == 0
    assert coverage["resolved_pages"] == 1
