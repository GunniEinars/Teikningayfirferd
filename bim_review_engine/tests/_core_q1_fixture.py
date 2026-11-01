"""CORE-Q1 ground-truth synthetic engineering drawings.

These builders write **real PDFs** that are ingested by the production
extraction/indexing/detection path. Nothing here writes database rows, expected
findings or a comparator result: every case must earn its outcome from the
production pipeline.

The sheets follow the drafting conventions observed in the reference production
collection:

* a standalone scale label (``1:50``) and a construction ``mm`` unit note;
* a printed title block carrying drawing number, project, issue, category and
  sheet scale;
* a measured element drawn as a closed rectangle with a printed type mark inside
  it, and a dimension line with real extension lines whose drawn span equals the
  printed value at the declared scale.

``overshoot_pt`` reproduces the reference producer's drafting style, where the
dimension-line stroke runs on past both extension lines. With that style the
stroke *endpoints* are not the measured boundaries; the extension lines are.

Ground truth for every case lives in :data:`CASES` and is asserted by
``tests/test_core_q1_detection_quality.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._pdf_save import save_deterministic

W, H = 1191.0, 842.0
SCALE_TEXT = "1:50"
#: Points per millimetre at the declared 1:50 sheet scale.
MM_PER_PT = 25.4 / 72.0 * 50.0
UNIT_NOTE = "Allar viddir i mm nema annad se tekid fram."


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), str(text), fontsize=float(size))


def _callout(page, target: str, marker_label: str, *, x: float = 700.0, y: float = 120.0) -> None:
    """A printed callout: a marker glyph above a standalone drawing number."""

    _insert(page, x, y, target, 9.4)
    _insert(page, x + 5.0, y - 20.0, marker_label, 13.2)
    _insert(page, x - 38.0, y - 18.0, "SECT", 9.0)


def plan_sheet_pdf(
    path: Path,
    *,
    number: str,
    value: int = 2000,
    mark: str = "Z1",
    issue: str = "A",
    project: str = "77031",
    scale_text: str | None = SCALE_TEXT,
    overshoot_pt: float = 0.0,
    footprint: bool = True,
    mark_present: bool = True,
    reference: str | None = None,
    reference_marker: str = "A12",
    dimension_line: bool = True,
    title: str | None = None,
) -> Path:
    """One plan sheet with a printed mark and one admitted dimension."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 200.0, UNIT_NOTE, 9.0)
    if scale_text:
        _insert(page, 60.0, 160.0, scale_text, 10.0)
    if title:
        _insert(page, 60.0, 230.0, title, 10.0)

    length = float(value) / MM_PER_PT
    x0, x1 = 200.0, 200.0 + length
    y = 300.0
    if dimension_line:
        page.draw_line(
            (x0 - overshoot_pt, y), (x1 + overshoot_pt, y), width=0.5
        )
        # Real extension lines crossing the dimension line. These are the
        # measured boundaries regardless of how far the stroke runs on.
        for boundary in (x0, x1):
            page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
        mid = (x0 + x1) / 2.0
        _insert(page, mid - 14.0, y - 4.0, str(value), 10.0)
    if footprint:
        page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)
    if mark_present:
        mid = (x0 + x1) / 2.0
        _insert(page, mid + 22.0, y - 20.0, mark, 10.0)
    if reference:
        _callout(page, reference, reference_marker)

    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknumer:", 8.0)
    _insert(page, tx, ty + 48.0, project, 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Utgafa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, issue, 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    if scale_text:
        # A sheet with no declared scale has no scale authority at all: the
        # title-block slot stays empty instead of being filled with a guess.
        _insert(page, tx + 230.0, ty + 48.0, scale_text, 12.0)
    save_deterministic(doc, path)
    doc.close()
    return path


def raster_sheet_pdf(
    path: Path,
    *,
    number: str,
    value: int = 1500,
    mark: str = "V7",
    issue: str = "A",
    project: str = "77031",
) -> Path:
    """A scanned-style sheet: the value exists only as raster pixels.

    The title block is native (identity is resolvable) but there is no native
    dimension geometry, no native scale label and no native value text. Only a
    real local OCR read can recover the printed number, and it must never be
    promoted to an engineering comparison from text alone.
    """

    from PIL import Image, ImageDraw, ImageFont

    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (640, 240), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=72)
    box = draw.textbbox((0, 0), str(value), font=font)
    draw.text(
        ((640 - (box[2] - box[0])) / 2.0 - box[0], (240 - (box[3] - box[1])) / 2.0 - box[1]),
        str(value),
        fill="black",
        font=font,
    )
    png = path.with_suffix(".raster.png")
    image.save(png)

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_image(fitz.Rect(200.0, 200.0, 700.0, 420.0), filename=str(png))
    _insert(page, 210.0, 500.0, mark, 10.0)
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknumer:", 8.0)
    _insert(page, tx, ty + 48.0, project, 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Utgafa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, issue, 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, SCALE_TEXT, 12.0)
    _insert(page, tx, ty + 64.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 78.0, "Grunnmynd", 11.0)
    save_deterministic(doc, path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------

ID_A = "21031-TC-902-20000-1-01"
ID_B = "21031-TC-902-20000-1-02"
ID_C = "21031-TC-902-20000-1-03"
ID_D = "21031-TC-902-20000-1-04"
ID_E = "21031-TC-902-20000-1-05"
ID_R0 = "21031-TC-902-20000-1-11"
ID_R1 = "21031-TC-902-20000-1-11"
ID_OCR = "21031-TC-902-20000-1-21"

#: ``case`` -> ground truth. ``expect`` is the engineering truth, not a
#: prediction of the implementation.
CASES: dict[str, dict] = {
    "case1_equal": {
        "title": "Equal dimension on the same verified type-marked subject",
        "drawings": [ID_A, ID_B],
        "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2000],
        "expect_admitted": True,
        "expect_outcome": "equal",
        "expect_findings": 0,
        "independent_justification": (
            "Both sheets print the same explicit element mark Z1 with a 2000 mm "
            "cross-sectional extent drawn at the same declared 1:50 scale, and a "
            "resolved printed reference joins the two sheets."
        ),
    },
    "case2_discrepancy": {
        "title": "Genuine dimensional discrepancy on one verified subject",
        "drawings": [ID_A, ID_C],
        "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2100],
        "expect_admitted": True,
        "expect_outcome": "different",
        "expect_findings": 1,
        "independent_justification": (
            "Identical mark, property, direction, unit, scale and project; the "
            "printed extent differs by 100 mm. Nothing in the drawings explains "
            "the change, so the two readings cannot both be right for one type."
        ),
    },
    "case2b_discrepancy_overshoot": {
        "title": "Same discrepancy drawn with the reference drafting overshoot",
        "drawings": [ID_A, ID_D],
        "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2100],
        "expect_admitted": True,
        "expect_outcome": "different",
        "expect_findings": 1,
        "drafting_overshoot_pt": 3.5,
        "independent_justification": (
            "As case 2, but both dimension lines run 3.5 pt past their extension "
            "lines. The measured boundaries are the extension lines, which are "
            "drawn exactly 2000 mm and 2100 mm apart at 1:50."
        ),
    },
    "case3_cross_view": {
        "title": "Same subject and property in two views of one sheet",
        "drawings": ["21031-TC-902-20000-1-31"],
        "subject": "COLUMN TYPE S2",
        "property": "cross_section_width",
        "expected_values_mm": [500, 500],
        "expect_admitted": True,
        "expect_outcome": "equal",
        "expect_findings": 0,
        "independent_justification": (
            "One sheet carries two closed, headed views with declared 1:50 "
            "scales and an admitted S2 chain in each; both views print the same "
            "500 mm width for the same column type."
        ),
    },
    "case5_cross_revision": {
        "title": "Changed value between two identified revisions of one drawing",
        "drawings": [ID_R0],
        "subject": "COLUMN TYPE S2",
        "property": "cross_section_width",
        "expected_values_mm": [500, 550],
        "expect_admitted": True,
        "expect_outcome": "different",
        "expect_findings": 2,
        "independent_justification": (
            "The same printed drawing number, project and element mark appear "
            "with two distinct complete issue letters; revision B prints 550 mm "
            "where revision A prints 500 mm. That is a revision difference."
        ),
    },
    "case4_detail_to_parent": {
        "title": "Detail sheet compared with the plan that calls it out",
        "drawings": [ID_A, ID_B],
        "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2100],
        "expect_admitted": True,
        "expect_outcome": "different",
        "expect_findings": 1,
        "independent_justification": (
            "The plan prints a callout to the detail sheet, and both sheets print "
            "the same element mark at the same scale with different extents. The "
            "detail-to-parent relationship is asserted only by that callout; the "
            "engine has no detail-parent property binding of its own."
        ),
    },
    "case6_distinct_subjects": {
        "title": "Similar geometry, two different physical subjects",
        "drawings": [ID_A, ID_E],
        "subject": "TYPELEVEL:Z1 vs TYPELEVEL:U4",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2100],
        "expect_admitted": False,
        "expect_outcome": "no_subject_match",
        "expect_findings": 0,
        "independent_justification": (
            "Z1 and U4 are different printed element marks and therefore "
            "different column types. Proximity and a similar drawn size do not "
            "make them one subject; comparing them would fabricate a conflict."
        ),
    },
    "case7_insufficient_evidence": {
        "title": "No declared scale authority for the drawn span",
        "drawings": [ID_A, ID_B],
        "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent",
        "expected_values_mm": [2000, 2000],
        "expect_admitted": False,
        "expect_outcome": "refused",
        "expect_findings": 0,
        "variant": "no_scale",
        "independent_justification": (
            "Without a declared scale neither printed value can be checked "
            "against its drawn span, so no engineering comparison is provable."
        ),
    },
    "case8_ocr_only": {
        "title": "Raster-only printed value",
        "drawings": [ID_OCR],
        "subject": "TYPELEVEL:V7",
        "property": "marked_element_extent",
        "expected_values_mm": [1500],
        "expect_admitted": False,
        "expect_outcome": "refused",
        "expect_findings": 0,
        "requires_ocr": True,
        "independent_justification": (
            "The number exists only as pixels. There is no native dimension line, "
            "termination geometry or independent scale evidence, so a text read "
            "cannot establish an engineering measurement."
        ),
    },
}


