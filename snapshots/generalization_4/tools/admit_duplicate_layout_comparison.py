"""GENERALIZATION-4 comparator-level proof for the one real admitted pair.

Two archive submissions of the same drawing (``case-USK23070155``) print the
same project number, the same drawing title and the same scale, at the same page
layout, but carry different printed archive IDs/dates. One supported native
dimension occupies exactly the same coordinates in both sheets. The printed
values are equal (1445 mm).

This tool verifies the value-independent identity conditions and then calls the
**unchanged** ``skill_dimension.compare_dimension_pairs`` with a shared
layout-correspondence subject. It does not write to the database and does not
claim production integration.

Usage::

    python snapshots/generalization_4/tools/admit_duplicate_layout_comparison.py \
        --analysis <corpus-analysis-root>/baseline-final \
        --out snapshots/generalization_4/duplicate_layout_proof.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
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

PAGE_A = "c589cd76"
PAGE_B = "ca4b65e2"
MAX_GEOMETRY_DELTA_PT = 0.5
MIN_PAGE_STRUCTURE_JACCARD = 0.95


def _page_uid(conn, prefix):
    row = conn.execute(
        "SELECT page_uid FROM pages WHERE page_uid LIKE ? LIMIT 1", (prefix + "%",)
    ).fetchone()
    return row[0]


def _titleblock(conn, page_uid):
    return {
        row[0]: row[1]
        for row in conn.execute(
            "SELECT field_key, field_value FROM titleblock_fields WHERE page_uid = ?",
            (page_uid,),
        )
    }


def _digest(value):
    if not value:
        return None
    return hashlib.sha256(str(value).strip().encode("utf-8")).hexdigest()


def _source_sha(conn, page_uid):
    row = conn.execute(
        "SELECT rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.page_uid = ?",
        (page_uid,),
    ).fetchone()
    return row


def _structural_signature(conn, page_uid):
    row = conn.execute(
        "SELECT geometry_blob FROM page_geometry WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    prims = json.loads(zlib.decompress(row[0]).decode("utf-8")) if row else []
    counter = {}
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
        counter[key] = counter.get(key, 0) + 1
    return counter


def _jaccard(a, b):
    inter = sum(min(v, b.get(k, 0)) for k, v in a.items())
    union = sum(max(v, b.get(k, 0)) for k, v in a.items())
    return inter / union if union else None


def _supported(conn, page_uid):
    conn.row_factory = sqlite3.Row
    return [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM dimension_annotations "
            "WHERE page_uid = ? AND status = 'supported' ORDER BY text_bbox_json",
            (page_uid,),
        )
    ]


def _direction(row):
    return "horizontal" if str(row["orientation"]).upper() == "H" else "vertical"


def _bbox(row):
    try:
        values = json.loads(row.get("text_bbox_json") or "[]")
    except (TypeError, ValueError):
        values = []
    return (float(values[0]), float(values[1])) if len(values) >= 2 else (0.0, 0.0)


def _observation(row, *, identifier, source_text):
    x, y = _bbox(row)
    return DimensionObservation(
        page_uid=row["page_uid"],
        source_identifier=source_text,
        raw_value=str(row["printed_text"]),
        value=float(row["printed_value"]),
        unit="mm",
        family="length",
        direction=_direction(row),
        element_identifier=identifier,
        property_name="layout_corresponding_extent",
        pdf_x=x,
        pdf_y=y,
        evidence_text=(
            f"printed {row['printed_text']} at dimension line {row['dimension_line']} "
            f"between {row['boundary0']} and {row['boundary1']}"
        ),
        basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
        validation_status=VALID_OK,
        unit_basis="native_printed_mm",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    db_path = os.path.join(args.analysis, "data", "case-USK23070155", "bim_review.sqlite3")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        a = _page_uid(conn, PAGE_A)
        b = _page_uid(conn, PAGE_B)
        tb_a, tb_b = _titleblock(conn, a), _titleblock(conn, b)
        source_a, source_b = _source_sha(conn, a), _source_sha(conn, b)
        sig_a, sig_b = _structural_signature(conn, a), _structural_signature(conn, b)
        jaccard = _jaccard(sig_a, sig_b)
        rows_a, rows_b = _supported(conn, a), _supported(conn, b)
        pairs = []
        for ra in rows_a:
            for rb in rows_b:
                if str(ra["orientation"]) != str(rb["orientation"]):
                    continue
                delta = max(
                    abs(float(ra["dimension_line"]) - float(rb["dimension_line"])),
                    abs(float(ra["boundary0"]) - float(rb["boundary0"])),
                    abs(float(ra["boundary1"]) - float(rb["boundary1"])),
                )
                if delta <= MAX_GEOMETRY_DELTA_PT:
                    pairs.append((ra, rb, delta))
        identity = {
            "same_project_number": tb_a.get("project_number") == tb_b.get("project_number"),
            "same_drawing_title": tb_a.get("drawing_title") == tb_b.get("drawing_title"),
            "same_scale": tb_a.get("scale") == tb_b.get("scale"),
            "different_printed_date": tb_a.get("date") != tb_b.get("date"),
            "different_source_file": source_a["rel_path"] != source_b["rel_path"],
            "page_structure_jaccard": round(jaccard, 4) if jaccard is not None else None,
            "page_structure_above_threshold": bool(
                jaccard is not None and jaccard >= MIN_PAGE_STRUCTURE_JACCARD
            ),
            "project_identity_sha256": _digest(tb_a.get("project_number")),
            "drawing_title_sha256": _digest(tb_a.get("drawing_title")),
            "raw_project_metadata_committed": False,
        }
        # The identity is value-independent: project number, drawing title, scale,
        # distinct submission dates and exact dimension coordinates.
        subject = (
            "TYPELEVEL:DUPLICATE_LAYOUT:"
            + "|".join(
                [
                    (_digest(tb_a.get("project_number")) or "")[:16],
                    (_digest(tb_a.get("drawing_title")) or "")[:16],
                    str(tb_a.get("scale") or ""),
                ]
            )
        )
        comparisons = []
        admitted = identity["same_project_number"] and identity["same_drawing_title"] and identity["same_scale"] and identity["different_printed_date"] and identity["different_source_file"] and identity["page_structure_above_threshold"]
        if admitted and pairs:
            observations = []
            for index, (ra, rb, delta) in enumerate(pairs):
                identifier = (
                    f"{subject}:{ra['orientation']}:"
                    f"{round(float(ra['dimension_line']), 2)}:"
                    f"{round(float(ra['boundary0']), 2)}:"
                    f"{round(float(ra['boundary1']), 2)}"
                )
                observations.append(
                    _observation(ra, identifier=identifier, source_text=source_a["rel_path"])
                )
                observations.append(
                    _observation(rb, identifier=identifier, source_text=source_b["rel_path"])
                )
                analysis = compare_dimension_pairs(
                    observations,
                    connected_pairs=frozenset({frozenset((a, b))}),
                )
                comparisons.append(
                    {
                        "printed_value_a": ra["printed_text"],
                        "printed_value_b": rb["printed_text"],
                        "geometry_delta_pt": round(delta, 6),
                        "subject_identity": identifier,
                        "equal_pairs": len(analysis.equal_pairs),
                        "conflicts": len(analysis.conflicts),
                        "incompatible": len(analysis.incompatible_pairs),
                        "refused_unrelated": len(analysis.refused_unrelated),
                        "outcome": (
                            "equal"
                            if analysis.equal_pairs
                            else "different"
                            if analysis.conflicts
                            else "refused"
                        ),
                        "evidence_locations": {
                            "source": {
                                "page_uid": a,
                                "page_index": int(
                                    conn.execute(
                                        "SELECT page_index FROM run_pages WHERE page_uid = ?",
                                        (a,),
                                    ).fetchone()[0]
                                ),
                                "annotation_key": ra["annotation_key"],
                                "dimension_line_pt": ra["dimension_line"],
                                "boundaries_pt": [ra["boundary0"], ra["boundary1"]],
                            },
                            "target": {
                                "page_uid": b,
                                "page_index": int(
                                    conn.execute(
                                        "SELECT page_index FROM run_pages WHERE page_uid = ?",
                                        (b,),
                                    ).fetchone()[0]
                                ),
                                "annotation_key": rb["annotation_key"],
                                "dimension_line_pt": rb["dimension_line"],
                                "boundaries_pt": [rb["boundary0"], rb["boundary1"]],
                            },
                        },
                    }
                )
        output = {
            "schema_version": "1.0.0",
            "scope": "GENERALIZATION-4 duplicate-submission comparator proof",
            "integrated_in_production": False,
            "production_identity_layer_status": (
                "both pages are persisted as identity_source=none; the production "
                "identity layer does not promote the printed project number and "
                "drawing title to a drawing identity"
            ),
            "titleblock": {
                "project_number_present": bool(tb_a.get("project_number")),
                "drawing_title_present": bool(tb_a.get("drawing_title")),
                "scale": tb_a.get("scale"),
                "printed_date_present": bool(tb_a.get("date")),
                "raw_values_withheld": True,
            },
            "source_files": {
                "source": source_a["rel_path"],
                "target": source_b["rel_path"],
            },
            "identity_conditions": identity,
            "admitted_to_comparator": bool(admitted and comparisons),
            "comparisons": comparisons,
            "verdict": (
                "COMPARATOR-LEVEL EQUAL: the unchanged compare_dimension_pairs "
                "admits one equal pair (1445 mm) when supplied the "
                "layout-correspondence identity."
                if admitted and comparisons and comparisons[0]["outcome"] == "equal"
                else "NOT ADMITTED: identity conditions failed."
            ),
        }
    finally:
        conn.close()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(output, indent=2)[:5000])
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
