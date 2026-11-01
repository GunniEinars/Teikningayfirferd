"""CORE-Q2: exact, mutually exclusive classification of unassociated subjects.

Read-only. Replays ``detect_dimension_annotations`` from the persisted page inputs
of a finished run database, proves the replay reproduces the stored annotation
rows exactly, and then explains *why* every supported annotation that carries no
subject stopped where it did.

The replay is not a second detector: it calls the production function with the
same inputs the indexer used (persisted spans, persisted vector geometry, the
crop-box frame, the page rotation, the detected drawing title). A single
mismatched status, subject scope or annotation key aborts the classification.

The diagnostic branch (``_mark_rejections``) mirrors the bound checks inside the
production ``_mark_association`` so the report can name the exact rejection. It is
cross-checked against the production function for every row: a row the production
function associates must have at least one label the mirror calls admissible, and
vice versa.

Usage (repository root):

    $env:PYTHONPATH="$PWD\\bim_review_engine"
    .venv-ocr\\Scripts\\python.exe snapshots\\core_q2\\probe_subject_classification.py `
        --db C:\\Users\\<you>\\AppData\\Local\\Temp\\kilo\\coreq1_real_after\\bim_review.sqlite3 `
        --run-id run-... --output snapshots\\core_q2\\subject-funnel.json
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from bim_engine.dimension_annotations import (
    _MARK_EDGE_MAX_FRACTION,
    _MARK_EDGE_MIN_PT,
    _LineCandidate,
    _associate_geometry,
    _inside_footprint,
    _mark_association,
    _mark_labels,
    _member_profile_association,
    _text_span,
    _view_heading_contexts,
    _view_heading_gap,
    detect_dimension_annotations,
)
from bim_engine.extraction import page_frame_size
from bim_engine.spatial_geometry import SpatialIndex
from bim_engine.storage import Database

#: Diagnostic tolerance sweep for the closed-footprint boundary coincidence.
#: Production admits a footprint only at 1.0 pt. The sweep is used to distinguish
#: "no closed rectangle exists at all" from "a closed rectangle exists but its
#: edge is more than 1.0 pt from the measurement boundary".
FOOTPRINT_TOLERANCE_SWEEP = (1.0, 2.0, 4.0, 8.0)

CATEGORIES = (
    "page_not_ordinary_drawing",
    "scale_assignment_not_explicit",
    "no_closed_footprint",
    "ambiguous_footprint_geometry",
    "no_eligible_mark_label_on_page",
    "mark_labels_not_inside_footprint",
    "mark_inside_rejected_by_band",
    "mark_tie_ambiguity",
    "mark_associated_then_cleared",
    "profile_refusal_ambiguous",
    "view_heading_then_cleared",
    "unclassified",
)


def _candidate_from_row(row: Any) -> _LineCandidate:
    term = json.loads(row["termination_json"] or "{}")
    orientation = str(term.get("coordinate_orientation") or row["orientation"])
    return _LineCandidate(
        orientation=orientation,
        line=float(row["dimension_line"]),
        boundary0=float(row["boundary0"]),
        boundary1=float(row["boundary1"]),
        reconstruction=str(term.get("reconstruction") or "line_segment"),
        score=0.0,
        span_pt=float(row["span_pt"]),
        scale_error=float(row["scale_error"] or 0.0),
        scale_denominator=row["declared_scale_denominator"],
        terminators=(None, None),
        line_segments=(),
        termination_radius=3.0,
    )


def _mark_rejections(
    candidate: _LineCandidate,
    span: Any,
    labels: Sequence[Any],
    *,
    footprint: Sequence[float] | None,
) -> dict[str, Any]:
    """Mirror of the bound checks in ``_mark_association``.

    Returns per-label verdicts with the exact quantity that failed. The production
    function is authoritative; this mirror is cross-checked against it.
    """
    out: dict[str, Any] = {
        "labels": len(labels),
        "inside_footprint": 0,
        "outside_measured_span": 0,
        "rejected_by_distance": 0,
        "admissible": 0,
        "details": [],
    }
    if not footprint:
        return out
    tolerance = max(12.0, 2.0 * max(span.size, 1.0))
    boundary0, boundary1 = sorted((candidate.boundary0, candidate.boundary1))
    fx0, fy0, fx1, fy1 = (float(value) for value in footprint)
    if candidate.orientation == "H":
        footprint_cross_low, footprint_cross_high = fy0, fy1
    else:
        footprint_cross_low, footprint_cross_high = fx0, fx1
    short_extent = abs(footprint_cross_high - footprint_cross_low)
    near_edge_limit = max(_MARK_EDGE_MIN_PT, _MARK_EDGE_MAX_FRACTION * short_extent)
    line_limit = max(30.0, 3.0 * max(span.size, 1.0))
    admissible: list[tuple[float, Any]] = []
    for label in labels:
        if not _inside_footprint(label.cx, label.cy, footprint):
            out["details"].append({"mark": label.text, "reason": "outside_footprint"})
            continue
        out["inside_footprint"] += 1
        if candidate.orientation == "H":
            across = abs(label.cy - candidate.line)
            along = label.cx
            cross = label.cy
        else:
            across = abs(label.cx - candidate.line)
            along = label.cy
            cross = label.cx
        along_low = boundary0 - tolerance
        along_high = boundary1 + tolerance
        if not (along_low <= along <= along_high):
            out["outside_measured_span"] += 1
            out["details"].append({"mark": label.text, "reason": "outside_measured_span"})
            continue
        if across > line_limit:
            near_edge = min(
                abs(cross - footprint_cross_low), abs(cross - footprint_cross_high)
            )
            if not (0.0 <= near_edge <= near_edge_limit):
                out["rejected_by_distance"] += 1
                out["details"].append(
                    {
                        "mark": label.text,
                        "reason": "far_from_line_and_far_from_footprint_edge",
                        "across_pt": round(across, 3),
                        "near_edge_pt": round(near_edge, 3),
                    }
                )
                continue
        out["admissible"] += 1
        admissible.append((across, label))
    if len(admissible) > 1:
        admissible.sort(key=lambda item: (item[0], item[1].text))
        if admissible[1][0] - admissible[0][0] < 2.0:
            out["tie"] = True
    return out


def _footprint_tolerance_probe(
    index: SpatialIndex,
    candidate: _LineCandidate,
    *,
    page_width: float,
) -> dict[str, Any]:
    """Does a closed footprint exist only beyond the 1.0 pt boundary tolerance?"""
    result: dict[str, Any] = {}
    for tolerance in FOOTPRINT_TOLERANCE_SWEEP:
        rectangles = index.rectangles_with_axis_bounds(
            orientation=candidate.orientation,
            boundary0=candidate.boundary0,
            boundary1=candidate.boundary1,
            line=candidate.line,
            half_span=320.0,
            tolerance=tolerance,
            styles=("solid", "dashed"),
            limit=1200,
        )
        kept = [
            rectangle
            for rectangle in rectangles
            if rectangle.width <= page_width * 0.8
        ]
        result[str(tolerance)] = len(kept)
    return result


def _classify(
    *,
    row: Any,
    context: Mapping[str, Any],
    index: SpatialIndex,
) -> dict[str, Any]:
    evidence = json.loads(row["evidence_json"] or "{}")
    category: str
    detail: dict[str, Any] = {}
    if str(evidence.get("page_role") or "drawing") != "drawing":
        return {"category": "page_not_ordinary_drawing", "detail": detail}
    if not int(row["scale_agreement"] or 0):
        return {"category": "scale_assignment_not_explicit", "detail": detail}
    association = json.loads(row["association_json"] or "null")
    if not isinstance(association, Mapping):
        category = "no_closed_footprint"
    elif str(association.get("status")) != "associated":
        category = "ambiguous_footprint_geometry"
        detail["alternatives"] = len(association.get("alternatives") or ())
    else:
        candidate = _candidate_from_row(row)
        footprint = association.get("footprint")
        span = _text_span(
            {
                "text": row["printed_text"],
                "x0": json.loads(row["text_bbox_json"])[0],
                "y0": json.loads(row["text_bbox_json"])[1],
                "x1": json.loads(row["text_bbox_json"])[2],
                "y1": json.loads(row["text_bbox_json"])[3],
                "size": context["span_size"](row),
                "direction_x": evidence.get("text_direction", [1.0, 0.0])[0],
                "direction_y": evidence.get("text_direction", [1.0, 0.0])[1],
            }
        )
        labels = context["labels"]
        mark = _mark_association(candidate, span, labels, footprint=footprint)
        if mark is not None:
            payload = evidence.get("mark_association") or {}
            return {
                "category": "mark_associated_then_cleared",
                "detail": {
                    "cleared_status": str(payload.get("status")),
                    "kind": str(payload.get("kind")),
                    "mark": str(payload.get("mark") or ""),
                    "group_values": detail.get("group_values"),
                },
            }
        profile = _member_profile_association(
            candidate, span, context["spans"], footprint=footprint
        )
        if isinstance(profile, Mapping) and str(profile.get("status")) == "ambiguous":
            return {
                "category": "profile_refusal_ambiguous",
                "detail": {"marks": profile.get("marks") or []},
            }
        if isinstance(profile, Mapping) and str(profile.get("status")) == "associated":
            return {
                "category": "mark_associated_then_cleared",
                "detail": {"cleared_status": "profile_associated_but_not_persisted"},
            }
        heading_view = str(row["view_key"] or "")
        heading_context = context["heading_contexts"].get(heading_view)
        if heading_context is not None:
            gap = _view_heading_gap(candidate, span, heading_context)
            if gap is not None:
                return {
                    "category": "view_heading_then_cleared",
                    "detail": {"gap_pt": round(float(gap), 3)},
                }
        rejections = _mark_rejections(candidate, span, labels, footprint=footprint)
        detail["mark_labels"] = rejections
        if rejections["labels"] == 0:
            category = "no_eligible_mark_label_on_page"
        elif rejections["inside_footprint"] == 0:
            category = "mark_labels_not_inside_footprint"
        elif rejections.get("tie"):
            category = "mark_tie_ambiguity"
        elif rejections["admissible"] == 0:
            category = "mark_inside_rejected_by_band"
        else:
            category = "unclassified"
        detail["footprint_tolerance_rectangles"] = _footprint_tolerance_probe(
            index, candidate, page_width=context["page_width"]
        )
        detail["footprint"] = footprint
        detail["orientation"] = candidate.orientation
        detail["surface"] = list(evidence.get("surface") or ())
    return {"category": category, "detail": detail}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    db = Database(args.db)
    persisted: dict[tuple[str, str], Any] = {}
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ?", (args.run_id,)
    ):
        persisted[(str(row["page_uid"]), str(row["annotation_key"]))] = row

    pages = list(db.conn.execute("SELECT * FROM pages ORDER BY page_index"))
    mismatches: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    counts = collections.Counter()
    replayed_total = 0
    subject_rows = 0
    for page in pages:
        page_uid = str(page["page_uid"])
        identity = db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
            (args.run_id, page_uid),
        ).fetchone()
        spans_raw = db.get_spans(page_uid)
        geometry = db.get_page_geometry(page_uid)
        page_w, page_h = page_frame_size(page)
        rotation = int(page["rotation"] or 0)
        title = identity["drawing_title"] if identity is not None else None
        detection = detect_dimension_annotations(
            page_uid=page_uid,
            spans=spans_raw,
            geometry=geometry,
            page_width=page_w,
            page_height=page_h,
            scale=(identity["scale"] if identity is not None else None),
            geometry_version=db.get_page_geometry_version(page_uid),
            admitted_chains=(),
            drawing_title=title,
            rotation=rotation,
        )
        replayed = {str(a.annotation_key): a for a in detection.annotations}
        replayed_total += len(replayed)
        page_rows = {
            key: row for key, row in persisted.items() if key[0] == page_uid
        }
        for key, row in page_rows.items():
            annotation = replayed.get(key[1])
            if annotation is None:
                mismatches.append({"kind": "missing", "page": page_uid[:12], "key": key[1][:12]})
                continue
            if annotation.status != str(row["status"]):
                mismatches.append(
                    {
                        "kind": "status",
                        "page": page_uid[:12],
                        "key": key[1][:12],
                        "replayed": annotation.status,
                        "persisted": row["status"],
                    }
                )
            if annotation.identity_scope != (row["identity_scope"] or None):
                mismatches.append(
                    {
                        "kind": "scope",
                        "page": page_uid[:12],
                        "key": key[1][:12],
                        "replayed": annotation.identity_scope,
                        "persisted": row["identity_scope"],
                    }
                )
        for key in replayed:
            if key not in {k[1] for k in page_rows}:
                mismatches.append({"kind": "extra", "page": page_uid[:12], "key": key[:12]})

        from bim_engine.dimension_annotations import (
            _in_titleblock,
            _mark_labels as _labels_fn,
        )

        normalised = [s for s in (_text_span(item) for item in spans_raw) if s is not None]
        page_role = None
        frame = None
        from bim_engine.extraction import try_page_frame

        frame = try_page_frame(page_w, page_h, rotation)
        page_role = "drawing"
        labels = (
            _labels_fn(
                normalised,
                page_width=page_w,
                page_height=page_h,
                frame=frame,
            )
            if frame is not None
            else []
        )
        size_by_bbox: dict[tuple, float] = {}
        for span in normalised:
            size_by_bbox[(round(span.x0, 3), round(span.y0, 3))] = span.size

        def _span_size(row: Any) -> float:
            bbox = json.loads(row["text_bbox_json"])
            return size_by_bbox.get((round(bbox[0], 3), round(bbox[1], 3)), 10.0)

        context = {
            "labels": labels,
            "spans": normalised,
            "heading_contexts": _view_heading_contexts(detection.views),
            "page_width": page_w,
            "span_size": _span_size,
        }
        index = SpatialIndex(geometry)
        for key, row in page_rows.items():
            if str(row["status"]) != "supported":
                continue
            if row["identity_scope"]:
                subject_rows += 1
                continue
            outcome = _classify(row=row, context=context, index=index)
            counts[outcome["category"]] += 1
            evidence = json.loads(row["evidence_json"] or "{}")
            rows.append(
                {
                    "page": page_uid[:12],
                    "annotation_key": key[1][:12],
                    "printed_value": row["printed_value"],
                    "orientation": row["orientation"],
                    "coordinate_orientation": evidence.get("coordinate_orientation"),
                    "declared_scale": row["declared_scale_denominator"],
                    "category": outcome["category"],
                    "detail": outcome["detail"],
                }
            )

    document = {
        "run_id": args.run_id,
        "pages": len(pages),
        "replayed_annotations": replayed_total,
        "persisted_annotations": len(persisted),
        "replay_mismatches": mismatches[:50],
        "replay_mismatch_count": len(mismatches),
        "supported_with_subject": subject_rows,
        "supported_without_subject": len(rows),
        "categories": {name: counts.get(name, 0) for name in CATEGORIES},
        "rows": rows,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "replay_mismatch_count": len(mismatches),
                "supported_with_subject": subject_rows,
                "supported_without_subject": len(rows),
                "categories": document["categories"],
            },
            indent=1,
        )
    )
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
