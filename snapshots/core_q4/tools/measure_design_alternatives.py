"""CORE-Q4 Phase B: measure the cost of candidate-selection alternatives.

Read-only over the recorded CORE-Q3 reference run. For every boundary-bearing
annotation this reports the number of perpendicular side pairs under:

* ``current``: the pre-CORE-Q4 ``[:12]`` storage-order window;
* ``full``: no window at all (raw endpoint pairing);
* ``geometric``: perpendicular sides that reach a real closing stroke spanning
  the measured width (the selected rule);
* ``closing_pairs``: pairs of real closing-stroke coordinates (an upper bound on
  the verification count of the selected rule).

The counts are pair-evaluation counts, not wall-clock; ``candidate-benchmark.json``
contains the controlled timing comparison.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.storage import Database  # noqa: E402
from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402

HALF_SPAN = 320.0
TOLERANCE = 1.0
STYLES = {"solid", "dashed"}


def percentiles(values):
    values = sorted(values)
    if not values:
        return {}
    def p(q):
        return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]
    return {
        "n": len(values),
        "mean": round(statistics.fmean(values), 2),
        "p50": p(0.5),
        "p90": p(0.9),
        "p99": p(0.99),
        "max": values[-1],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    db = Database(args.db)
    db.conn.row_factory = __import__("sqlite3").Row
    pages = {str(row["page_uid"]): row for row in db.conn.execute("SELECT * FROM pages")}
    cache: dict[str, SpatialIndex] = {}
    metrics = {
        "current_pairs": [],
        "full_pairs": [],
        "geometric_pairs": [],
        "closing_pairs": [],
        "perpendicular_lo": [],
        "perpendicular_hi": [],
        "closing_coordinates": [],
        "relevant_sides": [],
    }
    annotations = 0
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id=?", (args.run_id,)
    ):
        if row["boundary0"] is None or row["boundary1"] is None:
            continue
        uid = str(row["page_uid"])
        if uid not in pages:
            continue
        if uid not in cache:
            cache[uid] = SpatialIndex(db.get_page_geometry(uid))
        index = cache[uid]
        term = json.loads(row["termination_json"] or "{}")
        orientation = term.get("coordinate_orientation") or row["orientation"]
        if orientation not in {"H", "V"}:
            continue
        lo = min(float(row["boundary0"]), float(row["boundary1"]))
        hi = max(float(row["boundary0"]), float(row["boundary1"]))
        if hi - lo <= 0.0:
            continue
        line = float(row["dimension_line"])
        if orientation == "H":

            def perp(coord):
                return [
                    s
                    for s in index._by_x(coord, TOLERANCE)
                    if s.vertical
                    and abs(s.x0 - coord) <= TOLERANCE
                    and abs(s.x1 - coord) <= TOLERANCE
                    and s.length >= 2.0
                ]

            first, second = perp(lo), perp(hi)
            if not first or not second:
                for name in ("current_pairs", "full_pairs", "geometric_pairs", "closing_pairs"):
                    metrics[name].append(0)
                metrics["perpendicular_lo"].append(len(first))
                metrics["perpendicular_hi"].append(len(second))
                metrics["closing_coordinates"].append(0)
                metrics["relevant_sides"].append(0)
                annotations += 1
                continue
            extents = [(min(s.y0, s.y1), max(s.y0, s.y1)) for s in first + second]
            envelope = (min(e[0] for e in extents), max(e[1] for e in extents))
            closers = [
                s
                for s in index.near_box(
                    (
                        lo - TOLERANCE,
                        envelope[0] - TOLERANCE,
                        hi + TOLERANCE,
                        envelope[1] + TOLERANCE,
                    ),
                    0.0,
                )
                if s.horizontal
                and s.kind in {"s", "d"}
                and s.style in STYLES
                and min(s.x0, s.x1) <= lo + TOLERANCE
                and max(s.x0, s.x1) >= hi - TOLERANCE
            ]
            closing = sorted({round(s.y0, 3) for s in closers})
        else:

            def perp(coord):
                return [
                    s
                    for s in index._by_y(coord, TOLERANCE)
                    if s.horizontal
                    and abs(s.y0 - coord) <= TOLERANCE
                    and abs(s.y1 - coord) <= TOLERANCE
                    and s.length >= 2.0
                ]

            first, second = perp(lo), perp(hi)
            if not first or not second:
                for name in ("current_pairs", "full_pairs", "geometric_pairs", "closing_pairs"):
                    metrics[name].append(0)
                metrics["perpendicular_lo"].append(len(first))
                metrics["perpendicular_hi"].append(len(second))
                metrics["closing_coordinates"].append(0)
                metrics["relevant_sides"].append(0)
                annotations += 1
                continue
            extents = [(min(s.x0, s.x1), max(s.x0, s.x1)) for s in first + second]
            envelope = (min(e[0] for e in extents), max(e[1] for e in extents))
            closers = [
                s
                for s in index.near_box(
                    (
                        envelope[0] - TOLERANCE,
                        lo - TOLERANCE,
                        envelope[1] + TOLERANCE,
                        hi + TOLERANCE,
                    ),
                    0.0,
                )
                if s.vertical
                and s.kind in {"s", "d"}
                and s.style in STYLES
                and min(s.y0, s.y1) <= lo + TOLERANCE
                and max(s.y0, s.y1) >= hi - TOLERANCE
            ]
            closing = sorted({round(s.x0, 3) for s in closers})

        def relevant(segment, orientation, closing):
            if orientation == "H":
                a, b = min(segment.y0, segment.y1), max(segment.y0, segment.y1)
            else:
                a, b = min(segment.x0, segment.x1), max(segment.x0, segment.x1)
            return any(
                a - TOLERANCE <= coordinate <= b + TOLERANCE
                for coordinate in closing
            )

        kept_first = [s for s in first if relevant(s, orientation, closing)]
        kept_second = [s for s in second if relevant(s, orientation, closing)]
        n1, n2 = len(first), len(second)
        w1, w2 = min(12, n1), min(12, n2)
        k = len(closing)
        metrics["current_pairs"].append(w1 * w2)
        metrics["full_pairs"].append(n1 * n2)
        metrics["geometric_pairs"].append(len(kept_first) * len(kept_second))
        metrics["closing_pairs"].append(k * (k - 1) // 2 if k >= 2 else 0)
        metrics["perpendicular_lo"].append(n1)
        metrics["perpendicular_hi"].append(n2)
        metrics["closing_coordinates"].append(k)
        metrics["relevant_sides"].append(len(kept_first) + len(kept_second))
        annotations += 1

    document = {
        "annotations": annotations,
        "current_pairs": percentiles(metrics["current_pairs"]),
        "full_pairs": percentiles(metrics["full_pairs"]),
        "geometric_pairs": percentiles(metrics["geometric_pairs"]),
        "closing_pairs": percentiles(metrics["closing_pairs"]),
        "perpendicular_lo": percentiles(metrics["perpendicular_lo"]),
        "perpendicular_hi": percentiles(metrics["perpendicular_hi"]),
        "closing_coordinates": percentiles(metrics["closing_coordinates"]),
        "relevant_sides": percentiles(metrics["relevant_sides"]),
        "pair_evaluation_totals": {
            name: sum(metrics[name])
            for name in (
                "current_pairs", "full_pairs", "geometric_pairs", "closing_pairs"
            )
        },
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(document, indent=1))
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
