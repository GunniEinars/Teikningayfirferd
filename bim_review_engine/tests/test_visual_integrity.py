"""Phase 4 data-integrity and protected-file tests.

Proves that a complete offline visual pass cannot alter the protected historical
artifacts, the Phase 1-3 rows, or a human review status on a deterministic
finding.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from bim_engine.config import Config
from bim_engine.constants import VIS_PHASE_DISCOVERY
from bim_engine.detection import DetectionController
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

PROJECT_ROOT = Path(__file__).resolve().parents[2]
A41 = "77031-TC-902-20000-1-10-A41"
MISSING = "77031-TC-902-20200-3-10-001"

RESPONSE = {
    "observations": [],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Tilvísun sem finnst ekki.", "evidence_text": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "confidence": "medium", "requires_further_inspection": True}
    ],
    "markers": [], "regions_requiring_deeper_inspection": [],
}


def _protected_files():
    # Sanitized baseline note: the original client-specific review artifacts
    # (a review ledger, a dashboard data export and the client reviewer agent)
    # were removed from the published history. This guard now protects the frozen
    # evaluation snapshots, which an offline visual pass must never touch.
    return [
        PROJECT_ROOT / "snapshots" / "phase5f" / "phase5f-deterministic-results.json",
        PROJECT_ROOT / "snapshots" / "phase5g" / "phase5g-live-vision.json",
        PROJECT_ROOT / "snapshots" / "phase5h" / "phase5h-baseline-manifest.json",
        PROJECT_ROOT / "snapshots" / "phase5i" / "phase5i-integrity.json",
    ]


def _sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def test_visual_pass_does_not_touch_protected_files(tmp_path):
    before = {str(p): _sha(p) for p in _protected_files()}

    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(A41)
              + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-int")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    DetectionController(db, cfg).detect(run_id)

    vcfg = VisionConfig(provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000, authorized=True, adaptive_tiling=False)
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=ScriptedVisionProvider(
                              responses={f"page_overview:{mapping['plan.pdf']}": RESPONSE}))
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == "completed"
    db.close()

    after = {str(p): _sha(p) for p in _protected_files()}
    assert before == after, "protected historical artifacts must not change"


def test_offline_visual_pass_preserves_phase123_rows_and_review(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(A41)
              + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-int2")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    DetectionController(db, cfg).detect(run_id)

    fstore = FindingsStore(db)
    finding = fstore.list_findings(run_id)[0]
    fid = int(finding["finding_id"])
    fstore.set_review_status(fid, "accepted", note="staðfest")

    spans_before = db.conn.execute("SELECT COUNT(*) c FROM text_spans").fetchone()["c"]
    markers_before = db.conn.execute("SELECT COUNT(*) c FROM markers").fetchone()["c"]
    refs_before = db.conn.execute('SELECT COUNT(*) c FROM "references"').fetchone()["c"]
    findings_before = db.conn.execute("SELECT COUNT(*) c FROM findings").fetchone()["c"]
    fingerprint_before = finding["finding_fingerprint"]

    vcfg = VisionConfig(provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000, authorized=True, adaptive_tiling=False)
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=ScriptedVisionProvider(
                              responses={f"page_overview:{mapping['plan.pdf']}": RESPONSE}))
    vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    assert db.conn.execute("SELECT COUNT(*) c FROM text_spans").fetchone()["c"] == spans_before
    assert db.conn.execute("SELECT COUNT(*) c FROM markers").fetchone()["c"] == markers_before
    assert db.conn.execute('SELECT COUNT(*) c FROM "references"').fetchone()["c"] == refs_before
    assert db.conn.execute("SELECT COUNT(*) c FROM findings").fetchone()["c"] == findings_before
    after = fstore.get_finding(fid)
    assert after["review_status"] == "accepted"
    assert after["finding_fingerprint"] == fingerprint_before
    db.close()


def test_adaptive_visual_pass_preserves_rows_and_protected_files(tmp_path):
    """The default adaptive (tiled) pass must also be non-destructive."""
    before = {str(p): _sha(p) for p in _protected_files()}

    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(A41)
              + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-int-adapt")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    DetectionController(db, cfg).detect(run_id)

    fstore = FindingsStore(db)
    finding = fstore.list_findings(run_id)[0]
    fid = int(finding["finding_id"])
    fstore.set_review_status(fid, "accepted", note="staðfest")
    spans_before = db.conn.execute("SELECT COUNT(*) c FROM text_spans").fetchone()["c"]
    findings_before = db.conn.execute("SELECT COUNT(*) c FROM findings").fetchone()["c"]

    # Default adaptive path (adaptive_tiling not disabled) renders overview+tiles.
    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0,
                        max_pixels=8_000_000, authorized=True)
    assert vcfg.adaptive_tiling is True
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": RESPONSE, "tile": RESPONSE}))
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.tasks_completed >= 2  # overview plus at least one tile

    assert db.conn.execute("SELECT COUNT(*) c FROM text_spans").fetchone()["c"] == spans_before
    assert db.conn.execute("SELECT COUNT(*) c FROM findings").fetchone()["c"] == findings_before
    after = fstore.get_finding(fid)
    assert after["review_status"] == "accepted"
    db.close()

    assert {str(p): _sha(p) for p in _protected_files()} == before

