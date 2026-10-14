"""Phase 4C.1 cross-drawing comparison reliability regression tests (offline).

Covers the deterministic comparison layer, model-verdict disagreement handling,
short-label / fragment evidence validation, the expanded synthetic benchmark
(extraction scored separately from comparison and verdict), persistence and
review-status preservation. No live API call is made and no real drawing is used.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.benchmark import (
    BENCH_COMPARE,
    BenchmarkCase,
    answer_leak_terms,
    audit_case_no_leak,
    run_benchmark,
    run_case,
    structured_pair,
)
from bim_engine.benchmark_fixtures import comparison_cases, synthetic_cases
from bim_engine.config import Config
from bim_engine.constants import (
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DCMP_SOURCE_CONFLICT,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_NOT_CROSS_CHECKED,
    DISAGREE_UNSUPPORTED,
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_SHORT_LABEL_SUPPORTED,
    VTASK_CROSS_COMPARE,
)
from bim_engine.indexing import IndexingController
from bim_engine.profiles import norm_identifier
from bim_engine.storage import Database, utcnow
from bim_engine.vision import ProviderCapabilities, ScriptedVisionProvider, VisionConfig, VisionResponse
from bim_engine.visual_comparison import (
    StructuredObservation,
    compare_observations,
    cross_check_verdict,
    derive_comparison_state,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import PlannedTask
from bim_engine.visual_schema import (
    ValidationContext,
    validate_discovery,
    verify_short_label_evidence,
)
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
A43 = "77031-TC-902-20000-1-10-A43"
A44 = "77031-TC-902-20000-1-10-A44"


def _obs(**kw) -> StructuredObservation:
    base = dict(
        comparison_type=COMPARISON_TYPE_NUMERIC,
        observed_label="",
        evidence_level=OBS_EVIDENCE_LOCALIZED,
    )
    base.update(kw)
    return StructuredObservation(**base)


def _pair(**kw) -> tuple[StructuredObservation, StructuredObservation]:
    return _obs(**kw), _obs(**kw)


# ---------------------------------------------------------------------------
# Deterministic comparison semantics
# ---------------------------------------------------------------------------


def test_equivalent_units_compare_equal():
    s = _obs(observed_label="2000 mm", unit="mm",
             element_identifier="col:C4", property_name="height")
    t = _obs(observed_label="2 m", unit="m",
             element_identifier="col:C4", property_name="height")
    r = compare_observations(s, t)
    assert r.outcome == DCMP_EQUAL and r.comparable


def test_same_family_different_value_is_different():
    s = _obs(observed_label="2000 mm", element_identifier="col:C4", property_name="height")
    t = _obs(observed_label="2.5 m", element_identifier="col:C4", property_name="height")
    assert compare_observations(s, t).outcome == DCMP_DIFFERENT


def test_different_elements_are_not_comparable():
    s = _obs(observed_label="200", element_identifier="beam:B12", property_name="width")
    t = _obs(observed_label="250", element_identifier="beam:B13", property_name="width")
    r = compare_observations(s, t)
    assert r.outcome == DCMP_NOT_COMPARABLE and not r.comparable


def test_legitimate_unrelated_dimensions_not_comparable():
    # Similar labels/positions do not make two dimensions the same element.
    s = _obs(observed_label="1200", element_identifier="door:D1", property_name="width")
    t = _obs(observed_label="1200", element_identifier="door:D2", property_name="width")
    assert compare_observations(s, t).outcome == DCMP_NOT_COMPARABLE


def test_different_elevation_datums_not_comparable():
    s = _obs(comparison_type=COMPARISON_TYPE_ELEVATION, observed_label="+5200",
             datum="A", element_identifier="slab:S1", property_name="top_level")
    t = _obs(comparison_type=COMPARISON_TYPE_ELEVATION, observed_label="+5200",
             datum="B", element_identifier="slab:S1", property_name="top_level")
    r = compare_observations(s, t, comparison_type=COMPARISON_TYPE_ELEVATION)
    assert r.outcome == DCMP_NOT_COMPARABLE


def test_same_elevation_same_datum_equal():
    s = _obs(comparison_type=COMPARISON_TYPE_ELEVATION, observed_label="+5200",
             datum="A", element_identifier="slab:S1", property_name="top_level")
    t = _obs(comparison_type=COMPARISON_TYPE_ELEVATION, observed_label="5200",
             datum="A", element_identifier="slab:S1", property_name="top_level")
    assert compare_observations(s, t).outcome == DCMP_EQUAL


def test_missing_evidence_is_insufficient():
    s = _obs(observed_label="300", element_identifier="dim:d1", property_name="length",
             evidence_level=OBS_EVIDENCE_QUARANTINED)
    t = _obs(observed_label="450", element_identifier="dim:d1", property_name="length")
    assert compare_observations(s, t).outcome == DCMP_INSUFFICIENT


def test_native_text_conflict_is_reported_as_source_conflict():
    s = _obs(observed_label="300", element_identifier="dim:d1", property_name="length",
             native_text_value="350")
    t = _obs(observed_label="300", element_identifier="dim:d1", property_name="length")
    assert compare_observations(s, t).outcome == DCMP_SOURCE_CONFLICT


def test_verified_identifier_disagreement_is_different():
    s = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A43,
             element_identifier="ref:y", property_name="referenced_target")
    t = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A44,
             element_identifier="ref:y", property_name="referenced_target")
    r = compare_observations(s, t, comparison_type=COMPARISON_TYPE_REFERENCE_TARGET)
    assert r.outcome == DCMP_DIFFERENT


def test_unparseable_numeric_is_insufficient_not_different():
    s = _obs(observed_label="approx 200", element_identifier="dim:d", property_name="length")
    t = _obs(observed_label="250", element_identifier="dim:d", property_name="length")
    assert compare_observations(s, t).outcome == DCMP_INSUFFICIENT


# ---------------------------------------------------------------------------
# Model-verdict cross-check
# ---------------------------------------------------------------------------


def _det(outcome):
    from bim_engine.visual_comparison import ComparisonResult

    return ComparisonResult(
        comparison_type=COMPARISON_TYPE_NUMERIC, outcome=outcome,
        comparable=outcome in (DCMP_EQUAL, DCMP_DIFFERENT), reason="test",
    )


def test_correct_extraction_but_wrong_consistency_verdict_is_a_conflict():
    cross = cross_check_verdict(CMP_CONSISTENT, _det(DCMP_DIFFERENT), both_sides_examined=True)
    assert cross.status == DISAGREE_MODEL_VS_EVIDENCE and cross.conflicting


def test_contradiction_without_comparable_evidence_is_unsupported():
    # A definite contradiction asserted over non-comparable evidence is a class-B
    # unsupported claim, not a class-A conflict with verified evidence.
    cross = cross_check_verdict(CMP_CONTRADICTION, _det(DCMP_NOT_COMPARABLE),
                                both_sides_examined=True)
    assert cross.status == DISAGREE_UNSUPPORTED
    assert cross.conflicting is False
    assert cross.unsupported is True and cross.requires_review is True
    from bim_engine.constants import CSTATE_UNSUPPORTED
    assert derive_comparison_state(_det(DCMP_NOT_COMPARABLE), cross) == CSTATE_UNSUPPORTED


def test_contradiction_on_verified_difference_agrees():
    cross = cross_check_verdict(CMP_CONTRADICTION, _det(DCMP_DIFFERENT), both_sides_examined=True)
    assert cross.status == DISAGREE_AGREE and not cross.conflicting


def test_consistent_on_verified_equal_agrees():
    cross = cross_check_verdict(CMP_CONSISTENT, _det(DCMP_EQUAL), both_sides_examined=True)
    assert cross.status == DISAGREE_AGREE


def test_model_deferral_is_not_cross_checked_not_agreement():
    cross = cross_check_verdict(CMP_INSUFFICIENT, _det(DCMP_DIFFERENT), both_sides_examined=True)
    assert cross.status == DISAGREE_NOT_CROSS_CHECKED


def test_one_sided_definite_verdict_is_a_conflict():
    cross = cross_check_verdict(CMP_CONSISTENT, _det(DCMP_EQUAL), both_sides_examined=False)
    assert cross.status == DISAGREE_MODEL_VS_EVIDENCE


# ---------------------------------------------------------------------------
# Short-label / fragment evidence validation
# ---------------------------------------------------------------------------


def _overview_ctx(source_text=""):
    return ValidationContext(page_uid="p", render_kind="page_overview", source_text=source_text)


def _tile_ctx(source_text=""):
    return ValidationContext(page_uid="p", render_kind="tile", source_text=source_text)


def test_fabricated_bare_digit_from_overview_is_quarantined():
    status, note, inspect = verify_short_label_evidence("7", ctx=_overview_ctx(), localized=True)
    assert status == VALID_OVERVIEW_ONLY_SMALL_TEXT and inspect is True


def test_overview_only_small_text_observation_not_trusted():
    obj = {"observations": [{
        "observation_type": "visible_text", "text_seen": "7",
        "evidence_text": "small label", "confidence": "high",
    }], "potential_inconsistencies": [], "markers": [],
        "regions_requiring_deeper_inspection": []}
    out = validate_discovery(obj, _overview_ctx())
    assert out.observations[0].validation_status == VALID_OVERVIEW_ONLY_SMALL_TEXT
    assert out.observations[0].requires_further_inspection is True


def test_valid_short_marker_with_crop_evidence_is_supported():
    obj = {"observations": [], "potential_inconsistencies": [],
           "markers": [{"marker_label": "3", "marker_kind": "section",
                        "image_x": 40, "image_y": 60, "evidence_text": "bubble"}],
           "regions_requiring_deeper_inspection": []}
    out = validate_discovery(obj, _tile_ctx())
    assert out.symbols[0].validation_status == VALID_SHORT_LABEL_SUPPORTED
    assert out.symbols[0].requires_further_inspection is False


def test_short_label_corroborated_by_native_text_is_trusted():
    status, _note, inspect = verify_short_label_evidence(
        "3", ctx=_overview_ctx(source_text="SNIÐ 1:50   3   77031-TC"), localized=False
    )
    assert status is None and inspect is False


def test_fragment_without_coordinates_is_quarantined():
    status, _note, inspect = verify_short_label_evidence(
        "-003", ctx=ValidationContext(page_uid="p"), localized=False
    )
    assert status == "quarantined_unverified_identifier" and inspect is True


def test_overview_small_text_potential_is_quarantined():
    obj = {"observations": [], "markers": [],
           "potential_inconsistencies": [{
               "category": "missing_or_unresolved_target",
               "explanation_is": "fragment", "evidence_text": "7",
               "target_identifier": "7", "image_x": 10, "image_y": 10,
               "confidence": "high", "requires_further_inspection": False,
           }],
           "regions_requiring_deeper_inspection": []}
    out = validate_discovery(obj, _overview_ctx())
    assert out.potential[0].validation_status == VALID_OVERVIEW_ONLY_SMALL_TEXT


# ---------------------------------------------------------------------------
# Benchmark: extraction vs comparison vs verdict separation
# ---------------------------------------------------------------------------


def _comparison_responder(outcome, source_value=None, target_value=None):
    cases = comparison_cases()
    fp_map = {c.request_fingerprint(): c for c in cases}

    def responder(request):
        payload = {
            "outcome": outcome, "both_sides_examined": True, "confidence": "high",
            "explanation_is": "x", "source_value": source_value,
            "target_value": target_value, "limitations_is": "",
        }
        return json.dumps(payload)

    return responder


def test_comparison_benchmark_perfect_responder_all_correct():
    cases = comparison_cases()
    perfect = {}
    for c in cases:
        echo = c.model_echo
        perfect[c.request_fingerprint()] = json.dumps({
            "outcome": echo["outcome"],
            "both_sides_examined": echo.get("both_sides_examined", True),
            "confidence": "high", "explanation_is": "x",
            "source_value": echo.get("source_value"),
            "target_value": echo.get("target_value"), "limitations_is": "",
        })
    provider = ScriptedVisionProvider(
        responder=lambda req: perfect[req.request_fingerprint]
    )
    report = run_benchmark(cases, provider, mode="offline")
    m = report.metrics()["totals"]
    assert m["cases"] == len(cases)
    assert m["correct"] == m["cases"]
    assert m["comparison_correct"] == m["comparison_evaluated"]
    assert m["extraction_correct"] == m["extraction_evaluated"]
    # The labelled set deliberately contains one false-consistency and one
    # false-conflict model verdict (each scripted via model_echo); the harness
    # must count them while still scoring its own evaluation as correct.
    assert m["false_consistency"] >= 1 and m["false_conflict"] >= 1


def test_false_consistency_responder_is_detected():
    cases = comparison_cases()
    provider = ScriptedVisionProvider(
        responder=_comparison_responder(CMP_CONSISTENT)
    )
    report = run_benchmark(cases, provider, mode="offline")
    m = report.metrics()["totals"]
    # A model that always says "consistent" is caught on the real differences.
    assert m["false_consistency"] >= 1
    # The deterministic comparison itself is unaffected and still correct.
    assert m["comparison_correct"] == m["comparison_evaluated"]


def test_wrong_extraction_high_confidence_flags_extraction_only():
    cases = [c for c in comparison_cases() if c.case_id == "struct_equivalent_units"]
    assert cases
    provider = ScriptedVisionProvider(
        responder=_comparison_responder(
            CMP_CONSISTENT, source_value="9999 mm", target_value="9 m"
        )
    )
    report = run_benchmark(cases, provider, mode="offline")
    result = report.results[0]
    assert result.extraction_correct is False
    assert result.comparison_correct is True
    assert "extraction mismatch" in " ".join(result.notes)


def test_comparison_benchmark_no_leaked_ground_truth():
    for case in comparison_cases():
        audit_case_no_leak(case)  # must not raise
        prompt = norm_identifier(case.system_prompt + case.user_prompt)
        # The declared ground-truth answer terms must never be in the prompt.
        assert all(norm_identifier(t) not in prompt for t in answer_leak_terms(case))
        # Long identifier labels that form part of the observed evidence must not
        # leak either (short markers may legitimately appear in the objective).
        for obs in (case.observations or {}).values():
            label = obs.get("observed_label") if isinstance(obs, dict) else None
            if label and len(norm_identifier(label)) >= 12:
                assert norm_identifier(label) not in prompt



def test_comparison_benchmark_stable_under_reordering():
    def _run(cases):
        perfect = {}
        for c in cases:
            echo = c.model_echo
            perfect[c.request_fingerprint()] = json.dumps({
                "outcome": echo["outcome"],
                "both_sides_examined": echo.get("both_sides_examined", True),
                "confidence": "high", "explanation_is": "x",
                "source_value": echo.get("source_value"),
                "target_value": echo.get("target_value"), "limitations_is": "",
            })
        provider = ScriptedVisionProvider(
            responder=lambda req: perfect[req.request_fingerprint]
        )
        report = run_benchmark(cases, provider, mode="offline")
        return {r.case_id: (r.deterministic_outcome, r.disagreement_status, r.correct)
                for r in report.results}

    forward = _run(comparison_cases())
    backward = _run(list(reversed(comparison_cases())))
    assert forward == backward


def test_synthetic_suite_still_includes_legacy_and_comparison_cases():
    cases, perfect, flawed = synthetic_cases()
    kinds = {c.task_kind for c in cases}
    assert BENCH_COMPARE in kinds
    ids = {c.case_id for c in cases}
    assert "struct_same_element_diff_dimension" in ids
    assert "marker_titleblock" in ids
    for c in cases:
        audit_case_no_leak(c)


# ---------------------------------------------------------------------------
# Controller integration: persistence, disagreement, quarantine
# ---------------------------------------------------------------------------


def _seed_two_pages(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf", "spans": title_block_spans(A41)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(A43)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def _vcfg():
    return VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=True)


def _insert_reference(db, run_id, page_uid, target):
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, method, rule_version, created_at, "
            "resolution_status, is_self_reference) VALUES(?,?,?,?,?,?,?,?,?,?,0)",
            (run_id, page_uid, "sync-ref-1", "callout_target", target, target,
             "manual", "test", utcnow(), "resolved_unique"),
        )
        return int(cur.lastrowid)


def test_controller_records_verdict_disagreement_and_suppresses_link(tmp_path):
    db, cfg, run_id, mapping = _seed_two_pages(tmp_path, "run-cmp")
    uid = mapping["plan.pdf"]
    uid2 = mapping["elev.pdf"]
    ref_id = _insert_reference(db, run_id, uid, A44)  # claims A44
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    vrun = vc.store.get_visual_run(vrid)
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": A43, "reference_id": ref_id},
    )
    obj = {"outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
           "source_value": A44, "target_value": A43, "explanation_is": "x",
           "limitations_is": ""}
    vc._store_comparison(vrun, task, obj, both_sides_available=True,
                         response=None, request=None)
    rows = vc.store.list_comparisons(run_id, vrid)
    assert rows and rows[-1]["deterministic_outcome"] == DCMP_DIFFERENT
    assert rows[-1]["disagreement_status"] == DISAGREE_MODEL_VS_EVIDENCE
    assert rows[-1]["comparison_type"] == COMPARISON_TYPE_REFERENCE_TARGET
    assert vc.store.disagreement_counts(vrid).get(DISAGREE_MODEL_VS_EVIDENCE, 0) == 1
    # A disputed "consistent" verdict must not become a trusted visual link.
    n_links = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_links WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert n_links == 0
    db.close()


def test_controller_records_agreement_when_values_match(tmp_path):
    db, cfg, run_id, mapping = _seed_two_pages(tmp_path, "run-cmp-ok")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    ref_id = _insert_reference(db, run_id, uid, A43)  # claims A43, target is A43
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    vrun = vc.store.get_visual_run(vrid)
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": A43, "reference_id": ref_id},
    )
    obj = {"outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
           "source_value": A43, "target_value": A43, "explanation_is": "x",
           "limitations_is": ""}
    vc._store_comparison(vrun, task, obj, both_sides_available=True,
                         response=None, request=None)
    row = vc.store.list_comparisons(run_id, vrid)[-1]
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_links WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"] == 1
    db.close()


def _small_setup(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "small.pdf", "spans": title_block_spans(A41),
              "width": 600, "height": 420}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


OVERVIEW_SHORT_PAYLOAD = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [],
    "markers": [{"marker_label": "9", "marker_kind": "section",
                 "image_x": 100, "image_y": 100, "evidence_text": "small bubble"}],
    "potential_inconsistencies": [{
        "category": "missing_or_unresolved_target",
        "explanation_is": "fragment", "evidence_text": "fragment 7",
        "target_identifier": "7", "image_x": 120, "image_y": 120,
        "confidence": "high", "requires_further_inspection": False,
    }],
    "regions_requiring_deeper_inspection": [],
}


def test_controller_quarantines_overview_short_marker_and_potential(tmp_path):
    db, cfg, run_id, mapping = _small_setup(tmp_path, "run-short")
    vc = VisualController(
        db, cfg, vision_config=_vcfg(),
        provider=ScriptedVisionProvider(
            responses={"page_overview": OVERVIEW_SHORT_PAYLOAD, "tile": OVERVIEW_SHORT_PAYLOAD}
        ),
    )
    outcome = vc.run(run_id, phase="discovery")
    # The bare "9" marker from the overview is preserved but quarantined.
    sym = db.conn.execute(
        "SELECT label, validation_status FROM visual_symbols WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchall()
    assert any(r["label"] == "9" and r["validation_status"] == VALID_OVERVIEW_ONLY_SMALL_TEXT
               for r in sym)
    regions = vc.store.list_regions(outcome.visual_run_id)
    assert any(r["source"] == "quarantined_short_label" for r in regions)
    # No fabricated/unsupported finding is promoted.
    assert vc.store.list_visual_findings(run_id, outcome.visual_run_id) == []
    db.close()


def test_comparison_benchmark_cases_are_labelled_synthetic():
    for c in comparison_cases():
        assert c.provenance["source"] == "synthetic"
        assert c.provenance["engineer_verified"] is False


def test_deterministic_comparison_is_retry_stable(tmp_path):
    db, cfg, run_id, mapping = _seed_two_pages(tmp_path, "run-retry")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    ref_id = _insert_reference(db, run_id, uid, A44)
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": A43, "reference_id": ref_id},
    )
    first = vc._deterministic_comparison(run_id, task)
    second = vc._deterministic_comparison(run_id, task)
    assert first.to_dict() == second.to_dict()
    assert first.outcome == second.outcome == DCMP_DIFFERENT
    db.close()


def test_comparison_rerun_does_not_touch_review_status(tmp_path):
    db, cfg, run_id, mapping = _seed_two_pages(tmp_path, "run-review")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    ref_id = _insert_reference(db, run_id, uid, A43)
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    vrun = vc.store.get_visual_run(vrid)
    # A human-reviewed visual finding already exists for this run.
    fid, _ = vc.store.upsert_visual_finding(
        vrid, run_id, fingerprint="fr", category="missing_or_unresolved_target",
        confidence="possible_inconsistency", severity="inquiry", title_is="t",
        summary_is="s", detail_is="d", reviewer_action_is="a", uncertainty_is="u",
        source_identifier=A41, source_page_uid=uid, target_identifiers=[], target_page_uids=[],
        comparison={}, observation_id=None, provider="m", model="m", prompt_version="4.1.0",
        response_schema_version="4.0.0", duplicate_of_finding_id=None, duplicate_group_key=None,
    )
    vc.store.set_visual_finding_review(fid, "accepted", note="ok")
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": A43, "reference_id": ref_id},
    )
    obj = {"outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
           "source_value": A43, "target_value": A43, "explanation_is": "x",
           "limitations_is": ""}
    vc._store_comparison(vrun, task, obj, both_sides_available=True,
                         response=None, request=None)
    vc._store_comparison(vrun, task, obj, both_sides_available=True,
                         response=None, request=None)
    assert vc.store.get_visual_finding(fid)["review_status"] == "accepted"
    rows = vc.store.list_comparisons(run_id, vrid)
    assert len(rows) == 2
    assert {r["disagreement_status"] for r in rows} == {DISAGREE_AGREE}
    db.close()

