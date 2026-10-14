"""Phase 5F — frozen DeepSeek vision-qualification dataset (offline tests).

These tests freeze the qualification dataset and prove, with no network access,
that:

* the dataset is versioned, non-confidential and covers all ten required
  categories with both planted contradictions and clean negatives;
* ground truth is separated from model inputs and the leak guard fails closed;
* the bounded live plan declares request/cost ceilings that cannot self-expand;
* the existing scoring harness scores a ground-truth responder as fully correct
  and detects a deliberately wrong responder's false positives and negatives.
"""

from __future__ import annotations

import json

import pytest

from bim_engine import vision_qualification as vq
from bim_engine.benchmark import BenchmarkCase, BenchmarkLeakError, run_benchmark
from bim_engine.vision import ScriptedVisionProvider

# The frozen identity of this dataset. Changing the dataset must change these.
FROZEN_CASE_IDS = (
    "vq01_plan_section_ref_clean",
    "vq02_plan_section_ref_unresolved",
    "vq03_detail_identity",
    "vq04_detail_callout_consistent",
    "vq05_dimension_contradiction",
    "vq06_dimension_equivalent_units",
    "vq07_elevation_correct",
    "vq08_elevation_incorrect",
    "vq09_repeated_section_clean",
    "vq10_repeated_section_consistent",
    "vq11_unrelated_elements",
    "vq12_revision_difference",
    "vq13_ambiguous_low_resolution",
    "vq14_ambiguous_overlap",
    "vq15_clean_sheet",
    "vq16_clean_marker_negative",
)


def test_dataset_is_frozen_and_versioned():
    cases = vq.vision_qualification_cases()
    assert tuple(c.case_id for c in cases) == FROZEN_CASE_IDS
    assert vq.VISION_QUALIFICATION_VERSION == "1.0.0"
    # Deterministic construction: two independent builds are byte-identical in
    # identity and expectations (rendering is not compared to stay robust).
    again = vq.vision_qualification_cases()
    assert [c.case_id for c in again] == [c.case_id for c in cases]
    assert vq.ground_truth(cases) == vq.ground_truth(again)
    # Every fixture is declared synthetic and non-confidential.
    for c in cases:
        assert c.provenance["source"] == "synthetic"
        assert c.provenance["confidential"] is False
        assert c.provenance["engineer_verified"] is False


def test_all_ten_categories_are_covered():
    cases = vq.vision_qualification_cases()
    covered = {c.provenance["vision_category"] for c in cases}
    assert covered == set(vq.VISION_CATEGORY_KEYS)
    assert len(vq.VISION_CATEGORIES) == 10


def test_ground_truth_is_separated_from_model_inputs():
    cases = vq.vision_qualification_cases()
    ground_truth = vq.ground_truth(cases)
    inputs = vq.model_inputs(cases)

    assert set(ground_truth) == {c.case_id for c in cases}
    assert len(inputs) == len(cases)
    # The model-facing stream must not carry the expected answers.
    for row in inputs:
        assert "expected" not in row
        assert "observed" not in row
        assert set(row) == {
            "case_id", "task_kind", "system_prompt", "user_prompt", "image_labels",
        }


def test_no_prompt_leak_and_the_guard_fails_closed():
    cases = vq.vision_qualification_cases()
    vq.audit_all(cases)  # must not raise

    # A case that embeds its own answer in the prompt must be rejected.
    source = next(c for c in cases if c.expected.get("identifiers"))
    leaked_id = source.expected["identifiers"][0]
    leaking = BenchmarkCase(
        case_id="vq_leak_probe",
        task_kind=source.task_kind,
        objective=source.objective,
        system_prompt=source.system_prompt,
        user_prompt=source.user_prompt + f"\nANSWER: {leaked_id}",
        images=source.images,
        expected=dict(source.expected),
        allowed_identifiers=list(source.allowed_identifiers),
    )
    with pytest.raises(BenchmarkLeakError):
        vq.audit_all([leaking])


def test_positives_and_negatives_are_present_and_labelled():
    cases = vq.vision_qualification_cases()
    negatives = [c for c in cases if c.negative]
    positives = [c for c in cases if not c.negative]
    assert len(negatives) >= 6
    assert len(positives) >= 6
    # Both a planted contradiction and a clean negative must exist.
    outcomes = {c.expected.get("outcome") for c in cases}
    assert "contradiction" in outcomes
    assert "consistent" in outcomes


def test_live_plan_is_bounded_and_not_executed():
    plan = vq.vision_qualification_plan()
    assert plan["executed"] is False
    assert plan["requires_new_authorization"] is True
    assert plan["frozen_fixture_count"] == len(vq.vision_qualification_cases())
    assert plan["max_api_requests"] == vq.DEFAULT_MAX_API_REQUESTS
    assert plan["max_api_requests"] >= plan["frozen_fixture_count"]
    assert plan["max_cost_usd"] == vq.DEFAULT_MAX_COST_USD
    assert plan["confidentiality"]["all_inputs_synthetic"] is True
    assert plan["confidentiality"]["contains_real_project_drawings"] is False
    assert plan["stop_conditions"]


def test_manifest_is_serializable_and_answer_bearing():
    data = vq.manifest()
    assert data["fixture_count"] == len(FROZEN_CASE_IDS)
    assert data["confidential"] is False
    assert set(data["cases_by_category"]) == set(vq.VISION_CATEGORY_KEYS)
    # Serializable round-trip proves ground truth can be stored separately.
    text = json.dumps(data, ensure_ascii=False)
    assert json.loads(text)["fixture_count"] == data["fixture_count"]


def test_offline_perfect_responder_scores_all_correct():
    cases = vq.vision_qualification_cases()
    perfect, _ = vq.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=perfect), mode="offline")
    m = report.metrics()["totals"]
    assert m["cases"] == len(cases)
    assert m["correct"] == m["cases"]
    assert m["false_positive"] == 0
    assert m["false_negative"] == 0
    assert m["schema_valid"] == m["cases"]
    assert report.requests == len(cases)


def test_offline_flawed_responder_is_detected():
    cases = vq.vision_qualification_cases()
    _, flawed = vq.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=flawed), mode="offline")
    m = report.metrics()["totals"]
    assert m["false_positive"] >= 1
    assert m["false_negative"] >= 1
    assert m["correct"] < m["cases"]


def test_metrics_cover_all_twelve_required_measures():
    keys = {d.key for d in vq.vision_metric_definitions()}
    required = {
        "drawing_identifier_correct",
        "reference_relationship_correct",
        "dimension_extraction_correct",
        "comparable_pair_classification",
        "verified_contradiction_detection",
        "equivalent_units_handling",
        "false_positives_and_negatives",
        "evidence_location_accuracy",
        "unsupported_model_claims",
        "honest_uncertainty_and_abstention",
        "incomplete_tasks_and_coverage",
        "processing_duration_and_requests",
    }
    assert required <= keys
    assert len(vq.VISION_METRICS) == 12
