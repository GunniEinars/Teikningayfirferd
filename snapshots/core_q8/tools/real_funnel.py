"""CORE-Q8 real-collection engineering funnel (read-only, sanitized).

Usage:
    python snapshots/core_q8/tools/real_funnel.py --db <isolated copy> --out <json>

The tool never writes to the database. It emits aggregate counts plus
per-comparison evidence-completeness flags. Client drawing numbers, titles,
file names and project identifiers are **not** emitted; sheets are labelled by
their page index (``SHEET-001`` ...). Printed element marks (``U1``, ``HEB160``)
and measured millimetre values are generic engineering data and are retained
because they are required to audit the comparison meaning.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

STATUSES = ("supported", "ambiguous", "observed", "partial", "refused")


def _sheet_labels(conn, run_id: str) -> dict[str, str]:
    rows = list(
        conn.execute(
            "SELECT rp.page_uid, rf.run_file_id FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id=? ORDER BY rf.run_file_id, rp.page_index",
            (run_id,),
        )
    )
    labels = {}
    for rank, row in enumerate(rows, start=1):
        labels[row["page_uid"]] = f"SHEET-{rank:03d}"
    return labels


def _identity_map(conn, run_id: str) -> dict[str, dict]:
    return {
        r["page_uid"]: dict(r)
        for r in conn.execute(
            "SELECT page_uid, revision_issue, discipline, drawing_type, "
            "drawing_category, scale FROM drawing_identities WHERE run_id=?",
            (run_id,),
        )
    }


def _native_report(conn, run_id: str) -> dict:
    for row in conn.execute(
        "SELECT detail FROM run_events WHERE run_id=? AND kind LIKE '%native%'",
        (run_id,),
    ):
        payload = json.loads(row["detail"] or "{}")
        if "pairs_considered" in payload:
            return payload
    return {}


def _comparison_rows(conn, run_id: str):
    for row in conn.execute(
        "SELECT * FROM visual_comparisons WHERE run_id=? ORDER BY comparison_id",
        (run_id,),
    ):
        yield dict(row), json.loads(row["deterministic_json"] or "{}")


def _subject_rows(conn, run_id: str):
    for row in conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id=? AND identity_scope IS NOT NULL",
        (run_id,),
    ):
        ev = json.loads(row["evidence_json"] or "{}")
        ma = ev.get("mark_association") or {}
        yield dict(row), ma


def build(db_path: str) -> dict:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    run_id = conn.execute(
        "SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1"
    ).fetchone()[0]
    labels = _sheet_labels(conn, run_id)
    identities = _identity_map(conn, run_id)

    status_counts = {s: 0 for s in STATUSES}
    for row in conn.execute(
        "SELECT status, COUNT(*) n FROM dimension_annotations WHERE run_id=? GROUP BY status",
        (run_id,),
    ):
        status_counts[row["status"]] = row["n"]

    property_status = Counter()
    supported_unassociated = Counter()
    for row in conn.execute(
        "SELECT status, property_status, identity_scope FROM dimension_annotations WHERE run_id=?",
        (run_id,),
    ):
        property_status[(row["status"], row["property_status"])] += 1
        if row["status"] == "supported" and not row["identity_scope"]:
            supported_unassociated[row["property_status"]] += 1

    subjects: dict[tuple, list] = defaultdict(list)
    for row, ma in _subject_rows(conn, run_id):
        key = (
            ma.get("subject_identifier"),
            row.get("property_name"),
            row.get("orientation"),
            row.get("identity_scope"),
        )
        subjects[key].append(
            {
                "sheet": labels.get(row["page_uid"], "SHEET-?"),
                "value": row.get("printed_value"),
                "unit": row.get("printed_unit"),
                "view": (row.get("view_key") or "")[:8] or None,
                "kind": ma.get("kind"),
                "v2_evidence_comparison_eligible": ma.get("comparison_eligible"),
            }
        )

    subject_summary = []
    for key, observations in sorted(subjects.items(), key=lambda kv: (-len(kv[1]), str(kv[0]))):
        sheets = sorted({o["sheet"] for o in observations})
        values = Counter(o["value"] for o in observations)
        subject_summary.append(
            {
                "subject": key[0],
                "property": key[1],
                "direction": key[2],
                "identity_scope": key[3],
                "observations": len(observations),
                "sheets": sheets,
                "values": {str(k): v for k, v in sorted(values.items(), key=lambda kv: str(kv[0]))},
                "comparison_eligible_values": sorted(
                    {o["v2_evidence_comparison_eligible"] for o in observations}, key=str
                ),
            }
        )

    report = _native_report(conn, run_id)

    comparisons = []
    for row, payload in _comparison_rows(conn, run_id):
        src = payload.get("source") or {}
        tgt = payload.get("target") or {}
        rel = payload.get("relationship") or {}
        src_geo = src.get("evidence_geometry") or {}
        tgt_geo = tgt.get("evidence_geometry") or {}
        source_value = src.get("value")
        target_value = tgt.get("value")
        equal = None
        if source_value is not None and target_value is not None:
            denom = max(abs(float(source_value)), abs(float(target_value)), 1e-9)
            equal = abs(float(source_value) - float(target_value)) / denom <= 0.02
        comparisons.append(
            {
                "comparison_state": payload.get("comparison_state"),
                "outcome": payload.get("outcome"),
                "scope": payload.get("scope"),
                "pipeline": payload.get("pipeline"),
                "element_identifier": payload.get("element_identifier"),
                "element_type": payload.get("element_type"),
                "property_name": payload.get("property_name"),
                "direction": payload.get("direction"),
                "source_value": source_value,
                "target_value": target_value,
                "source_unit": src.get("unit"),
                "target_unit": tgt.get("unit"),
                "equality_recomputed": equal,
                "source_sheet": labels.get(payload.get("source_page_uid"), "SHEET-?"),
                "target_sheet": labels.get(payload.get("target_page_uid"), "SHEET-?"),
                "source_revision": payload.get("source_revision"),
                "target_revision": payload.get("target_revision"),
                "source_view_key": payload.get("source_view_key"),
                "target_view_key": payload.get("target_view_key"),
                "source_observation_view": (payload.get("source_observation_view_key") or "")[:8] or None,
                "target_observation_view": (payload.get("target_observation_view_key") or "")[:8] or None,
                "view_relationship_established": payload.get("view_relationship_established"),
                "correspondence_basis": payload.get("correspondence_basis"),
                "relationship_kind": rel.get("kind"),
                "relationship_edge_basis": rel.get("edge_basis"),
                "revision_claim": rel.get("revision_claim"),
                "binding_status": rel.get("binding_status"),
                "evidence_authority": payload.get("evidence_authority"),
                "provenance_class": payload.get("provenance_class"),
                "evidence_completeness": {
                    "source_identifier": bool(src.get("source_identifier")),
                    "target_identifier": bool(tgt.get("source_identifier")),
                    "source_coordinates": src.get("pdf_x") is not None and src.get("pdf_y") is not None,
                    "target_coordinates": tgt.get("pdf_x") is not None and tgt.get("pdf_y") is not None,
                    "source_geometry": bool(src_geo),
                    "target_geometry": bool(tgt_geo),
                    "source_scale": src_geo.get("declared_scale"),
                    "target_scale": tgt_geo.get("declared_scale"),
                    "relationship_present": bool(rel),
                },
            }
        )

    refs = Counter()
    for row in conn.execute(
        "SELECT reference_type, resolution_status, COUNT(*) n FROM 'references' WHERE run_id=? GROUP BY 1,2",
        (run_id,),
    ):
        refs[f"{row['reference_type']}:{row['resolution_status']}"] = row["n"]

    view_links = None
    installed_root = (Path(os.environ.get("LOCALAPPDATA", ".")) / "Teikningayfirferd").resolve()
    db_resolved = Path(db_path).resolve()
    if installed_root == db_resolved or installed_root in db_resolved.parents:
        view_links = {"skipped": "refusing to open installed user data"}
    else:
        try:
            from bim_engine.index_store import IndexStore
            from bim_engine.storage import Database
            from bim_engine.view_references import build_view_reference_graph

            store = Database(db_path)
            try:
                projection = build_view_reference_graph(store, IndexStore(store), run_id)
                missing = Counter()
                for link in projection.links:
                    if not link.admitted:
                        for reason in link.missing_evidence:
                            missing[reason] += 1
                        if link.comparison_refusal_reason:
                            missing[f"refusal:{link.comparison_refusal_reason}"] += 1
                view_links = {
                    "counts": dict(projection.counts),
                    "by_status": dict(projection.by_status),
                    "unresolved_missing_evidence": dict(sorted(missing.items())),
                }
            finally:
                store.close()
        except Exception as exc:  # pragma: no cover - diagnostic path
            view_links = {"error": f"{type(exc).__name__}: {exc}"}

    identity_count = conn.execute(
        "SELECT COUNT(*) FROM drawing_identities WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    page_count = conn.execute(
        "SELECT COUNT(*) FROM pages"
    ).fetchone()[0]
    chains = conn.execute(
        "SELECT COUNT(*) FROM dimension_chains WHERE run_id=?", (run_id,)
    ).fetchone()[0]

    out = {
        "scope": "CORE-Q8 real 44-sheet engineering detection funnel (sanitized)",
        "run": {
            "run_id": run_id,
            "pages": page_count,
            "drawing_identities": identity_count,
            "dimension_chains": chains,
        },
        "annotation_status": status_counts,
        "annotation_property_status": {
            f"{status}:{prop}": n for (status, prop), n in sorted(property_status.items(), key=lambda kv: str(kv[0]))
        },
        "supported_without_subject_by_property_status": dict(sorted(supported_unassociated.items(), key=lambda kv: str(kv[0]))),
        "subjects": {
            "observations": sum(len(v) for v in subjects.values()),
            "distinct_marks": len({k[0] for k in subjects}),
            "distinct_identities": len(subjects),
            "by_property": dict(Counter(k[1] for k in subjects for _ in subjects[k])),
            "records": subject_summary,
        },
        "pair_funnel": {
            "related_page_pairs": report.get("related_page_pairs"),
            "pairs_considered": report.get("pairs_considered"),
            "pairs_admitted": report.get("pairs_admitted"),
            "pairs_refused": report.get("pairs_refused"),
            "pairs_suppressed_by_subject_anchor": report.get("pairs_suppressed_by_subject_anchor"),
            "related_page_pairs_without_subject": report.get("related_page_pairs_without_subject"),
            "comparisons_inserted": report.get("comparisons_inserted"),
            "comparisons_deduplicated": report.get("comparisons_deduplicated"),
            "findings_inserted": report.get("findings_inserted"),
            "refusal_counts": report.get("refusal_counts") or {},
            "cross_view_status": report.get("cross_view_status"),
            "cross_view_pairs_considered": report.get("cross_view_pairs_considered"),
            "cross_view_pairs_admitted": report.get("cross_view_pairs_admitted"),
            "cross_view_pairs_refused": report.get("cross_view_pairs_refused"),
            "cross_view_distinct_views": report.get("cross_view_distinct_views"),
            "view_reference_status": report.get("view_reference_status"),
            "view_reference_subject_pairs_considered": report.get("view_reference_subject_pairs_considered"),
            "view_reference_subject_pairs_admitted": report.get("view_reference_subject_pairs_admitted"),
            "view_reference_subject_pairs_refused": report.get("view_reference_subject_pairs_refused"),
            "cross_revision_status": report.get("cross_revision_status"),
            "engineering_complete": report.get("engineering_complete"),
        },
        "references": dict(sorted(refs.items())),
        "view_links": view_links,
        "comparisons": {
            "count": len(comparisons),
            "by_state": dict(Counter(c["comparison_state"] for c in comparisons)),
            "by_outcome": dict(Counter(c["outcome"] for c in comparisons)),
            "by_scope": dict(Counter(c["scope"] for c in comparisons)),
            "by_relationship_basis": dict(
                Counter(c["relationship_edge_basis"] for c in comparisons)
            ),
            "view_relationship_established": sum(
                1 for c in comparisons if c["view_relationship_established"]
            ),
            "records": comparisons,
        },
        "audit": {
            "all_comparisons_type_level": all(
                c["scope"] == "type_level" for c in comparisons
            ),
            "all_comparisons_equality_recomputed": all(
                c["equality_recomputed"] is True for c in comparisons
            ),
            "all_evidence_complete": all(
                all(
                    v
                    for k, v in c["evidence_completeness"].items()
                    if k not in ("source_scale", "target_scale")
                )
                for c in comparisons
            ),
            "records_without_relationship_provenance": sum(
                1 for c in comparisons if not c["evidence_completeness"]["relationship_present"]
            ),
        },
    }
    conn.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="isolated copy of the run database")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    payload = build(args.db)
    Path(args.out).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: payload[k] for k in ("run", "annotation_status", "pair_funnel")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
