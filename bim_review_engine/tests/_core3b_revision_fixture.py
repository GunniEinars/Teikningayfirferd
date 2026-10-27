"""Synthetic PDFs for CORE 3B cross-revision admission.

The builder is intentionally the same production-shaped title-block / tagged
chain layout used by the Stage 4B-2 and CORE 3A fixtures. Only synthetic text
and geometry are written. These fixtures prove integration and fail-closed
behaviour, not engineering accuracy on real customer drawings.
"""

from __future__ import annotations

from pathlib import Path

import fitz

W = 1190.0
H = 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0


def build_revision_column_pdf(
    path: Path,
    *,
    number: str,
    size: int = 500,
    mark: str = "S2",
    include_mark: bool = True,
    include_leader: bool = True,
    include_mm: bool = True,
    include_note: bool = True,
    include_number: bool = True,
    extra_number: str | None = None,
    project: str = "77031",
    issue: str = "A",
    include_project: bool = True,
    include_issue: bool = True,
    extra_revision: str | None = None,
    drawing_type: str = "Grunnmynd",
    include_type: bool = True,
    footprints: int = 1,
    include_width: bool = True,
    include_depth: bool = True,
) -> Path:
    """Write one synthetic sheet with bound column dimension chains.

    ``include_number=False`` leaves the printed drawing-number *label* in place
    with no value, so the identity layer can only fall back to the filename.
    ``extra_number`` writes a second competing ``Nr. teikningar`` value in the
    same title-block region; the identity layer must then persist ambiguity
    rather than silently choosing one number.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 180.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    if include_note:
        page.insert_text(
            (60.0, 194.0),
            "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
            fontsize=9.0,
        )
    page.insert_text((60.0, 210.0), "Steypuhulur:", fontsize=9.0)
    page.insert_text((60.0, 226.0), "Veggir að innanverðu: 30 mm", fontsize=9.0)

    page.insert_text((900.0, 560.0), "Nr. teikningar:", fontsize=8.0)
    if include_number:
        page.insert_text((900.0, 574.0), number, fontsize=12.0)
    if extra_number is not None:
        page.insert_text((700.0, 560.0), "Nr. teikningar:", fontsize=8.0)
        page.insert_text((700.0, 574.0), extra_number, fontsize=12.0)
    if include_project:
        page.insert_text((900.0, 596.0), "Verknúmer:", fontsize=8.0)
        page.insert_text((900.0, 610.0), project, fontsize=12.0)
    if include_issue:
        page.insert_text((1060.0, 596.0), "Útgáfa:", fontsize=8.0)
        page.insert_text((1060.0, 610.0), issue, fontsize=12.0)
    if extra_revision is not None:
        page.insert_text((1060.0, 560.0), "Revision:", fontsize=8.0)
        page.insert_text((1060.0, 574.0), extra_revision, fontsize=12.0)
    if include_type:
        page.insert_text((900.0, 632.0), "Tegund teikningar:", fontsize=8.0)
        page.insert_text((900.0, 646.0), drawing_type, fontsize=11.0)
    page.insert_text((1060.0, 632.0), "Mælikvarði@A1:", fontsize=8.0)
    page.insert_text((1060.0, 646.0), "1:50", fontsize=12.0)
    if include_mm:
        page.insert_text((950.0, 780.0), "5000 mm", fontsize=8.0)

    outer = 750.0
    for index in range(max(1, footprints)):
        half = size / 2.0 / MM_PER_PT_1_50
        x1 = 400.0 + index * 260.0
        x2 = x1 + 2.0 * half
        y1 = 300.0
        y2 = y1 + 2.0 * half
        if include_mark:
            page.insert_text((x1 - 40.0, 340.0), mark, fontsize=7.6)
        for a, b in (
            ((x1, y1), (x2, y1)),
            ((x2, y1), (x2, y2)),
            ((x2, y2), (x1, y2)),
            ((x1, y2), (x1, y1)),
        ):
            page.draw_line(a, b, width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0))
        if include_mark and include_leader:
            page.draw_line(
                (x1 - 20.0, 340.0),
                (x1, y1),
                width=0.99,
                dashes="[5.669 5.669] 0",
                color=(0, 0, 0),
            )

        def chain(axis: str, low: float, high: float, middle: float, fixed: float) -> None:
            boundaries = [
                low - outer / MM_PER_PT_1_50,
                low,
                high,
                high + outer / MM_PER_PT_1_50,
            ]
            values = (str(int(outer)), str(int(middle)), str(int(outer)))
            for value, lo, hi in zip(values, boundaries[:3], boundaries[1:]):
                mid = (lo + hi) / 2.0
                if axis == "x":
                    page.insert_text((mid - 8.0, fixed + 4.0), value, fontsize=7.6)
                else:
                    page.insert_text(
                        (fixed + 4.0, mid + 6.0), value, fontsize=7.6, rotate=90
                    )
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

        if include_width:
            chain("x", x1, x2, size, fixed=360.0)
        if include_depth:
            chain("y", y1, y2, size, fixed=380.0)

    doc.save(str(path))
    doc.close()
    return path
