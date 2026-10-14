"""Tests for SQLite storage: schema, identities, transactions, retrieval."""

from __future__ import annotations

from bim_engine.constants import SCHEMA_VERSION
from bim_engine.extraction import PdfInfo, TextBlock, TextLine, TextSpan
from bim_engine.identity import page_uid
from bim_engine.storage import Database


def _seed_source(db: Database, sha: str = "a" * 64, page: str = "p" * 64) -> None:
    info = PdfInfo(
        valid=True,
        page_count=1,
        metadata={"format": "PDF 1.4", "title": "T"},
        is_pdf=True,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(sha, 1234, info, "valid")
    db.ensure_page(page, sha, 0)


def _sample_rows():
    block = TextBlock(block_no=0, block_type=0, x0=1, y0=2, x1=100, y1=20)
    line = TextLine(
        block_no=0, line_no=0, x0=1, y0=2, x1=100, y1=20, span_count=1,
        wmode=0, direction_x=1.0, direction_y=0.0,
    )
    span = TextSpan(
        block_no=0, line_no=0, span_no=0, text="GRUNNMYND", x0=1, y0=2, x1=100, y1=20,
        origin_x=2, origin_y=18, font="Arial", size=12.0, flags=4, color=0,
        ascender=0.9, descender=-0.2, direction_x=1.0, direction_y=0.0, bidi=0,
        char_count=9,
    )
    return [block], [line], [span]


def _geometry():
    return {
        "width_pt": 595.0, "height_pt": 842.0,
        "mediabox": (0, 0, 595, 842), "cropbox": (0, 0, 595, 842),
        "rect": (0, 0, 595, 842), "rotation": 0,
        "char_count": 9, "text_block_count": 1, "text_line_count": 1,
        "span_count": 1, "image_block_count": 0,
    }


def test_schema_version_recorded(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"


def test_page_identity_is_stable():
    assert page_uid("abc", 0) == page_uid("abc", 0)
    assert page_uid("abc", 0) != page_uid("abc", 1)
    assert page_uid("abc", 0) != page_uid("abd", 0)
    assert len(page_uid("abc", 0)) == 64


def test_save_and_retrieve_spans(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed_source(db)
        blocks, lines, spans = _sample_rows()
        db.save_page_extraction(
            "p" * 64, _geometry(), "extracted", False, [], blocks, lines, spans, 5
        )
        page = db.get_page("p" * 64)
        assert page["extraction_status"] == "extracted"
        assert page["span_count"] == 1
        assert page["width_pt"] == 595.0
        rows = db.get_spans("p" * 64)
        assert len(rows) == 1
        assert rows[0]["text"] == "GRUNNMYND"
        assert (rows[0]["x0"], rows[0]["y0"]) == (1.0, 2.0)
        assert rows[0]["font"] == "Arial"


def test_save_is_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed_source(db)
        blocks, lines, spans = _sample_rows()
        for _ in range(3):
            db.save_page_extraction(
                "p" * 64, _geometry(), "extracted", False, [], blocks, lines, spans, 5
            )
        assert len(db.get_spans("p" * 64)) == 1  # no duplication


def test_foreign_keys_enforced(make_config):
    import sqlite3

    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        raised = False
        try:
            with db.transaction() as cur:
                cur.execute(
                    "INSERT INTO run_pages (run_id, run_file_id, page_uid, page_index, status)"
                    " VALUES ('nope', 1, 'nope', 0, 'pending')"
                )
        except sqlite3.IntegrityError:
            raised = True
        assert raised
    finally:
        db.close()


def test_source_file_metadata_roundtrip(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed_source(db)
        row = db.get_source_file("a" * 64)
        assert row["size_bytes"] == 1234
        assert row["validation_status"] == "valid"
        assert row["pdf_format"] == "PDF 1.4"
