"""CORE-Q2 ground-truth synthetic subject-identity drawings.

Each builder writes a **real PDF** consumed by the production extraction and
indexing path. No expected subject identity, comparison or finding is written to
the database: every outcome must be earned from native geometry, printed text and
the production association rules.

The sheets follow the same drafting conventions as ``tests/_core_q1_fixture``: a
standalone ``1:50`` scale label, a construction ``mm`` note, a printed title
block, a closed footprint with a dimension line outside it and real extension
lines at the measured boundaries.

Ground truth per scene is in :data:`SCENES` and is asserted by
``tests/test_core_q2_subject_identity.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._core_q1_fixture import MM_PER_PT, SCALE_TEXT, W, H
from tests._pdf_save import save_deterministic
from tests._pdf_fixture import _insert  # the same text-insertion helper

UNIT_NOTE = "Allar viddir i mm nema annad se tekid fram."


def _title_block(page, number: str, *, scale_text: str | None = SCALE_TEXT) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknumer:", 8.0)
    _insert(page, tx, ty + 48.0, "77031", 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Utgafa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, "A", 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    if scale_text:
        _insert(page, tx + 230.0, ty + 48.0, scale_text, 12.0)


def _sheet(doc, *, number: str, scale_text: str | None = SCALE_TEXT, rotation: int = 0):
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 200.0, UNIT_NOTE, 9.0)
    if scale_text:
        _insert(page, 60.0, 160.0, scale_text, 10.0)
    _title_block(page, number, scale_text=scale_text)
    if rotation:
        page.set_rotation(rotation)
    return page


def _length_pt(value: int) -> float:
    return float(value) / MM_PER_PT


def _dimension(page, *, x0: float, y: float, value: int, overshoot: float = 0.0) -> float:
    """A horizontal dimension line with real extension lines at its boundaries."""
    length = _length_pt(value)
    x1 = x0 + length
    page.draw_line((x0 - overshoot, y), (x1 + overshoot, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, y - 4.0, str(value), 10.0)
    return x1


def _footprint(page, *, x0: float, x1: float, y: float, top: float = 45.0, bottom: float = 8.0):
    page.draw_rect(fitz.Rect(x0, y - top, x1, y - bottom), color=(0, 0, 0), width=0.8)


def _mark(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    _insert(page, x, baseline, text, size)


def _save(doc, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    save_deterministic(doc, path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------


def scene_inside(path: Path) -> Path:
    """1. Printed mark safely inside the measured subject footprint."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-01")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_outside_beyond(path: Path) -> Path:
    """2. Printed mark far outside the measured subject footprint."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-02")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1600)
    _footprint(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 100.0, "U1")
    return _save(doc, path)


def scene_adjacent_outside(path: Path) -> Path:
    """3. Printed mark adjacent to, but outside, the footprint edge."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-03")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1700)
    _footprint(page, x0=x0, x1=x1, y=y)
    # The footprint top edge is y-45. The text centre sits ~6 pt above it.
    _mark(page, x0 + 10.0, y - 50.0, "U1")
    return _save(doc, path)


def scene_two_subjects(path: Path) -> Path:
    """4. Two similar subjects with different marks in one view."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-04")
    y = 300.0
    x0 = 200.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    x2 = 400.0
    x3 = _dimension(page, x0=x2, y=y, value=1800)
    _footprint(page, x0=x2, x1=x3, y=y)
    _mark(page, x2 + 10.0, y - 20.0, "U2")
    return _save(doc, path)


def scene_competing_marks(path: Path) -> Path:
    """5. Two different printed marks inside one measured footprint."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-05")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    # Both labels sit near an element boundary: the upper one is nearer the
    # dimension line, the lower one is inside the near-edge band. Both are
    # admissible under the containment and band rules.
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    _mark(page, x0 + 10.0, y - 24.0, "U2")
    return _save(doc, path)


def scene_competing_same_mark(path: Path) -> Path:
    """5b. The same printed mark duplicated inside one footprint (control)."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-06")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    _mark(page, x0 + 10.0, y - 34.0, "U1")
    return _save(doc, path)


def scene_nested(path: Path) -> Path:
    """6. A column footprint nested inside a pad footprint.

    The pad is marked ``U2``; the column dimension measures the inner footprint,
    which does not contain the mark.
    """

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-07")
    y = 300.0
    pad_x0 = 200.0
    pad_x1 = _dimension(page, x0=pad_x0, y=y, value=1500)
    _footprint(page, x0=pad_x0, x1=pad_x1, y=y)
    _mark(page, pad_x0 + 10.0, y - 20.0, "U2")
    col_x0 = pad_x0 + 30.0
    col_x1 = _dimension(page, x0=col_x0, y=y, value=400)
    # The inner column footprint shares the 400 mm boundaries.
    page.draw_rect(fitz.Rect(col_x0, y - 26.0, col_x1, y - 16.0), color=(0, 0, 0), width=0.8)
    return _save(doc, path)


def scene_rotated(path: Path) -> Path:
    """7. The same safe association on a /Rotate 90 sheet."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-08", rotation=90)
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_different_property(path: Path) -> Path:
    """8. A dimension on an adjacent, differently marked closed region."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-09")
    y = 300.0
    pad_x0 = 200.0
    pad_x1 = _dimension(page, x0=pad_x0, y=y, value=1500)
    _footprint(page, x0=pad_x0, x1=pad_x1, y=y)
    _mark(page, pad_x0 + 10.0, y - 20.0, "U1")
    opening_x0 = 330.0
    opening_x1 = _dimension(page, x0=opening_x0, y=y, value=900)
    _footprint(page, x0=opening_x0, x1=opening_x1, y=y)
    return _save(doc, path)


def scene_non_element_region(path: Path) -> Path:
    """9. A subject-like closed region that is a symbol enclosure, not an element.

    A square detail bubble with a printed callout drawing number and a dimension
    line beneath it. Nothing inside is an element mark, and the bubble is not an
    engineering element.
    """

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-10")
    y = 300.0
    x0 = 220.0
    x1 = _dimension(page, x0=x0, y=y, value=800)
    page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)
    _insert(page, x0 + 6.0, y - 24.0, "C50.998", 9.4)
    _insert(page, x0 + 6.0, y - 12.0, "E", 10.0)
    return _save(doc, path)


def scene_ocr_only_mark(path: Path) -> Path:
    """10. The only subject mark exists as raster pixels, not native text."""

    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (120, 60), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=36)
    draw.text((14, 8), "U1", fill="black", font=font)
    png = path.with_suffix(".mark.png")
    png.parent.mkdir(parents=True, exist_ok=True)
    image.save(png)

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-20000-2-11")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    page.insert_image(fitz.Rect(x0 + 8.0, y - 30.0, x0 + 28.0, y - 20.0), filename=str(png))
    return _save(doc, path)


BUILDERS = {
    "inside": scene_inside,
    "outside_beyond": scene_outside_beyond,
    "adjacent_outside": scene_adjacent_outside,
    "two_subjects": scene_two_subjects,
    "competing_marks": scene_competing_marks,
    "competing_same_mark": scene_competing_same_mark,
    "nested": scene_nested,
    "rotated": scene_rotated,
    "different_property": scene_different_property,
    "non_element_region": scene_non_element_region,
    "ocr_only_mark": scene_ocr_only_mark,
}

#: ``scene`` -> ordered ground truth for the printed values in that scene.
#: ``subject`` is ``None`` when the engineering evidence does not justify a
#: subject at all. ``property`` is the property a *correct* association would
#: project, or ``None``.
SCENES: dict[str, dict] = {
    "inside": {
        "title": "mark inside the measured footprint",
        "expect": {1500: {"subject": "TYPELEVEL:U1", "scope": "type_level_printed_mark", "property": "marked_element_extent"}},
        "justification": (
            "U1 is printed inside the closed footprint whose opposite edges are "
            "the measured boundaries, and the drawn span agrees with 1:50."
        ),
    },
    "outside_beyond": {
        "title": "mark far outside the footprint",
        "expect": {1600: {"subject": None}},
        "justification": (
            "A printed mark 100 pt above the measured footprint says nothing "
            "about the extent being measured."
        ),
    },
    "adjacent_outside": {
        "title": "mark adjacent to but outside the footprint",
        "expect": {1700: {"subject": None}},
        "justification": (
            "Proximity to an element is not identity; the mark is outside the "
            "closed footprint that the dimension measures."
        ),
    },
    "two_subjects": {
        "title": "two similar subjects with different marks",
        "expect": {
            1500: {"subject": "TYPELEVEL:U1", "scope": "type_level_printed_mark", "property": "marked_element_extent"},
            1800: {"subject": "TYPELEVEL:U2", "scope": "type_level_printed_mark", "property": "marked_element_extent"},
        },
        "justification": (
            "Each dimension measures its own closed footprint and each footprint "
            "contains exactly one printed mark."
        ),
    },
    "competing_marks": {
        "title": "two different marks inside one footprint",
        "expect": {1500: {"subject": None}},
        "justification": (
            "One closed footprint cannot name two different element types. "
            "Choosing the label nearest the dimension line would fabricate a "
            "subject; the reading must stay unassociated."
        ),
    },
    "competing_same_mark": {
        "title": "the same mark duplicated inside one footprint",
        "expect": {1500: {"subject": "TYPELEVEL:U1", "scope": "type_level_printed_mark", "property": "marked_element_extent"}},
        "justification": (
            "Both printed labels carry the same identifier, so they name one "
            "subject; duplication is not ambiguity."
        ),
    },
    "nested": {
        "title": "column footprint nested inside a marked pad footprint",
        "expect": {
            1500: {"subject": "TYPELEVEL:U2", "scope": "type_level_printed_mark", "property": "marked_element_extent"},
            400: {"subject": None},
        },
        "justification": (
            "U2 is inside the pad, and 1500 measures the pad. The 400 mm "
            "dimension measures the inner column footprint, which does not "
            "contain the mark; the two properties are different objects."
        ),
    },
    "rotated": {
        "title": "/Rotate 90 sheet with a safe association",
        "expect": {1500: {"subject": "TYPELEVEL:U1", "scope": "type_level_printed_mark", "property": "marked_element_extent"}},
        "justification": (
            "Page rotation changes the displayed orientation only; the stored "
            "CropBox frame still contains the mark inside the closed footprint."
        ),
    },
    "different_property": {
        "title": "dimension on an adjacent, differently marked region",
        "expect": {
            1500: {"subject": "TYPELEVEL:U1", "scope": "type_level_printed_mark", "property": "marked_element_extent"},
            900: {"subject": None},
        },
        "justification": (
            "The opening is a separate closed region with no printed mark; the "
            "U1 pad's mark must not be borrowed for it."
        ),
    },
    "non_element_region": {
        "title": "closed region that is a symbol enclosure",
        "expect": {800: {"subject": None}},
        "justification": (
            "A detail bubble carries a drawing number and a symbol letter, not "
            "an element type mark inside the measured region."
        ),
    },
    "ocr_only_mark": {
        "title": "subject mark exists only as raster pixels",
        "expect": {1500: {"subject": None}},
        "justification": (
            "Without native text, the mark cannot be read as printed evidence; "
            "pixels are not an authoritative subject identifier in this path."
        ),
    },
}
