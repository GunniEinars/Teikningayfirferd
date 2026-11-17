"""CONSTRUCTION REVIEW-19: geometry-first correspondence and contradiction.

Each fixture keeps the drawn geometry, view context and declared scale fixed and
changes only the printed number. The production ``extract -> index -> detect``
path is exercised, including the A-G subject builder. The required invariant is:

* a unique layout cue (text centre over the measured extent midpoint plus
  reading-side placement) fixes the line and extent without the number;
* a changed/contradictory number cannot switch the measured subject;
* a numerically contradicting but geometrically established span is recorded as
  ``contradicted``, never as a confirmed construction defect;
* a genuinely ambiguous geometry stays withheld and is never guessed.
"""

from __future__ import annotations

import json

import fitz

from tests._pdf_fixture import run_pdf_run
from tests.test_construction_review_18_value_independence import (
    _feature,
    _insert,
    _mm,
    _title,
)

W, H = 1191.0, 842.0


def _parallel(
    page,
    *,
    value: str,
    y: float = 500.0,
    extents: tuple[float, ...] = (1000.0, 1300.0),
    text_above: bool = True,
) -> None:
    x0 = 200.0
    boundaries = [x0] + [x0 + _mm(extent) for extent in extents]
    for x in boundaries:
        _feature(page, x)
    for offset, extent in enumerate(extents):
        line_y = y + offset * 12.0
        page.draw_line((x0, line_y), (x0 + _mm(extent), line_y), width=0.5)
        start = x0 if offset == 0 else x0
        end = x0 + _mm(extent)
        for boundary in (start, end):
            lo, hi = (line_y - 7.0, line_y + 7.0)
            page.draw_line((boundary, lo), (boundary, hi), width=0.5)
    # The label belongs to the first (shortest) line. It is written immediately
    # above the line, centred on its extent (the normal producer convention).
    first_y = y
    baseline = first_y - 4.0 if text_above else first_y + 10.0
    width = fitz.get_text_length(value, fontsize=10.0)
    _insert(page, (x0 + x0 + _mm(extents[0])) / 2.0 - width / 2.0, baseline, value, 10.0)


def parallel_line_pdf(path, *, value: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    _parallel(page, value=value)
    _title(page, "CR19-PARALLEL")
    doc.save(str(path))
    doc.close()


def stacked_parallel_pdf(path, *, value: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    _parallel(page, value=value, y=500.0, extents=(1000.0, 1300.0, 900.0))
    _title(page, "CR19-STACKED")
    doc.save(str(path))
    doc.close()


def shifted_equal_length_pdf(path, *, value: str) -> None:
    """Two equal-length unrelated features; only the text's own line is qualified."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    span = _mm(1000.0)
    for x in (x0, x0 + span, x0 + 120.0, x0 + 120.0 + span):
        _feature(page, x)
    page.draw_line((x0, 500.0), (x0 + span, 500.0), width=0.5)
    for boundary in (x0, x0 + span):
        page.draw_line((boundary, 493.0), (boundary, 507.0), width=0.5)
    width = fitz.get_text_length(value, fontsize=10.0)
    _insert(page, (x0 + x0 + span) / 2.0 - width / 2.0, 496.0, value, 10.0)
    # An equal-length unrelated dimension line lower on the sheet.
    page.draw_line((x0 + 120.0, 560.0), (x0 + 120.0 + span, 560.0), width=0.5)
    for boundary in (x0 + 120.0, x0 + 120.0 + span):
        page.draw_line((boundary, 553.0), (boundary, 567.0), width=0.5)
    _title(page, "CR19-SHIFTED-EQUAL")
    doc.save(str(path))
    doc.close()


def missing_termination_pdf(path, *, value: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    page.draw_line((x0, 500.0), (x1, 500.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, 496.0, value, 10.0)
    _title(page, "CR19-NO-TERMINATION")
    doc.save(str(path))
    doc.close()


def imperial_parallel_pdf(path, *, value: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    _parallel(page, value=value, extents=(1000.0, 1300.0))
    _title(page, "CR19-IMPERIAL")
    doc.save(str(path))
    doc.close()


def rotated_parallel_pdf(path, *, value: str) -> None:
    """The same geometry on a /Rotate 90 page; the cue stays in the stored frame."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    _parallel(page, value=value, extents=(1000.0, 1300.0))
    _title(page, "CR19-ROTATED")
    page.set_rotation(90)
    doc.save(str(path))
    doc.close()


def _run(tmp_path, name: str, builder):
    return run_pdf_run(tmp_path, {name: builder}, min_native_text_chars=20)


def _annotations(db, run_id: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT printed_text, printed_value, status, dimension_line, "
            "boundary0, boundary1, reason, evidence_json FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        )
    ]


def _subject(row: dict) -> dict | None:
    evidence = json.loads(row["evidence_json"] or "{}")
    return ((evidence.get("geometric_subject") or {}).get("measurement_subject"))


def _selection(row: dict) -> dict:
    return json.loads(row["evidence_json"] or "{}").get("candidate_selection") or {}


def _corroboration(row: dict) -> dict:
    return json.loads(row["evidence_json"] or "{}").get("measurement_corroboration") or {}


def test_contradictory_value_keeps_the_independently_fixed_subject(tmp_path):
    results = {}
    for value in ("1000", "1010", "700"):
        folder = tmp_path / value
        folder.mkdir()
        db, _cfg, run_id, _ = _run(
            folder, "p.pdf", lambda p, v=value: parallel_line_pdf(p, value=v)
        )
        try:
            rows = _annotations(db, run_id)
            assert len(rows) == 1
            row = rows[0]
            subject = _subject(row)
            selection = _selection(row)
            assert selection["geometry_first"]["status"] == "qualified"
            assert selection["geometry_first"]["value_used"] is False
            assert selection["basis"] == "geometry_first_correspondence"
            # The independent cue keeps the short line for every number.
            assert row["dimension_line"] == 500.0
            assert round(row["boundary1"] - row["boundary0"], 3) == round(
                _mm(1000.0), 3
            )
            assert subject is not None
            assert subject["admission"] == "admitted"
            assert subject["value_used_for_identity"] is False
            results[value] = {
                "id": subject["identifier"],
                "status": row["status"],
                "corroboration": _corroboration(row)["status"],
            }
        finally:
            db.close()
    assert results["1000"]["status"] == "supported"
    assert results["1000"]["corroboration"] == "corroborated"
    assert results["1010"]["corroboration"] == "corroborated"
    assert results["700"]["status"] == "ambiguous"
    assert results["700"]["corroboration"] == "contradicted"
    assert (
        results["1000"]["id"]
        == results["1010"]["id"]
        == results["700"]["id"]
    )


def test_stacked_parallel_string_selects_the_text_line(tmp_path):
    correct = tmp_path / "correct"
    changed = tmp_path / "changed"
    correct.mkdir()
    changed.mkdir()
    db_a, _c, run_a, _ = _run(
        correct, "p.pdf", lambda p: stacked_parallel_pdf(p, value="1000")
    )
    db_b, _c, run_b, _ = _run(
        changed, "p.pdf", lambda p: stacked_parallel_pdf(p, value="900")
    )
    try:
        a = _annotations(db_a, run_a)[0]
        b = _annotations(db_b, run_b)[0]
        assert a["dimension_line"] == b["dimension_line"] == 500.0
        assert _selection(a)["geometry_first"]["status"] == "qualified"
        assert _selection(b)["geometry_first"]["status"] == "qualified"
        assert _subject(a)["identifier"] == _subject(b)["identifier"]
    finally:
        db_a.close()
        db_b.close()


def test_equal_length_unrelated_feature_is_not_selected(tmp_path):
    db, _c, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: shifted_equal_length_pdf(p, value="1000")
    )
    try:
        row = _annotations(db, run_id)[0]
        selection = _selection(row)
        assert selection["geometry_first"]["status"] == "qualified"
        # The cue must keep the line whose extent midpoint lies under the text,
        # not the equal-length line elsewhere on the sheet.
        assert row["dimension_line"] == 500.0
        assert _subject(row)["admission"] == "admitted"
    finally:
        db.close()


def test_missing_termination_never_creates_a_subject(tmp_path):
    db, _c, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: missing_termination_pdf(p, value="1000")
    )
    try:
        rows = _annotations(db, run_id)
        for row in rows:
            subject = _subject(row)
            assert subject is None or subject["admission"] != "admitted"
    finally:
        db.close()


def test_imperial_label_uses_the_same_geometry_cue(tmp_path):
    metric = tmp_path / "metric"
    imperial = tmp_path / "imperial"
    metric.mkdir()
    imperial.mkdir()
    db_a, _c, run_a, _ = _run(
        metric, "p.pdf", lambda p: parallel_line_pdf(p, value="1000")
    )
    db_b, _c, run_b, _ = _run(
        imperial, "p.pdf", lambda p: imperial_parallel_pdf(p, value="3' - 3 3/8\"")
    )
    try:
        a = _annotations(db_a, run_a)[0]
        b = _annotations(db_b, run_b)[0]
        assert _selection(a)["geometry_first"]["status"] == "qualified"
        assert _selection(b)["geometry_first"]["status"] == "qualified"
        assert a["dimension_line"] == b["dimension_line"] == 500.0
        assert _subject(a)["identifier"] == _subject(b)["identifier"]
    finally:
        db_a.close()
        db_b.close()


def test_coverage_and_contract_report_the_contradiction_truthfully(tmp_path):
    from bim_engine.analysis_coverage import build_coverage_summary
    from bim_engine.review_contract import build_review_contract

    db, _cfg, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: parallel_line_pdf(p, value="1300")
    )
    try:
        summary = build_coverage_summary(db, run_id)
        engineering = summary.engineering_evidence
        assert engineering["annotations_geometry_first_applied"] == 1
        assert engineering["annotations_scale_contradicted"] == 1
        assert any(
            "stangast á við óháða mælda lengd" in text
            for text in summary.limitations
        )
        contract = build_review_contract(db, run_id)
        projected = contract["analysis_coverage"]["engineering_evidence"]
        assert projected["annotations_geometry_first_applied"] == 1
        assert projected["annotations_scale_contradicted"] == 1
        # The contradiction is a recorded disagreement, not a confirmed defect.
        assert not contract["findings"]
    finally:
        db.close()


def test_rotated_page_keeps_the_same_layout_cue(tmp_path):
    db, _cfg, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: rotated_parallel_pdf(p, value="1000")
    )
    try:
        row = _annotations(db, run_id)[0]
        evidence = json.loads(row["evidence_json"] or "{}")
        assert evidence["page_rotation"] == 90
        assert _selection(row)["geometry_first"]["status"] == "qualified"
        assert _selection(row)["basis"] == "geometry_first_correspondence"
        assert row["dimension_line"] == 500.0
        assert _subject(row)["admission"] == "admitted"
    finally:
        db.close()
