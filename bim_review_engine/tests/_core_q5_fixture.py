"""CORE-Q5 cross-drawing view-reference ground-truth drawings.

Each builder writes a **real PDF** consumed by the production extraction,
indexing, reference-resolution and comparison path. Nothing here writes an
expected subject, view relationship, comparison or finding into the database:
every outcome must be earned from printed text, native strokes and the existing
admission rules.

The sheets follow the same drafting conventions as the CORE-Q1..Q4 fixtures:

* a standalone ``1:50`` body scale, a construction ``mm`` note and a printed
  title block (drawing number, project, issue);
* each view is a closed frame carrying its own printed heading (``1 SNIÐ`` /
  ``2 SNIÐ``) and a local ``1:50`` scale declaration;
* a printed type mark inside a closed footprint whose extent is measured by a
  dimension line with real extension lines;
* a printed callout (a larger marker glyph above a standalone target drawing
  number) placed inside the source view that establishes where to look.

Ground truth lives in :data:`SCENES` and is asserted by
``tests/test_core_q5_cross_drawing_binding.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._core_q1_fixture import H, UNIT_NOTE, W
from tests._core_q2_fixture import _dimension, _footprint, _mark, _save
from tests._pdf_fixture import _insert, callout

BODY_SCALE = "1:50"

#: View frames on one sheet. Two frames keep the page out of the single
#: page-scope declaration branch and give the callout an unambiguous owner.
SOURCE_VIEW_BOX = (100.0, 240.0, 620.0, 640.0)
SOURCE_DECOY_BOX = (650.0, 240.0, 1160.0, 560.0)
TARGET_VIEW_BOX = (100.0, 240.0, 620.0, 640.0)
TARGET_DECOY_BOX = (650.0, 240.0, 1160.0, 560.0)

DIM_Y = 560.0
DIM_X0 = 200.0
CALLOUT_X = 440.0
CALLOUT_Y = 400.0


def _frame(page, box) -> None:
    x0, y0, x1, y1 = box
    kwargs = {"color": (0, 0, 0), "width": 0.8}
    page.draw_line((x0, y0), (x1, y0), **kwargs)
    page.draw_line((x1, y0), (x1, y1), **kwargs)
    page.draw_line((x1, y1), (x0, y1), **kwargs)
    page.draw_line((x0, y1), (x0, y0), **kwargs)


def _heading(page, x: float, y: float, heading: str, scale: str = BODY_SCALE) -> None:
    _insert(page, x, y, heading, 11.0)
    _insert(page, x, y + 18.0, scale, 9.0)


def _title_block(page, *, number: str, issue: str, project: str) -> None:
    tx, ty = 900.0, 620.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknumer:", 8.0)
    _insert(page, tx, ty + 48.0, project, 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Utgafa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, issue, 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, BODY_SCALE, 12.0)


def _sheet(doc, *, number: str, issue: str, project: str, rotation: int = 0):
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 200.0, UNIT_NOTE, 9.0)
    _insert(page, 60.0, 160.0, BODY_SCALE, 10.0)
    _title_block(page, number=number, issue=issue, project=project)
    if rotation:
        page.set_rotation(rotation)
    return page


def _view(
    page,
    box,
    *,
    heading: str,
    value: int | None = None,
    mark: str | None = None,
    x0: float = DIM_X0,
    y: float = DIM_Y,
) -> None:
    """One closed view frame with heading, local scale and optional subject."""

    _frame(page, box)
    _heading(page, box[0] + 20.0, box[1] + 30.0, heading)
    if value is None:
        return
    x1 = _dimension(page, x0=x0, y=y, value=value)
    _footprint(page, x0=x0, x1=x1, y=y)
    if mark:
        _mark(page, x0 + 12.0, y - 20.0, mark)


def build_source_sheet(
    path: Path,
    *,
    number: str = "C50.900",
    issue: str = "A",
    project: str = "77031",
    target_number: str = "C50.901",
    target_label: str = "1",
    value: int = 2000,
    mark: str = "U1",
    include_callout: bool = True,
    include_subject: bool = True,
    callout_glyph: str | None = None,
    rotation: int = 0,
) -> Path:
    """A source sheet whose callout sits inside the ``1 SNIÐ`` view."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number=number, issue=issue, project=project, rotation=rotation)
    _view(
        page,
        SOURCE_VIEW_BOX,
        heading="1 SNIÐ",
        value=value if include_subject else None,
        mark=mark,
    )
    # A second view keeps the sheet out of the page-scope declaration branch.
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    if include_callout:
        callout(
            page,
            target=target_number,
            marker_label=target_label,
            x=CALLOUT_X,
            y=CALLOUT_Y,
            glyph=callout_glyph,
        )
    return _save(doc, path)


def build_target_sheet(
    path: Path,
    *,
    number: str = "C50.901",
    issue: str = "A",
    project: str = "77031",
    value: int = 2100,
    mark: str = "U1",
    heading_a: str = "1 SNIÐ",
    heading_b: str = "2 SNIÐ",
    include_subject: bool = True,
    rotate_view: int = 0,
) -> Path:
    """A target sheet with an addressable ``1 SNIÐ`` view."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number=number, issue=issue, project=project)
    _view(
        page,
        TARGET_VIEW_BOX,
        heading=heading_a,
        value=value if include_subject else None,
        mark=mark,
    )
    _view(page, TARGET_DECOY_BOX, heading=heading_b)
    if rotate_view:
        page.set_rotation(rotate_view)
    return _save(doc, path)


def build_target_two_subjects(
    path: Path,
    *,
    number: str = "C50.901",
    issue: str = "A",
    project: str = "77031",
    value_u1: int = 2100,
    value_u2: int = 3000,
    heading: str = "1 SNIÐ",
) -> Path:
    """One target view contains two similar members with different marks."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number=number, issue=issue, project=project)
    _frame(page, TARGET_VIEW_BOX)
    _heading(page, TARGET_VIEW_BOX[0] + 20.0, TARGET_VIEW_BOX[1] + 30.0, heading)
    x1 = _dimension(page, x0=200.0, y=DIM_Y, value=value_u1)
    _footprint(page, x0=200.0, x1=x1, y=DIM_Y)
    _mark(page, 212.0, DIM_Y - 20.0, "U1")
    x3 = _dimension(page, x0=340.0, y=DIM_Y, value=value_u2)
    _footprint(page, x0=340.0, x1=x3, y=DIM_Y)
    _mark(page, 352.0, DIM_Y - 20.0, "U2")
    _view(page, TARGET_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_target_mark_outside_view(
    path: Path,
    *,
    number: str = "C50.901",
    issue: str = "A",
    project: str = "77031",
    value: int = 2100,
) -> Path:
    """The U1 reading lies outside the referenced ``1 SNIÐ`` view.

    The referenced view carries a different subject (U2); U1 exists only in a
    separate view. A page-level binding must not borrow it.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number=number, issue=issue, project=project)
    _view(page, TARGET_VIEW_BOX, heading="1 SNIÐ", value=value, mark="U2")
    _view(
        page,
        TARGET_DECOY_BOX,
        heading="2 SNIÐ",
        value=value + 100,
        mark="U1",
        x0=750.0,
    )
    return _save(doc, path)


def build_unrelated_sheet(
    path: Path,
    *,
    number: str = "C50.902",
    issue: str = "A",
    project: str = "77031",
    value: int = 2000,
    mark: str = "U3",
) -> Path:
    """A target sheet with no matching subject for the source callout."""

    return build_target_sheet(
        path,
        number=number,
        issue=issue,
        project=project,
        value=value,
        mark=mark,
        include_subject=True,
    )


def build_duplicate_target_a(path: Path) -> Path:
    """First sheet carrying the duplicated target drawing number."""

    return build_target_sheet(path, number="C50.901", issue="A", value=2000, mark="U1")


def build_duplicate_target_b(path: Path) -> Path:
    """Second sheet carrying the same target drawing number (ambiguous)."""

    return build_target_sheet(
        path, number="C50.901", issue="A", value=2400, mark="U1"
    )


def build_raster_callout(
    path: Path,
    *,
    number: str = "C50.900",
    issue: str = "A",
    project: str = "77031",
    value: int = 2000,
    mark: str = "U1",
) -> Path:
    """A source sheet whose callout label exists only as raster pixels."""

    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (220, 60), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=28)
    draw.text((8, 6), "C50.901 1", fill="black", font=font)
    png = path.with_suffix(".callout.png")
    png.parent.mkdir(parents=True, exist_ok=True)
    image.save(png)

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number=number, issue=issue, project=project)
    _view(page, SOURCE_VIEW_BOX, heading="1 SNIÐ", value=value, mark=mark)
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    page.insert_image(
        fitz.Rect(CALLOUT_X, CALLOUT_Y - 24.0, CALLOUT_X + 120.0, CALLOUT_Y + 10.0),
        filename=str(png),
    )
    return _save(doc, path)


def build_revision_a(path: Path) -> Path:
    """Revision A of one base drawing (same printed identifier)."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number="C50.900", issue="A", project="77031")
    _view(page, SOURCE_VIEW_BOX, heading="1 SNIÐ", value=2000, mark="U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_revision_b(path: Path) -> Path:
    """Revision B of the same base drawing, with a changed value."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = _sheet(doc, number="C50.900", issue="B", project="77031")
    _view(page, SOURCE_VIEW_BOX, heading="1 SNIÐ", value=2100, mark="U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


#: ``scene`` -> builders and ground truth.
#:
#: ``expected`` is the engineering outcome the production pipeline must earn.
#: ``before`` records the known pre-correction behaviour for the before/after
#: table; it is *documentation*, not an assertion that the defect is preserved.
SCENES: dict[str, dict] = {
    "same_subject_equal": {
        "title": "callout resolves to a view with the same marked subject; equal value",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(p, value=2000),
        },
        "expected": {
            "view_link": "admitted",
            "relationship": "cross_drawing_view_reference",
            "admission": True,
            "outcome": "equal",
            "finding": False,
            "subject": "TYPELEVEL:U1",
        },
        "justification": (
            "The printed callout resolves to one target view, the same explicit "
            "U1 mark is independently admitted in both referenced views, and the "
            "measured values agree."
        ),
    },
    "same_subject_different": {
        "title": "same evidence relationship, different measured value",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(p, value=2100),
        },
        "expected": {
            "view_link": "admitted",
            "relationship": "cross_drawing_view_reference",
            "admission": True,
            "outcome": "different",
            "finding": True,
            "subject": "TYPELEVEL:U1",
        },
        "justification": (
            "Exactly the same subject identity evidence as the equality case; "
            "only the numeric value differs. Identity is independent of value."
        ),
    },
    "two_subjects_in_target_view": {
        "title": "target view contains two similar members with different marks",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_two_subjects(p),
        },
        "expected": {
            "view_link": "admitted",
            "relationship": "cross_drawing_view_reference",
            "admission": True,
            "outcome": "different",
            "finding": True,
            "subject": "TYPELEVEL:U1",
            "forbidden_subject": "TYPELEVEL:U2",
        },
        "justification": (
            "Only U1 has a counterpart in the source view. U2 must never be "
            "selected merely because it shares the target view."
        ),
    },
    "shared_reference_no_shared_subject": {
        "title": "resolved drawing reference without a shared subject",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_unrelated_sheet(p, mark="U3"),
        },
        "expected": {
            "view_link": "admitted",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "A view relationship is not a shared engineering subject. Different "
            "printed marks must not be compared."
        ),
    },
    "ambiguous_target_view": {
        "title": "the callout label matches two target view headings",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(
                p, value=2100, heading_a="1 SNIÐ", heading_b="1 SNIÐ"
            ),
        },
        "expected": {
            "view_link": "ambiguous",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "The printed callout cannot say which view it means. The page-level "
            "fallback must not admit the comparison the reference leaves ambiguous."
        ),
    },
    "missing_target_drawing": {
        "title": "the referenced drawing is absent from the input set",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(
                p, value=2000, target_number="C50.998"
            ),
        },
        "expected": {
            "view_link": "unresolved",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "An absent target leaves a traceable unresolved reference and no "
            "comparison; no target page is invented."
        ),
    },
    "incompatible_properties": {
        "title": "the two readings describe incompatible properties",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(p, value=2100, mark="HEB160"),
        },
        "expected": {
            "view_link": "admitted",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "A marked-element extent and a member-profile transverse extent are "
            "different engineering properties; the comparator must not pair them."
        ),
    },
    "revision_relationship": {
        "title": "two identified revisions of one base drawing",
        "pdfs": {
            "rev-a.pdf": build_revision_a,
            "rev-b.pdf": build_revision_b,
        },
        "expected": {
            "view_link": "not_applicable",
            "relationship": "none",
            "admission": False,
            "outcome": "none",
            "finding": False,
            "subject": "TYPELEVEL:U1",
        },
        "justification": (
            "The same printed drawing number with distinct explicit issues is a "
            "revision relationship, never an independent cross-drawing view "
            "relationship. CORE-Q5 must not create a cross-drawing binding here; "
            "the established CORE 3B cross-revision proof remains the only owner "
            "of revision semantics (covered by its own suite, not by this "
            "general-annotation fixture)."
        ),
    },
    "similar_values_different_subjects": {
        "title": "unrelated members with equal dimensions",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, value=2000, mark="U9"),
        },
        "expected": {
            "view_link": "admitted",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "Equal numeric values are not identity. Different printed marks stay "
            "different subjects."
        ),
    },
    "ocr_only_reference": {
        "title": "callout label exists only as raster pixels",
        "pdfs": {
            "source.pdf": lambda p: build_raster_callout(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(p, value=2100),
        },
        "expected": {
            "view_link": "unresolved",
            "admission": False,
            "outcome": "none",
            "finding": False,
            "native_reference_count": 0,
        },
        "justification": (
            "Without a native printed reference the target cannot be resolved; "
            "pixels are not authoritative reference evidence in this path."
        ),
    },
    "repeated_target_identifier": {
        "title": "the same target drawing number exists on two sheets",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target-a.pdf": build_duplicate_target_a,
            "target-b.pdf": build_duplicate_target_b,
        },
        "expected": {
            "view_link": "ambiguous",
            "admission": False,
            "outcome": "none",
            "finding": False,
        },
        "justification": (
            "Two pages carry the same printed number. Exact target resolution is "
            "impossible, so no page or subject is selected arbitrarily."
        ),
    },
    "conflicting_view_subject": {
        "title": "the referenced target view carries a different subject",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_mark_outside_view(p, value=2100),
        },
        "expected": {
            "view_link": "admitted",
            "admission": False,
            "outcome": "none",
            "finding": False,
            "forbidden_subject": "TYPELEVEL:U2",
        },
        "justification": (
            "The callout points at the view that carries U2. A U1 reading "
            "elsewhere on the sheet must not be borrowed to force a comparison."
        ),
    },
}

BUILDERS = {name: scene["pdfs"] for name, scene in SCENES.items()}
