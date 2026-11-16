"""EV-15B-8D: page-local guard for an OCR-read sheet number that is the page's own OCR-read project number.

Synthetic pages only. The rule never fires on native numbers, never compares pages, and a rejection
only blanks the effective view (the identifier columns stay as extracted).
"""

from __future__ import annotations

import json

from bim_engine import identity_guard
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import seed_run, title_block_spans


def _indexed(make_config, run_id, numbers):
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    pages = [{"rel_path": f"s{i}.pdf", "spans": title_block_spans(number)} for i, number in enumerate(numbers)]
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev15b8d")
    IndexingController(db, cfg).index_run(run_id)
    return db, run_id, [mapping[key] for key in sorted(mapping)]


def _make_ocr(db, run_id, uid, number, project=None):
    row = db.conn.execute(
        "SELECT identity_id, evidence_json FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    evidence = json.loads(row["evidence_json"] or "{}")
    evidence["titleblock_evidence_origin"] = "ocr"
    evidence["ocr_only_titleblock_identity"] = True
    with db.conn:
        db.conn.execute(
            "UPDATE drawing_identities SET full_identifier = ?, titleblock_identifier = ?, "
            "identifier_source = 'titleblock', evidence_json = ? WHERE identity_id = ?",
            (number, number, json.dumps(evidence), row["identity_id"]),
        )
        db.conn.execute("DELETE FROM titleblock_fields WHERE run_id = ? AND page_uid = ? AND field_key = 'project_number'", (run_id, uid))
        if project is not None:
            db.conn.execute(
                "INSERT INTO titleblock_fields (run_id, page_uid, identity_id, field_key, field_value, method, field_key_hash) "
                "VALUES (?, ?, ?, 'project_number', ?, 'titleblock_label_slot', 'pn')",
                (run_id, uid, row["identity_id"], project),
            )


def test_ocr_number_equal_to_own_project_field_is_rejected(make_config):
    db, run_id, uids = _indexed(make_config, "run-8d-eq", ["A-101"])
    _make_ocr(db, run_id, uids[0], "1280863", "1280863")
    assert identity_guard.compute_rejections(db.conn, run_id) == {uids[0]: identity_guard.REASON_OCR_PROJECT_FIELD}
    identity_guard.annotate(db.conn, run_id)
    row = db.conn.execute("SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)).fetchone()
    assert row["full_identifier"] == "1280863"  # column unchanged
    assert identity_guard.effective_identity(row)["full_identifier"] is None


def test_formatting_differences_still_match(make_config):
    db, run_id, uids = _indexed(make_config, "run-8d-fmt", ["A-101"])
    _make_ocr(db, run_id, uids[0], "HO-1904", "ho 1904")
    assert uids[0] in identity_guard.compute_rejections(db.conn, run_id)


def test_ocr_number_different_from_project_is_kept(make_config):
    db, run_id, uids = _indexed(make_config, "run-8d-ne", ["A-101"])
    _make_ocr(db, run_id, uids[0], "A-101", "1280863")
    assert identity_guard.compute_rejections(db.conn, run_id) == {}


def test_ocr_number_without_a_project_field_is_kept(make_config):
    db, run_id, uids = _indexed(make_config, "run-8d-none", ["A-101"])
    _make_ocr(db, run_id, uids[0], "1280863", None)
    assert identity_guard.compute_rejections(db.conn, run_id) == {}


def test_native_number_equal_to_project_field_is_not_touched_by_this_rule(make_config):
    """A native number is judged only by the sealed native reader, never by the OCR rule."""
    db, run_id, uids = _indexed(make_config, "run-8d-native", ["A-101"])
    with db.conn:
        db.conn.execute(
            "INSERT INTO titleblock_fields (run_id, page_uid, field_key, field_value, method, field_key_hash) "
            "VALUES (?, ?, 'project_number', 'A-101', 'titleblock_label_slot', 'pn')",
            (run_id, uids[0]),
        )
    reasons = set(identity_guard.compute_rejections(db.conn, run_id).values())
    assert identity_guard.REASON_OCR_PROJECT_FIELD not in reasons


def test_same_ocr_number_on_other_pages_is_not_rejected(make_config):
    """No cross-page rule: identical sheet numbers on two pages stay visible for the duplicate-number rule."""
    db, run_id, uids = _indexed(make_config, "run-8d-dup", ["A-101", "A-102"])
    for uid in uids:
        _make_ocr(db, run_id, uid, "S-7", "9999")
    assert identity_guard.compute_rejections(db.conn, run_id) == {}
