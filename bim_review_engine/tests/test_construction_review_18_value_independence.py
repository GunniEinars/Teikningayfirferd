"""CONSTRUCTION REVIEW-18: value-independent candidate geometry selection.

The phase-B requirement is narrow and adversarial: keep the drawn geometry, the
view context and the declared scale identical, and change only the printed
dimension text. An independently unambiguous text placement must keep the same
measured line and extent; a numerically better-matching nearby line must not win.

Every fixture is a synthetic PyMuPDF drawing driven through the production
``extract -> index`` path, so the real annotation producer, the real native
geometry index and the real A-G subject builder are exercised.
"""

from __future__ import annotations

import json

import fitz

from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0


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


def _feature(page, x: float, lo: float = 300.0, hi: float = 470.0) -> None:
    page.draw_line((x, lo), (x, hi), width=0.35)


def parallel_line_pdf(path, *, value: str) -> None:
    """Two plausible parallel lines; the label sits on the short one.

    The short line (1000 mm at 1:50) is the line the text is written above. A
    second, longer line (1300 mm) sits 12 pt further away — still inside the
    text search window. Changing the printed value from 1000 to 1300 must not
    move the measurement to the longer line.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    x2 = x0 + _mm(1300.0)
    for x in (x0, x1, x2):
        _feature(page, x)
    # the labelled short dimension line
    page.draw_line((x0, 500.0), (x1, 500.0), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, 493.0), (boundary, 507.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, 496.0, value, 10.0)
    # an unlabelled longer dimension line, 12 pt below the text
    page.draw_line((x0, 512.0), (x2, 512.0), width=0.5)
    for boundary in (x0, x2):
        page.draw_line((boundary, 505.0), (boundary, 519.0), width=0.5)
    _title(page, "CR18-PARALLEL")
    doc.save(str(path))
    doc.close()


def overlapping_stroke_pdf(path, *, value: str) -> None:
    """One line coordinate with two overlapping extents.

    Geometry alone cannot say which extent is measured: both strokes contain the
    printed text. The value selects one, so the annotation may not claim a
    value-independent subject.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    x2 = x0 + _mm(1300.0)
    for x in (x0, x1, x2):
        _feature(page, x)
    page.draw_line((x0, 500.0), (x1, 500.0), width=0.5)
    page.draw_line((x0, 500.0), (x2, 500.0), width=0.5)
    for boundary in (x0, x1, x2):
        page.draw_line((boundary, 493.0), (boundary, 507.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, 496.0, value, 10.0)
    _title(page, "CR18-OVERLAP")
    doc.save(str(path))
    doc.close()


def single_line_pdf(path, *, value: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, "GRUNNTEIKNING", 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    x0 = 200.0
    x1 = x0 + _mm(1000.0)
    for x in (x0, x1):
        _feature(page, x)
    page.draw_line((x0, 500.0), (x1, 500.0), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, 493.0), (boundary, 507.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, 496.0, value, 10.0)
    _title(page, "CR18-SINGLE")
    doc.save(str(path))
    doc.close()


def _run(tmp_path, name: str, builder):
    return run_pdf_run(tmp_path, {name: builder}, min_native_text_chars=20)


def _row(db, run_id: str) -> dict:
    rows = [
        dict(row)
        for row in db.conn.execute(
            "SELECT printed_text, printed_value, status, dimension_line, "
            "boundary0, boundary1, reason, evidence_json FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert len(rows) == 1
    return rows[0]


def _selection(row: dict) -> dict:
    return json.loads(row["evidence_json"] or "{}").get("candidate_selection") or {}


def _measurement(row: dict) -> dict | None:
    evidence = json.loads(row["evidence_json"] or "{}")
    subject = evidence.get("geometric_subject") or {}
    return subject.get("measurement_subject")


def test_changed_value_cannot_become_a_value_independent_subject(tmp_path):
    """CR19: the layout cue keeps the subject when the number changes.

    Two plausible parallel lines (both with real terminations) measure different
    extents. CR18 withheld both because the value could select between them.
    CR19's geometry-first cue now fixes the short line independently: the text
    centre lies over its extent midpoint and the line is on the reading side. The
    changed value therefore keeps the same measured line and subject; it is
    recorded as a printed-value contradiction instead of switching the geometry.
    """

    correct = tmp_path / "correct"
    changed = tmp_path / "changed"
    correct.mkdir()
    changed.mkdir()
    db_a, _cfg_a, run_a, _ = _run(
        correct, "p.pdf", lambda p: parallel_line_pdf(p, value="1000")
    )
    db_b, _cfg_b, run_b, _ = _run(
        changed, "p.pdf", lambda p: parallel_line_pdf(p, value="1300")
    )
    try:
        a = _row(db_a, run_a)
        b = _row(db_b, run_b)
        assert a["status"] == "supported"
        # The changed value no longer agrees with the independently established
        # span, so the annotation value is ambiguous. The geometry is not.
        assert b["status"] == "ambiguous"
        selection_a = _selection(a)
        selection_b = _selection(b)
        assert selection_a["selected_line"] == selection_b["selected_line"]
        assert selection_a["selected_boundaries"] == selection_b["selected_boundaries"]
        assert selection_a["geometry_stable"] is False
        assert selection_b["geometry_stable"] is False
        assert selection_a["basis"] == "geometry_first_correspondence"
        assert selection_b["basis"] == "geometry_first_correspondence"
        assert selection_a["geometry_first"]["status"] == "qualified"
        assert selection_b["geometry_first"]["status"] == "qualified"
        assert selection_a["geometry_first"]["value_used"] is False
        assert selection_b["geometry_first"]["value_used"] is False
        assert selection_a["plausible_geometry_count"] >= 2
        assert selection_b["plausible_geometry_count"] >= 2
        assert len(selection_a["plausible_extents"]) >= 2
        # The same independently established engineering subject survives the
        # wrong number; only the corroboration verdict changes.
        measurement_a = _measurement(a)
        measurement_b = _measurement(b)
        assert measurement_a["admission"] == "admitted"
        assert measurement_b["admission"] == "admitted"
        assert measurement_a["identifier"] == measurement_b["identifier"]
        assert measurement_a["value_used_for_identity"] is False
        evidence_a = json.loads(a["evidence_json"] or "{}")
        evidence_b = json.loads(b["evidence_json"] or "{}")
        assert evidence_a["measurement_corroboration"]["status"] == "corroborated"
        assert evidence_b["measurement_corroboration"]["status"] == "contradicted"
        assert evidence_b["measurement_corroboration"]["measured_span_mm"] == 1000.0
        assert evidence_b["measurement_corroboration"]["printed_value_mm"] == 1300.0
        assert "independently fix" in a["reason"]
        assert "disagrees with the independently measured" in b["reason"]
    finally:
        db_a.close()
        db_b.close()


def test_value_selected_extent_is_not_claimed_value_independent(tmp_path):
    """Two overlapping extents at one coordinate cannot be a stable subject."""

    db, _cfg, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: overlapping_stroke_pdf(p, value="1000")
    )
    try:
        row = _row(db, run_id)
        selection = _selection(row)
        assert selection["geometry_stable"] is False
        measurement = _measurement(row)
        assert measurement is not None
        assert measurement["admission"] == "withheld"
        assert (
            measurement["admission_reason"]
            == "annotation_geometry_selection_value_dependent"
        )
        assert measurement["identifier"] is None
    finally:
        db.close()


def test_single_plausible_line_keeps_the_value_independent_subject(tmp_path):
    db, _cfg, run_id, _ = _run(
        tmp_path, "p.pdf", lambda p: single_line_pdf(p, value="1000")
    )
    try:
        row = _row(db, run_id)
        selection = _selection(row)
        assert selection["candidate_count"] == 1
        assert selection["geometry_stable"] is True
        assert row["status"] == "supported"
        measurement = _measurement(row)
        assert measurement["admission"] == "admitted"
        assert measurement["value_used_for_identity"] is False
    finally:
        db.close()
