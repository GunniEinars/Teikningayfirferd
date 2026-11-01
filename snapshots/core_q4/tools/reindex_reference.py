"""CORE-Q4: re-index the real 44-sheet reference collection under the current rules.

Writes only into a fresh disposable data directory. Configuration and entry
points are identical to the CORE-Q3 reference run so the before/after comparison
isolates the candidate-selection correction.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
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

    cfg = build_full_review_config(
        Path(args.data_dir),
        source_root=Path(args.source_root),
        ocr_enabled=bool(args.ocr),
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
    subject_scopes = {
        row["identity_scope"]: row["n"]
        for row in db.conn.execute(
            "SELECT identity_scope, COUNT(*) AS n FROM dimension_annotations "
            "WHERE run_id = ? AND identity_scope IS NOT NULL GROUP BY identity_scope",
            (outcome.run_id,),
        )
    }
    document = {
        "run_id": outcome.run_id,
        "data_dir": str(args.data_dir),
        "ocr_requested": bool(args.ocr),
        "ocr_pages_with_runs": db.conn.execute(
            "SELECT COUNT(DISTINCT page_uid) AS n FROM ocr_runs"
        ).fetchone()["n"],
        "pages": db.conn.execute(
            "SELECT COUNT(*) AS n FROM run_pages WHERE run_id = ?", (outcome.run_id,)
        ).fetchone()["n"],
        "annotation_status": status_counts,
        "annotations_total": sum(status_counts.values()),
        "subjects": subjects,
        "subject_scopes": subject_scopes,
        "comparisons_by_state": comparisons,
        "findings": db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?",
            (outcome.run_id,),
        ).fetchone()["n"],
        "native_dimension_comparison": detection.native_dimension_comparison,
        "geometry_versions": {
            "spatial_geometry": __import__(
                "bim_engine.spatial_geometry", fromlist=["SPATIAL_GEOMETRY_VERSION"]
            ).SPATIAL_GEOMETRY_VERSION,
            "dimension_annotation": __import__(
                "bim_engine.dimension_annotations",
                fromlist=["DIMENSION_ANNOTATION_VERSION"],
            ).DIMENSION_ANNOTATION_VERSION,
            "index_rule": __import__(
                "bim_engine.constants", fromlist=["INDEX_RULE_VERSION"]
            ).INDEX_RULE_VERSION,
        },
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
