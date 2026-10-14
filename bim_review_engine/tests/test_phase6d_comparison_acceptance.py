"""Phase 6D Checkpoint 3 — model→deterministic comparison acceptance (offline).

These tests execute the **actual analysis pipeline** over the purpose-built,
non-confidential synthetic two-sheet set
(:mod:`data.phase6d.phase6d_comparison_synth`):

    ProcessingController.extract -> IndexingController.index ->
    DetectionController.detect (resolves the cross-sheet relationship) ->
    VisualController.plan/run phase="full"

and then assert the deterministic comparison outcomes that Phase 6D requires:

* a true dimension contradiction on the same verified element is retained as a
  ``different_comparable`` comparison;
* equivalent dimensions in different units (2 m vs 2000 mm) are ``equal`` and
  are **not** flagged;
* a comparison of genuinely non-comparable elements fails closed
  (``not_comparable``) and is never declared consistent;
* the legitimate cross-sheet section/detail relationship is resolved by the
  deterministic detector and produces the comparison pairs.

The model is a deterministic *scripted* provider here: this proves the plumbing
(planning -> rendering -> structured-observation persistence -> deterministic
comparison -> counters). It is explicitly **not** a live-model accuracy claim;
the live DeepSeek reading is exercised separately and is opt-in.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data" / "phase6d"))

import phase6d_comparison_synth as FX  # noqa: E402

from bim_engine.constants import (  # noqa: E402
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
)
from bim_engine.vision import ScriptedVisionProvider, VisionConfig  # noqa: E402
from bim_engine.visual_controller import VisualController  # noqa: E402
from bim_engine.visual_planning import VisualPlanner  # noqa: E402

DISCOVERY_MIN = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [],
    "potential_inconsistencies": [],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
}


def _obs(element, value, unit, *, prop="depth"):
    return {
        "observation_type": "dimension",
        "comparison_type": "numeric_measurement",
        "element_identifier": element,
        "property": prop,
        "text_seen": value,
        "unit": unit,
        "image_x": 300,
        "image_y": 700,
        "evidence_text": f"{element} {value} {unit}",
        "confidence": "high",
        "requires_further_inspection": False,
    }


def _extract(*obs):
    return {"observations": list(obs), "regions_requiring_deeper_inspection": []}


def _run(tmp_path, name, plan_obs, sect_obs):
    """Run the real pipeline once and return (db, outcome, plan_uid, sect_uid)."""
    cfg, db, run_id, det = FX.build_and_extract(tmp_path / name)
    pages = db.conn.execute(
        "SELECT rp.page_uid, rp.page_index FROM run_pages rp WHERE rp.run_id=? "
        "ORDER BY rp.page_index",
        (run_id,),
    ).fetchall()
    assert len(pages) == 2
    plan_uid, sect_uid = pages[0]["page_uid"], pages[1]["page_uid"]

    responses = {
        "page_overview": DISCOVERY_MIN,
        "tile": DISCOVERY_MIN,
        "region_discovery": DISCOVERY_MIN,
        f"observation_extract:{plan_uid}": _extract(*plan_obs),
        f"observation_extract:{sect_uid}": _extract(*sect_obs),
        "cross_compare": {
            "outcome": "insufficient_evidence",
            "both_sides_examined": True,
            "confidence": "medium",
            "explanation_is": "samanburdur",
            "limitations_is": "",
        },
    }
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
        authorized=True, adaptive_tiling=False,
    )
    vc = VisualController(
        db, cfg, vision_config=vcfg,
        provider=ScriptedVisionProvider(responses=responses),
    )
    outcome = vc.run(run_id, phase="full")
    return db, vc, run_id, outcome, plan_uid, sect_uid


def _comparisons(db, vrid):
    return db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ?", (vrid,)
    ).fetchall()


# ---------------------------------------------------------------------------
# Case 4: the cross-sheet relationship is resolved by the deterministic detector
# ---------------------------------------------------------------------------


def test_detector_resolves_the_cross_sheet_relationship(tmp_path):
    cfg, db, run_id, det = FX.build_and_extract(tmp_path / "relationship")
    pairs = VisualPlanner(db)._comparison_pairs(run_id)
    # The plan's section marker and the section's reciprocal marker resolve to a
    # real cross-sheet relationship (both directions).
    assert pairs, "expected a resolved cross-sheet relationship"
    ids = {(p["source_drawing"], p["target_drawing"]) for p in pairs}
    assert (FX.PLAN, FX.SECTION) in ids or (FX.SECTION, FX.PLAN) in ids
    db.close()


def test_full_phase_plans_and_persists_observation_extraction(tmp_path):
    db, vc, run_id, outcome, plan_uid, sect_uid = _run(
        tmp_path, "planning",
        [_obs("BITI 7", "300", "mm")], [_obs("BITI 7", "350", "mm")],
    )
    kinds = vc.store.task_kind_counts(outcome.visual_run_id)
    assert kinds.get(VTASK_OBSERVATION_EXTRACT, 0) >= 2
    assert kinds.get(VTASK_CROSS_COMPARE, 0) >= 1
    # Structured observations were persisted for both sides.
    rows = db.conn.execute(
        "SELECT comparison_role, element_identifier, text_seen FROM visual_observations "
        "WHERE visual_run_id = ? AND comparison_group IS NOT NULL",
        (outcome.visual_run_id,),
    ).fetchall()
    assert rows
    assert {r["comparison_role"] for r in rows} == {"source", "target"}
    assert any(r["element_identifier"] == "BITI 7" for r in rows)
    db.close()


# ---------------------------------------------------------------------------
# Case 1: true dimension contradiction on the same verified element
# ---------------------------------------------------------------------------


def test_dimension_contradiction_is_retained_as_different(tmp_path):
    db, vc, run_id, outcome, plan_uid, sect_uid = _run(
        tmp_path, "contradiction",
        [_obs("BITI 7", "300", "mm")], [_obs("BITI 7", "350", "mm")],
    )
    rows = _comparisons(db, outcome.visual_run_id)
    assert rows, "expected persisted comparisons"
    assert all(r["deterministic_outcome"] == DCMP_DIFFERENT for r in rows)
    assert all(r["comparison_type"] == "numeric_measurement" for r in rows)
    # The comparison is backed by independently persisted observations on both
    # sides (never a single repeated model statement).
    for r in rows:
        assert r["source_observation_id"] is not None
        assert r["target_observation_id"] is not None
        assert r["source_observation_id"] != r["target_observation_id"]
    db.close()


# ---------------------------------------------------------------------------
# Case 2: equivalent dimensions in different units are not flagged
# ---------------------------------------------------------------------------


def test_equivalent_dimensions_in_different_units_are_equal(tmp_path):
    db, vc, run_id, outcome, plan_uid, sect_uid = _run(
        tmp_path, "equivalent",
        [_obs("SOJL A", "2", "m")], [_obs("SOJL A", "2000", "mm")],
    )
    rows = _comparisons(db, outcome.visual_run_id)
    assert rows
    assert all(r["deterministic_outcome"] == DCMP_EQUAL for r in rows)
    assert all(r["comparison_state"] == "comparable_equal" for r in rows)
    db.close()


# ---------------------------------------------------------------------------
# Case 3: non-comparable elements fail closed
# ---------------------------------------------------------------------------


def test_non_comparable_elements_are_not_declared_consistent(tmp_path):
    db, vc, run_id, outcome, plan_uid, sect_uid = _run(
        tmp_path, "noncomparable",
        [_obs("BITI 9", "800", "mm")], [_obs("BITI 7", "350", "mm")],
    )
    rows = _comparisons(db, outcome.visual_run_id)
    assert rows
    assert all(r["deterministic_outcome"] == DCMP_NOT_COMPARABLE for r in rows)
    assert not any(r["deterministic_outcome"] == DCMP_EQUAL for r in rows)
    db.close()
