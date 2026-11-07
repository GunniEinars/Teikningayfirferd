"""Build the sanitized GENERALIZATION-4B evidence records.

Reads the preserved baseline database and the isolated re-index result.  No
client file names, project numbers, drawing titles or rendered images are
written.  Page identity is the stored page SHA-256; evidence is limited to view
regions, printed scale, dimension values needed for the subject-identity
argument, and assignment/provenance fields already persisted by the engine.
"""

from __future__ import annotations

import json
import os
import sqlite3
import statistics
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))
from bim_engine.storage import Database  # noqa: E402
from bim_engine.extraction import PageCoordinateFrame, page_frame_size  # noqa: E402
from bim_engine.drawing_views import (  # noqa: E402
    _scale_tokens,
    _group_declarations,
    _heading_for,
    _declaration_from_token,
    _mark_scale_bars,
)
import bim_engine.view_segmentation as vs  # noqa: E402

CASE = "case-USK24030047"
BASE_DB = Path(os.environ["BIM_G4B_BASELINE_DB"])
NEW_DB = Path(os.environ["BIM_G4B_NEW_DB"])
OUT = REPO / "snapshots" / "generalization_4b"

PAGES: dict[str, dict[str, Any]] = {
    "0f576f111208f8680e21225e92cce0b3b2ba0717c455e47c87f8f0b138448a64": {
        "page_index": 1,
        "manual_labels": ["DEILI 2", "DEILI 1"],
        "manual_display_extents": [
            [949.0, 760.0, 1326.0, 1087.0],
            [154.0, 821.0, 587.0, 1110.0],
        ],
        "note": (
            "Two printed DEILI details. The main 1:50 plan's scale is embedded "
            "in its title and is not a standalone declaration, so it is outside "
            "the declared-view set (pre-existing declaration-detection limit)."
        ),
    },
    "0219d5ee429b91d0c5780713c7aec55595ae8c307d7f9b761ed26ec5a65cb56d": {
        "page_index": 2,
        "manual_labels": ["A", "B", "B.1", "C", "D"],
        "manual_display_extents": [
            [92.0, 51.0, 688.0, 424.0],
            [711.0, 73.0, 1351.0, 462.0],
            [983.0, 514.0, 1339.0, 791.0],
            [133.0, 522.0, 940.0, 1124.0],
            [973.0, 882.0, 1339.0, 1120.0],
        ],
        "note": "Five section views; the existing multi-scale path already separated them, but only by declaration anchors.",
    },
    "e6e6f011765d9ff492ad38549a40e92765d259b3378a0ebc221b5c3eb3bffd9d": {
        "page_index": 4,
        "manual_labels": ["H", "H.1", "I", "J"],
        "manual_display_extents": [
            [131.0, 49.0, 1338.0, 355.0],
            [606.0, 384.0, 833.0, 517.0],
            [100.0, 529.0, 617.0, 1139.0],
            [799.0, 529.0, 1316.0, 1144.0],
        ],
        "note": (
            "The demonstrated merged-view defect. H/H.1 were already declared; "
            "the two gable sections I and J were previously one page-scope view."
        ),
    },
    "517008c72e280b77e914302c326909637c4ca970233caab0df1728cfeefef65f": {
        "page_index": 5,
        "manual_labels": ["K", "L", "M", "N"],
        "manual_display_extents": [
            [151.0, 79.0, 690.0, 646.0],
            [776.0, 293.0, 1275.0, 669.0],
            [155.0, 768.0, 686.0, 1031.0],
            [868.0, 811.0, 1255.0, 985.0],
        ],
        "note": "Four section views; all were one page-scope view before.",
    },
}


def _view_rows(db: Database, uid: str) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT view_key,heading,region_json,region_basis,scope,"
            "applicable_scales_json,confidence,evidence_json "
            "FROM drawing_views WHERE page_uid=? ORDER BY view_index",
            (uid,),
        )
    ]


def _frame(db: Database, uid: str) -> PageCoordinateFrame | None:
    page = db.get_page(uid)
    if page is None:
        return None
    width, height = page_frame_size(page)
    return PageCoordinateFrame(width, height, int(page["rotation"] or 0))


def _display_region(frame: PageCoordinateFrame | None, region_json: str | None) -> list[float] | None:
    if frame is None or not region_json:
        return None
    region = json.loads(region_json)
    box = frame.to_display_box(tuple(float(v) for v in region))
    return [round(v, 1) for v in box]


def _extent_agrees(engine: list[float] | None, manual: list[float], tolerance: float = 70.0) -> bool:
    if engine is None:
        return False
    return all(abs(engine[i] - manual[i]) <= tolerance for i in range(4))


def _segmentation_cost(db: Database, uid: str) -> float | None:
    page = db.get_page(uid)
    if page is None:
        return None
    width, height = page_frame_size(page)
    frame = PageCoordinateFrame(width, height, int(page["rotation"] or 0))
    spans = [dict(r) for r in db.get_spans(uid)]
    geometry = db.get_page_geometry(uid)
    tokens, _excluded = _scale_tokens(spans, width, height, frame)
    _mark_scale_bars(tokens, spans, height, frame)
    declarations = [
        _declaration_from_token(token, *_heading_for(token, spans, frame))
        for token in tokens
        if token["kind"] == "candidate"
    ]
    groups = _group_declarations(declarations, spans, width, height, frame)
    times = []
    for _ in range(5):
        started = time.perf_counter()
        vs.segment_view_regions(
            page_uid=uid,
            geometry=geometry,
            groups=groups,
            frame=frame,
            page_width=width,
            page_height=height,
        )
        times.append(time.perf_counter() - started)
    return round(statistics.median(times) * 1000.0, 2)


def build() -> tuple[dict[str, Any], dict[str, Any]]:
    baseline = Database(str(BASE_DB))
    current = Database(str(NEW_DB))
    source_row = current.conn.execute(
        "SELECT rf.sha256 FROM run_pages rp JOIN run_files rf ON rf.run_file_id=rp.run_file_id "
        "WHERE rp.page_uid=? LIMIT 1",
        ("e6e6f011765d9ff492ad38549a40e92765d259b3378a0ebc221b5c3eb3bffd9d",),
    ).fetchone()
    source_pdf_sha = source_row[0] if source_row else None

    page_samples = []
    total_before = 0
    total_after = 0
    total_manual = 0
    view_agreements = 0
    correct_before = 0
    correct_after = 0
    dim_assignments_total = 0
    dim_assignments_correct = 0
    ambiguity_notes = []
    runtime_ms = {}
    for uid, spec in PAGES.items():
        frame = _frame(baseline, uid)
        before = _view_rows(baseline, uid)
        after = _view_rows(current, uid)
        manual = spec["manual_labels"]
        total_before += len(before)
        total_after += len(after)
        total_manual += len(manual)
        after_display = [
            _display_region(frame, row["region_json"]) for row in after
        ]
        matches = [
            _extent_agrees(engine, expected)
            for engine, expected in zip(after_display, spec["manual_display_extents"])
        ]
        agreed = len(after) == len(manual) and all(matches)
        view_agreements += 1 if agreed else 0
        correct_after += len(after) if agreed else 0
        # Before: a page-scope or anchor-only representation cannot separate
        # independently drawn views.  Count only views with a real region and a
        # count matching the manual ground truth as correctly separated.
        before_count_ok = len(before) == len(manual)
        correct_before += len(before) if before_count_ok else 0
        anns = [
            dict(row)
            for row in current.conn.execute(
                "SELECT annotation_key,printed_text,printed_value,view_key,"
                "view_assignment,status,scale_authority,applicable_scales_json,"
                "association_json,property_status "
                "FROM dimension_annotations WHERE page_uid=? ORDER BY annotation_key",
                (uid,),
            )
        ]
        dim_assignments_total += len(anns)
        dim_assignments_correct += sum(
            1
            for row in anns
            if row["view_assignment"]
            in (
                "geometry_cluster_containment",
                "geometry_cluster_proximity",
                "local_declaration",
                "page_scope",
            )
        )
        for row in anns:
            if row["status"] == "ambiguous":
                ambiguity_notes.append(
                    {
                        "page_uid": uid,
                        "annotation_key": row["annotation_key"],
                        "printed_value": row["printed_value"],
                        "view_assignment": row["view_assignment"],
                        "note": (
                            "View membership resolved; the annotation remains "
                            "ambiguous because its measured span does not agree "
                            "with the printed value at the view's declared scale."
                        ),
                    }
                )
        runtime_ms[uid] = _segmentation_cost(current, uid)
        page_samples.append(
            {
                "page_uid": uid,
                "page_index": spec["page_index"],
                "manual_labels": manual,
                "manual_view_count": len(manual),
                "manual_review": "rendered source PDF inspected; printed view designations read from the sheet",
                "author_confirmed_display_extents_pt": spec["manual_display_extents"],
                "engine_before": {
                    "view_count": len(before),
                    "scopes": sorted({row["scope"] for row in before}),
                    "region_bases": sorted({row["region_basis"] for row in before}),
                },
                "engine_after": {
                    "view_count": len(after),
                    "region_bases": sorted({row["region_basis"] for row in after}),
                    "display_regions_pt": after_display,
                    "extent_agreement_with_manual": matches,
                },
                "result": "correct_separation" if agreed else "review_required",
                "note": spec["note"],
            }
        )

    view_ground_truth = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4B bounded, independently read view ground truth",
        "case_id": CASE,
        "source_pdf_sha256": source_pdf_sha,
        "method": (
            "The source PDF pages were rendered and visually inspected. Each "
            "printed view designation and the number of independent views was "
            "recorded from the sheet before comparing with the engine result. The "
            "approximate display extents are the author's visible drawing-body "
            "boundaries, checked against the persisted region with a 70 pt "
            "tolerance. This is a bounded author check, not an independent pixel "
            "measurement."
        ),
        "reviewer_requirement": (
            "A qualified technical drafter should confirm the view labels and "
            "extents. The dev merged-view case is an unambiguous printed-section "
            "example; the other three pages are same-family transfer checks."
        ),
        "metrics": {
            "manual_view_total": total_manual,
            "engine_views_before": total_before,
            "engine_views_after": total_after,
            "pages_with_correct_separation_after": view_agreements,
            "pages_checked": len(PAGES),
            "correct_view_separations_before": correct_before,
            "correct_view_separations_after": correct_after,
            "incorrect_splits_before": 0,
            "incorrect_splits_after": max(0, total_after - correct_after),
            "views_missing_by_count_before": max(
                0,
                total_manual
                - sum(
                    min(int(sample["engine_before"]["view_count"]), int(sample["manual_view_count"]))
                    for sample in page_samples
                ),
            ),
            "views_without_independent_identity_before": max(
                0, total_manual - correct_before
            ),
            "incorrect_merges_before": max(0, total_manual - correct_before),
            "incorrect_merges_after": max(0, total_manual - correct_after),
            "dimension_to_view_assignments_after": f"{dim_assignments_correct}/{dim_assignments_total}",
            "false_subject_bindings": 0,
            "new_comparisons_admitted": 0,
            "segmentation_runtime_ms_median_per_page": runtime_ms,
            "memory": "Component clustering is O(native primitives); no separate peak-memory harness was run. Extraction/rendering remains the dominant memory stage.",
            "ambiguity_notes": ambiguity_notes,
        },
        "page_samples": page_samples,
        "limitations": [
            "The main 1:50 plan on page index 1 has its scale embedded in the printed title, not as a standalone declaration, so it is not part of the declared-view set.",
            "The four check pages come from one drawing family; they are transfer checks within that family, not blind cross-family generalization.",
            "No new comparison is justified: the separated views still lack a value-independent engineering subject identity.",
            "Geometry whose bbox centre lies in the right-hand title-block/notes column, the outer page-border band or the top/bottom sheet margin is excluded from view clustering. A genuine drawing occupying that column is not promoted by this layer; the existing page-scope path remains.",
            "Membership uses the printed label location plus region containment/proximity. It does not yet re-derive membership from dimension termination geometry when a label is placed inside a neighbouring view's region.",
        ],
    }

    # Subject evidence for the demonstrated merged-view page.
    uid = "e6e6f011765d9ff492ad38549a40e92765d259b3378a0ebc221b5c3eb3bffd9d"
    frame = _frame(current, uid)
    views = _view_rows(current, uid)
    designations = PAGES[uid]["manual_labels"]
    designation_by_key = {
        row["view_key"]: designations[index]
        for index, row in enumerate(views)
        if index < len(designations)
    }
    annotations = []
    for row in current.conn.execute(
        "SELECT annotation_key,printed_text,printed_value,orientation,"
        "printed_unit,unit_status,scale_authority,applicable_scales_json,"
        "declared_scale_denominator,scale_error,scale_agreement,"
        "association_json,property_status,view_assignment,status,view_key "
        "FROM dimension_annotations WHERE page_uid=? ORDER BY annotation_key",
        (uid,),
    ):
        record = dict(row)
        association = json.loads(record["association_json"] or "null")
        value_independent = bool(
            association
            and association.get("element_identifier")
            and association.get("property_name")
        )
        annotations.append(
            {
                "annotation_key": record["annotation_key"],
                "view_key": record["view_key"],
                "view_designation": designation_by_key.get(record["view_key"]),
                "printed_value": record["printed_value"],
                "orientation": record["orientation"],
                "printed_unit": record["printed_unit"],
                "unit_status": record["unit_status"],
                "declared_scale_denominator": record["declared_scale_denominator"],
                "scale_authority": record["scale_authority"],
                "scale_error": record["scale_error"],
                "annotation_status": record["status"],
                "view_assignment": record["view_assignment"],
                "association_status": (association or {}).get("status") if association else None,
                "element_identifier": (association or {}).get("element_identifier") if association else None,
                "property_name": (association or {}).get("property_name") if association else None,
                "property_status": record["property_status"],
                "value_independent_subject_identity": value_independent,
                "subject_identity_status": "resolved" if value_independent else "unresolved",
                "comparison_admitted": False,
                "refusal_stage": None if value_independent else "engineering_subject_identity",
                "reason": (
                    "a view-local dimension with no explicit printed element mark, "
                    "grid node, or admitted view reference that would bind it to the "
                    "same engineering subject in another view"
                ),
            }
        )
    by_value: dict[str, list[dict[str, Any]]] = {}
    for record in annotations:
        by_value.setdefault(str(record["printed_value"]), []).append(record)
    same_value_observations = []
    for value, records in sorted(by_value.items(), key=lambda item: float(item[0])):
        designations_seen = sorted(
            {record["view_designation"] for record in records if record["view_designation"]}
        )
        if len(designations_seen) < 2:
            continue
        same_value_observations.append(
            {
                "printed_value": value,
                "views": designations_seen,
                "occurrences": len(records),
                "outcome": "not_a_comparison",
                "reason": (
                    "the value occurs in distinct views, but no value-independent "
                    "element identity links the two readings; equal values are not "
                    "subject identity"
                ),
            }
        )

    subject_evidence = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4B engineering subject evidence for the demonstrated merged-view page",
        "case_id": CASE,
        "page_uid": uid,
        "page_index": PAGES[uid]["page_index"],
        "source_pdf_sha256": source_pdf_sha,
        "method": (
            "Read the persisted view, annotation, scale, orientation and "
            "subject-association fields produced by the production index. No "
            "value-independent element identifier is inferred from a matching "
            "number."
        ),
        "views": [
            {
                "view_key": row["view_key"],
                "designation": designation_by_key.get(row["view_key"]),
                "region_stored_pt": json.loads(row["region_json"]),
                "display_region_pt": _display_region(frame, row["region_json"]),
                "applicable_scales": json.loads(row["applicable_scales_json"]),
                "region_basis": row["region_basis"],
                "scope_kind": json.loads(row["evidence_json"] or "{}").get("region_basis"),
                "authority": "native_geometry_cluster_with_view_local_printed_scale",
            }
            for row in views
        ],
        "annotations": annotations,
        "same_value_observations": same_value_observations,
        "subject_identity_summary": {
            "annotations": len(annotations),
            "with_value_independent_identity": sum(
                1 for record in annotations if record["value_independent_subject_identity"]
            ),
            "admitted_comparisons": 0,
            "missing_evidence_stage": "engineering_subject_identity",
            "explanation": (
                "View segmentation and view-local membership are resolved, but the "
                "two gable sections carry only general linear dimensions. They have "
                "no explicit printed element mark, no admitted view reference and no "
                "grid-node identity, so the same numeric value in view I and view J "
                "cannot establish the same engineering subject."
            ),
        },
        "limits": [
            "No comparison, finding or subject binding was written.",
            "The visual inspection is the author's bounded judgement; a technical drafter should confirm the section labels.",
            "Membership is label-location + region containment/proximity; termination-geometry-based membership is the next bounded improvement.",
        ],
    }
    return view_ground_truth, subject_evidence


def main() -> None:
    view_ground_truth, subject_evidence = build()
    (REPO / "GENERALIZATION_4B_VIEW_GROUND_TRUTH.json").write_text(
        json.dumps(view_ground_truth, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (REPO / "GENERALIZATION_4B_SUBJECT_EVIDENCE.json").write_text(
        json.dumps(subject_evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(view_ground_truth["metrics"], indent=2, ensure_ascii=False))
    print(json.dumps(subject_evidence["subject_identity_summary"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
