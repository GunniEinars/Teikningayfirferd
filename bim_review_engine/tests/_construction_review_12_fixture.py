"""CONSTRUCTION REVIEW-12 fixtures.

A page can print the same opening type twice at two different declared scales
(the real GATMÁL sheets do). That is one page, not two independent views. These
fixtures reproduce the shape through the production ``extract -> index`` path so
R-J4's independence rule can be tested against real PDF geometry.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._construction_review_11_fixture import (
    H,
    W,
    _draw_opening,
    _insert,
    _title,
    build_run,
    coverage,
    detect,
    findings,
    opening_schedule_pdf,
)

__all__ = [
    "H",
    "W",
    "build_run",
    "coverage",
    "detect",
    "findings",
    "hole_pdf_two_scales",
    "opening_schedule_pdf",
]


def hole_pdf_two_scales(
    path: Path,
    *,
    number: str = "A-11",
    title: str = "GATMAL NORDURHLID",
    project: str = "23022",
    first: tuple[float, float] = (1020.0, 2120.0),
    second: tuple[float, float] = (1020.0, 2120.0),
) -> None:
    """One GATMÁL page with the same H1 opening at 1:50 and at 1:100.

    ``first`` is the 1:50 reading and ``second`` is the 1:100 reading. Both are
    printed on one sheet with one printed drawing number; there is no second
    view identity, so the two readings are not independent corroboration.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 160.0, 100.0, title, 12.0)
    _insert(page, 160.0, 116.0, "1:50", 10.0)
    _insert(page, 160.0, 132.0, "1:100", 10.0)
    _draw_opening(
        page,
        x=180.0,
        y=220.0,
        width_mm=first[0],
        height_mm=first[1],
        mark="H1",
        scale=50,
        mark_above=False,
    )
    _draw_opening(
        page,
        x=180.0,
        y=620.0,
        width_mm=second[0],
        height_mm=second[1],
        mark="H1",
        scale=100,
        mark_above=False,
    )
    _title(page, number, drawing_type=title, scale="1:50, 1:100", project=project)
    doc.save(str(path))
    doc.close()
