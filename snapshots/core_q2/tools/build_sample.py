"""CORE-Q2: deterministic evidence-crop sampling plan.

Selection rules (no manual cherry-picking):

* every row category is represented in proportion to its population;
* ``ambiguous_footprint_geometry``: one row per page first, then fill by value;
* ``mark_labels_not_inside_footprint``: ordered by the distance from the nearest
  eligible printed mark to the footprint, so the closest near-misses are rendered
  first; pages are de-duplicated before fill;
* ``no_eligible_mark_label_on_page``: ordered by the number of mark-shaped tokens
  that lie inside the footprint (profile designations), then by page;
* ``view_heading_then_cleared``: all rows.

The plan is written before rendering so the sample cannot depend on what the
crops happened to show.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

from bim_engine.dimension_annotations import (  # noqa: E402
    _ELEMENT_MARK_RE,
    _inside_footprint,
    _mark_labels,
    _text_span,
)
from bim_engine.extraction import page_frame_size, try_page_frame  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

TARGETS = {
    "ambiguous_footprint_geometry": 10,
    "mark_labels_not_inside_footprint": 14,
    "no_eligible_mark_label_on_page": 10,
    "view_heading_then_cleared": 2,
}


def _distance(bbox, rect):
    dx = max(0.0, max(bbox[0], rect[0]) - min(bbox[2], rect[2]))
    dy = max(0.0, max(bbox[1], rect[1]) - min(bbox[3], rect[3]))
    return math.hypot(dx, dy)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    db = Database(args.db)
    funnel = json.loads(Path(args.funnel).read_text(encoding="utf-8"))

    page_ctx: dict[str, dict] = {}

    def ctx_for(prefix: str) -> dict:
        if prefix in page_ctx:
            return page_ctx[prefix]
        page = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        spans = [
            s
            for s in (_text_span(item) for item in db.get_spans(page["page_uid"]))
            if s is not None
        ]
        page_w, page_h = page_frame_size(page)
        frame = try_page_frame(page_w, page_h, int(page["rotation"] or 0))
        labels = _mark_labels(
            spans, page_width=page_w, page_height=page_h, frame=frame
        )
        tokens = [
            s for s in spans if _ELEMENT_MARK_RE.fullmatch((s.text or "").strip().upper())
        ]
        page_ctx[prefix] = {
            "labels": labels,
            "tokens": tokens,
            "rotation": int(page["rotation"] or 0),
        }
        return page_ctx[prefix]

    rows = funnel["rows"]
    plan: list[dict] = []
    for category, target in TARGETS.items():
        candidates = [row for row in rows if row["category"] == category]
        scored = []
        for row in candidates:
            footprint = row["detail"].get("footprint")
            ctx = ctx_for(row["page"])
            if footprint:
                distances = sorted(
                    _distance(label.bbox, footprint) for label in ctx["labels"]
                )
                nearest = distances[0] if distances else 1e9
                inside_tokens = sum(
                    1
                    for token in ctx["tokens"]
                    if _inside_footprint(token.cx, token.cy, footprint)
                )
            else:
                nearest = 1e9
                inside_tokens = 0
            scored.append((nearest, -inside_tokens, row["page"], row["annotation_key"], row, inside_tokens))
        if category == "ambiguous_footprint_geometry":
            scored.sort(key=lambda item: (item[2], item[3]))
        elif category == "mark_labels_not_inside_footprint":
            scored.sort(key=lambda item: (item[0], item[2], item[3]))
        elif category == "no_eligible_mark_label_on_page":
            scored.sort(key=lambda item: (item[1], item[2], item[3]))
        else:
            scored.sort(key=lambda item: (item[2], item[3]))
        seen_pages: set[str] = set()
        chosen: list = []
        for item in scored:
            if item[2] in seen_pages:
                continue
            seen_pages.add(item[2])
            chosen.append(item)
            if len(chosen) >= target:
                break
        for item in scored:
            if len(chosen) >= target:
                break
            if item in chosen:
                continue
            chosen.append(item)
        for nearest, neg_inside, page, key, row, inside_tokens in chosen:
            plan.append(
                {
                    "page": page,
                    "annotation_key": key,
                    "category": category,
                    "printed_value": row["printed_value"],
                    "nearest_eligible_mark_distance_pt": (
                        round(nearest, 3) if nearest < 1e8 else None
                    ),
                    "mark_shaped_tokens_inside_footprint": inside_tokens,
                    "reason": (
                        "closest eligible mark is %.1f pt from the footprint"
                        % nearest
                        if category == "mark_labels_not_inside_footprint"
                        else "deterministic category sample"
                    ),
                }
            )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({"targets": TARGETS, "rows": plan}, indent=1, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        json.dumps(
            collections.Counter(item["category"] for item in plan).most_common(),
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
