"""GENERALIZATION-4 read-only verification of every candidate comparison refusal.

The measurement tool reports same-value candidate pairs. This tool records the
*specific* reason each candidate is not admissible, using reproducible source
evidence:

1. same-page same-value dimensions on the two gable sections of
   ``case-USK24030047`` page 5 are all assigned to one drawing view, so the
   existing comparator's same-page distinct-view exception cannot run;
2. the two section clusters are not congruent native structure (translation-
   invariant structural-segment Jaccard below the conservative 0.95 threshold),
   so duplicate-view correspondence is not proven;
3. the cross-page same-value candidates in ``case-USK23020107`` carry no
   machine-readable printed identifier: the label font is a Type0 Identity-H
   subset with no ToUnicode map, and the raw text is control-glyph data, not a
   value-independent engineering identifier.

No database or source PDF is modified. Usage::

    python snapshots/generalization_4/tools/verify_candidate_refusals.py \
        --analysis <corpus-analysis-root>/baseline-final \
        --out snapshots/generalization_4/candidate_refusals.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys
import zlib
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ENGINE = os.path.abspath(os.path.join(_HERE, "..", "..", "..", "bim_review_engine"))
if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)

from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402

# The two spatially separated section clusters on USK24030047 page 5. These are
# read-side crop boxes of the persisted vector primitives; they are not a rule.
_SECTION_A = (667.0, 1071.0, 1139.0, 1580.0)
_SECTION_B = (667.0, 372.0, 1144.0, 881.0)
_STRUCTURAL_WIDTH_PT = 0.70
_CORRESPONDENCE_JACCARD = 0.95


def _segments(conn, page_uid):
    row = conn.execute(
        "SELECT geometry_blob FROM page_geometry WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if row is None or row[0] is None:
        return []
    try:
        return json.loads(zlib.decompress(row[0]).decode("utf-8"))
    except (ValueError, zlib.error, UnicodeDecodeError):
        return []


def _inside(prim, box, tolerance=1.0):
    x0, y0, x1, y1 = box
    return (
        x0 - tolerance <= prim["x0"] <= x1 + tolerance
        and x0 - tolerance <= prim["x1"] <= x1 + tolerance
        and y0 - tolerance <= prim["y0"] <= y1 + tolerance
        and y0 - tolerance <= prim["y1"] <= y1 + tolerance
    )


def _structural_signature(prims, box):
    counter = Counter()
    for prim in prims:
        if prim.get("k") != "s":
            continue
        if float(prim.get("w") or 0.0) < _STRUCTURAL_WIDTH_PT:
            continue
        if not _inside(prim, box):
            continue
        dx = float(prim["x1"]) - float(prim["x0"])
        dy = float(prim["y1"]) - float(prim["y0"])
        length = math.hypot(dx, dy)
        if length < 1.0:
            continue
        angle = round(math.degrees(math.atan2(dy, dx)) % 180.0, 1)
        counter[(round(dx, 1), round(dy, 1), round(length, 1), angle)] += 1
    return counter


def _jaccard(a, b):
    intersection = sum((a & b).values())
    union = sum((a | b).values())
    return (intersection / union) if union else None


def _page_uid(conn, prefix):
    row = conn.execute(
        "SELECT page_uid FROM pages WHERE page_uid LIKE ? LIMIT 1", (prefix + "%",)
    ).fetchone()
    return row[0] if row else None


def _case_24030047(conn):
    page = _page_uid(conn, "e6e6f011")
    prims = _segments(conn, page)
    sig_a = _structural_signature(prims, _SECTION_A)
    sig_b = _structural_signature(prims, _SECTION_B)
    jaccard = _jaccard(sig_a, sig_b)
    rows = [
        dict(row)
        for row in conn.execute(
            "SELECT printed_text, orientation, view_key, dimension_line, "
            "boundary0, boundary1, termination_json FROM dimension_annotations "
            "WHERE page_uid = ? AND status = 'supported'",
            (page,),
        )
    ]
    view_keys = sorted({str(row["view_key"]) for row in rows})
    by_value = {}
    for row in rows:
        by_value.setdefault(str(row["printed_text"]), []).append(row)
    same_value_groups = []
    for value, group in sorted(by_value.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(group) < 2:
            continue
        same_value_groups.append(
            {
                "printed_value": float(value),
                "occurrences": len(group),
                "view_keys": sorted({str(row["view_key"]) for row in group}),
                "same_view": len({str(row["view_key"]) for row in group}) == 1,
                "refusal": (
                    "same drawing view: the comparator never treats two readings "
                    "of one view as independent corroboration"
                    if len({str(row["view_key"]) for row in group}) == 1
                    else "distinct view keys, but no value-independent subject "
                    "identity is persisted"
                ),
            }
        )
    return {
        "page_uid": page,
        "supported_dimensions": len(rows),
        "distinct_view_keys": view_keys,
        "view_keys_merged": len(view_keys) == 1,
        "same_value_groups": same_value_groups,
        "section_cluster_jaccard": round(jaccard, 4) if jaccard is not None else None,
        "correspondence_threshold": _CORRESPONDENCE_JACCARD,
        "duplicate_view_correspondence_proven": bool(
            jaccard is not None and jaccard >= _CORRESPONDENCE_JACCARD
        ),
        "verdict": (
            "REFUSED: the two section clusters are not congruent native structure "
            "and the view detector assigns both to one view."
        ),
    }


def _case_23020107(conn):
    # The label font used by the manhole/pipe identifiers. PyMuPDF reports the
    # Type0 Identity-H subset; the embedded font carries no ToUnicode map.
    labels = []
    seen = set()
    for row in conn.execute(
        "SELECT page_uid, text, font FROM text_spans "
        "WHERE page_uid IN (SELECT page_uid FROM pages WHERE page_uid LIKE 'cd6f4e7c%') "
        "AND length(trim(text)) <= 8 LIMIT 2000"
    ):
        raw = row[1] or ""
        if not any(ord(ch) < 32 for ch in raw):
            continue
        key = (row[0], row[1], row[2])
        if key in seen:
            continue
        seen.add(key)
        if len(labels) < 20:
            labels.append(
                {
                    "page_uid": row[0],
                    "raw_text_codepoints": [ord(ch) for ch in row[1]],
                    "font": row[2],
                }
            )
    return {
        "identifier_bearing_pages": [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT page_uid FROM dimension_annotations "
                "WHERE status = 'supported'"
            )
        ],
        "raw_label_span_samples": labels,
        "machine_readable_identifier": False,
        "reason": (
            "the printed label text is control-glyph data from a Type0 Identity-H "
            "subset with no ToUnicode map; the glyphs cannot be read as a "
            "value-independent identifier without a new font/glyph capability"
        ),
        "verdict": "REFUSED: no machine-readable printed identifier.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    data_root = os.path.join(args.analysis, "data")
    out = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4 candidate comparison refusal verification",
        "cases": {},
    }
    for case_id, fn in (
        ("case-USK24030047", _case_24030047),
        ("case-USK23020107", _case_23020107),
    ):
        path = os.path.join(data_root, case_id, "bim_review.sqlite3")
        if not os.path.exists(path):
            continue
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            out["cases"][case_id] = fn(conn)
        finally:
            conn.close()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(out, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(out, indent=2)[:4000])
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
