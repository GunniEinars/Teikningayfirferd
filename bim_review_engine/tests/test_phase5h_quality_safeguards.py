"""Phase 5H — evidence-grounded identifiers and false-positive containment (offline).

These tests exercise the *production* validation and discovery-qualification paths
(``validate_discovery`` / ``verify_identifier_evidence`` / ``qualify_potential`` /
``VisualController``), not copied test logic. No live model call is made and no
real drawing is used.

They cover:

* contextual identifier classification (view title, scale label, project number,
  body annotation vs. a real cross-drawing reference target);
* the defensible-basis gate that stops a standalone marker/number from becoming a
  missing-drawing finding, while preserving genuine missing references;
* the raw-model vs. final-system validation-chain distinction for the four Phase
  5G failures;
* the deterministic marker→target association available from native PDF text;
* the fair assessment of the ambiguous Phase 5G ``vq04`` case.
"""

from __future__ import annotations

from bim_engine.config import Config
from bim_engine.constants import (
    SEV_INQUIRY,
    VALID_CONTEXTUAL_LABEL,
    VALID_UNVERIFIED_REF,
    VTASK_TILE,
)
from bim_engine.indexing import IndexingController
from bim_engine.phase5h_regression import (
    PHASE5G_FROZEN_SUMMARY,
    evaluate_case,
    run_chain,
)
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.vision_qualification_v2 import ambiguous_case_assessment
from bim_engine.visual_controller import VisualController
from bim_engine.visual_discovery import (
    page_marker_target_map,
    qualify_potential,
)
from bim_engine.visual_schema import (
    REF_KIND_BODY,
    REF_KIND_DRAWING,
    REF_KIND_MARKER,
    REF_KIND_PROJECT,
    REF_KIND_SCALE,
    REF_KIND_VIEW_TITLE,
    ValidationContext,
    classify_reference_identifier,
    verify_identifier_evidence,
)
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

PLAN = "77031-TC-902-20000-1-10-P01"
SECT_B = "77031-TC-902-20000-2-10-S02"
ELEV = "77031-TC-902-20000-2-10-E01"
DETAIL = "77031-TC-902-20100-3-10-001"


class _Pot:
    def __init__(self, category, evidence, target=None, requires=False, confidence="high"):
        self.category = category
        self.explanation_is = "x"
        self.evidence_text = evidence
        self.target_identifier = target
        self.requires_further_inspection = requires
        self.confidence = confidence


def _ctx(**kw):
    return ValidationContext(page_uid="p", **kw)


# ---------------------------------------------------------------------------
# Checkpoint C — contextual identifier validation
# ---------------------------------------------------------------------------


def test_scale_label_is_not_a_reference_target():
    ctx = _ctx(known_identifiers={PLAN, SECT_B})
    for value in ("1:50", "GRUNNMYND1:50", "GRUNNMYND 1:50", "1/20"):
        status, note, inspect = verify_identifier_evidence(
            value, text_seen=value, evidence_text="view title", ctx=ctx
        )
        assert status == VALID_CONTEXTUAL_LABEL, value
        assert inspect is True
        assert classify_reference_identifier(value, ctx) == REF_KIND_SCALE


def test_view_title_is_not_a_reference_target():
    ctx = _ctx(known_identifiers={PLAN, SECT_B})
    for value in ("GRUNNMYND", "SNID", "SNIÐ", "ÁSÝND"):
        status, _note, _inspect = verify_identifier_evidence(
            value, text_seen=value, evidence_text="view", ctx=ctx
        )
        assert status == VALID_CONTEXTUAL_LABEL, value
        kind = classify_reference_identifier(value, ctx)
        assert kind == REF_KIND_VIEW_TITLE, (value, kind)


def test_project_number_is_not_a_reference_target():
    ctx = _ctx(known_identifiers={PLAN, DETAIL})
    assert ctx.project_number_like("77031")
    status, _note, _inspect = verify_identifier_evidence(
        "77031", text_seen="Verknúmer 77031", evidence_text="project number", ctx=ctx
    )
    assert status == VALID_CONTEXTUAL_LABEL
    assert classify_reference_identifier("77031", ctx) == REF_KIND_PROJECT


def test_drawing_number_is_never_reclassified():
    ctx = _ctx(known_identifiers={PLAN, SECT_B})
    assert classify_reference_identifier(SECT_B, ctx) == REF_KIND_DRAWING
    # A shape-valid external number absent from the manifest stays a possible
    # external reference (unverified), not a contextual label.
    external = "77031-TC-902-20200-3-10-001"
    status, _note, _inspect = verify_identifier_evidence(
        external, text_seen="fyrir smáatriði", evidence_text=None, ctx=ctx
    )
    assert status == VALID_UNVERIFIED_REF


def test_legitimate_short_references_are_not_categorically_rejected():
    # E01 / S02 / 001 are legitimate short references in some projects; the
    # classifier must NOT mistake them for view titles / scale / body text.
    ctx = _ctx(known_identifiers={PLAN})
    for value in ("E01", "S02", "001"):
        assert classify_reference_identifier(value, ctx) == REF_KIND_MARKER, value
        # The existing short-label path (not the contextual path) decides them.
        status, _note, _inspect = verify_identifier_evidence(
            value, text_seen=value, evidence_text="marker", ctx=ctx
        )
        assert status != VALID_CONTEXTUAL_LABEL, value


def test_body_annotation_is_provisional_unless_corroborated():
    ctx = _ctx(known_identifiers={PLAN})
    assert classify_reference_identifier("DET01", ctx) == REF_KIND_BODY
    status, _note, inspect = verify_identifier_evidence(
        "DET01", text_seen="DET 01", evidence_text="body label", ctx=ctx
    )
    assert status == VALID_UNVERIFIED_REF and inspect is True
    # When the native text actually contains it, it is trusted (no override).
    ctx2 = _ctx(known_identifiers={PLAN}, source_text="SKÝRING DET 01 nánar")
    status2, _n2, _i2 = verify_identifier_evidence(
        "DET01", text_seen="DET 01", evidence_text="body label", ctx=ctx2
    )
    assert status2 is None


# ---------------------------------------------------------------------------
# Checkpoint D — unsupported discrepancy containment
# ---------------------------------------------------------------------------


def test_bare_marker_missing_target_is_not_promoted():
    # Exactly the vq15 false positive: a standalone marker number claimed as a
    # missing / broken relationship target.
    for category in ("missing_or_unresolved_target", "broken_or_conflicting_relationship"):
        pot = _Pot(category, "marker 1 has no matching target drawing", target="1")
        q = qualify_potential(pot, has_coordinates=True)
        assert q.materialize is False, category
        assert q.severity == SEV_INQUIRY


def test_genuine_missing_reference_is_still_promoted():
    # A real missing drawing cited by its full number must still materialise.
    pot = _Pot("missing_or_unresolved_target",
               "section 1 references 77031-TC-902-20200-3-10-001 which is absent",
               target="77031-TC-902-20200-3-10-001")
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is True


def test_graph_grounded_short_target_is_still_promoted():
    # A short target is admissible when the run's reference graph grounds it.
    pot = _Pot("missing_or_unresolved_target", "missing target E01", target="E01")
    q = qualify_potential(pot, has_coordinates=True, target_known=True)
    assert q.materialize is True


def test_native_text_corroboration_grounds_a_short_target():
    pot = _Pot("broken_or_conflicting_relationship", "the E01 link looks broken",
               target="S02")
    q = qualify_potential(pot, has_coordinates=True, source_corroborated=True)
    assert q.materialize is True


def test_marker_target_conflict_promotion_is_unchanged():
    # The new gate is scoped to relationship/missing categories only.
    pot = _Pot("conflicting_marker_target", "marker 1 vs 2", target="ZZ1", requires=True)
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is True


# ---------------------------------------------------------------------------
# Checkpoint G — raw-model vs. final-system chain for the Phase 5G failures
# ---------------------------------------------------------------------------


def test_frozen_phase5g_summary_is_referenced_not_recomputed():
    assert PHASE5G_FROZEN_SUMMARY["reference"] == "snapshots/phase5g/phase5g-live-vision.json"
    assert PHASE5G_FROZEN_SUMMARY["correct"] == 11
    assert PHASE5G_FROZEN_SUMMARY["cases"] == 16
    assert PHASE5G_FROZEN_SUMMARY["thinking_enabled"] is False


def test_chain_contains_raw_errors_but_no_final_findings():
    result = run_chain()
    summary = result["summary"]
    # Raw model errors are preserved (the frozen 5G picture is not rewritten).
    assert summary["raw_model_false_positives"] >= 5
    assert "GRUNNMYND1:50" in summary["raw_false_positive_terms"]
    assert "77031" in summary["raw_false_positive_terms"]
    assert "1" in summary["raw_false_positive_terms"]
    assert summary["raw_model_false_negatives"] == 1
    assert "77031-TC-902-20000-2-10-E01" in summary["raw_false_negative_terms"]
    # The final system promotes no unsupported finding from these cases.
    assert summary["final_system_false_positives"] == 0
    assert summary["final_false_positive_terms"] == []


def test_chain_reports_where_each_claim_is_rejected_or_downgraded():
    vq02 = evaluate_case("vq02_plan_section_ref_unresolved").to_dict()
    assert any(
        r["disposition"] == "rejected_as_contextual_label"
        and r["reference_kind"] == "scale_label"
        for r in vq02["rejected_claims"]
    )
    vq03 = evaluate_case("vq03_detail_identity").to_dict()
    assert any(r["target_identifier"] == "77031" for r in vq03["rejected_claims"])
    vq15 = evaluate_case("vq15_clean_sheet").to_dict()
    assert vq15["materialized_findings"] == []
    assert all(r["disposition"] == "not_materialized" for r in vq15["rejected_claims"])
    vq01 = evaluate_case("vq01_plan_section_ref_clean").to_dict()
    assert vq01["final_disposition"] == "no_claim"


# ---------------------------------------------------------------------------
# Checkpoint D (controller path) — a localized tile cannot promote vq15
# ---------------------------------------------------------------------------


_VQ15_PAYLOAD = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [],
    "markers": [{"marker_label": "1", "marker_kind": "section",
                 "image_x": 300, "image_y": 240, "evidence_text": "section marker 1"}],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Merki vísar á teikningu sem finnst ekki.",
         "evidence_text": "section marker 1 has no matching target drawing",
         "target_identifier": "1", "image_x": 300, "image_y": 240,
         "confidence": "high", "requires_further_inspection": False},
        {"category": "broken_or_conflicting_relationship",
         "explanation_is": "Tenging virðist brostin.",
         "evidence_text": "relationship around marker 1 appears broken",
         "target_identifier": "1", "image_x": 300, "image_y": 240,
         "confidence": "high", "requires_further_inspection": False},
    ],
    "regions_requiring_deeper_inspection": [],
}


def test_localized_tile_cannot_promote_a_bare_marker_finding(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(PLAN)
              + callout_spans(ELEV, "1", marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-p5h-vq15")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=True)
    vc = VisualController(
        db, cfg, vision_config=vcfg,
        provider=ScriptedVisionProvider(
            responses={"page_overview": _VQ15_PAYLOAD, "tile": _VQ15_PAYLOAD}
        ),
    )
    outcome = vc.run(run_id, phase="discovery")
    # The tile task renders at high resolution, so the short marker is a
    # *localized* short label — yet the relationship gate still refuses it.
    assert vc.store.list_visual_findings(run_id, outcome.visual_run_id) == []
    # And the marker is still preserved as a raw observation.
    potentials = [o for o in vc.store.list_observations(outcome.visual_run_id)
                  if o["observation_type"] == "potential_inconsistency"]
    assert potentials
    db.close()


# ---------------------------------------------------------------------------
# Checkpoint E — deterministic marker→target association from native text
# ---------------------------------------------------------------------------


def test_native_text_supplies_the_marker_to_target_association(tmp_path):
    """The E01 association the model missed (vq01) is deterministically present.

    With the native PDF text layer available, the Phase 2 reference pipeline
    links the section marker ``1`` to the drawing number it sits directly above —
    no model is required and nothing is invented.
    """
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(PLAN)
              + callout_spans(ELEV, "1", marker_x=320, marker_y=220, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-p5h-e01")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    labels, targets = page_marker_target_map(db, run_id, mapping["plan.pdf"])
    assert labels.get("1") == 1
    assert targets.get("1") == {ELEV}
    db.close()


# ---------------------------------------------------------------------------
# Checkpoint F — fair assessment of the ambiguous vq04 case
# ---------------------------------------------------------------------------


def test_ambiguous_case_is_documented_and_frozen_score_is_untouched():
    assessment = ambiguous_case_assessment()
    assert assessment["case_id"] == "vq04_detail_callout_consistent"
    assert assessment["fixture_is_ambiguous"] is True
    assert assessment["frozen_score_modified"] is False
    assert assessment["honest_abstention_remains_valid"] is True
    assert assessment["clarified_case_id"] == "vq2_clarified_callout"
