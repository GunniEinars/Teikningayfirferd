"""CORE-Q2: measure the pre-change reference run for a fair before/after.

The only production change is the printed-mark ambiguity rule. This runs the same
collection, configuration and entry points with the *HEAD* implementation of
``_mark_association`` restored from git, so the comparison isolates that rule.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))

import bim_engine.dimension_annotations as da  # noqa: E402
from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.offline_review import build_full_review_config  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def _install_head_rule() -> None:
    source = subprocess.check_output(
        ["git", "show", "HEAD:bim_review_engine/bim_engine/dimension_annotations.py"],
        cwd=str(REPO),
    ).decode("utf-8")
    start = source.index("def _mark_association(")
    end = source.index("def _view_heading_association(")
    namespace = dict(da.__dict__)
    exec(compile(source[start:end], "<head>", "exec"), namespace)
    da._mark_association = namespace["_mark_association"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--rows-output", required=True)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args(argv)

    _install_head_rule()
    cfg = build_full_review_config(
        Path(args.data_dir), source_root=Path(args.source_root), ocr_enabled=bool(args.ocr)
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    started = time.perf_counter()
    outcome = ProcessingController(db, cfg).start_run(Path(args.source_root))
    extracted = time.perf_counter()
    IndexingController(db, cfg).index_run(outcome.run_id)
    indexed = time.perf_counter()
    detection = DetectionController(db, cfg).detect(outcome.run_id)
    detected = time.perf_counter()
    status_counts = {
        row["status"]: row["n"]
        for row in db.conn.execute(
            "SELECT status, COUNT(*) AS n FROM dimension_annotations WHERE run_id = ? "
            "GROUP BY status",
            (outcome.run_id,),
        )
    }
    subjects = db.conn.execute(
        "SELECT COUNT(*) AS n FROM dimension_annotations WHERE run_id = ? "
        "AND identity_scope IS NOT NULL",
        (outcome.run_id,),
    ).fetchone()["n"]
    comparisons = {
        row["comparison_state"]: row["n"]
        for row in db.conn.execute(
            "SELECT comparison_state, COUNT(*) AS n FROM visual_comparisons "
            "WHERE run_id = ? GROUP BY comparison_state",
            (outcome.run_id,),
        )
    }
    rows = []
    for row in db.conn.execute(
        "SELECT page_uid, annotation_key, status, identity_scope, property_name, "
        "evidence_json FROM dimension_annotations WHERE run_id = ? "
        "ORDER BY page_uid, annotation_key",
        (outcome.run_id,),
    ):
        evidence = json.loads(row["evidence_json"] or "{}")
        mark = evidence.get("mark_association") or {}
        rows.append(
            {
                "page_uid": row["page_uid"],
                "annotation_key": row["annotation_key"],
                "status": row["status"],
                "identity_scope": row["identity_scope"],
                "property_name": row["property_name"],
                "mark": mark.get("mark"),
                "mark_status": mark.get("status"),
            }
        )
    document = {
        "run_id": outcome.run_id,
        "rule": "HEAD (pre-CORE-Q2)",
        "annotation_status": status_counts,
        "annotations_total": sum(status_counts.values()),
        "subjects": subjects,
        "comparisons_by_state": comparisons,
        "findings": db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?",
            (outcome.run_id,),
        ).fetchone()["n"],
        "timing_s": {
            "extract": round(extracted - started, 3),
            "index": round(indexed - extracted, 3),
            "detect": round(detected - indexed, 3),
            "total": round(detected - started, 3),
        },
    }
    Path(args.output).write_text(
        json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    Path(args.rows_output).write_text(
        json.dumps(rows, indent=0, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(document, indent=1))
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
