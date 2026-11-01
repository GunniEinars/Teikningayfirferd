"""CORE-Q2 diagnostic: does perpendicular candidate truncation lose footprints?

``SpatialIndex.rectangles_with_axis_bounds`` collects every real stroke at each
measured boundary and then keeps only the first 12 in storage order. On a page
with a hatch pattern, the short hatch strokes sit at the same coordinate as the
footprint side and can fill that window, so the footprint is never reconstructed.

This probe reproduces the method's own construction with and without the ``[:12]``
window and reports, for every supported annotation without a subject, whether a
footprint would be reconstructed and whether an eligible printed mark would then
be inside it. It changes nothing.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

from bim_engine.dimension_annotations import (  # noqa: E402
    _LineCandidate,
    _inside_footprint,
    _mark_association,
    _mark_labels,
    _text_span,
)
from bim_engine.extraction import page_frame_size, try_page_frame  # noqa: E402
from bim_engine.spatial_geometry import Rectangle, SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

HALF_SPAN = 320.0
TOLERANCE = 1.0
LIMIT = 1200


def rectangles_untruncated(
    index: SpatialIndex,
    *,
    orientation: str,
    boundary0: float,
    boundary1: float,
    line: float,
    candidate_limit: int | None = None,
    page_width: float,
    page_height: float,
):
    """The production algorithm with the per-boundary candidate window removed."""
    lo, hi = min(boundary0, boundary1), max(boundary0, boundary1)
    if hi - lo <= 0.0:
        return []
    found: dict[tuple, Rectangle] = {}

    def add(rectangle):
        if rectangle is None:
            return
        if rectangle.width < 2.0 or rectangle.height < 2.0:
            return
        key = (
            round(rectangle.x0, 2),
            round(rectangle.y0, 2),
            round(rectangle.x1, 2),
            round(rectangle.y1, 2),
            rectangle.style,
        )
        found.setdefault(key, rectangle)

    def window(segments):
        return segments if candidate_limit is None else segments[:candidate_limit]

    if orientation == "H":

        def vertical_at(x):
            return [
                segment
                for segment in index._by_x(x, TOLERANCE)
                if segment.vertical
                and abs(segment.x0 - x) <= TOLERANCE
                and abs(segment.x1 - x) <= TOLERANCE
                and segment.length >= 2.0
            ]

        lefts = window(vertical_at(lo))
        rights = window(vertical_at(hi))
        for left in lefts:
            for right in rights:
                y_lo = max(min(left.y0, left.y1), min(right.y0, right.y1))
                y_hi = min(max(left.y0, left.y1), max(right.y0, right.y1))
                if y_hi - y_lo < 2.0:
                    continue
                candidates = sorted(
                    {
                        round(value, 3)
                        for value in (left.y0, left.y1, right.y0, right.y1)
                        if y_lo - TOLERANCE <= value <= y_hi + TOLERANCE
                    }
                )
                for position, top in enumerate(candidates):
                    for bottom in candidates[position + 1:]:
                        if bottom - top < 2.0:
                            continue
                        if (
                            abs(top - line) > HALF_SPAN
                            and abs(bottom - line) > HALF_SPAN
                        ):
                            continue
                        add(
                            index.rectangle_at(
                                lo, top, hi, bottom, tolerance=TOLERANCE
                            )
                        )
    elif orientation == "V":

        def horizontal_at(y):
            return [
                segment
                for segment in index._by_y(y, TOLERANCE)
                if segment.horizontal
                and abs(segment.y0 - y) <= TOLERANCE
                and abs(segment.y1 - y) <= TOLERANCE
                and segment.length >= 2.0
            ]

        tops = window(horizontal_at(lo))
        bottoms = window(horizontal_at(hi))
        for top in tops:
            for bottom in bottoms:
                x_lo = max(min(top.x0, top.x1), min(bottom.x0, bottom.x1))
                x_hi = min(max(top.x0, top.x1), max(bottom.x0, bottom.x1))
                if x_hi - x_lo < 2.0:
                    continue
                candidates = sorted(
                    {
                        round(value, 3)
                        for value in (top.x0, top.x1, bottom.x0, bottom.x1)
                        if x_lo - TOLERANCE <= value <= x_hi + TOLERANCE
                    }
                )
                for position, left in enumerate(candidates):
                    for right in candidates[position + 1:]:
                        if right - left < 2.0:
                            continue
                        if (
                            abs(left - line) > HALF_SPAN
                            and abs(right - line) > HALF_SPAN
                        ):
                            continue
                        add(
                            index.rectangle_at(
                                left, lo, right, hi, tolerance=TOLERANCE
                            )
                        )
    result = [
        rectangle
        for rectangle in found.values()
        if rectangle.width <= page_width * 0.8
        and rectangle.height <= page_height * 0.8
    ]
    result.sort(
        key=lambda rectangle: (
            min(abs(line - rectangle.y0), abs(line - rectangle.y1))
            if orientation == "H"
            else min(abs(line - rectangle.x0), abs(line - rectangle.x1)),
            rectangle.width * rectangle.height,
            rectangle.key,
        )
    )
    return result


def select_geometry(candidate, rectangles, *, page_width, page_height):
    """Apply the production selection/filter rules to a rectangle list."""
    kept = []
    for rectangle in rectangles:
        if rectangle.width > page_width * 0.8 or rectangle.height > page_height * 0.8:
            continue
        if candidate.orientation == "H":
            if (
                abs(rectangle.x0 - candidate.boundary0) > 1.0
                or abs(rectangle.x1 - candidate.boundary1) > 1.0
            ):
                continue
            distance = min(
                abs(candidate.line - rectangle.y0), abs(candidate.line - rectangle.y1)
            )
            limit = max(80.0, 4.0 * rectangle.height + 20.0)
        else:
            if (
                abs(rectangle.y0 - candidate.boundary0) > 1.0
                or abs(rectangle.y1 - candidate.boundary1) > 1.0
            ):
                continue
            distance = min(
                abs(candidate.line - rectangle.x0), abs(candidate.line - rectangle.x1)
            )
            limit = max(80.0, 4.0 * rectangle.width + 20.0)
        if distance <= 0.5 or distance > limit:
            continue
        kept.append(rectangle)
    if not kept:
        return None
    kept.sort(
        key=lambda rectangle: (
            min(abs(candidate.line - rectangle.y0), abs(candidate.line - rectangle.y1))
            if candidate.orientation == "H"
            else min(
                abs(candidate.line - rectangle.x0), abs(candidate.line - rectangle.x1)
            ),
            rectangle.width * rectangle.height,
            rectangle.key,
        )
    )
    return kept


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    db = Database(args.db)
    funnel = json.loads(Path(args.funnel).read_text(encoding="utf-8"))
    by_page = collections.defaultdict(list)
    for row in funnel["rows"]:
        by_page[row["page"]].append(row)
    counts = collections.Counter()
    recovered_rows = []
    for prefix, rows in by_page.items():
        page = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        page_uid = str(page["page_uid"])
        page_w, page_h = page_frame_size(page)
        index = SpatialIndex(db.get_page_geometry(page_uid))
        spans_raw = db.get_spans(page_uid)
        normalised = [s for s in (_text_span(item) for item in spans_raw) if s is not None]
        frame = try_page_frame(page_w, page_h, int(page["rotation"] or 0))
        labels = _mark_labels(normalised, page_width=page_w, page_height=page_h, frame=frame)
        for row in rows:
            annotation = db.conn.execute(
                "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
                "AND annotation_key LIKE ?",
                (args.run_id, page_uid, row["annotation_key"] + "%"),
            ).fetchone()
            if annotation is None or annotation["boundary0"] is None:
                continue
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
            produced = rectangles_untruncated(
                index,
                orientation=orientation,
                boundary0=candidate.boundary0,
                boundary1=candidate.boundary1,
                line=candidate.line,
                candidate_limit=12,
                page_width=page_w,
                page_height=page_h,
            )
            full = rectangles_untruncated(
                index,
                orientation=orientation,
                boundary0=candidate.boundary0,
                boundary1=candidate.boundary1,
                line=candidate.line,
                candidate_limit=None,
                page_width=page_w,
                page_height=page_h,
            )
            produced_kept = select_geometry(
                candidate, produced, page_width=page_w, page_height=page_h
            )
            full_kept = select_geometry(
                candidate, full, page_width=page_w, page_height=page_h
            )
            if full_kept is None:
                counts["no_footprint_even_untruncated"] += 1
                continue
            if produced_kept is not None:
                counts["footprint_without_truncation_effect"] += 1
                continue
            counts["truncation_recovered_footprint"] += 1
            footprint = list(full_kept[0].bbox)
            mark = _mark_association(candidate, span, labels, footprint=footprint)
            entry = {
                "page": prefix,
                "annotation_key": str(annotation["annotation_key"])[:12],
                "value": annotation["printed_value"],
                "category": row["category"],
                "orientation": orientation,
                "footprint": [round(v, 3) for v in footprint],
                "candidate_rectangles": len(full_kept),
                "mark_associated": bool(mark),
                "mark": (mark or {}).get("mark"),
                "mark_labels_on_page": len(labels),
            }
            if mark:
                counts["truncation_recovered_subject"] += 1
            else:
                counts["truncation_recovered_footprint_only"] += 1
            recovered_rows.append(entry)
    document = {
        "counts": dict(counts),
        "rows": recovered_rows,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(counts, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
