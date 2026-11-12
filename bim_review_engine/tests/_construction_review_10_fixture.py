"""Production-path fixtures for CONSTRUCTION REVIEW-10 (opening-type schedule).

Every fixture writes a real PyMuPDF drawing and drives it through the canonical
``extract -> index`` path. The R-J3 check therefore consumes exactly the native
spans and drawing identities the engine persists, never hand-written rows.

The fixtures are synthetic layouts, not copies of any real drawing.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _title(
    page,
    number: str,
    *,
    drawing_type: str,
    scale: str = "1:50",
    project: str = "23022",
) -> None:
    """Write a title block the production identity extractor recognizes."""

    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, drawing_type, 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, scale, 12.0)
    _insert(page, tx + 200.0, ty + 70.0, "Verknúmer:", 8.0)
    _insert(page, tx + 200.0, ty + 84.0, project, 12.0)


def opening_schedule_pdf(
    path: Path,
    *,
    marks: tuple[str, ...] = ("G1", "G2", "H1", "H2"),
    number: str = "A-16",
    title: str = "HURDA OG GLUGGATEIKNING",
    project: str = "23022",
) -> None:
    """A door/window schedule drawing: a type row plus a symbol row."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 80.0, "SKRANING OPNA", 12.0)
    x = 120.0
    for index, mark in enumerate(marks):
        _insert(page, x, 160.0 + index * 4.0, mark, 11.0)
        # A symbol cell below the type mark; no fabricated dimension value is
        # needed because R-J3 never compares measured values.
        page.draw_rect(fitz.Rect(x - 20.0, 190.0, x + 20.0, 230.0), width=0.7)
        x += 90.0
    _insert(page, 60.0, 300.0, "ADLAG OG SKRANING", 9.0)
    _title(page, number, drawing_type=title, scale="1:50", project=project)
    doc.save(str(path))
    doc.close()


def opening_plan_pdf(
    path: Path,
    *,
    marks: tuple[str, ...] = ("G1", "H1", "H2"),
    number: str = "A-01",
    title: str = "GRUNNMYND",
    project: str = "23022",
) -> None:
    """An architectural plan/elevation that references opening type marks."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 200.0, 100.0, title, 12.0)
    _insert(page, 200.0, 116.0, "1:50", 10.0)
    x = 220.0
    for index, mark in enumerate(marks):
        # An opening symbol with the printed type mark beside it.
        page.draw_rect(fitz.Rect(x, 200.0, x + 40.0, 240.0), width=0.7)
        page.draw_line((x, 200.0), (x + 40.0, 240.0), width=0.5)
        _insert(page, x + 8.0, 260.0 + index * 2.0, mark, 10.0)
        x += 110.0
    _title(page, number, drawing_type=title, scale="1:50", project=project)
    doc.save(str(path))
    doc.close()


def plumbing_legend_pdf(
    path: Path,
    *,
    marks: tuple[str, ...] = ("G1", "G2", "G3", "G4", "G5"),
    number: str = "V-01",
    title: str = "LAGNATEIKNING",
    project: str = "23022",
) -> None:
    """A plumbing legend that legitimately reuses the G1..Gn codes."""

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 80.0, title, 12.0)
    _insert(page, 60.0, 100.0, "SKYRINGAR / LEGEND", 10.0)
    y = 140.0
    for mark in marks:
        _insert(page, 80.0, y, mark, 10.0)
        _insert(page, 130.0, y, "lagnataekni", 9.0)
        y += 26.0
    _title(page, number, drawing_type=title, scale="1:50", project=project)
    doc.save(str(path))
    doc.close()


def build_run(tmp_path: Path, pdfs: dict[str, object]):
    """Write fixtures through the production extract -> index path."""

    return run_pdf_run(tmp_path, pdfs, min_native_text_chars=20)


def detect(db, cfg, run_id: str, rule_ids: list[str] | None = None):
    from bim_engine.detection import DetectionController

    return DetectionController(db, cfg).detect(
        run_id, rule_ids=rule_ids or ["R-J3"]
    )


def findings(db, run_id: str) -> list[dict]:
    rows = db.conn.execute(
        "SELECT finding_id, category, severity, review_status, summary_is, "
        "detail_is, comparison_json, group_key, source_identifier, "
        "target_identifiers_json FROM findings WHERE run_id = ? AND rule_id = 'R-J3' "
        "ORDER BY finding_id",
        (run_id,),
    )
    return [dict(row) for row in rows]


def coverage(db, run_id: str) -> dict:
    from bim_engine.analysis_coverage import build_coverage_summary

    summary = build_coverage_summary(db, run_id)
    return json.loads(
        json.dumps(summary.opening_schedule_coverage, ensure_ascii=False)
    )
