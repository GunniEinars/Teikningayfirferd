"""Synthetic **real** PDF fixtures for the CORE-Q10 grid-axis classifier.

Each fixture is written as an actual PDF and driven through the production
extraction + indexing path, exactly like the CORE-Q9 grid fixtures. The tests
then call the production :func:`bim_engine.grid_axes.classify_run_grid_axes`
projection on the persisted run. No classifier result is injected into a test.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from tests._pdf_fixture import run_pdf_run
from tests._pdf_save import save_deterministic

W, H = 1191.0, 842.0
SCALE_TEXT = "1:100"
MM_PER_PT = 25.4 / 72.0 * 100.0
UNIT_NOTE = "Allar viddir i mm nema annad se tekid fram."


def _text(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), str(text), fontsize=float(size))


def _title_block(page, *, number: str = "21031-TC-902-20000-1-01", project: str = "77031") -> None:
    tx, ty = 940.0, 620.0
    _text(page, tx, ty, "Nr. teikningar:", 8)
    _text(page, tx, ty + 14, number, 12)
    _text(page, tx, ty + 34, "Project number:", 8)
    _text(page, tx, ty + 48, project, 12)
    _text(page, tx + 180, ty + 34, "Maelikvardi@A1:", 8)
    _text(page, tx + 180, ty + 48, SCALE_TEXT, 12)
    _text(page, tx, ty + 64, "Tegund teikningar:", 8)
    _text(page, tx, ty + 78, "Grunnmynd", 11)


def _dimension(
    page,
    *,
    value: float,
    endpoints: tuple[float, float],
    line: float,
    vertical: bool = False,
    rotate_text: bool = True,
) -> None:
    """Draw a dimension line, real extension ticks and the printed value."""
    first, second = float(endpoints[0]), float(endpoints[1])
    mid = (first + second) / 2.0
    if not vertical:
        page.draw_line((first, line), (second, line), width=0.5)
        for boundary in (first, second):
            page.draw_line((boundary, line - 7.0), (boundary, line + 7.0), width=0.5)
        _text(page, mid - 14.0, line - 4.0, f"{value:g}", 10.0)
    else:
        page.draw_line((line, first), (line, second), width=0.5)
        for boundary in (first, second):
            page.draw_line((line - 7.0, boundary), (line + 7.0, boundary), width=0.5)
        if rotate_text:
            # Vertical dimensions in the reference drawings print rotated text.
            page.insert_text(
                (line - 4.0, mid), f"{value:g}", fontsize=10.0, rotate=90
            )
        else:
            _text(page, line - 4.0, mid, f"{value:g}", 10.0)


def _draw_axis_line(page, edge: str, coord: float, *, fragments: int = 1) -> None:
    if fragments <= 1:
        if edge == "top":
            page.draw_line((coord, 120.0), (coord, 760.0), width=0.25, dashes="[4 2] 0")
        else:
            page.draw_line((85.0, coord), (860.0, coord), width=0.25, dashes="[4 2] 0")
        return
    if edge == "top":
        lo, hi = 120.0, 760.0
    else:
        lo, hi = 85.0, 860.0
    step = (hi - lo) / float(fragments)
    for index in range(fragments):
        start = lo + index * step
        end = start + step * 0.55
        if edge == "top":
            page.draw_line((coord, start), (coord, end), width=0.25)
        else:
            page.draw_line((start, coord), (end, coord), width=0.25)


def grid_sheet(
    path: Path,
    *,
    axes: tuple[dict, ...] = (),
    extra_lines: tuple[dict, ...] = (),
    dimension: dict | None = None,
    extra_dimensions: tuple[dict, ...] = (),
    footprint: tuple[float, float, float, float] | None = None,
    mark: str | None = None,
    rotation: int = 0,
    raster_axes: bool = False,
    scale_label: str | None = SCALE_TEXT,
    scale_mismatch_ratio: float = 1.0,
    number: str = "21031-TC-902-20000-1-01",
    project: str = "77031",
    mm_per_pt: float = MM_PER_PT,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)

    if raster_axes:
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (int(W * 2), int(H * 2)), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=22)
        for axis in axes:
            label = str(axis["label"])
            coord = float(axis["coord"])
            edge = str(axis["edge"])
            if edge == "top":
                draw.text(((coord - 8.0) * 2.0, 84.0 * 2.0), label, fill="black", font=font)
            else:
                draw.text((40.0 * 2.0, (coord - 10.0) * 2.0), label, fill="black", font=font)
        png = path.with_suffix(".axes.png")
        image.save(png)
        page.insert_image(fitz.Rect(0.0, 0.0, W, H), filename=str(png))

    _text(page, 60.0, 200.0, UNIT_NOTE, 9.0)
    if scale_label:
        _text(page, 60.0, 160.0, scale_label, 10.0)

    for axis in axes:
        label = axis.get("label")
        edge = str(axis["edge"])
        coord = float(axis["coord"])
        if label and not raster_axes:
            if edge == "top":
                _text(page, coord - 5.0, 99.0, str(label), 11.0)
            else:
                _text(
                    page,
                    float(axis.get("label_x", 58.0)),
                    coord + 4.0,
                    str(label),
                    11.0,
                )
        if axis.get("line", True):
            _draw_axis_line(
                page, edge, coord, fragments=int(axis.get("fragments", 1))
            )
    for extra in extra_lines:
        _draw_axis_line(
            page,
            str(extra["edge"]),
            float(extra["coord"]),
            fragments=int(extra.get("fragments", 1)),
        )

    if footprint is not None:
        page.draw_rect(fitz.Rect(*footprint), color=(0, 0, 0), width=0.8)
    if mark and footprint is not None:
        _text(page, footprint[0] + 8.0, footprint[3] - 5.0, mark, 10.0)

    for spec in ((dimension,) if dimension else ()) + extra_dimensions:
        value = float(spec["value"])
        span = value / mm_per_pt
        endpoints = spec.get("endpoints") or (
            float(spec.get("x0", 150.0)),
            float(spec.get("x0", 150.0)) + span,
        )
        first, second = float(endpoints[0]), float(endpoints[1])
        if scale_mismatch_ratio != 1.0:
            second = first + (second - first) * scale_mismatch_ratio
        _dimension(
            page,
            value=value,
            endpoints=(first, second),
            line=float(spec.get("y", 300.0)),
            vertical=bool(spec.get("vertical", False)),
        )

    _title_block(page, number=number, project=project)
    if rotation:
        page.set_rotation(rotation)
    save_deterministic(doc, path)
    doc.close()
    return path


def run_and_classify(tmp_path, pdfs):
    """Write the PDFs, run extraction+indexing, then the read-only classifier."""
    from bim_engine.grid_axes import classify_run_grid_axes

    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    projection = classify_run_grid_axes(db, run_id)
    return db, cfg, run_id, mapping, projection


def page_projection(projection: dict, page_uid: str) -> dict:
    for page in projection["pages"]:
        if page["page_uid"] == page_uid:
            return page
    raise AssertionError(f"page {page_uid!r} not in projection")


def statuses(projection: dict, page_uid: str) -> list[dict]:
    return page_projection(projection, page_uid)["classifications"]


def confirmed(projection: dict, page_uid: str) -> list[dict]:
    return [
        item
        for item in statuses(projection, page_uid)
        if item["status"] == "grid_axis_span_confirmed"
    ]


__all__ = [
    "W",
    "H",
    "SCALE_TEXT",
    "MM_PER_PT",
    "grid_sheet",
    "run_and_classify",
    "page_projection",
    "statuses",
    "confirmed",
]
