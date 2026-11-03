"""CORE-Q8 cross-drawing detection qualification fixtures.

Every builder writes a **real PDF** that is consumed by the production
extraction → indexing → reference-resolution → view-detection → native
comparison path. No expected subject, view, comparison or finding is written to
the database; outcomes must be earned from printed text, native strokes and the
existing admission rules.

Most negative and positive view-scoped cases reuse the established CORE-Q5
builders unchanged. The builders added here cover the CORE-Q8 cases that CORE-Q5
did not express: a body-text-only drawing relationship, an incompatible local
scale, an incompatible dimension direction, two same-mark elements with
disagreeing values, and two adjacent elements with equal values but different
marks.

Ground truth lives in :data:`CASES` and is asserted by
``tests/test_core_q8_detection_qualification.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._core_q2_fixture import _dimension, _footprint, _mark, _save
from tests._core_q5_fixture import (
    SOURCE_DECOY_BOX,
    SOURCE_VIEW_BOX,
    _frame,
    _heading,
    _sheet,
    _view,
    build_raster_callout,
    build_revision_a,
    build_revision_b,
    build_source_sheet,
    build_target_sheet,
)
from tests._pdf_fixture import _insert


def _local_subject_view(page, *, heading: str, scale: str, value: int, mark: str = "U1") -> None:
    _frame(page, SOURCE_VIEW_BOX)
    _heading(page, SOURCE_VIEW_BOX[0] + 20.0, SOURCE_VIEW_BOX[1] + 30.0, heading, scale)
    x1 = _dimension(page, x0=300.0, y=560.0, value=value)
    _footprint(page, x0=300.0, x1=x1, y=560.0)
    _mark(page, 312.0, 540.0, mark)


def build_body_mention_source(path: Path) -> Path:
    """A sheet that refers to the target only in body text (not a callout)."""

    doc = fitz.open()
    page = _sheet(doc, number="C50.910", issue="A", project="77031")
    _view(page, SOURCE_VIEW_BOX, heading="1 SNIÐ", value=2000, mark="U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    _insert(page, 60.0, 120.0, "Sja teikningu C50.911", 9.0)
    return _save(doc, path)


def build_body_mention_target(path: Path) -> Path:
    doc = fitz.open()
    page = _sheet(doc, number="C50.911", issue="A", project="77031")
    _view(page, SOURCE_VIEW_BOX, heading="1 SNIÐ", value=2000, mark="U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_scale_mismatch_target(path: Path) -> Path:
    """The drawn span is 1:50 but the sheet and view declare 1:100."""

    doc = fitz.open()
    page = _sheet(doc, number="C50.911", issue="A", project="77031")
    _local_subject_view(page, heading="1 SNIÐ", scale="1:100", value=2000)
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_direction_mismatch_target(path: Path) -> Path:
    """The same mark/property exists, but the dimension is vertical only."""

    doc = fitz.open()
    page = _sheet(doc, number="C50.911", issue="A", project="77031")
    _frame(page, SOURCE_VIEW_BOX)
    _heading(page, SOURCE_VIEW_BOX[0] + 20.0, SOURCE_VIEW_BOX[1] + 30.0, "1 SNIÐ")
    y0, y1 = 300.0, 300.0 + 2000.0 / 2.0
    page.draw_line((300.0, y0), (300.0, y1), width=0.5)
    for boundary in (y0, y1):
        page.draw_line((293.0, boundary), (307.0, boundary), width=0.5)
    _insert(page, 280.0, (y0 + y1) / 2.0, "2000", 10.0)
    page.draw_rect(fitz.Rect(300.0, y0, 345.0, y1), color=(0, 0, 0), width=0.8)
    _mark(page, 312.0, 540.0, "U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_same_mark_two_values(path: Path) -> Path:
    """One sheet prints U1 twice with different measured widths."""

    doc = fitz.open()
    page = _sheet(doc, number="C50.910", issue="A", project="77031")
    _frame(page, SOURCE_VIEW_BOX)
    _heading(page, SOURCE_VIEW_BOX[0] + 20.0, SOURCE_VIEW_BOX[1] + 30.0, "1 SNIÐ")
    x1 = _dimension(page, x0=200.0, y=500.0, value=2000)
    _footprint(page, x0=200.0, x1=x1, y=500.0)
    _mark(page, 212.0, 480.0, "U1")
    x2 = _dimension(page, x0=420.0, y=560.0, value=2100)
    _footprint(page, x0=420.0, x1=x2, y=560.0)
    _mark(page, 432.0, 540.0, "U1")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


def build_adjacent_equal_target(path: Path) -> Path:
    """Two adjacent members with different marks and equal measured values."""

    doc = fitz.open()
    page = _sheet(doc, number="C50.901", issue="A", project="77031")
    _frame(page, SOURCE_VIEW_BOX)
    _heading(page, SOURCE_VIEW_BOX[0] + 20.0, SOURCE_VIEW_BOX[1] + 30.0, "1 SNIÐ")
    x1 = _dimension(page, x0=200.0, y=560.0, value=2000)
    _footprint(page, x0=200.0, x1=x1, y=560.0)
    _mark(page, 212.0, 540.0, "U1")
    x2 = _dimension(page, x0=360.0, y=560.0, value=2000)
    _footprint(page, x0=360.0, x1=x2, y=560.0)
    _mark(page, 372.0, 540.0, "U2")
    _view(page, SOURCE_DECOY_BOX, heading="2 SNIÐ")
    return _save(doc, path)


#: ``case`` -> builders and independent ground truth.
#:
#: ``admission`` is the required comparison outcome; ``state`` is the persisted
#: comparison state when a record exists. ``refusal`` names the safe outcome when
#: no comparison may be admitted.
CASES: dict[str, dict] = {
    "plan_section_equal": {
        "requirement": "1. same element/property equal across plan and section views",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, value=2000, mark="U1"),
        },
        "admission": True,
        "state": "comparable_equal",
        "subject": "TYPELEVEL:U1",
        "property": "marked_element_extent",
        "view_scoped": True,
        "finding": False,
    },
    "plan_section_different": {
        "requirement": "2. same element/property, different value across plan and section",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, value=2100, mark="U1"),
        },
        "admission": True,
        "state": "comparable_different",
        "subject": "TYPELEVEL:U1",
        "property": "marked_element_extent",
        "view_scoped": True,
        "finding": True,
    },
    "no_subject_continuity": {
        "requirement": "5. valid view reference but no shared subject",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, value=2100, mark="U3"),
        },
        "admission": False,
        "refusal": "different printed mark is not a shared subject",
        "finding": False,
    },
    "same_mark_two_values": {
        "requirement": "6. two physically different elements with the same type mark",
        "pdfs": {
            "source.pdf": build_same_mark_two_values,
            "target.pdf": lambda p: build_target_sheet(p, value=2000, mark="U1"),
        },
        "admission": False,
        "refusal": "same-mark disagreement on one sheet is ambiguous",
        "finding": False,
    },
    "different_properties": {
        "requirement": "7. matching values but different engineering properties",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, value=2000, mark="HEB160"),
        },
        "admission": False,
        "refusal": "marked element extent vs member transverse extent",
        "finding": False,
    },
    "ambiguous_reference": {
        "requirement": "8. ambiguous section/detail reference",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target.pdf": lambda p: build_target_sheet(p, value=2100, heading_a="1 SNIÐ", heading_b="1 SNIÐ"),
        },
        "admission": False,
        "refusal": "two target views carry the callout label",
        "finding": False,
    },
    "adjacent_equal_values": {
        "requirement": "9. similar elements in adjacent plan regions",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": build_adjacent_equal_target,
        },
        "admission": True,
        "state": "comparable_equal",
        "subject": "TYPELEVEL:U1",
        "forbidden_subject": "TYPELEVEL:U2",
        "finding": False,
    },
    "missing_target_subject": {
        "requirement": "10. real view relationship with missing target subject evidence",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, mark="U1"),
            "target.pdf": lambda p: build_target_sheet(p, include_subject=False),
        },
        "admission": False,
        "refusal": "target view has no admitted subject",
        "finding": False,
    },
    "revision_relationship": {
        "requirement": "11. revision change for a verified subject",
        "pdfs": {
            "rev-a.pdf": build_revision_a,
            "rev-b.pdf": build_revision_b,
        },
        "admission": False,
        "refusal": "same printed base with distinct issues is owned by CORE 3B",
        "finding": False,
    },
    "body_text_context": {
        "requirement": "12. body-text relationship establishes only page/type-level context",
        "pdfs": {
            "source.pdf": build_body_mention_source,
            "target.pdf": build_body_mention_target,
        },
        "admission": True,
        "state": "comparable_equal",
        "subject": "TYPELEVEL:U1",
        "view_scoped": False,
        "finding": False,
    },
    "ocr_only_reference": {
        "requirement": "13. OCR-only source lacking native geometric authority",
        "pdfs": {
            "source.pdf": lambda p: build_raster_callout(p),
            "target.pdf": lambda p: build_target_sheet(p, value=2100),
        },
        "admission": False,
        "refusal": "no native printed reference",
        "finding": False,
    },
    "incompatible_scale": {
        "requirement": "14a. incompatible scale declaration",
        "pdfs": {
            "source.pdf": build_body_mention_source,
            "target.pdf": build_scale_mismatch_target,
        },
        "admission": False,
        "refusal": "drawn span does not agree with the declared scale",
        "finding": False,
    },
    "incompatible_direction": {
        "requirement": "14b. incompatible dimension direction",
        "pdfs": {
            "source.pdf": build_body_mention_source,
            "target.pdf": build_direction_mismatch_target,
        },
        "admission": False,
        "refusal": "horizontal and vertical extents are different properties",
        "finding": False,
    },
    "conflicting_identity": {
        "requirement": "15a. conflicting drawing identity (repeated target number)",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000),
            "target-a.pdf": lambda p: build_target_sheet(p, number="C50.901", value=2000),
            "target-b.pdf": lambda p: build_target_sheet(p, number="C50.901", value=2400),
        },
        "admission": False,
        "refusal": "target drawing number is not unique",
        "finding": False,
    },
    "missing_identity": {
        "requirement": "15b. missing target drawing identity",
        "pdfs": {
            "source.pdf": lambda p: build_source_sheet(p, value=2000, target_number="C50.998"),
        },
        "admission": False,
        "refusal": "referenced drawing is absent",
        "finding": False,
    },
}
