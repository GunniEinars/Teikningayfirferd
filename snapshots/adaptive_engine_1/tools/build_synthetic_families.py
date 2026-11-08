"""Build and evaluate independent synthetic drawing families (production path).

These are *production-shaped* sheets, not client drawings: each PDF is written
with PyMuPDF, extracted and indexed by the canonical controllers, then analysed by
the canonical detection planner. The families are deliberately different from
the preserved 44/116 reference collections (different layouts, numbering and
drawing styles) and are used only to test adaptive behaviour.

Output: ``snapshots/adaptive_engine_1/synthetic_families.json`` (sanitized; no
drawing content or client identifiers).
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.adaptive_analysis import latest_adaptive_plan  # noqa: E402
from bim_engine.config import Config  # noqa: E402
from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.duplicate_dimension import (  # noqa: E402
    DUPLICATE_DIMENSION_RULE_ID,
    detect_duplicate_dimensions,
)
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.rules import ALL_RULES  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

W, H = 1191.0, 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0


def _text(page, x, y, text, size=10.0):
    page.insert_text((float(x), float(y)), str(text), fontsize=float(size))


def _dimension(page, x0, x1, y, value):
    page.draw_line((x0, y), (x1, y), width=0.5)
    for b in (x0, x1):
        page.draw_line((b, y - 7), (b, y + 7), width=0.5)
    mid = (x0 + x1) / 2.0
    _text(page, mid - 14, y - 4, value, 10.0)


def _standard_title(page, number, *, column=False):
    if column:
        tx, ty = 980.0, 120.0
        _text(page, tx, ty, "SKRÁNING", 8.0)
        _text(page, tx, ty + 14, "Nr:", 8.0)
        _text(page, tx + 30, ty + 14, number, 11.0)
        _text(page, tx, ty + 34, "Verk:", 8.0)
        _text(page, tx + 44, ty + 34, "P-2026", 10.0)
        _text(page, tx, ty + 54, "Mælikvarði:", 8.0)
        _text(page, tx + 74, ty + 54, "1:50", 10.0)
        _text(page, tx, ty + 74, "Tegund:", 8.0)
        _text(page, tx + 58, ty + 74, "Byggingarplatta", 10.0)
    else:
        tx, ty = 900.0, 600.0
        _text(page, tx, ty, "Nr. teikningar:", 8.0)
        _text(page, tx, ty + 14, number, 12.0)
        _text(page, tx, ty + 34, "Tegund teikningar:", 8.0)
        _text(page, tx, ty + 48, "Grunnteikning", 12.0)
        _text(page, tx + 200, ty + 34, "Maelikvardi@A1:", 8.0)
        _text(page, tx + 200, ty + 48, "1:50", 12.0)


def _sheet(
    path,
    *,
    number,
    values=("2000", "2000"),
    second_y=30.0,
    footprint=True,
    scale=True,
    column_title=False,
    rotate=0,
):
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _text(page, 60, 120, "Allar viddir i mm nema annad se tekid fram.", 9.0)
    if scale:
        _text(page, 60, 160, "1:50", 10.0)
    span = 2000.0 / MM_PER_PT_1_50
    x0, x1 = 200.0, 200.0 + span
    if footprint:
        page.draw_rect(fitz.Rect(x0, 255.0, x1, 292.0), color=(0, 0, 0), width=0.8)
    _dimension(page, x0, x1, 300.0, values[0])
    _dimension(page, x0, x1, 300.0 + second_y, values[1])
    _standard_title(page, number, column=column_title)
    if rotate:
        page.set_rotation(rotate)
    doc.save(str(path))
    doc.close()


def _scanned_page(path, *, rotate=0):
    """A raster-only sheet with no native title block and no native geometry."""

    image = Image.new("RGB", (900, 640), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((120, 140, 760, 520), outline="black", width=4)
    draw.line((120, 420, 760, 420), fill="black", width=3)
    draw.text((360, 400), "2000", fill="black")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_image(fitz.Rect(80, 100, 980, 740), stream=buf.getvalue())
    if rotate:
        page.set_rotation(rotate)
    doc.save(str(path))
    doc.close()


FAMILIES = {
    "native_duplicate_equal": lambda p: _sheet(
        p, number="AE1-SYN-EQ-001", values=("2000", "2000"), second_y=30.0
    ),
    "native_duplicate_conflict": lambda p: _sheet(
        p, number="AE1-SYN-CF-002", values=("2000", "2100"), second_y=30.0
    ),
    "native_far_coincidence": lambda p: _sheet(
        p, number="AE1-SYN-FAR-003", values=("2000", "2100"), second_y=250.0
    ),
    "native_no_scale": lambda p: _sheet(
        p, number="AE1-SYN-NS-004", values=("2000", "2100"), second_y=30.0, scale=False
    ),
    "native_no_footprint": lambda p: _sheet(
        p, number="AE1-SYN-NF-005", values=("2000", "2100"), second_y=30.0, footprint=False
    ),
    "unusual_titleblock": lambda p: _sheet(
        p, number="P-2026-001", values=("2000", "2000"), second_y=30.0, column_title=True
    ),
    "rotated_native": lambda p: _sheet(
        p, number="AE1-SYN-RT-006", values=("2000", "2000"), second_y=30.0, rotate=90
    ),
    "scanned_raster_only": lambda p: _scanned_page(p),
}


def _run_family(name, builder, root: Path) -> dict:
    src = root / name / "src"
    src.mkdir(parents=True, exist_ok=True)
    pdf = src / f"{name}.pdf"
    builder(pdf)
    data = root / name / "data"
    cfg = Config(data_dir=data, source_root=src)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    started = time.time()
    outcome = ProcessingController(db, cfg).start_run(src)
    IndexingController(db, cfg).index_run(outcome.run_id)
    extract_index_s = round(time.time() - started, 2)
    run_id = outcome.run_id

    before_rules = [r.rule_id for r in ALL_RULES if r.rule_id != DUPLICATE_DIMENSION_RULE_ID]
    DetectionController(db, cfg).detect(run_id, rule_ids=before_rules)
    before = {
        str(row[0]): int(row[1])
        for row in db.conn.execute(
            "SELECT category, COUNT(*) FROM findings WHERE run_id=? GROUP BY category",
            (run_id,),
        )
    }
    started = time.time()
    det = DetectionController(db, cfg).detect(run_id)
    detect_s = round(time.time() - started, 2)
    after = {
        str(row[0]): int(row[1])
        for row in db.conn.execute(
            "SELECT category, COUNT(*) FROM findings WHERE run_id=? GROUP BY category",
            (run_id,),
        )
    }
    plan = latest_adaptive_plan(db, run_id)
    check = detect_duplicate_dimensions(db, run_id)
    page_row = db.conn.execute(
        "SELECT page_uid, extraction_status, requires_alternative, span_count, "
        "image_block_count FROM pages LIMIT 1"
    ).fetchone()
    identity_row = db.conn.execute(
        "SELECT full_identifier, identifier_source, agreement, discipline "
        "FROM drawing_identities WHERE run_id = ? "
        "ORDER BY CASE WHEN full_identifier IS NULL THEN 1 ELSE 0 END LIMIT 1",
        (run_id,),
    ).fetchone()
    result = {
        "family": name,
        "extract_index_seconds": extract_index_s,
        "detection_seconds": detect_s,
        "page": {
            "extraction_status": page_row["extraction_status"],
            "requires_alternative": bool(int(page_row["requires_alternative"] or 0)),
            "span_count": int(page_row["span_count"] or 0),
            "image_block_count": int(page_row["image_block_count"] or 0),
        },
        "identity": (
            {
                "resolved": bool(identity_row["full_identifier"]),
                "source": identity_row["identifier_source"],
                "agreement": identity_row["agreement"],
                "discipline": identity_row["discipline"],
            }
            if identity_row is not None
            else {"resolved": False, "source": None, "agreement": None, "discipline": None}
        ),
        "plan_strategies": (plan or {}).get("selection", {}).get("strategies"),
        "plan_state": (plan or {}).get("state"),
        "plan_page_checks": (
            dict(((plan or {}).get("pages") or [{}])[0].get("checks") or {})
        ),
        "plan_page_escalations": (
            list(((plan or {}).get("pages") or [{}])[0].get("escalations") or [])
        ),
        "r_i1_selected_pages": int(
            next(
                (
                    c["selected"]
                    for c in (plan or {}).get("selection", {}).get("checks", [])
                    if c.get("check_id") == DUPLICATE_DIMENSION_RULE_ID
                ),
                0,
            )
        ),
        "duplicate_check": {
            "corroborated_groups": check.corroborated_groups,
            "conflicting_groups": check.conflicting_groups,
            "pages_applicable": check.pages_applicable,
            "readings_examined": check.readings_examined,
        },
        "findings_before_r_i1": before,
        "findings_after": after,
        "new_conflicting_dimension_findings": int(
            after.get("conflicting_duplicate_dimension", 0)
            - before.get("conflicting_duplicate_dimension", 0)
        ),
        "detection_complete": bool(det.complete),
    }
    db.close()
    return result


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="ae1-synthetic-"))
    results = []
    try:
        for name, builder in FAMILIES.items():
            try:
                results.append(_run_family(name, builder, root))
            except Exception as exc:
                results.append(
                    {
                        "family": name,
                        "error": f"{type(exc).__name__}: {exc}",
                        "trace": traceback.format_exc(limit=4),
                    }
                )
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out = REPO / "snapshots" / "adaptive_engine_1" / "synthetic_families.json"
    out.write_text(
        json.dumps(
            {
                "type": "adaptive_engine_1.synthetic_families",
                "note": (
                    "Production-shaped synthetic sheets; not client drawings. "
                    "Each sheet is extracted and indexed by the canonical "
                    "controllers and analysed by the canonical detection planner."
                ),
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for r in results:
        print(
            r.get("family"),
            "strategy", r.get("plan_strategies"),
            "corr", (r.get("duplicate_check") or {}).get("corroborated_groups"),
            "conf", (r.get("duplicate_check") or {}).get("conflicting_groups"),
            "new_findings", r.get("new_conflicting_dimension_findings"),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
