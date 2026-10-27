"""Collect isolated CORE 3B-R GUI acceptance evidence.

Read-only against the disposable GUI roots. The report PDFs are rendered by the
production report builder from the same persisted runs. No installed data,
production database, DEMO21/SLN21, provider, or credential state is touched.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.report_pdf import (  # noqa: E402
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3br\gui")
ENGINE = ROOT / "engine"
OUT = REPO / "snapshots" / "core3br"
PDF_OUT = OUT / "pdf"
PROJECTS = {
    "changed": "prj-3b10000000000001",
    "filenameonly": "prj-3b10000000000002",
    "ambiguous": "prj-3b10000000000003",
    "equal": "prj-3b10000000000004",
}


def _revision_pair_or_refusal(item: dict) -> dict:
    pair = item.get("revision_pair")
    refusal = item.get("revision_pair_refusal")
    if isinstance(pair, dict) and pair:
        return {
            "kind": "admitted",
            "base_identifier": pair.get("base_identifier"),
            "normalized_base_identifier": pair.get("normalized_base_identifier"),
            "admission_reason": pair.get("admission_reason"),
            "identity_evidence": pair.get("identity_evidence"),
            "revision_order_known": pair.get("revision_order_known"),
            "source_revision": (pair.get("source") or {}).get("revision"),
            "target_revision": (pair.get("target") or {}).get("revision"),
            "source_page_uid": (pair.get("source") or {}).get("page_uid"),
            "target_page_uid": (pair.get("target") or {}).get("page_uid"),
            "source_titleblock_identifier": (pair.get("source") or {}).get(
                "titleblock_identifier"
            ),
            "target_titleblock_identifier": (pair.get("target") or {}).get(
                "titleblock_identifier"
            ),
            "attribution_consistent": pair.get("attribution_consistent"),
        }
    if isinstance(refusal, dict) and refusal:
        return {
            "kind": "refused",
            "reason": refusal.get("reason"),
            "base_identifier": refusal.get("base_identifier"),
            "normalized_base_identifier": refusal.get(
                "normalized_base_identifier"
            ),
            "identity_evidence": refusal.get("identity_evidence"),
            "revision_order_known": refusal.get("revision_order_known"),
            "source_revision": refusal.get("source_revision"),
            "target_revision": refusal.get("target_revision"),
            "source_page_uid": refusal.get("source_page_uid"),
            "target_page_uid": refusal.get("target_page_uid"),
        }
    return {}


def project_evidence(name: str, pid: str) -> dict:
    db = Database(ENGINE / pid / "bim_review.sqlite3")
    try:
        run_id = db.conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()[0]
        contract = build_review_contract(db, run_id)
        data = collect_report_data(db, run_id, ReportOptions())
        native = dict(contract.get("native_dimension_comparison") or {})
        analysis_mode = dict(contract.get("analysis_mode") or {})
        v2 = dict(analysis_mode.get("v2") or {})
        identities = []
        for row in db.conn.execute(
            "SELECT page_uid, full_identifier, titleblock_identifier, "
            "filename_identifier, revision_issue, drawing_type, agreement, "
            "evidence_json FROM drawing_identities WHERE run_id = ? "
            "ORDER BY page_uid",
            (run_id,),
        ):
            evidence = json.loads(row["evidence_json"] or "{}")
            identities.append(
                {
                    "page_uid": row["page_uid"],
                    "full_identifier": row["full_identifier"],
                    "titleblock_identifier": row["titleblock_identifier"],
                    "filename_identifier": row["filename_identifier"],
                    "revision": row["revision_issue"],
                    "drawing_type": row["drawing_type"],
                    "agreement": row["agreement"],
                    "ambiguity": evidence.get("ambiguity"),
                    "titleblock_evidence_origin": evidence.get(
                        "titleblock_evidence_origin"
                    ),
                }
            )
        comparisons = []
        for item in (contract.get("comparisons") or {}).get("items") or ():
            pair_or_refusal = _revision_pair_or_refusal(item)
            if not pair_or_refusal:
                continue
            comparisons.append(
                {
                    "comparison_id": item.get("comparison_id"),
                    "kind": item.get("comparison_kind"),
                    "machine_stale": item.get("machine_stale"),
                    "state": item.get("comparison_state"),
                    "classification": item.get("classification"),
                    "source_value": item.get("source_value_normalized"),
                    "target_value": item.get("target_value_normalized"),
                    "revision_proof": pair_or_refusal,
                }
            )
        findings = []
        for f in contract.get("findings") or ():
            if f.get("revision_pair") is None and f.get("category") not in (
                "revision_dimension_change",
            ):
                continue
            findings.append(
                {
                    "finding_id": f.get("finding_id"),
                    "category": f.get("category"),
                    "severity": f.get("severity"),
                    "confidence": f.get("confidence"),
                    "review_status": f.get("review_status"),
                    "machine_stale": f.get("machine_stale"),
                    "summary_is": f.get("summary_is"),
                    "revision_pair": f.get("revision_pair"),
                }
            )
        pdfs = {}
        for kind in ("management", "detailed"):
            target = PDF_OUT / f"core3br-{name}-{kind}.pdf"
            result = build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    report_kind=kind,
                    include_evidence=False,
                    scope="all",
                ),
                output_path=target,
            )
            pdfs[kind] = {
                "path": str(result.output_path),
                "bytes": target.stat().st_size,
            }
        return {
            "project_id": pid,
            "run_id": run_id,
            "source_root": str(ROOT / "projects" / name / "src"),
            "identities": identities,
            "counts": {
                key: contract.get("counts", {}).get(key)
                for key in (
                    "total",
                    "visual",
                    "revision_change_findings",
                    "native_dimension_comparison_findings",
                    "comparisons",
                    "current",
                    "stale",
                    "confirmed_current",
                )
            },
            "comparisons": {
                "count": (contract.get("comparisons") or {}).get("count"),
                "current_count": (contract.get("comparisons") or {}).get(
                    "current_count"
                ),
                "stale_count": (contract.get("comparisons") or {}).get(
                    "stale_count"
                ),
                "current_revision_changes": (
                    contract.get("comparisons") or {}
                ).get("current_revision_changes"),
                "items": comparisons,
            },
            "native_dimension_comparison": {
                key: native.get(key)
                for key in (
                    "status",
                    "version",
                    "pairs_considered",
                    "pairs_admitted",
                    "pairs_refused",
                    "refusal_counts",
                    "engineering_complete",
                    "cross_revision_status",
                    "cross_revision_version",
                    "cross_revision_reason",
                    "cross_revision_pairs_considered",
                    "cross_revision_pairs_admitted",
                    "cross_revision_pairs_refused",
                    "cross_revision_pairs_suppressed_by_subject_anchor",
                    "cross_revision_equal_comparisons",
                    "cross_revision_different_comparisons",
                    "cross_revision_findings",
                    "cross_revision_quarantined_candidates",
                    "cross_revision_refusal_counts",
                    "cross_revision_limited",
                )
            },
            "findings": findings,
            "analysis_mode": {
                "mode": analysis_mode.get("mode"),
                "provider_live": v2.get("provider_live"),
                "live_requests": v2.get("live_requests"),
                "external_requests": (v2.get("provider_usage") or {}).get(
                    "external_requests"
                ),
                "mock_external_requests": (v2.get("provider_usage") or {}).get(
                    "mock_external_requests"
                ),
                "images": (v2.get("provider_usage") or {}).get("images"),
                "total_tokens": (v2.get("provider_usage") or {}).get(
                    "total_tokens"
                ),
                "execution_status": v2.get("execution_status"),
                "engineering_complete": v2.get("engineering_complete"),
                "unresolved_mandatory": v2.get("unresolved_mandatory"),
            },
            "source_freshness": contract.get("source_freshness"),
            "analysis_coverage": {
                "overall_status": (contract.get("analysis_coverage") or {}).get(
                    "overall_status"
                ),
                "engineering_rules": (contract.get("analysis_coverage") or {}).get(
                    "engineering_rules"
                ),
                "limitations": (contract.get("analysis_coverage") or {}).get(
                    "limitations"
                ),
            },
            "cross_revision_notes": [
                note
                for note in contract.get("notes") or ()
                if "revision" in note.lower() or "útgáfa" in note.lower()
            ],
            "limitations": list(data.get("limitations") or ()),
            "pdfs": pdfs,
        }
    finally:
        db.close()


def main() -> None:
    PDF_OUT.mkdir(parents=True, exist_ok=True)
    evidence = {
        "gui_root": str(ROOT),
        "tauri": (
            "source `npm run tauri dev` (debug WebView2), isolated "
            "BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_USER_DATA_FOLDER; "
            "BIM_V2_DEV=1; BIM_DEBUG_WS_PORT=9222; normal offline Full Review"
        ),
        "projects": {
            name: project_evidence(name, pid) for name, pid in PROJECTS.items()
        },
    }
    (OUT / "gui-verification.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(evidence, indent=2, ensure_ascii=False)[:20000])


if __name__ == "__main__":
    main()
