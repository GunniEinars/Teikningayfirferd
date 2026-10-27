"""Render CORE 3B management/detailed PDFs from the isolated GUI runs."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))

import fitz  # noqa: E402

from bim_engine.report_pdf import (  # noqa: E402
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3b\gui\engine")
OUT = REPO / "snapshots" / "core3b" / "pdf"
PROJECTS = {
    "changed": "prj-3b00000000000001",
    "equal": "prj-3b00000000000002",
    "three": "prj-3b00000000000003",
    "unrelated": "prj-3b00000000000004",
}


def text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name, pid in PROJECTS.items():
        db = Database(ROOT / pid / "bim_review.sqlite3")
        try:
            run_id = db.conn.execute(
                "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
            ).fetchone()[0]
            contract = build_review_contract(db, run_id)
            data = collect_report_data(db, run_id, ReportOptions())
            result = {
                "run_id": run_id,
                "counts": {
                    key: contract["counts"].get(key)
                    for key in (
                        "total",
                        "revision_change_findings",
                        "v2_deterministic_comparison_findings",
                        "comparisons",
                    )
                },
                "comparisons": {
                    "count": contract["comparisons"]["count"],
                    "current_count": contract["comparisons"].get("current_count"),
                    "stale_count": contract["comparisons"].get("stale_count"),
                    "current_revision_changes": contract["comparisons"].get(
                        "current_revision_changes"
                    ),
                    "by_state": contract["comparisons"]["by_state"],
                    "by_current_state": contract["comparisons"].get(
                        "by_current_state"
                    ),
                },
                "limitations": list(data.get("limitations") or []),
            }
            for kind in ("management", "detailed"):
                path = OUT / f"core3b-{name}-{kind}.pdf"
                build_review_report_pdf(
                    db,
                    run_id,
                    options=ReportOptions(
                        report_kind=kind,
                        include_evidence=False,
                        scope="all",
                    ),
                    output_path=path,
                )
                body = text(path)
                result[f"{kind}_sha256_bytes"] = path.stat().st_size
                result[f"{kind}_has_revision_change"] = "Breyting" in body and (
                    "málsetningu" in body
                )
                result[f"{kind}_labels_dimension_discrepancy"] = "Misræmi í vídd" in body
                result[f"{kind}_has_order_uncertainty"] = (
                    "Röð útgáfa er ekki staðfest" in body
                )
                result[f"{kind}_has_500"] = "500" in body
                result[f"{kind}_has_550"] = "550" in body
                result[f"{kind}_has_600"] = "600" in body
                result[f"{kind}_has_current_count_label"] = (
                    "Núverandi samanburðir" in body
                    or "núverandi samanburði" in body
                )
                result[f"{kind}_has_history_label"] = (
                    "Eldri samanburðir (saga)" in body
                    or "eldri samanburður er varðveittur" in body
                )
            summary[name] = result
        finally:
            db.close()
    (OUT / "verification.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
