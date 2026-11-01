"""CORE-Q1: dump the real 44-sheet pipeline funnel for before/after comparison.

Read-only over two disposable run databases. Emits only counts, the persisted
evidence-basis distribution and a few numeric examples (no drawing text, no
geometry payloads).
"""

from __future__ import annotations

import collections
import json
import sqlite3
import sys
from pathlib import Path


def _annotations(db):
    return list(
        db.execute(
            "SELECT page_uid, status, printed_value, printed_unit, span_pt, "
            "implied_mm_per_pt, declared_scale_denominator, scale_error, "
            "scale_agreement, property_name, identity_scope, termination_json, "
            "evidence_json, orientation, text_bbox_json FROM dimension_annotations"
        )
    )


def _basis(row) -> str:
    try:
        payload = json.loads(row["termination_json"] or "{}")
    except ValueError:
        payload = {}
    return str(payload.get("boundary_basis") or "not_applicable")


def main(db_path: str, run_id: str) -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    db = conn
    annotations = _annotations(db)
    status = collections.Counter(row["status"] for row in annotations)
    basis = collections.Counter(_basis(row) for row in annotations)
    basis_by_status: dict[str, dict[str, int]] = {}
    for row in annotations:
        key = str(row["status"])
        basis_by_status.setdefault(key, {}).setdefault(_basis(row), 0)
        basis_by_status[key][_basis(row)] += 1
    subjects = collections.Counter(
        (row["identity_scope"], row["property_name"])
        for row in annotations
        if row["identity_scope"]
    )
    corrected_examples = []
    for row in annotations:
        if _basis(row) != "dimension_line_termination":
            continue
        if row["status"] != "supported":
            continue
        payload = json.loads(row["termination_json"] or "{}")
        if len(corrected_examples) >= 5:
            break
        corrected_examples.append(
            {
                "page": str(row["page_uid"])[:12],
                "printed_value": row["printed_value"],
                "printed_unit": row["printed_unit"],
                "declared_scale": row["declared_scale_denominator"],
                "measured_span_pt": round(float(row["span_pt"]), 3),
                "stroke_span_pt": payload.get("stroke_span_pt"),
                "scale_error": round(float(row["scale_error"]), 6),
                "term_ends": [e.get("kind") for e in (payload.get("ends") or []) if e],
            }
        )
    comparisons = collections.Counter()
    comparison_examples = []
    for row in db.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ?",
        (run_id,),
    ):
        detail = json.loads(row["deterministic_json"] or "{}")
        key = f"{row['comparison_state']}:{detail.get('pipeline')}"
        comparisons[key] += 1
        if row["comparison_state"] != "comparable_equal" and len(comparison_examples) < 8:
            comparison_examples.append(
                {
                    "state": row["comparison_state"],
                    "pipeline": detail.get("pipeline"),
                    "element_identifier": detail.get("element_identifier"),
                    "property_name": detail.get("property_name"),
                    "source_value": (detail.get("source") or {}).get("value"),
                    "target_value": (detail.get("target") or {}).get("value"),
                    "source_identifier": (detail.get("source") or {}).get(
                        "source_identifier"
                    ),
                    "target_identifier": (detail.get("target") or {}).get(
                        "target_identifier"
                    )
                    or (detail.get("target") or {}).get("source_identifier"),
                    "refusal_reason": detail.get("refusal_reason")
                    or detail.get("reason"),
                }
            )
    event = db.execute(
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC LIMIT 1",
        (run_id, "native_dimension_comparison"),
    ).fetchone()
    report = json.loads(event["detail"]) if event else {}
    # Categorical finding metadata only: no finding text, because phase-3 titles
    # and summaries quote printed drawing identifiers.
    findings: list[dict] = []
    for table in ("findings", "visual_findings"):
        for row in db.execute(
            f"SELECT category, severity FROM {table} WHERE run_id = ?", (run_id,)
        ):
            findings.append(
                {"table": table, "category": row["category"], "severity": row["severity"]}
            )
    pages = db.execute(
        "SELECT COUNT(*) FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchone()[0]
    identities = db.execute(
        "SELECT COUNT(*) FROM drawing_identities WHERE run_id = ?", (run_id,)
    ).fetchone()[0]
    relationships = collections.Counter(
        row["edge_type"]
        for row in db.execute(
            "SELECT edge_type FROM relationship_edges WHERE run_id = ?", (run_id,)
        )
    )
    conn.close()
    return {
        "run_id": run_id,
        "pages": pages,
        "identities": identities,
        "annotations_total": len(annotations),
        "annotation_status": dict(sorted(status.items())),
        "boundary_basis": dict(sorted(basis.items())),
        "boundary_basis_by_status": {
            key: dict(sorted(value.items())) for key, value in sorted(basis_by_status.items())
        },
        "subject_associations": {
            f"{scope}:{prop}": count for (scope, prop), count in sorted(subjects.items())
        },
        "corrected_examples": corrected_examples,
        "comparisons": dict(sorted(comparisons.items())),
        "comparison_examples": comparison_examples,
        "findings": findings,
        "relationships": dict(relationships),
        "native_comparison": {
            key: report.get(key)
            for key in (
                "status",
                "version",
                "pairs_considered",
                "pairs_admitted",
                "pairs_refused",
                "pairs_suppressed_by_subject_anchor",
                "related_page_pairs",
                "related_page_pairs_without_subject",
                "subject_pages_covered",
                "equal_comparisons",
                "different_comparisons",
                "findings_inserted",
                "engineering_complete",
                "engineering_gap_reason",
                "refusal_counts",
                "cross_view_status",
                "cross_view_pairs_admitted",
                "cross_revision_status",
                "cross_revision_pairs_admitted",
                "cross_revision_refusal_counts",
                "ocr_observations",
                "duration_ms",
            )
        },
    }


if __name__ == "__main__":
    payload = main(sys.argv[1], sys.argv[2])
    out = Path(sys.argv[3])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in payload.items() if k != "corrected_examples"}, indent=1)[:4000])

