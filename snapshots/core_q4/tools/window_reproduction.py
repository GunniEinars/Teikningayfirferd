"""CORE-Q4 Phase A: reproduce the per-boundary candidate-window loss.

Read-only over the recorded CORE-Q3 reference database. For each of the 15 rows
that ``snapshots/core_q2/truncation-diagnostic.json`` attributed to the ``[:12]``
window, this reports the full perpendicular candidate list at the measured
boundary, where the genuine footprint side sits in storage order, whether the
window excludes it, and what the corrected geometric rule returns.

One row (``d3caf8410be4``) has no genuine side with the footprint's exact extent:
the earlier diagnostic's rectangle came from raw endpoint values that no drawn
stroke supports, and ``rectangle_at`` accepted them only inside its one-point
edge tolerance. The corrected rule deliberately does not manufacture it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.extraction import page_frame_size  # noqa: E402
from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

HALF_SPAN = 320.0
TOLERANCE = 1.0
WINDOW = 12


def rectangles_untruncated(
    index: SpatialIndex,
    *,
    orientation: str,
    boundary0: float,
    boundary1: float,
    line: float,
):
    """The pre-CORE-Q4 algorithm with the per-boundary window removed."""

    lo, hi = min(boundary0, boundary1), max(boundary0, boundary1)
    if hi - lo <= 0.0:
        return []
    found = {}

    def add(rectangle):
        if rectangle is None or rectangle.width < 2.0 or rectangle.height < 2.0:
            return
        key = (
            round(rectangle.x0, 2),
            round(rectangle.y0, 2),
            round(rectangle.x1, 2),
            round(rectangle.y1, 2),
            rectangle.style,
        )
        found.setdefault(key, rectangle)

    if orientation == "H":

        def at(coord):
            return [
                s
                for s in index._by_x(coord, TOLERANCE)
                if s.vertical
                and abs(s.x0 - coord) <= TOLERANCE
                and abs(s.x1 - coord) <= TOLERANCE
                and s.length >= 2.0
            ]

        for left in at(lo):
            for right in at(hi):
                low = max(min(left.y0, left.y1), min(right.y0, right.y1))
                high = min(max(left.y0, left.y1), max(right.y0, right.y1))
                if high - low < 2.0:
                    continue
                candidates = sorted(
                    {
                        round(value, 3)
                        for value in (left.y0, left.y1, right.y0, right.y1)
                        if low - TOLERANCE <= value <= high + TOLERANCE
                    }
                )
                for position, top in enumerate(candidates):
                    for bottom in candidates[position + 1:]:
                        if bottom - top < 2.0:
                            continue
                        if abs(top - line) > HALF_SPAN and abs(bottom - line) > HALF_SPAN:
                            continue
                        add(index.rectangle_at(lo, top, hi, bottom, tolerance=TOLERANCE))
    else:

        def at(coord):
            return [
                s
                for s in index._by_y(coord, TOLERANCE)
                if s.horizontal
                and abs(s.y0 - coord) <= TOLERANCE
                and abs(s.y1 - coord) <= TOLERANCE
                and s.length >= 2.0
            ]

        for top in at(lo):
            for bottom in at(hi):
                low = max(min(top.x0, top.x1), min(bottom.x0, bottom.x1))
                high = min(max(top.x0, top.x1), max(bottom.x0, bottom.x1))
                if high - low < 2.0:
                    continue
                candidates = sorted(
                    {
                        round(value, 3)
                        for value in (top.x0, top.x1, bottom.x0, bottom.x1)
                        if low - TOLERANCE <= value <= high + TOLERANCE
                    }
                )
                for position, left in enumerate(candidates):
                    for right in candidates[position + 1:]:
                        if right - left < 2.0:
                            continue
                        if abs(left - line) > HALF_SPAN and abs(right - line) > HALF_SPAN:
                            continue
                        add(index.rectangle_at(left, lo, right, hi, tolerance=TOLERANCE))
    return list(found.values())


def side_extent(segment, orientation):
    if orientation == "H":
        return min(segment.y0, segment.y1), max(segment.y0, segment.y1)
    return min(segment.x0, segment.x1), max(segment.x0, segment.x1)


def local_footprints(rectangles, *, orientation, line, boundary0, boundary1, page_w, page_h):
    """Apply the caller's page-size, boundary and distance filters."""
    kept = []
    lo, hi = min(boundary0, boundary1), max(boundary0, boundary1)
    for rectangle in rectangles:
        if rectangle.width > page_w * 0.8 or rectangle.height > page_h * 0.8:
            continue
        if orientation == "H":
            if abs(rectangle.x0 - lo) > 1.0 or abs(rectangle.x1 - hi) > 1.0:
                continue
            distance = min(abs(line - rectangle.y0), abs(line - rectangle.y1))
            limit = max(80.0, 4.0 * rectangle.height + 20.0)
        else:
            if abs(rectangle.y0 - lo) > 1.0 or abs(rectangle.y1 - hi) > 1.0:
                continue
            distance = min(abs(line - rectangle.x0), abs(line - rectangle.x1))
            limit = max(80.0, 4.0 * rectangle.width + 20.0)
        if distance <= 0.5 or distance > limit:
            continue
        kept.append(rectangle)
    return kept


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--rows",
        default=str(REPO / "snapshots" / "core_q2" / "truncation-diagnostic.json"),
    )
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    db = Database(args.db)
    db.conn.row_factory = __import__("sqlite3").Row
    rows = json.loads(Path(args.rows).read_text(encoding="utf-8"))["rows"]
    document = []
    for row in rows:
        prefix = row["page"]
        page = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        page_uid = str(page["page_uid"])
        page_w, page_h = page_frame_size(page)
        index = SpatialIndex(db.get_page_geometry(page_uid))
        annotation = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND annotation_key LIKE ?",
            (args.run_id, page_uid, row["annotation_key"] + "%"),
        ).fetchone()
        term = json.loads(annotation["termination_json"] or "{}")
        orientation = term.get("coordinate_orientation") or annotation["orientation"]
        lo = min(float(annotation["boundary0"]), float(annotation["boundary1"]))
        hi = max(float(annotation["boundary0"]), float(annotation["boundary1"]))
        line = float(annotation["dimension_line"])
        if orientation == "H":
            def at(coord):
                return [
                    s
                    for s in index._by_x(coord, TOLERANCE)
                    if s.vertical
                    and abs(s.x0 - coord) <= TOLERANCE
                    and abs(s.x1 - coord) <= TOLERANCE
                    and s.length >= 2.0
                ]
        else:
            def at(coord):
                return [
                    s
                    for s in index._by_y(coord, TOLERANCE)
                    if s.horizontal
                    and abs(s.y0 - coord) <= TOLERANCE
                    and abs(s.y1 - coord) <= TOLERANCE
                    and s.length >= 2.0
                ]
        first_sides, second_sides = at(lo), at(hi)
        target = row["footprint"]
        if orientation == "H":
            target_lo, target_hi = target[1], target[3]
        else:
            target_lo, target_hi = target[0], target[2]

        def positions(sides):
            found = []
            for position, segment in enumerate(sides):
                low, high = side_extent(segment, orientation)
                if abs(low - target_lo) <= 1.5 and abs(high - target_hi) <= 1.5:
                    found.append(position)
            return found

        positions_lo = positions(first_sides)
        positions_hi = positions(second_sides)
        inside_window = bool(
            [p for p in positions_lo if p < WINDOW] and [p for p in positions_hi if p < WINDOW]
        )
        untruncated = rectangles_untruncated(
            index, orientation=orientation, boundary0=lo, boundary1=hi, line=line
        )
        corrected = index.rectangles_with_axis_bounds(
            orientation=orientation, boundary0=lo, boundary1=hi, line=line
        )
        untruncated_local = local_footprints(
            untruncated,
            orientation=orientation,
            line=line,
            boundary0=lo,
            boundary1=hi,
            page_w=page_w,
            page_h=page_h,
        )
        corrected_local = local_footprints(
            corrected,
            orientation=orientation,
            line=line,
            boundary0=lo,
            boundary1=hi,
            page_w=page_w,
            page_h=page_h,
        )
        document.append(
            {
                "page": prefix,
                "page_uid": page_uid,
                "annotation_key": str(annotation["annotation_key"]),
                "value": annotation["printed_value"],
                "orientation": orientation,
                "line": line,
                "boundary_lo": lo,
                "boundary_hi": hi,
                "candidate_count_lo": len(first_sides),
                "candidate_count_hi": len(second_sides),
                "candidate_window": WINDOW,
                "genuine_side_positions_lo": positions_lo,
                "genuine_side_positions_hi": positions_hi,
                "genuine_side_inside_window": inside_window,
                "storage_order_drops_genuine_side": bool(
                    (positions_lo and min(positions_lo) >= WINDOW)
                    or (positions_hi and min(positions_hi) >= WINDOW)
                ),
                "q2_untruncated_footprints": [
                    [round(v, 3) for v in rect.bbox] for rect in untruncated
                ],
                "q2_untruncated_local_footprints": [
                    [round(v, 3) for v in rect.bbox] for rect in untruncated_local
                ],
                "corrected_footprints": [
                    [round(v, 3) for v in rect.bbox] for rect in corrected
                ],
                "corrected_local_footprints": [
                    [round(v, 3) for v in rect.bbox] for rect in corrected_local
                ],
                "corrected_recovers_a_local_footprint": bool(corrected_local),
            }
        )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    for entry in document:
        print(
            f"{entry['page']} {entry['annotation_key'][:12]} {entry['value']} "
            f"n_lo={entry['candidate_count_lo']} n_hi={entry['candidate_count_hi']} "
            f"pos_lo={entry['genuine_side_positions_lo']} "
            f"pos_hi={entry['genuine_side_positions_hi']} "
            f"in_window={entry['genuine_side_inside_window']} "
            f"untruncated={len(entry['q2_untruncated_local_footprints'])} "
            f"corrected={len(entry['corrected_local_footprints'])}"
        )
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
