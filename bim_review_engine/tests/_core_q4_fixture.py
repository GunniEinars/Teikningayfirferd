"""CORE-Q4 ground-truth synthetic footprint-recovery drawings.

Each builder writes a **real PDF** consumed by the production extraction and
indexing path. Nothing here writes expected geometry, subject identity or a
comparison: every outcome must be earned from native strokes, printed text and
the production association rules.

The CORE-Q4 defect is specific: ``SpatialIndex.rectangles_with_axis_bounds``
kept only the first 12 perpendicular strokes per measured boundary in storage
order. A hatched section puts many short strokes at the same coordinate as a
real footprint side, so the side was dropped before any geometric validation
ran. :func:`_hatch` reproduces that drafting condition exactly: short vertical
strokes at the measured boundary, drawn *before* the closed footprint, so the
genuine side sits beyond the candidate window.

Ground truth lives in :data:`SCENES` and is asserted by
``tests/test_core_q4_footprint_recovery.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._core_q2_fixture import _dimension, _mark, _save, _sheet

#: Distance from the dimension line to the footprint bottom edge, matching the
#: CORE-Q1/Q2 drafting convention.
FOOTPRINT_TOP_OFFSET = 45.0
FOOTPRINT_BOTTOM_OFFSET = 8.0


def _rect(
    page,
    *,
    x0: float,
    x1: float,
    y: float,
    top: float = FOOTPRINT_TOP_OFFSET,
    bottom: float = FOOTPRINT_BOTTOM_OFFSET,
    dashed: bool = False,
) -> None:
    """Four real strokes at the exact coordinates.

    Drawing the sides as individual lines (rather than a rectangle item) keeps
    every coordinate byte-identical to the dimension extension lines and hatch
    strokes, so the fixture isolates *storage order* from coordinate rounding.
    """

    kwargs = {"color": (0, 0, 0), "width": 0.8}
    if dashed:
        kwargs["dashes"] = "[3 3] 0"
    upper, lower = y - top, y - bottom
    page.draw_line((x0, upper), (x1, upper), **kwargs)
    page.draw_line((x1, upper), (x1, lower), **kwargs)
    page.draw_line((x1, lower), (x0, lower), **kwargs)
    page.draw_line((x0, lower), (x0, upper), **kwargs)


def _hatch(
    page,
    *,
    x: float,
    y: float,
    count: int = 16,
    top: float = 42.0,
    bottom: float = 11.0,
    length: float = 5.0,
    width: float = 0.5,
) -> None:
    """Short vertical strokes at one measured boundary, drawn before the footprint.

    ``count > 12`` guarantees that the genuine footprint side would be the
    13th-or-later stroke at this coordinate in storage order.
    """

    upper = y - top
    lower = y - bottom
    step = (lower - upper) / float(count + 1)
    for index in range(count):
        start = upper + step * (index + 0.5)
        page.draw_line((x, start), (x, start + length), width=width)


def _sheet_with_scale(doc, number: str, *, rotation: int = 0):
    return _sheet(doc, number=number, rotation=rotation)


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------


def scene_control_few_candidates(path: Path) -> Path:
    """1. Closed footprint with fewer than 12 perpendicular candidates."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-01")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1200)
    _rect(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_hatch_hidden_solid(path: Path) -> Path:
    """2. Solid footprint hidden behind 16 hatch strokes drawn first."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-02")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1300)
    _hatch(page, x=x1, y=y)
    _rect(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_hatch_hidden_but_footprint_first(path: Path) -> Path:
    """3. Same geometry as scene 2, opposite PDF storage order."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-03")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1300)
    _rect(page, x0=x0, x1=x1, y=y)
    _hatch(page, x=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_multiple_opposing_sides(path: Path) -> Path:
    """4. Two plausible footprints share the measured boundaries equally near."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-04")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1400)
    _rect(page, x0=x0, x1=x1, y=y)
    # A second closed side pair within the 1 pt boundary tolerance and 2 pt
    # taller: both are equally distant from the dimension line, so geometry is
    # genuinely ambiguous and must not be resolved to the nearest one. The
    # 0.4 pt offset keeps the strokes distinct rather than deduplicated.
    _rect(page, x0=x0 + 0.4, x1=x1 + 0.4, y=y, top=47.0, bottom=8.0)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_open_geometry(path: Path) -> Path:
    """5. Open geometry with hatch strokes: it must never become a footprint."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-05")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _hatch(page, x=x1, y=y)
    # Left, right and top only: no bottom stroke closes the shape.
    page.draw_line((x0, y - FOOTPRINT_TOP_OFFSET), (x1, y - FOOTPRINT_TOP_OFFSET), width=0.8)
    page.draw_line((x0, y - FOOTPRINT_TOP_OFFSET), (x0, y - FOOTPRINT_BOTTOM_OFFSET), width=0.8)
    page.draw_line((x1, y - FOOTPRINT_TOP_OFFSET), (x1, y - FOOTPRINT_BOTTOM_OFFSET), width=0.8)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_nested_footprints(path: Path) -> Path:
    """6. A column footprint nested inside a hatched, marked pad footprint."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-06")
    y = 300.0
    pad_x0 = 200.0
    pad_x1 = _dimension(page, x0=pad_x0, y=y, value=1500)
    _hatch(page, x=pad_x1, y=y)
    _rect(page, x0=pad_x0, x1=pad_x1, y=y)
    _mark(page, pad_x0 + 10.0, y - 20.0, "U2")
    col_x0 = pad_x0 + 30.0
    col_x1 = _dimension(page, x0=col_x0, y=y, value=400)
    page.draw_rect(fitz.Rect(col_x0, y - 26.0, col_x1, y - 16.0), color=(0, 0, 0), width=0.8)
    return _save(doc, path)


def scene_dashed_hatch_hidden(path: Path) -> Path:
    """7. Dashed footprint hidden behind hatch, with an authoritative mark."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-07")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1600)
    _hatch(page, x=x1, y=y)
    _rect(page, x0=x0, x1=x1, y=y, dashed=True)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_recovered_without_mark(path: Path) -> Path:
    """8. Footprint recovered behind hatch, but no eligible printed mark."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-08")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1700)
    _hatch(page, x=x1, y=y)
    _rect(page, x0=x0, x1=x1, y=y)
    # A material/plate note is not an element mark.
    page.insert_text((x0 + 10.0, y - 20.0), "PL.5", fontsize=9.0)
    return _save(doc, path)


def scene_mark_outside_recovered(path: Path) -> Path:
    """9. Footprint recovered behind hatch, but the only mark is outside it."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-09")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1800)
    _hatch(page, x=x1, y=y)
    _rect(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 100.0, "U1")
    return _save(doc, path)


def scene_different_property(path: Path) -> Path:
    """10. Recovered footprint must not borrow a neighbouring region's mark."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-10")
    y = 300.0
    pad_x0 = 200.0
    pad_x1 = _dimension(page, x0=pad_x0, y=y, value=1500)
    _hatch(page, x=pad_x1, y=y)
    _rect(page, x0=pad_x0, x1=pad_x1, y=y)
    _mark(page, pad_x0 + 10.0, y - 20.0, "U1")
    opening_x0 = 330.0
    opening_x1 = _dimension(page, x0=opening_x0, y=y, value=900)
    _hatch(page, x=opening_x1, y=y)
    _rect(page, x0=opening_x0, x1=opening_x1, y=y)
    return _save(doc, path)


def scene_rotated_hatch(path: Path) -> Path:
    """11. A /Rotate 90 sheet with the same hidden-footprint condition."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-11", rotation=90)
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _hatch(page, x=x1, y=y)
    _rect(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


def scene_dense_geometry(path: Path) -> Path:
    """12. Dense geometry: many long strokes cross both footprint edge rows."""

    doc = fitz.open()
    page = _sheet_with_scale(doc, "21031-TC-904-00000-1-12")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=2000)
    _hatch(page, x=x1, y=y)
    # Long grid strokes that cross (and overrun) the footprint top and bottom
    # rows, so every one of them remains geometrically relevant.
    for index in range(30):
        shift = 1.5 * index
        page.draw_line(
            (x1, y - FOOTPRINT_TOP_OFFSET - 6.0 - shift),
            (x1, y - FOOTPRINT_BOTTOM_OFFSET + 6.0 + shift),
            width=0.5,
        )
    _rect(page, x0=x0, x1=x1, y=y)
    _mark(page, x0 + 10.0, y - 20.0, "U1")
    return _save(doc, path)


BUILDERS = {
    "control_few_candidates": scene_control_few_candidates,
    "hatch_hidden_solid": scene_hatch_hidden_solid,
    "hatch_hidden_but_footprint_first": scene_hatch_hidden_but_footprint_first,
    "multiple_opposing_sides": scene_multiple_opposing_sides,
    "open_geometry": scene_open_geometry,
    "nested_footprints": scene_nested_footprints,
    "dashed_hatch_hidden": scene_dashed_hatch_hidden,
    "recovered_without_mark": scene_recovered_without_mark,
    "mark_outside_recovered": scene_mark_outside_recovered,
    "different_property": scene_different_property,
    "rotated_hatch": scene_rotated_hatch,
    "dense_geometry": scene_dense_geometry,
}


def _expect(
    *,
    subject: str | None,
    scope: str | None = None,
    property_name: str | None = None,
    property_status: str,
) -> dict:
    return {
        "subject": subject,
        "scope": scope,
        "property": property_name,
        "property_status": property_status,
    }


#: ``scene`` -> ground truth per printed millimetre value.
#:
#: ``subject`` is ``None`` when no authoritative printed mark is contained by the
#: measured footprint. ``property_status`` is the persisted geometric state:
#: ``geometric_extent_only`` (a footprint was reconstructed),
#: ``ambiguous_geometry`` (two equally plausible footprints) or ``none`` (no
#: closed footprint). A recovered footprint never implies a subject.
SCENES: dict[str, dict] = {
    "control_few_candidates": {
        "title": "closed footprint with fewer than 12 perpendicular candidates",
        "expect": {
            1200: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "The candidate window is irrelevant here; this control proves the "
            "ordinary association still works after the correction."
        ),
    },
    "hatch_hidden_solid": {
        "title": "solid footprint hidden behind 16 hatch strokes",
        "expect": {
            1300: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "The genuine side is the 17th-or-later stroke at the measured "
            "boundary. It must still close the footprint, and the mark inside "
            "that footprint then names one type."
        ),
    },
    "hatch_hidden_but_footprint_first": {
        "title": "the same hidden geometry in the opposite storage order",
        "expect": {
            1300: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "Storage order must not decide whether a real footprint exists; this "
            "scene differs from scene 2 only in PDF object order."
        ),
    },
    "multiple_opposing_sides": {
        "title": "two equally plausible closed footprints at the measured boundaries",
        "expect": {
            1400: _expect(subject=None, property_status="ambiguous_geometry")
        },
        "justification": (
            "Two closed side pairs share the boundaries and are equally distant "
            "from the dimension line. Choosing the nearest would fabricate a "
            "subject; geometry stays explicitly ambiguous."
        ),
    },
    "open_geometry": {
        "title": "open geometry with hatch strokes is not a closed footprint",
        "expect": {1500: _expect(subject=None, property_status="none")},
        "justification": (
            "Three sides and many candidate strokes still do not make a closed "
            "rectangle. Removing the candidate window must not invent one."
        ),
    },
    "nested_footprints": {
        "title": "column footprint nested inside a marked pad",
        "expect": {
            1500: _expect(
                subject="TYPELEVEL:U2",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            ),
            400: _expect(subject=None, property_status="geometric_extent_only"),
        },
        "justification": (
            "The pad's hidden side is recovered and its U2 mark names the pad. "
            "The inner 400 footprint is closed but has no mark, so it stays "
            "unassociated; recovered geometry is not identity."
        ),
    },
    "dashed_hatch_hidden": {
        "title": "dashed footprint hidden behind hatch",
        "expect": {
            1600: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "The same four-side validation applies to a dashed footprint; the "
            "hatch strokes must not displace it."
        ),
    },
    "recovered_without_mark": {
        "title": "footprint recovered behind hatch with no eligible mark",
        "expect": {
            1700: _expect(subject=None, property_status="geometric_extent_only")
        },
        "justification": (
            "A material note inside the footprint is not an element mark. "
            "Recovering geometry must not create a subject."
        ),
    },
    "mark_outside_recovered": {
        "title": "recovered footprint with the only mark outside it",
        "expect": {
            1800: _expect(subject=None, property_status="geometric_extent_only")
        },
        "justification": (
            "The mark is printed 100 pt outside the recovered footprint; "
            "proximity is not containment."
        ),
    },
    "different_property": {
        "title": "adjacent unmarked footprint must not borrow the pad's mark",
        "expect": {
            1500: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            ),
            900: _expect(subject=None, property_status="geometric_extent_only"),
        },
        "justification": (
            "Each dimension measures its own recovered footprint. The opening is "
            "a different closed region with no mark."
        ),
    },
    "rotated_hatch": {
        "title": "/Rotate 90 sheet with a hidden footprint",
        "expect": {
            1500: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "Rotation changes the displayed orientation only; stored CropBox "
            "geometry still contains the mark inside the closed footprint."
        ),
    },
    "dense_geometry": {
        "title": "many long candidate strokes crossing both edge rows",
        "expect": {
            2000: _expect(
                subject="TYPELEVEL:U1",
                scope="type_level_printed_mark",
                property_name="marked_element_extent",
                property_status="geometric_extent_only",
            )
        },
        "justification": (
            "Geometric relevance keeps the real side even when many strokes cover "
            "the edge rows; the search stays bounded and deterministic."
        ),
    },
}
