"""Phase 4D.1 crop-aware, two-sided comparison regression tests (offline).

These exercise the *production* controller path
(``VisualController.plan`` -> ``run`` -> ``_store_observation_extraction`` ->
``_store_comparison``), proving:

* cross-drawing comparisons render high-resolution source/target crops (not two
  low-resolution full pages), taken from persisted Phase 2/3 evidence anchors;
* a target crop is never guessed when no reliable location exists;
* each side's structured observations are persisted independently and reused;
* missing structured fields in the final model response do not destroy a
  comparison built from persisted observations;
* a wrong model verdict is suppressed and never becomes a trusted link;
* re-runs do not overwrite valid existing evidence;
* comparison state/completeness and bounded follow-ups are recorded.

No live API call is made and no real drawing is used.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from bim_engine.config import Config
from bim_engine.constants import (
    CMP_INSUFFICIENT,
    CMP_ROLE_SOURCE,
    CMP_ROLE_TARGET,
    COMPARISON_TYPE_NUMERIC,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_MODEL_CONFLICT,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    REGION_REQUIRED,
    VALID_QUARANTINED,
    VIS_PHASE_COMPARE,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database, utcnow
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_comparison import (
    build_completeness,
    derive_comparison_state,
    infer_comparison_type,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_evidence import target_evidence
from bim_engine.visual_planning import VisualPlanner
from bim_engine.visual_schema import ValidationContext, validate_observation_extraction
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
A43 = "77031-TC-902-20000-1-10-A43"


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------


def _setup(tmp_path, run_id, *, reciprocal=True):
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
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    if reciprocal:
        _insert_reference(db, run_id, uid2, A41, x0=300, y0=400,
                          resolved_target_page_uid=uid)
    return db, cfg, run_id, mapping, src


def _insert_reference(db, run_id, page_uid, target, *, x0, y0,
                      resolved_target_page_uid=None):
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, x0, y0, x1, y1, method, rule_version, "
            "created_at, resolution_status, resolved_target_page_uid, is_self_reference) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (run_id, page_uid, f"recip-{target}-{page_uid[:6]}", "callout_target",
             target, target, x0, y0, x0 + 40, y0 + 12, "manual", "test", utcnow(),
             "resolved_unique", resolved_target_page_uid),
        )
        return int(cur.lastrowid)


def _extract_payload(observations):
    return {"observations": observations, "regions_requiring_deeper_inspection": []}


def _edim(element, prop, value, unit="mm", *, ctype=COMPARISON_TYPE_NUMERIC, datum=None):
    o = {
        "observation_type": "dimension", "comparison_type": ctype,
        "element_identifier": element, "property": prop,
        "text_seen": value, "unit": unit,
        "image_x": 120, "image_y": 120, "evidence_text": "dimension label",
        "confidence": "high", "requires_further_inspection": False,
    }
    if datum is not None:
        o["datum"] = datum
    return o


def _verdict(outcome, **over):
    base = {
        "outcome": outcome, "both_sides_examined": True, "confidence": "high",
        "explanation_is": "samanburdur", "limitations_is": "",
    }
    base.update(over)
    return base


def _vcfg():
    return VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=True)


def _run(tmp_path, run_id, *, source_obs, target_obs, verdict, reciprocal=True,
         phase=VIS_PHASE_COMPARE):
    db, cfg, run_id, mapping, src = _setup(tmp_path, run_id, reciprocal=reciprocal)
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    responses = {
        f"observation_extract:{uid}": _extract_payload(source_obs),
        f"observation_extract:{uid2}": _extract_payload(target_obs),
        f"cross_compare:{uid}": verdict,
    }
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses=responses))
    outcome = vc.run(run_id, phase=phase)
    return db, vc, run_id, mapping, src, outcome


def _comparison(db, vrid):
    return db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ? ", (vrid,)
    ).fetchone()


# ---------------------------------------------------------------------------
# 1–5. Deterministic comparison from independently persisted observations
# ---------------------------------------------------------------------------


def test_same_element_different_dimension_is_different_and_suppresses_wrong_verdict(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-conflict",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],
        verdict=_verdict("consistent"),  # correct extraction, wrong verdict
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    assert row["disagreement_status"] == DISAGREE_MODEL_VS_EVIDENCE
    assert row["comparison_state"] == CSTATE_MODEL_CONFLICT
    # A disputed "consistent" verdict must not become a trusted link.
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_links WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()["n"] == 0
    db.close()


def test_equal_dimension_in_different_units_is_equal(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-units",
        source_obs=[_edim("col:C4", "height", "2000", "mm")],
        target_obs=[_edim("col:C4", "height", "2", "m")],
        verdict=_verdict("consistent"),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_links WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()["n"] == 1
    db.close()


def test_different_elements_are_not_comparable(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-elements",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B13", "depth", "250")],
        verdict=_verdict("insufficient_evidence", both_sides_examined=False),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    db.close()


def test_different_elevation_datums_are_not_comparable(tmp_path):
    from bim_engine.constants import COMPARISON_TYPE_ELEVATION

    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-datum",
        source_obs=[_edim("slab:S1", "top_level", "+5200", "",
                          ctype=COMPARISON_TYPE_ELEVATION, datum="A")],
        target_obs=[_edim("slab:S1", "top_level", "+5200", "",
                          ctype=COMPARISON_TYPE_ELEVATION, datum="B")],
        verdict=_verdict("insufficient_evidence"),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    db.close()


def test_missing_structured_fields_in_final_response_do_not_destroy_comparison(tmp_path):
    # The comparison response omits every structured field; the deterministic
    # result is still built from the independently persisted observations.
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-missing-fields",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],
        verdict=_verdict("insufficient_evidence", both_sides_examined=False),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    db.close()


# ---------------------------------------------------------------------------
# Crop-aware planning + coordinate integrity
# ---------------------------------------------------------------------------


def test_planner_attaches_high_resolution_crops_from_evidence_anchors(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, "run-4d1-plan")
    planner = VisualPlanner(db)
    compares = planner.plan_cross_comparisons(run_id)
    assert compares and all(t.task_kind == VTASK_CROSS_COMPARE for t in compares)
    t = compares[0]
    # Source crop is anchored on the Phase 2 reference; the reciprocal reference
    # on the target page anchors the target crop.
    assert t.region and t.region.get("anchor_x") is not None
    assert t.target_region and t.target_region.get("anchor_x") is not None
    # Source context overview + source crop + target overview + target crop.
    assert t.n_images == 4
    extract = planner.plan_comparison_extractions(run_id)
    roles = {t.context.get("comparison_role") for t in extract}
    assert roles == {CMP_ROLE_SOURCE, CMP_ROLE_TARGET}
    assert all(t.task_kind == VTASK_OBSERVATION_EXTRACT for t in extract)
    db.close()


def test_target_region_is_not_guessed_without_reciprocal_evidence(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, "run-4d1-plan-noloop",
                                           reciprocal=False)
    planner = VisualPlanner(db)
    t = planner.plan_cross_comparisons(run_id)[0]
    assert t.region and t.region.get("anchor_x") is not None
    # No reliable target-view location: never invented.
    assert t.target_region is None
    assert t.context.get("target_region_known") is False
    assert t.n_images == 3
    # The deterministic evidence selector agrees.
    loc = target_evidence(db, run_id, mapping["elev.pdf"], source_page_uid=mapping["plan.pdf"],
                          source_identifier=A41)
    assert loc is None
    db.close()


def test_rendered_evidence_includes_both_crops_and_overviews(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-render",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],
        verdict=_verdict("consistent"),
    )
    kinds = {r["render_kind"] for r in db.conn.execute(
        "SELECT render_kind FROM visual_renders WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    )}
    assert "cross_compare" in kinds        # the high-resolution crops
    assert "page_overview" in kinds        # whole-page context
    db.close()


def test_observation_coordinates_map_within_source_page(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-coords",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],
        verdict=_verdict("consistent"),
    )
    rows = db.conn.execute(
        "SELECT page_uid, pdf_x0, pdf_y0, comparison_role FROM visual_observations "
        "WHERE visual_run_id = ? AND comparison_group IS NOT NULL",
        (outcome.visual_run_id,),
    ).fetchall()
    assert {r["comparison_role"] for r in rows} == {CMP_ROLE_SOURCE, CMP_ROLE_TARGET}
    page_dims = dict(db.conn.execute("SELECT page_uid, width_pt FROM pages").fetchall())
    for r in rows:
        assert r["pdf_x0"] is not None and r["pdf_y0"] is not None
        assert 0 <= r["pdf_x0"] <= page_dims[r["page_uid"]]
        assert 0 <= r["pdf_y0"]
    db.close()


# ---------------------------------------------------------------------------
# Missing target-view location: limitation + bounded follow-up
# ---------------------------------------------------------------------------


def test_missing_target_region_yields_insufficient_and_bounded_followup(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-followup",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],  # overview-only -> quarantined
        verdict=_verdict("insufficient_evidence", both_sides_examined=False),
        reciprocal=False,
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_INSUFFICIENT
    assert row["followup_required"] == 1
    regions = vc.store.list_regions(outcome.visual_run_id, status=REGION_REQUIRED)
    assert any(r["source"] == "comparison_missing_observation" for r in regions)
    completeness = row["completeness_json"]
    assert "target_value_extracted" in completeness
    db.close()


# ---------------------------------------------------------------------------
# Reuse / rerun does not overwrite valid evidence
# ---------------------------------------------------------------------------


def test_rerun_does_not_duplicate_or_overwrite_valid_observations(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-rerun",
        source_obs=[_edim("beam:B12", "depth", "300")],
        target_obs=[_edim("beam:B12", "depth", "250")],
        verdict=_verdict("consistent"),
    )
    vrid = outcome.visual_run_id
    before = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    # Force one extraction task back to pending (as an interrupted resume would).
    task = db.conn.execute(
        "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND task_kind = ? LIMIT 1",
        (vrid, VTASK_OBSERVATION_EXTRACT),
    ).fetchone()
    db.conn.execute("UPDATE visual_tasks SET status='pending' WHERE task_id = ?",
                    (task["task_id"],))
    db.conn.commit()
    vc.run(run_id, visual_run_id=vrid, resume=True)
    after = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert after == before, "a rerun must not duplicate/overwrite valid observations"
    db.close()


# ---------------------------------------------------------------------------
# Short labels, fabrication, state/completeness derivations
# ---------------------------------------------------------------------------


def test_valid_short_section_marker_from_crop_is_supported_and_compared(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4d1-short",
        source_obs=[_edim("ref:s", "section_number", "3", "",
                          ctype="section_detail_identifier")],
        target_obs=[_edim("ref:s", "section_number", "3", "",
                          ctype="section_detail_identifier")],
        verdict=_verdict("consistent"),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_EQUAL
    db.close()


def test_fabricated_identifier_in_extraction_is_quarantined():
    ctx = ValidationContext(page_uid="p", render_kind="observation_extract",
                            source_text="section marker 3")
    obj = _extract_payload([{
        "observation_type": "cross_reference",
        "text_seen": "77031-TC-902-99999-1-10-ZZ9",
        "target_identifier": "77031-TC-902-99999-1-10-ZZ9",
        "evidence_text": "read", "confidence": "high",
    }])
    out = validate_observation_extraction(obj, ctx, comparison_group="g", comparison_role="source")
    assert out.observations[0].validation_status == VALID_QUARANTINED


def test_infer_comparison_type_is_conservative():
    from bim_engine.visual_comparison import StructuredObservation

    numeric = StructuredObservation(comparison_type="", observed_label="300 mm")
    other = StructuredObservation(comparison_type="", observed_label="250 mm")
    assert infer_comparison_type(numeric, other) == COMPARISON_TYPE_NUMERIC
    assert infer_comparison_type(
        StructuredObservation(comparison_type="", observed_label="abc"),
        StructuredObservation(comparison_type="", observed_label="def"),
    ) is None


def test_derive_state_and_completeness_flags():
    from bim_engine.visual_comparison import ComparisonResult, VerdictCrossCheck

    det = ComparisonResult(comparison_type=COMPARISON_TYPE_NUMERIC,
                           outcome=DCMP_DIFFERENT, comparable=True, reason="x")
    cross = VerdictCrossCheck("consistent", DCMP_DIFFERENT,
                              DISAGREE_MODEL_VS_EVIDENCE, True, "conflict")
    assert derive_comparison_state(det, cross) == CSTATE_MODEL_CONFLICT
    assert derive_comparison_state(det, None) == CSTATE_COMPARABLE_DIFFERENT
    completeness = build_completeness(
        source_evidence_available=True, target_evidence_available=True,
        source_value_extracted=True, target_value_extracted=True,
        identity_established=True, unit_datum_compatible=True,
        deterministic_completed=True, model_interpretation_completed=True,
        disagreement=True, followup_required=False, state=CSTATE_MODEL_CONFLICT,
    )
    assert completeness["comparison_state"] == CSTATE_MODEL_CONFLICT
    assert completeness["evidence_vs_model_disagreement"] is True


# ---------------------------------------------------------------------------
# Authorization gate + source integrity
# ---------------------------------------------------------------------------


def test_live_cloud_comparison_blocks_without_collection_consent(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, "run-4d1-auth")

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

    vcfg = VisionConfig(provider="openai_compatible", model="m",
                        authorized=True, collection_authorized=False)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=FakeLiveProvider())
    outcome = vc.run(run_id, phase=VIS_PHASE_COMPARE)
    assert outcome.status == "blocked"
    assert "collection" in (outcome.blocked_reason or "").lower()
    db.close()


def test_comparison_run_does_not_mutate_source_pdfs(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, "run-4d1-integrity")
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in Path(src).rglob("*.pdf")}
    vc = VisualController(
        db, cfg, vision_config=_vcfg(),
        provider=ScriptedVisionProvider(responses={
            f"observation_extract:{mapping['plan.pdf']}": _extract_payload(
                [_edim("beam:B12", "depth", "300")]),
            f"observation_extract:{mapping['elev.pdf']}": _extract_payload(
                [_edim("beam:B12", "depth", "250")]),
            f"cross_compare:{mapping['plan.pdf']}": _verdict("consistent"),
        }),
    )
    vc.run(run_id, phase=VIS_PHASE_COMPARE)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in Path(src).rglob("*.pdf")}
    assert before == after
    db.close()
