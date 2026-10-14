"""Phase 4 controller tests: offline discovery, verification, resume, budget."""

from __future__ import annotations

import json

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    ASSESS_INSUFFICIENT,
    OBS_POTENTIAL_INCONSISTENCY,
    VIS_PHASE_DISCOVERY,
    VIS_PHASE_VERIFY,
    VIS_STATUS_BLOCKED,
    VIS_STATUS_COMPLETED_WITH_FAILURES,
    VTASK_FAILED,
    VTASK_SKIPPED,
)
from bim_engine.detection import DetectionController
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import NullVisionProvider, ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController, VisualRunBlockedError
from bim_engine.visual_planning import VisualBudget
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
MISSING = "77031-TC-902-20200-3-10-001"
FABRICATED = "77031-TC-902-99999-1-10-ZZ9"

DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "evidence_text": "bubble with number 1", "confidence": "high",
         "requires_further_inspection": False},
        {"observation_type": "cross_reference", "text_seen": f"see {FABRICATED}",
         "target_identifier": FABRICATED, "image_x": 50, "image_y": 60,
         "evidence_text": "reference text", "confidence": "medium"},
    ],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Merki vísar á teikningu sem ekki er í safninu.",
         "evidence_text": "SNIÐ 1 -> 20200 sem er ekki í safninu", "target_identifier": MISSING,
         "image_x": 100, "image_y": 100, "confidence": "medium",
         "requires_further_inspection": False},
        {"category": "conflicting_dimension",
         "explanation_is": "Mál virðist stangast á milli tveggja skýringa.",
         "evidence_text": "2400 vs 2600", "image_x": 200, "image_y": 220,
         "confidence": "low", "requires_further_inspection": True},
    ],
    "markers": [{"marker_label": "1", "marker_kind": "section",
                 "image_x": 100, "image_y": 100, "evidence_text": "SNIÐ 1"}],
    "regions_requiring_deeper_inspection": [],
}

VERIFY = {
    "assessment": "plausible_discrepancy_needs_review", "both_sides_examined": False,
    "confidence": "medium", "explanation_is": "Merkið vísar á teikningu utan safns.",
    "supporting_labels": ["SNIÐ 1"], "limitations_is": "Aðeins ein hlið skoðuð.",
    "requires_further_inspection": True,
}


def _setup(tmp_path, pages, *, run_id="run-vis"):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping, src


def _plan_page_pages():
    return [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]


def _controller(db, cfg, responses, *, vcfg=None):
    vcfg = vcfg or VisionConfig(provider="scripted_fixture", dpi=72.0,
                                max_pixels=20_000_000, authorized=True,
                                adaptive_tiling=False)
    return VisualController(db, cfg, vision_config=vcfg,
                            provider=ScriptedVisionProvider(responses=responses))


def test_discovery_offline_produces_observations_and_findings(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    DetectionController(db, cfg).detect(run_id)
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == "completed"
    assert outcome.tasks_completed == 2
    assert outcome.observations >= 2
    assert outcome.potential_inconsistencies >= 2
    # Evidence gate: concrete, attributed hypotheses become advisory findings; the
    # duplicate of the Phase 3 candidate is linked rather than duplicated.
    assert outcome.new_findings >= 1
    vrid = outcome.visual_run_id
    obs = vc.store.list_observations(vrid)
    cross = [o for o in obs if o["observation_type"] == "cross_reference"][0]
    # The identifier is presented as read text but is absent from the manifest
    # and the extracted source text, so it is quarantined, not trusted.
    assert cross["validation_status"] == "quarantined_unverified_identifier"
    # deterministic findings were preserved untouched
    fstore = FindingsStore(db)
    assert fstore.list_findings(run_id)
    # one visual candidate is a duplicate of the Phase 3 R-D1 finding
    vf = vc.store.list_visual_findings(run_id, vrid)
    assert any(v["duplicate_of_finding_id"] for v in vf)
    db.close()


def test_verification_records_assessment_without_touching_phase3(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
    ])
    out_det = DetectionController(db, cfg).detect(run_id)
    assert out_det.findings_total >= 1
    fstore = FindingsStore(db)
    finding = fstore.list_findings(run_id)[0]
    fstore.set_review_status(int(finding["finding_id"]), "accepted", note="human")
    before = fstore.get_finding(int(finding["finding_id"]))

    plan_uid = mapping["plan.pdf"]
    responses = {f"candidate_verify:{plan_uid}": VERIFY}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_VERIFY)
    assert outcome.status == "completed"
    count = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_assessments WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()["n"]
    assert count >= 1
    after = fstore.get_finding(int(finding["finding_id"]))
    # original deterministic finding and its human review status are untouched
    assert after["review_status"] == before["review_status"] == "accepted"
    assert after["finding_fingerprint"] == before["finding_fingerprint"]
    db.close()


def test_single_sided_verification_is_insufficient(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
    ])
    DetectionController(db, cfg).detect(run_id)
    plan_uid = mapping["plan.pdf"]
    two_sided_claim = dict(VERIFY)
    two_sided_claim["assessment"] = "visually_corroborated_contradiction"
    two_sided_claim["both_sides_examined"] = True  # but no target drawing exists
    vc = _controller(db, cfg, {f"candidate_verify:{plan_uid}": two_sided_claim})
    outcome = vc.run(run_id, phase=VIS_PHASE_VERIFY)
    counts = vc.store.assessment_counts(outcome.visual_run_id)
    assert counts.get(ASSESS_INSUFFICIENT, 0) >= 1
    db.close()


def test_null_provider_renders_only_never_calls(monkeypatch):
    import tempfile, os
    from pathlib import Path
    tmp = Path(tempfile.mkdtemp())
    db, cfg, run_id, mapping, src = _setup(tmp, _plan_page_pages())
    calls = {"n": 0}
    import bim_engine.vision as vision
    monkeypatch.setattr(vision.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")))
    vcfg = VisionConfig(provider="null", dpi=72.0, max_pixels=20_000_000)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=NullVisionProvider())
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == "completed"
    assert outcome.observations == 0
    n = db.conn.execute("SELECT COUNT(*) n FROM visual_model_responses").fetchone()["n"]
    assert n == 0
    db.close()


def test_live_provider_blocks_without_authorization(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())

    class FakeLiveProvider:
        kind = "openai_compatible"
        name = "fake"
        model = "m"
        model_version = None
        is_live = True
        is_local = False
        requires_authorization = True

        def capabilities(self):
            from bim_engine.vision import ProviderCapabilities
            return ProviderCapabilities(vision=True)

        def analyze(self, request):  # pragma: no cover - must not be called
            raise AssertionError("must not be called")

    vcfg = VisionConfig(provider="openai_compatible", model="m", dpi=72.0,
                        max_pixels=20_000_000, authorized=False)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=FakeLiveProvider())
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == VIS_STATUS_BLOCKED
    assert outcome.blocked_reason
    db.close()


def test_budget_limits_number_of_task_calls(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_tasks=1))
    assert outcome.status == VIS_STATUS_COMPLETED_WITH_FAILURES
    assert outcome.tasks_completed == 1
    assert outcome.tasks_skipped >= 1
    db.close()


def test_resume_reverts_running_task_and_completes(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc = _controller(db, cfg, responses)
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    # simulate a crash: one task left 'running'
    pending = vc.store.pending_tasks(vrid)
    vc.store.claim_task(int(pending[0]["task_id"]))
    outcome = vc.run(run_id, visual_run_id=vrid, resume=True)
    assert outcome.status == "completed"
    assert vc.store.task_counts(vrid).get("completed") == 2
    db.close()


def test_cross_drawing_comparison_records_link(tmp_path):
    from bim_engine.constants import VIS_PHASE_COMPARE
    db, cfg, run_id, mapping, src = _setup(tmp_path, [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41) + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ])
    plan_uid = mapping["plan.pdf"]
    comparison = {
        "outcome": "consistent", "both_sides_examined": True, "confidence": "medium",
        "explanation_is": "Merki og snið stemma.", "source_value": "1", "target_value": "1",
        "limitations_is": "Engar.",
    }
    responses = {f"cross_compare:{plan_uid}": comparison}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_COMPARE)
    assert outcome.comparisons >= 1
    rows = db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ?", (outcome.visual_run_id,)
    ).fetchall()
    assert rows and rows[0]["both_sides_examined"] == 1
    links = db.conn.execute(
        "SELECT * FROM visual_links WHERE visual_run_id = ?", (outcome.visual_run_id,)
    ).fetchall()
    assert links, "a confirmed cross-reference should extend the visual graph"
    db.close()


def test_duplicate_model_call_is_not_repeated(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    vrid = outcome.visual_run_id
    calls_before = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses WHERE visual_run_id = ? AND ok = 1", (vrid,)
    ).fetchone()["n"]
    # Force one already-processed task back to pending and re-run.
    task = db.conn.execute(
        "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? LIMIT 1", (vrid,)
    ).fetchone()
    db.conn.execute("UPDATE visual_tasks SET status='pending' WHERE task_id = ?", (task["task_id"],))
    db.conn.commit()
    vc.run(run_id, visual_run_id=vrid, resume=True)
    calls_after = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses WHERE visual_run_id = ? AND ok = 1", (vrid,)
    ).fetchone()["n"]
    assert calls_after == calls_before, "an identical request must not be re-sent"
    db.close()


def test_cross_batch_resume_with_fresh_controller(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc1 = _controller(db, cfg, responses)
    first = vc1.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    assert first.tasks_completed == 1 and first.tasks_pending == 1
    vrid = first.visual_run_id
    obs_after_first = len(vc1.store.list_observations(vrid))

    # A brand-new controller (as a separate process would) resumes from SQLite.
    vc2 = _controller(db, cfg, responses)
    second = vc2.run(run_id, visual_run_id=vrid, resume=True)
    assert second.status == "completed"
    assert vc2.store.task_counts(vrid).get("completed") == 2
    assert len(vc2.store.list_observations(vrid)) > obs_after_first
    db.close()


def test_source_change_fails_tasks_explicitly(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    # overwrite a source PDF after indexing → hash mismatch
    (src / "plan.pdf").write_bytes(b"%PDF-1.4\ncorrupted replacement\n")
    plan_uid, elev_uid = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {f"page_overview:{plan_uid}": DISCOVERY, f"page_overview:{elev_uid}": DISCOVERY}
    vc = _controller(db, cfg, responses)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.tasks_failed >= 1
    errors = db.conn.execute("SELECT COUNT(*) n FROM visual_task_errors").fetchone()["n"]
    assert errors >= 1
    db.close()


def test_status_reports_no_relationships_honestly(tmp_path):
    """Phase 5B.3 (D): a run whose graph has no comparable pair is reported as
    'no_relationships', never as a successful cross-drawing comparison."""
    from bim_engine.constants import VIS_PHASE_COMPARE

    db, cfg, run_id, mapping, src = _setup(tmp_path, _plan_page_pages())
    vc = _controller(db, cfg, {})
    vc.plan(run_id, phase=VIS_PHASE_COMPARE)
    status = vc.status(run_id)
    summary = status["comparison_summary"]
    assert summary["state"] == "no_relationships"
    assert summary["relationships_present"] == 0
    assert summary["planned"] == 0
    assert summary["all_planned_comparison_completed"] is False
    db.close()
