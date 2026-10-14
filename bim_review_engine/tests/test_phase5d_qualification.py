"""Phase 5D — analysis-quality qualification harness.

These tests assert the harness is deterministic, offline, and that its
ground-truth scoring behaves: planted discrepancies are found, clean drawings do
not raise false positives, and unsupported capabilities are reported as honest
abstention rather than success.
"""

from __future__ import annotations

from bim_engine import qualification


def test_qualification_is_deterministic_and_measured(tmp_path):
    report = qualification.run_qualification(tmp_path / "run1")
    assert report.mode == "deterministic"
    assert report.version == qualification.QUALIFICATION_VERSION
    assert report.duration_s > 0
    assert report.task_failures == 0
    assert report.true_positives >= 3  # R-A1, R-E1, R-B1 planted
    assert report.false_positives == 0
    assert report.false_negatives == 0
    assert report.precision == 1.0
    assert report.recall == 1.0
    assert report.evidence_anchor_accuracy is not None


def test_planted_cases_and_clean_cases():
    report = qualification.run_qualification()
    by_id = {c.case_id: c for c in report.cases}
    for case_id in ("c3_identity_mismatch", "c4_duplicate_identity", "c5_marker_conflict"):
        assert by_id[case_id].matched == 1, case_id
        assert by_id[case_id].false_positives == 0
    for case_id in ("c6_repeated_section_clean", "c7_clean_set"):
        assert by_id[case_id].findings == 0
        assert by_id[case_id].false_positives == 0
    assert by_id["c1_drawing_number"].identity_ok is True
    assert by_id["c2_titleblock_metadata"].fields_ok is True


def test_unsupported_capabilities_abstain():
    report = qualification.run_qualification()
    by_id = {c.case_id: c for c in report.cases}
    for case_id in ("c8_dimensions_abstain", "c9_units_abstain", "c10_datum_abstain"):
        assert by_id[case_id].status == "abstained"
    # Phase 5E adds further honest abstentions (dimension annotations, deferred
    # section-identity comparison); the count only ever grows when a new
    # unimplemented capability is measured.
    assert report.abstained >= 3
    assert all(
        not by_id[cid].false_positives
        for cid, c in by_id.items() if c.status == "abstained"
    )
    # The deterministic gaps are never claimed as covered.
    for gap in qualification.DETERMINISTIC_GAPS:
        assert gap not in report.capabilities_covered


def test_ground_truth_is_not_embedded_in_fixtures():
    """Rule ids / expected answers must not be present in the synthetic sheets."""
    rule_ids = ("R-A1", "R-E1", "R-B1")
    for case in qualification.fixture_cases():
        for page in case.pages:
            text = " ".join(s["text"] for s in page.get("spans", []))
            for rid in rule_ids:
                assert rid not in text


def test_model_assisted_plan_requires_authorization():
    plan = qualification.model_assisted_plan(max_requests=8, max_cost=0.5)
    assert plan["authorization_required"] is True
    assert plan["network_required"] is True
    assert plan["max_requests"] == 8
    assert plan["case_count"] > 0


def test_markdown_and_dict_render():
    report = qualification.run_qualification()
    md = report.to_markdown()
    assert "precision" in md.lower() or "Nákvæmni" in md
    assert "Takmarkanir" in md
    data = report.to_dict()
    assert data["mode"] == "deterministic"
    assert "cases" in data and len(data["cases"]) == len(qualification.fixture_cases())
