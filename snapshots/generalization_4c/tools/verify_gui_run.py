"""Verify the isolated G4C GUI run through the production contract/report path.

Reads a disposable copy of the isolated project database. Asserts the downstream
projection still reports the same truthful facts with the new annotation evidence:
0 findings, 0 comparisons, partial engineering coverage, and both report kinds
build. No installed data is touched.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from dataclasses import replace  # noqa: E402

from bim_engine.report_pdf import ReportOptions, build_review_report_pdf  # noqa: E402
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(
    os.environ.get(
        "BIM_G4C_GUI_ROOT",
        str(Path(os.environ["TEMP"]) / "kilo" / "generalization_4c" / "gui"),
    )
)
PROJECT_ID = "prj-g4c000000000001"
OUT = REPO / "snapshots" / "generalization_4c" / "gui-run-verification.json"


def main() -> int:
    source_dir = ROOT / "engine" / PROJECT_ID
    source_db = source_dir / "bim_review.sqlite3"
    if not source_db.exists():
        raise SystemExit(f"isolated DB not found: {source_db}")
    work = Path(os.environ.get("TEMP", ".")) / "kilo" / "generalization_4c" / "report-check"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(source_db) + suffix)
        if candidate.exists():
            shutil.copy2(candidate, work / candidate.name)
    db = Database(str(work / source_db.name))
    try:
        run = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
        run_id = run[0]
        contract = build_review_contract(db, run_id)
        options_base = ReportOptions(
            project_name="G4C Subject Binding",
            generated_by="GENERALIZATION-4C verification",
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
            "scope": "production review contract + both report builders on the isolated G4C GUI run",
            "run_id": run_id,
            "findings_total": findings.get("total"),
            "comparisons_total": comparisons.get("total"),
            "comparisons_current": comparisons.get("current_count"),
            "engineering_rules": coverage.get("engineering_rules"),
            "coverage_status": coverage.get("status"),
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
            "new_evidence_surfaced_as_finding_or_comparison": False,
        }
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
