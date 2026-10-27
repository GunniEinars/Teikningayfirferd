"""Render management and detailed PDFs from the isolated CORE 3A-R GUI runs.

This uses the production engine report builder against the persisted run that
the real Tauri GUI produced. The GUI save dialog itself is not automated.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.report_pdf import ReportOptions, build_review_report_pdf  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3ar\gui")
OUT = REPO / "snapshots" / "core3ar"
PROJECTS = {
    "oriented": {
        "db": ROOT / "engine" / "prj-3a00000000000001" / "bim_review.sqlite3",
        "run_id": "run-20261026-195925-cde3e9a1",
    },
    "quarantined": {
        "db": ROOT / "engine" / "prj-3a00000000000002" / "bim_review.sqlite3",
        "run_id": "run-20261026-194344-ee5c75cf",
    },
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name, item in PROJECTS.items():
        db = Database(item["db"])
        try:
            for kind in ("management", "detailed"):
                out = OUT / f"synthetic-core3ar-{name}-{kind}.pdf"
                build_review_report_pdf(
                    db,
                    item["run_id"],
                    options=ReportOptions(
                        scope="all", report_kind=kind, include_evidence=False
                    ),
                    output_path=out,
                )
                summary[f"{name}-{kind}"] = {
                    "path": str(out),
                    "bytes": out.stat().st_size,
                }
        finally:
            db.close()
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
