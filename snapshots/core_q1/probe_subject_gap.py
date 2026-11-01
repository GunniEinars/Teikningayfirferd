"""CORE-Q1: where does the subject association lose supported annotations?

Read-only probe. For every supported annotation that produced no subject, rebuild
the association inputs from the persisted evidence and count:

* no closed footprint shares the annotation boundaries at all;
* a footprint exists but no printed mark lies inside it;
* a footprint and a mark exist (then the earlier stages would have bound it).

Nothing is written; no production function is changed.
"""

from __future__ import annotations

import json
import sqlite3
import sys

from bim_engine.dimension_annotations import (
    _LineCandidate,
    _associate_geometry,
    _mark_association,
    _mark_labels,
    _text_span,
)
from bim_engine.spatial_geometry import SpatialIndex
from bim_engine.storage import Database


def load_geometry(db: Database, page_uid: str):
    return db.get_page_geometry(page_uid)


def main(db_path: str) -> None:
    raw = sqlite3.connect(db_path)
    raw.row_factory = sqlite3.Row
    db = Database(db_path)
    counts = {
        "supported_without_subject": 0,
        "no_closed_footprint": 0,
        "footprint_without_mark_inside": 0,
        "mark_candidate_present": 0,
        "geometry_unavailable": 0,
    }
    examples = []
    annotations = list(
        raw.execute(
            "SELECT * FROM dimension_annotations WHERE status='supported' "
            "AND identity_scope IS NULL"
        )
    )
    geometry_cache: dict[str, tuple] = {}
    spans_cache: dict[str, list] = {}
    for row in annotations:
        counts["supported_without_subject"] += 1
        page_uid = str(row["page_uid"])
        if page_uid not in geometry_cache:
            geometry_cache[page_uid] = load_geometry(db, page_uid)
            raw_spans = list(
                raw.execute(
                    "SELECT field_value FROM titleblock_fields WHERE page_uid = ?",
                    (page_uid,),
                )
            )
            spans_cache[page_uid] = []
        geometry = geometry_cache[page_uid]
        if not geometry:
            counts["geometry_unavailable"] += 1
            continue
        index = SpatialIndex(geometry)
        evidence = json.loads(row["evidence_json"] or "{}")
        term = json.loads(row["termination_json"] or "{}")
        orientation = str(term.get("coordinate_orientation") or row["orientation"])
        candidate = _LineCandidate(
            orientation=orientation,
            line=float(row["dimension_line"]),
            boundary0=float(row["boundary0"]),
            boundary1=float(row["boundary1"]),
            reconstruction=str(term.get("reconstruction") or "line_segment"),
            score=0.0,
            span_pt=float(row["span_pt"]),
            scale_error=float(row["scale_error"] or 0.0),
            scale_denominator=row["declared_scale_denominator"],
            terminators=(None, None),
            line_segments=(),
            termination_radius=3.0,
        )
        association = _associate_geometry(
            candidate, index, page_width=1684.0, page_height=2384.0
        )
        if not association or association.get("status") != "associated":
            counts["no_closed_footprint"] += 1
            continue
        # A footprint exists. Are there mark-like printed labels inside it?
        spans = _page_mark_labels(raw, page_uid)
        if not spans:
            counts["footprint_without_mark_inside"] += 1
            continue
        anchor = None
        for span in spans:
            if not association:
                continue
            bbox = span.bbox
            x0, y0, x1, y1 = association["footprint"]
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                anchor = span
                break
        if anchor is None:
            counts["footprint_without_mark_inside"] += 1
            continue
        counts["mark_candidate_present"] += 1
        if len(examples) < 6:
            examples.append(
                {
                    "page": page_uid[:12],
                    "printed_value": row["printed_value"],
                    "scale": row["declared_scale_denominator"],
                    "mark": anchor.text,
                    "footprint": association["footprint"],
                }
            )
    print(json.dumps({"counts": counts, "examples": examples}, indent=1))


def _page_mark_labels(raw, page_uid: str):
    """Printed mark-shaped labels on one page (from the persisted text spans)."""

    rows = raw.execute(
        "SELECT text_spans.text, text_spans.x0, text_spans.y0, text_spans.x1, "
        "text_spans.y1, text_spans.size "
        "FROM text_spans WHERE text_spans.page_uid = ?",
        (page_uid,),
    ).fetchall()
    out = []
    for row in rows:
        span = _text_span(
            {
                "text": row["text"],
                "x0": row["x0"],
                "y0": row["y0"],
                "x1": row["x1"],
                "y1": row["y1"],
                "size": row["size"],
                "direction_x": 1.0,
                "direction_y": 0.0,
            }
        )
        if span is not None:
            out.append(span)
    return out


if __name__ == "__main__":
    main(sys.argv[1])
