"""CORE-Q3 ground-truth synthetic view-label versus element-mark drawings.

Each builder writes a **real PDF** consumed by the production extraction and
indexing path. No expected identity, role or association is written to the
database: every outcome must be earned from native printed text, vector
geometry and the production classification rules.

The sheets follow the same drafting conventions as ``tests/_core_q1_fixture``
and ``tests/_core_q2_fixture``: a standalone ``1:50`` page scale label, a
construction ``mm`` note, a printed title block, a closed footprint with a
dimension line outside it and real extension lines at the measured boundaries.

Ground truth per scene is in :data:`SCENES` and is asserted by
``tests/test_core_q3_view_label_classification.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._core_q1_fixture import MM_PER_PT, SCALE_TEXT, W, H
from tests._pdf_save import save_deterministic
from tests._pdf_fixture import _insert

UNIT_NOTE = "Allar viddir i mm nema annad se tekid fram."


def _insert_rotated(page, x: float, baseline: float, text: str, size: float, rotate: int) -> None:
    page.insert_text(
        (float(x), float(baseline)),
        str(text),
        fontsize=float(size),
        rotate=int(rotate),
    )


def _title_block(page, number: str) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknumer:", 8.0)
    _insert(page, tx, ty + 48.0, "77031", 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Utgafa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, "A", 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, SCALE_TEXT, 12.0)


def _sheet(doc, *, number: str, rotation: int = 0):
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 200.0, UNIT_NOTE, 9.0)
    _insert(page, 60.0, 160.0, SCALE_TEXT, 10.0)
    _title_block(page, number)
    if rotation:
        page.set_rotation(rotation)
    return page


def _dimension(page, *, x0: float, y: float, value: int) -> float:
    """A horizontal dimension line with real extension lines at its boundaries."""
    length = float(value) / MM_PER_PT
    x1 = x0 + length
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 14.0, y - 4.0, str(value), 10.0)
    return x1


def _footprint(page, *, x0: float, x1: float, y: float):
    page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)


def _inline_heading(page, x: float, baseline: float, *, word: str = "ASYND") -> None:
    # One native span: the view-kind word and its local scale declaration.
    _insert(page, x, baseline, f"{word} {SCALE_TEXT}", 10.0)


def _save(doc, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    save_deterministic(doc, path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------


def scene_view_heading_inside(path: Path) -> Path:
    """1. V1 is structurally part of an 'ASYND 1:50' heading inside a footprint."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-01")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V1", 10.0)
    _inline_heading(page, x0 + 42.0, y - 20.0)
    return _save(doc, path)


def scene_element_mark(path: Path) -> Path:
    """2. V2 is a legitimate element mark with no view heading on the sheet."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-02")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V2", 10.0)
    return _save(doc, path)


def scene_unrelated_heading(path: Path) -> Path:
    """3. V3 is near a heading but not structurally part of it."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-03")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V3", 10.0)
    # About 46 pt to the right: visibly nearby, but not the same title cluster.
    _inline_heading(page, x0 + 78.0, y - 20.0)
    return _save(doc, path)


def scene_element_and_heading_same_page(path: Path) -> Path:
    """4. A view label and a real V-family element mark on the same page."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-04")
    # A heading-only label in its own corner: it names a view, not an element.
    _insert(page, 760.0, 200.0, "V1", 10.0)
    _inline_heading(page, 790.0, 200.0)
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V2", 10.0)
    return _save(doc, path)


def scene_same_text_two_roles(path: Path) -> Path:
    """5. Two occurrences of the literal 'V1' with different evidenced roles."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-05")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V1", 10.0)
    _inline_heading(page, x0 + 42.0, y - 20.0)

    # A second, independent pad on the same sheet whose V1 is a plain type
    # mark: it is not attached to any printed view heading.
    x2, y2 = 700.0, 520.0
    x3 = _dimension(page, x0=x2, y=y2, value=1800)
    _footprint(page, x0=x2, x1=x3, y=y2)
    _insert(page, x2 + 12.0, y2 - 20.0, "V1", 10.0)
    return _save(doc, path)


def scene_rotated_heading(path: Path) -> Path:
    """6. A vertically printed view heading (rotated native text)."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-06")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    # Both the identifier and its heading word run upward in the same printed
    # column; the enclosing footprint and dimension remain horizontal.
    _insert_rotated(page, x0 + 12.0, y - 14.0, "V1", 10.0, 90)
    _insert_rotated(page, x0 + 12.0, y - 44.0, "ASYND", 10.0, 90)
    # The scale follows the heading word in the same vertical printed line.
    _insert_rotated(page, x0 + 12.0, y - 74.0, SCALE_TEXT, 9.5, 90)
    return _save(doc, path)


def scene_split_heading(path: Path) -> Path:
    """7. The heading word and scale are separate native spans."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-07")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V1", 10.0)
    _insert(page, x0 + 42.0, y - 20.0, "ASYND", 10.0)
    # A slightly different font size keeps the scale a separate span in the PDF.
    _insert(page, x0 + 82.0, y - 20.0, SCALE_TEXT, 9.5)
    return _save(doc, path)


def scene_competing_view_and_element(path: Path) -> Path:
    """8. A view label and a valid element mark inside one footprint."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-08")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V1", 10.0)
    _inline_heading(page, x0 + 42.0, y - 20.0)
    # The real element mark is inside the same near-edge band.
    _insert(page, x0 + 12.0, y - 24.0, "U1", 10.0)
    return _save(doc, path)


def scene_insufficient_heading(path: Path) -> Path:
    """9. A V identifier is attached to a view word with no local scale."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-09")
    x0, y = 200.0, 300.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "V1", 10.0)
    # The word is present, but this title cluster declares no local scale.
    _insert(page, x0 + 42.0, y - 20.0, "ASYND", 10.0)
    return _save(doc, path)


def scene_non_v_marks(path: Path) -> Path:
    """10. Existing non-V element marks still associate normally."""

    doc = fitz.open()
    page = _sheet(doc, number="21031-TC-902-30000-3-10")
    y = 300.0
    x0 = 200.0
    x1 = _dimension(page, x0=x0, y=y, value=1500)
    _footprint(page, x0=x0, x1=x1, y=y)
    _insert(page, x0 + 12.0, y - 20.0, "U1", 10.0)
    x2 = 400.0
    x3 = _dimension(page, x0=x2, y=y, value=1800)
    _footprint(page, x0=x2, x1=x3, y=y)
    _insert(page, x2 + 12.0, y - 20.0, "K2", 10.0)
    return _save(doc, path)


BUILDERS = {
    "view_heading_inside": scene_view_heading_inside,
    "element_mark": scene_element_mark,
    "unrelated_heading": scene_unrelated_heading,
    "element_and_heading_same_page": scene_element_and_heading_same_page,
    "same_text_two_roles": scene_same_text_two_roles,
    "rotated_heading": scene_rotated_heading,
    "split_heading": scene_split_heading,
    "competing_view_and_element": scene_competing_view_and_element,
    "insufficient_heading": scene_insufficient_heading,
    "non_v_marks": scene_non_v_marks,
}

#: ``scene`` -> ordered ground truth for the printed values in that scene.
#: ``subject`` is the expected subject identifier; ``refusal`` is the expected
#: ``mark_refusal.kind`` when the correct outcome is an explicit refusal.
SCENES: dict[str, dict] = {
    "view_heading_inside": {
        "title": "V1 is part of a rendered view heading inside a footprint",
        "expect": {
            1500: {
                "subject": None,
                "refusal": "printed_view_label",
                "role": "view_heading",
                "basis": "same_line",
                "scale_evidence": "inline",
            }
        },
        "justification": (
            "V1 is printed immediately beside the view-kind word ÁSYND and its "
            "local 1:50 declaration. The cluster names a view, not an element."
        ),
    },
    "element_mark": {
        "title": "V2 is a plain element mark with no view heading",
        "expect": {
            1500: {
                "subject": "TYPELEVEL:V2",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            }
        },
        "justification": (
            "The V family is not rejected by spelling. With no printed heading "
            "cluster, V2 keeps the existing advisory element-mark rule."
        ),
    },
    "unrelated_heading": {
        "title": "V3 is near a heading but not part of it",
        "expect": {
            1500: {
                "subject": "TYPELEVEL:V3",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            }
        },
        "justification": (
            "The heading is ~46 pt to the right and is not the same printed "
            "title cluster; mere proximity never changes the mark's role."
        ),
    },
    "element_and_heading_same_page": {
        "title": "A view label and a real V-family element mark on one sheet",
        "expect": {
            1500: {
                "subject": "TYPELEVEL:V2",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            }
        },
        "justification": (
            "V1 belongs to a heading elsewhere on the sheet; V2 is a plain "
            "element mark in the measured footprint. Roles are per occurrence."
        ),
    },
    "same_text_two_roles": {
        "title": "Two 'V1' occurrences with different evidenced roles",
        "expect": {
            1500: {
                "subject": None,
                "refusal": "printed_view_label",
                "role": "view_heading",
                "basis": "same_line",
                "scale_evidence": "inline",
            },
            1800: {
                "subject": "TYPELEVEL:V1",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            },
        },
        "justification": (
            "The first V1 is attached to a heading and is refused; the second "
            "V1 is a plain type mark and remains an advisory subject. The "
            "classifier is per printed occurrence, not a page-wide text ban."
        ),
    },
    "rotated_heading": {
        "title": "A vertically printed view heading",
        "expect": {
            1500: {
                "subject": None,
                "refusal": "printed_view_label",
                "role": "view_heading",
                "basis": ("same_line", "stacked"),
                "scale_evidence": "adjacent",
            }
        },
        "justification": (
            "Rotation changes the printed direction, not the role; the "
            "identifier and heading word share one vertical title column."
        ),
    },
    "split_heading": {
        "title": "Heading word and scale are separate PDF fragments",
        "expect": {
            1500: {
                "subject": None,
                "refusal": "printed_view_label",
                "role": "view_heading",
                "basis": "same_line",
                "scale_evidence": "adjacent",
            }
        },
        "justification": (
            "The local scale is a separate native span on the same title line; "
            "fragmentation must not hide the heading role."
        ),
    },
    "competing_view_and_element": {
        "title": "One view label and one valid element mark in one footprint",
        "expect": {
            1500: {
                "subject": "TYPELEVEL:U1",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
                "excluded_marks": ["V1"],
            }
        },
        "justification": (
            "The view label is not an element candidate, so it neither names a "
            "subject nor turns a real U1 association into an ambiguity."
        ),
    },
    "insufficient_heading": {
        "title": "A view-kind word with no local scale declaration",
        "expect": {
            1500: {
                "subject": None,
                "refusal": "printed_view_label",
                "role": "possible_view_heading",
                "basis": "same_line",
                "scale_evidence": None,
            }
        },
        "justification": (
            "The role is unresolved, so the conservative outcome is an explicit "
            "refusal, never an element identity."
        ),
    },
    "non_v_marks": {
        "title": "Existing non-V element marks are unaffected",
        "expect": {
            1500: {
                "subject": "TYPELEVEL:U1",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            },
            1800: {
                "subject": "TYPELEVEL:K2",
                "scope": "type_level_printed_mark",
                "property": "marked_element_extent",
            },
        },
        "justification": (
            "The correction is limited to the evidenced V-view-label role; the "
            "existing U/K element-mark path is unchanged."
        ),
    },
}
