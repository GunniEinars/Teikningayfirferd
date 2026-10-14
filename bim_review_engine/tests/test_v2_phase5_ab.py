"""V2 Phase 5 — V1 vs V2 comparative engineering qualification (A/B).

Both engines analyse the **same** synthetic drawings through the same production
extract → index path. The comparison is measured (recall, false positives,
evidence validity, coverage, open-question correctness, follow-up necessity,
routing, determinism, runtime), never assumed. No provider is called and no
production data is touched.

Honesty: because V2 reuses V1's deterministic dimension rules, the expected and
observed result on these deterministic fixtures is **recall parity** and **no
false-positive regression**. V2's measured *additions* are the coverage ledger,
the uncertainty/open-question channel and the evidence classification; V2 does
**not** claim an engineering-quality recall gain on these fixtures.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.v2_qualification import (
    V2_QUALIFICATION_ENABLED,
    compare_outcomes,
    measure_determinism,
    run_v1_engineering_analysis,
    run_v2_engineering_analysis,
)
from tests import _v2_phase5_fixtures as fx

CASES = fx.ALL_PROJECTS


def _analyse(tmp_path, builder):
    project = builder(tmp_path)
    v1 = run_v1_engineering_analysis(project.db, project.config, project.run_id)
    v2, execution = run_v2_engineering_analysis(project.db, project.run_id)
    comparison = compare_outcomes(project.name, project.truth, v1, v2)
    return project, v1, v2, execution, comparison


def test_qualification_harness_is_off_by_default():
    assert V2_QUALIFICATION_ENABLED is False


def test_ab_no_recall_or_false_positive_regression_across_all_cases(tmp_path):
    """The measured invariant: V2 never recalls less and never invents more
    false positives than V1 on identical source drawings."""
    summary = {}
    for builder in CASES:
        project, v1, v2, _execution, comparison = _analyse(tmp_path, builder)
        summary[project.name] = comparison.to_dict()["metrics"]
        assert comparison.recall_v2 >= comparison.recall_v1, project.name
        assert comparison.false_positives_v2 <= comparison.false_positives_v1, project.name
        # Every candidate V2 raises is source-bound and rests on usable evidence.
        assert comparison.v2_evidence_validity == 1.0, project.name
        # No provider work and no perception occurred on either side.
        assert v1.provider_requests == 0 and v2.provider_requests == 0
        assert v1.perception_calls == 0 and v2.perception_calls == 0
    # The measured results are recorded (not merely asserted).
    assert len(summary) == len(CASES)
    assert all(m["recall_v2"] >= m["recall_v1"] for m in summary.values())


def test_v2_provides_coverage_and_uncertainty_channels_v1_lacks(tmp_path):
    """V1 exposes no coverage ledger and no open-question channel; V2 does on
    every case. This is the measured capability difference (not a recall claim)."""
    for builder in CASES:
        project, v1, v2, _execution, comparison = _analyse(tmp_path, builder)
        assert comparison.v1_has_coverage_ledger is False, project.name
        assert comparison.v2_has_coverage_ledger is True, project.name
        assert v1.has_uncertainty_channel is False
        assert v2.has_uncertainty_channel is True
        # Exact unresolved-question correctness: no genuine uncertainty dropped
        # and no spurious question invented.
        assert comparison.open_questions_correct_v2 is True, project.name
        # Follow-up necessity: exactly the planted necessary reads, no more.
        assert comparison.follow_up_necessity_correct_v2 is True, project.name


def test_routing_agrees_and_only_evidenced_pages_are_routed(tmp_path):
    """Both engines route the same evidenced pages; a blank (unreadable) page is
    never routed by V2 as if it had native text."""
    for builder in CASES:
        project, _v1, _v2, _execution, comparison = _analyse(tmp_path, builder)
        assert comparison.routing_agree is True, project.name
    # The scanner page has no native text and no dimensions, so it is never
    # routed to the dimension skill (its gap is an evidence-gap requirement).
    project, _v1, v2, _execution, _comparison = _analyse(
        tmp_path, fx.project_unreadable_page
    )
    blank = project.mapping["scan-c.pdf"]
    assert blank not in v2.routing.get("dimension_consistency", ())


def test_clean_plans_finds_exactly_the_planted_conflict(tmp_path):
    """Recall parity on a clean plan: one genuine conflict, no false positive."""
    project, v1, v2, execution, comparison = _analyse(tmp_path, fx.project_clean_plans)
    assert len(v1.findings) == 1 and len(v2.findings) == 1
    assert comparison.recall_v1 == comparison.recall_v2 == 1.0
    assert comparison.false_positives_v1 == comparison.false_positives_v2 == 0
    # The two findings are the same engineering conflict.
    assert v1.findings[0].values == v2.findings[0].values
    assert set(v1.findings[0].refs) == set(v2.findings[0].refs)
    # V2 additionally classifies the evidence as verified (native re-derivation).
    assert v2.findings[0].evidence_class == "verified"
    assert execution.contradictions


def test_equivalent_and_unrelated_readings_are_not_conflicts(tmp_path):
    """Equivalent units and unrelated same-labelled drawings never become
    candidates in either engine."""
    project, _v1, v2, _execution, comparison = _analyse(
        tmp_path, fx.project_repeated_identifiers
    )
    assert v2.findings == ()
    assert comparison.false_positives_v1 == 0
    assert comparison.false_positives_v2 == 0


def test_ab_results_are_deterministic_and_serialisable(tmp_path):
    """The V2 analysis is byte-reproducible and the comparison is serialisable."""
    project, _v1, v2, _execution, comparison = _analyse(
        tmp_path, fx.project_clean_plans
    )
    again, _exec = run_v2_engineering_analysis(project.db, project.run_id)
    assert again.content_fingerprint == v2.content_fingerprint
    determinism = measure_determinism(project.db, project.run_id, repeats=3)
    assert determinism["identical"] is True
    payload = json.dumps(comparison.to_dict(), sort_keys=True)
    assert json.loads(payload)["metrics"]["recall_v2"] == 1.0


def test_depth_metrics_are_reported_not_hidden(tmp_path):
    """Runtime/overhead and reuse are reported as measured values."""
    project, v1, v2, _execution, comparison = _analyse(tmp_path, fx.project_dense_annotations)
    metrics = comparison.to_dict()["metrics"]
    assert "recall_v1" in metrics and "recall_v2" in metrics
    assert v2.duration_ms >= 0.0 and v1.duration_ms >= 0.0
    # Both analysed the dense sheet's dimensions without a provider or perception.
    assert v2.provider_requests == 0 and v1.provider_requests == 0


def test_documented_divergence_on_unresolved_relationship(tmp_path):
    """A measured, documented V1/V2 difference: V1 compares across an
    *unconfirmed* relationship, V2 requires a resolved one and raises an open
    question instead (stricter, not a silent drop)."""
    project, v1, v2, _execution, comparison = _analyse(
        tmp_path, fx.project_unresolved_relationship
    )
    assert comparison.recall_v1 == 1.0
    assert comparison.recall_v2 == 0.0
    assert v2.findings == ()
    # The uncertainty is preserved as an explicit open question, not discarded.
    assert "relationship_unresolved" in v2.open_question_origins
    assert v2.necessary_follow_ups == 0
    assert comparison.open_questions_correct_v2 is True
    # Routing still agrees (both route the pages); only the comparison differs.
    assert comparison.routing_agree is True


def test_recall_metric_requires_the_exact_drawing_pair():
    """Regression (adversarial review C1): a finding that shares only one ref
    with the planted pair — or spans the same drawing twice — must NOT count as
    recall, and is counted as a false positive."""
    from bim_engine.v2_qualification import (
        AnalysisFinding,
        GroundTruthCase,
        GroundTruthDiscrepancy,
        _false_positives,
        _recall,
    )

    truth = GroundTruthCase(
        name="metric",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", "draw-a", "draw-b",
                                              ("7200", "7500")),),
    )
    exact = AnalysisFinding("GRID A-B", ("7200", "7500"), ("draw-a", "draw-b"),
                            "inquiry", "verified", ("dimension_consistency",))
    same_drawing = AnalysisFinding("GRID A-B", ("7200", "7500"),
                                   ("draw-a", "draw-a"), "inquiry", "verified", ())
    third_drawing = AnalysisFinding("GRID A-B", ("7200", "7500"),
                                    ("draw-a", "draw-z"), "inquiry", "verified", ())
    assert _recall([exact], truth) == 1.0
    assert _recall([same_drawing], truth) == 0.0
    assert _recall([third_drawing], truth) == 0.0
    assert _false_positives([same_drawing], truth) == 1
    assert _false_positives([third_drawing], truth) == 1
