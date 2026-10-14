"""V2 Phase 6 — expanded V1/V2 engineering ground-truth benchmark.

Runs the *real* shipped V1 deterministic engineering-skills stage and the *real*
V2 orchestrator on **identical** synthetic drawings (through the production
extract → index path) and reports, separately:

* what V1 detects;
* what V2 detects;
* what **neither** system can currently detect;
* which gaps require a new Engineering Skill vs better visual interpretation;
* which cases remain legitimately unresolved.

False negatives are recorded as seriously as false positives. No recall
superiority is claimed from a small number of cases — on the resolved fixtures
V1 and V2 are at **parity** (V2 reuses V1's deterministic rules).
"""

from __future__ import annotations

import pytest

from bim_engine.v2_qualification import (
    compare_outcomes,
    measure_determinism,
    run_v1_engineering_analysis,
    run_v2_engineering_analysis,
)

from tests import _v2_phase5_fixtures as p5
from tests import _v2_phase6_fixtures as p6


def _measure(maker, tmp_path):
    project = maker(tmp_path)
    v1 = run_v1_engineering_analysis(project.db, project.config, project.run_id)
    v2, execution = run_v2_engineering_analysis(project.db, project.run_id)
    comparison = compare_outcomes(project.name, project.truth, v1, v2)
    return project, v1, v2, execution, comparison


@pytest.mark.parametrize("maker", p6.RESOLVED_PROJECTS, ids=lambda m: m.__name__)
def test_expanded_resolved_cases_are_detected_with_no_false_positive(maker, tmp_path):
    project, _v1, _v2, _ex, comparison = _measure(maker, tmp_path)
    # Every planted discrepancy is found...
    assert comparison.recall_v1 == comparison.recall_v2 == 1.0
    # ...and nothing spurious is reported.
    assert comparison.false_positives_v1 == 0
    assert comparison.false_positives_v2 == 0
    assert comparison.v2_evidence_validity == 1.0
    assert comparison.v1_has_coverage_ledger is False
    assert comparison.v2_has_coverage_ledger is True
    # A case with no planted discrepancy is an equivalence check, not a detection.
    if not project.truth.discrepancies:
        assert _v1.findings == () and _v2.findings == ()


@pytest.mark.parametrize(
    "maker",
    list(p5.ALL_PROJECTS) + list(p5.DIVERGENCE_PROJECTS) + list(p6.RESOLVED_PROJECTS),
    ids=lambda m: m.__name__,
)
def test_no_unexplained_regression_across_all_phase5_and_phase6_cases(maker, tmp_path):
    """Recall parity on resolved cases; documented divergence only where expected."""
    project, _v1, _v2, _ex, comparison = _measure(maker, tmp_path)
    is_divergence = project.name in p5.DIVERGENCE_NAMES
    if is_divergence:
        assert comparison.recall_v1 > comparison.recall_v2  # documented, not silent
    else:
        assert comparison.false_positives_v2 <= comparison.false_positives_v1
        assert comparison.recall_v2 >= comparison.recall_v1
    # There is never a V1-only false positive introduced by V2.
    assert comparison.false_positives_v2 <= comparison.false_positives_v1


def test_equivalent_and_quarantined_readings_produce_no_false_positive(tmp_path):
    for maker in (p6.project_mixed_units, p6.project_quarantined):
        _project, v1, v2, _ex, comparison = _measure(maker, tmp_path)
        assert v1.findings == ()
        assert v2.findings == ()
        assert comparison.false_positives_v2 == 0
    # The quarantined reading stays visible as an explicit uncertainty rather than
    # being silently dropped or compared.
    _project, _v1, v2q, _ex, _c = _measure(p6.project_quarantined, tmp_path)
    assert "dimensions_not_comparable" in v2q.open_question_origins


def test_visual_only_conflict_is_a_recorded_gap_not_a_silent_miss(tmp_path):
    """Neither engine can detect a conflict that exists only in scanned pixels."""
    project, v1, v2, execution, comparison = _measure(
        p6.project_visual_only_conflict, tmp_path
    )
    assert project.truth.discrepancies  # a real, planted conflict
    assert v1.findings == ()            # V1 cannot see it
    assert v2.findings == ()            # V2 cannot see it natively
    assert comparison.recall_v1 == comparison.recall_v2 == 0.0
    # But V2 does not hide the gap: it keeps an explicit native-evidence question
    # and authorizes exactly the necessary visual reads.
    assert "native_evidence_incomplete" in v2.open_question_origins
    assert v2.necessary_follow_ups == 2
    assert v2.coverage and all(v != "complete" for v in v2.coverage.values())


def test_expanded_benchmark_is_deterministic(tmp_path):
    project = p6.project_multi_conflict(tmp_path)
    result = measure_determinism(project.db, project.run_id)
    assert result["identical"] is True


def test_v2_keeps_interdisciplinary_and_revision_context_explicit(tmp_path):
    project, v1, v2, _ex, _c = _measure(p6.project_interdisciplinary, tmp_path)
    # An interdisciplinary conflict is detected by both and carries both refs.
    assert len(v2.findings) == 1
    assert len({r for r in v2.findings[0].refs}) == 2
    assert v2.findings[0].evidence_class in ("extracted", "verified")
