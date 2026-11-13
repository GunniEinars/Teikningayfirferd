"""EV-5A unit tests: value-free selection, scoring, causes and privacy.

Synthetic data only. No real drawing, no installed database, no production
write.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev5a_recall_matrix as ev5a  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

REPO = Path(__file__).resolve().parents[3]


def _site(family: str, page_uid: str, old_text: str, new_text: str) -> ev5a.Site:
    return ev5a.Site(
        class_name="C1_duplicate_drawing_number",
        family=family,
        page_uid=page_uid,
        page_index=0,
        rel_path=f"{family}.pdf",
        bbox=(10.0, 10.0, 40.0, 20.0),
        old_text=old_text,
        new_text=new_text,
    )


def _fake_family(root: Path, family: str, pages: int) -> dict:
    data_root = root / family / "data"
    data_root.mkdir(parents=True)
    db_path = data_root / ev5a.DB_FILENAME
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE runs (run_id TEXT PRIMARY KEY, created_at TEXT)")
        conn.execute(
            "CREATE TABLE run_files (run_file_id INTEGER PRIMARY KEY, run_id TEXT, rel_path TEXT)"
        )
        conn.execute(
            "CREATE TABLE run_pages (page_uid TEXT, run_id TEXT, run_file_id INTEGER, page_index INTEGER)"
        )
        conn.execute("INSERT INTO runs VALUES ('run-1', '2026-01-01T00:00:00Z')")
        conn.commit()
    finally:
        conn.close()
    return {
        "family": family,
        "indexed": 1,
        "data_root": str(data_root),
        "pdf": {"pages": pages, "native_pages": pages},
    }


def test_selection_order_is_value_free(tmp_path, monkeypatch):
    """The family order depends on page count and site count, never on values."""

    entries = [
        _fake_family(tmp_path, "fam-a", 10),
        _fake_family(tmp_path, "fam-b", 5),
    ]
    monkeypatch.setattr(ev5a, "native_entries", lambda: [(e["family"], e) for e in entries])
    monkeypatch.setattr(
        ev5a,
        "CLASSES",
        {"C1_duplicate_drawing_number": {"label": "duplicate", "expected": ("R-E1",)}},
    )

    def builder(db, run_id, family, pages):
        # The printed values differ between the two orders; the selection key
        # must ignore them.
        if family == "fam-a":
            return [_site(family, "a1", "1111", "2222"), _site(family, "a2", "3333", "4444")]
        return [_site(family, "b1", "9999", "8888"), _site(family, "b2", "7777", "6666")]

    monkeypatch.setattr(ev5a, "SITE_BUILDERS", {"C1_duplicate_drawing_number": builder})
    candidates, _counts = ev5a.candidate_sites()
    assert [family for family, _ in candidates["C1_duplicate_drawing_number"]] == [
        "fam-b",
        "fam-a",
    ]


def _signals(findings):
    return {"findings": findings, "visual": [], "comparisons": []}


def test_planted_duplicate_is_caught_expected():
    site = _site("set-test", "page-old", "1111", "2222")
    identity = _signals(
        [
            {
                "fingerprint": "baseline",
                "rule_id": "R-E1",
                "pages": {"page-old"},
                "boxes": [],
                "points": [],
            }
        ]
    )
    mutated = _signals(
        identity["findings"]
        + [
            {
                "fingerprint": "new-duplicate",
                "rule_id": "R-E1",
                "pages": {"page-new"},
                "boxes": [],
                "points": [],
            }
        ]
    )
    records, side_effects = ev5a.score_batch(
        [site],
        mutated,
        identity,
        {("set-test.pdf", 0): "page-new"},
        None,
        "run",
    )
    assert records[0]["status"] == "caught_expected"
    assert records[0]["caught_by"] == "R-E1"
    assert side_effects == 0


def test_unplanted_control_scores_zero():
    identity = _signals(
        [
            {
                "fingerprint": "baseline",
                "rule_id": "R-E1",
                "pages": {"page-old"},
                "boxes": [],
                "points": [],
            }
        ]
    )
    assert ev5a.new_signals(identity, identity) == []
    records, side_effects = ev5a.score_batch([], identity, identity, {}, None, "run")
    assert records == []
    assert side_effects == 0


def test_unseen_plant_is_missed_not_extracted(tmp_path):
    db_path = tmp_path / "synthetic.sqlite3"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "CREATE TABLE text_spans (page_uid TEXT, block_no INTEGER, line_no INTEGER, "
            "span_no INTEGER, text TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL, "
            "origin_x REAL, origin_y REAL, font TEXT, size REAL, flags INTEGER, "
            "color INTEGER, ascender REAL, descender REAL, direction_x REAL, "
            "direction_y REAL, bidi INTEGER, char_count INTEGER)"
        )
        conn.execute(
            "INSERT INTO text_spans VALUES ('p',0,0,0,'unrelated',0,0,1,1,0,0,'helv',"
            "10,0,0,0,0,1,0,0,0)"
        )
        conn.commit()
    finally:
        conn.close()
    db = Database.open_readonly(db_path)
    try:
        site = ev5a.Site(
            class_name="C1_duplicate_drawing_number",
            family="set-test",
            page_uid="p",
            page_index=0,
            rel_path="set-test.pdf",
            bbox=(100.0, 100.0, 120.0, 110.0),
            old_text="1111",
            new_text="2222",
        )
        assert ev5a.classify_miss(site, db, "run", "p") == "not_extracted"
    finally:
        db.close()


def test_results_privacy_scan():
    results = json.loads((REPO / "snapshots" / "ev1" / "results_5a.json").read_text(encoding="utf-8"))
    assert ev5a.privacy_violations(results) == []

    assert ev5a.privacy_violations({"rel_path": "x.pdf"})
    assert ev5a.privacy_violations({"families": [{"family": r"C:\client\x.pdf"}]})
    assert ev5a.privacy_violations({"note": "static prose"}) == []
    assert ev5a.privacy_violations({"families": [{"family": "set-b"}]}) == []
