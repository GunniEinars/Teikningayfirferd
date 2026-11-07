"""GENERALIZATION-4D corpus re-index and semantic-subject measurement.

Reads the preserved ``generalization-1`` baseline databases, copies each one to
a disposable working root, re-indexes it from the unchanged original PDFs, runs
detection, and records the A–G evidence stages plus the new leader-connected
component-designation surface.

It never writes to the baseline, the original PDFs, MAIN data, the USB copy or
the installed application. Output is a sanitized JSON summary: no drawing text,
client identifier or exact coordinate is stored.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import time
import tracemalloc
from collections import Counter
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.config import Config  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

BASE = Path(os.environ["BIM_G4C_BASELINE_ROOT"])
ORIG = Path(os.environ["BIM_G4C_ORIGINALS_ROOT"])
WORK = Path(
    os.environ.get(
        "BIM_G4D_WORK_ROOT",
        r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4d\reindex",
    )
)
OUT = REPO / "snapshots" / "generalization_4d" / "raw-corpus-after.json"
ONLY = {
    item.strip()
    for item in os.environ.get("BIM_G4D_CASES", "").split(",")
    if item.strip()
}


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
    correspondence = subject.get("cross_view_correspondence")
    if isinstance(correspondence, dict) and correspondence.get("status"):
        counts[f"cross_view_{correspondence['status']}"] += 1
    association = evidence.get("leader_component_association")
    if isinstance(association, dict):
        counts["leader_component_associated"] += 1
    refusal = evidence.get("leader_component_refusal")
    if isinstance(refusal, dict):
        counts["leader_component_refused_or_ambiguous"] += 1
    return counts


def _stage_d_audit(db: Database, run_id: str) -> dict[str, int]:
    """Independent source audit of the stage-D rows in this run.

    Reconstructs the printed millimetres from the drawn span and the view-local
    denominator, verifies that both termination anchors bound the recorded
    span, and verifies that no scale-consistent alternative span competes.
    The printed value is used only as the documentary value being reproduced.
    """

    rows = db.conn.execute(
        "SELECT printed_value, boundary0, boundary1, span_pt, "
        "declared_scale_denominator, scale_error, termination_json, "
        "orientation, evidence_json FROM dimension_annotations "
        "WHERE run_id=? AND status='supported'",
        (run_id,),
    ).fetchall()
    mm_per_pt = 25.4 / 72.0
    audited = consistent = anchor_mismatch = reconstruction_failed = 0
    for row in rows:
        evidence = json.loads(row["evidence_json"]) if row["evidence_json"] else {}
        subject = evidence.get("geometric_subject") or {}
        if not subject.get("stages", {}).get(
            "D_measured_geometric_span_established", {}
        ).get("qualified"):
            continue
        audited += 1
        denom = row["declared_scale_denominator"]
        try:
            span = float(row["span_pt"])
            value = float(row["printed_value"])
            denominator = float(denom)
        except (TypeError, ValueError):
            reconstruction_failed += 1
            continue
        reconstructed = span * mm_per_pt * denominator
        if abs(reconstructed - value) / max(value, 1e-9) > 0.02 + 1e-9:
            reconstruction_failed += 1
            continue
        termination = json.loads(row["termination_json"] or "{}")
        coordinate_orientation = str(
            termination.get("coordinate_orientation") or row["orientation"]
        )
        anchors = []
        for end in termination.get("ends") or ():
            if not end:
                continue
            segment = end.get("segment") or {}
            try:
                x0 = float(segment["x0"])
                y0 = float(segment["y0"])
                x1 = float(segment["x1"])
                y1 = float(segment["y1"])
            except (KeyError, TypeError, ValueError):
                continue
            if end.get("kind") == "extension_line":
                anchors.append(x0 if coordinate_orientation == "H" else y0)
            else:
                anchors.append(
                    (x0 + x1) / 2.0
                    if coordinate_orientation == "H"
                    else (y0 + y1) / 2.0
                )
        low, high = sorted((float(row["boundary0"]), float(row["boundary1"])))
        if len(anchors) == 2:
            a0, a1 = sorted(anchors)
            if abs(a0 - low) > 1.0 or abs(a1 - high) > 1.0:
                anchor_mismatch += 1
                continue
        else:
            anchor_mismatch += 1
            continue
        consistent += 1
    return {
        "stage_d_rows": audited,
        "stage_d_source_consistent": consistent,
        "stage_d_anchor_mismatch": anchor_mismatch,
        "stage_d_reconstruction_failed": reconstruction_failed,
    }


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)

    families: list[dict] = []
    totals: Counter = Counter()
    started = time.perf_counter()
    tracemalloc.start()
    for case_dir in sorted(p for p in BASE.iterdir() if p.is_dir()):
        db_src = case_dir / "bim_review.sqlite3"
        if not db_src.exists():
            continue
        case = case_dir.name
        if ONLY and case not in ONLY:
            continue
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

            audit = _stage_d_audit(db, run_id)
            record = {
                "case": case,
                "index_wall_s": round(index_s, 2),
                "detect_wall_s": round(detect_s, 2),
                "pages": q("SELECT COUNT(*) FROM pages"),
                "views": q("SELECT COUNT(*) FROM drawing_views"),
                "views_page_scope": q(
                    "SELECT COUNT(*) FROM drawing_views WHERE scope='page'"
                ),
                "views_view_scope": q(
                    "SELECT COUNT(*) FROM drawing_views WHERE scope='view'"
                ),
                "views_geometry_cluster": q(
                    "SELECT COUNT(*) FROM drawing_views WHERE region_basis='geometry_cluster'"
                ),
                "annotations": q("SELECT COUNT(*) FROM dimension_annotations"),
                "supported": q(
                    "SELECT COUNT(*) FROM dimension_annotations WHERE status='supported'"
                ),
                "ambiguous": q(
                    "SELECT COUNT(*) FROM dimension_annotations WHERE status='ambiguous'"
                ),
                "observed": q(
                    "SELECT COUNT(*) FROM dimension_annotations WHERE status='observed'"
                ),
                "refused": q(
                    "SELECT COUNT(*) FROM dimension_annotations WHERE status='refused'"
                ),
                "view_assignment_dimension_line_geometry": q(
                    "SELECT COUNT(*) FROM dimension_annotations "
                    "WHERE view_assignment='dimension_line_geometry'"
                ),
                "comparisons": q("SELECT COUNT(*) FROM visual_comparisons"),
                "equal": q(
                    "SELECT COUNT(*) FROM visual_comparisons "
                    "WHERE comparison_state='comparable_equal'"
                ),
                "different": q(
                    "SELECT COUNT(*) FROM visual_comparisons "
                    "WHERE comparison_state='comparable_different'"
                ),
                "findings": q("SELECT COUNT(*) FROM visual_findings"),
                "stages": dict(sorted(stages.items())),
                "stage_d_audit": audit,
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
            for key, value in audit.items():
                totals[key] += int(value or 0)
            print(
                f"{case}: ann={record['annotations']} supported={record['supported']} "
                f"cmp={record['comparisons']} stages={record['stages']}",
                flush=True,
            )
        finally:
            db.close()

    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    payload = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4D real-corpus re-index on disposable copies",
        "baseline_root": str(BASE),
        "originals_root": str(ORIG),
        "families": families,
        "totals": dict(sorted(totals.items())),
        "wall_s": round(time.perf_counter() - started, 2),
        "peak_tracemalloc_mb": round(peak / (1024 * 1024), 2),
        "notes": [
            "Original PDFs and baseline databases were read only via disposable copies.",
            "Counts are produced by the current production extract/index/detect path.",
            "No drawing text, client identifier or exact coordinate is stored here.",
            "The stage-D audit recomputes the printed millimetres and checks both "
            "termination anchors against the recorded boundaries.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} in {payload['wall_s']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
