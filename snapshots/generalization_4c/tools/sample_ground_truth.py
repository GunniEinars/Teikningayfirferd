"""Sample G4C annotations with nearby native text for reviewer ground truth.

Outputs a sanitized JSON in the repository containing only the reviewer-facing
facts needed to label a case: printed value, recorded span/scale, view heading,
termination kinds, and nearby *printed note text*. It stores no PDF bytes and no
render. The nearby text is required to decide what a dimension measures; it is
not used by the engine to select the subject.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
OUT = Path(os.environ.get("BIM_G4C_SAMPLE_OUT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\sample.json"))
CASES = tuple(
    item
    for item in os.environ.get(
        "BIM_G4C_CASES", "case-USK24030047,case-USK23070155,case-USK23020107,case-USK23080234"
    ).split(",")
    if item
)
PER_CASE = int(os.environ.get("BIM_G4C_PER_CASE", "8"))
STAGES = tuple(os.environ.get("BIM_G4C_STAGES", "D,B,C").split(","))


def _nearby(conn, page_uid, box, radius=80.0):
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    out = []
    for row in conn.execute(
        "SELECT text, x0, y0, x1, y1, size FROM text_spans WHERE page_uid=?",
        (page_uid,),
    ):
        tx = (row["x0"] + row["x1"]) / 2.0
        ty = (row["y0"] + row["y1"]) / 2.0
        if abs(tx - cx) <= radius and abs(ty - cy) <= radius:
            out.append(
                {
                    "text": row["text"],
                    "bbox": [round(row["x0"], 1), round(row["y0"], 1), round(row["x1"], 1), round(row["y1"], 1)],
                    "size": round(row["size"], 1),
                }
            )
    out.sort(key=lambda item: (item["bbox"][1], item["bbox"][0]))
    return out


def main() -> int:
    report = []
    for case in CASES:
        db_path = WORK / case / "bim_review.sqlite3"
        if not db_path.exists():
            continue
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        pages = {
            row["page_uid"]: dict(row)
            for row in conn.execute(
                "SELECT p.page_uid, rp.page_index, p.rotation, p.width_pt, p.height_pt, "
                "p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1 FROM pages p "
                "JOIN run_pages rp ON rp.page_uid=p.page_uid"
            )
        }
        views = {
            row["view_key"]: dict(row)
            for row in conn.execute("SELECT view_key, heading, scope, region_basis FROM drawing_views")
        }
        selected = []
        for row in conn.execute(
            "SELECT * FROM dimension_annotations ORDER BY page_uid, printed_value"
        ):
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except ValueError:
                continue
            subject = evidence.get("geometric_subject") or {}
            if subject.get("stage") not in STAGES:
                continue
            selected.append((row, subject))
        # Deterministic spread across pages.
        seen_pages: dict[str, int] = {}
        spread = []
        for row, subject in selected:
            count = seen_pages.get(row["page_uid"], 0)
            if count >= max(1, PER_CASE // 3):
                continue
            seen_pages[row["page_uid"]] = count + 1
            spread.append((row, subject))
            if len(spread) >= PER_CASE:
                break
        for row, subject in spread:
            page = pages.get(row["page_uid"], {})
            term = json.loads(row["termination_json"] or "{}")
            text_bbox = json.loads(row["text_bbox_json"])
            view = views.get(row["view_key"]) or {}
            report.append(
                {
                    "case": case,
                    "page_uid": row["page_uid"],
                    "page_index": page.get("page_index"),
                    "rotation": page.get("rotation"),
                    "printed_value": row["printed_value"],
                    "status": row["status"],
                    "stage": subject.get("stage"),
                    "stage_name": subject.get("stage_name"),
                    "admission": subject.get("admission"),
                    "admission_reason": subject.get("admission_reason"),
                    "span_pt": row["span_pt"],
                    "span_mm": (subject.get("geometric_subject") or {}).get("span_mm"),
                    "scale": row["declared_scale_denominator"],
                    "scale_error": row["scale_error"],
                    "orientation": row["orientation"],
                    "dimension_line": term.get("dimension_line"),
                    "boundaries": term.get("boundaries"),
                    "terminations": [
                        (end or {}).get("kind") for end in (term.get("ends") or [])
                    ],
                    "view_key": row["view_key"],
                    "view_heading": view.get("heading"),
                    "view_assignment": row["view_assignment"],
                    "view_scope": view.get("scope"),
                    "region_basis": view.get("region_basis"),
                    "identity_key": (subject.get("geometric_subject") or {}).get("identity_key"),
                    "semantic_subject": subject.get("semantic_subject"),
                    "nearby_text": _nearby(conn, row["page_uid"], text_bbox),
                }
            )
        conn.close()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} ({len(report)} cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
