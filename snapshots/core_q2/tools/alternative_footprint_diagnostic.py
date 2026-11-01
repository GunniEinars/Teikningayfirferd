"""CORE-Q2: does truncation hide a nearer footprint that contains a printed mark?"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

from bim_engine.dimension_annotations import (  # noqa: E402
    _LineCandidate,
    _mark_association,
    _mark_labels,
    _text_span,
)
from bim_engine.extraction import page_frame_size, try_page_frame  # noqa: E402
from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from truncation_diagnostic import rectangles_untruncated, select_geometry  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    db = Database(args.db)
    funnel = json.loads(Path(args.funnel).read_text(encoding="utf-8"))
    rows = [
        row
        for row in funnel["rows"]
        if row["category"] in ("mark_labels_not_inside_footprint",)
    ]
    cache: dict[str, dict] = {}
    findings = []
    for row in rows:
        prefix = row["page"]
        page = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        page_uid = str(page["page_uid"])
        if page_uid not in cache:
            page_w, page_h = page_frame_size(page)
            frame = try_page_frame(page_w, page_h, int(page["rotation"] or 0))
            spans = [
                s
                for s in (_text_span(item) for item in db.get_spans(page_uid))
                if s is not None
            ]
            cache[page_uid] = {
                "page_w": page_w,
                "page_h": page_h,
                "index": SpatialIndex(db.get_page_geometry(page_uid)),
                "labels": _mark_labels(
                    spans, page_width=page_w, page_height=page_h, frame=frame
                ),
            }
        ctx = cache[page_uid]
        annotation = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND annotation_key LIKE ?",
            (args.run_id, page_uid, row["annotation_key"] + "%"),
        ).fetchone()
        if annotation is None or annotation["boundary0"] is None:
            continue
        association = json.loads(annotation["association_json"] or "null") or {}
        chosen = association.get("footprint")
        term = json.loads(annotation["termination_json"] or "{}")
        orientation = term.get("coordinate_orientation") or annotation["orientation"]
        candidate = _LineCandidate(
            orientation=orientation,
            line=float(annotation["dimension_line"]),
            boundary0=float(annotation["boundary0"]),
            boundary1=float(annotation["boundary1"]),
            reconstruction="line_segment",
            score=0.0,
            span_pt=float(annotation["span_pt"] or 0.0),
            scale_error=float(annotation["scale_error"] or 0.0),
            scale_denominator=annotation["declared_scale_denominator"],
            terminators=(None, None),
            line_segments=(),
            termination_radius=3.0,
        )
        bbox = json.loads(annotation["text_bbox_json"])
        evidence = json.loads(annotation["evidence_json"] or "{}")
        direction = evidence.get("text_direction") or [1.0, 0.0]
        span = _text_span(
            {
                "text": annotation["printed_text"],
                "x0": bbox[0],
                "y0": bbox[1],
                "x1": bbox[2],
                "y1": bbox[3],
                "size": 10.0,
                "direction_x": direction[0],
                "direction_y": direction[1],
            }
        )
        full = select_geometry(
            candidate,
            rectangles_untruncated(
                ctx["index"],
                orientation=orientation,
                boundary0=candidate.boundary0,
                boundary1=candidate.boundary1,
                line=candidate.line,
                candidate_limit=None,
                page_width=ctx["page_w"],
                page_height=ctx["page_h"],
            ),
            page_width=ctx["page_w"],
            page_height=ctx["page_h"],
        ) or []
        alternatives_with_mark = []
        for rectangle in full:
            footprint = [float(v) for v in rectangle.bbox]
            if chosen and all(abs(a - b) < 0.01 for a, b in zip(footprint, chosen)):
                continue
            mark = _mark_association(candidate, span, ctx["labels"], footprint=footprint)
            if mark:
                alternatives_with_mark.append(
                    {
                        "footprint": [round(v, 3) for v in footprint],
                        "mark": mark.get("mark"),
                    }
                )
        if alternatives_with_mark:
            findings.append(
                {
                    "page": prefix,
                    "value": annotation["printed_value"],
                    "chosen_footprint": chosen,
                    "candidate_footprints": len(full),
                    "alternatives_with_mark": alternatives_with_mark,
                }
            )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": findings}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"rows_with_mark_bearing_alternative": len(findings)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
