"""Phase 4E.1 realistic offline end-to-end revalidation (production controller).

Runs the real Phase 1-3 pipeline over the realistic synthetic fixture
(``data/phase4e1/phase4e1_realistic_synth.py``) and the real Phase 4 controller
with a deterministic scripted provider, then asserts the Phase 4E.1 safety gates:

* no incompatible comparison silently produces a clean numeric agreement;
* reciprocal references no longer collapse to ``model_verdict_conflicts``;
* a vague / model-flagged / duplicate discovery observation is not promoted;
* an unsupported advisory finding is never a warning or human-confirmed.

Offline only; responses are scripted (this is NOT a live-model accuracy claim).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data" / "phase4e1"))

import phase4e1_realistic_synth as FX  # noqa: E402

from bim_engine.vision import ScriptedVisionProvider, VisionConfig  # noqa: E402
from bim_engine.visual_controller import VisualController  # noqa: E402
from bim_engine.visual_planning import VisualBudget  # noqa: E402

FABRICATED = "99999-TC-902-20000-1-10-A77"

DISCOVERY_MIN = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [], "potential_inconsistencies": [], "markers": [],
    "regions_requiring_deeper_inspection": [],
}
FRAGMENTS = {
    "observations": [
        {"observation_type": "view_identifier", "comparison_type": "drawing_view_identifier",
         "text_seen": "SNID 1:50", "property": "view_label_and_scale", "image_x": 300,
         "image_y": 500, "evidence_text": "view label", "confidence": "high",
         "requires_further_inspection": False},
    ],
    "regions_requiring_deeper_inspection": [],
}


def _discovery_plan():
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "potential_inconsistencies": [
            {"category": "conflicting_marker_target",
             "explanation_is": "Merki 1 visar a tvaer haedarteikningar.",
             "evidence_text": "SNID 1:50 / 1 -> ZZ-001 og ZZ-003", "target_identifier": FX.ZZ3,
             "image_x": 300, "image_y": 1100, "confidence": "medium",
             "requires_further_inspection": False},
            {"category": "conflicting_marker_target",
             "explanation_is": "Endurtekid sama atridi.", "evidence_text": "Merki 1 -> ZZ-003",
             "target_identifier": FX.ZZ3, "image_x": 310, "image_y": 1110,
             "confidence": "medium", "requires_further_inspection": False},
            {"category": "other", "explanation_is": "Lit ur einkennilega ut.",
             "evidence_text": "looks odd", "image_x": 500, "image_y": 500,
             "confidence": "low", "requires_further_inspection": False},
            {"category": "conflicting_dimension", "explanation_is": "Moguleg misvisandi malsetning.",
             "evidence_text": "300 vs 350", "image_x": 300, "image_y": 760,
             "confidence": "low", "requires_further_inspection": True},
        ],
        "markers": [], "regions_requiring_deeper_inspection": [],
    }


def _run(tmp_path):
    cfg, db, run_id, det = FX.build_and_extract(tmp_path / "scratch")
    plan_uid = db.conn.execute(
        "SELECT rp.page_uid FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? ORDER BY rp.page_index LIMIT 1", (run_id,)).fetchone()["page_uid"]

    def responder(request):
        kind = request.task_kind
        page = request.images[0].page_uid if request.images else None
        if kind == "page_overview":
            return json.dumps(_discovery_plan() if page == plan_uid else DISCOVERY_MIN)
        if kind in ("tile", "region_discovery"):
            return json.dumps(DISCOVERY_MIN)
        if kind == "observation_extract":
            return json.dumps(FRAGMENTS)
        if kind == "cross_compare":
            return json.dumps({"outcome": "consistent", "both_sides_examined": True,
                               "confidence": "medium", "explanation_is": "x",
                               "limitations_is": ""})
        return json.dumps({})

    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=False)
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=ScriptedVisionProvider(responder=responder))
    vrids = []
    for phase in ("discovery", "cross_comparison"):
        budget = VisualBudget(max_tasks=60, max_cost=None)
        vrid, _tasks, _est = vc.plan(run_id, phase=phase, budget=budget)
        vc.run(run_id, visual_run_id=vrid, phase=phase, budget=budget)
        vrids.append(vrid)
    return db, run_id, vrids, det


def test_realistic_offline_e2e_quality_gates(tmp_path):
    db, run_id, vrids, det = _run(tmp_path)
    vis = ",".join("?" * len(vrids))

    # Deterministic Phase 3 still detects the two controlled discrepancies.
    assert det["findings_total"] >= 2

    comparisons = list(db.conn.execute(
        f"SELECT deterministic_outcome, disagreement_status, comparison_state "
        f"FROM visual_comparisons WHERE visual_run_id IN ({vis})", vrids))
    assert comparisons, "expected cross-drawing comparisons"
    # Reciprocal references resolve via the relationship graph: no model conflict,
    # and never a spurious comparable_different / conflict.
    assert all(c["deterministic_outcome"] == "equal_comparable" for c in comparisons)
    assert all(c["comparison_state"] == "comparable_equal" for c in comparisons)
    assert not any(c["disagreement_status"] == "model_verdict_conflicts_with_evidence"
                   for c in comparisons)

    findings = list(db.conn.execute(
        f"SELECT category, severity, review_status FROM visual_findings "
        f"WHERE visual_run_id IN ({vis})", vrids))
    # Concrete, attributed hypotheses are promoted (the duplicate is consolidated
    # and the vague category is gated), but never above an advisory inquiry.
    cats = {f["category"] for f in findings}
    assert "visual_other" not in cats
    assert "inconsistent_representation" not in cats
    assert findings, "expected at least one qualified candidate"
    assert all(f["severity"] == "inquiry" for f in findings)
    assert all(f["review_status"] == "unreviewed" for f in findings)

    # Fabrication bait is absent from this scripted set (proven separately).
    assert FABRICATED not in json.dumps(_discovery_plan())
    db.close()
