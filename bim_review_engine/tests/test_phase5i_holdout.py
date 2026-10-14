"""Phase 5I — frozen independent holdout dataset (offline tests).

No live model call is made. These tests freeze the independent holdout dataset,
prove it is versioned and non-confidential, prove ground truth is separated from
model inputs, prove the leak guard fails closed, and prove the existing scoring
harness scores a ground-truth responder as fully correct and detects an
adversarial responder.
"""

from __future__ import annotations

import json

import pytest

from bim_engine import vision_qualification as v1
from bim_engine import vision_qualification_v2 as v2
from bim_engine import vision_qualification_holdout as ho
from bim_engine.benchmark import BenchmarkCase, BenchmarkLeakError, run_benchmark
from bim_engine.vision import ScriptedVisionProvider

FROZEN_HOLDOUT_CASE_IDS = (
    "ho_short_reference_t04",
    "ho_full_reference_section",
    "ho_titleblock_lookalike_clean",
    "ho_genuine_missing_detail",
    "ho_clean_section_markers",
    "ho_dimension_consistent_same_element",
    "ho_dimension_contradiction_same_element",
    "ho_dimension_noncomparable_elements",
    "ho_ambiguous_callout_relationship",
)


def test_holdout_is_frozen_versioned_and_non_confidential():
    cases = ho.vision_qualification_cases_holdout()
    assert tuple(c.case_id for c in cases) == FROZEN_HOLDOUT_CASE_IDS
    assert ho.HOLDOUT_VERSION == "1.0.0"
    assert ho.HOLDOUT_ID == "phase5i-independent-holdout"
    for c in cases:
        assert c.provenance["source"] == "synthetic"
        assert c.provenance["confidential"] is False
        assert c.provenance["used_to_design_safeguards"] is False


def test_holdout_is_independent_of_v1_and_v2():
    assert ho.HO_PROJECT not in v1.VQ_PROJECT
    assert ho.HO_PROJECT != v2.VQ2_PROJECT
    holdout_ids = {c.case_id for c in ho.vision_qualification_cases_holdout()}
    assert not (holdout_ids & {c.case_id for c in v1.vision_qualification_cases()})
    assert not (holdout_ids & {c.case_id for c in v2.vision_qualification_cases_v2()})


def test_v1_and_v2_are_left_unchanged():
    assert v1.VISION_QUALIFICATION_VERSION == "1.0.0"
    assert len(v1.vision_qualification_cases()) == 16
    assert v2.VISION_QUALIFICATION_VERSION_V2 == "2.0.0"
    assert len(v2.vision_qualification_cases_v2()) == 14


def test_holdout_covers_the_required_content_list():
    coverage = ho.coverage_report()
    assert all(coverage.values()), coverage


def test_holdout_ground_truth_is_separated_from_model_inputs():
    cases = ho.vision_qualification_cases_holdout()
    ground_truth = ho.ground_truth(cases)
    inputs = ho.model_inputs(cases)
    assert set(ground_truth) == {c.case_id for c in cases}
    for row in inputs:
        assert "expected" not in row
        assert set(row) == {
            "case_id", "task_kind", "system_prompt", "user_prompt", "image_labels",
        }


def test_holdout_leak_audit_passes_and_fails_closed():
    cases = ho.vision_qualification_cases_holdout()
    ho.audit_all(cases)  # must not raise
    source = next(c for c in cases if c.expected.get("target_identifiers"))
    leaked_id = source.expected["target_identifiers"][0]
    leaking = BenchmarkCase(
        case_id="ho_leak_probe",
        task_kind=source.task_kind,
        objective=source.objective,
        system_prompt=source.system_prompt,
        user_prompt=source.user_prompt + f"\nANSWER: {leaked_id}",
        images=source.images,
        expected=dict(source.expected),
        allowed_identifiers=list(source.allowed_identifiers),
    )
    with pytest.raises(BenchmarkLeakError):
        ho.audit_all([leaking])


def test_holdout_fixture_hashes_are_stable_and_deterministic():
    a = ho.holdout_fixture_hash_map()
    b = ho.holdout_fixture_hash_map()
    assert a == b
    assert len(a) == sum(len(c.images) for c in ho.vision_qualification_cases_holdout())
    for name, meta in a.items():
        assert len(meta["sha256"]) == 64
        assert meta["bytes"] > 0


def test_holdout_manifest_is_serializable_and_answer_bearing():
    data = ho.manifest()
    assert data["fixture_count"] == len(FROZEN_HOLDOUT_CASE_IDS)
    assert data["confidential"] is False
    assert set(data["cases_by_category"]) == set(ho.CATEGORIES)
    text = json.dumps(data, ensure_ascii=False)
    assert json.loads(text)["fixture_count"] == data["fixture_count"]


def test_holdout_offline_perfect_responder_scores_all_correct():
    cases = ho.vision_qualification_cases_holdout()
    perfect, _ = v1.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=perfect), mode="offline")
    m = report.metrics()["totals"]
    assert m["cases"] == len(cases)
    assert m["correct"] == m["cases"]
    assert m["false_positive"] == 0
    assert m["false_negative"] == 0
    assert m["schema_valid"] == m["cases"]


def test_holdout_offline_adversarial_responder_is_detected():
    cases = ho.vision_qualification_cases_holdout()
    _, flawed = v1.reference_responders(cases)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=flawed), mode="offline")
    m = report.metrics()["totals"]
    assert m["false_positive"] >= 1
    assert m["false_negative"] >= 1
    assert m["correct"] < m["cases"]
