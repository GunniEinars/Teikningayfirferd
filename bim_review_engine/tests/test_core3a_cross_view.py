"""CORE 3A — same-sheet cross-view type-level chain comparison.

The fixtures are synthetic (no client drawings). They prove admission,
non-detection and fail-closed behaviour, not real-world drawing accuracy.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import fitz
import pytest

from bim_engine.constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    DCMP_DIFFERENT,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
)
from bim_engine.config import Config
from bim_engine.finding_provenance import (
    PRODUCER_V1_NATIVE,
    PRODUCER_V1_OCR_ASSISTED,
    producer_key,
)
from bim_engine.native_dimension_comparison import (
    _comparison_record,
    latest_native_dimension_comparison,
    run_native_dimension_comparison,
)
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import build_review_contract
from bim_engine.skill_dimension import DimensionObservation, compare_dimension_pairs
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore

from tests._core3a_cross_view_fixture import build_cross_view_column_pdf
from tests._offline_core1r_fixture import FakeOcrEngine, run_ocr_pdf_run


def _run(tmp_path: Path, **kwargs):
    pdfs = {"cross.pdf": lambda path: build_cross_view_column_pdf(path, **kwargs)}
    return run_ocr_pdf_run(
        tmp_path,
        pdfs,
        engine_for=lambda _rel, _builder: FakeOcrEngine(
            number="", absolute_lines=()
        ),
        detect=True,
    )


def _finding_rows(db: Database, run_id: str):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def _comparison_rows(db: Database, run_id: str):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_comparisons WHERE run_id = ? "
            "ORDER BY comparison_id",
            (run_id,),
        )
    ]


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _observation(value: float, *, view_key: str, page_uid: str = "page"):
    return DimensionObservation(
        page_uid=page_uid,
        source_identifier="drawing",
        raw_value=str(int(value)),
        value=value,
        unit="mm",
        family="length",
        direction="horizontal",
        element_identifier="COLUMN TYPE S2",
        property_name="cross_section_width",
        pdf_x=100.0,
        pdf_y=100.0,
        evidence_text="S2",
        basis="native_tagged_dimension_chain",
        validation_status="validated",
        unit_basis="printed_mm_declaration",
        element_type="column",
        matching_basis="explicit_element_mark+closed_footprint",
        view_key=view_key,
    )


def test_comparator_same_page_remains_refused_unless_the_exact_view_pair_is_admitted():
    left = _observation(500.0, view_key="view-a")
    right = _observation(550.0, view_key="view-b")

    default = compare_dimension_pairs(
        (left, right), connected_pairs=frozenset()
    )
    assert default.conflicts == []
    assert default.equal_pairs == []

    admitted = compare_dimension_pairs(
        (left, right),
        connected_pairs=frozenset(),
        same_page_view_pairs={
            frozenset({("page", "view-a"), ("page", "view-b")})
        },
    )
    assert len(admitted.conflicts) == 1
    assert admitted.conflicts[0].source.value == 500.0
    assert admitted.conflicts[0].target.value == 550.0

    same_view = compare_dimension_pairs(
        (left, _observation(550.0, view_key="view-a")),
        connected_pairs=frozenset(),
        same_page_view_pairs={
            frozenset({("page", "view-a"), ("page", "view-b")})
        },
    )
    assert same_view.conflicts == []


def test_cross_view_ocr_claim_keeps_the_ocr_producer_attribution():
    native_left = _observation(500.0, view_key="view-a")
    native_right = _observation(550.0, view_key="view-b")
    evidence = {
        "scope": "same_sheet_distinct_views",
        "source_view": {"view_key": "view-a"},
        "target_view": {"view_key": "view-b"},
    }
    native_record = _comparison_record(
        run_id="run-test",
        outcome=DCMP_DIFFERENT,
        comparison_state=CSTATE_COMPARABLE_DIFFERENT,
        reason="test",
        source=native_left,
        target=native_right,
        delta=50.0,
        view_evidence=evidence,
    )
    assert native_record["pipeline"] == "v1_cross_view"
    assert producer_key(native_record) == PRODUCER_V1_NATIVE

    ocr_left = replace(
        native_left, basis=DIM_BASIS_OCR_CORROBORATED_CHAIN
    )
    ocr_right = replace(
        native_right, basis=DIM_BASIS_OCR_CORROBORATED_CHAIN
    )
    ocr_record = _comparison_record(
        run_id="run-test",
        outcome=DCMP_DIFFERENT,
        comparison_state=CSTATE_COMPARABLE_DIFFERENT,
        reason="test",
        source=ocr_left,
        target=ocr_right,
        delta=50.0,
        view_evidence=evidence,
    )
    assert ocr_record["scope"] == "same_sheet_distinct_views"
    assert ocr_record["pipeline"] == "v1_ocr_assisted"
    assert ocr_record["ocr_assisted"] is True
    assert producer_key(ocr_record) == PRODUCER_V1_OCR_ASSISTED


def test_matching_cross_view_property_is_an_equal_comparison_not_a_finding(tmp_path):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
        tmp_path, size_a=500, size_b=500
    )
    try:
        report = detection.native_dimension_comparison
        assert report["status"] == "completed"
        assert report["cross_view_status"] == "completed"
        assert report["cross_view_pairs_admitted"] == 2
        assert report["cross_view_equal_comparisons"] == 2
        assert report["cross_view_different_comparisons"] == 0
        assert report["cross_view_findings_inserted"] == 0
        assert _finding_rows(db, run_id) == []
        contract = build_review_contract(db, run_id)
        assert contract["counts"]["comparisons"] == 2
        assert contract["counts"]["confirmed_current"] == 0
    finally:
        db.close()


def test_genuine_cross_view_discrepancy_is_one_finding_per_property(tmp_path):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
        tmp_path, size_a=500, size_b=550
    )
    try:
        report = detection.native_dimension_comparison
        assert report["cross_view_status"] == "completed"
        assert report["cross_view_pairs_admitted"] == 2
        assert report["cross_view_different_comparisons"] == 2
        assert report["cross_view_findings_inserted"] == 2
        findings = _finding_rows(db, run_id)
        assert len(findings) == 2
        by_property = {
            json.loads(row["comparison_json"])["property_name"]: row
            for row in findings
        }
        assert set(by_property) == {"cross_section_width", "cross_section_depth"}
        for row in findings:
            comparison = json.loads(row["comparison_json"])
            assert comparison["pipeline"] == "v1_cross_view"
            assert comparison["projection_producer"] == "v1_native"
            assert comparison["scope"] == "same_sheet_distinct_views"
            assert comparison["correspondence_basis"] == (
                "explicit_element_mark+same_sheet_distinct_views"
            )
            assert comparison["cross_view_comparison_version"] == "1.1.0"

            assert {comparison["source_value"], comparison["target_value"]} == {
                500.0,
                550.0,
            }
            evidence = comparison["cross_view"]
            assert comparison["source_view_key"] == evidence["source_view"][
                "view_key"
            ]
            assert comparison["target_view_key"] == evidence["target_view"][
                "view_key"
            ]

            assert evidence["assignment_basis"] == "closed_frame_containment"
            assert evidence["shared_element_mark"] == "S2"
            assert evidence["source_view"]["view_key"] != evidence["target_view"][
                "view_key"
            ]
            assert evidence["source_view"]["view_region"] is not None
            assert evidence["target_view"]["view_region"] is not None
            assert evidence["source_chain_key"]
            assert evidence["target_chain_key"]
            assert comparison["source"]["pdf_x"] is not None
            assert comparison["target"]["pdf_x"] is not None
            assert "milli sjónarhorna" in row["title_is"]
            assert "sömu teikningu" in row["summary_is"]
            assert "S-merkingin" in row["detail_is"]

        # The finding is current under the existing contract, and both report
        # kinds surface its honest scope.
        contract = build_review_contract(db, run_id)
        assert contract["counts"]["current"] == 2
        assert contract["counts"]["native_dimension_comparison_findings"] == 2
        native_coverage = contract["native_dimension_comparison"]
        assert native_coverage["cross_view_status"] == "completed"
        assert native_coverage["cross_view_version"] == "1.1.0"
        assert native_coverage["cross_view_pairs_admitted"] == 2
        assert native_coverage["cross_view_different_comparisons"] == 2
        assert native_coverage["cross_view_findings"] == 2
        assert native_coverage["cross_view_refusal_events"] == 0
        assert native_coverage["engineering_complete"] is True
        assert any(
            "same-sheet cross-view" in note for note in contract["notes"]
        )
        for kind in ("detailed", "management"):
            out = tmp_path / f"cross-view-{kind}.pdf"
            build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    scope="all", report_kind=kind, include_evidence=False
                ),
                output_path=out,
            )
            text = _pdf_text(out)
            assert "sjónarhorna" in text or "sjónarhorn" in text
            assert "COLUMN TYPE S2" in text
            if kind == "detailed":
                assert "500" in text and "550" in text


        # Deterministic local path only: no provider/model is attributed.
        comparison_rows = _comparison_rows(db, run_id)
        assert comparison_rows
        assert all(
            json.loads(row["deterministic_json"]).get("pipeline")
            == "v1_cross_view"
            for row in comparison_rows
        )
        visual_runs = [
            dict(row)
            for row in db.conn.execute(
                "SELECT provider, model FROM visual_runs WHERE run_id = ?",
                (run_id,),
            )
        ]
        assert visual_runs
        assert all(
            row["provider"] == "deterministic" and not row["model"]
            for row in visual_runs
        )
    finally:
        db.close()


def test_ambiguous_or_missing_view_membership_fails_closed(tmp_path):
    for kwargs in (
        {"size_a": 500, "size_b": 550, "frame_b": False},
        {"size_a": 500, "size_b": 550, "views": False},
    ):
        case_dir = tmp_path / (
            "ambiguous" if "frame_b" in kwargs else "no-views"
        )
        case_dir.mkdir()
        db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
            case_dir, **kwargs
        )
        try:
            report = detection.native_dimension_comparison
            assert report["cross_view_status"] == "completed"
            assert report["cross_view_pairs_admitted"] == 0
            assert report["cross_view_findings_inserted"] == 0
            assert report["cross_view_refusal_events"] >= 1
            assert "view_membership_not_closed_frame" in report[
                "cross_view_refusal_counts"
            ]
            assert _finding_rows(db, run_id) == []
            contract = build_review_contract(db, run_id)
            native_coverage = contract["native_dimension_comparison"]
            assert native_coverage["cross_view_refusal_events"] >= 1
            assert native_coverage["engineering_complete"] is False
        finally:
            db.close()


def test_different_subject_or_unsupported_evidence_is_not_compared(tmp_path):
    cases = {
        "different-mark": {"size_a": 500, "size_b": 550, "mark_b": "S3"},
        "no-column-note": {"size_a": 500, "size_b": 550, "include_note": False},
        "no-mm-declaration": {"size_a": 500, "size_b": 550, "include_mm": False},
    }
    for name, kwargs in cases.items():
        case_dir = tmp_path / name
        case_dir.mkdir()
        db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
            case_dir, **kwargs
        )
        try:
            report = detection.native_dimension_comparison
            assert report["cross_view_status"] == "completed"
            assert report["cross_view_pairs_admitted"] == 0
            assert report["cross_view_findings_inserted"] == 0
            assert _finding_rows(db, run_id) == []
        finally:
            db.close()


def test_repeated_chain_in_one_view_is_deduplicated_or_fails_closed(tmp_path):
    # A repeated identical chain in the same view is one reading, not two
    # independent corroborating views. The cross-view pair still yields exactly
    # one finding per property.
    same_dir = tmp_path / "same"
    same_dir.mkdir()
    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
        same_dir, size_a=500, size_b=550, duplicate_a=True, size_a2=500
    )
    try:
        report = detection.native_dimension_comparison
        assert report["cross_view_findings_inserted"] == 2
        assert report["cross_view_refusal_events"] == 0
        assert len(_finding_rows(db, run_id)) == 2
    finally:
        db.close()

    # A repeated chain in the same view with a different value is a same-view
    # disagreement. It must not silently pick one reading or compare it as if
    # it were a second view.
    conflict_dir = tmp_path / "conflict"
    conflict_dir.mkdir()
    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
        conflict_dir, size_a=500, size_b=550, duplicate_a=True, size_a2=525
    )
    try:
        report = detection.native_dimension_comparison
        assert report["cross_view_findings_inserted"] == 0
        assert report["cross_view_refusal_events"] >= 1
        assert report["cross_view_refusal_counts"].get(
            "same_view_disagreement", 0
        ) >= 1
        assert _finding_rows(db, run_id) == []
    finally:
        db.close()


def test_repeated_detection_does_not_duplicate_or_change_the_cross_view_claim(tmp_path):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _run(
        tmp_path, size_a=500, size_b=550
    )
    try:
        first = _finding_rows(db, run_id)
        assert len(first) == 2
        first_ids = {row["fingerprint"] for row in first}
        report = run_native_dimension_comparison(
            db, run_id, config=cfg, include_ocr=True
        )
        assert report.status == "completed"
        assert report.findings_inserted == 0
        assert report.findings_refreshed == 2
        assert report.cross_view_findings_inserted == 0
        assert report.cross_view_findings_refreshed == 2
        assert report.comparisons_deduplicated >= 2
        second = _finding_rows(db, run_id)
        assert len(second) == 2
        assert {row["fingerprint"] for row in second} == first_ids
    finally:
        db.close()


def test_changed_source_invalidates_a_previous_cross_view_finding(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, _detection = _run(
        tmp_path, size_a=500, size_b=550
    )
    try:
        finding = _finding_rows(db, run_id)[0]
        finding_id = int(finding["visual_finding_id"])
        VisualStore(db).set_visual_finding_review(
            finding_id,
            "accepted",
            note="CORE 3A review before source change",
            reviewed_by="QA",
        )
        before = build_review_contract(db, run_id)
        before_finding = next(
            item
            for item in before["findings"]
            if int(item.get("visual_finding_id") or item.get("finding_id") or -1)
            == finding_id
        )
        assert before_finding.get("current_confirmation") is not False
        assert before_finding["machine_stale"] is False

        pdf = Path(cfg.source_root) / next(iter(mapping))
        build_cross_view_column_pdf(pdf, size_a=500, size_b=560)
        after = build_review_contract(db, run_id)
        assert after["source_freshness"]["stale"] is True
        assert after["counts"]["confirmed_current"] == 0
        after_finding = next(
            item
            for item in after["findings"]
            if int(item.get("visual_finding_id") or item.get("finding_id") or -1)
            == finding_id
        )
        assert after_finding["machine_stale"] is True
        assert after_finding["current_confirmation"] is False
        assert after_finding["review_status"] == "accepted"
        assert after_finding["review_note"] == "CORE 3A review before source change"
    finally:
        db.close()
