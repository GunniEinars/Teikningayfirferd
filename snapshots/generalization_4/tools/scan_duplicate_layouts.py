"""GENERALIZATION-4 scan for duplicate-submission layout correspondences.

A duplicate-submission correspondence is admitted only when two distinct source
PDF pages have the same printed project number, the same printed drawing title,
the same scale, different printed dates and a page-structure Jaccard at or above
0.95. A dimension pair is then formed only when the dimension line and both
boundaries are at identical stored coordinates (<=0.5 pt). The printed value is
never part of the identity. The unchanged comparator decides equal/different.

This tool is read-only. It writes no database rows and does not integrate the
correspondence into the running application.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import zlib

_HERE = os.path.dirname(os.path.abspath(__file__))
_ENGINE = os.path.abspath(os.path.join(_HERE, "..", "..", "..", "bim_review_engine"))
if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)

from bim_engine.skill_dimension import (  # noqa: E402
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    DimensionObservation,
    VALID_OK,
    compare_dimension_pairs,
)

MAX_GEOMETRY_DELTA_PT = 0.5
MIN_PAGE_STRUCTURE_JACCARD = 0.95


def _sig(conn, page_uid):
    row = conn.execute(
        "SELECT geometry_blob FROM page_geometry WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    prims = json.loads(zlib.decompress(row[0]).decode("utf-8")) if row else []
    out = {}
    for prim in prims:
        if prim.get("k") != "s":
            continue
        key = (
            round(float(prim["x0"]), 1),
            round(float(prim["y0"]), 1),
            round(float(prim["x1"]), 1),
            round(float(prim["y1"]), 1),
            round(float(prim.get("w") or 0.0), 2),
        )
        out[key] = out.get(key, 0) + 1
    return out


def _jaccard(a, b):
    inter = sum(min(v, b.get(k, 0)) for k, v in a.items())
    union = sum(max(v, b.get(k, 0)) for k, v in a.items())
    return inter / union if union else None


def _digest(value):
    if not value:
        return None
    return hashlib.sha256(str(value).strip().encode("utf-8")).hexdigest()


def _tb(conn, page_uid):
    return {
        row[0]: row[1]
        for row in conn.execute(
            "SELECT field_key, field_value FROM titleblock_fields WHERE page_uid = ?",
            (page_uid,),
        )
    }


def _rel(conn, page_uid):
    row = conn.execute(
        "SELECT rf.rel_path, rp.page_index FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.page_uid = ?",
        (page_uid,),
    ).fetchone()
    return row


def _bbox(row):
    try:
        values = json.loads(row["text_bbox_json"] or "[]")
    except (TypeError, ValueError):
        values = []
    return (float(values[0]), float(values[1])) if len(values) >= 2 else (0.0, 0.0)


def _obs(row, *, identifier, source_text):
    x, y = _bbox(row)
    return DimensionObservation(
        page_uid=row["page_uid"],
        source_identifier=source_text,
        raw_value=str(row["printed_text"]),
        value=float(row["printed_value"]),
        unit="mm",
        family="length",
        direction="horizontal" if str(row["orientation"]).upper() == "H" else "vertical",
        element_identifier=identifier,
        property_name="layout_corresponding_extent",
        pdf_x=x,
        pdf_y=y,
        evidence_text=(
            f"printed {row['printed_text']} at line {row['dimension_line']} "
            f"between {row['boundary0']} and {row['boundary1']}"
        ),
        basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
        validation_status=VALID_OK,
        unit_basis="native_printed_mm",
    )


def _case(conn):
    rows = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM dimension_annotations WHERE status = 'supported' "
            "ORDER BY page_uid, text_bbox_json"
        )
    ]
    sig_cache, tb_cache, rel_cache = {}, {}, {}
    results = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            if a["page_uid"] == b["page_uid"]:
                continue
            if str(a["orientation"]) != str(b["orientation"]):
                continue
            if abs(float(a["printed_value"]) - float(b["printed_value"])) > 0.5:
                continue
            if a["dimension_line"] is None or b["dimension_line"] is None:
                continue
            delta = max(
                abs(float(a["dimension_line"]) - float(b["dimension_line"])),
                abs(float(a["boundary0"]) - float(b["boundary0"])),
                abs(float(a["boundary1"]) - float(b["boundary1"])),
            )
            if delta > MAX_GEOMETRY_DELTA_PT:
                continue
            pa, pb = a["page_uid"], b["page_uid"]
            for page in (pa, pb):
                if page not in sig_cache:
                    sig_cache[page] = _sig(conn, page)
                    tb_cache[page] = _tb(conn, page)
                    rel_cache[page] = _rel(conn, page)
            tba, tbb = tb_cache[pa], tb_cache[pb]
            rel_a, rel_b = rel_cache[pa], rel_cache[pb]
            if rel_a is None or rel_b is None:
                continue
            if rel_a["rel_path"] == rel_b["rel_path"]:
                continue
            if not (
                tba.get("project_number")
                and tba.get("project_number") == tbb.get("project_number")
                and tba.get("drawing_title")
                and tba.get("drawing_title") == tbb.get("drawing_title")
                and tba.get("scale")
                and tba.get("scale") == tbb.get("scale")
                and tba.get("date") != tbb.get("date")
            ):
                continue
            jaccard = _jaccard(sig_cache[pa], sig_cache[pb])
            if jaccard is None or jaccard < MIN_PAGE_STRUCTURE_JACCARD:
                continue
            identifier = (
                "TYPELEVEL:DUPLICATE_LAYOUT:"
                + "|".join(
                    [
                        (_digest(tba.get("project_number")) or "")[:16],
                        (_digest(tba.get("drawing_title")) or "")[:16],
                        str(tba.get("scale")),
                        str(a["orientation"]),
                        f"{round(float(a['dimension_line']), 2)}",
                        f"{round(float(a['boundary0']), 2)}",
                        f"{round(float(a['boundary1']), 2)}",
                    ]
                )
            )
            analysis = compare_dimension_pairs(
                [
                    _obs(a, identifier=identifier, source_text=rel_a["rel_path"]),
                    _obs(b, identifier=identifier, source_text=rel_b["rel_path"]),
                ],
                connected_pairs=frozenset({frozenset((pa, pb))}),
            )
            results.append(
                {
                    "source": {
                        "page_uid": pa,
                        "page_index": rel_a["page_index"],
                        "file": rel_a["rel_path"],
                        "annotation_key": a["annotation_key"],
                        "printed_value": a["printed_text"],
                    },
                    "target": {
                        "page_uid": pb,
                        "page_index": rel_b["page_index"],
                        "file": rel_b["rel_path"],
                        "annotation_key": b["annotation_key"],
                        "printed_value": b["printed_text"],
                    },
                    "identity": {
                        "project_identity_sha256": _digest(tba.get("project_number")),
                        "drawing_title_sha256": _digest(tba.get("drawing_title")),
                        "scale": tba.get("scale"),
                        "printed_dates_differ": tba.get("date") != tbb.get("date"),
                        "page_structure_jaccard": round(jaccard, 4),
                        "geometry_delta_pt": round(delta, 6),
                        "raw_project_metadata_committed": False,
                    },
                    "subject_identity": identifier,
                    "outcome": (
                        "equal"
                        if analysis.equal_pairs
                        else "different"
                        if analysis.conflicts
                        else "refused"
                    ),
                    "equal_pairs": len(analysis.equal_pairs),
                    "conflicts": len(analysis.conflicts),
                }
            )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    data_root = os.path.join(args.analysis, "data")
    all_results = []
    for name in sorted(os.listdir(data_root)):
        path = os.path.join(data_root, name, "bim_review.sqlite3")
        if not os.path.exists(path):
            continue
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            for item in _case(conn):
                all_results.append({"case_id": name, **item})
        finally:
            conn.close()
    output = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4 duplicate-submission layout scan",
        "integrated_in_production": False,
        "conditions": {
            "same_printed_project_number": True,
            "same_printed_drawing_title": True,
            "same_scale": True,
            "different_printed_date": True,
            "different_source_file": True,
            "page_structure_jaccard_min": MIN_PAGE_STRUCTURE_JACCARD,
            "dimension_geometry_delta_max_pt": MAX_GEOMETRY_DELTA_PT,
            "printed_value_used_for_identity": False,
        },
        "admitted": [item for item in all_results if item["outcome"] in ("equal", "different")],
        "summary": {
            "admitted_equal": sum(1 for item in all_results if item["outcome"] == "equal"),
            "admitted_different": sum(1 for item in all_results if item["outcome"] == "different"),
            "cases": sorted({item["case_id"] for item in all_results}),
        },
        "all_pairs": all_results,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(output["summary"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
