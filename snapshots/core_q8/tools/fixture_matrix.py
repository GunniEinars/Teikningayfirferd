"""CORE-Q8 synthetic fixture matrix through the production pipeline.

Usage:
    python snapshots/core_q8/tools/fixture_matrix.py --work-dir <temp> --out <json>

Each case writes real PDFs and runs extraction → indexing → reference/view
resolution → native comparison. The output records the independent expectation
and the observed outcome side by side.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.native_dimension_comparison import VIEW_REFERENCE_SCOPE  # noqa: E402
from tests._core_q8_fixture import CASES  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402


def run_case(work: Path, case: str) -> dict:
    truth = CASES[case]
    case_dir = work / case
    case_dir.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, _mapping = run_pdf_run(case_dir, truth["pdfs"], edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    report = dict(detection.native_dimension_comparison or {})
    comparisons = []
    for row in db.conn.execute(
        "SELECT comparison_state, source_value, target_value, deterministic_json "
        "FROM visual_comparisons WHERE run_id=? ORDER BY comparison_id",
        (run_id,),
    ):
        payload = json.loads(row[3] or "{}")
        relationship = payload.get("relationship") or {}
        comparisons.append(
            {
                "state": row[0],
                "element_identifier": payload.get("element_identifier"),
                "property_name": payload.get("property_name"),
                "direction": payload.get("direction"),
                "source_value": row[1],
                "target_value": row[2],
                "scope": payload.get("scope"),
                "cross_view": payload.get("cross_view"),
                "relationship_kind": relationship.get("kind"),
                "binding_status": relationship.get("binding_status"),
                "has_two_sided_evidence": bool(
                    (payload.get("source") or {}).get("pdf_x") is not None
                    and (payload.get("target") or {}).get("pdf_x") is not None
                ),
            }
        )
    findings = list(
        db.conn.execute("SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,))
    )[0][0]
    observed = {
        "comparisons": comparisons,
        "admitted_comparisons": [
            c for c in comparisons
            if c["state"] in ("comparable_equal", "comparable_different")
        ],
        "findings": findings,
        "pairs_considered": report.get("pairs_considered"),
        "pairs_admitted": report.get("pairs_admitted"),
        "refusal_counts": report.get("refusal_counts") or {},
        "view_links_admitted": (report.get("view_reference_subject_pairs_admitted") or 0),
    }
    expected = {
        "admission": truth["admission"],
        "state": truth.get("state"),
        "subject": truth.get("subject"),
        "property": truth.get("property"),
        "view_scoped": truth.get("view_scoped"),
        "finding": truth.get("finding", False),
        "refusal": truth.get("refusal"),
    }
    admitted = observed["admitted_comparisons"]
    passed = bool(admitted) == bool(expected["admission"]) and observed["findings"] == (
        1 if expected["finding"] else 0
    )
    if admitted and expected["state"]:
        passed = passed and all(c["state"] == expected["state"] for c in admitted)
    if admitted and expected.get("subject"):
        passed = passed and all(
            c["element_identifier"] == expected["subject"] for c in admitted
        )
    if admitted and expected.get("view_scoped"):
        passed = passed and all(
            c["relationship_kind"] == VIEW_REFERENCE_SCOPE
            and c["binding_status"] == "admitted"
            for c in admitted
        )
    db.close()
    return {
        "case": case,
        "requirement": truth["requirement"],
        "expected": expected,
        "observed": observed,
        "passed": passed,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    records = [run_case(work, case) for case in sorted(CASES)]
    payload = {
        "scope": "CORE-Q8 synthetic production-pipeline qualification matrix",
        "cases": len(records),
        "passed": sum(1 for r in records if r["passed"]),
        "failed": [r["case"] for r in records if not r["passed"]],
        "records": records,
        "note": (
            "Synthetic fixtures prove admission/refusal behaviour, not real-world "
            "engineering accuracy. Cases 1/2 and 3/4 share the same view-scoped "
            "section relationship class; letter 'DEILI' callouts are an unresolved "
            "reference class documented in the report."
        ),
    }
    Path(args.out).write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("cases", "passed", "failed")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
