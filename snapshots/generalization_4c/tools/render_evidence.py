"""Render G4C subject-evidence crops for independent visual ground truth.

Reads a *disposable re-indexed* database, selects annotations by evidence stage,
and writes annotated PNG crops of the original PDF page to a temporary directory
outside the repository. The overlay is only a viewing aid: the ground-truth label
recorded in ``GENERALIZATION_4C_GROUND_TRUTH.json`` is the reviewer's visual
reading of the printed value, dimension line, terminations and what the span
measures.

No drawing content is written into the repository.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

import fitz

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.extraction import try_page_frame  # noqa: E402

WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
ORIG = Path(os.environ["BIM_G4C_ORIGINALS_ROOT"])
OUT = Path(os.environ.get("BIM_G4C_RENDER_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\renders"))
CASE = os.environ.get("BIM_G4C_CASE", "")
STAGES = tuple(os.environ.get("BIM_G4C_STAGES", "D").split(","))
LIMIT = int(os.environ.get("BIM_G4C_LIMIT", "12"))


def main() -> int:
    if not CASE:
        raise SystemExit("BIM_G4C_CASE is required")
    db_path = WORK / CASE / "bim_review.sqlite3"
    case_dir = ORIG / CASE
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Map run page to source PDF and page index.
    pages = {
        row["page_uid"]: dict(row)
        for row in conn.execute(
            "SELECT p.page_uid, rp.run_file_id, rp.page_index, p.rotation, "
            "p.width_pt, p.height_pt FROM pages p "
            "JOIN run_pages rp ON rp.page_uid = p.page_uid"
        )
    }
    files = {
        row["run_file_id"]: row["rel_path"]
        for row in conn.execute("SELECT run_file_id, rel_path FROM run_files")
    }

    selected = []
    for row in conn.execute("SELECT * FROM dimension_annotations"):
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except ValueError:
            continue
        subject = evidence.get("geometric_subject") or {}
        if subject.get("stage") not in STAGES:
            continue
        selected.append((row, subject))
    selected.sort(key=lambda item: (item[0]["page_uid"], item[0]["printed_value"]))
    selected = selected[:LIMIT]

    report = []
    for index, (row, subject) in enumerate(selected):
        page = pages.get(row["page_uid"])
        if not page:
            continue
        rel = files.get(page["run_file_id"])
        if not rel:
            continue
        pdf_path = case_dir / rel
        if not pdf_path.exists():
            continue
        doc = fitz.open(str(pdf_path))
        pdf_page = doc[int(page["page_index"])]
        frame = try_page_frame(
            float(page["width_pt"]), float(page["height_pt"]), int(page["rotation"] or 0)
        )
        # Crop around the annotation evidence.
        bbox = json.loads(row["text_bbox_json"])
        term = json.loads(row["termination_json"] or "{}")
        line = term.get("dimension_line")
        boundaries = term.get("boundaries") or []
        if frame is not None:
            bbox = list(frame.to_display_box(bbox))
        x0, y0, x1, y1 = bbox

        def display_point(x: float, y: float) -> fitz.Point:
            if frame is not None:
                x, y = frame.to_display_point(x, y)
            return fitz.Point(x, y)

        pad = float(os.environ.get("BIM_G4C_PAD", "40"))
        clip = fitz.Rect(
            max(0.0, x0 - pad),
            max(0.0, y0 - pad),
            min(float(pdf_page.rect.width), x1 + pad),
            min(float(pdf_page.rect.height), y1 + pad),
        )
        if clip.is_empty:
            clip = fitz.Rect(0, 0, pdf_page.rect.width, pdf_page.rect.height)
        zoom = float(os.environ.get("BIM_G4C_ZOOM", "8"))
        pix = pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)

        # Draw the recorded evidence over the crop using displayed PDF coordinates.
        shape = pdf_page.new_shape()
        shape.draw_rect(fitz.Rect(x0, y0, x1, y1))
        shape.finish(color=(0.9, 0.1, 0.1), width=1.0)
        orientation = term.get("coordinate_orientation") or term.get("orientation")
        if line is not None and len(boundaries) == 2:
            if orientation == "H":
                start = display_point(boundaries[0], line)
                end_point = display_point(boundaries[1], line)
            else:
                start = display_point(line, boundaries[0])
                end_point = display_point(line, boundaries[1])
            shape.draw_line(start, end_point)
            shape.finish(color=(0, 0.65, 0), width=1.6)
            for boundary in boundaries:
                if orientation == "H":
                    point = display_point(boundary, line)
                else:
                    point = display_point(line, boundary)
                shape.draw_circle(point, 5.0)
                shape.finish(color=(0.85, 0.1, 0.1), width=1.6)
        for end in term.get("ends") or []:
            if not end:
                continue
            segment = end.get("segment") or {}
            try:
                shape.draw_line(
                    display_point(float(segment["x0"]), float(segment["y0"])),
                    display_point(float(segment["x1"]), float(segment["y1"])),
                )
                shape.finish(color=(0.1, 0.2, 0.85), width=1.2)
            except (KeyError, TypeError, ValueError):
                continue
        shape.commit(overlay=True)
        pdf_page.insert_text(
            fitz.Point(clip.x0 + 6.0, clip.y0 + 16.0),
            f"value={row['printed_value']} stage={subject.get('stage')} "
            f"scale={row['declared_scale_denominator']} rot={page['rotation']}",
            fontsize=8.0,
            color=(0.1, 0.1, 0.1),
            overlay=True,
        )

        pix = pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
        out_path = OUT / f"{CASE}-{index:02d}-{row['annotation_key'][:8]}.png"
        pix.save(str(out_path))
        report.append(
            {
                "png": str(out_path),
                "annotation_key": row["annotation_key"],
                "printed_value": row["printed_value"],
                "status": row["status"],
                "stage": subject.get("stage"),
                "view_assignment": row["view_assignment"],
                "span_pt": row["span_pt"],
                "span_mm": subject.get("geometric_subject", {}).get("span_mm"),
                "scale": row["declared_scale_denominator"],
                "orientation": term.get("orientation"),
                "dimension_line": line,
                "boundaries": boundaries,
            }
        )
        doc.close()

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
