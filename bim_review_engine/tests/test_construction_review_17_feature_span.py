"""CONSTRUCTION REVIEW-17: value-independent native feature-span subjects.

Every fixture is a synthetic PyMuPDF drawing driven through the production
``extract -> index`` path. The tests exercise the real annotation extractor,
the real native geometry index and the real A-G subject builder. They are
synthetic layouts, not copies of any real drawing.

The central claim being proved is narrow: a supported dimension whose two
measured boundaries each coincide with exactly one independent native line gets
a *value-independent geometric subject* (the spacing between those two lines).
The subject is not a building-element identity and never writes a comparison.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0

FEATURE = "feature_span"
PROPERTY = "feature_to_feature_spacing"
SCOPE = "page_feature_pair"


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _mm(value: float, scale: int = 50) -> float:
    return float(value) * 72.0 / 25.4 / float(scale)


def _title(page, number: str, scale: str = "1:50") -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, "Grunnteikning", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, scale, 12.0)
    _insert(page, tx + 200.0, ty + 70.0, "Verknumer:", 8.0)
    _insert(page, tx + 200.0, ty + 84.0, "23022", 12.0)


def _hfeature(page, x: float, lo: float = 300.0, hi: float = 470.0) -> None:
    page.draw_line((x, lo), (x, hi), width=0.35)


def _hfeature_dimension(
    page, x0: float, x1: float, y: float, value: str
) -> None:
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, y - 4.0, value, 10.0)


def feature_pdf(
    path: Path,
    *,
    number: str = "CR17-FEAT-01",
    value: str = "1000",
    scale: int = 50,
    vertical: bool = False,
    features: bool = True,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    span = _mm(1000.0, scale)
    if vertical:
        y0 = 200.0
        y1 = y0 + span
        x = 400.0
        if features:
            page.draw_line((250.0, y0), (470.0, y0), width=0.35)
            page.draw_line((250.0, y1), (470.0, y1), width=0.35)
        page.draw_line((x, y0), (x, y1), width=0.5)
        for boundary in (y0, y1):
            page.draw_line((x - 7.0, boundary), (x + 7.0, boundary), width=0.5)
        page.insert_text((x - 18.0, (y0 + y1) / 2.0), value, fontsize=10.0, rotate=90)
    else:
        x0 = 200.0
        x1 = x0 + span
        if features:
            _hfeature(page, x0)
            _hfeature(page, x1)
        _hfeature_dimension(page, x0, x1, 500.0, value)
    _title(page, number)
    doc.save(str(path))
    doc.close()


def competing_feature_pdf(path: Path) -> None:
    """Two independent collinear runs meet the right boundary."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    page.draw_line((x0, 300.0), (x0, 460.0), width=0.35)
    page.draw_line((x1, 300.0), (x1, 460.0), width=0.35)
    # gap of 8 pt (> merge gap 6) and both runs reach the dimension line
    page.draw_line((x1, 468.0), (x1, 490.0), width=0.35)
    _hfeature_dimension(page, x0, x1, 500.0, "1000")
    _title(page, "CR17-FEAT-02")
    doc.save(str(path))
    doc.close()


def distractor_feature_pdf(path: Path) -> None:
    """Two dimensions share a left boundary and a nearby third feature line.

    The value never selects the feature: each dimension's own measured
    boundaries decide which native lines it binds.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    x2 = x0 + _mm(1300.0)
    for x in (x0, x1, x2):
        page.draw_line((x, 150.0), (x, 470.0), width=0.35)
    _hfeature_dimension(page, x0, x1, 500.0, "1000")
    _hfeature_dimension(page, x0, x2, 520.0, "1300")
    _title(page, "CR17-FEAT-DIST")
    doc.save(str(path))
    doc.close()


def closed_footprint_pdf(path: Path) -> None:
    """A dimension whose boundaries are a closed footprint keeps its footprint."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    page.draw_rect(fitz.Rect(x0, 200.0, x1, 260.0), width=0.35)
    _hfeature_dimension(page, x0, x1, 300.0, "1000")
    _title(page, "CR17-FEAT-CLOSED")
    doc.save(str(path))
    doc.close()


def imperial_feature_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:24", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1066.8, 24)  # 3'-6" at 1:24
    _hfeature(page, x0)
    _hfeature(page, x1)
    _hfeature_dimension(page, x0, x1, 500.0, "3'-6\"")
    _title(page, "CR17-FEAT-IMP", scale="1:24")
    doc.save(str(path))
    doc.close()


def _imperial_dimension(
    page, x0: float, x1: float, y: float, value: str
) -> None:
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 16.0, y - 4.0, value, 9.0)


def imperial_chain_pdf(path: Path, *, overall: str = "3'-0\"") -> None:
    """A 1'-0" + 2'-0" chain and its parallel 3'-0" overall, at 1:10."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 120.0, "MALIKVARDAR", 9.0)
    _insert(page, 60.0, 160.0, "1:10", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(304.8, 10)  # 1'-0"
    x2 = x1 + _mm(609.6, 10)  # 2'-0"
    _imperial_dimension(page, x0, x1, 300.0, "1'-0\"")
    _imperial_dimension(page, x1, x2, 300.0, "2'-0\"")
    _imperial_dimension(page, x0, x2, 340.0, overall)
    _title(page, "CR17-IMP-CHAIN", scale="1:10")
    doc.save(str(path))
    doc.close()


def same_feature_two_values_pdf(path: Path) -> None:
    """One feature pair, two printed values that both agree with the scale.

    The two dimensions measure the same native lines at different line offsets.
    Their feature identity must be identical because the printed value is not
    part of it.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    page.draw_line((x0, 300.0), (x0, 490.0), width=0.35)
    page.draw_line((x1, 300.0), (x1, 490.0), width=0.35)
    _hfeature_dimension(page, x0, x1, 500.0, "1000")
    _hfeature_dimension(page, x0, x1, 540.0, "1005")
    _title(page, "CR17-FEAT-TWOVAL")
    doc.save(str(path))
    doc.close()


def _rows(db, run_id: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT printed_text, printed_value, status, orientation, boundary0, "
            "boundary1, unit_status, property_name, identity_scope, evidence_json "
            "FROM dimension_annotations WHERE run_id = ? ORDER BY printed_value",
            (run_id,),
        )
    ]


def _subject(row: dict) -> dict:
    evidence = json.loads(row["evidence_json"] or "{}")
    return evidence.get("geometric_subject") or {}


def _measurement(row: dict) -> dict | None:
    return _subject(row).get("measurement_subject")


def _run(tmp_path: Path, name: str, builder) -> tuple:
    return run_pdf_run(
        tmp_path, {name: builder}, min_native_text_chars=20
    )


def test_horizontal_feature_span_is_a_value_independent_subject(tmp_path):
    db, _cfg, run_id, _ = _run(tmp_path, "feat.pdf", feature_pdf)
    try:
        rows = _rows(db, run_id)
        assert len(rows) == 1
        row = rows[0]
        assert row["status"] == "supported"
        subject = _subject(row)
        assert subject["highest_stage"] == "E"
        semantic = subject["semantic_subject"]
        assert semantic["category"] == FEATURE
        assert semantic["property"] == PROPERTY
        assert semantic["identity_scope"] == SCOPE
        assert semantic["value_independent"] is True
        assert semantic["comparison_admitted"] is False
        measurement = _measurement(row)
        assert measurement["admission"] == "admitted"
        assert measurement["subject_class"] == FEATURE
        assert measurement["value_used_for_identity"] is False
        assert measurement["printed_value_used_for_subject_identity"] is False
        assert measurement["identifier"].startswith("FEATURE:H:")
        assert row["property_name"] == PROPERTY
        assert row["identity_scope"] == SCOPE
        evidence = measurement["evidence"]
        assert evidence["feature_a"]["status"] == "confirmed"
        assert evidence["feature_b"]["status"] == "confirmed"
        assert evidence["feature_a"]["coordinate"] == round(row["boundary0"], 3)
        assert evidence["feature_b"]["coordinate"] == round(row["boundary1"], 3)
        assert evidence["dimension_line"] == 500.0
    finally:
        db.close()


def test_vertical_feature_span_is_admitted(tmp_path):
    db, _cfg, run_id, _ = _run(
        tmp_path, "vfeat.pdf", lambda p: feature_pdf(p, vertical=True, number="V")
    )
    try:
        row = _rows(db, run_id)[0]
        assert row["status"] == "supported"
        measurement = _measurement(row)
        assert measurement["admission"] == "admitted"
        assert measurement["identifier"].startswith("FEATURE:V:")
        assert _subject(row)["highest_stage"] == "E"
    finally:
        db.close()


def test_competing_feature_lines_are_refused(tmp_path):
    db, _cfg, run_id, _ = _run(tmp_path, "comp.pdf", competing_feature_pdf)
    try:
        row = _rows(db, run_id)[0]
        assert row["status"] == "supported"
        subject = _subject(row)
        assert subject["highest_stage"] == "D"
        measurement = _measurement(row)
        assert measurement["admission"] == "withheld"
        assert "competing" in measurement["admission_reason"]
        assert measurement["identifier"] is None
        assert row["identity_scope"] is None
    finally:
        db.close()


def test_missing_feature_lines_are_refused(tmp_path):
    db, _cfg, run_id, _ = _run(
        tmp_path, "nofeat.pdf", lambda p: feature_pdf(p, features=False, number="N")
    )
    try:
        row = _rows(db, run_id)[0]
        assert row["status"] == "supported"
        measurement = _measurement(row)
        assert measurement["admission"] == "withheld"
        assert measurement["admission_reason"]
        assert _subject(row)["highest_stage"] == "D"
    finally:
        db.close()


def test_each_dimension_binds_its_own_boundaries_not_the_value(tmp_path):
    """The value never chooses the feature: two dimensions bind independently.

    CONSTRUCTION REVIEW-18 tightened the subject claim. Each annotation still
    measures its own recorded boundaries, but because the other parallel line is
    also a plausible value-selected geometry, the *subject* of the later
    dimension is withheld instead of being described as value-independent. The
    earlier CR17 test asserted admission for both; that claim was too strong.
    """

    db, _cfg, run_id, _ = _run(tmp_path, "dist.pdf", distractor_feature_pdf)
    try:
        rows = _rows(db, run_id)
        assert len(rows) == 2
        by_value = {row["printed_value"]: row for row in rows}
        short = by_value[1000.0]
        long = by_value[1300.0]
        short_m = _measurement(short)
        long_m = _measurement(long)
        assert short_m["admission"] == "admitted"
        assert long_m["admission"] == "withheld"
        assert (
            long_m["admission_reason"]
            == "annotation_geometry_selection_value_dependent"
        )
        # Each subject's measured boundaries are its own annotation boundaries.
        assert short_m["evidence"]["measured_boundaries"] == [
            round(short["boundary0"], 3),
            round(short["boundary1"], 3),
        ]
        assert long_m["evidence"]["measured_boundaries"] == [
            round(long["boundary0"], 3),
            round(long["boundary1"], 3),
        ]
        assert long_m["identifier"] is None
        assert long["status"] == "supported"
    finally:
        db.close()


def test_identity_is_unchanged_when_the_printed_value_changes(tmp_path):
    """The same feature pair keeps one identity across two scale-agreeing values.

    The two dimensions are on the same page and share the same native feature
    lines. ``1005`` agrees with the drawn span at the declared 1:50 scale (0.5 %
    error), so both readings are supported; their identity must be identical
    because the printed value is deliberately absent from it.
    """

    db, _cfg, run_id, _ = _run(
        tmp_path, "twoval.pdf", same_feature_two_values_pdf
    )
    try:
        rows = _rows(db, run_id)
        assert len(rows) == 2
        by_value = {row["printed_value"]: row for row in rows}
        a = by_value[1000.0]
        b = by_value[1005.0]
        assert a["status"] == "supported"
        assert b["status"] == "supported"
        ma = _measurement(a)
        mb = _measurement(b)
        assert ma["admission"] == "admitted"
        assert mb["admission"] == "admitted"
        assert ma["identity_key"] == mb["identity_key"]
        assert ma["identifier"] == mb["identifier"]
        assert ma["evidence"]["measured_boundaries"] == mb["evidence"][
            "measured_boundaries"
        ]
    finally:
        db.close()


def test_closed_footprint_keeps_its_footprint_subject(tmp_path):
    """A closed footprint is not re-described as a generic feature span."""

    db, _cfg, run_id, _ = _run(tmp_path, "closed.pdf", closed_footprint_pdf)
    try:
        rows = _rows(db, run_id)
        assert rows
        row = rows[0]
        assert row["status"] == "supported"
        association = json.loads(
            db.conn.execute(
                "SELECT association_json FROM dimension_annotations WHERE run_id=?",
                (run_id,),
            ).fetchone()[0]
            or "null"
        )
        assert association and association["status"] == "associated"
        assert _measurement(row) is None
        assert row["identity_scope"] is None
    finally:
        db.close()


def test_imperial_feature_span_is_admitted_with_normalised_quantity(tmp_path):
    db, _cfg, run_id, _ = _run(tmp_path, "impfeat.pdf", imperial_feature_pdf)
    try:
        row = _rows(db, run_id)[0]
        assert row["status"] == "supported"
        assert row["unit_status"] == "explicit_imperial_value_notation"
        assert abs(row["printed_value"] - 1066.8) < 1e-6
        measurement = _measurement(row)
        assert measurement["admission"] == "admitted"
        assert _subject(row)["highest_stage"] == "E"
    finally:
        db.close()


def test_coverage_and_contract_report_subjects_without_a_comparison(tmp_path):
    from bim_engine.analysis_coverage import build_coverage_summary
    from bim_engine.review_contract import build_review_contract

    db, _cfg, run_id, _ = _run(tmp_path, "cov.pdf", feature_pdf)
    try:
        summary = build_coverage_summary(db, run_id)
        cov = summary.measurement_subject_coverage
        assert cov["measurement_subject_version"] == "1.3.0"
        assert cov["subject_class_counts"].get("feature_span") == 1
        assert cov["qualified_observations"] == 1
        assert cov["qualified_distinct_identities"] == 1
        assert cov["comparison_admitted_subjects"] == 0
        assert cov["comparison_authority"] == "not_established"
        assert any("eiginleikaviðfanga" in text for text in summary.limitations)

        contract = build_review_contract(db, run_id)
        projected = contract["analysis_coverage"]["measurement_subject_coverage"]
        assert projected["subject_class_counts"].get("feature_span") == 1
        assert projected["comparison_admitted_subjects"] == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Imperial engineering check through the unchanged R-J1 arithmetic
# ---------------------------------------------------------------------------


def _chain_result(db, run_id):
    from bim_engine.dimension_chain import detect_dimension_chains

    return detect_dimension_chains(db, run_id)


def test_imperial_dimension_chain_is_checked_and_consistent(tmp_path):
    db, _cfg, run_id, _ = _run(tmp_path, "impchain.pdf", imperial_chain_pdf)
    try:
        result = _chain_result(db, run_id)
        assert result.qualified_chains == 1
        assert result.consistent_exact == 1
        assert result.arithmetic_disagreements == 0
        chain = result.chains[0]
        assert len(chain.segments) == 2
        assert abs(chain.total_value - 914.4) < 1e-9
        assert abs(chain.overall_value - 914.4) < 1e-9
        assert {segment.printed_text for segment in chain.segments} == {
            "1'-0\"",
            "2'-0\"",
        }
    finally:
        db.close()


def test_imperial_dimension_chain_disagreement_is_one_advisory_inquiry(tmp_path):
    from bim_engine.detection import DetectionController

    db, cfg, run_id, _ = _run(
        tmp_path,
        "impconflict.pdf",
        lambda p: imperial_chain_pdf(p, overall="3'-0 1/2\""),
    )
    try:
        result = _chain_result(db, run_id)
        assert result.qualified_chains == 1
        assert result.arithmetic_disagreements == 1
        chain = result.chains[0]
        assert abs(abs(chain.difference_mm) - 12.7) < 1e-6

        DetectionController(db, cfg).detect(
            run_id, rule_ids=["R-J1"]
        )
        findings = list(
            db.conn.execute(
                "SELECT category, severity, review_status, comparison_json "
                "FROM findings WHERE run_id = ? AND rule_id = 'R-J1'",
                (run_id,),
            )
        )
        assert len(findings) == 1
        assert findings[0]["category"] == "dimension_chain_integrity"
        assert findings[0]["severity"] == "inquiry"
        assert findings[0]["review_status"] == "unreviewed"
        payload = json.loads(findings[0]["comparison_json"])
        assert payload["printed_value_used_for_chain_identity"] is False
        assert payload["geometry_established_independently_of_values"] is True
    finally:
        db.close()
