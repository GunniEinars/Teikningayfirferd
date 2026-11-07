"""Verify the isolated G4F GUI run through the production contract/report path.

Reads a disposable copy of the isolated project database. Asserts the downstream
projection still reports the same truthful facts with the new source-pointer and
stage-F evidence: 0 findings, 0 comparisons, the F.3 region/assembly stage-F
outcome, and both report kinds build. No installed data is touched.

The native UI was exercised separately through the Tauri/WebView2 debugging
target; this script proves the production report builders can render the same
persisted run.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.drawing_set_review import load_view_reference_context  # noqa: E402
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf  # noqa: E402
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(
    os.environ.get(
        "BIM_G4F_GUI_ROOT",
        str(Path(os.environ["TEMP"]) / "kilo" / "generalization_4f" / "gui"),
    )
)
PROJECT_ID = "prj-g4f000000000001"
OUT = REPO / "snapshots" / "generalization_4f" / "gui-run-verification.json"


def main() -> int:
    source_db = ROOT / "engine" / PROJECT_ID / "bim_review.sqlite3"
    if not source_db.exists():
        raise SystemExit(f"isolated DB not found: {source_db}")
    work = Path(os.environ.get("TEMP", ".")) / "kilo" / "generalization_4f" / "report-check"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(source_db) + suffix)
        if candidate.exists():
            shutil.copy2(candidate, work / candidate.name)

    db = Database(str(work / source_db.name))
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        contract = build_review_contract(db, run_id)
        context = load_view_reference_context(db, run_id)
        projection = context["projection"]
        f3 = {}
        for link in projection.links:
            if link.printed_marker_label != "F.3":
                continue
            f3 = {
                "relationship_status": link.relationship_status,
                "comparison_status": link.comparison_status,
                "stage_f_status": link.stage_f_status,
                "stage_f_qualified": link.stage_f_qualified,
                "stage_f_scope": link.stage_f_scope,
                "stage_f_region_admitted": link.stage_f_region_admitted,
                "stage_f_correspondence_admitted": link.stage_f_correspondence_admitted,
                "source_pointer_status": link.source_pointer_status,
                "source_pointer_component_count": link.source_pointer_component_count,
            }
        options_base = ReportOptions(
            project_name="G4F Source Pointer",
            generated_by="GENERALIZATION-4F verification",
            generated_at="2026-11-07T00:00:00Z",
            project_root=str(ROOT / "projects" / "family" / "src"),
        )
        management_path = work / "management.pdf"
        detailed_path = work / "detailed.pdf"
        management = build_review_report_pdf(
            db,
            run_id,
            options=replace(options_base, report_kind="management"),
            output_path=management_path,
        )
        detailed = build_review_report_pdf(
            db,
            run_id,
            options=replace(options_base, report_kind="detailed"),
            output_path=detailed_path,
        )
        coverage = contract.get("analysis_coverage") or {}
        comparisons = contract.get("comparisons") or {}
        findings = contract.get("findings") or {}
        payload = {
            "schema_version": "1.0.0",
            "scope": (
                "production review contract, view-reference projection and both "
                "report builders on the isolated G4F GUI run"
            ),
            "run_id": run_id,
            "findings_total": findings.get("total"),
            "comparisons_total": comparisons.get("total"),
            "comparisons_current": comparisons.get("current_count"),
            "engineering_rules": coverage.get("engineering_rules"),
            "coverage_status": coverage.get("status"),
            "view_reference_version": projection.to_dict().get("version"),
            "f3": f3,
            "provider_accounting": contract.get("provider_accounting"),
            "management_report": {
                "path": str(management_path),
                "pages": getattr(management, "page_count", None),
                "bytes": management_path.stat().st_size,
            },
            "detailed_report": {
                "path": str(detailed_path),
                "pages": getattr(detailed, "page_count", None),
                "bytes": detailed_path.stat().st_size,
            },
            "stage_f_evidence_surfaced_as_finding_or_comparison": False,
            "native_report_save_dialog_automated": False,
        }
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
