"""Synthetic two-view sheet for CORE 3A cross-view chain comparison tests.

Not production code. One page carries two independent, closed view frames, each
with a printed heading and scale declaration and one explicit S-mark column
chain. The page title block is the ordinary drawing identity evidence.
"""

from __future__ import annotations

from pathlib import Path

import fitz

WIDTH = 1190.0
HEIGHT = 842.0
MM_PER_PT = 25.4 / 72.0 * 50.0


def _insert(page, x, y, text, size=9.0, rotate=0):
    page.insert_text((x, y), text, fontsize=size, rotate=rotate, fontname="helv")


def _frame(page, box):
    x0, y0, x1, y1 = box
    for a, b in (
        ((x0, y0), (x1, y0)),
        ((x1, y0), (x1, y1)),
        ((x1, y1), (x0, y1)),
        ((x0, y1), (x0, y0)),
    ):
        page.draw_line(a, b, width=0.9, color=(0, 0, 0))


def _chain(
    page,
    *,
    x1,
    y1,
    size,
    mark,
    heading,
    heading_at,
    tag_dx=-40.0,
    draw_heading=True,
):
    """One S-mark chain with dual-axis printed dimensions at 1:50."""
    half = float(size) / 2.0 / MM_PER_PT
    x2 = x1 + 2.0 * half
    y2 = y1 + 2.0 * half
    # Printed heading and the view's own scale declaration.
    if draw_heading:
        _insert(page, heading_at[0], heading_at[1], heading, 11.0)
        _insert(page, heading_at[0], heading_at[1] + 18.0, "1:50", 9.0)
    # Element mark and separate leader to the closed footprint.
    tag_x = x1 + tag_dx
    tag_y = y1 + 40.0
    _insert(page, tag_x, tag_y, mark, 7.6)
    page.draw_line(
        (tag_x + 20.0, tag_y),
        (x1, y1),
        width=0.99,
        dashes="[5.669 5.669] 0",
        color=(0, 0, 0),
    )
    for a, b in (
        ((x1, y1), (x2, y1)),
        ((x2, y1), (x2, y2)),
        ((x2, y2), (x1, y2)),
        ((x1, y2), (x1, y1)),
    ):
        page.draw_line(a, b, width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0))

    outer = 750.0

    def dimension_values(axis: str, fixed: float) -> None:
        boundaries = [
            (x1 if axis == "x" else y1) - outer / MM_PER_PT,
            x1 if axis == "x" else y1,
            x2 if axis == "x" else y2,
            (x2 if axis == "x" else y2) + outer / MM_PER_PT,
        ]
        values = (str(int(outer)), str(int(size)), str(int(outer)))
        for index, value in enumerate(values):
            lo, hi = boundaries[index], boundaries[index + 1]
            mid = (lo + hi) / 2.0
            if axis == "x":
                _insert(page, mid - 8.0, fixed + 4.0, value, 7.6)
            else:
                _insert(page, fixed + 4.0, mid + 6.0, value, 7.6, rotate=90)
        for boundary in boundaries:
            if axis == "x":
                page.draw_line(
                    (boundary - 2.0, fixed + 8.0),
                    (boundary + 2.0, fixed + 4.0),
                    width=0.8,
                )
            else:
                page.draw_line(
                    (fixed - 6.0, boundary + 2.0),
                    (fixed - 2.0, boundary - 2.0),
                    width=0.8,
                )

    dimension_values("x", y2 + 18.0)
    dimension_values("y", x1 - 20.0)


def build_cross_view_column_pdf(
    path: Path,
    *,
    number: str = "21031-TC-902-20000-1-00-A41",
    size_a: int = 500,
    size_b: int = 550,
    mark_a: str = "S2",
    mark_b: str = "S2",
    views: bool = True,
    frame_b: bool = True,
    include_note: bool = True,
    include_mm: bool = True,
    duplicate_a: bool = False,
    size_a2: int | None = None,
    heading_a: str = "1 SNIÐ",
    heading_b: str = "2 SNIÐ",
    reverse_draw: bool = False,
    extra_mark: str | None = None,
    issue: str = "A",
    project: str = "77031",
) -> Path:
    """Build one sheet with two view frames and one S-mark chain in each."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=WIDTH, height=HEIGHT)
    if include_mm:
        _insert(page, 950.0, 780.0, "5000 mm", 8.0)
    if include_note:
        _insert(
            page,
            60.0,
            520.0,
            "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
            9.0,
        )
    # Title block (ordinary identity evidence).
    _insert(page, 900.0, 560.0, "Nr. teikningar:", 8.0)
    _insert(page, 900.0, 574.0, number, 12.0)
    _insert(page, 900.0, 596.0, "Verknúmer:", 8.0)
    _insert(page, 900.0, 610.0, project, 12.0)
    _insert(page, 1060.0, 596.0, "Útgáfa:", 8.0)
    _insert(page, 1060.0, 610.0, issue, 12.0)
    _insert(page, 900.0, 632.0, "Tegund teikningar:", 8.0)
    _insert(page, 900.0, 646.0, "Grunnmynd", 11.0)
    _insert(page, 1060.0, 632.0, "Mælikvarði@A1:", 8.0)
    _insert(page, 1060.0, 646.0, "1:50", 12.0)

    if views:
        _frame(page, (60.0, 80.0, 520.0, 460.0))
        if frame_b:
            _frame(page, (560.0, 80.0, 1020.0, 460.0))

    def draw_a() -> None:
        _chain(
            page,
            x1=200.0,
            y1=200.0,
            size=size_a,
            mark=mark_a,
            heading=heading_a,
            heading_at=(70.0, 100.0),
        )

    def draw_b() -> None:
        _chain(
            page,
            x1=700.0,
            y1=200.0,
            size=size_b,
            mark=mark_b,
            heading=heading_b,
            heading_at=(570.0, 100.0),
        )

    if reverse_draw:
        draw_b()
        draw_a()
    else:
        draw_a()
        draw_b()
    if duplicate_a:
        _chain(
            page,
            x1=200.0,
            y1=400.0,
            size=size_a2 if size_a2 is not None else size_a,
            mark=mark_a,
            heading=heading_a,
            heading_at=(70.0, 100.0),
            draw_heading=False,
        )
    if extra_mark:
        _chain(
            page,
            x1=330.0,
            y1=360.0,
            size=size_a,
            mark=extra_mark,
            heading="",
            heading_at=(0.0, 0.0),
            draw_heading=False,
        )
    doc.save(str(path))
    doc.close()
    return path
