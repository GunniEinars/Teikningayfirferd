"""Phase 4E.4 §4–§6 contracts: evidence locator, safe resolver, review contract.

Offline; no live API call, no real drawing. Uses the production persistence and
controller paths.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.drawing_evidence import (
    CONTRACT_VERSION as EVIDENCE_VERSION,
    STATUS_APPROXIMATE,
    STATUS_EXACT,
    STATUS_SHEET_ONLY,
    build_evidence_document,
    build_finding_evidence,
    build_visual_finding_evidence,
)
from bim_engine.findings import DrawingRef, EvidenceRef, FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.project_files import (
    IdentityMismatchError,
    STATUS_MISMATCH,
    STATUS_MISSING,
    STATUS_REJECTED,
    STATUS_RELINKED,
    STATUS_RESOLVED,
    UnauthorizedPathError,
    UnregisteredFileError,
    authorized_root,
    normalize_relative,
    relink_source,
    resolve_in_project,
    resolve_source,
    scan_for_identity,
)
from bim_engine.review_contract import CONTRACT_VERSION as REVIEW_VERSION, build_review_contract
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
MISSING = "77031-TC-902-20200-3-10-001"

DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "evidence_text": "bubble with number 1", "confidence": "high",
         "requires_further_inspection": False},
    ],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Merki vísar á teikningu sem ekki er í safninu.",
         "evidence_text": "SNIÐ 1 -> 20200 sem ekki er í safninu", "target_identifier": MISSING,
         "image_x": 100, "image_y": 100, "confidence": "medium",
         "requires_further_inspection": False},
    ],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
}


# ---------------------------------------------------------------------------
# §5 — safe local project-file resolution
# ---------------------------------------------------------------------------


def _seed_file_run(tmp_path, run_id="run-resolve"):
    """A run with a real on-disk PDF whose recorded hash/size match the file."""
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    # Correct the synthetic size metadata to the real file size (what real
    # ingestion records), so identity verification can exercise the size check.
    for rel in ("plan.pdf", "elev.pdf"):
        real = (Path(src) / rel).stat().st_size
        with db.transaction() as cur:
            cur.execute(
                "UPDATE run_files SET size_bytes = ? WHERE run_id = ? AND rel_path = ?",
                (real, run_id, rel),
            )
    return db, cfg, run_id, mapping, Path(src)


def test_normalize_relative_rejects_unsafe_forms():
    for bad in ["..\\..\\Windows\\System32\\config", "../etc/passwd",
                "C:\\Windows\\notepad.exe", "/etc/passwd", "\\\\server\\share\\x.pdf",
                "sub/../ok.pdf"]:
        with pytest.raises(UnauthorizedPathError):
            normalize_relative(bad)
    assert normalize_relative("a\\b\\c.pdf") == str(Path("a/b/c.pdf"))
    assert normalize_relative(".") == "."


def test_resolve_in_project_blocks_traversal(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "ok.pdf").write_bytes(b"x")
    with pytest.raises(UnauthorizedPathError):
        resolve_in_project(root, "..\\secret.txt")
    with pytest.raises(UnauthorizedPathError):
        resolve_in_project(root, str(tmp_path / "elsewhere.txt"))
    assert resolve_in_project(root, "ok.pdf").name == "ok.pdf"


def test_resolve_source_success_and_rejections(tmp_path):
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path)
    ok = resolve_source(db, run_id, "plan.pdf")
    assert ok.status == STATUS_RESOLVED and ok.ok
    assert ok.sha256 == db.get_run_file_by_path(run_id, "plan.pdf")["sha256"]
    # A model-supplied absolute path is refused before any filesystem access.
    absolute = resolve_source(db, run_id, str(src / "plan.pdf"))
    assert absolute.status == STATUS_REJECTED
    # Traversal is refused.
    assert resolve_source(db, run_id, "..\\elev.pdf").status == STATUS_REJECTED
    # An unregistered relative path is refused even though it is inside the root.
    with pytest.raises(UnregisteredFileError):
        resolve_source(db, run_id, "not_registered.pdf")
    db.close()


def test_resolve_source_resolves_registered_file_in_subfolder(tmp_path):
    """Discovery registers forward-slash paths; resolution must find them on every OS."""
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, run_id="run-resolve-sub")
    (src / "sub" / "deep").mkdir(parents=True)
    (src / "plan.pdf").replace(src / "sub" / "deep" / "plan.pdf")
    with db.transaction() as cur:
        cur.execute(
            "UPDATE run_files SET rel_path = ? WHERE run_id = ? AND rel_path = ?",
            ("sub/deep/plan.pdf", run_id, "plan.pdf"),
        )
    for form in ("sub/deep/plan.pdf", "sub\\deep\\plan.pdf"):
        got = resolve_source(db, run_id, form)
        assert got.status == STATUS_RESOLVED and got.ok, (form, got.status, got.detail)
    db.close()


def test_resolve_source_detects_missing_and_changed_files(tmp_path):
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, run_id="run-resolve-2")
    (src / "plan.pdf").write_bytes(b"tampered content that changes the hash entirely")
    changed = resolve_source(db, run_id, "plan.pdf")
    assert changed.status == STATUS_MISMATCH and not changed.ok
    (src / "elev.pdf").unlink()
    gone = resolve_source(db, run_id, "elev.pdf")
    assert gone.status == STATUS_MISSING
    db.close()


def test_relink_requires_authorized_root_and_matching_identity(tmp_path):
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, run_id="run-relink")
    original = (src / "plan.pdf").read_bytes()
    # A user-directed move inside the authorized root, with matching bytes.
    moved = src / "archive" / "moved.pdf"
    moved.parent.mkdir()
    moved.write_bytes(original)
    (src / "plan.pdf").unlink()
    res = relink_source(db, run_id, "plan.pdf", moved)
    assert res.status == STATUS_RELINKED and res.ok
    # Relink target outside the authorized root is refused.
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "plan.pdf").write_bytes(original)
    res_out = relink_source(db, run_id, "plan.pdf", outside / "plan.pdf")
    assert res_out.status == STATUS_REJECTED
    # Relink target with different bytes is refused.
    (outside / "plan.pdf").write_bytes(b"different")
    res_bad = relink_source(db, run_id, "plan.pdf", outside / "plan.pdf")
    assert res_bad.status == STATUS_REJECTED  # outside root still rejected first
    # Inside root but wrong bytes -> mismatch.
    wrong = src / "wrong.pdf"
    wrong.write_bytes(b"different bytes")
    res_wrong = relink_source(db, run_id, "plan.pdf", wrong)
    assert res_wrong.status == STATUS_MISMATCH
    # A verified relink is auditable.
    assert any(e["kind"] == "source_relinked" for e in db.get_events(run_id))
    db.close()


def test_scan_for_identity_finds_a_moved_file(tmp_path):
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, run_id="run-scan")
    sha = db.get_run_file_by_path(run_id, "plan.pdf")["sha256"]
    archive = tmp_path / "archive"
    archive.mkdir()
    shutil.copy2(src / "plan.pdf", archive / "found.pdf")
    found = scan_for_identity(tmp_path, sha)
    assert found is not None and Path(found).name == "found.pdf"
    assert scan_for_identity(tmp_path, "0" * 64) is None
    db.close()


def test_verify_identity_raises_on_mismatch(tmp_path):
    from bim_engine.project_files import verify_identity

    p = tmp_path / "a.bin"
    p.write_bytes(b"abc")
    with pytest.raises(IdentityMismatchError):
        verify_identity(p, "deadbeef", expected_size=3)
    with pytest.raises(IdentityMismatchError):
        verify_identity(p, None, expected_size=999)


# ---------------------------------------------------------------------------
# §4 — drawing evidence locator contract
# ---------------------------------------------------------------------------


def _seed_detected_and_visual(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    for rel in ("plan.pdf", "elev.pdf"):
        real = (Path(src) / rel).stat().st_size
        with db.transaction() as cur:
            cur.execute(
                "UPDATE run_files SET size_bytes = ? WHERE run_id = ? AND rel_path = ?",
                (real, run_id, rel),
            )
    DetectionController(db, cfg).detect(run_id)
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    vcfg = VisionConfig(provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
                        authorized=True, adaptive_tiling=False)
    provider = ScriptedVisionProvider(
        responses={f"page_overview:{plan_uid}": DISCOVERY,
                   f"page_overview:{elev_uid}": DISCOVERY})
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase="discovery")
    return db, cfg, run_id, mapping, outcome


def test_phase3_finding_evidence_is_exact_and_points_at_the_pdf(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-ev-phase3")
    f = db.conn.execute("SELECT finding_id FROM findings WHERE run_id = ? LIMIT 1",
                        (run_id,)).fetchone()
    ev = build_finding_evidence(db, run_id, int(f["finding_id"]))
    sides = ev["source_locations"] + ev["target_locations"]
    assert sides, "finding should carry at least one evidence side"
    observed = [s for s in sides if s.get("observed_evidence", True)]
    assert observed
    for s in observed:
        assert s["pdf"]["rel_path"] in ("plan.pdf", "elev.pdf")
        assert s["pdf"]["content_sha256"]
        assert s["frame"]["coordinate_origin"] == "top-left"
    # A native Phase 3 evidence bbox is reported exact (not approximate).
    statuses = {s["location"]["status"] for s in observed}
    assert STATUS_EXACT in statuses or STATUS_SHEET_ONLY in statuses
    # A target reference context is explicit and never pretends to be evidence.
    for s in sides:
        if not s.get("observed_evidence", True):
            assert s["location"]["status"] == STATUS_SHEET_ONLY
            assert s["evidence_role"] == "target_reference"
            assert (s.get("reference_resolution") or {}).get("status")
    db.close()


def test_evidence_document_has_both_sides_and_no_invented_rects(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-ev-doc")
    doc = build_evidence_document(db, run_id)
    assert doc["contract_version"] == EVIDENCE_VERSION
    assert doc["counts"]["items"] == len(doc["items"])
    allowed = {STATUS_EXACT, STATUS_APPROXIMATE, STATUS_SHEET_ONLY}
    for item in doc["items"]:
        for side_name in ("source", "target"):
            side = item.get(side_name)
            if not side:
                continue
            loc = side["location"]
            assert loc["status"] in allowed
            if loc["status"] == STATUS_SHEET_ONLY:
                assert loc["rect"] is None
            if loc["rect"] is not None:
                assert set(loc["rect"]) == {"x0", "y0", "x1", "y1", "width", "height"}
                assert loc["rect"]["width"] >= 0 and loc["rect"]["height"] >= 0
    origins = {i["origin"] for i in doc["items"]}
    assert "visual_finding" in origins
    db.close()


def test_visual_finding_evidence_is_approximate_not_exact(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-ev-vis")
    vf = db.conn.execute(
        "SELECT visual_finding_id FROM visual_findings WHERE visual_run_id = ? LIMIT 1",
        (outcome.visual_run_id,)).fetchone()
    ev = build_visual_finding_evidence(db, int(vf["visual_finding_id"]))
    assert ev["origin"] == "visual_finding"
    assert ev["source"] is not None
    loc = ev["source"]["location"]
    # A model-estimated observation location is never labelled exact.
    assert loc["status"] == STATUS_APPROXIMATE
    # A model point has no bounding rectangle but does carry a point.
    assert loc["rect"] is None
    assert loc["point"] is not None
    db.close()


# ---------------------------------------------------------------------------
# §6 — Drawing Review workspace contract
# ---------------------------------------------------------------------------


def test_review_contract_shape_and_tauri_metadata(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-review")
    contract = build_review_contract(db, run_id)
    assert contract["contract_version"] == REVIEW_VERSION
    viewer = contract["viewer"]
    assert viewer["tauri_major"] == 2
    assert viewer["windows_target"] == "x86_64-pc-windows-gnu"
    assert viewer["target_exclusive"] is True
    assert viewer["msvc_tooling_allowed"] is False
    assert viewer["requires_webview2_loader"] is True
    kinds = {f["kind"] for f in contract["findings"]}
    assert "phase3_finding" in kinds
    assert "visual_finding" in kinds
    for f in contract["findings"]:
        assert "review_status" in f
        assert "evidence" in f and "source" in f["evidence"] and "target" in f["evidence"]
    # Visual findings carry an explicit lower trust level.
    visual = [f for f in contract["findings"] if f["kind"] == "visual_finding"]
    assert visual and all(f["trust_level"] == "machine_inference_not_human_confirmed" for f in visual)
    # The contract is JSON-serialisable.
    json.dumps(contract)
    db.close()


def test_cli_exports_contracts_and_resolves_source(tmp_path, capsys):
    from bim_engine.cli import main

    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-cli-e44")
    data_dir = str(cfg.data_dir)
    db.close()
    assert main(["--data-dir", data_dir, "drawing-evidence", "--run-id", run_id]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["contract_version"] == EVIDENCE_VERSION
    assert main(["--data-dir", data_dir, "review-contract", "--run-id", run_id]) == 0
    contract = json.loads(capsys.readouterr().out)
    assert contract["viewer"]["windows_target"] == "x86_64-pc-windows-gnu"
    assert main(["--data-dir", data_dir, "source-file", "--run-id", run_id,
                 "--rel-path", "plan.pdf"]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["status"] == STATUS_RESOLVED
    # A traversal path is refused (non-zero exit), never opened.
    assert main(["--data-dir", data_dir, "source-file", "--run-id", run_id,
                 "--rel-path", "..\\plan.pdf"]) == 1
    capsys.readouterr()


# ---------------------------------------------------------------------------
# §4E.4 review fixes — completeness, index reuse, authorized root, Windows paths
# ---------------------------------------------------------------------------


def _insert_evidence(db, fid, *, side, ordinal, page_uid, rel_path, anchor,
                     x0, y0, x1, y1, block_no=0, line_no=9, span_no=0,
                     target_identifier=None):
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO finding_evidence(finding_id, side, role, ordinal, page_uid, "
            "rel_path, block_no, line_no, span_no, target_identifier, anchor_text, "
            "x0, y0, x1, y1) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (fid, side, side, ordinal, page_uid, rel_path, block_no, line_no, span_no,
             target_identifier, anchor, x0, y0, x1, y1),
        )


def test_all_evidence_locations_preserved_and_primary_is_stable(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-multi-ev")
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    fid = int(db.conn.execute(
        "SELECT finding_id FROM findings WHERE run_id = ? ORDER BY finding_id LIMIT 1",
        (run_id,)).fetchone()["finding_id"])
    # Add extra source AND target evidence rows (multiple markers / references).
    _insert_evidence(db, fid, side="source", ordinal=100, page_uid=plan_uid,
                     rel_path="plan.pdf", anchor="second source marker", x0=10, y0=10,
                     x1=30, y1=20)
    _insert_evidence(db, fid, side="source", ordinal=101, page_uid=plan_uid,
                     rel_path="plan.pdf", anchor="third source marker", x0=40, y0=10,
                     x1=60, y1=20)
    _insert_evidence(db, fid, side="target", ordinal=100, page_uid=elev_uid,
                     rel_path="elev.pdf", anchor="second target ref", x0=5, y0=5,
                     x1=25, y1=15, target_identifier=ZZ1)
    _insert_evidence(db, fid, side="target", ordinal=101, page_uid=elev_uid,
                     rel_path="elev.pdf", anchor="third target ref", x0=35, y0=5,
                     x1=55, y1=15, target_identifier=ZZ1)

    ev = build_finding_evidence(db, run_id, fid)
    assert len(ev["source_locations"]) >= 2, "all source evidence rows must be emitted"
    assert len(ev["target_locations"]) >= 2, "all target evidence rows must be emitted"
    # The primary is the first in the deterministic (side, ordinal, evidence_id)
    # order and is identical to the retained backward-compatible field.
    assert ev["source"] is ev["source_locations"][0]
    assert ev["target"] is ev["target_locations"][0]
    src_ord = _evidence_order(db, [s["evidence_id"] for s in ev["source_locations"]])
    assert ev["source"]["evidence_id"] == src_ord[0]
    # Stable across repeated builds.
    ev2 = build_finding_evidence(db, run_id, fid)
    assert [s["evidence_id"] for s in ev2["source_locations"]] == \
        [s["evidence_id"] for s in ev["source_locations"]]
    # Nothing is deduplicated: every row is present exactly once.
    ids = [s["evidence_id"] for s in ev["source_locations"] + ev["target_locations"]]
    assert len(ids) == len(set(ids))
    db.close()


def _upsert_contract_finding(db, run_id, *, evidence, drawings, seed):
    store = FindingsStore(db)
    det = store.latest_detection(run_id)
    cand = FindingCandidate(
        rule_id="R-B1", rule_version="3.0.0",
        category="conflicting_marker_target", confidence="possible_inconsistency",
        severity="inquiry", title_is="T", summary_is="S", detail_is="D",
        fingerprint_seed=(seed,), evidence=evidence, drawings=drawings,
    )
    fid, _ = store.upsert_finding(run_id, det["detection_id"], "3.0.0", cand)
    return int(fid)


def test_source_identity_is_the_drawing_not_a_marker_label(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(
        tmp_path, "run-source-identity")
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    plan_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, plan_uid),
    ).fetchone()["full_identifier"]
    elev_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, elev_uid),
    ).fetchone()["full_identifier"]
    fid = _upsert_contract_finding(
        db, run_id,
        seed="source-identity",
        drawings=[
            DrawingRef("source", plan_uid, plan_ident, "plan.pdf", 0),
            DrawingRef("target", elev_uid, elev_ident, "elev.pdf", 1),
        ],
        evidence=[EvidenceRef(
            side="source", role="marker:marker", anchor_text="2",
            page_uid=plan_uid, rel_path="plan.pdf", marker_id=999,
            target_identifier="2", x0=10, y0=10, x1=20, y1=20,
        )],
    )
    ev = build_finding_evidence(db, run_id, fid)
    assert ev["source_locations"][0]["drawing_identifier"] == plan_ident
    assert ev["source_locations"][0]["marker_label"] == "2"
    assert ev["source_locations"][0]["reference_identifier"] is None
    # The linked target is reference context, never a fabricated observation.
    target = ev["target_locations"][0]
    assert target["drawing_identifier"] == elev_ident
    assert target["observed_evidence"] is False
    assert target["reference_resolution"]["status"] == "resolved"
    assert target["pdf"]["rel_path"] == "elev.pdf"
    assert target["pdf"]["available"] is True
    db.close()


def test_unresolved_target_keeps_source_identity_and_has_no_target_pdf(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(
        tmp_path, "run-unresolved-identity")
    plan_uid = mapping["plan.pdf"]
    plan_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, plan_uid),
    ).fetchone()["full_identifier"]
    ref = db.conn.execute(
        'SELECT reference_id, normalized_identifier FROM "references" '
        "WHERE run_id = ? AND normalized_identifier = ? LIMIT 1",
        (run_id, MISSING),
    ).fetchone()
    assert ref is not None
    fid = _upsert_contract_finding(
        db, run_id,
        seed="unresolved-identity",
        drawings=[DrawingRef("source", plan_uid, plan_ident, "plan.pdf", 0)],
        evidence=[EvidenceRef(
            side="source", role="target", anchor_text=MISSING,
            page_uid=plan_uid, rel_path="plan.pdf",
            reference_id=int(ref["reference_id"]), target_identifier=MISSING,
            x0=50, y0=60, x1=150, y1=70,
        )],
    )
    ev = build_finding_evidence(db, run_id, fid)
    assert [s["drawing_identifier"] for s in ev["source_locations"]] == [plan_ident]
    assert ev["finding"]["source_identifier"] == plan_ident
    target = ev["target_locations"][0]
    assert target["drawing_identifier"] == MISSING
    assert target["observed_evidence"] is False
    assert target["page_uid"] is None
    assert target["pdf"]["rel_path"] is None
    assert target["pdf"]["available"] is False
    assert target["reference_resolution"]["status"] == "missing"
    assert ev["target_references"][0]["reference_identifier"] == MISSING
    db.close()


def _insert_reference(db, run_id, page_uid, *, key, ident, status, target_uid=None):
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references" (run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, method, confidence, resolution_status, "
            "resolved_target_page_uid, candidate_count, rule_version, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, page_uid, key, "callout_target", ident, ident, "native",
             1.0, status, target_uid, 2 if status == "ambiguous" else 1, "3.0.0", "now"),
        )
        return int(cur.lastrowid)


def test_ambiguous_reference_is_reported_as_ambiguous_context(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(
        tmp_path, "run-ambiguous")
    plan_uid = mapping["plan.pdf"]
    plan_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, plan_uid),
    ).fetchone()["full_identifier"]
    ident = "77031-TC-902-20100-3-001"
    rid = _insert_reference(
        db, run_id, plan_uid, key="amb-1", ident=ident, status="ambiguous")
    fid = _upsert_contract_finding(
        db, run_id,
        seed="ambiguous-ref",
        drawings=[DrawingRef("source", plan_uid, plan_ident, "plan.pdf", 0)],
        evidence=[EvidenceRef(
            side="source", role="target", anchor_text=ident,
            page_uid=plan_uid, rel_path="plan.pdf", reference_id=rid,
            target_identifier=ident, x0=10, y0=10, x1=20, y1=20,
        )],
    )
    ev = build_finding_evidence(db, run_id, fid)
    assert ev["source_locations"][0]["drawing_identifier"] == plan_ident
    target = ev["target_locations"][0]
    assert target["reference_resolution"]["status"] == "ambiguous"
    assert target["observed_evidence"] is False
    assert target["pdf"]["available"] is False
    assert target["page_uid"] is None
    db.close()


def test_self_reference_is_not_loaded_as_a_target_pdf(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(
        tmp_path, "run-self-ref")
    plan_uid = mapping["plan.pdf"]
    plan_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, plan_uid),
    ).fetchone()["full_identifier"]
    ident = "77031-TC-902-20000-1-10-A41"
    rid = _insert_reference(
        db, run_id, plan_uid, key="self-1", ident=ident,
        status="resolved_self", target_uid=plan_uid)
    fid = _upsert_contract_finding(
        db, run_id,
        seed="self-ref",
        drawings=[DrawingRef("source", plan_uid, plan_ident, "plan.pdf", 0)],
        evidence=[EvidenceRef(
            side="source", role="target", anchor_text=ident,
            page_uid=plan_uid, rel_path="plan.pdf", reference_id=rid,
            target_identifier=ident, x0=10, y0=10, x1=20, y1=20,
        )],
    )
    ev = build_finding_evidence(db, run_id, fid)
    target = ev["target_locations"][0]
    assert target["reference_resolution"]["status"] == "resolved_self"
    assert target["reference_resolution"]["pdf_available"] is False
    assert target["observed_evidence"] is False
    assert target["pdf"]["available"] is False
    assert target["page_uid"] is None
    reference = ev["target_references"][0]
    assert reference["resolved"] is False
    assert reference["pdf"]["available"] is False
    assert reference["pdf"]["rel_path"] is None
    assert reference["page_uid"] is None
    db.close()


def test_reference_row_on_an_unlinked_page_is_not_a_target_observation(tmp_path):
    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(
        tmp_path, "run-unlinked-reference")
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    plan_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, plan_uid),
    ).fetchone()["full_identifier"]
    elev_ident = db.conn.execute(
        "SELECT full_identifier FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, elev_uid),
    ).fetchone()["full_identifier"]
    ref = db.conn.execute(
        'SELECT reference_id, normalized_identifier FROM "references" '
        "WHERE run_id = ? AND normalized_identifier = ? LIMIT 1",
        (run_id, MISSING),
    ).fetchone()
    assert ref is not None
    fid = _upsert_contract_finding(
        db, run_id,
        seed="unlinked-reference",
        drawings=[DrawingRef("source", plan_uid, plan_ident, "plan.pdf", 0)],
        evidence=[EvidenceRef(
            side="target", role="target", anchor_text=MISSING,
            page_uid=elev_uid, rel_path="elev.pdf",
            reference_id=int(ref["reference_id"]), target_identifier=MISSING,
            x0=10, y0=10, x1=20, y1=20,
        )],
    )
    ev = build_finding_evidence(db, run_id, fid)
    assert [s["drawing_identifier"] for s in ev["source_locations"]] == [elev_ident]
    assert not any(s.get("observed_evidence") for s in ev["target_locations"])
    assert ev["target_locations"][0]["observed_evidence"] is False
    assert ev["target_locations"][0]["reference_resolution"]["status"] == "missing"
    db.close()


def _evidence_order(db, evidence_ids):
    if not evidence_ids:
        return []
    q = ",".join("?" * len(evidence_ids))
    rows = db.conn.execute(
        f"SELECT evidence_id FROM finding_evidence WHERE evidence_id IN ({q}) "
        "ORDER BY side, ordinal, evidence_id", evidence_ids).fetchall()
    return [int(r["evidence_id"]) for r in rows]


def test_evidence_document_builds_page_index_once(tmp_path, monkeypatch):
    import bim_engine.drawing_evidence as de

    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-index-reuse")
    calls = {"n": 0}
    real = de.page_file_index

    def counting(db_, run_id_, **kw):
        calls["n"] += 1
        return real(db_, run_id_, **kw)

    monkeypatch.setattr(de, "page_file_index", counting)
    de.build_evidence_document(db, run_id)
    assert calls["n"] == 1, "the page/file index must be built exactly once per document"
    db.close()


def test_review_contract_builds_page_index_once(tmp_path, monkeypatch):
    import bim_engine.review_contract as rc

    db, cfg, run_id, mapping, outcome = _seed_detected_and_visual(tmp_path, "run-index-reuse2")
    calls = {"n": 0}
    real = rc.page_file_index

    def counting(db_, run_id_, **kw):
        calls["n"] += 1
        return real(db_, run_id_, **kw)

    monkeypatch.setattr(rc, "page_file_index", counting)
    rc.build_review_contract(db, run_id)
    assert calls["n"] == 1, "the workspace contract must build the index exactly once"
    db.close()


def test_authorized_root_does_not_require_existence(tmp_path):
    missing = tmp_path / "gone" / "collection"
    root = authorized_root(missing)  # must not raise
    assert isinstance(root, Path)
    # The resolver reports a missing root as missing, not as an exception.
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, "run-missing-root")
    shutil.rmtree(src)
    result = resolve_source(db, run_id, "plan.pdf")
    assert result.status == STATUS_MISSING
    db.close()


# -- Windows path-security checks -------------------------------------------


def test_case_insensitive_relative_path_resolves(tmp_path):
    root = tmp_path / "Proj"
    (root / "Sub").mkdir(parents=True)
    (root / "Sub" / "Plan.PDF").write_bytes(b"x")
    # Windows paths are case-insensitive; the resolver must not reject this.
    resolved = resolve_in_project(root, "sub/plan.pdf")
    assert resolved.exists()
    assert resolved.is_relative_to(root.resolve())


def test_sibling_directory_prefix_is_not_treated_as_inside(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    sibling = tmp_path / "proj-evil"
    sibling.mkdir()
    (sibling / "x.pdf").write_bytes(b"x")
    # Containment uses resolved path semantics, so the sibling prefix fails.
    with pytest.raises(UnauthorizedPathError):
        resolve_in_project(root, "..\\proj-evil\\x.pdf")
    db, cfg, run_id, mapping, src = _seed_file_run(tmp_path, "run-sibling")
    res = relink_source(db, run_id, "plan.pdf", sibling / "plan.pdf")
    assert res.status == STATUS_REJECTED
    db.close()


def test_directory_symlink_escape_is_rejected(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.pdf").write_bytes(b"secret")
    link = root / "link"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - privileges
        pytest.skip(f"directory symlinks unavailable in this environment: {exc}")
    with pytest.raises(UnauthorizedPathError):
        resolve_in_project(root, "link/secret.pdf")


def test_lowercase_drive_and_unc_paths_are_rejected():
    for bad in ["c:\\Windows\\notepad.exe", "z:foo", "\\\\server\\share\\f.pdf"]:
        with pytest.raises(UnauthorizedPathError):
            normalize_relative(bad)
