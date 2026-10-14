"""Phase 5H — frozen vision-qualification dataset v2 (offline tests).

These freeze the new, separately versioned v2 dataset and prove, with no network
access, that:

* it is versioned (``2.0.0``), non-confidential and covers the Checkpoint H
  content list, including legitimate short reference variations, a genuine
  missing reference and the clarified/ambiguous marker relationship;
* ground truth is separated from model inputs and the leak guard fails closed;
* the existing scoring harness scores a ground-truth responder as fully correct
  and detects a deliberately wrong responder;
* the Phase 5F/5G v1 dataset (``1.0.0``) is left unchanged.
"""

from __future__ import annotations

import json

import pytest

from bim_engine import vision_qualification as v1
from bim_engine import vision_qualification_v2 as v2
from bim_engine.benchmark import BenchmarkCase, BenchmarkLeakError, run_benchmark
from bim_engine.vision import ScriptedVisionProvider

FROZEN_CASE_IDS_V2 = (
    "vq2_numeric_dimension_consistent",
    "vq2_equivalent_units_consistent",
    "vq2_same_element_identity",
    "vq2_distinct_elements_not_comparable",
    "vq2_short_ref_e01",
    "vq2_short_ref_s02",
    "vq2_short_ref_001",
    "vq2_full_number_reference",
    "vq2_clean_confusing_labels",
    "vq2_clean_repeated_marker",
    "vq2_ambiguous_callout_D",
    "vq2_clarified_callout",
    "vq2_genuine_missing_reference",
    "vq2_anchor_low_resolution",
)


def test_v2_dataset_is_frozen_and_versioned():
    cases = v2.vision_qualification_cases_v2()
    assert tuple(c.case_id for c in cases) == FROZEN_CASE_IDS_V2
    assert v2.VISION_QUALIFICATION_VERSION_V2 == "2.0.0"
    assert v2.VISION_QUALIFICATION_ID_V2 == "phase5h-vision-qualification"
    for c in cases:
        assert c.provenance["source"] == "synthetic"
        assert c.provenance["confidential"] is False
        assert c.provenance["engineer_verified"] is False


def test_v2_leaves_v1_unchanged():
    # v1 stays frozen at 1.0.0 with its original 16 fixtures.
    assert v1.VISION_QUALIFICATION_VERSION == "1.0.0"
    assert len(v1.vision_qualification_cases()) == 16
    # The two datasets are distinct objects / identities.
    assert v1.VISION_QUALIFICATION_ID != v2.VISION_QUALIFICATION_ID_V2


def test_v2_all_content_categories_covered():
    cases = v2.vision_qualification_cases_v2()
    covered = {c.provenance["vision_category"] for c in cases}
    assert covered == set(v2.VISION_CATEGORIES_V2)


def test_v2_contains_the_required_content_variants():
    cases = {c.case_id: c for c in v2.vision_qualification_cases_v2()}
    # short reference variations E01 / S02 / 001, and a full number.
    assert cases["vq2_short_ref_e01"].expected["identifiers"] == ["E01"]
    assert cases["vq2_short_ref_s02"].expected["identifiers"] == ["S02"]
    assert cases["vq2_short_ref_001"].expected["identifiers"] == ["001"]
    # genuine missing reference (positive) vs. clean negatives.
    assert cases["vq2_genuine_missing_reference"].expected["categories"] == [
        "missing_or_unresolved_target"
    ]
    assert cases["vq2_clean_confusing_labels"].expected == {
        "target_identifiers": [], "categories": []
    }
    # ambiguous vs. clarified marker relationship.
    assert cases["vq2_ambiguous_callout_D"].expected["outcome"] == "insufficient_evidence"
    assert cases["vq2_clarified_callout"].expected["outcome"] == "consistent"


def test_v2_ground_truth_is_separated_from_model_inputs():
    cases = v2.vision_qualification_cases_v2()
    ground_truth = v2.ground_truth(cases)
    inputs = v2.model_inputs(cases)
    assert set(ground_truth) == {c.case_id for c in cases}
    for row in inputs:
        assert "expected" not in row
        assert set(row) == {
            "case_id", "task_kind", "system_prompt", "user_prompt", "image_labels",
        }


def test_v2_no_prompt_leak_and_the_guard_fails_closed():
    cases = v2.vision_qualification_cases_v2()
    v2.audit_all(cases)  # must not raise
    source = next(c for c in cases if c.expected.get("identifiers"))
    leaked_id = source.expected["identifiers"][0]
    leaking = BenchmarkCase(
        case_id="vq2_leak_probe",
        task_kind=source.task_kind,
        objective=source.objective,
        system_prompt=source.system_prompt,
        user_prompt=source.user_prompt + f"\nANSWER: {leaked_id}",
        images=source.images,
        expected=dict(source.expected),
        allowed_identifiers=list(source.allowed_identifiers),
    )
    with pytest.raises(BenchmarkLeakError):
        v2.audit_all([leaking])


def test_v2_manifest_is_serializable_and_answer_bearing():
    data = v2.manifest()
    assert data["fixture_count"] == len(FROZEN_CASE_IDS_V2)
    assert data["confidential"] is False
    assert set(data["cases_by_category"]) == set(v2.VISION_CATEGORIES_V2)
    text = json.dumps(data, ensure_ascii=False)
    assert json.loads(text)["fixture_count"] == data["fixture_count"]


def test_v2_offline_perfect_responder_scores_all_correct():
    cases = v2.vision_qualification_cases_v2()
    perfect, _ = v1.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=perfect), mode="offline")
    m = report.metrics()["totals"]
    assert m["cases"] == len(cases)
    assert m["correct"] == m["cases"]
    assert m["false_positive"] == 0
    assert m["false_negative"] == 0
    assert m["schema_valid"] == m["cases"]


def test_v2_offline_flawed_responder_is_detected():
    cases = v2.vision_qualification_cases_v2()
    _, flawed = v1.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=flawed), mode="offline")
    m = report.metrics()["totals"]
    assert m["false_positive"] >= 1
    assert m["false_negative"] >= 1
    assert m["correct"] < m["cases"]


def test_v2_ambiguous_assessment_matches_the_dataset():
    assessment = v2.ambiguous_case_assessment()
    case_ids = {c.case_id for c in v2.vision_qualification_cases_v2()}
    assert assessment["ambiguous_case_id"] in case_ids
    assert assessment["clarified_case_id"] in case_ids
    assert assessment["frozen_score_modified"] is False
