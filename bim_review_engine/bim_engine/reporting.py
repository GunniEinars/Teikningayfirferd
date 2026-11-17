"""Coverage reporting: machine-readable JSON and a human-readable summary.

Reports describe ingestion/extraction coverage only. They must never claim that
engineering discrepancies were analysed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .constants import (
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
    RUN_COMPLETED,
)
from .storage import Database


def build_coverage(db: Database, run_id: str, duration_s: float | None = None) -> dict:
    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    page_counts = db.count_run_pages_by_status(run_id)
    file_counts = db.count_run_files_by_status(run_id)

    extracted = page_counts.get(PAGE_EXTRACTED, 0)
    alternative = page_counts.get(PAGE_ALTERNATIVE_REQUIRED, 0)
    failed = page_counts.get(PAGE_FAILED, 0)
    pending = page_counts.get(PAGE_PENDING, 0)
    processing = page_counts.get(PAGE_PROCESSING, 0)
    incomplete = pending + processing
    total_pages = db.total_pages_for_run(run_id)

    files = []
    for rf in db.get_run_files(run_id):
        files.append(
            {
                "rel_path": rf["rel_path"],
                "sha256": rf["sha256"],
                "size_bytes": rf["size_bytes"],
                "page_count": rf["page_count"],
                "status": rf["status"],
                "first_error": rf["first_error"],
            }
        )

    errors = [
        {
            "stage": e["stage"],
            "error_type": e["error_type"],
            "message": e["message"],
            "run_file_id": e["run_file_id"],
            "page_index": e["page_index"],
        }
        for e in db.get_errors(run_id)
    ]

    coverage = {
        "report_type": "bim_review_engine.extraction_coverage",
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": {
            "run_id": run_id,
            "status": run["status"],
            "created_at": run["created_at"],
            "started_at": run["started_at"],
            "completed_at": run["completed_at"],
            "source_root": run["source_root"],
            "source_root_hash": run["source_root_hash"],
            "engine_version": run["engine_version"],
            "schema_version": run["schema_version"],
            "min_native_text_chars": run["min_native_text_chars"],
        },
        "database_location": str(db.db_path),
        "duration_s": duration_s,
        "files": {
            "discovered_pdf": len(files),
            "by_status": file_counts,
            "entries": files,
        },
        "pages": {
            "total": total_pages,
            "extracted": extracted,
            "alternative_required": alternative,
            "failed": failed,
            "incomplete": incomplete,
            "reused": db.count_reused_run_pages(run_id),
        },
        "text_spans_total": db.count_run_spans(run_id),
        "errors": errors,
        "extraction_stage_complete": (run["status"] == RUN_COMPLETED),
        "counts_reconcile": (extracted + alternative + failed + incomplete) == total_pages,
        "note": (
            "Extraction/ingestion coverage only. No engineering discrepancy "
            "analysis has been performed."
        ),
    }
    return coverage


def render_human(coverage: dict) -> str:
    r = coverage["run"]
    f = coverage["files"]
    p = coverage["pages"]
    lines = []
    lines.append("=" * 72)
    lines.append("BIM DRAWING INGESTION — EXTRACTION COVERAGE REPORT")
    lines.append("=" * 72)
    lines.append(f"Run ID               : {r['run_id']}")
    lines.append(f"Run status           : {r['status']}")
    lines.append(f"Input directory      : {r['source_root']}")
    lines.append(f"Manifest fingerprint : {r['source_root_hash']}")
    lines.append(f"Engine / schema      : {r['engine_version']} / v{r['schema_version']}")
    lines.append(f"Created / completed  : {r['created_at']}  /  {r['completed_at']}")
    lines.append("")
    lines.append("FILES")
    lines.append(f"  Discovered PDF files : {f['discovered_pdf']}")
    for status, n in sorted(f["by_status"].items()):
        lines.append(f"    - {status:<20}: {n}")
    lines.append("")
    lines.append("PAGES")
    lines.append(f"  Total pages          : {p['total']}")
    lines.append(f"  Successfully extracted: {p['extracted']}")
    lines.append(f"  Alternative required : {p['alternative_required']}")
    lines.append(f"  Failed extraction    : {p['failed']}")
    lines.append(f"  Remaining incomplete : {p['incomplete']}")
    lines.append(f"  Reused from previous : {p['reused']}")
    lines.append("")
    lines.append(f"TOTAL TEXT SPANS       : {coverage['text_spans_total']}")
    if coverage.get("duration_s") is not None:
        lines.append(f"Processing duration    : {coverage['duration_s']} s")
    lines.append(f"Database location      : {coverage['database_location']}")
    lines.append(
        f"Counts reconcile       : {'YES' if coverage['counts_reconcile'] else 'NO'}"
    )
    lines.append(
        f"Extraction stage complete: {'YES' if coverage['extraction_stage_complete'] else 'NO'}"
    )
    if coverage["errors"]:
        lines.append("")
        lines.append(f"ERRORS / WARNINGS ({len(coverage['errors'])})")
        for e in coverage["errors"][:25]:
            loc = e["run_file_id"] if e["run_file_id"] is not None else "-"
            pg = e["page_index"] if e["page_index"] is not None else "-"
            lines.append(
                f"  [{e['stage']}/{e['error_type']}] file={loc} page={pg} :: {e['message']}"
            )
        if len(coverage["errors"]) > 25:
            lines.append(f"  ... {len(coverage['errors']) - 25} more (see JSON report)")
    lines.append("")
    lines.append(
        "NOTE: This report covers PDF ingestion/extraction ONLY. It does not "
        "analyse drawings for engineering discrepancies."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_reports(
    db: Database,
    run_id: str,
    reports_dir: str | Path,
    duration_s: float | None = None,
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    coverage = build_coverage(db, run_id, duration_s=duration_s)
    json_path = reports_dir / f"{run_id}_coverage.json"
    md_path = reports_dir / f"{run_id}_summary.txt"
    json_path.write_text(
        json.dumps(coverage, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path.write_text(render_human(coverage), encoding="utf-8")
    return json_path, md_path


# ---------------------------------------------------------------------------
# Phase 2: drawing-intelligence index coverage
# ---------------------------------------------------------------------------

def _identity_rows(db: Database, run_id: str) -> list[dict]:
    from .identity_guard import effective_identity

    rows = db.conn.execute(
        "SELECT d.page_uid, d.full_identifier, d.filename_identifier, d.titleblock_identifier, "
        "d.agreement, d.drawing_type, d.drawing_title, d.drawing_category, d.discipline, "
        "d.revision_issue, d.scale, rf.rel_path, "
        "d.evidence_json "
        "FROM drawing_identities d "
        "LEFT JOIN run_pages rp ON rp.run_id = d.run_id AND rp.page_uid = d.page_uid "
        "LEFT JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE d.run_id = ? ORDER BY rf.rel_path",
        (run_id,),
    ).fetchall()
    out: list[dict] = []
    for row in rows:
        # EV-15B-8J: the guard's effective view. A rejected sheet number is
        # reported exactly like a page with no number; the guard evidence itself
        # is not part of this coverage projection.
        effective = effective_identity(row)
        out.append(
            {
                key: effective[key]
                for key in effective.keys()
                if key != "evidence_json"
            }
        )
    return out


def build_index_coverage(db: Database, run_id: str, duration_s: float | None = None) -> dict:
    """Coverage/quality report for the Phase 2 indexing layer.

    Detection quality and coverage are reported separately: a high reference
    count is never presented as evidence of accuracy.
    """
    from .constants import INDEX_FAILED, INDEX_INDEXED, INDEX_PENDING, INDEX_PROCESSING
    from .index_store import IndexStore

    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    store = IndexStore(db)
    meta = store.get_index_meta(run_id)
    states = store.count_index_states(run_id)
    derived = store.count_derived(run_id)
    ref_types = store.reference_type_counts(run_id)
    resolution = store.resolution_counts(run_id)

    identities = _identity_rows(db, run_id)
    disagreements = [i for i in identities if i["agreement"] == "disagree"]
    unresolved = db.conn.execute(
        'SELECT reference_type, resolution_status, COUNT(*) n FROM "references" '
        "WHERE run_id = ? AND resolution_status NOT IN ('resolved_unique','resolved_self') "
        "GROUP BY reference_type, resolution_status ORDER BY reference_type, resolution_status",
        (run_id,),
    ).fetchall()
    top_targets = db.conn.execute(
        'SELECT normalized_identifier, COUNT(*) n FROM "references" WHERE run_id = ? '
        "GROUP BY normalized_identifier ORDER BY n DESC LIMIT 25",
        (run_id,),
    ).fetchall()
    absent_targets = db.conn.execute(
        'SELECT normalized_identifier, COUNT(*) n FROM "references" WHERE run_id = ? '
        "AND resolution_status = 'target_absent' GROUP BY normalized_identifier ORDER BY n DESC LIMIT 25",
        (run_id,),
    ).fetchall()

    page_counts = db.count_run_pages_by_status(run_id)
    total_pages = db.total_pages_for_run(run_id)
    indexed = states.get(INDEX_INDEXED, 0)
    failed = states.get(INDEX_FAILED, 0)
    pending = states.get(INDEX_PENDING, 0) + states.get(INDEX_PROCESSING, 0)

    return {
        "report_type": "bim_review_engine.index_coverage",
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": {
            "run_id": run_id,
            "status": run["status"],
            "source_root": run["source_root"],
            "engine_version": run["engine_version"],
            "schema_version": db.get_meta("schema_version"),
        },
        "indexing": {
            "profile": meta["profile"] if meta else None,
            "rule_version": meta["rule_version"] if meta else None,
            "status": meta["status"] if meta else "not_started",
            "started_at": meta["started_at"] if meta else None,
            "completed_at": meta["completed_at"] if meta else None,
            "digest": meta["digest"] if meta else None,
            "pages_total": total_pages,
            "pages_indexed": indexed,
            "pages_failed": failed,
            "pages_not_indexed": pending,
            "duration_s": duration_s,
        },
        "extraction_pages_by_status": page_counts,
        "extracted": {
            "drawing_identities": derived["identities"],
            "titleblock_fields": derived["titleblock_fields"],
            "text_groups": derived["text_groups"],
            "markers": derived["markers"],
            "references": derived["references"],
            "evidence_anchors": derived["evidence_anchors"],
        },
        "reference_types": ref_types,
        "resolution_states": resolution,
        "graph": {"nodes": derived["nodes"], "edges": derived["edges"]},
        "identity_agreement": {
            "agree": sum(1 for i in identities if i["agreement"] == "agree"),
            "disagree": len(disagreements),
            "filename_only": sum(1 for i in identities if i["agreement"] == "filename_only"),
            "titleblock_only": sum(1 for i in identities if i["agreement"] == "titleblock_only"),
            "none": sum(1 for i in identities if i["agreement"] == "none"),
        },
        "disagreements": disagreements,
        "unresolved_breakdown": [dict(r) for r in unresolved],
        "top_referenced_targets": [dict(r) for r in top_targets],
        "absent_targets": [dict(r) for r in absent_targets],
        "note": (
            "Coverage/quality metrics only. Unresolved or ambiguous references are "
            "NOT discrepancies; they are preserved for future review."
        ),
    }


def render_index_human(cov: dict) -> str:
    r = cov["run"]
    ix = cov["indexing"]
    e = cov["extracted"]
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("BIM DRAWING INTELLIGENCE — INDEX COVERAGE REPORT (PHASE 2)")
    lines.append("=" * 72)
    lines.append(f"Run ID               : {r['run_id']}")
    lines.append(f"Input directory      : {r['source_root']}")
    lines.append(f"Engine / schema      : {r['engine_version']} / v{r['schema_version']}")
    lines.append(f"Profile / rules      : {ix['profile']} / {ix['rule_version']}")
    lines.append(f"Index status         : {ix['status']}")
    if ix.get("duration_s") is not None:
        lines.append(f"Index duration       : {ix['duration_s']} s")
    lines.append(f"Graph digest         : {ix['digest']}")
    lines.append("")
    lines.append("PAGES")
    lines.append(f"  Total pages         : {ix['pages_total']}")
    lines.append(f"  Indexed             : {ix['pages_indexed']}")
    lines.append(f"  Failed              : {ix['pages_failed']}")
    lines.append(f"  Not indexed         : {ix['pages_not_indexed']}")
    lines.append("")
    lines.append("EXTRACTED STRUCTURE")
    lines.append(f"  Drawing identities  : {e['drawing_identities']}")
    lines.append(f"  Title-block fields  : {e['titleblock_fields']}")
    lines.append(f"  Reconstructed groups: {e['text_groups']}")
    lines.append(f"  Markers             : {e['markers']}")
    lines.append(f"  References          : {e['references']}")
    lines.append(f"  Evidence anchors    : {e['evidence_anchors']}")
    lines.append("")
    lines.append("REFERENCE TYPES")
    for k, n in sorted(cov["reference_types"].items()):
        lines.append(f"  - {k:<22}: {n}")
    lines.append("")
    lines.append("RESOLUTION STATES")
    for k, n in sorted(cov["resolution_states"].items()):
        lines.append(f"  - {k:<22}: {n}")
    lines.append(f"  Graph nodes/edges   : {cov['graph']['nodes']} / {cov['graph']['edges']}")
    lines.append("")
    ia = cov["identity_agreement"]
    lines.append("IDENTITY AGREEMENT (filename vs title block)")
    lines.append(f"  agree={ia['agree']}  disagree={ia['disagree']}  "
                 f"filename_only={ia['filename_only']}  titleblock_only={ia['titleblock_only']}  none={ia['none']}")
    if cov["unresolved_breakdown"]:
        lines.append("")
        lines.append("UNRESOLVED / AMBIGUOUS BREAKDOWN")
        for u in cov["unresolved_breakdown"]:
            lines.append(f"  - {u['reference_type']:<18} {u['resolution_status']:<16}: {u['n']}")
    if cov["absent_targets"]:
        lines.append("")
        lines.append("TARGETS REFERENCED BUT NOT PRESENT IN THIS COLLECTION")
        for t in cov["absent_targets"]:
            lines.append(f"  - {t['normalized_identifier']}  (x{t['n']})")
    lines.append("")
    lines.append(
        "NOTE: Unresolved/ambiguous references are NOT engineering discrepancies. "
        "This report is coverage/quality only; no mismatch detection was performed."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_index_reports(
    db: Database, run_id: str, reports_dir: str | Path, duration_s: float | None = None
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    cov = build_index_coverage(db, run_id, duration_s=duration_s)
    json_path = reports_dir / f"{run_id}_index.json"
    txt_path = reports_dir / f"{run_id}_index.txt"
    json_path.write_text(json.dumps(cov, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text(render_index_human(cov), encoding="utf-8")
    return json_path, txt_path
