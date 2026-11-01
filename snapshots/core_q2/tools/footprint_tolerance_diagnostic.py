"""CORE-Q2 diagnostic: is a closed footprint present but just outside tolerance?

Read-only. For every supported annotation without a subject, this compares the
measured boundaries with every closed native rectangle on the page and reports:

* how many closed rectangles exist on the page at all;
* the smallest boundary-coincidence error (``max(|edge0-b0|, |edge1-b1|)``) over
  rectangles that lie on the correct side of the dimension line;
* that error bucketed, so "no rectangle exists" is separated from "a rectangle
  exists but its edge is 1.2 pt away from the stored boundary".

Production admits a footprint only at 1.0 pt. This probe never changes a row; it
measures whether the 1.0 pt rule is the reason a subject was not found.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

from bim_engine.extraction import page_frame_size  # noqa: E402
from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

BUCKETS = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 20.0)


def _bucket(value):
    for bound in BUCKETS:
        if value <= bound:
            return str(bound)
    return ">20"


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

    index_cache: dict[str, dict] = {}
    summary = collections.Counter()
    edge_hist = collections.Counter()
    by_category_hist: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    examples = []
    all_rows = []
    for prefix, rows in by_page.items():
        page = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        page_uid = str(page["page_uid"])
        if page_uid not in index_cache:
            page_w, page_h = page_frame_size(page)
            index = SpatialIndex(db.get_page_geometry(page_uid))
            rectangles = index.closed_rectangles(
                min_size_pt=2.0,
                max_size_pt=max(page_w, page_h),
                styles=("solid", "dashed"),
                tolerance=1.0,
                dedupe_tolerance=1.5,
                limit=4000,
            )
            index_cache[page_uid] = {
                "rectangles": rectangles,
                "page_w": page_w,
                "page_h": page_h,
            }
        context = index_cache[page_uid]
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
            line = float(annotation["dimension_line"])
            b0 = float(annotation["boundary0"])
            b1 = float(annotation["boundary1"])
            best = None
            best_rect = None
            for rectangle in context["rectangles"]:
                if rectangle.width > context["page_w"] * 0.8:
                    continue
                if rectangle.height > context["page_h"] * 0.8:
                    continue
                if orientation == "H":
                    e0 = abs(rectangle.x0 - min(b0, b1))
                    e1 = abs(rectangle.x1 - max(b0, b1))
                    distance = min(abs(line - rectangle.y0), abs(line - rectangle.y1))
                else:
                    e0 = abs(rectangle.y0 - min(b0, b1))
                    e1 = abs(rectangle.y1 - max(b0, b1))
                    distance = min(abs(line - rectangle.x0), abs(line - rectangle.x1))
                if distance <= 0.5:
                    continue
                error = max(e0, e1)
                if best is None or error < best:
                    best = error
                    best_rect = rectangle
            all_rows.append(
                {
                    "page": prefix,
                    "annotation_key": row["annotation_key"],
                    "value": row["printed_value"],
                    "category": row["category"],
                    "boundary_error_pt": None if best is None else round(best, 3),
                }
            )
            if best is None:
                summary["no_rectangle_on_page"] += 1
                by_category_hist[row["category"]]["no_rectangle_on_page"] += 1
                continue
            summary["nearest_rectangle_measured"] += 1
            edge_hist[_bucket(best)] += 1
            by_category_hist[row["category"]][_bucket(best)] += 1
            if best <= 2.0 and len(examples) < 25:
                examples.append(
                    {
                        "page": prefix,
                        "annotation_key": row["annotation_key"],
                        "value": row["printed_value"],
                        "category": row["category"],
                        "orientation": orientation,
                        "boundary_error_pt": round(best, 3),
                        "rect": [round(v, 3) for v in best_rect.bbox],
                        "distance_pt": round(
                            min(
                                abs(line - best_rect.y0), abs(line - best_rect.y1)
                            )
                            if orientation == "H"
                            else min(
                                abs(line - best_rect.x0), abs(line - best_rect.x1)
                            ),
                            3,
                        ),
                    }
                )
    document = {
        "summary": dict(summary),
        "boundary_error_histogram_pt": dict(sorted(edge_hist.items())),
        "by_category": {
            key: dict(sorted(value.items())) for key, value in by_category_hist.items()
        },
        "examples_within_2pt": examples,
        "rows": all_rows,
        "pages": len(by_page),
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in document.items() if k not in ("examples_within_2pt", "rows")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
