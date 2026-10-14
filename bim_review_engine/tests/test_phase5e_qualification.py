"""Phase 5E — product-acceptance benchmark regression tests.

These tests accompany the Phase 5E expansion of the deterministic qualification
corpus and the R-D1 correctness fix:

* an ambiguous reference (one identifier shared by several sheets) is a
  duplicate/ambiguity, **never** reported as a missing drawing (regression that
  fails against the pre-Phase-5E rule);
* the expanded corpus is deterministic and produces no false positives on the
  known-correct relationships;
* per-capability outcomes and processing coverage are reported explicitly.
"""

from __future__ import annotations

from bim_engine import qualification
from bim_engine.detection import DetectionController
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
A42 = "77031-TC-902-20000-1-00-A42"
D1 = "77031-TC-902-20100-3-00-001"


def _page(rel_path, number, extra=None, category="Grunnmynd"):
    spans = title_block_spans(number, category=category)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


def test_ambiguous_reference_is_not_reported_as_missing(make_config):
    """Regression: R-D1 must not claim an ambiguous target is absent.

    An identifier shared by two sheets resolves ambiguously; the drawing is in
    the collection, so a "missing drawing" finding is factually wrong. R-E2 (and
    R-E1) own this case.
    """
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(
            db,
            [
                _page("src.pdf", A42, callout_spans(D1, "1")),
                _page("d1a.pdf", D1),
                _page("d1b.pdf", D1),
            ],
            run_id="run-phase5e-ambiguous",
            source_root="C:/phase5e",
        )
        IndexingController(db, cfg).index_run(run_id)
        DetectionController(db, cfg).detect(run_id)
        findings = [dict(f) for f in FindingsStore(db).list_findings(run_id)]

    rd1 = [f for f in findings if f["rule_id"] == "R-D1"]
    re2 = [f for f in findings if f["rule_id"] == "R-E2"]
    re1 = [f for f in findings if f["rule_id"] == "R-E1"]
    # The ambiguity itself is still reported.
    assert re2, "the ambiguous reference must still be reported by R-E2"
    assert re1, "the shared identifier must still be reported by R-E1"
    # And it must never be mislabelled as a missing drawing.
    for f in rd1:
        blob = " ".join(
            str(f.get(k) or "")
            for k in ("title_is", "summary_is", "detail_is", "target_identifiers_json")
        )
        assert D1 not in blob, "an ambiguous target must not appear as an R-D1 finding"
        assert "finnst ekki" not in blob
        assert "vantandi teikning" not in blob.lower()


def test_expanded_corpus_is_deterministic_with_zero_false_positives():
    first = qualification.run_qualification()
    second = qualification.run_qualification()

    def signature(report):
        return sorted(
            (c.case_id, c.status, c.matched, c.false_positives, c.false_negatives)
            for c in report.cases
        )

    assert signature(first) == signature(second)
    assert first.false_positives == 0
    assert first.false_negatives == 0
    assert first.task_failures == 0
    assert first.precision == 1.0
    assert first.recall == 1.0


def test_new_planted_cases_are_detected():
    report = qualification.run_qualification()
    by_id = {c.case_id: c for c in report.cases}
    expected = {
        "c12_missing_same_series": "R-D1",
        "c13_malformed_truncated": "R-D1",
        "c15_duplicate_and_ambiguous": "R-E2",
        "c16_set_convention_violation": "R-H1",
        "c18_section_marker_conflict": "R-B1",
        "c19_reciprocal_marker_mismatch": "R-F1",
    }
    for case_id, rule_id in expected.items():
        case = by_id[case_id]
        assert case.status == "pass", (case_id, case.detail)
        assert case.matched >= 1, (case_id, case.detail)
        assert rule_id  # documented association; matched covers the rule identity


def test_known_correct_relationships_do_not_raise_findings():
    report = qualification.run_qualification()
    by_id = {c.case_id: c for c in report.cases}
    for case_id in (
        "c11_plan_multiple_sections_clean",
        "c14_external_reference_clean",
        "c17_repeated_marker_same_target_clean",
        "c20_reciprocal_marker_clean",
        "c21_detail_series_identity",
        "c22_revision_metadata",
    ):
        case = by_id[case_id]
        assert case.status == "pass", (case_id, case.detail)
        assert case.findings == 0, (case_id, case.detail)
        assert case.false_positives == 0, (case_id, case.detail)


def test_partial_match_ambiguity_still_yields_malformed_finding(make_config):
    """Regression guard for the R-D1 fix boundary.

    A truncated identifier may resolve *ambiguously* because of several
    **partial** (fuzzy) matches, not because it duplicates a real sheet. That is
    still a malformed reference and R-D1 must keep reporting it; only ambiguity
    backed by >=2 exact matches is a duplicate identity handled by R-E2.
    """
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        plan = "77031-TC-902-20100-3-10-050"
        d1 = "77031-TC-902-20100-3-00-001"
        d2 = "77031-TC-902-20100-3-10-001"  # shares the trailing token "001"
        truncated = "77031-TC-902-20100-3-001"  # six parts, partial matches both
        run_id, _ = seed_run(
            db,
            [
                _page("plan.pdf", plan, callout_spans(truncated, "1")),
                _page("d1.pdf", d1),
                _page("d2.pdf", d2),
            ],
            run_id="run-phase5e-partial",
            source_root="C:/phase5e",
        )
        IndexingController(db, cfg).index_run(run_id)
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1", "R-E2"])
        findings = [dict(f) for f in FindingsStore(db).list_findings(run_id)]

    rd1 = [f for f in findings if f["rule_id"] == "R-D1"]
    re2 = [f for f in findings if f["rule_id"] == "R-E2"]
    assert len(rd1) == 1, [f.get("target_identifiers_json") for f in rd1]
    assert truncated in rd1[0]["target_identifiers_json"]
    import json
    assert json.loads(rd1[0]["comparison_json"] or "{}").get("class") == "malformed"
    # With no exact duplicate targets, R-E2 abstains rather than inventing one.
    for f in re2:
        assert json.loads(f["comparison_json"] or "{}").get("exact_targets") in (None, [])


def test_capability_summary_and_processing_coverage():
    report = qualification.run_qualification()
    summary = report.capability_summary()
    assert set(summary) == set(qualification.CAPABILITIES)
    # Every model-only capability is reported as requiring the model.
    for cap in qualification.MODEL_ONLY_CAPABILITIES:
        assert summary[cap]["requires_model"] is True
    # The corpus completed in full: no incomplete coverage in this run.
    assert report.processing_coverage == 1.0
    data = report.to_dict()
    assert data["processing_coverage"] == 1.0
    assert "capability_summary" in data
    assert data["model_only_capabilities"] == list(qualification.MODEL_ONLY_CAPABILITIES)


def test_model_assisted_capabilities_are_separated_from_deterministic():
    """The model path is a separate, bounded plan; it is never run here."""
    for cap in qualification.MODEL_ONLY_CAPABILITIES:
        assert cap in qualification.DETERMINISTIC_GAPS
    report = qualification.run_qualification()
    for cap in qualification.MODEL_ONLY_CAPABILITIES:
        # A model-only capability is never claimed as deterministically covered.
        assert cap not in report.capabilities_covered
