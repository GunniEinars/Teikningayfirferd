"""Collect the isolated CORE 3B GUI acceptance evidence.

Read-only against the disposable GUI roots. No installed data, production
database, DEMO21/SLN21, provider, or credential state is touched.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.report_pdf import (  # noqa: E402
    ReportOptions,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3b\gui")
ENGINE = ROOT / "engine"
OUT = REPO / "snapshots" / "core3b"
PROJECTS = {
    "changed": "prj-3b00000000000001",
    "equal": "prj-3b00000000000002",
    "three": "prj-3b00000000000003",
    "unrelated": "prj-3b00000000000004",
}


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
        identities = [
            {
                "page_uid": row["page_uid"],
                "identifier": row["full_identifier"],
                "revision": row["revision_issue"],
                "drawing_type": row["drawing_type"],
                "agreement": row["agreement"],
            }
            for row in db.conn.execute(
                "SELECT page_uid, full_identifier, revision_issue, "
                "drawing_type, agreement FROM drawing_identities "
                "WHERE run_id = ? ORDER BY page_uid",
                (run_id,),
            )
        ]
        findings = [
            {
                "finding_id": f.get("finding_id"),
                "kind": f.get("kind"),
                "category": f.get("category"),
                "producer": f.get("producer"),
                "review_status": f.get("review_status"),
                "review_note": f.get("review_note"),
                "machine_stale": f.get("machine_stale"),
                "duplicate_claims": len(f.get("duplicate_claims") or ()),
            }
            for f in contract.get("findings") or ()
        ]
        comparisons = [
            {
                "comparison_id": item.get("comparison_id"),
                "kind": item.get("comparison_kind"),
                "skill_version": item.get("skill_version"),
                "machine_stale": item.get("machine_stale"),
                "state": item.get("comparison_state"),
                "classification": item.get("classification"),
                "base_identifier": (
                    (item.get("revision_pair") or {}).get("base_identifier")
                ),
                "source_revision": (
                    ((item.get("revision_pair") or {}).get("source") or {}).get(
                        "revision"
                    )
                ),
                "target_revision": (
                    ((item.get("revision_pair") or {}).get("target") or {}).get(
                        "revision"
                    )
                ),
                "source_value": item.get("source_value_normalized"),
                "target_value": item.get("target_value_normalized"),
                "revision_order_known": (
                    (item.get("revision_pair") or {}).get("revision_order_known")
                ),
                "attribution_consistent": (
                    (item.get("revision_pair") or {}).get(
                        "attribution_consistent"
                    )
                ),
                "duplicate_comparisons": len(
                    item.get("duplicate_comparisons") or ()
                ),
            }
            for item in (contract.get("comparisons") or {}).get("items") or ()
        ]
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
                    "native_dimension_comparison_findings",
                    "revision_change_findings",
                    "v2_deterministic_comparison_findings",
                    "deterministic_dimension_findings",
                    "comparisons",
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
                "by_state": (contract.get("comparisons") or {}).get("by_state"),
                "by_current_state": (contract.get("comparisons") or {}).get(
                    "by_current_state"
                ),
                "by_kind": (contract.get("comparisons") or {}).get("by_kind"),
                "by_current_kind": (contract.get("comparisons") or {}).get(
                    "by_current_kind"
                ),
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
            },
            "cross_revision_notes": [
                note
                for note in contract.get("notes") or ()
                if "revision" in note.lower() or "útgáfa" in note.lower()
            ],
            "limitations": list(data.get("limitations") or ()),
        }
    finally:
        db.close()


def main() -> None:
    evidence = {
        "gui_root": str(ROOT),
        "tauri": "source `npm run tauri dev` (debug WebView2), isolated BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_USER_DATA_FOLDER; BIM_V2_DEV=1",
        "projects": {
            name: project_evidence(name, pid) for name, pid in PROJECTS.items()
        },
        "pdf_verification": json.loads(
            (OUT / "pdf" / "verification.json").read_text(encoding="utf-8")
        ),
    }
    (OUT / "gui-verification.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(evidence, indent=2, ensure_ascii=False)[:12000])


if __name__ == "__main__":
    main()
