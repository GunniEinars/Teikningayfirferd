"""CORE 3A-R — cross-view evidence orientation, coverage and reporting.

These tests are regression proof obligations for the three independently
confirmed Core 3A defects:

* F1 — the persisted side-by-side claim must never swap the two views' values,
  coordinates or chain keys, for either input orientation;
* F2 — a same-mark candidate that the chain extractor quarantined must limit
  truthful engineering coverage without becoming comparable or producing a
  finding, and an unrelated quarantined annotation must not invalidate a
  completed comparison;
* F3 — the management report must preserve both full view headings and both
  readings (wrapped, not clipped), and the UI must count views, view pairs and
  engineering property comparisons as distinct units.

Fixtures are synthetic. No installed or production data is touched.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import fitz
import pytest

from bim_engine.cross_view_comparison import CrossViewAnalysis
from bim_engine.native_dimension_comparison import (
    latest_native_dimension_comparison,
    run_native_dimension_comparison,
)
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import build_review_contract
from bim_engine.skill_dimension import DimensionObservation, dimension_subject
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore

from tests._core3a_cross_view_fixture import build_cross_view_column_pdf
from tests._offline_core1r_fixture import FakeOcrEngine, run_ocr_pdf_run

LONG_HEADING_A = "1 SNID - STEYPTAR SULUR I GRUNNMYND A-A"
LONG_HEADING_B = "2 SNID - STEYPTAR SULUR I TVERSNID UM GRUNN B-B"


def _run(tmp_path: Path, tag: str = "case", *, pdfs=None, **kwargs):
    case = tmp_path / tag
    case.mkdir(parents=True, exist_ok=True)
    builders = pdfs or {
        "cross.pdf": lambda path: build_cross_view_column_pdf(path, **kwargs)
    }
    return run_ocr_pdf_run(
        case,
        builders,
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


def _chain_rows(db: Database, run_id: str):
    return {
        str(row["chain_key"]): dict(row)
        for row in db.conn.execute(
            "SELECT * FROM dimension_chains WHERE run_id = ?", (run_id,)
        )
    }


def _view_headings(db: Database, run_id: str):
    return {
        str(row["view_key"]): row["heading"]
        for row in db.conn.execute(
            "SELECT view_key, heading FROM drawing_views WHERE run_id = ?", (run_id,)
        )
    }


def _pdf(path: Path) -> fitz.Document:
    return fitz.open(str(path))


def _pdf_text(path: Path) -> str:
    doc = _pdf(path)
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _normalise(text: str) -> str:
    return " ".join(text.replace("\u00ad", "").split())


def _assert_lines_inside_page(path: Path) -> None:
    doc = _pdf(path)
    try:
        for page in doc:
            width = float(page.rect.width)
            height = float(page.rect.height)
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    x0, y0, x1, y1 = line["bbox"]
                    assert x0 >= 8.0, (x0, page.number)
                    assert x1 <= width - 8.0, (x1, width, page.number)
                    assert y1 <= height, (y1, height, page.number)
    finally:
        doc.close()


def _assert_orientation(
    db: Database,
    run_id: str,
    *,
    heading_values: dict[str, float],
    expected_findings: int = 2,
):
    """Assert every persisted/contract/PDF side stays bound to its own evidence."""

    chains = _chain_rows(db, run_id)
    headings = _view_headings(db, run_id)
    findings = _finding_rows(db, run_id)
    assert len(findings) == expected_findings

    contract = build_review_contract(db, run_id)
    by_finding = {
        int(item["finding_id"]): item
        for item in contract["findings"]
        if item.get("cross_view")
    }
    assert len(by_finding) == expected_findings

    for row in findings:
        comparison = json.loads(row["comparison_json"])
        evidence = comparison["cross_view"]
        for side_name, chain_key_name in (
            ("source", "source_chain_key"),
            ("target", "target_chain_key"),
        ):
            side = comparison[side_name]
            view_side = evidence[f"{side_name}_view"]
            # Persisted comparison anchor and cross-view evidence agree.
            assert comparison[f"{side_name}_view_key"] == view_side["view_key"]
            assert side["view_key"] == view_side["view_key"]
            assert evidence[chain_key_name] == side["evidence_geometry"]["chain_key"]
            # The chain that is named is the chain that produced this value.
            chain = chains[side["evidence_geometry"]["chain_key"]]
            assert float(chain["value"]) == pytest.approx(float(side["value"]))
            # The heading is the actual persisted heading of that view.
            assert view_side["view_heading"] == headings[view_side["view_key"]]
            # The heading/value pair is the synthetic source fact.
            assert heading_values[str(view_side["view_heading"])] == pytest.approx(
                float(side["value"])
            )
            assert side["pdf_x"] is not None and side["pdf_y"] is not None

        detail = row["detail_is"]
        source_heading = evidence["source_view"]["view_heading"]
        target_heading = evidence["target_view"]["view_heading"]
        assert f"„{source_heading}“" in detail
        assert f"„{target_heading}“" in detail
        assert f"mæld {float(comparison['source']['value']):.1f} mm" in detail
        assert f"mæld {float(comparison['target']['value']):.1f} mm" in detail

        projected = by_finding[int(row["visual_finding_id"])]["cross_view"]
        assert projected["attribution_consistent"] is True
        assert projected["source"]["view_key"] == evidence["source_view"]["view_key"]
        assert projected["target"]["view_key"] == evidence["target_view"]["view_key"]
        assert projected["source"]["view_heading"] == source_heading
        assert projected["target"]["view_heading"] == target_heading
        assert projected["source"]["value"] == comparison["source"]["value"]
        assert projected["target"]["value"] == comparison["target"]["value"]
        assert (
            projected["source"]["chain_key"]
            == comparison["source"]["evidence_geometry"]["chain_key"]
        )
        assert (
            projected["target"]["chain_key"]
            == comparison["target"]["evidence_geometry"]["chain_key"]
        )


# ---------------------------------------------------------------------------
# F1 — comparator orientation and evidence attribution
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs,heading_values",
    [
        (
            {"size_a": 500, "size_b": 550},
            {"1 SNIÐ": 500.0, "2 SNIÐ": 550.0},
        ),
        (
            {"size_a": 550, "size_b": 500},
            {"1 SNIÐ": 550.0, "2 SNIÐ": 500.0},
        ),
        (
            {"size_a": 550, "size_b": 500, "reverse_draw": True},
            {"1 SNIÐ": 550.0, "2 SNIÐ": 500.0},
        ),
    ],
)
def test_cross_view_orientation_is_bound_to_the_comparator_pair(
    tmp_path, kwargs, heading_values
):
    db, _cfg, run_id, *_rest = _run(tmp_path, **kwargs)
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["cross_view_different_comparisons"] == 2
        assert report["cross_view_distinct_views"] == 2
        assert report["cross_view_view_pairs_admitted"] == 1
        assert report["cross_view_property_comparisons_admitted"] == 2
        _assert_orientation(db, run_id, heading_values=heading_values)
    finally:
        db.close()


def test_equal_cross_view_values_create_no_finding_in_either_order(tmp_path):
    for index, kwargs in enumerate(
        ({"size_a": 500, "size_b": 500}, {"size_a": 500, "size_b": 500, "reverse_draw": True})
    ):
        case = tmp_path / f"equal-{index}"
        case.mkdir()
        db, _cfg, run_id, *_rest = _run(case, **kwargs)
        try:
            report = latest_native_dimension_comparison(db, run_id)
            assert report["cross_view_equal_comparisons"] == 2
            assert report["cross_view_different_comparisons"] == 0
            assert report["cross_view_findings_inserted"] == 0
            assert _finding_rows(db, run_id) == []
            contract = build_review_contract(db, run_id)
            assert contract["analysis_coverage"]["overall_status"] in (
                "analyzed_with_no_reportable_findings",
                "fully_analyzed",
            )
            assert contract["native_dimension_comparison"]["engineering_complete"] is True
        finally:
            db.close()


def test_repeated_comparison_keeps_orientation_and_fingerprints(tmp_path):
    db, cfg, run_id, *_rest = _run(tmp_path, size_a=550, size_b=500)
    try:
        first = _finding_rows(db, run_id)
        first_ids = {row["fingerprint"] for row in first}
        _assert_orientation(
            db, run_id, heading_values={"1 SNIÐ": 550.0, "2 SNIÐ": 500.0}
        )
        report = run_native_dimension_comparison(db, run_id, config=cfg, include_ocr=True)
        assert report.status == "completed"
        assert report.findings_inserted == 0
        assert report.findings_refreshed == 2
        second = _finding_rows(db, run_id)
        assert {row["fingerprint"] for row in second} == first_ids
        _assert_orientation(
            db, run_id, heading_values={"1 SNIÐ": 550.0, "2 SNIÐ": 500.0}
        )
    finally:
        db.close()


def _observation(value: float, *, view_key: str, chain_key: str):
    return DimensionObservation(
        page_uid="page",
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
        evidence_geometry={"chain_key": chain_key, "element_mark": "S2"},
    )


def test_evidence_for_reorients_a_reverse_pair_and_fails_closed_on_a_mismatch():
    a = _observation(500.0, view_key="view-a", chain_key="chain-a")
    b = _observation(550.0, view_key="view-b", chain_key="chain-b")
    stored = {
        "version": "1.1.0",
        "source_view": {"view_key": "view-b", "view_heading": "B", "scale_denominator": 100},
        "target_view": {"view_key": "view-a", "view_heading": "A", "scale_denominator": 50},
        "source_chain_key": "chain-b",
        "target_chain_key": "chain-a",
    }
    analysis = CrossViewAnalysis(
        conflicts=(),
        equal_pairs=(),
        incompatible_pairs=(),
        pair_evidence={
            (a.page_uid, *dimension_subject(a)[:2], "view-b", "view-a"): stored
        },
    )
    oriented = analysis.evidence_for(a, b)
    assert oriented["source_view"]["view_key"] == "view-a"
    assert oriented["target_view"]["view_key"] == "view-b"
    assert oriented["source_chain_key"] == "chain-a"
    assert oriented["target_chain_key"] == "chain-b"
    assert oriented["applied_scale_denominator"] == 50

    wrong_chain = _observation(500.0, view_key="view-a", chain_key="other-chain")
    assert analysis.evidence_for(wrong_chain, b) == {}

    mismatched = dict(stored)
    mismatched["source_chain_key"] = "chain-c"
    analysis2 = CrossViewAnalysis(
        conflicts=(),
        equal_pairs=(),
        incompatible_pairs=(),
        pair_evidence={
            (a.page_uid, *dimension_subject(a)[:2], "view-b", "view-a"): mismatched
        },
    )
    assert analysis2.evidence_for(a, b) == {}


def test_changed_source_preserves_review_and_stored_orientation(tmp_path):
    db, cfg, run_id, mapping, *_rest = _run(tmp_path, size_a=550, size_b=500)
    try:
        finding = _finding_rows(db, run_id)[0]
        finding_id = int(finding["visual_finding_id"])
        VisualStore(db).set_visual_finding_review(
            finding_id,
            "accepted",
            note="CORE 3A-R orientation review",
            reviewed_by="QA",
        )
        pdf = Path(cfg.source_root) / next(iter(mapping))
        build_cross_view_column_pdf(pdf, size_a=550, size_b=560)
        contract = build_review_contract(db, run_id)
        assert contract["source_freshness"]["stale"] is True
        item = next(
            entry
            for entry in contract["findings"]
            if int(entry.get("visual_finding_id") or entry.get("finding_id") or -1)
            == finding_id
        )
        assert item["machine_stale"] is True
        assert item["review_status"] == "accepted"
        assert item["review_note"] == "CORE 3A-R orientation review"
        # Historical evidence is not rewritten by a source change.
        comparison = json.loads(finding["comparison_json"])
        assert (
            comparison["source_view_key"]
            == comparison["cross_view"]["source_view"]["view_key"]
        )
        assert (
            comparison["source"]["evidence_geometry"]["chain_key"]
            == comparison["cross_view"]["source_chain_key"]
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# F2 — quarantined evidence is visible in engineering coverage
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"include_note": False},
        {"include_mm": False},
    ],
)
def test_relevant_quarantined_candidate_limits_truthful_coverage(tmp_path, kwargs):
    db, _cfg, run_id, *_rest = _run(tmp_path, size_a=500, size_b=550, **kwargs)
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["cross_view_pairs_admitted"] == 0
        assert report["cross_view_findings_inserted"] == 0
        assert report["cross_view_quarantined_candidates"] == 2
        assert report["cross_view_refusal_events"] == 2
        assert report["cross_view_refusal_counts"] == {
            "quarantined_cross_view_candidate": 2
        }
        assert report["engineering_complete"] is False
        assert report["cross_view_reason"] == "quarantined_cross_view_candidate"
        assert _finding_rows(db, run_id) == []

        contract = build_review_contract(db, run_id)
        native = contract["native_dimension_comparison"]
        assert native["engineering_complete"] is False
        assert native["cross_view_quarantined_candidates"] == 2
        assert native["cross_view_limited"] is True
        assert native["cross_view_pairs_admitted"] == 0
        assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
        joined = " ".join(contract["notes"])
        assert "quarantined" in joined
        assert "not absent evidence" in joined
        coverage_limits = " ".join(contract["analysis_coverage"]["limitations"])
        assert "quarantined" in coverage_limits
        assert "not absent evidence" in coverage_limits
        examples = report["cross_view_refusal_examples"]
        assert examples and all(
            item["reason"] == "quarantined_cross_view_candidate"
            and item["validation_status"] == "quarantined_unverified_identifier"
            and item["validation_note"]
            for item in examples
        )
    finally:
        db.close()


def test_duplicate_quarantined_chains_are_not_counted_multiple_times(tmp_path):
    db, _cfg, run_id, *_rest = _run(
        tmp_path, size_a=500, size_b=550, duplicate_a=True, include_note=False
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        chain_rows = _chain_rows(db, run_id)
        assert len(chain_rows) == 6  # two properties x (two view-A + one view-B)
        assert all(
            row["validation_status"] == "quarantined_unverified_identifier"
            for row in chain_rows.values()
        )
        # One limitation per engineering property, not one per persisted row.
        assert report["cross_view_quarantined_candidates"] == 2
        assert report["cross_view_refusal_counts"][
            "quarantined_cross_view_candidate"
        ] == 2
        assert report["engineering_complete"] is False
        assert _finding_rows(db, run_id) == []
    finally:
        db.close()


def test_unrelated_quarantined_annotation_does_not_invalidate_valid_comparison(
    tmp_path,
):
    db, _cfg, run_id, *_rest = _run(
        tmp_path, size_a=550, size_b=500, extra_mark="S99"
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        chains = _chain_rows(db, run_id)
        assert any(
            row["element_mark"] == "S99"
            and row["validation_status"] == "quarantined_unverified_identifier"
            for row in chains.values()
        )
        # S99 exists in only one view, so it is not a cross-view candidate.
        assert report["cross_view_quarantined_candidates"] == 0
        assert report["cross_view_refusal_events"] == 0
        assert report["cross_view_different_comparisons"] == 2
        assert report["cross_view_findings_inserted"] == 2
        assert report["engineering_complete"] is True
        _assert_orientation(
            db, run_id, heading_values={"1 SNIÐ": 550.0, "2 SNIÐ": 500.0}
        )
        contract = build_review_contract(db, run_id)
        assert contract["analysis_coverage"]["overall_status"] == "analyzed_with_findings"
    finally:
        db.close()


def test_valid_and_invalid_comparison_subjects_in_one_project(tmp_path):
    builders = {
        "valid.pdf": lambda path: build_cross_view_column_pdf(
            path, size_a=550, size_b=500
        ),
        "invalid.pdf": lambda path: build_cross_view_column_pdf(
            path,
            number="21031-TC-902-20000-1-00-A42",
            size_a=500,
            size_b=550,
            include_note=False,
        ),
    }
    db, _cfg, run_id, *_rest = _run(tmp_path, pdfs=builders)
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["cross_view_different_comparisons"] == 2
        assert report["cross_view_findings_inserted"] == 2
        assert report["cross_view_quarantined_candidates"] == 2
        assert report["engineering_complete"] is False
        findings = _finding_rows(db, run_id)
        assert len(findings) == 2
        for row in findings:
            comparison = json.loads(row["comparison_json"])
            assert comparison["source"]["source_identifier"] == (
                "21031-TC-902-20000-1-00-A41"
            )
        contract = build_review_contract(db, run_id)
        assert contract["counts"]["current"] == 2
        assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
    finally:
        db.close()


def test_ambiguous_element_identity_fails_closed_without_a_false_candidate(tmp_path):
    db, cfg, run_id, *_rest = _run(tmp_path, size_a=550, size_b=500)
    try:
        # Preserve the row but remove its explicit mark: no same-mark cross-view
        # subject can be established. The projection must not invent one and must
        # not present the ambiguous row as a quarantined same-mark candidate.
        before = latest_native_dimension_comparison(db, run_id)
        assert before["cross_view_findings_inserted"] == 2
        chains = _chain_rows(db, run_id)
        target = sorted(chains.values(), key=lambda item: item["property_name"])[0]
        db.conn.execute(
            "UPDATE dimension_chains SET element_mark = '' WHERE run_id = ? "
            "AND chain_key = ?",
            (run_id, target["chain_key"]),
        )
        db.conn.commit()
        report = run_native_dimension_comparison(db, run_id, config=cfg, include_ocr=True)
        # The ambiguous row cannot establish a subject, so that property is not
        # compared. The *other* property still has two unambiguous S2 readings
        # and remains a valid comparison; nothing is invented for the ambiguous
        # side and no quarantine limitation is claimed for it.
        assert report.cross_view_different_comparisons == 1
        assert report.cross_view_quarantined_candidates == 0
        current_findings = [
            json.loads(row["comparison_json"])
            for row in _finding_rows(db, run_id)
            if row["visual_run_id"] == report.visual_run_id
        ]
        assert len(current_findings) == 1
        assert current_findings[0]["property_name"] == "cross_section_width"
        # The historical finding is preserved but is no longer current.
        contract = build_review_contract(db, run_id)
        assert contract["counts"]["current"] == 1
        assert contract["analysis_coverage"]["overall_status"] in (
            "partially_analyzed",
            "analyzed_with_findings",
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# F3 — reporting and counting semantics
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs,expected",
    [
        (
            {"size_a": 550, "size_b": 500, "heading_a": LONG_HEADING_A, "heading_b": LONG_HEADING_B},
            {LONG_HEADING_A: 550.0, LONG_HEADING_B: 500.0},
        ),
        (
            {
                "size_a": 500,
                "size_b": 550,
                "heading_a": LONG_HEADING_A,
                "heading_b": LONG_HEADING_B,
                "reverse_draw": True,
            },
            {LONG_HEADING_A: 500.0, LONG_HEADING_B: 550.0},
        ),
    ],
)
def test_pdfs_preserve_full_headings_values_and_provenance(tmp_path, kwargs, expected):
    db, _cfg, run_id, *_rest = _run(tmp_path, **kwargs)
    try:
        _assert_orientation(db, run_id, heading_values=expected)
        contract = build_review_contract(db, run_id)
        by_finding = {
            int(item["finding_id"]): item
            for item in contract["findings"]
            if item.get("cross_view")
        }
        assert len(by_finding) == 2
        for kind in ("detailed", "management"):
            out = tmp_path / f"cross3ar-{kind}.pdf"
            build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    scope="all", report_kind=kind, include_evidence=False
                ),
                output_path=out,
            )
            text = _normalise(_pdf_text(out))
            _assert_lines_inside_page(out)
            for heading, value in expected.items():
                assert heading in text, (kind, heading)
                assert f"„{heading}“: {value:g} mm" in text, (kind, heading, value)
            assert "COLUMN TYPE S2" in text
            assert "21031-TC-902-20000-1-00-A41" in text
            assert "gerðarstig" in text
            assert "vísbending" in text
            assert text.count("Samanburður milli sjónarhorna á sömu teikningu") == 2
            if kind == "management":
                assert "Sömu teikning — mismunandi sjónarhorn" in text
            for item in by_finding.values():
                assert item["cross_view"]["drawing_identifier"] in text
                assert f"blaðsíða {int(item['cross_view']['page_index']) + 1}" in text
    finally:
        db.close()
