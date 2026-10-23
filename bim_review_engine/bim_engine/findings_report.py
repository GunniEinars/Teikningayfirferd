"""Phase 3 reporting: structured candidate findings, coverage and human output.

The output contract is versioned and separate from the Phase 2 index reports and
from the legacy dashboard export format. It preserves enough structure for a future
dashboard adapter, and it never claims that all engineering discrepancies were
found: coverage is reported per layer (PDF extraction, reference extraction,
relationship resolution, rule evaluation) and uncertainty is reported explicitly.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .constants import (
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_DEFERRED_VISUAL,
    EVAL_FAILED,
    EVAL_INSUFFICIENT,
    EVAL_NOT_APPLICABLE,
    RULE_SET_VERSION,
)
from .findings_store import FindingsStore
from .index_store import IndexStore
from .rules import ALL_RULES
from .storage import Database

REPORT_TYPE = "bim_review_engine.finding_candidates"
REPORT_VERSION = 1


def _finding_payload(store: FindingsStore, row) -> dict:
    evidence = [
        {
            "side": e["side"],
            "role": e["role"],
            "page_uid": e["page_uid"],
            "rel_path": e["rel_path"],
            "block_no": e["block_no"],
            "line_no": e["line_no"],
            "span_no": e["span_no"],
            "anchor_key": e["anchor_key"],
            "reference_id": e["reference_id"],
            "marker_id": e["marker_id"],
            "target_identifier": e["target_identifier"],
            "anchor_text": e["anchor_text"],
            "x0": e["x0"],
            "y0": e["y0"],
            "x1": e["x1"],
            "y1": e["y1"],
            "note": e["note"],
        }
        for e in store.get_evidence(row["finding_id"])
    ]
    drawings = [
        {
            "relation": d["relation"],
            "page_uid": d["page_uid"],
            "drawing_identifier": d["drawing_identifier"],
            "rel_path": d["rel_path"],
        }
        for d in store.get_finding_drawings(row["finding_id"])
    ]
    return {
        "finding_id": row["finding_id"],
        "finding_fingerprint": row["finding_fingerprint"],
        "group_key": row["group_key"],
        "rule_id": row["rule_id"],
        "rule_version": row["rule_version"],
        "rule_set_version": row["rule_set_version"],
        "category": row["category"],
        "confidence": row["confidence"],
        "severity": row["severity"],
        "machine_status": row["machine_status"],
        "review_status": row["review_status"],
        "review_note": row["review_note"],
        "title_is": row["title_is"],
        "summary_is": row["summary_is"],
        "detail_is": row["detail_is"],
        "reviewer_action_is": row["reviewer_action_is"],
        "uncertainty_is": row["uncertainty_is"],
        "source_identifier": row["source_identifier"],
        "target_identifiers": json.loads(row["target_identifiers_json"]) if row["target_identifiers_json"] else [],
        "comparison": json.loads(row["comparison_json"]) if row["comparison_json"] else {},
        "detection_id": row["detection_id"],
        "first_seen_detection_id": row["first_seen_detection_id"],
        "last_seen_detection_id": row["last_seen_detection_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "drawings": drawings,
        "evidence": evidence,
    }


def build_rule_execution_summary(db: Database, run_id: str, detection_id: str) -> list[dict]:
    store = FindingsStore(db)
    rule_defs = {r["rule_id"]: r for r in store.list_rule_definitions()}
    eval_counts = store.evaluation_counts(detection_id)
    finding_by_rule = store.finding_counts(run_id)["by_rule"]

    summary = []
    for state in store.rule_states(detection_id):
        rid = state["rule_id"]
        counts = eval_counts.get(rid, {})
        examined = 0
        applicable = 0
        for r in db.conn.execute(
            "SELECT COALESCE(SUM(records_examined),0) ex, COALESCE(SUM(records_applicable),0) ap "
            "FROM rule_evaluations WHERE detection_id = ? AND rule_id = ?",
            (detection_id, rid),
        ):
            examined = int(r["ex"])
            applicable = int(r["ap"])
        d = rule_defs.get(rid)
        summary.append(
            {
                "rule_id": rid,
                "rule_version": state["rule_version"],
                "category": d["category"] if d else None,
                "title_is": d["title_is"] if d else None,
                "description_is": d["description_is"] if d else None,
                "default_severity": d["default_severity"] if d else None,
                "status": state["status"],
                "error": state["error"],
                "records_examined": examined,
                "records_applicable": applicable,
                "evaluations": counts,
                "findings": finding_by_rule.get(rid, 0),
            }
        )
    return summary


def _layer_counts(db: Database, run_id: str) -> dict:
    run = db.get_run(run_id)
    page_counts = db.count_run_pages_by_status(run_id)
    store = IndexStore(db)
    index_states = store.count_index_states(run_id)
    derived = store.count_derived(run_id)
    resolution = store.resolution_counts(run_id)
    ref_types = store.reference_type_counts(run_id)
    return {
        "extraction": {
            "pages_total": db.total_pages_for_run(run_id),
            "pages_by_status": page_counts,
            "manifest_fingerprint": run["source_root_hash"] if run else None,
        },
        "reference_extraction": {
            "pages_indexed": index_states.get("indexed", 0),
            "pages_index_failed": index_states.get("failed", 0),
            "drawing_identities": derived["identities"],
            "markers": derived["markers"],
            "references": derived["references"],
            "references_by_type": ref_types,
        },
        "relationship_resolution": {
            "resolved_unique": resolution.get("resolved_unique", 0),
            "resolved_self": resolution.get("resolved_self", 0),
            "ambiguous": resolution.get("ambiguous", 0),
            "target_absent": resolution.get("target_absent", 0),
            "insufficient": resolution.get("insufficient", 0),
            "invalid": resolution.get("invalid", 0),
            "graph_nodes": derived["nodes"],
            "graph_edges": derived["edges"],
        },
    }


def build_findings_inventory(db: Database, run_id: str) -> list[dict]:
    """One evidence-correct row per persisted finding, for companion inventories.

    Source drawings come from the authoritative ``finding_drawings`` relation and
    the observed source-page evidence, never from ``findings.source_identifier``
    (which is intentionally NULL for R-D1) and never from a marker label. Target
    identifiers are reported separately, with their resolution state and whether
    a target PDF actually exists. This is a read-only projection.
    """
    from .drawing_evidence import build_finding_evidence

    rows: list[dict] = []
    for f in FindingsStore(db).list_findings(run_id):
        ev = build_finding_evidence(db, run_id, int(f["finding_id"]))
        sources: list[str] = []
        source_locations: list[str] = []
        for side in ev.get("source_locations") or []:
            if side.get("observed_evidence") is False:
                continue
            ident = side.get("drawing_identifier")
            if ident and ident not in sources:
                sources.append(ident)
            loc = side.get("location") or {}
            point = loc.get("point") or {}
            coords = ""
            if point:
                try:
                    coords = f" ({float(point['x']):.1f}, {float(point['y']):.1f})"
                except (KeyError, TypeError, ValueError):
                    coords = ""
            page = side.get("page_index")
            page_text = f"p.{int(page) + 1}" if page is not None else "p.?"
            role = side.get("evidence_role") or "evidence"
            label = side.get("marker_label") or side.get("reference_identifier") or ""
            source_locations.append(
                f"{ident or '—'} {page_text}{coords} [{role}{(': ' + str(label)) if label else ''}]"
            )
        target_refs = ev.get("target_references") or []
        target_drawings = [r.get("reference_identifier") for r in target_refs if r.get("reference_identifier")]
        target_states = [
            f"{r.get('reference_identifier')}: {r.get('resolution_status')}"
            f"{'' if (r.get('pdf') or {}).get('available') else ' (no PDF)'}"
            for r in target_refs
        ]
        rows.append({
            "finding_id": int(f["finding_id"]),
            "rule": f["rule_id"],
            "category": f["category"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "review_status": f["review_status"],
            "source_drawings": "; ".join(sources),
            "source_locations": "; ".join(source_locations),
            "target_drawings": "; ".join(target_drawings),
            "target_resolution": "; ".join(target_states),
            "title_is": f["title_is"],
            "summary_is": f["summary_is"],
            "uncertainty_is": f["uncertainty_is"] or "",
            "fingerprint": f["finding_fingerprint"],
        })
    return rows


def build_finding_candidates(db: Database, run_id: str, detection_id: str | None = None) -> dict:
    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    store = FindingsStore(db)
    det = store.get_detection(detection_id) if detection_id else store.latest_detection(run_id)
    if det is None:
        raise KeyError(f"no detection pass found for run {run_id}")

    findings = store.list_findings(run_id)
    candidates = [_finding_payload(store, f) for f in findings]

    evaluations = store.evaluation_counts(det["detection_id"])
    totals: dict[str, int] = {}
    for counts in evaluations.values():
        for outcome, n in counts.items():
            totals[outcome] = totals.get(outcome, 0) + n

    rule_summary = build_rule_execution_summary(db, run_id, det["detection_id"])
    layers = _layer_counts(db, run_id)

    insufficient_records = sum(
        int(r["n"]) for r in db.conn.execute(
            "SELECT COALESCE(SUM(records_examined),0) n FROM rule_evaluations "
            "WHERE detection_id = ? AND outcome = ?",
            (det["detection_id"], EVAL_INSUFFICIENT),
        )
    )
    deferred_records = sum(
        int(r["n"]) for r in db.conn.execute(
            "SELECT COALESCE(SUM(records_examined),0) n FROM rule_evaluations "
            "WHERE detection_id = ? AND outcome = ?",
            (det["detection_id"], EVAL_DEFERRED_VISUAL),
        )
    )

    try:
        selected_rules = sorted(set(json.loads(det["selected_rules_json"] or "[]")))
    except (TypeError, ValueError):
        selected_rules = []
    if not selected_rules:
        selected_rules = sorted(rule["rule_id"] for rule in rule_summary)
    all_rule_ids = sorted(rule.rule_id for rule in ALL_RULES)
    pending_rules = sum(
        1 for r in rule_summary if r["status"] in ("pending", "running")
    )
    missing_rules = len(set(selected_rules) - {r["rule_id"] for r in rule_summary})
    engineering_complete = (
        selected_rules == all_rule_ids
        and bool(rule_summary)
        and all(r["status"] == "completed" for r in rule_summary)
        and missing_rules == 0
    )

    coverage = {
        **layers,
        "rule_evaluation": {
            "detection_id": det["detection_id"],
            "rules_total": len(rule_summary),
            "rules_selected": selected_rules,
            "full_applicable_ruleset": selected_rules == all_rule_ids,
            "engineering_evaluation_complete": engineering_complete,
            "rules_completed": sum(1 for r in rule_summary if r["status"] == "completed"),
            "rules_failed": sum(1 for r in rule_summary if r["status"] == "failed"),
            "rules_pending": pending_rules + missing_rules,
            "rules_skipped": missing_rules,
            "evaluations_by_outcome": totals,
            "candidate_evaluations": totals.get(EVAL_CANDIDATE, 0),
            "clean_evaluations": totals.get(EVAL_CLEAN, 0),
            "not_applicable_evaluations": totals.get(EVAL_NOT_APPLICABLE, 0),
            "insufficient_evidence_records": insufficient_records,
            "deferred_visual_records": deferred_records,
            "failed_evaluations": totals.get(EVAL_FAILED, 0),
            "candidates_produced": len(candidates),
            "stale_findings_not_redetected": store.count_stale_findings(run_id, det["detection_id"]),
        },
        "distinctions": {
            "pdf_extraction_coverage": "pages extracted / total pages",
            "reference_extraction_coverage": "pages indexed / total pages",
            "relationship_coverage": "references resolved to a unique target / total references",
            "rule_coverage": "rule scopes evaluated with a decisive outcome / scopes examined",
            "full_engineering_coverage": "NOT claimed: visual/AI analysis of drawing content is deferred to Phase 4",
        },
    }

    uncertainty_summary = {
        "insufficient_evidence_records": insufficient_records,
        "deferred_visual_records": deferred_records,
        "findings_requiring_visual_review": sum(
            1 for c in candidates if c["confidence"] == "requires_visual_review"
        ),
        "possible_inconsistencies": sum(
            1 for c in candidates if c["confidence"] == "possible_inconsistency"
        ),
        "deferred_rules": [
            r["rule_id"] for r in rule_summary
            if r["status"] == "completed" and r["records_applicable"] == 0
        ],
    }

    return {
        "report_type": REPORT_TYPE,
        "report_version": REPORT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analysis": {
            "run_id": run_id,
            "detection_id": det["detection_id"],
            "rule_set_version": det["rule_set_version"],
            "engine_version": det["engine_version"],
            "schema_version": det["schema_version"],
            "status": det["status"],
            "started_at": det["started_at"],
            "completed_at": det["completed_at"],
            "source_manifest_fingerprint": det["manifest_fingerprint"],
            "index_digest": det["index_digest"],
        },
        "source_manifest_fingerprint": det["manifest_fingerprint"],
        "rule_execution_summary": rule_summary,
        "coverage": coverage,
        "uncertainty_summary": uncertainty_summary,
        "candidates": candidates,
        "note": (
            "Candidate findings are machine-detected and evidence-backed. They are "
            "NOT confirmed engineering errors; confidence and engineering severity "
            "are separate fields and human review status is tracked separately."
        ),
    }


def render_findings_human(report: dict) -> str:
    a = report["analysis"]
    cov = report["coverage"]
    ev = cov["rule_evaluation"]
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("BIM DISCREPANCY DETECTION — CANDIDATE FINDINGS (PHASE 3)")
    lines.append("=" * 72)
    lines.append(f"Run ID               : {a['run_id']}")
    lines.append(f"Detection ID         : {a['detection_id']}")
    lines.append(f"Rule-set version     : {a['rule_set_version']}")
    lines.append(f"Detection status     : {a['status']}")
    lines.append(f"Manifest fingerprint : {a['source_manifest_fingerprint']}")
    lines.append("")
    lines.append("RULE EXECUTION")
    for r in report["rule_execution_summary"]:
        outcomes = ", ".join(f"{k}={v}" for k, v in sorted(r["evaluations"].items())) or "-"
        lines.append(
            f"  [{r['rule_id']:<6}] {r['status']:<10} findings={r['findings']:<3} "
            f"examined={r['records_examined']:<4} applicable={r['records_applicable']:<4} {outcomes}"
        )
    lines.append("")
    lines.append("COVERAGE (layered — different measurements, not interchangeable)")
    for layer in ("extraction", "reference_extraction", "relationship_resolution", "rule_evaluation"):
        lines.append(f"  {layer}:")
        for k, v in cov[layer].items():
            if isinstance(v, dict):
                continue
            lines.append(f"    - {k:<32}: {v}")
    lines.append("")
    lines.append(f"CANDIDATE FINDINGS : {len(report['candidates'])}")
    for c in report["candidates"]:
        lines.append(
            f"  [{c['finding_id']:<4}] {c['severity']:<7} {c['confidence']:<24} "
            f"{c['rule_id']:<6} {c['title_is']}"
        )
        lines.append(f"         {c['summary_is']}")
        lines.append(f"         fingerprint={c['finding_fingerprint'][:16]}…")
    lines.append("")
    lines.append("UNCERTAINTY / DEFERRED")
    us = report["uncertainty_summary"]
    lines.append(f"  Insufficient-evidence records : {us['insufficient_evidence_records']}")
    lines.append(f"  Deferred visual-analysis records : {us['deferred_visual_records']}")
    lines.append(f"  Possible inconsistencies : {us['possible_inconsistencies']}")
    lines.append(f"  Deferred rules (0 applicable): {', '.join(us['deferred_rules']) or '-'}")
    lines.append("")
    lines.append(
        "NOTE: This report lists machine-detected candidates, not confirmed "
        "engineering errors. It does not claim the collection is free of other issues."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_finding_reports(
    db: Database, run_id: str, reports_dir: str | Path, detection_id: str | None = None
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report = build_finding_candidates(db, run_id, detection_id=detection_id)
    det_id = report["analysis"]["detection_id"]
    json_path = reports_dir / f"{run_id}_{det_id}_finding_candidates.json"
    txt_path = reports_dir / f"{run_id}_{det_id}_findings.txt"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text(render_findings_human(report), encoding="utf-8")
    return json_path, txt_path


def export_detection_report_alias(
    db: Database, run_id: str, reports_dir: str | Path, detection_id: str | None = None
) -> Path:
    """Also write a run-scoped, detection-independent alias path."""
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report = build_finding_candidates(db, run_id, detection_id=detection_id)
    path = reports_dir / f"{run_id}_finding_candidates.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Rule coverage report
# ---------------------------------------------------------------------------


def build_rule_coverage(db: Database, run_id: str, detection_id: str | None = None) -> dict:
    store = FindingsStore(db)
    det = store.get_detection(detection_id) if detection_id else store.latest_detection(run_id)
    if det is None:
        raise KeyError(f"no detection pass found for run {run_id}")
    return {
        "report_type": "bim_review_engine.rule_coverage",
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "detection_id": det["detection_id"],
        "rule_set_version": det["rule_set_version"],
        "status": det["status"],
        "layers": _layer_counts(db, run_id),
        "rules": build_rule_execution_summary(db, run_id, det["detection_id"]),
        "finding_counts": store.finding_counts(run_id),
        "groups": [dict(g) for g in store.list_groups(run_id)],
        "note": (
            "A rule with records_applicable == 0 did not cover the collection. "
            "Insufficient/deferred evaluations are reported, never hidden."
        ),
    }


def render_rule_coverage_human(cov: dict) -> str:
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("BIM DISCREPANCY DETECTION — RULE COVERAGE (PHASE 3)")
    lines.append("=" * 72)
    lines.append(f"Run ID            : {cov['run_id']}")
    lines.append(f"Detection ID      : {cov['detection_id']}")
    lines.append(f"Rule-set version  : {cov['rule_set_version']}")
    lines.append(f"Status            : {cov['status']}")
    lines.append("")
    lines.append(f"{'rule':<7} {'status':<10} {'examined':>9} {'applicable':>11} {'findings':>9}")
    for r in cov["rules"]:
        lines.append(
            f"{r['rule_id']:<7} {r['status']:<10} {r['records_examined']:>9} "
            f"{r['records_applicable']:>11} {r['findings']:>9}  {r['title_is']}"
        )
    lines.append("")
    lines.append("EVALUATION OUTCOMES PER RULE")
    for r in cov["rules"]:
        if r["evaluations"]:
            lines.append(f"  {r['rule_id']}: " + ", ".join(f"{k}={v}" for k, v in sorted(r["evaluations"].items())))
    lines.append("")
    fc = cov["finding_counts"]
    lines.append(f"FINDINGS : total={fc['total']}  by_severity={fc['by_severity']}")
    lines.append(f"           by_confidence={fc['by_confidence']}  review={fc['by_review_status']}")
    lines.append("")
    lines.append(
        "NOTE: rule coverage is not engineering-analysis coverage. Visual/AI "
        "verification of drawing content is deferred to Phase 4."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_rule_coverage(
    db: Database, run_id: str, reports_dir: str | Path, detection_id: str | None = None
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    cov = build_rule_coverage(db, run_id, detection_id=detection_id)
    json_path = reports_dir / f"{run_id}_{cov['detection_id']}_rule_coverage.json"
    txt_path = reports_dir / f"{run_id}_{cov['detection_id']}_rule_coverage.txt"
    json_path.write_text(json.dumps(cov, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text(render_rule_coverage_human(cov), encoding="utf-8")
    return json_path, txt_path


def finding_detail_json(db: Database, finding_id: int) -> dict:
    store = FindingsStore(db)
    row = store.get_finding(finding_id)
    if row is None:
        raise KeyError(f"finding not found: {finding_id}")
    return _finding_payload(store, row)
