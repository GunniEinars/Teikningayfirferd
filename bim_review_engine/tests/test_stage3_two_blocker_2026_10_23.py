"""Stage 3 final two-blocker closure regressions (2026-10-23).

Focused proof for the two defects found by the separate-session adversarial
review:

* A1 — a historical v16 pass must never inherit a later live drawing identity.
* B1 — an admitted competing title-block observation must persist as ambiguity
  and partial coverage, not as ``resolved``/``fully_analyzed``.

The A1 fixtures are genuine v16 databases (schema v1..v16) migrated through the
production additive v16→v17 path. The B1 fixtures use the production indexing
controller with a deterministic local OCR stand-in and assert the actual
persisted SQLite rows. No provider, production database or installed data is
touched.
"""

from __future__ import annotations

import json
import sqlite3

import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import (
    Database,
    _SCHEMA_V1_SQL,
    _SCHEMA_V2_SQL,
    _SCHEMA_V3_SQL,
    _SCHEMA_V4_SQL,
    _SCHEMA_V5_SQL,
    _SCHEMA_V6_SQL,
    _SCHEMA_V7_SQL,
    _SCHEMA_V8_SQL,
    _SCHEMA_V9_SQL,
    _SCHEMA_V10_SQL,
    _SCHEMA_V11_SQL,
    _SCHEMA_V12_SQL,
    _SCHEMA_V13_SQL,
    _SCHEMA_V14_SQL,
    _SCHEMA_V15_SQL,
    _SCHEMA_V16_SQL,
)
from tests._stage3_fixtures import (
    FakeOcrEngine,
    build_native_titleblock,
    build_pdf,
    build_raster_only,
    seed_pdf_run,
    title_positions,
)

PAGE_UID = "p" + "1" * 63
SOURCE_SHA = "a" * 64
RUN_ID = "run-v16-historical"


def _v16_schemas() -> str:
    return (
        _SCHEMA_V1_SQL
        + _SCHEMA_V2_SQL
        + _SCHEMA_V3_SQL
        + _SCHEMA_V4_SQL
        + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL
        + _SCHEMA_V7_SQL
        + _SCHEMA_V8_SQL
        + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL
        + _SCHEMA_V11_SQL
        + _SCHEMA_V12_SQL
        + _SCHEMA_V13_SQL
        + _SCHEMA_V14_SQL
        + _SCHEMA_V15_SQL
        + _SCHEMA_V16_SQL
    )


def _make_v16_database(
    path,
    *,
    passes: list[dict],
    identity: dict,
    run_id: str = RUN_ID,
    page_uid: str = PAGE_UID,
    source_sha: str = SOURCE_SHA,
) -> None:
    """Create a genuine v16-shaped database and leave it un-migrated."""

    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(_v16_schemas())
        conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '16')")
        conn.execute("PRAGMA user_version = 16")
        conn.execute(
            "INSERT INTO runs(run_id, created_at, source_root, status, "
            "engine_version, schema_version, min_native_text_chars) "
            "VALUES(?,?,?,?,?,?,?)",
            (run_id, "2026-10-01T09:00:00+00:00", "synthetic", "completed",
             "test", 16, 20),
        )
        conn.execute(
            "INSERT INTO source_files(sha256, size_bytes, first_seen_at, "
            "validation_status) VALUES(?,?,?,?)",
            (source_sha, 10, "2026-10-01T09:00:00+00:00", "valid"),
        )
        conn.execute(
            "INSERT INTO pages(page_uid, sha256, page_index, extraction_status, "
            "char_count) VALUES(?,?,?,?,?)",
            (page_uid, source_sha, 0, "extracted", 200),
        )
        conn.execute(
            "INSERT INTO run_files(run_id, rel_path, status, discovered_at) "
            "VALUES(?,?,?,?)",
            (run_id, "A-101.pdf", "extracted", "2026-10-01T09:00:00+00:00"),
        )
        run_file_id = conn.execute(
            "SELECT run_file_id FROM run_files WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO run_pages(run_id, run_file_id, page_uid, page_index, "
            "status) VALUES(?,?,?,?,?)",
            (run_id, run_file_id, page_uid, 0, "extracted"),
        )
        for item in passes:
            conn.execute(
                "INSERT INTO analysis_run_passes(analysis_run_id, pass_id, "
                "feature_enabled, policy_version, status, started_at, "
                "completed_at, pages_evaluated) VALUES(?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    item["pass_id"],
                    0,
                    "synthetic",
                    item.get("status", "completed"),
                    item["started_at"],
                    item.get("completed_at"),
                    item.get("pages_evaluated", 1),
                ),
            )
        for item in passes:
            conn.execute(
                "INSERT INTO analysis_run_pass_completeness("
                "analysis_run_id, pass_id, page_uid, source_file_sha256, "
                "native_complete, ocr_required, ocr_complete, page_status, "
                "identity_status, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    item["pass_id"],
                    page_uid,
                    source_sha,
                    1,
                    0,
                    0,
                    "fully_analyzed",
                    item.get("identity_status", "resolved"),
                    item.get("completed_at") or item["started_at"],
                ),
            )
        evidence = {
            "source_sha256": source_sha,
            "titleblock_evidence_origin": "native",
            "ambiguity": None,
            "identifier_hypotheses": [
                {
                    "value": identity["full_identifier"],
                    "normalized": identity["normalized_identifier"],
                    "source": "titleblock_label",
                    "admitted": True,
                    "evidence_origin": "native",
                }
            ],
        }
        conn.execute(
            "INSERT INTO drawing_identities(run_id, page_uid, identity_key, "
            "full_identifier, normalized_identifier, filename_identifier, "
            "titleblock_identifier, identifier_source, agreement, confidence, "
            "evidence_json, method, rule_version, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                page_uid,
                "identity-1",
                identity["full_identifier"],
                identity["normalized_identifier"],
                None,
                identity["full_identifier"],
                "titleblock",
                identity.get("agreement", "titleblock_only"),
                identity.get("confidence", 0.85),
                json.dumps(evidence),
                "filename+titleblock",
                "2.6.0",
                identity["created_at"],
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _open_migrated(path) -> Database:
    db = Database(path)
    db.init_schema()
    return db


def _assert_snapshot_columns(db: Database) -> None:
    for table in ("analysis_run_completeness", "analysis_run_pass_completeness"):
        columns = {
            row["name"] for row in db.conn.execute(f"PRAGMA table_info({table})")
        }
        assert "identity_snapshot_json" in columns


# ---------------------------------------------------------------------------
# A1 — historical v16 pass attribution
# ---------------------------------------------------------------------------


def test_two_v16_passes_with_different_identities_do_not_borrow_live_identity(tmp_path):
    path = tmp_path / "v16-two-passes.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": "2026-10-01T10:10:00+00:00",
            },
            {
                "pass_id": "pass-b",
                "started_at": "2026-10-01T11:00:00+00:00",
                "completed_at": "2026-10-01T11:10:00+00:00",
            },
        ],
        identity={
            "full_identifier": "B-202",
            "normalized_identifier": "b202",
            "created_at": "2026-10-01T11:05:00+00:00",
        },
    )
    with _open_migrated(path) as db:
        _assert_snapshot_columns(db)
        historical = build_coverage_summary(db, RUN_ID, pass_id="pass-a")
        current = build_coverage_summary(db, RUN_ID, pass_id="pass-b")

    # Pass A identified A-201 in its own time; that record no longer exists, so
    # the later B-202 row must not be invented as Pass A's resolution.
    assert historical.identity_coverage["selected_pages"] == 0
    assert historical.identity_coverage["resolved_pages"] == 0
    assert historical.identity_coverage["stale_identity_pages"] == 1
    assert historical.identity_coverage["unresolved_pages"] == 1
    assert historical.status != "fully_analyzed"
    # Pass B did write the live identity, so it remains attributable.
    assert current.identity_coverage["selected_pages"] == 1
    assert current.identity_coverage["resolved_pages"] == 1
    assert current.identity_coverage["stale_identity_pages"] == 0


def test_v16_identity_in_requested_pass_window_is_attributable(tmp_path):
    path = tmp_path / "v16-legitimate.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": "2026-10-01T10:10:00+00:00",
            },
            {
                "pass_id": "pass-b",
                "status": "interrupted",
                "identity_status": "unresolved",
                "started_at": "2026-10-01T11:00:00+00:00",
                "completed_at": "2026-10-01T11:10:00+00:00",
            },
        ],
        identity={
            "full_identifier": "A-201",
            "normalized_identifier": "a201",
            "created_at": "2026-10-01T10:05:00+00:00",
        },
    )
    with _open_migrated(path) as db:
        historical = build_coverage_summary(db, RUN_ID, pass_id="pass-a")
        failed = build_coverage_summary(db, RUN_ID, pass_id="pass-b")

    assert historical.identity_coverage["selected_pages"] == 1
    assert historical.identity_coverage["resolved_pages"] == 1
    assert historical.identity_coverage["stale_identity_pages"] == 0
    assert failed.identity_coverage["selected_pages"] == 0
    assert failed.identity_coverage["stale_identity_pages"] == 1


def test_v16_missing_pass_completion_is_unproven_not_resolved(tmp_path):
    path = tmp_path / "v16-no-completion.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "status": "running",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": None,
            }
        ],
        identity={
            "full_identifier": "A-201",
            "normalized_identifier": "a201",
            "created_at": "2026-10-01T10:05:00+00:00",
        },
    )
    with _open_migrated(path) as db:
        summary = build_coverage_summary(db, RUN_ID, pass_id="pass-a")

    assert summary.identity_coverage["selected_pages"] == 0
    assert summary.identity_coverage["resolved_pages"] == 0
    assert summary.identity_coverage["stale_identity_pages"] == 1


def test_v16_missing_identity_timestamp_is_unproven_not_resolved(tmp_path):
    path = tmp_path / "v16-no-created.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": "2026-10-01T10:10:00+00:00",
            }
        ],
        identity={
            "full_identifier": "A-201",
            "normalized_identifier": "a201",
            "created_at": "",
        },
    )
    with _open_migrated(path) as db:
        summary = build_coverage_summary(db, RUN_ID, pass_id="pass-a")

    assert summary.identity_coverage["selected_pages"] == 0
    assert summary.identity_coverage["resolved_pages"] == 0
    assert summary.identity_coverage["stale_identity_pages"] == 1


def test_v16_overlapping_pass_windows_are_ambiguous(tmp_path):
    path = tmp_path / "v16-overlap.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": "2026-10-01T10:30:00+00:00",
            },
            {
                "pass_id": "pass-b",
                "started_at": "2026-10-01T10:20:00+00:00",
                "completed_at": "2026-10-01T10:40:00+00:00",
            },
        ],
        identity={
            "full_identifier": "B-202",
            "normalized_identifier": "b202",
            "created_at": "2026-10-01T10:25:00+00:00",
        },
    )
    with _open_migrated(path) as db:
        first = build_coverage_summary(db, RUN_ID, pass_id="pass-a")
        second = build_coverage_summary(db, RUN_ID, pass_id="pass-b")

    assert first.identity_coverage["selected_pages"] == 0
    assert first.identity_coverage["stale_identity_pages"] == 1
    assert second.identity_coverage["selected_pages"] == 0
    assert second.identity_coverage["stale_identity_pages"] == 1


def test_v16_to_v17_migration_preserves_historical_rows_verbatim(tmp_path):
    path = tmp_path / "v16-migrate.db"
    _make_v16_database(
        path,
        passes=[
            {
                "pass_id": "pass-a",
                "started_at": "2026-10-01T10:00:00+00:00",
                "completed_at": "2026-10-01T10:10:00+00:00",
            }
        ],
        identity={
            "full_identifier": "A-201",
            "normalized_identifier": "a201",
            "created_at": "2026-10-01T10:05:00+00:00",
        },
    )
    conn = sqlite3.connect(str(path))
    try:
        before_pass = conn.execute(
            "SELECT * FROM analysis_run_passes"
        ).fetchall()
        before_completeness = conn.execute(
            "SELECT * FROM analysis_run_pass_completeness"
        ).fetchall()
        before_identity = conn.execute(
            "SELECT full_identifier, created_at, evidence_json FROM drawing_identities"
        ).fetchall()
    finally:
        conn.close()

    with _open_migrated(path) as db:
        assert db.get_meta("schema_version") == "18"
        _assert_snapshot_columns(db)
        assert [
            tuple(row)[: len(before_pass[0])]
            for row in db.conn.execute("SELECT * FROM analysis_run_passes")
        ] == [tuple(row) for row in before_pass]
        after_completeness = db.conn.execute(
            "SELECT * FROM analysis_run_pass_completeness"
        ).fetchall()
        assert [
            tuple(row)[: len(before_completeness[0])] for row in after_completeness
        ] == [tuple(row) for row in before_completeness]
        assert all(row["identity_snapshot_json"] is None for row in after_completeness)
        assert [
            tuple(row)
            for row in db.conn.execute(
                "SELECT full_identifier, created_at, evidence_json "
                "FROM drawing_identities"
            )
        ] == [tuple(row) for row in before_identity]
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.integrity_check() == "ok"


# ---------------------------------------------------------------------------
# B1 — persisted ambiguity must override resolution
# ---------------------------------------------------------------------------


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


def _ocr_positions(number: str) -> dict[str, tuple[float, float, float, float]]:
    positions = title_positions(842.0, 1191.0, number="A-101")
    return {
        "Drawing No.": positions["Drawing No."],
        number: positions["A-101"],
    }


def _identity_row(db: Database, run_id: str):
    return db.conn.execute(
        "SELECT full_identifier, titleblock_identifier, normalized_identifier, "
        "agreement, evidence_json FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ).fetchone()


def _persisted_rows(db: Database, run_id: str, pass_id: str):
    pass_row = db.conn.execute(
        "SELECT page_status, identity_status, identity_snapshot_json, "
        "source_file_sha256 FROM analysis_run_pass_completeness "
        "WHERE analysis_run_id = ? AND pass_id = ?",
        (run_id, pass_id),
    ).fetchone()
    run_row = db.conn.execute(
        "SELECT page_status, identity_status, identity_snapshot_json, "
        "source_file_sha256 FROM analysis_run_completeness "
        "WHERE analysis_run_id = ?",
        (run_id,),
    ).fetchone()
    return pass_row, run_row


def test_admitted_native_ocr_conflict_persists_ambiguous_and_partial(tmp_path):
    pdf = _scanned_titleblock_pdf(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-conflict")
        engine = FakeOcrEngine(number="A-201", positions=_ocr_positions("A-201"))
        outcome = _controller(db, cfg, engine).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)
        row = _identity_row(db, run_id)
        evidence = json.loads(row["evidence_json"])
        summary = build_coverage_summary(
            db, run_id, pass_id=outcome.coverage_pass_id
        )

    # Persisted per-page, pass-scoped and aggregate state agree.
    assert pass_row["identity_status"] == "ambiguous"
    assert pass_row["page_status"] == "partially_analyzed"
    assert run_row["identity_status"] == "ambiguous"
    assert run_row["page_status"] == "partially_analyzed"
    assert summary.identity_coverage["ambiguous_pages"] == 1
    assert summary.identity_coverage["resolved_pages"] == 0
    assert summary.status == "partially_analyzed"
    assert outcome.coverage_status == "partially_analyzed"

    # Native authority is retained as a selection, not promoted to a fact.
    assert row["full_identifier"] == "A-101"
    assert row["titleblock_identifier"] == "A-101"
    admitted = [
        hypothesis
        for hypothesis in evidence["identifier_hypotheses"]
        if hypothesis.get("admitted")
        and str(hypothesis.get("source", "")).startswith("titleblock")
    ]
    normalized = {
        str(hypothesis["normalized"]).replace("-", "").upper()
        for hypothesis in admitted
    }
    assert normalized >= {"A101", "A201"}
    assert "A201" not in {
        row["normalized_identifier"].replace("-", "").upper(),
        str(row["titleblock_identifier"]).replace("-", "").upper(),
    }


def test_agreeing_native_ocr_titleblock_remains_resolved(tmp_path):
    pdf = _scanned_titleblock_pdf(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-agree")
        engine = FakeOcrEngine(number="A-101", positions=_ocr_positions("A-101"))
        outcome = _controller(db, cfg, engine).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)
        summary = build_coverage_summary(
            db, run_id, pass_id=outcome.coverage_pass_id
        )

    assert pass_row["identity_status"] == "resolved"
    assert pass_row["page_status"] == "fully_analyzed"
    assert run_row["identity_status"] == "resolved"
    assert run_row["page_status"] == "fully_analyzed"
    assert summary.identity_coverage["resolved_pages"] == 1
    assert summary.identity_coverage["ambiguous_pages"] == 0
    assert summary.status == "fully_analyzed"


def test_native_only_unambiguous_identity_remains_fully_analyzed(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-native")
        outcome = IndexingController(db, cfg).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)

    assert pass_row["identity_status"] == "resolved"
    assert pass_row["page_status"] == "fully_analyzed"
    assert run_row["identity_status"] == "resolved"
    assert run_row["page_status"] == "fully_analyzed"
    assert outcome.coverage_status == "fully_analyzed"


def test_filename_only_identity_remains_resolved(tmp_path):
    pdf = build_pdf(
        tmp_path / "A-101.pdf",
        native_lines=(("PLAN VIEW", 60, 100, 14), ("DIMENSIONS IN MM", 60, 124, 10)),
    )
    cfg = _config(tmp_path / "data", fusion=False)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-filename")
        outcome = IndexingController(db, cfg).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)
        row = _identity_row(db, run_id)

    assert row["full_identifier"] == "A-101"
    assert row["agreement"] == "filename_only"
    assert pass_row["identity_status"] == "resolved"
    assert pass_row["page_status"] == "fully_analyzed"
    assert run_row["identity_status"] == "resolved"
    assert outcome.coverage_status == "fully_analyzed"


def test_ocr_only_identity_with_stated_confidence_is_resolved(tmp_path):
    pdf = build_raster_only(tmp_path / "scan.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-ocr-only")
        engine = FakeOcrEngine(number="A-101", fill_body=True)
        outcome = _controller(db, cfg, engine).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)
        row = db.conn.execute(
            "SELECT full_identifier, confidence, evidence_json "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()

    evidence = json.loads(row["evidence_json"])
    assert row["full_identifier"] == "A-101"
    assert evidence["ocr_only_titleblock_identity"] is True
    assert row["confidence"] < 0.85
    assert pass_row["identity_status"] == "resolved"
    assert pass_row["page_status"] == "fully_analyzed"
    assert run_row["identity_status"] == "resolved"
    assert outcome.coverage_status == "fully_analyzed"


def test_unadmitted_ocr_body_identifier_is_not_a_titleblock_conflict(tmp_path):
    pdf = build_native_titleblock(tmp_path / "A-101.pdf", number="A-101")
    cfg = _config(tmp_path / "data", fusion=True)
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-noise")
        engine = FakeOcrEngine(body_text="See A-201")
        outcome = _controller(db, cfg, engine).index_run(run_id)
        pass_row, run_row = _persisted_rows(db, run_id, outcome.coverage_pass_id)
        summary = build_coverage_summary(
            db, run_id, pass_id=outcome.coverage_pass_id
        )

    assert pass_row["identity_status"] == "resolved"
    assert pass_row["page_status"] == "fully_analyzed"
    assert run_row["identity_status"] == "resolved"
    assert summary.identity_coverage["competing_titleblock_pages"] == 0
    assert summary.identity_coverage["ambiguous_pages"] == 0
    assert summary.identity_coverage["resolved_pages"] == 1
    assert outcome.coverage_status == "fully_analyzed"


def test_historical_pass_keeps_its_identity_after_later_conflict_pass(tmp_path):
    pdf = _scanned_titleblock_pdf(tmp_path / "A-101.pdf", number="A-101")
    native_cfg = _config(tmp_path / "data", fusion=False)
    ocr_cfg = _config(tmp_path / "data", fusion=True)
    with Database(native_cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-history")
        first = IndexingController(db, native_cfg).index_run(run_id)
        second = _controller(
            db,
            ocr_cfg,
            FakeOcrEngine(number="A-201", positions=_ocr_positions("A-201")),
        ).index_run(run_id, force=True)
        historical = build_coverage_summary(
            db, run_id, pass_id=first.coverage_pass_id
        )
        current = build_coverage_summary(
            db, run_id, pass_id=second.coverage_pass_id
        )
        first_row, _ = _persisted_rows(db, run_id, first.coverage_pass_id)
        second_row, _ = _persisted_rows(db, run_id, second.coverage_pass_id)
        row = _identity_row(db, run_id)

    assert first.coverage_pass_id != second.coverage_pass_id
    assert first_row["identity_status"] == "resolved"
    assert first_row["page_status"] == "fully_analyzed"
    assert historical.identity_coverage["resolved_pages"] == 1
    assert historical.identity_coverage["ambiguous_pages"] == 0
    assert historical.status == "fully_analyzed"
    assert second_row["identity_status"] == "ambiguous"
    assert current.identity_coverage["ambiguous_pages"] == 1
    assert current.identity_coverage["resolved_pages"] == 0
    # The later pass does not rewrite the historical identity row's selection.
    assert row["full_identifier"] == "A-101"


def test_failed_same_run_reindex_does_not_write_a_resolved_snapshot(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(tmp_path / "data")
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-b1-failed")
        first = _controller(db, cfg, FakeOcrEngine(fill_body=True)).index_run(run_id)
        failed = FailingController(db, cfg).reindex(run_id)
        first_row, _ = _persisted_rows(db, run_id, first.coverage_pass_id)
        failed_row, _ = _persisted_rows(db, run_id, failed.coverage_pass_id)
        historical = build_coverage_summary(
            db, run_id, pass_id=first.coverage_pass_id
        )
        current = build_coverage_summary(
            db, run_id, pass_id=failed.coverage_pass_id
        )

    assert first_row["identity_status"] == "resolved"
    assert first_row["identity_snapshot_json"] is not None
    assert failed_row["identity_snapshot_json"] is not None
    assert json.loads(failed_row["identity_snapshot_json"]) == {}
    assert current.identity_coverage["selected_pages"] == 0
    assert current.identity_coverage["resolved_pages"] == 0
    assert current.identity_coverage["stale_identity_pages"] == 1
    assert historical.identity_coverage["resolved_pages"] == 1
    assert historical.status == "fully_analyzed"
