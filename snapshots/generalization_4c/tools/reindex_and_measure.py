"""GENERALIZATION-4C corpus re-index and subject-evidence measurement.

Reads the preserved ``generalization-1`` baseline databases, copies each one to
a disposable working root, re-indexes it from the unchanged original PDFs, runs
detection, and records the value-independent subject stages per family.

It never writes to the baseline, the original PDFs, MAIN data, the USB copy or
the installed application. Output is a sanitized JSON summary (no drawing text,
coordinates are aggregated counts only).
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database

BASE = Path(os.environ["BIM_G4C_BASELINE_ROOT"])
ORIG = Path(os.environ["BIM_G4C_ORIGINALS_ROOT"])
WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
OUT = REPO / "snapshots" / "generalization_4c" / "raw-corpus-after.json"


def _stage_counts(evidence_json: str | None) -> Counter:
    counts: Counter = Counter()
    if not evidence_json:
        return counts
    try:
        evidence = json.loads(evidence_json)
    except (TypeError, ValueError):
        return counts
    subject = evidence.get("geometric_subject") if isinstance(evidence, dict) else None
    if not isinstance(subject, dict):
        counts["no_subject_evidence"] += 1
        return counts
    counts[f"stage_{subject.get('stage') or 'none'}"] += 1
    counts[f"admission_{subject.get('admission') or 'none'}"] += 1
    if subject.get("admission_reason"):
        counts[f"refusal_{subject['admission_reason']}"] += 1
    geometric = subject.get("geometric_subject") or {}
    if geometric.get("physical_measurement_status"):
        counts[f"physical_{geometric['physical_measurement_status']}"] += 1
    semantic = subject.get("semantic_subject")
    if isinstance(semantic, dict):
        counts[f"semantic_{semantic.get('category')}"] += 1
    return counts


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)

    families: list[dict] = []
    totals: Counter = Counter()
    started = time.perf_counter()
    for case_dir in sorted(p for p in BASE.iterdir() if p.is_dir()):
        db_src = case_dir / "bim_review.sqlite3"
        if not db_src.exists():
            continue
        case = case_dir.name
        src = ORIG / case
        if not src.exists():
            families.append({"case": case, "skipped": "missing originals"})
            continue
        work = WORK / case
        work.mkdir(parents=True)
        db_copy = work / "bim_review.sqlite3"
        shutil.copy2(db_src, db_copy)
        db = Database(str(db_copy))
        try:
            row = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
            if row is None:
                families.append({"case": case, "skipped": "no run row"})
                continue
            run_id = row[0]
            cfg = Config(data_dir=str(work), source_root=str(src))
            cfg.ensure_dirs()
            t0 = time.perf_counter()
            IndexingController(db, cfg).index_run(run_id, force=True)
            index_s = time.perf_counter() - t0
            cfg.native_dimension_comparison_enabled = True
            t1 = time.perf_counter()
            detection = DetectionController(db, cfg).detect(run_id)
            detect_s = time.perf_counter() - t1

            def q(sql: str, *args):
                try:
                    return db.conn.execute(sql, args).fetchone()[0]
                except sqlite3.Error:
                    return None

            stages: Counter = Counter()
            for evidence_row in db.conn.execute(
                "SELECT evidence_json FROM dimension_annotations WHERE run_id=?",
                (run_id,),
            ):
                stages.update(_stage_counts(evidence_row[0]))

            record = {
                "case": case,
                "index_wall_s": round(index_s, 2),
                "detect_wall_s": round(detect_s, 2),
                "pages": q("SELECT COUNT(*) FROM pages"),
                "views": q("SELECT COUNT(*) FROM drawing_views"),
                "views_page_scope": q("SELECT COUNT(*) FROM drawing_views WHERE scope='page'"),
                "views_view_scope": q("SELECT COUNT(*) FROM drawing_views WHERE scope='view'"),
                "views_geometry_cluster": q("SELECT COUNT(*) FROM drawing_views WHERE region_basis='geometry_cluster'"),
                "annotations": q("SELECT COUNT(*) FROM dimension_annotations"),
                "supported": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='supported'"),
                "ambiguous": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='ambiguous'"),
                "observed": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='observed'"),
                "refused": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='refused'"),
                "view_assignment_dimension_line_geometry": q(
                    "SELECT COUNT(*) FROM dimension_annotations WHERE view_assignment='dimension_line_geometry'"
                ),
                "comparisons": q("SELECT COUNT(*) FROM visual_comparisons"),
                "equal": q("SELECT COUNT(*) FROM visual_comparisons WHERE comparison_state='comparable_equal'"),
                "different": q("SELECT COUNT(*) FROM visual_comparisons WHERE comparison_state='comparable_different'"),
                "findings": q("SELECT COUNT(*) FROM visual_findings"),
                "stages": dict(sorted(stages.items())),
            }
            report = dict(detection.native_dimension_comparison or {})
            record["duplicate_submission"] = {
                key: report.get(key)
                for key in (
                    "duplicate_submission_status",
                    "duplicate_submission_pairs_admitted",
                    "duplicate_submission_equal_comparisons",
                    "duplicate_submission_different_comparisons",
                )
            }
            record["cross_view"] = {
                key: report.get(key)
                for key in (
                    "cross_view_status",
                    "cross_view_distinct_views",
                    "cross_view_equal_comparisons",
                    "cross_view_different_comparisons",
                )
            }
            families.append(record)
            for key in (
                "pages",
                "views",
                "annotations",
                "supported",
                "ambiguous",
                "observed",
                "refused",
                "view_assignment_dimension_line_geometry",
                "comparisons",
                "equal",
                "different",
                "findings",
            ):
                totals[key] += int(record.get(key) or 0)
            totals.update(stages)
            print(f"{case}: ann={record['annotations']} supported={record['supported']} "
                  f"cmp={record['comparisons']} stages={record['stages']}", flush=True)
        finally:
            db.close()

    payload = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4C real-corpus re-index on disposable copies",
        "baseline_root": str(BASE),
        "originals_root": str(ORIG),
        "families": families,
        "totals": dict(sorted(totals.items())),
        "wall_s": round(time.perf_counter() - started, 2),
        "notes": [
            "Original PDFs and baseline databases were read only via disposable copies.",
            "Counts are produced by the current production extract/index/detect path.",
            "No drawing text, client identifier or exact coordinate is stored here.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} in {payload['wall_s']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
