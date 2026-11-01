"""CORE-Q2: re-index the real reference collection under the current rules.

Writes only into a fresh disposable data directory. Timing is recorded per stage
so the before/after report can separate indexing from detection cost.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.offline_review import build_full_review_config  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args(argv)

    source_root = Path(args.source_root)
    data_dir = Path(args.data_dir)
    cfg = build_full_review_config(
        data_dir, source_root=source_root, ocr_enabled=bool(args.ocr)
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    started = time.perf_counter()
    outcome = ProcessingController(db, cfg).start_run(source_root)
    extracted = time.perf_counter()
    IndexingController(db, cfg).index_run(outcome.run_id)
    indexed = time.perf_counter()
    detection = DetectionController(db, cfg).detect(outcome.run_id)
    detected = time.perf_counter()

    annotations = db.conn.execute(
        "SELECT status, COUNT(*) AS n FROM dimension_annotations WHERE run_id = ? "
        "GROUP BY status",
        (outcome.run_id,),
    )
    status_counts = {row["status"]: row["n"] for row in annotations}
    subjects = db.conn.execute(
        "SELECT COUNT(*) AS n FROM dimension_annotations WHERE run_id = ? "
        "AND identity_scope IS NOT NULL",
        (outcome.run_id,),
    ).fetchone()["n"]
    comparisons = db.conn.execute(
        "SELECT comparison_state, COUNT(*) AS n FROM visual_comparisons WHERE run_id = ? "
        "GROUP BY comparison_state",
        (outcome.run_id,),
    )
    findings = db.conn.execute(
        "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?", (outcome.run_id,)
    ).fetchone()["n"]
    ocr_pages = db.conn.execute(
        "SELECT COUNT(DISTINCT page_uid) AS n FROM ocr_runs"
    ).fetchone()["n"]
    document = {
        "run_id": outcome.run_id,
        "data_dir": str(data_dir),
        "ocr_requested": bool(args.ocr),
        "ocr_pages_with_runs": ocr_pages,
        "pages": db.conn.execute(
            "SELECT COUNT(*) AS n FROM run_pages WHERE run_id = ?", (outcome.run_id,)
        ).fetchone()["n"],
        "annotation_status": status_counts,
        "annotations_total": sum(status_counts.values()),
        "subjects": subjects,
        "comparisons_by_state": {
            row["comparison_state"]: row["n"] for row in comparisons
        },
        "findings": findings,
        "native_dimension_comparison": detection.native_dimension_comparison,
        "timing_s": {
            "extract": round(extracted - started, 3),
            "index": round(indexed - extracted, 3),
            "detect": round(detected - indexed, 3),
            "total": round(detected - started, 3),
        },
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(document, indent=1)[:3000])
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
