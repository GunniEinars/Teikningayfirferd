"""V2 Phase 7 — synthetic engineering ground-truth qualification via the DEV runtime.

These tests restore the meaningful end-to-end engineering coverage that was lost
when the two confidential real-collection tests were removed during the GitHub
sanitization. Every fixture is a fully synthetic PyMuPDF drawing driven through
the **production** extraction/indexing path; the analysis is measured through the
**integrated DEV runtime** (not the isolated A/B harness).

Ground truth is exact and labelled (element, both drawing identifiers, both raw
readings), so false negatives are recorded as seriously as false positives.
"""

from __future__ import annotations

import tempfile

import pytest

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    run_v2_dev_analysis,
)
from bim_engine.v2_qualification import GroundTruthCase

from tests import _v2_phase5_fixtures as p5
from tests import _v2_phase6_fixtures as p6

ENV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

#: Cases whose planted ground truth is natively readable: a correct review must
#: find every planted discrepancy and invent nothing.
_NATIVE_CASES = [
    ("p5.clean_plans", p5.project_clean_plans),
    ("p5.unreadable_page", p5.project_unreadable_page),
    ("p6.multi_conflict", p6.project_multi_conflict),
    ("p6.mixed_units", p6.project_mixed_units),
    ("p6.quarantined", p6.project_quarantined),
    ("p6.interdisciplinary", p6.project_interdisciplinary),
    ("p6.incomplete_and_dense", p6.project_incomplete_and_dense),
]

#: Honest gaps/divergences: the deterministic native path (V1 and V2 alike) cannot
#: read a scanned-only conflict, and V2 deliberately refuses an unconfirmed edge.
_GAP_CASES = [
    ("p5.unresolved_relationship", p5.project_unresolved_relationship),
    ("p6.visual_only_conflict", p6.project_visual_only_conflict),
]


def _recall_fp(report, truth: GroundTruthCase) -> tuple[float, int]:
    findings = report.findings
    if truth.discrepancies:
        found = sum(
            1 for gt in truth.discrepancies if any(gt.matches(f) for f in findings)
        )
        recall = found / len(truth.discrepancies)
    else:
        recall = 1.0
    fp = sum(
        1 for f in findings if not any(gt.matches(f) for gt in truth.discrepancies)
    )
    return recall, fp


@pytest.mark.parametrize("name,builder", _NATIVE_CASES, ids=[c[0] for c in _NATIVE_CASES])
def test_native_cases_are_detected_exactly(tmp_path, name, builder):
    project = builder(tmp_path)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, env=ENV
    )
    recall, fp = _recall_fp(report, project.truth)
    # Recall is only meaningful where ground truth exists; for the
    # equivalent/no-discrepancy cases the meaningful claim is *no* false positive.
    if project.truth.discrepancies:
        assert recall == 1.0, f"{name}: missed a planted discrepancy"
    assert fp == 0, f"{name}: invented {fp} false positive(s)"
    # No genuine uncertainty is dropped: every planted origin stays open...
    actual_origins = {q["origin"] for q in report.open_questions}
    assert set(project.truth.expected_open_origins) <= actual_origins
    # ...and the necessary reads are exactly the planted ones.
    assert report.necessary_follow_ups == project.truth.expected_necessary_follow_ups


@pytest.mark.parametrize("name,builder", _NATIVE_CASES, ids=[c[0] for c in _NATIVE_CASES])
def test_coverage_is_partial_exactly_when_uncertainty_remains(tmp_path, name, builder):
    project = builder(tmp_path)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, env=ENV
    )
    # A case is expected to be engineering-complete only when its evidence is
    # fully readable with nothing ambiguous or unresolved. `quarantined` keeps a
    # partial reading visible (the Phase 6 hardening), and the gap cases carry a
    # genuine native evidence gap; all others are complete.
    expected_partial = {
        "p5.unreadable_page",
        "p6.quarantined",
        "p6.incomplete_and_dense",
    }
    if name in expected_partial:
        assert report.engineering_complete is False
        assert report.partial_coverage is True
    else:
        assert report.engineering_complete is True
        assert report.partial_coverage is False
        assert report.open_questions == ()


@pytest.mark.parametrize("name,builder", _GAP_CASES, ids=[c[0] for c in _GAP_CASES])
def test_gap_cases_keep_the_uncertainty_visible(tmp_path, name, builder):
    project = builder(tmp_path)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, env=ENV
    )
    recall, fp = _recall_fp(report, project.truth)
    # The native path cannot detect these; it must not invent a finding either.
    assert recall == 0.0
    assert fp == 0
    # The uncertainty remains explicit and coverage stays partial — never a
    # silently completed review.
    actual_origins = {q["origin"] for q in report.open_questions}
    assert set(project.truth.expected_open_origins) <= actual_origins
    assert report.engineering_complete is False
    assert report.necessary_follow_ups == project.truth.expected_necessary_follow_ups


def test_dev_runtime_is_deterministic_across_passes(tmp_path):
    project = p6.project_multi_conflict(tmp_path)
    first = run_v2_dev_analysis(project.db, project.config, project.run_id, env=ENV)
    second = run_v2_dev_analysis(project.db, project.config, project.run_id, env=ENV)
    assert first.content_fingerprint == second.content_fingerprint
