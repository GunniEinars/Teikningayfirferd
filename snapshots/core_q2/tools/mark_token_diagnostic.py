"""CORE-Q2 diagnostic: why printed mark tokens are (not) eligible on a page."""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

from bim_engine.dimension_annotations import (  # noqa: E402
    NATIVE_ANNOTATION_MAX_SIZE_PT,
    NATIVE_ANNOTATION_MIN_SIZE_PT,
    NATIVE_MARK_MAX_SIZE_PT,
    _ELEMENT_MARK_RE,
    _REBAR_COMPOSITE_RE,
    _in_titleblock,
    _inside_footprint,
    _mark_context,
    _mark_is_profile,
    _mark_labels,
    _text_span,
)
from bim_engine.extraction import page_frame_size, try_page_frame  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    db = Database(args.db)
    funnel = json.loads(Path(args.funnel).read_text(encoding="utf-8"))
    rows_by_page: dict[str, list[dict]] = collections.defaultdict(list)
    for row in funnel["rows"]:
        rows_by_page[row["page"]].append(row)

    pages = list(db.conn.execute("SELECT * FROM pages ORDER BY page_index"))
    page_uid_by_prefix = {str(p["page_uid"])[:12]: p for p in pages}
    report = []
    for prefix, rows in rows_by_page.items():
        page = page_uid_by_prefix.get(prefix)
        if page is None:
            continue
        page_uid = str(page["page_uid"])
        spans_raw = db.get_spans(page_uid)
        normalised = [s for s in (_text_span(item) for item in spans_raw) if s is not None]
        page_w, page_h = page_frame_size(page)
        rotation = int(page["rotation"] or 0)
        frame = try_page_frame(page_w, page_h, rotation)
        eligible = {
            (round(s.x0, 3), round(s.y0, 3))
            for s in _mark_labels(
                normalised, page_width=page_w, page_height=page_h, frame=frame
            )
        }
        tokens = []
        composite: set[str] = set()
        for span in normalised:
            for token in _REBAR_COMPOSITE_RE.findall(span.text or ""):
                inner = re.search(r"[A-Za-z]{1,3}\s*[- ]?\s*\d{1,3}", token)
                if inner:
                    composite.add(re.sub(r"[^A-Za-z0-9]", "", inner.group(0)).upper())
        for span in normalised:
            text = (span.text or "").strip().upper()
            if not _ELEMENT_MARK_RE.fullmatch(text):
                continue
            reasons = []
            if not (NATIVE_ANNOTATION_MIN_SIZE_PT <= span.size <= NATIVE_MARK_MAX_SIZE_PT):
                reasons.append(f"size:{round(span.size, 2)}")
            if span.size > NATIVE_MARK_MAX_SIZE_PT:
                reasons.append("size_over_mark_band")
            if span.orientation is None:
                reasons.append("orientation_none")
            if _in_titleblock(span, page_w, page_h, frame):
                reasons.append("titleblock")
            if _mark_is_profile(text):
                reasons.append("profile")
            if re.sub(r"[^A-Za-z0-9]", "", text) in composite:
                reasons.append("rebar_composite")
            if _REBAR_COMPOSITE_RE.search(text):
                reasons.append("rebar_inline")
            context = _mark_context(span, normalised)
            if context != "element":
                reasons.append(f"context:{context}")
            tokens.append(
                {
                    "text": text,
                    "bbox": [round(v, 2) for v in span.bbox],
                    "size": round(span.size, 2),
                    "orientation": span.orientation,
                    "eligible": (round(span.x0, 3), round(span.y0, 3)) in eligible,
                    "reasons": reasons,
                }
            )
        inside_any = []
        for row in rows:
            footprint = row["detail"].get("footprint")
            if not footprint:
                continue
            for token in tokens:
                cx = (token["bbox"][0] + token["bbox"][2]) / 2.0
                cy = (token["bbox"][1] + token["bbox"][3]) / 2.0
                if _inside_footprint(cx, cy, footprint):
                    inside_any.append(
                        {
                            "text": token["text"],
                            "value": row["printed_value"],
                            "eligible": token["eligible"],
                            "reasons": token["reasons"],
                            "category": row["category"],
                        }
                    )
        report.append(
            {
                "page": prefix,
                "token_count": len(tokens),
                "eligible_count": len(eligible),
                "tokens": tokens[:40],
                "inside_footprint_tokens": inside_any[:40],
                "rows": [
                    {
                        "value": row["printed_value"],
                        "category": row["category"],
                        "footprint": row["detail"].get("footprint"),
                    }
                    for row in rows
                ],
            }
        )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"pages": len(report)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
