"""CORE-Q4 controlled candidate-selection benchmark.

Same persisted page geometry and the same 2 766 boundary-bearing annotations are
run through (a) the pre-change method restored from ``git show HEAD`` and (b) the
corrected method. This is a function-level microbenchmark: it isolates candidate
selection from extraction, indexing, OCR and detection.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def _head_method():
    source = subprocess.check_output(
        [
            "git",
            "show",
            "HEAD:bim_review_engine/bim_engine/spatial_geometry.py",
        ],
        cwd=str(REPO),
    ).decode("utf-8")
    start = source.index("    def rectangles_with_axis_bounds(")
    end = source.index("    @staticmethod\n    def _dedupe_rectangles")
    body = source[start:end]
    namespace: dict = {}
    exec("class _HeadSpatialIndex:\n" + body, namespace, namespace)
    return namespace["_HeadSpatialIndex"].rectangles_with_axis_bounds


def _candidate_counts(index: SpatialIndex, orientation: str, lo: float, hi: float):
    if orientation == "H":
        def at(coord):
            return [
                s
                for s in index._by_x(coord, 1.0)
                if s.vertical
                and abs(s.x0 - coord) <= 1.0
                and abs(s.x1 - coord) <= 1.0
                and s.length >= 2.0
            ]
    else:
        def at(coord):
            return [
                s
                for s in index._by_y(coord, 1.0)
                if s.horizontal
                and abs(s.y0 - coord) <= 1.0
                and abs(s.y1 - coord) <= 1.0
                and s.length >= 2.0
            ]
    return len(at(lo)), len(at(hi))


def _percentiles(values):
    values = sorted(values)
    if not values:
        return {}
    def p(q):
        return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]
    return {
        "n": len(values),
        "mean_ms": round(statistics.fmean(values) * 1000.0, 4),
        "p50_ms": round(p(0.5) * 1000.0, 4),
        "p90_ms": round(p(0.9) * 1000.0, 4),
        "p99_ms": round(p(0.99) * 1000.0, 4),
        "max_ms": round(values[-1] * 1000.0, 4),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)

    db = Database(args.db)
    db.conn.row_factory = __import__("sqlite3").Row
    run_id = db.conn.execute(
        "SELECT run_id FROM dimension_annotations LIMIT 1"
    ).fetchone()[0]
    pages = {
        str(row["page_uid"]): SpatialIndex(db.get_page_geometry(str(row["page_uid"])))
        for row in db.conn.execute("SELECT page_uid FROM pages")
    }
    work = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id=?", (run_id,)
    ):
        if row["boundary0"] is None or row["boundary1"] is None:
            continue
        term = json.loads(row["termination_json"] or "{}")
        orientation = term.get("coordinate_orientation") or row["orientation"]
        if orientation not in {"H", "V"}:
            continue
        work.append(
            (
                str(row["page_uid"]),
                str(row["annotation_key"]),
                float(row["printed_value"]),
                orientation,
                min(float(row["boundary0"]), float(row["boundary1"])),
                max(float(row["boundary0"]), float(row["boundary1"])),
                float(row["dimension_line"]),
            )
        )

    old = _head_method()
    new = SpatialIndex.rectangles_with_axis_bounds
    times_old, times_new = [], []
    differences = []
    candidate_rows = []
    recoveries = 0
    losses = 0
    for repeat in range(args.repeats):
        for page_uid, key, value, orientation, lo, hi, line in work:
            index = pages[page_uid]
            t0 = time.perf_counter()
            before = old(index, orientation=orientation, boundary0=lo, boundary1=hi, line=line)
            t1 = time.perf_counter()
            after = new(index, orientation=orientation, boundary0=lo, boundary1=hi, line=line)
            t2 = time.perf_counter()
            times_old.append(t1 - t0)
            times_new.append(t2 - t1)
            if repeat == 0:
                n_lo, n_hi = _candidate_counts(index, orientation, lo, hi)
                candidate_rows.append(
                    {
                        "page": page_uid[:12],
                        "key": key[:12],
                        "value": value,
                        "orientation": orientation,
                        "perpendicular_candidates_lo": n_lo,
                        "perpendicular_candidates_hi": n_hi,
                        "window_would_keep_lo": min(12, n_lo),
                        "window_would_keep_hi": min(12, n_hi),
                        "old_rectangles": len(before),
                        "new_rectangles": len(after),
                    }
                )
                old_keys = [r.key for r in before]
                new_keys = [r.key for r in after]
                if old_keys != new_keys:
                    if not old_keys and new_keys:
                        recoveries += 1
                    elif old_keys and not new_keys:
                        losses += 1
                    differences.append(
                        {
                            "page": page_uid[:12],
                            "key": key[:12],
                            "value": value,
                            "orientation": orientation,
                            "old": old_keys,
                            "new": new_keys,
                        }
                    )

    rows_new = [row["new_rectangles"] for row in candidate_rows]
    rows_old = [row["old_rectangles"] for row in candidate_rows]
    document = {
        "db": args.db,
        "run_id": run_id,
        "annotations": len(work),
        "repeats": args.repeats,
        "timing_old": _percentiles(times_old),
        "timing_new": _percentiles(times_new),
        "timing_total_old_s": round(sum(times_old), 4),
        "timing_total_new_s": round(sum(times_new), 4),
        "annotation_rectangles_old": {
            "total": sum(rows_old),
            "max": max(rows_old) if rows_old else 0,
            "mean": round(statistics.fmean(rows_old), 3) if rows_old else 0,
        },
        "annotation_rectangles_new": {
            "total": sum(rows_new),
            "max": max(rows_new) if rows_new else 0,
            "mean": round(statistics.fmean(rows_new), 3) if rows_new else 0,
        },
        "candidate_window": {
            "annotations": len(candidate_rows),
            "lo_over_12": sum(1 for r in candidate_rows if r["perpendicular_candidates_lo"] > 12),
            "hi_over_12": sum(1 for r in candidate_rows if r["perpendicular_candidates_hi"] > 12),
            "lo_max": max((r["perpendicular_candidates_lo"] for r in candidate_rows), default=0),
            "hi_max": max((r["perpendicular_candidates_hi"] for r in candidate_rows), default=0),
        },
        "annotations_with_new_footprint": recoveries,
        "annotations_with_lost_footprint": losses,
        "differences": differences,
    }
    Path(args.output).write_text(
        json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in document.items() if k != "differences"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
