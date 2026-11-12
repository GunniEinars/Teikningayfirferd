"""Production-path fixtures for CONSTRUCTION REVIEW-8 (foundation type check).

Every fixture writes a real PyMuPDF drawing and drives it through the canonical
``extract -> index`` path. The check therefore consumes exactly the evidence the
engine persists, not hand-written rows.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from tests._pdf_fixture import DEFAULT_UNIT_TEXT, run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT = 25.4 / 72.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _rect(page, x0: float, y0: float, width: float, height: float) -> None:
    page.draw_rect(fitz.Rect(x0, y0, x0 + width, y0 + height), width=0.7)


def _hdim(page, x0: float, x1: float, y: float, text: str) -> None:
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    _insert(page, (x0 + x1) / 2.0 - 12.0, y - 4.0, text)


def _vdim(page, x: float, y0: float, y1: float, text: str) -> None:
    page.draw_line((x, y0), (x, y1), width=0.5)
    for boundary in (y0, y1):
        page.draw_line((x - 7.0, boundary), (x + 7.0, boundary), width=0.5)
    _insert(page, x - 40.0, (y0 + y1) / 2.0, text)


def _title(
    page,
    number: str,
    *,
    scale: str,
    project: str,
    drawing_type: str = "Grunnmynd",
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


def foundation_type_pdf(
    path: Path,
    *,
    mark: str = "U7",
    size_mm: int = 2000,
    scale: int = 20,
    project: str = "21031",
    number: str = "S1-006",
    height_mm: int | None = None,
    heading: str | None = None,
    printed_override: int | None = None,
    rotate: int = 0,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    if rotate:
        page.set_rotation(rotate)
    _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
    _insert(page, 200.0, 100.0, heading or f"Undirstaða {mark}", 12.0)
    _insert(page, 200.0, 116.0, f"1:{scale}", 10.0)
    mm_per_pt = MM_PER_PT * scale
    width = size_mm / mm_per_pt
    height = (height_mm or size_mm) / mm_per_pt
    x0, y0 = 300.0, 300.0
    _rect(page, x0, y0, width, height)
    _hdim(page, x0, x0 + width, y0 + height + 25.0, str(printed_override or size_mm))
    _vdim(page, x0 - 25.0, y0, y0 + height, str(printed_override or (height_mm or size_mm)))
    _title(page, number, scale=f"1:{scale}", project=project, drawing_type=heading or f"Undirstaða {mark}")
    doc.save(str(path))
    doc.close()


def foundation_plan_pdf(
    path: Path,
    *,
    mark: str = "U7",
    size_mm: int = 2000,
    height_mm: int | None = None,
    scale: int = 50,
    project: str = "21031",
    number: str = "B41",
    rotate: int = 0,
    second_pad: bool = False,
    ambiguous_pad: bool = False,
    mark_inside: bool = False,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    if rotate:
        page.set_rotation(rotate)
    _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
    _insert(page, 200.0, 100.0, "Grunnmynd U7-PLAN", 12.0)
    _insert(page, 200.0, 116.0, f"1:{scale}", 10.0)
    mm_per_pt = MM_PER_PT * scale
    width = size_mm / mm_per_pt
    height = (height_mm or size_mm) / mm_per_pt
    x0, y0 = 300.0, 300.0
    _rect(page, x0, y0, width, height)
    if second_pad:
        _rect(page, x0 + width + 8.0, y0, width, height)
    if ambiguous_pad:
        # A second, almost co-located pad-like rectangle makes the nearest
        # footprint genuinely ambiguous; the rule must refuse rather than
        # choose the nearest.
        _rect(page, x0 + 2.0, y0 + 2.0, width, height)
    if mark_inside:
        _insert(page, x0 + width / 2.0 - 8.0, y0 + height / 2.0 + 4.0, mark, 9.0)
    else:
        _insert(page, x0 + width / 2.0 - 8.0, y0 - 8.0, mark, 9.0)
    _title(page, number, scale=f"1:{scale}", project=project)
    doc.save(str(path))
    doc.close()


def build_run(tmp_path: Path, pdfs: dict[str, object]):
    """Write fixtures through the production extract -> index path."""

    return run_pdf_run(tmp_path, pdfs)


def detect(db, cfg, run_id: str):
    from bim_engine.detection import DetectionController

    return DetectionController(db, cfg).detect(run_id, rule_ids=["R-J2"])


def findings(db, run_id: str) -> list[dict]:
    rows = db.conn.execute(
        "SELECT finding_id, category, severity, review_status, summary_is, detail_is, "
        "comparison_json FROM findings WHERE run_id = ? AND rule_id = 'R-J2' "
        "ORDER BY finding_id",
        (run_id,),
    )
    return [dict(row) for row in rows]


def contract_counts(db, run_id: str) -> dict:
    from bim_engine.analysis_coverage import build_coverage_summary

    coverage = build_coverage_summary(db, run_id)
    return json.loads(json.dumps(coverage.foundation_pad_coverage, ensure_ascii=False))
