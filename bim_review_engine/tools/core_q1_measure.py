"""CORE-Q1 engineering detection measurement harness (source development only).

Builds the CORE-Q1 ground-truth synthetic collections, runs each one through the
**production bridge** (``scan`` -> ``pipeline extract`` -> ``pipeline index`` ->
``pipeline detect`` with the typed offline full-review configuration), and reads
the persisted evidence back from SQLite.

It never writes installed application data, never selects a provider and never
uses the network. Output is one JSON document on stdout; with ``--output`` the
same document is written to a file.

Usage (from the repository root, with the isolated OCR venv for the OCR case):

    .venv-ocr\\Scripts\\python.exe bim_review_engine\\tools\\core_q1_measure.py \
        --label before --work-dir C:\\temp\\core_q1_before \
        --output snapshots\\core_q1\\measure-before.json
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
REPO = ENGINE.parent
BRIDGE = REPO / "desktop" / "bridge" / "bim_bridge.py"
sys.path.insert(0, str(ENGINE))

from bim_engine.constants import (  # noqa: E402
    INDEX_RULE_VERSION,
    SCHEMA_VERSION,
)
from bim_engine.review_contract import CONTRACT_VERSION  # noqa: E402
from tests._core_q1_fixture import (  # noqa: E402
    CASES,
    ID_A,
    ID_B,
    ID_C,
    ID_D,
    ID_E,
    ID_OCR,
    ID_R0,
    plan_sheet_pdf,
    raster_sheet_pdf,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bridge(data_dir: Path, *args: str) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ENGINE)
    env["PYTHONUTF8"] = "1"
    for key in ("BIM_V2_DEV", "BIM_V2_SYNTHETIC_ROOTS"):
        env.pop(key, None)
    process = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    lines = [line for line in (process.stdout or "").splitlines() if line.strip()]
    if not lines:
        raise RuntimeError(
            f"no bridge output rc={process.returncode} stderr={process.stderr!r}"
        )
    return json.loads(lines[-1])


def _pipeline(data_dir: Path, run_id: str, step: str, *, ocr: bool) -> dict:
    args = [
        "pipeline",
        "--data-dir", str(data_dir),
        "--run-id", run_id,
        "--step", step,
        "--offline-full-review",
    ]
    if ocr:
        args.append("--offline-ocr")
    out = _bridge(data_dir, *args)
    if not out.get("ok"):
        raise RuntimeError(f"pipeline {step} failed: {out}")
    return out["data"]


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------


def _equal_collection(src: Path) -> None:
    plan_sheet_pdf(src / "a.pdf", number=ID_A, value=2000, mark="Z1", reference=ID_B)
    plan_sheet_pdf(src / "b.pdf", number=ID_B, value=2000, mark="Z1", reference=ID_A)


def _discrepancy_collection(src: Path, *, overshoot: float) -> None:
    plan_sheet_pdf(
        src / "a.pdf", number=ID_A, value=2000, mark="Z1",
        reference=ID_C, overshoot_pt=overshoot,
    )
    plan_sheet_pdf(
        src / "c.pdf", number=ID_C, value=2100, mark="Z1",
        reference=ID_A, overshoot_pt=overshoot,
    )


def _distinct_subjects_collection(src: Path) -> None:
    plan_sheet_pdf(src / "a.pdf", number=ID_A, value=2000, mark="Z1", reference=ID_E)
    plan_sheet_pdf(src / "e.pdf", number=ID_E, value=2100, mark="U4", reference=ID_A)


def _no_scale_collection(src: Path) -> None:
    plan_sheet_pdf(src / "a.pdf", number=ID_A, value=2000, mark="Z1", reference=ID_B)
    plan_sheet_pdf(
        src / "b.pdf", number=ID_B, value=2000, mark="Z1", reference=ID_A,
        scale_text=None,
    )


def _ocr_collection(src: Path) -> None:
    raster_sheet_pdf(src / "scan.pdf", number=ID_OCR, value=1500, mark="V7")


def _detail_collection(src: Path) -> None:
    """Case 4: a plan that calls out a detail sheet carrying the same subject."""
    plan_sheet_pdf(
        src / "plan.pdf", number=ID_A, value=2000, mark="Z1",
        reference=ID_B, reference_marker="1",
    )
    plan_sheet_pdf(
        src / "detail.pdf", number=ID_B, value=2100, mark="Z1",
        reference=ID_A, reference_marker="1",
    )


def _cross_view_collection(src: Path) -> None:
    from tests._core3a_cross_view_fixture import build_cross_view_column_pdf

    build_cross_view_column_pdf(
        src / "views.pdf", number="21031-TC-902-20000-1-31", size_a=500, size_b=500
    )


def _cross_revision_collection(src: Path, *, size_b: int) -> None:
    from tests._core3b_revision_fixture import build_revision_column_pdf

    build_revision_column_pdf(
        src / "rev-a.pdf", number=ID_R0, size=500, mark="S2", issue="A"
    )
    build_revision_column_pdf(
        src / "rev-b.pdf", number=ID_R0, size=size_b, mark="S2", issue="B"
    )


BUILDERS = {
    "case1_equal": lambda src: _equal_collection(src),
    "case2_discrepancy": lambda src: _discrepancy_collection(src, overshoot=0.0),
    "case2b_discrepancy_overshoot": lambda src: _discrepancy_collection(src, overshoot=3.5),
    "case3_cross_view": _cross_view_collection,
    "case4_detail_to_parent": _detail_collection,
    "case5_cross_revision": lambda src: _cross_revision_collection(src, size_b=550),
    "case6_distinct_subjects": _distinct_subjects_collection,
    "case7_insufficient_evidence": _no_scale_collection,
    "case8_ocr_only": _ocr_collection,
}


# ---------------------------------------------------------------------------
# Result extraction
# ---------------------------------------------------------------------------


def _query(db_path: Path, sql: str, params: tuple = ()) -> list[dict]:
    import sqlite3

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in conn.execute(sql, params)]
    finally:
        conn.close()


def _summary(db_path: Path, run_id: str) -> dict:
    annotations = _query(
        db_path,
        "SELECT status, COUNT(*) AS n FROM dimension_annotations "
        "WHERE run_id = ? GROUP BY status",
        (run_id,),
    )
    chains = _query(
        db_path,
        "SELECT validation_status, COUNT(*) AS n FROM dimension_chains "
        "WHERE run_id = ? GROUP BY validation_status",
        (run_id,),
    )
    comparisons = []
    for row in _query(
        db_path,
        "SELECT comparison_state, deterministic_json, source_page_uid, "
        "target_page_uid FROM visual_comparisons WHERE run_id = ?",
        (run_id,),
    ):
        detail = json.loads(row["deterministic_json"] or "{}")
        comparisons.append(
            {
                "state": row["comparison_state"],
                "pipeline": detail.get("pipeline"),
                "scope": detail.get("scope"),
                "element_identifier": detail.get("element_identifier"),
                "property_name": detail.get("property_name"),
                "source_value": (detail.get("source") or {}).get("value"),
                "target_value": (detail.get("target") or {}).get("value"),
                "source_page": (detail.get("source") or {}).get("page_uid"),
                "target_page": (detail.get("target") or {}).get("page_uid"),
                "source_identifier": (detail.get("source") or {}).get("source_identifier"),
                "target_identifier": (detail.get("target") or {}).get("source_identifier"),
                "evidence_authority": detail.get("evidence_authority"),
                "delta": detail.get("delta"),
            }
        )
    findings = [
        {
            "visual_finding_id": row["visual_finding_id"],
            "category": row["category"],
            "severity": row["severity"],
            "title_is": row["title_is"],
            "review_status": row["review_status"],
        }
        for row in _query(
            db_path,
            "SELECT visual_finding_id, category, severity, title_is, review_status "
            "FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
            (run_id,),
        )
    ]
    events = _query(
        db_path,
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC LIMIT 1",
        (run_id, "native_dimension_comparison"),
    )
    report = json.loads(events[0]["detail"]) if events else {}
    pages = _query(
        db_path,
        "SELECT COUNT(*) AS n FROM run_pages WHERE run_id = ?",
        (run_id,),
    )[0]["n"]
    identities = _query(
        db_path,
        "SELECT COUNT(*) AS n FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    )[0]["n"]
    edges = _query(
        db_path,
        "SELECT edge_type, COUNT(*) AS n FROM relationship_edges WHERE run_id = ? "
        "GROUP BY edge_type",
        (run_id,),
    )
    ocr_rows = _query(
        db_path,
        "SELECT COUNT(*) AS n FROM dimension_annotations WHERE run_id = ? "
        "AND evidence_json LIKE '%\"evidence_origin\": \"ocr\"%'",
        (run_id,),
    )[0]["n"]
    return {
        "pages": pages,
        "identities": identities,
        "annotation_status": {row["status"]: row["n"] for row in annotations},
        "chain_status": {row["validation_status"]: row["n"] for row in chains},
        "relationships": {row["edge_type"]: row["n"] for row in edges},
        "ocr_annotations": ocr_rows,
        "comparisons": comparisons,
        "comparison_counts": {
            "total": len(comparisons),
            "equal": sum(1 for c in comparisons if c["state"] == "comparable_equal"),
            "different": sum(
                1 for c in comparisons if c["state"] == "comparable_different"
            ),
            "by_pipeline": {
                key: sum(1 for c in comparisons if c["pipeline"] == key)
                for key in sorted({c["pipeline"] or "unknown" for c in comparisons})
            },
        },
        "findings": findings,
        "native_comparison": {
            key: report.get(key)
            for key in (
                "status",
                "version",
                "pairs_considered",
                "pairs_admitted",
                "pairs_refused",
                "pairs_suppressed_by_subject_anchor",
                "equal_comparisons",
                "different_comparisons",
                "findings_inserted",
                "engineering_complete",
                "engineering_gap_reason",
                "related_page_pairs",
                "refusal_counts",
                "cross_revision_status",
                "cross_revision_pairs_considered",
                "cross_revision_pairs_admitted",
                "cross_revision_refusal_counts",
                "cross_view_status",
                "cross_view_pairs_considered",
                "cross_view_pairs_admitted",
                "cross_view_refusal_counts",
                "ocr_observations",
            )
        },
    }


def _verdict(case: str, truth: dict, summary: dict) -> dict:
    comparisons = summary["comparisons"]
    findings = summary["findings"]
    values = sorted(
        {
            (c["source_value"], c["target_value"])
            for c in comparisons
            if c["state"] in ("comparable_equal", "comparable_different")
        }
    )
    flat = sorted({float(v) for pair in values for v in pair if v is not None})
    outcome = (
        "different"
        if any(c["state"] == "comparable_different" for c in comparisons)
        else "equal"
        if any(c["state"] == "comparable_equal" for c in comparisons)
        else "no_comparison"
    )
    expected = truth["expect_outcome"]
    if expected in ("equal", "different"):
        admitted_ok = outcome == expected
    elif expected in ("refused", "no_subject_match"):
        admitted_ok = not comparisons
    else:  # pragma: no cover - ground truth is fixed
        admitted_ok = False
    values_ok = all(
        float(value) in flat for value in truth["expected_values_mm"]
    ) if flat else False
    return {
        "case": case,
        "title": truth["title"],
        "expected_outcome": expected,
        "observed_outcome": outcome,
        "expected_values_mm": truth["expected_values_mm"],
        "observed_values_mm": flat,
        "comparison_count": len(comparisons),
        "finding_count": len(findings),
        "expect_findings": truth["expect_findings"],
        "admitted_as_expected": admitted_ok,
        "values_match_ground_truth": values_ok,
        "finding_count_matches": len(findings) == truth["expect_findings"],
        "pass": bool(
            admitted_ok
            and (values_ok or not comparisons)
            and len(findings) == truth["expect_findings"]
        ),
    }


def _run_case(case: str, work: Path, *, keep: bool) -> dict:
    truth = CASES[case]
    root = work / case
    if root.exists() and not keep:
        shutil.rmtree(root, ignore_errors=True)
    source = root / "src"
    source.mkdir(parents=True, exist_ok=True)
    started_at = _now()
    clock = time.perf_counter()
    BUILDERS[case](source)
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    scanned = _bridge(data_dir, "scan", "--data-dir", str(data_dir), "--source", str(source))
    if not scanned.get("ok"):
        raise RuntimeError(f"scan failed for {case}: {scanned}")
    run_id = scanned["data"]["run_id"]
    ocr = bool(truth.get("requires_ocr"))
    stage_times: dict[str, float] = {}
    for step in ("extract", "index", "detect"):
        step_clock = time.perf_counter()
        _pipeline(data_dir, run_id, step, ocr=ocr)
        stage_times[step] = round(time.perf_counter() - step_clock, 3)
    elapsed = round(time.perf_counter() - clock, 3)
    summary = _summary(data_dir / "bim_review.sqlite3", run_id)
    summary["run_id"] = run_id
    summary["stage_seconds"] = stage_times
    summary["elapsed_seconds"] = elapsed
    summary["started_at"] = started_at
    summary["verdict"] = _verdict(case, truth, summary)
    summary["ground_truth"] = truth
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", default=None)
    parser.add_argument(
        "--cases",
        default=",".join(BUILDERS),
        help="comma separated case keys (default: all)",
    )
    parser.add_argument("--keep", action="store_true", help="reuse existing case dirs")
    args = parser.parse_args(argv)

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    cases = [item.strip() for item in args.cases.split(",") if item.strip()]
    results: dict[str, dict] = {}
    failures = []
    for case in cases:
        try:
            results[case] = _run_case(case, work, keep=args.keep)
        except Exception as exc:  # pragma: no cover - reported honestly
            failures.append({"case": case, "error": f"{type(exc).__name__}: {exc}"})
    totals = {
        "cases": len(results),
        "cases_passed": sum(1 for item in results.values() if item["verdict"]["pass"]),
        "comparisons": sum(
            item["comparison_counts"]["total"] for item in results.values()
        ),
        "equal": sum(item["comparison_counts"]["equal"] for item in results.values()),
        "different": sum(
            item["comparison_counts"]["different"] for item in results.values()
        ),
        "findings": sum(len(item["findings"]) for item in results.values()),
        "elapsed_seconds": round(
            sum(item["elapsed_seconds"] for item in results.values()), 3
        ),
    }
    document = {
        "type": "bim_review_engine.core_q1_measurement",
        "label": args.label,
        "generated_at": _now(),
        "versions": {
            "schema": SCHEMA_VERSION,
            "index_rule": INDEX_RULE_VERSION,
            "contract": CONTRACT_VERSION,
        },
        "totals": totals,
        "failures": failures,
        "cases": results,
    }
    text = json.dumps(document, indent=1, ensure_ascii=False)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(json.dumps(totals, indent=1))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())


