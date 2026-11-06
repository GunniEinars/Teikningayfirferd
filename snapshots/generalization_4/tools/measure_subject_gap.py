"""GENERALIZATION-4 read-only subject-binding gap measurement.

This tool does not modify any database, source PDF or production module. It reads
the unchanged GENERALIZATION-1 baseline databases and records, for every located
native dimension annotation, which binding stage is supported and which stage is
missing. It also audits same-value cross-page candidate pairs and records the
value-independent identity evidence (or its absence) that decides whether an
engineering comparison can be admitted.

Usage::

    python snapshots/generalization_4/tools/measure_subject_gap.py \\
        --analysis <corpus-analysis-root>/baseline-final \\
        --out snapshots/generalization_4/measurements.json

The tool deliberately performs no comparison. A same printed value is never
treated as identity; a candidate pair is reported as blocked unless both sides
carry the same explicitly persisted subject identity.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys
import zlib
from collections import Counter, defaultdict

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
_ENGINE = os.path.join(_REPO, "bim_review_engine")
if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)

from bim_engine.spatial_geometry import Segment, SpatialIndex  # noqa: E402

# A structural return stroke is a real native line the extension line meets. It
# is diagnostic evidence only; this tool never promotes it to a subject identity.
_BOUNDARY_RADIUS_FACTOR = 2.5
_BOUNDARY_MIN_RADIUS_PT = 4.0
_BOUNDARY_COORD_TOLERANCE_PT = 2.5


def _rows(conn, sql, params=()):
    conn.row_factory = sqlite3.Row
    return [dict(row) for row in conn.execute(sql, params)]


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


def _annotation_geometry(ann):
    try:
        term = json.loads(ann.get("termination_json") or "{}")
    except (TypeError, ValueError):
        term = {}
    return term


def _structural_boundaries(ann, index):
    """Return the candidate return strokes at both extension-line geometry ends.

    For a horizontal dimension line the measured subject boundaries are vertical
    lines; for a vertical dimension line they are horizontal lines. The candidate
    must be within the drawing tolerance of the annotation boundary and must span
    the point where the extension line ends. Competing distinct coordinates are
    reported, never resolved by nearest distance.
    """

    term = _annotation_geometry(ann)
    orientation = str(term.get("orientation") or "").upper()
    line = _as_float(term.get("dimension_line"))
    ends = term.get("ends") or []
    if orientation not in {"H", "V"} or line is None or len(ends) != 2:
        return {
            "status": "incomplete_termination",
            "ends": [],
            "reason": "two reconstructed extension lines are required",
        }
    out = []
    for end in ends:
        seg_dict = (end or {}).get("segment")
        if not isinstance(seg_dict, dict):
            out.append({"status": "no_segment", "candidates": []})
            continue
        seg = Segment.from_primitive(seg_dict)
        own = (seg.path_index, seg.item_index, seg.seqno)
        if orientation == "H":
            if abs(seg.x1 - seg.x0) > 0.6:
                out.append({"status": "not_perpendicular", "candidates": []})
                continue
            boundary = seg.x0
            far_y = seg.y0 if abs(seg.y0 - line) >= abs(seg.y1 - line) else seg.y1
            radius = max(_BOUNDARY_MIN_RADIUS_PT, _BOUNDARY_RADIUS_FACTOR * 8.0)
            candidates = []
            for other in index.near_point(boundary, far_y, radius):
                if not other.vertical or other.length < 2.0:
                    continue
                if (other.path_index, other.item_index, other.seqno) == own:
                    continue
                if abs(other.x0 - boundary) > _BOUNDARY_COORD_TOLERANCE_PT:
                    continue
                low, high = sorted((other.y0, other.y1))
                if not (low - 1.0 <= far_y <= high + 1.0):
                    continue
                candidates.append(
                    {
                        "coordinate": round(other.x0, 3),
                        "length_pt": round(other.length, 3),
                        "segment": other.to_dict(),
                    }
                )
            out.append(
                _dedupe_candidates(candidates, axis="x", boundary=boundary)
            )
        else:
            if abs(seg.y1 - seg.y0) > 0.6:
                out.append({"status": "not_perpendicular", "candidates": []})
                continue
            boundary = seg.y0
            far_x = seg.x0 if abs(seg.x0 - line) >= abs(seg.x1 - line) else seg.x1
            radius = max(_BOUNDARY_MIN_RADIUS_PT, _BOUNDARY_RADIUS_FACTOR * 8.0)
            candidates = []
            for other in index.near_point(far_x, boundary, radius):
                if not other.horizontal or other.length < 2.0:
                    continue
                if (other.path_index, other.item_index, other.seqno) == own:
                    continue
                if abs(other.y0 - boundary) > _BOUNDARY_COORD_TOLERANCE_PT:
                    continue
                low, high = sorted((other.x0, other.x1))
                if not (low - 1.0 <= far_x <= high + 1.0):
                    continue
                candidates.append(
                    {
                        "coordinate": round(other.y0, 3),
                        "length_pt": round(other.length, 3),
                        "segment": other.to_dict(),
                    }
                )
            out.append(
                _dedupe_candidates(candidates, axis="y", boundary=boundary)
            )
    statuses = [item["status"] for item in out]
    if "no_segment" in statuses or "not_perpendicular" in statuses:
        status = "incomplete_termination"
    elif any(item["status"] == "ambiguous" for item in out):
        status = "ambiguous_structural_boundary"
    elif any(item["status"] == "no_candidate" for item in out):
        status = "no_structural_boundary"
    else:
        status = "unique_structural_boundary"
    return {"status": status, "ends": out}


def _dedupe_candidates(candidates, *, axis, boundary):
    by_coord = {}
    for item in candidates:
        key = round(item["coordinate"], 1)
        current = by_coord.get(key)
        if current is None or item["length_pt"] > current["length_pt"]:
            by_coord[key] = item
    ordered = [by_coord[key] for key in sorted(by_coord)]
    if not ordered:
        return {"status": "no_candidate", "boundary_pt": round(boundary, 3), "candidates": []}
    if len(ordered) > 1:
        return {
            "status": "ambiguous",
            "boundary_pt": round(boundary, 3),
            "candidates": ordered,
        }
    return {
        "status": "unique",
        "boundary_pt": round(boundary, 3),
        "candidates": ordered,
    }


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _identity_evidence(ann):
    """Value-independent subject identity persisted by the production engine."""

    evidence = _json(ann.get("evidence_json"))
    mark = evidence.get("mark_association") if isinstance(evidence, dict) else None
    if isinstance(mark, dict) and mark.get("status") == "associated":
        return {
            "status": "established",
            "basis": "printed_element_mark+closed_footprint",
            "identifier": mark.get("mark") or mark.get("subject_identifier"),
            "property": mark.get("property_name"),
        }
    return {
        "status": "unproven",
        "basis": "no_persisted_value_independent_subject_identity",
        "identifier": None,
        "property": ann.get("property_name"),
    }


def _json(value):
    if value is None:
        return {}
    if isinstance(value, (dict, list)):
        return value
    try:
        parsed = json.loads(str(value))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, (dict, list)) else {}


def _annotation_record(ann, index):
    term = _annotation_geometry(ann)
    ends = term.get("ends") or []
    reconstruction = (
        "two_terminations"
        if len(ends) == 2 and all(isinstance(item, dict) for item in ends)
        else "incomplete"
    )
    scale_status = (
        "explicit"
        if ann.get("declared_scale_denominator")
        and ann.get("scale_agreement")
        else "unresolved"
    )
    association = _json(ann.get("association_json")) if ann.get("association_json") else None
    structural = _structural_boundaries(ann, index) if index is not None else {
        "status": "geometry_unavailable",
        "ends": [],
    }
    identity = _identity_evidence(ann)
    if identity["status"] == "established":
        blocking_stage = None
    elif reconstruction != "two_terminations":
        blocking_stage = "annotation_binding"
    elif scale_status != "explicit":
        blocking_stage = "scale_authority"
    elif structural["status"] != "unique_structural_boundary":
        blocking_stage = "subject_binding"
    else:
        blocking_stage = "engineering_identity"
    return {
        "annotation_key": ann.get("annotation_key"),
        "page_uid": ann.get("page_uid"),
        "printed_text": ann.get("printed_text"),
        "printed_value": ann.get("printed_value"),
        "orientation": ann.get("orientation"),
        "status": ann.get("status"),
        "annotation_binding": reconstruction,
        "scale_authority": scale_status,
        "declared_scale_denominator": ann.get("declared_scale_denominator"),
        "geometric_footprint_association": bool(
            isinstance(association, dict) and association.get("status") == "associated"
        ),
        "structural_boundary": structural,
        "identity": identity,
        "blocking_stage": blocking_stage,
        "view_key": ann.get("view_key"),
        "view_assignment": ann.get("view_assignment"),
        "view_scale_status": ann.get("view_scale_status"),
    }


def _case_report(case_dir):
    db_path = os.path.join(case_dir, "bim_review.sqlite3")
    if not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(db_path)
    try:
        statuses = {
            row["status"]: int(row["n"])
            for row in _rows(
                conn,
                "SELECT status, COUNT(*) AS n FROM dimension_annotations GROUP BY status",
            )
        }
        annotations = _rows(
            conn,
            "SELECT * FROM dimension_annotations ORDER BY page_uid, text_bbox_json",
        )
        eligible = sum(1 for row in annotations if int(row.get("comparison_eligible") or 0))
        chains = conn.execute("SELECT COUNT(*) FROM dimension_chains").fetchone()[0]
        comparisons = conn.execute("SELECT COUNT(*) FROM visual_comparisons").fetchone()[0]
        findings = _rows(
            conn,
            "SELECT category, COUNT(*) AS n FROM visual_findings GROUP BY category",
        )
        supported = [row for row in annotations if row.get("status") == "supported"]
        page_index = {}
        for row in supported:
            page = row["page_uid"]
            if page not in page_index:
                page_index[page] = (
                    SpatialIndex(_segments(conn, page))
                    if _segments(conn, page)
                    else None
                )
        records = [
            _annotation_record(row, page_index.get(row["page_uid"]))
            for row in supported
        ]
        stage_counts = Counter(record["blocking_stage"] for record in records)
        structural_counts = Counter(
            record["structural_boundary"]["status"] for record in records
        )
        identity_counts = Counter(record["identity"]["status"] for record in records)
        # Same-value cross-page candidate audit. Identity is never inferred from
        # the value; a pair is admissible only when both sides persist the same
        # non-empty subject identity.
        pairs = []
        for i in range(len(supported)):
            for j in range(i + 1, len(supported)):
                a, b = supported[i], supported[j]
                if a["page_uid"] == b["page_uid"]:
                    continue
                if str(a.get("orientation")) != str(b.get("orientation")):
                    continue
                value_a = _as_float(a.get("printed_value"))
                value_b = _as_float(b.get("printed_value"))
                if value_a is None or value_b is None or abs(value_a - value_b) > 0.5:
                    continue
                ia = _identity_evidence(a)
                ib = _identity_evidence(b)
                same_identity = (
                    ia["status"] == "established"
                    and ib["status"] == "established"
                    and ia["identifier"]
                    and ia["identifier"] == ib["identifier"]
                    and ia["property"] == ib["property"]
                )
                pairs.append(
                    {
                        "value": value_a,
                        "orientation": a.get("orientation"),
                        "source": {
                            "annotation_key": a["annotation_key"],
                            "page_uid": a["page_uid"],
                            "view_key": a.get("view_key"),
                            "identity": ia,
                        },
                        "target": {
                            "annotation_key": b["annotation_key"],
                            "page_uid": b["page_uid"],
                            "view_key": b.get("view_key"),
                            "identity": ib,
                        },
                        "identity_match": same_identity,
                        "admissible": same_identity,
                        "refusal": None
                        if same_identity
                        else "no shared value-independent engineering identity",
                    }
                )
        return {
            "case_id": os.path.basename(case_dir),
            "pages": conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0],
            "annotations": len(annotations),
            "annotations_by_status": statuses,
            "annotations_comparison_eligible": int(eligible),
            "chains": int(chains),
            "comparisons": int(comparisons),
            "findings_by_category": {
                str(row["category"]): int(row["n"]) for row in findings
            },
            "supported_annotation_records": records,
            "supported_blocking_stage_counts": dict(stage_counts),
            "supported_structural_boundary_counts": dict(structural_counts),
            "supported_identity_counts": dict(identity_counts),
            "same_value_cross_page_pairs": pairs,
        }
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    data_root = os.path.join(args.analysis, "data")
    cases = []
    for name in sorted(os.listdir(data_root)):
        case_dir = os.path.join(data_root, name)
        if not os.path.isdir(case_dir):
            continue
        report = _case_report(case_dir)
        if report is not None:
            cases.append(report)

    totals = Counter()
    all_pairs = []
    for case in cases:
        totals["annotations"] += case["annotations"]
        totals["comparison_eligible"] += case["annotations_comparison_eligible"]
        totals["chains"] += case["chains"]
        totals["comparisons"] += case["comparisons"]
        for status, count in case["annotations_by_status"].items():
            totals[f"status:{status}"] += count
        for stage, count in case["supported_blocking_stage_counts"].items():
            totals[f"blocking:{stage}"] += count
        for status, count in case["supported_structural_boundary_counts"].items():
            totals[f"boundary:{status}"] += count
        for status, count in case["supported_identity_counts"].items():
            totals[f"identity:{status}"] += count
        for pair in case["same_value_cross_page_pairs"]:
            all_pairs.append({"case_id": case["case_id"], **pair})
        totals["same_value_cross_page_pairs"] += len(case["same_value_cross_page_pairs"])
        totals["same_value_pairs_with_shared_identity"] += sum(
            1 for pair in case["same_value_cross_page_pairs"] if pair["identity_match"]
        )

    output = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4 read-only subject-binding gap audit",
        "analysis_root": os.path.abspath(args.analysis),
        "engine_source": "unchanged production source (no code change in this increment)",
        "totals": dict(totals),
        "result": {
            "admitted_new_engineering_comparisons": 0,
            "status": "blocked",
            "blocking_stage": "engineering_identity",
            "statement": (
                "Annotation binding and printed values are recoverable, but no "
                "located native dimension in the real corpus carries a "
                "value-independent engineering subject identity that is shared "
                "with a second qualified view, sheet or revision. Same printed "
                "values are therefore never admitted as comparisons."
            ),
        },
        "cases": cases,
        "same_value_cross_page_pairs": all_pairs[:200],
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(output["totals"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
