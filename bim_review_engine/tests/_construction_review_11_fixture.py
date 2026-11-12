"""Production-path fixtures for CONSTRUCTION REVIEW-11 (opening properties).

Every fixture writes a real PyMuPDF drawing and drives it through the canonical
``extract -> index`` path. R-J4 then reads the registered source bytes for the
zero-width opening outlines, exactly as it does for the real architectural
collection. The fixtures are synthetic layouts, not copies of any real drawing.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0, **kw) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size), **kw)


def _title(
    page,
    number: str,
    *,
    drawing_type: str,
    scale: str = "1:50",
    project: str = "23022",
) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, drawing_type, 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, scale, 12.0)
    _insert(page, tx + 200.0, ty + 70.0, "Verknúmer:", 8.0)
    _insert(page, tx + 200.0, ty + 84.0, project, 12.0)


def _mm(value: float, scale: int = 50) -> float:
    return float(value) * 72.0 / 25.4 / float(scale)


def _draw_opening(
    page,
    *,
    x: float,
    y: float,
    width_mm: float,
    height_mm: float,
    mark: str,
    scale: int,
    mark_above: bool,
) -> None:
    width = _mm(width_mm, scale)
    height = _mm(height_mm, scale)
    rect = fitz.Rect(x, y, x + width, y + height)
    page.draw_rect(rect, width=0.35)
    if mark_above:
        _insert(page, x + width / 2.0 - 6.0, y - 24.0, mark, 10.0)
        _insert(page, x + width / 2.0 - 14.0, y + height + 18.0, str(int(width_mm)), 9.0)
        page.insert_text(
            (x - 16.0, y + height / 2.0 + 14.0),
            str(int(height_mm)),
            fontsize=9.0,
            rotate=90,
        )
    else:
        _insert(page, x + width / 2.0 - 6.0, y + height / 2.0 + 4.0, mark, 10.0)
        _insert(page, x + width / 2.0 - 14.0, y - 10.0, str(int(width_mm)), 9.0)
        page.insert_text(
            (x - 16.0, y + height / 2.0 + 14.0),
            str(int(height_mm)),
            fontsize=9.0,
            rotate=90,
        )


def opening_schedule_pdf(
    path: Path,
    *,
    types: tuple[tuple[str, float, float], ...] = (
        ("H1", 1000.0, 2100.0),
        ("G1", 2000.0, 1400.0),
    ),
    number: str = "A-16",
    title: str = "HURDA OG GLUGGATEIKNING",
    project: str = "23022",
    fabrication_note: bool = True,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 80.0, "SKRANING OPNA", 12.0)
    if fabrication_note:
        _insert(page, 60.0, 100.0, "ATH OLL MAL ERU SMIDAMAL.", 9.0)
    x = 80.0
    for mark, width_mm, height_mm in types:
        _draw_opening(
            page,
            x=x,
            y=200.0,
            width_mm=width_mm,
            height_mm=height_mm,
            mark=mark,
            scale=50,
            mark_above=True,
        )
        x += _mm(max(width_mm, 1200.0), 50) + 90.0
    _title(page, number, drawing_type=title, scale="1:50", project=project)
    doc.save(str(path))
    doc.close()


def hole_pdf(
    path: Path,
    *,
    types: tuple[tuple[str, float, float], ...] = (
        ("H1", 1020.0, 2120.0),
        ("G1", 2020.0, 1420.0),
    ),
    number: str = "A-11",
    title: str = "GATMAL NORDURHLID",
    project: str = "23022",
    scale: str = "1:50",
    rotation: int = 0,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.set_rotation(int(rotation))
    _insert(page, 160.0, 100.0, title, 12.0)
    _insert(page, 160.0, 116.0, scale, 10.0)
    x = 180.0
    for mark, width_mm, height_mm in types:
        _draw_opening(
            page,
            x=x,
            y=220.0,
            width_mm=width_mm,
            height_mm=height_mm,
            mark=mark,
            scale=50,
            mark_above=False,
        )
        x += _mm(max(width_mm, 1200.0), 50) + 90.0
    _title(page, number, drawing_type=title, scale=scale, project=project)
    doc.save(str(path))
    doc.close()


def build_run(tmp_path: Path, pdfs: dict[str, object]):
    return run_pdf_run(tmp_path, pdfs, min_native_text_chars=20)


def detect(db, cfg, run_id: str, rule_ids: list[str] | None = None):
    from bim_engine.detection import DetectionController

    return DetectionController(db, cfg).detect(
        run_id, rule_ids=rule_ids or ["R-J4"]
    )


def findings(db, run_id: str) -> list[dict]:
    rows = db.conn.execute(
        "SELECT finding_id, category, severity, review_status, summary_is, "
        "detail_is, comparison_json, group_key, source_identifier, "
        "target_identifiers_json FROM findings WHERE run_id = ? AND rule_id = 'R-J4' "
        "ORDER BY finding_id",
        (run_id,),
    )
    return [dict(row) for row in rows]


def coverage(db, run_id: str) -> dict:
    from bim_engine.analysis_coverage import build_coverage_summary

    summary = build_coverage_summary(db, run_id)
    return json.loads(
        json.dumps(summary.opening_property_coverage, ensure_ascii=False)
    )
