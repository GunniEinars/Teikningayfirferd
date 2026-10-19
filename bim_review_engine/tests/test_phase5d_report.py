"""Phase 5D — professional Icelandic PDF review report.

These tests exercise the production report path against a real SQLite database
and real synthetic source PDFs. They assert that the report reflects persisted
data exactly, that a historical (pre-v8) database is read without migration, that
the original PDFs are never modified, and that the bridge's export guard refuses
to overwrite a registered source drawing.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

from bim_engine import drawing_evidence, report_pdf
from bim_engine.config import Config
from bim_engine.extraction import PdfInfo
from bim_engine.findings import DrawingRef, EvidenceRef, FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.identity import page_uid
from bim_engine.review_mutation import apply_review
from bim_engine.storage import Database

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
RUN = "run-1"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _make_sheet(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    for i, line in enumerate(("77031-TC-902-20000-1-10-A41", "GRUNNMYND 1:50", "Verknúmer 77031")):
        page.insert_text((40, 60 + i * 30), line, fontsize=12)
    doc.save(str(path))
    doc.close()


def _make_env(tmp_path: Path):
    cfg = Config(data_dir=tmp_path / "data", source_root=tmp_path / "src")
    cfg.ensure_dirs()
    src = tmp_path / "src"
    src.mkdir(parents=True, exist_ok=True)
    sheet = src / "sheet.pdf"
    _make_sheet(sheet)
    sha = _sha256_file(sheet)
    size = sheet.stat().st_size
    db = Database(cfg.db_path)
    db.init_schema()
    db.create_run(run_id=RUN, source_root=str(src), engine_version="test", min_native_text_chars=20)
    info = PdfInfo(valid=True, page_count=1, metadata={"format": "PDF 1.7"},
                   is_pdf=True, is_encrypted=False, needs_pass=False)
    db.upsert_source_file(sha, size, info, "valid")
    puid = page_uid(sha, 0)
    db.ensure_page(puid, sha, 0)
    rfid = db.add_run_file(RUN, "sheet.pdf", sha, size, 0.0, 1, "extracted")
    db.add_run_page(RUN, rfid, puid, 0, "extracted")
    return db, cfg, src, sheet, puid


def _detection(db: Database, detection_id: str) -> None:
    FindingsStore(db).create_detection(detection_id, RUN, "3.0.0", "test", 3, "mf", "dg")


def _finding(
    db: Database,
    seed: str,
    detection_id: str,
    *,
    review_status: str | None = None,
    note: str | None = None,
    evidence: list[EvidenceRef] | None = None,
    drawings: list[DrawingRef] | None = None,
    title: str = "Titill",
    summary: str = "Samantekt",
    detail: str = "Nákvæm lýsing",
) -> int:
    store = FindingsStore(db)
    cand = FindingCandidate(
        rule_id="R-MARKER", rule_version="3.0.0",
        category="conflicting_marker_target", confidence="possible_inconsistency",
        severity="inquiry", title_is=title, summary_is=summary, detail_is=detail,
        fingerprint_seed=(seed,), evidence=evidence or [], drawings=drawings or [],
    )
    fid, _ = store.upsert_finding(RUN, detection_id, "3.0.0", cand)
    if review_status:
        apply_review(db, run_id=RUN, finding_kind="phase3_finding", finding_id=fid,
                     new_status=review_status, note=note, reviewed_by="Prófari")
    return fid


def _populated_db(tmp_path: Path):
    db, cfg, src, sheet, puid = _make_env(tmp_path)
    # d1 detects the stale finding; d2 is the latest detection.
    _detection(db, "det-1")
    _detection(db, "det-2")
    stale = _finding(db, "stale", "det-1", review_status="accepted", note="Staðfest áður")
    accepted = _finding(db, "accepted", "det-2", review_status="accepted",
                        note="Samþykkt: íslenskir stafir áðæöþ")
    rejected = _finding(db, "rejected", "det-2", review_status="rejected", note="Ekki villa")
    deferred = _finding(db, "deferred", "det-2", review_status="deferred", note="Frestað")
    resolved = _finding(db, "resolved", "det-2", review_status="resolved", note="Leyst")
    unreviewed = _finding(db, "unreviewed", "det-2")
    return db, cfg, src, sheet, puid, {
        "stale": stale, "accepted": accepted, "rejected": rejected,
        "deferred": deferred, "resolved": resolved, "unreviewed": unreviewed,
    }


def _pdf_text(path: Path) -> str:
    doc = fitz.open(path)
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def test_collect_matches_persisted_buckets_and_text(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    try:
        data = report_pdf.collect_report_data(db, RUN, report_pdf.ReportOptions(scope="all"))
    finally:
        db.close()

    groups = data["groups"]
    assert len(groups["confirmed"]) == 1
    assert len(groups["investigation"]) == 1
    assert len(groups["unreviewed"]) == 1
    assert len(groups["rejected"]) == 2  # rejected + resolved
    assert len(groups["stale"]) == 1

    by_id = {g["finding_id"]: g for key in report_pdf.GROUP_ORDER for g in groups[key]}
    # The stale finding is grouped as stale even though a human accepted it.
    assert by_id[ids["stale"]]["group"] == "stale"
    assert by_id[ids["stale"]]["machine_stale"] is True
    assert by_id[ids["stale"]]["review_status"] == "accepted"
    # Notes round-trip exactly, including Icelandic characters.
    assert by_id[ids["accepted"]]["review_note"] == "Samþykkt: íslenskir stafir áðæöþ"
    # Original AI text is never rewritten.
    assert by_id[ids["accepted"]]["title_is"] == "Titill"
    assert by_id[ids["accepted"]]["summary_is"] == "Samantekt"
    assert by_id[ids["accepted"]]["detail_is"] == "Nákvæm lýsing"
    # Authoritative counts equal the raw database.
    assert data["counts"]["total"] == 6
    assert len(data["included"]) == 6  # scope "all"


def test_default_scope_includes_only_confirmed(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    try:
        data = report_pdf.collect_report_data(db, RUN, report_pdf.ReportOptions())
    finally:
        db.close()
    assert [g["group"] for g in data["included"]] == ["confirmed"]


def test_pdf_export_does_not_migrate_or_touch_sources(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "out" / "report.pdf"
    before_schema = db.conn.execute(
        "SELECT value FROM meta WHERE key='schema_version'"
    ).fetchone()[0]
    before_user = db.conn.execute("PRAGMA user_version").fetchone()[0]
    before_tables = {r[0] for r in db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    before_src_sha = _sha256_file(sheet)
    try:
        res = report_pdf.build_review_report_pdf(
            db, RUN, options=report_pdf.ReportOptions(scope="all"), output_path=out
        )
    finally:
        db.close()
    assert out.is_file() and out.stat().st_size > 0
    assert res.page_count >= 1
    assert res.sha256 == hashlib.sha256(out.read_bytes()).hexdigest()
    assert _sha256_file(sheet) == before_src_sha  # original untouched
    # No migration: schema version, user_version and table set are unchanged.
    db2 = Database.open_readonly(cfg.db_path)
    try:
        assert db2.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == before_schema
        assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == before_user
        assert {r[0] for r in db2.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")} == before_tables
    finally:
        db2.close()


def test_pdf_contains_icelandic_and_page_numbers(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "report.pdf"
    try:
        res = report_pdf.build_review_report_pdf(
            db, RUN, options=report_pdf.ReportOptions(scope="all"), output_path=out
        )
    finally:
        db.close()
    doc = fitz.open(out)
    try:
        pages = doc.page_count
        assert pages >= 1
        for i in range(pages):
            assert f"Bls. {i + 1} af {pages}" in doc[i].get_text()
        assert "TEIKNINGAYFIRFER" in doc[0].get_text()
        assert "GREINARGER" in doc[0].get_text()
    finally:
        doc.close()
    assert res.page_count == pages


def test_v7_without_review_events_reports_honestly(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    # Simulate a historical (pre-v8) database: no review_events table, v7 marker.
    with db.transaction() as cur:
        cur.execute("DROP TABLE IF EXISTS review_events")
        cur.execute("UPDATE meta SET value='7' WHERE key='schema_version'")
    out = tmp_path / "v7.pdf"
    try:
        data = report_pdf.collect_report_data(
            db, RUN, report_pdf.ReportOptions(scope="all", include_history=True)
        )
        assert data["review_history"]["audit_events_available"] is False
        assert all(not v for v in data["history_by_key"].values())
        res = report_pdf.build_review_report_pdf(
            db, RUN,
            options=report_pdf.ReportOptions(scope="all", include_history=True),
            output_path=out,
        )
    finally:
        db.close()
    assert res.page_count >= 1
    text = _pdf_text(out)
    assert "Söguskrá er ekki tiltæk" in text
    # No migration: the table is still absent and the version is still 7.
    db2 = Database.open_readonly(cfg.db_path)
    try:
        tables = {r[0] for r in db2.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "review_events" not in tables
        assert db2.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == "7"
    finally:
        db2.close()


def test_evidence_exact_sheet_only_and_approximate(tmp_path):
    db, cfg, src, sheet, puid = _make_env(tmp_path)
    _detection(db, "det-1")
    # Two source anchors (one exact) and one target with no coordinates.
    evidence = [
        EvidenceRef(side="source", role="source", anchor_text="A41",
                    page_uid=puid, rel_path="sheet.pdf",
                    x0=40, y0=40, x1=180, y1=62, target_identifier="A41", ordinal=0),
        EvidenceRef(side="source", role="source", anchor_text="A42",
                    page_uid=puid, rel_path="sheet.pdf",
                    x0=200, y0=100, x1=320, y1=120, target_identifier="A42", ordinal=1),
        EvidenceRef(side="target", role="target", anchor_text="B41",
                    page_uid=puid, rel_path="sheet.pdf", target_identifier="B41", ordinal=2),
    ]
    fid = _finding(db, "ev", "det-1", evidence=evidence)
    before_src_sha = _sha256_file(sheet)
    try:
        doc = drawing_evidence.build_finding_evidence(db, RUN, fid)
        sides = doc["source_locations"]
        assert len(sides) == 2  # multiple anchors preserved
        assert sides[0]["location"]["status"] == "exact"
        target = doc["target_locations"][0]
        assert target["location"]["status"] == "sheet_only"

        renderer = report_pdf._EvidenceRenderer(db, RUN, report_pdf.ReportOptions())
        try:
            exact = renderer.render_side(sides[0])
            assert exact is not None
            assert exact["rendered"].image_bytes[:4] == b"\x89PNG"
            sheet_only = renderer.render_side(target)
            assert sheet_only is None
            # Point-only approximate location renders via the crosshair path.
            approx = dict(sides[0])
            approx["location"] = dict(sides[0]["location"])
            approx["location"].update({"status": "approximate", "rect": None,
                                       "point": {"x": 100.0, "y": 100.0}})
            assert renderer.render_side(approx) is not None
        finally:
            renderer.close()
    finally:
        db.close()
    assert _sha256_file(sheet) == before_src_sha  # original untouched


def test_many_findings_paginate(tmp_path):
    db, cfg, src, sheet, puid = _make_env(tmp_path)
    _detection(db, "det-1")
    for i in range(40):
        _finding(db, f"seed-{i}", "det-1", review_status="accepted", note=f"Skýring {i}")
    out = tmp_path / "long.pdf"
    try:
        res = report_pdf.build_review_report_pdf(
            db, RUN, options=report_pdf.ReportOptions(scope="all", include_evidence=False),
            output_path=out,
        )
    finally:
        db.close()
    assert res.included_findings == 40
    assert res.page_count > 1  # automatic page breaks


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def test_bridge_report_and_overwrite_guard(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    db.close()
    data_dir = str(cfg.data_dir)
    out = tmp_path / "bridge.pdf"
    res = _run_bridge("review-report", "--data-dir", data_dir, "--run-id", RUN,
                      "--out", str(out), "--scope", "all",
                      "--project-name", "Prófverkefni", "--project-number", "77031")
    assert res["ok"] is True, res
    assert out.is_file()
    assert res["data"]["page_count"] >= 1

    # Exporting over a registered source drawing is refused and the source is
    # left byte-identical.
    before = _sha256_file(sheet)
    refused = _run_bridge("review-report", "--data-dir", data_dir, "--run-id", RUN,
                          "--out", str(sheet), "--scope", "all")
    assert refused["ok"] is False
    assert "upprunalega teikningu" in refused["error"]
    assert _sha256_file(sheet) == before
