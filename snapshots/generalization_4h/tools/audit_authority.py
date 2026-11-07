"""Read-only GENERALIZATION-4H authority and review-coverage audit.

The source database is opened read-only. Output is sanitized: snapshot-local
``SHEET-NNN`` labels, counts and hashed/short digests only. No client drawing
number, title, file name, path, project identifier or drawing content is
written.

Usage:
    python snapshots/generalization_4h/tools/audit_authority.py \
        --db <isolated bim_review.sqlite3> \
        --out snapshots/generalization_4h/data/authority-audit.json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.drawing_set_review import (  # noqa: E402
    build_review_from_context,
    load_view_reference_context,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import (  # noqa: E402
    REVISION_RELATION_DIFFERENT_DRAWINGS,
    REVISION_RELATION_SAME_DRAWING,
    REVISION_RELATION_UNKNOWN,
    VIEW_LINK_ADMITTED,
    VIEW_LINK_AMBIGUOUS,
    VIEW_LINK_REFUSED,
    VIEW_LINK_SELF,
    VIEW_LINK_UNRESOLVED,
    build_view_reference_graph,
)


def _labels(db: Database, run_id: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    rows = db.conn.execute(
        "SELECT rp.page_uid FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    for rank, row in enumerate(rows, start=1):
        labels[row[0]] = f"SHEET-{rank:03d}"
    return labels


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _dimension_status(db: Database, run_id: str) -> dict:
    status = {
        row[0]: int(row[1])
        for row in db.conn.execute(
            "SELECT status, COUNT(*) FROM dimension_annotations "
            "WHERE run_id = ? GROUP BY status",
            (run_id,),
        )
    }
    stage = collections.Counter()
    subject_stage = collections.Counter()
    subject_identity_scope = collections.Counter()
    geometric_subject_pages = set()
    for row in db.conn.execute(
        "SELECT evidence_json, identity_scope, page_uid FROM dimension_annotations "
        "WHERE run_id = ?",
        (run_id,),
    ):
        evidence = json.loads(row[0] or "{}")
        geometric = evidence.get("geometric_subject")
        current_stage = (
            str(geometric.get("stage") or "").strip().upper()
            if isinstance(geometric, dict)
            else ""
        )
        if current_stage:
            stage[current_stage] += 1
            if current_stage in ("D", "E", "F", "G"):
                subject_stage[current_stage] += 1
                geometric_subject_pages.add(str(row[2] or ""))
        if row[1]:
            subject_identity_scope[str(row[1])] += 1
    return {
        "status": dict(sorted(status.items())),
        "subject_stage": dict(sorted(subject_stage.items())),
        "evidence_stage_reached": dict(sorted(stage.items())),
        "identity_scope": dict(sorted(subject_identity_scope.items())),
        "pages_with_geometric_subject": len(geometric_subject_pages),
    }


def _reference_rows(db: Database, run_id: str) -> list[dict]:
    rows = db.conn.execute(
        "SELECT r.reference_id, r.page_uid, r.reference_type, r.raw_identifier, "
        "r.normalized_identifier, r.resolved_target_page_uid, r.resolution_status, "
        "r.x0, r.y0, r.x1, r.y1, r.method, r.marker_id, "
        "m.marker_label, m.marker_kind, m.x0 AS mx0, m.y0 AS my0, "
        "m.x1 AS mx1, m.y1 AS my1 "
        'FROM "references" r LEFT JOIN markers m '
        "ON m.marker_id = r.marker_id WHERE r.run_id = ?",
        (run_id,),
    )
    out = []
    for row in rows:
        out.append({key: row[key] for key in row.keys()})
    return out


def _link_audit(projection, references: list[dict], labels: dict[str, str]) -> dict:
    ref_by_id = {int(ref["reference_id"]): ref for ref in references}
    admitted = [link for link in projection.links if link.admitted]
    refused = [
        link
        for link in projection.links
        if link.relationship_status == VIEW_LINK_REFUSED
    ]

    documentary = collections.Counter()
    occurrence_boxes: dict[tuple, list[tuple]] = collections.defaultdict(list)
    for link in admitted:
        target_view = link.target_view_resolution.target_view
        key = (
            link.source_page_uid,
            link.source_view.view_key if link.source_view else "",
            link.printed_marker_label or "",
            link.target_page_uid or "",
            target_view.view_key if target_view else "",
            target_view.heading if target_view else "",
        )
        documentary[key] += 1
        ref = ref_by_id.get(link.reference_id) or {}
        box = (
            ref.get("x0"),
            ref.get("y0"),
            ref.get("x1"),
            ref.get("y1"),
        )
        occurrence_boxes[key].append(tuple(round(float(v), 1) for v in box))

    repeated = {
        "links": sum(count for count in documentary.values() if count > 1),
        "distinct_keys_with_repeats": sum(1 for count in documentary.values() if count > 1),
        "max_repeat": max(documentary.values()) if documentary else 0,
        "identical_bbox_duplicates": sum(
            1
            for boxes in occurrence_boxes.values()
            if len(boxes) > 1 and len(set(boxes)) == 1
        ),
        "distinct_occurrence_boxes": sum(
            1
            for boxes in occurrence_boxes.values()
            if len(boxes) > 1 and len(set(boxes)) > 1
        ),
    }

    target_view_sources = collections.defaultdict(set)
    target_view_links = collections.Counter()
    marker_targets = collections.defaultdict(set)
    for link in admitted:
        target_view = link.target_view_resolution.target_view
        target_key = (
            link.target_page_uid or "",
            target_view.view_key if target_view else "",
        )
        target_view_links[target_key] += 1
        if link.source_view:
            target_view_sources[target_key].add(
                (link.source_page_uid, link.source_view.view_key)
            )
        marker_targets[
            (
                link.source_page_uid,
                link.source_view.view_key if link.source_view else "",
                link.printed_marker_label or "",
            )
        ].add(target_key)

    by_revision = collections.Counter(link.revision_relationship for link in admitted)
    by_basis = collections.Counter(link.relationship_basis for link in admitted)
    same_drawing = [
        link
        for link in admitted
        if link.revision_relationship == REVISION_RELATION_SAME_DRAWING
    ]
    unknown_base = [
        link
        for link in admitted
        if link.revision_relationship == REVISION_RELATION_UNKNOWN
    ]
    revision_difference = [
        link for link in admitted if link.revision_difference_accepted
    ]
    comparison_eligible = [
        link for link in admitted if link.comparison_status == "admissible_type_level"
    ]

    return {
        "admitted": len(admitted),
        "admitted_by_revision_relationship": dict(sorted(by_revision.items())),
        "admitted_by_basis": dict(sorted(by_basis.items())),
        "admitted_same_printed_base": len(same_drawing),
        "admitted_same_printed_base_revision_mismatch": sum(
            1
            for link in same_drawing
            if (link.source_revision or "") != (link.target_revision or "")
            and link.source_revision
            and link.target_revision
        ),
        "admitted_unknown_printed_base": len(unknown_base),
        "admitted_cross_drawing_revision_difference": len(revision_difference),
        "admitted_comparison_eligible": len(comparison_eligible),
        "admitted_comparison_written": 0,
        "distinct_documentary_relationships": len(documentary),
        "repeated_occurrences": repeated,
        "target_views": len(target_view_links),
        "target_views_reached_by_more_than_one_link": sum(
            1 for count in target_view_links.values() if count > 1
        ),
        "target_views_reached_by_more_than_one_source_view": sum(
            1 for sources in target_view_sources.values() if len(sources) > 1
        ),
        "source_marker_labels_with_competing_targets": sum(
            1 for targets in marker_targets.values() if len(targets) > 1
        ),
        "reciprocal_page_reference_links": sum(
            1 for link in admitted if link.reciprocal_page_reference
        ),
        "reciprocal_view_links": sum(
            1 for link in admitted if link.reciprocal_view_link
        ),
        "refused": len(refused),
        "refused_by_basis": dict(
            sorted(collections.Counter(link.relationship_basis for link in refused).items())
        ),
        "refused_same_printed_base_revision_mismatch": sum(
            1
            for link in refused
            if link.revision_relationship == REVISION_RELATION_SAME_DRAWING
            and (link.source_revision or "") != (link.target_revision or "")
            and link.source_revision
            and link.target_revision
        ),
        "refused_unknown_printed_base": sum(
            1
            for link in refused
            if link.revision_relationship == REVISION_RELATION_UNKNOWN
        ),
        "status_counts": {
            "admitted": sum(1 for l in projection.links if l.relationship_status == VIEW_LINK_ADMITTED),
            "ambiguous": sum(1 for l in projection.links if l.relationship_status == VIEW_LINK_AMBIGUOUS),
            "refused": sum(1 for l in projection.links if l.relationship_status == VIEW_LINK_REFUSED),
            "self": sum(1 for l in projection.links if l.relationship_status == VIEW_LINK_SELF),
            "unresolved": sum(1 for l in projection.links if l.relationship_status == VIEW_LINK_UNRESOLVED),
        },
        "duplicate_key_samples": [
            {
                "source_sheet": labels.get(key[0]),
                "target_sheet": labels.get(key[3]),
                "printed_marker_label": key[2],
                "target_heading": key[5],
                "occurrences": count,
                "distinct_boxes": len(set(occurrence_boxes[key])),
            }
            for key, count in sorted(
                documentary.items(), key=lambda item: (-item[1], str(item[0]))
            )
            if count > 1
        ][:20],
    }


def _comparison_audit(db: Database, run_id: str, labels: dict[str, str]) -> dict:
    rows = list(
        db.conn.execute(
            "SELECT c.comparison_id, c.comparison_state, c.source_page_uid, "
            "c.target_page_uid, c.source_value, c.target_value, "
            "c.deterministic_json, c.rule_version, c.skill_version, "
            "c.source_observation_id, c.target_observation_id, "
            "sp.sha256 AS source_sha256, tp.sha256 AS target_sha256 "
            "FROM visual_comparisons c "
            "LEFT JOIN pages sp ON sp.page_uid = c.source_page_uid "
            "LEFT JOIN pages tp ON tp.page_uid = c.target_page_uid "
            "WHERE c.run_id = ? ORDER BY c.comparison_id",
            (run_id,),
        )
    )
    annotation_by_key = {
        row["annotation_key"]: row
        for row in db.conn.execute(
            "SELECT annotation_key, status, printed_value, printed_text, "
            "orientation, property_name FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        )
    }
    records = []
    claims = collections.Counter()
    for row in rows:
        payload = json.loads(row["deterministic_json"] or "{}")
        source = payload.get("source") or {}
        target = payload.get("target") or {}
        source_geometry = source.get("evidence_geometry") or {}
        target_geometry = target.get("evidence_geometry") or {}
        source_key = str(source_geometry.get("annotation_key") or "")
        target_key = str(target_geometry.get("annotation_key") or "")
        source_annotation = annotation_by_key.get(source_key)
        target_annotation = annotation_by_key.get(target_key)
        identity = payload.get("element_identifier")
        prop = payload.get("property_name")
        direction = payload.get("direction")
        relationship = payload.get("relationship") or {}
        claim = (
            identity,
            prop,
            direction,
            str(payload.get("comparison_state") or row["comparison_state"]),
            str(row["source_value"]),
            str(row["target_value"]),
        )
        claims[claim] += 1
        records.append(
            {
                "comparison_id": int(row["comparison_id"]),
                "source_sheet": labels.get(row["source_page_uid"]),
                "target_sheet": labels.get(row["target_page_uid"]),
                "source_page_sha256": row["source_sha256"],
                "target_page_sha256": row["target_sha256"],
                "source_annotation_key": source_key,
                "target_annotation_key": target_key,
                "source_annotation_status": (
                    source_annotation["status"] if source_annotation else None
                ),
                "target_annotation_status": (
                    target_annotation["status"] if target_annotation else None
                ),
                "source_annotation_printed_value": (
                    source_annotation["printed_value"] if source_annotation else None
                ),
                "target_annotation_printed_value": (
                    target_annotation["printed_value"] if target_annotation else None
                ),
                "element_identifier": identity,
                "property_name": prop,
                "direction": direction,
                "scope": payload.get("scope"),
                "comparison_state": payload.get("comparison_state"),
                "outcome": payload.get("outcome"),
                "pipeline": payload.get("pipeline"),
                "provenance_class": payload.get("provenance_class"),
                "evidence_authority": payload.get("evidence_authority"),
                "evidence_class": payload.get("evidence_class"),
                "correspondence_basis": payload.get("correspondence_basis"),
                "comparison_type": payload.get("comparison_type"),
                "source_value": row["source_value"],
                "target_value": row["target_value"],
                "source_unit": source.get("unit"),
                "target_unit": target.get("unit"),
                "source_scale": source_geometry.get("declared_scale"),
                "target_scale": target_geometry.get("declared_scale"),
                "source_revision": payload.get("source_revision"),
                "target_revision": payload.get("target_revision"),
                "revision_pair": payload.get("revision_pair"),
                "cross_view": payload.get("cross_view"),
                "edge_basis": relationship.get("edge_basis"),
                "revision_basis": relationship.get("revision_basis"),
                "shared_context_basis": relationship.get("shared_context_basis"),
                "shared_target_identifier_count": len(
                    relationship.get("shared_target_identifiers") or []
                ),
                "duplicate_submission": payload.get("duplicate_submission"),
                "subject_key": payload.get("subject_key"),
                "rule_version": row["rule_version"],
                "skill_version": row["skill_version"],
            }
        )
    return {
        "count": len(records),
        "distinct_value_claims": len(claims),
        "claims": [
            {
                "element_identifier": key[0],
                "property_name": key[1],
                "direction": key[2],
                "comparison_state": key[3],
                "source_value": key[4],
                "target_value": key[5],
                "occurrences": count,
            }
            for key, count in sorted(claims.items(), key=lambda item: str(item[0]))
        ],
        "records": records,
    }


def audit(db_path: str) -> dict:
    db = Database(db_path)
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs").fetchone()[0]
        labels = _labels(db, run_id)
        references = _reference_rows(db, run_id)
        projection = build_view_reference_graph(db, _store(db), run_id)
        review = build_review_from_context(load_view_reference_context(db, run_id))
        contract = build_review_contract(db, run_id)
        dimension = _dimension_status(db, run_id)
        comparison = _comparison_audit(db, run_id, labels)
        comparison_by_scope = collections.Counter(
            str((row.get("scope") or "unknown")) for row in comparison["records"]
        )
        source_hashes = []
        for row in db.conn.execute(
            "SELECT evidence_json FROM drawing_identities WHERE run_id = ?", (run_id,)
        ):
            evidence = json.loads(row[0] or "{}")
            value = str(evidence.get("source_sha256") or "")
            if value:
                source_hashes.append(value)
        review_counts = dict(review.get("counts") or {})
        review_groups = []
        for group in review.get("groups") or []:
            review_groups.append(
                {
                    "category": group.get("category"),
                    "priority": group.get("priority"),
                    "review_status": group.get("review_status"),
                    "occurrences": group.get("occurrence_count"),
                    "source_drawing_count": group.get("source_drawing_count"),
                    "target_available": group.get("target_availability"),
                }
            )
        category_occurrences = collections.Counter()
        for group in review_groups:
            category_occurrences[str(group["category"])] += int(
                group.get("occurrences") or 0
            )
    finally:
        db.close()

    link_audit = _link_audit(projection, references, labels)
    analysis_coverage = contract.get("analysis_coverage") or {}
    comparisons = contract.get("comparisons") or {}
    return {
        "scope": "GENERALIZATION-4H read-only authority and review-coverage audit",
        "sanitization": (
            "Snapshot-local SHEET-NNN labels, counts, short digests and status "
            "strings only. No drawing number, title, file name, path, project "
            "identifier or drawing content."
        ),
        "source_set": {
            "pages": len(source_hashes),
            "combined_source_sha256": hashlib.sha256(
                "".join(sorted(source_hashes)).encode("utf-8")
            ).hexdigest(),
            "page_hash_digest": _digest("".join(sorted(source_hashes))),
        },
        "view_references": {
            "projection_counts": dict(projection.counts),
            "by_status": dict(projection.by_status),
            "authority_audit": link_audit,
        },
        "drawing_set_review": {
            "counts": review_counts,
            "category_occurrences": dict(sorted(category_occurrences.items())),
            "groups": review_groups,
        },
        "comparisons": {
            "contract_count": comparisons.get("count"),
            "contract_current_count": comparisons.get("current_count"),
            "contract_by_current_state": comparisons.get("by_current_state"),
            "contract_by_current_kind": comparisons.get("by_current_kind"),
            "contract_pair_coverage": comparisons.get("pair_coverage"),
            "audit": comparison,
            "by_scope": dict(sorted(comparison_by_scope.items())),
        },
        "dimension_annotations": dimension,
        "analysis_coverage": {
            key: analysis_coverage.get(key)
            for key in (
                "coverage_version",
                "pages_total",
                "pages_evaluated",
                "status",
                "overall_status",
                "engineering_rules",
                "engineering_analysis_status",
                "extraction",
                "identity_coverage",
                "engineering_evidence",
                "ocr_engineering_evidence",
                "reference_extraction",
                "indexing_states",
                "limitations",
            )
        },
        "inventory_reconciliation": {
            key: value
            for key, value in (
                (contract.get("inventory") or {}).get("reconciliation") or {}
            ).items()
            if key not in {"files", "entries", "inputs"}
        },
        "counts": contract.get("counts"),
    }


def _store(db: Database):
    from bim_engine.index_store import IndexStore

    return IndexStore(db)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    payload = audit(args.db)
    Path(args.out).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "admitted": payload["view_references"]["authority_audit"]["admitted"],
                "distinct_documentary_relationships": payload["view_references"][
                    "authority_audit"
                ]["distinct_documentary_relationships"],
                "refused": payload["view_references"]["authority_audit"]["refused"],
                "comparisons": payload["comparisons"]["audit"]["count"],
                "distinct_value_claims": payload["comparisons"]["audit"][
                    "distinct_value_claims"
                ],
                "revision_review_occurrences": payload["drawing_set_review"][
                    "category_occurrences"
                ].get("revision_authority_unresolved", 0),
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
