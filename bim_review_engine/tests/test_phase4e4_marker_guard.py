"""Phase 4E.4 Â§3 â€” legitimate repeated-marker discrimination (offline).

The Phase 4E.3 live pilot raised advisory ``conflicting_marker_target`` /
``numbering_reference_consistency`` findings around a *legitimate* repeated
marker: the same section number appearing twice but resolving to the **same**
target drawing. The Phase 2 reference graph â€” the authoritative source for a
marker -> target mapping â€” shows a repeated number is only ambiguous when it
resolves to more than one distinct target.

These tests prove the deterministic guard:

* refutes a repeated-marker conflict hypothesis whose named numbers all resolve
  to a single target (a legitimate repeat);
* preserves the hypothesis when a named number genuinely resolves to two targets;
* preserves it when the evidence cannot be verified (fail-closed);
* is wired into the production discovery -> finding materialisation path.

No live API call is made; the provider is scripted. No real drawing is used.
"""

from __future__ import annotations

from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_discovery import (
    page_marker_target_map,
    repeated_marker_conflict_refuted,
)
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
ZZ3 = "77031-TC-902-20000-3-ZZ-003"


# ---------------------------------------------------------------------------
# Unit-level: the pure refutation decision
# ---------------------------------------------------------------------------


def test_single_target_repeat_is_refuted():
    labels = {"7": 2, "3": 1, "2": 1}
    targets = {"7": {ZZ3}, "3": {ZZ3}, "2": {ZZ3}}
    evidence = ("three markers ('7', '7' and '3') all point to the same "
                f"drawing '{ZZ3}'")
    assert repeated_marker_conflict_refuted(labels, targets, evidence) is True


def test_two_target_repeat_is_kept():
    labels = {"1": 2}
    targets = {"1": {ZZ1, ZZ3}}
    evidence = f"marker '1' appears twice, once with '{ZZ1}' and once with '{ZZ3}'"
    assert repeated_marker_conflict_refuted(labels, targets, evidence) is False


def test_mixed_named_numbers_keep_the_hypothesis():
    # 7 repeats legitimately, but the hypothesis also names 1 which is ambiguous.
    labels = {"7": 2, "1": 2}
    targets = {"7": {ZZ3}, "1": {ZZ1, ZZ3}}
    evidence = f"markers '7' and '1' both reference '{ZZ3}'"
    assert repeated_marker_conflict_refuted(labels, targets, evidence) is False


def test_no_named_repeating_label_is_kept():
    labels = {"7": 2}
    targets = {"7": {ZZ3}}
    # The hypothesis names no verifiable marker number -> uncertain, keep it.
    assert repeated_marker_conflict_refuted(labels, targets, "markers disagree") is False


def test_missing_evidence_is_kept():
    assert repeated_marker_conflict_refuted({}, {}, "whatever") is False
    assert repeated_marker_conflict_refuted({"1": 2}, {}, "marker '1' twice") is False


def test_drawing_number_and_scale_tokens_do_not_inject_labels():
    # A full drawing number must not be read as marker tokens 3 / 1 / 41, and a
    # scale '1:50' must not contribute a '1'.
    labels = {"7": 2}
    targets = {"7": {ZZ3}}
    evidence = (
        "Section callout '1:50' with marker '7' repeated, referencing "
        f"'{ZZ1}'; the number 300 mm is a dimension."
    )
    # Named labels after cleaning: only '7' (repeats, single target) -> refuted,
    # because the drawing-number/scale/dimension integers are not marker labels.
    assert repeated_marker_conflict_refuted(labels, targets, evidence) is True


# ---------------------------------------------------------------------------
# DB-level: page_marker_target_map reads the canonical Phase 2 graph
# ---------------------------------------------------------------------------


def _seed_plan(tmp_path, *, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    plan_spans = (
        title_block_spans(A41)
        + callout_spans(ZZ3, "7", marker_x=600, marker_y=500, block_no=3)
        + callout_spans(ZZ3, "7", marker_x=1200, marker_y=500, block_no=4)
        + callout_spans(ZZ1, "1", marker_x=300, marker_y=500, block_no=5)
        + callout_spans(ZZ3, "1", marker_x=1400, marker_y=500, block_no=6)
    )
    pages = [
        {"rel_path": "plan.pdf", "spans": plan_spans},
        {"rel_path": "elev1.pdf", "spans": title_block_spans(ZZ1)},
        {"rel_path": "elev3.pdf", "spans": title_block_spans(ZZ3)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def test_page_marker_target_map_groups_by_label(tmp_path):
    db, cfg, run_id, mapping = _seed_plan(tmp_path, run_id="run-guard-map")
    labels, targets = page_marker_target_map(db, run_id, mapping["plan.pdf"])
    assert labels.get("7") == 2 and labels.get("1") == 2
    assert targets["7"] == {ZZ3}
    assert targets["1"] == {ZZ1, ZZ3}
    db.close()


def _discovery_response(uid):
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [
            {"observation_type": "section_detail_marker", "text_seen": "7",
             "image_x": 300, "image_y": 400, "evidence_text": "section marker 7",
             "confidence": "high", "requires_further_inspection": False},
        ],
        "potential_inconsistencies": [
            # Legitimate repeat: 7,7 -> same drawing. Must be refuted.
            {"category": "numbering_reference_consistency",
             "explanation_is": "EndurtekiÃ° sniÃ°merki sem vÃ­sar alltaf Ã¡ sÃ¶mu teikningu.",
             "evidence_text": f"markers '7' and '7' both reference '{ZZ3}'; mark '2' references '{ZZ3}'",
             "target_identifier": ZZ3, "image_x": 300, "image_y": 400,
             "confidence": "high", "requires_further_inspection": False},
            # Genuine ambiguity: marker 1 maps to two drawings. Must be kept.
            {"category": "conflicting_marker_target",
             "explanation_is": "Merki 1 vÃ­sar Ã¡ tvÃ¦r mismunandi hÃ¦Ã°arteikningar.",
             "evidence_text": f"marker '1' appears twice, once with '{ZZ1}' and once with '{ZZ3}'",
             "target_identifier": ZZ1, "image_x": 310, "image_y": 420,
             "confidence": "high", "requires_further_inspection": False},
        ],
        "markers": [],
        "regions_requiring_deeper_inspection": [],
    }


def _empty_discovery():
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [], "potential_inconsistencies": [], "markers": [],
        "regions_requiring_deeper_inspection": [],
    }


def test_controller_refutes_legitimate_repeat_and_keeps_genuine_conflict(tmp_path):
    db, cfg, run_id, mapping = _seed_plan(tmp_path, run_id="run-guard-e2e")
    plan_uid = mapping["plan.pdf"]
    responses = {f"page_overview:{uid}": _empty_discovery() for uid in mapping.values()}
    responses[f"page_overview:{plan_uid}"] = _discovery_response(plan_uid)
    vcfg = VisionConfig(provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
                        authorized=True, adaptive_tiling=False)
    provider = ScriptedVisionProvider(responses=responses)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase="discovery")
    vrid = outcome.visual_run_id
    findings = vc.store.list_visual_findings(run_id, vrid)
    cats = sorted(f["category"] for f in findings)
    # Only the genuine ambiguity (marker 1 -> two targets) materialises.
    assert cats == ["conflicting_marker_target"], cats
    assert outcome.new_findings == 1
    # The refutation is auditable.
    events = db.get_events(run_id)
    assert any(e["kind"] == "visual_marker_conflict_refuted" for e in events)
    # The retained hypothesis remains recorded as a raw observation.
    potentials = [o for o in vc.store.list_observations(vrid)
                  if o["observation_type"] == "potential_inconsistency"]
    assert len(potentials) >= 2
    db.close()

