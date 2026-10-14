"""V2 Phase 9 — synthetic engineering ground-truth qualification (offline).

Runs the dedicated harness (``tools/phase9_ground_truth.py``), which drives the
production extraction/index path, the production canonical materializer, specialist
planning, engineering coverage and one end-to-end DEV runtime pass with a
deterministic mock provider. Ground truth is defined *before* each analysis runs.

No live provider call is made, and mock accuracy is explicitly **not** claimed to
predict real-model accuracy.
"""

from __future__ import annotations

import pytest

from tools.phase9_ground_truth import run_ground_truth


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    return run_ground_truth(tmp_path_factory.mktemp("gt") / "gt.json")


def _by_id(artifact, case_id):
    return next(c for c in artifact["cases"] if c["id"] == case_id)


def test_ground_truth_harness_measures_recall_without_false_positives(artifact):
    agg = artifact["aggregate"]
    # Two cases genuinely plant natively-readable discrepancies ...
    assert agg["discrepancy_cases"] == 2
    assert agg["planted_discrepancies"] == 2
    # ... every one is surfaced, with no false positives and no false negatives ...
    assert agg["true_positive"] == 2
    assert agg["false_positive"] == 0
    assert agg["false_negative"] == 0
    assert agg["recall"] == 1.0
    # ... and the deterministic native path makes no provider request.
    assert agg["deterministic_path_provider_requests"] == 0
    # The one DEV-runtime scenario dispatches a single offline mock request and no
    # live request.
    assert agg["mock_provider_requests"] >= 1
    assert agg["live_provider_requests"] == 0
    assert artifact["live_calls"] == 0


def test_correct_and_equivalent_measurements_are_not_findings(artifact):
    for case_id in ("native_correct", "equivalent_units", "repeated_grid_labels"):
        case = _by_id(artifact, case_id)
        # No discrepancy was planted, so a correct review surfaces none — and, as a
        # positive control against a "read nothing" regression, the pages are
        # genuinely reviewed (where the native path can complete).
        assert case["planted_discrepancies"] == 0, case_id
        assert case["false_positive"] == 0, case_id
    # The two natively-readable non-discrepancy cases are engineering-complete.
    assert _by_id(artifact, "native_correct")["engineering_complete"] is True
    assert _by_id(artifact, "equivalent_units")["findings"] == []


def test_raster_only_overview_is_strengthened_by_a_localized_crop(artifact):
    case = _by_id(artifact, "raster_only_overview_then_localized")
    # The overview reading of small text is quarantined and leaves the question open.
    assert case["overview_quarantined"] == 1
    assert case["question_unresolved_after_overview"] is True
    # A genuine localized crop is trusted and resolves the subject (never discarded).
    assert case["localized_inserted"] == 1
    assert case["subject_resolved_after_localized"] is True


def test_conflicting_overview_and_crop_remains_auditable(artifact):
    case = _by_id(artifact, "conflicting_overview_and_crop")
    assert case["question_stays_open"] is True
    assert case["engineering_complete"] is False


def test_model_interpretation_never_becomes_a_verified_fact(artifact):
    case = _by_id(artifact, "hallucinated_interpretation")
    assert case["model_reading_materialized"] == 1
    assert case["no_verified_fact_from_model"] is True
    assert "verified_fact" not in case["model_evidence_levels"]


def test_source_and_coordinate_mismatches_fail_closed(artifact):
    case = _by_id(artifact, "source_coordinate_mismatch")
    assert case["outside_crop_refused"] == 1
    assert case["outside_crop_inserted"] == 0
    assert case["source_mismatch_refused"] == 1
    assert case["source_mismatch_inserted"] == 0


def test_one_page_carries_several_unresolved_questions(artifact):
    case = _by_id(artifact, "multiple_regions_one_page")
    assert case["independent_questions"] == 2
    assert case["all_unresolved"] is True
    assert case["engineering_complete"] is False


def test_whole_page_render_is_not_localized_evidence(artifact):
    case = _by_id(artifact, "whole_page_not_localized")
    assert case["whole_page_flagged"] is True
    assert case["inner_flagged"] is False


def test_dev_runtime_admits_necessary_reads_and_reuses_committed_work(artifact):
    case = _by_id(artifact, "dev_runtime_amplification")
    # The first pass dispatches the one necessary region ...
    assert case["first_provider_requests"] >= 1
    assert case["first_materialization"] >= 1
    # ... and in the simulated crash window (committed durable result, no canonical
    # observation) the second pass keeps the region necessary yet reuses the
    # committed result instead of re-billing: zero new dispatch, >=1 durable reuse.
    assert case["second_necessary_follow_ups"] >= 1
    assert case["second_provider_requests"] == 0
    assert case["second_reused_durable"] >= 1
    assert case["crash_window_reused_not_rebilled"] is True
    assert case["live_requests"] == 0
    assert case["provider_live"] is False


def test_multiple_dimensions_in_one_crop_and_rotation_and_unreadability(artifact):
    multi = _by_id(artifact, "multiple_dimensions_in_one_crop")
    assert multi["inserted"] == 2 and multi["trusted"] == 2
    rotated = _by_id(artifact, "rotated_annotations")
    assert rotated["crop_rendered"] is True
    assert rotated["crop_is_localized"] is True
    assert rotated["source_unchanged"] is True
    unreadable = _by_id(artifact, "insufficiently_readable")
    assert unreadable["engineering_complete"] is False
    assert "low_trust_observation" in unreadable["open_origins"]
