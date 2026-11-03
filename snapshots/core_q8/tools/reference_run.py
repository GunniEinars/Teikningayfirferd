"""CORE-Q8 reproducible real-collection run (isolated, native-only).

Usage:
    python snapshots/core_q8/tools/reference_run.py \
        --source-root "<real collection>" \
        --data-dir "<disposable temp dir>" \
        --out snapshots/core_q8/regression.json

The source collection is read only. ``--data-dir`` must be empty/disposable and
must not be the installed production data directory. OCR is disabled so the run
matches the recorded native-only baseline; no provider is selected.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.offline_review import build_full_review_config  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def _assert_disposable(data_dir: Path) -> None:
    installed = (Path(os.environ.get("LOCALAPPDATA", ".")) / "Teikningayfirferd").resolve()
    resolved = data_dir.resolve()
    if resolved == installed or installed in resolved.parents:
        raise SystemExit("refusing to write inside installed production data")
    if (resolved / "bim_review.sqlite3").exists():
        raise SystemExit("data dir already contains a database; use a fresh disposable dir")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ocr", action="store_true", help="enable local OCR (not used for the native baseline)")
    args = ap.parse_args()

    source = Path(args.source_root)
    data_dir = Path(args.data_dir)
    if not source.is_dir():
        raise SystemExit(f"source root not found: {source}")
    _assert_disposable(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    cfg = build_full_review_config(
        data_dir,
        source_root=source,
        ocr_enabled=bool(args.ocr),
        native_comparison=True,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    started = time.perf_counter()
    outcome = ProcessingController(db, cfg).start_run(source)
    extract_seconds = time.perf_counter() - started
    index_started = time.perf_counter()
    IndexingController(db, cfg).index_run(outcome.run_id)
    index_seconds = time.perf_counter() - index_started
    detect_started = time.perf_counter()
    detection = DetectionController(db, cfg).detect(outcome.run_id)
    detect_seconds = time.perf_counter() - detect_started
    total = time.perf_counter() - started

    run_id = outcome.run_id
    db.conn.row_factory = None
    labels = {}
    for rank, row in enumerate(
        db.conn.execute(
            "SELECT rp.page_uid FROM run_pages rp JOIN run_files rf ON rf.run_file_id=rp.run_file_id "
            "WHERE rp.run_id=? ORDER BY rf.run_file_id, rp.page_index",
            (run_id,),
        ),
        start=1,
    ):
        labels[row[0]] = f"SHEET-{rank:03d}"
    status_counts = {
        row[0]: row[1]
        for row in db.conn.execute(
            "SELECT status, COUNT(*) FROM dimension_annotations WHERE run_id=? GROUP BY status",
            (run_id,),
        )
    }
    subject_rows = list(
        db.conn.execute(
            "SELECT orientation, property_name, identity_scope, evidence_json FROM dimension_annotations "
            "WHERE run_id=? AND identity_scope IS NOT NULL",
            (run_id,),
        )
    )
    subjects = Counter()
    for orientation, prop, scope, evidence in subject_rows:
        ma = (json.loads(evidence or "{}").get("mark_association") or {})
        subjects[(ma.get("subject_identifier"), prop, orientation, scope)] += 1
    comparisons = []
    for row in db.conn.execute(
        "SELECT comparison_state, source_value, target_value, source_page_uid, target_page_uid, deterministic_json "
        "FROM visual_comparisons WHERE run_id=? ORDER BY comparison_id",
        (run_id,),
    ):
        payload = json.loads(row[5] or "{}")
        comparisons.append(
            {
                "state": row[0],
                "element_identifier": payload.get("element_identifier"),
                "property_name": payload.get("property_name"),
                "direction": payload.get("direction"),
                "source_value": row[1],
                "target_value": row[2],
                "source_sheet": labels.get(row[3], "SHEET-?"),
                "target_sheet": labels.get(row[4], "SHEET-?"),
                "scope": payload.get("scope"),
                "pipeline": payload.get("pipeline"),
                "edge_basis": (payload.get("relationship") or {}).get("edge_basis"),
                "revision_claim": (payload.get("relationship") or {}).get("revision_claim"),
            }
        )
    report = dict(detection.native_dimension_comparison or {})
    identities = list(
        db.conn.execute(
            "SELECT COUNT(*) FROM drawing_identities WHERE run_id=?", (run_id,)
        )
    )[0][0]
    pages = list(db.conn.execute("SELECT COUNT(*) FROM pages"))[0][0]
    payload = {
        "scope": "CORE-Q8 reproducible real-collection regression (native-only)",
        "source_set": "real 44-sheet reference collection, read only",
        "run_id": run_id,
        "pages": pages,
        "drawing_identities": identities,
        "annotation_status": status_counts,
        "subject_observations": len(subject_rows),
        "distinct_subject_identities": len(subjects),
        "subject_records": [
            {
                "subject": key[0],
                "property": key[1],
                "direction": key[2],
                "identity_scope": key[3],
                "observations": count,
            }
            for key, count in sorted(subjects.items(), key=lambda kv: str(kv[0]))
        ],
        "comparisons": {
            "count": len(comparisons),
            "by_state": dict(Counter(c["state"] for c in comparisons)),
            "records": comparisons,
        },
        "native_report": {
            key: report.get(key)
            for key in (
                "status",
                "pairs_considered",
                "pairs_admitted",
                "pairs_refused",
                "pairs_suppressed_by_subject_anchor",
                "related_page_pairs",
                "related_page_pairs_without_subject",
                "equal_comparisons",
                "different_comparisons",
                "incompatible_comparisons",
                "comparisons_inserted",
                "comparisons_deduplicated",
                "findings_inserted",
                "refusal_counts",
                "cross_view_status",
                "cross_view_pairs_considered",
                "cross_view_pairs_admitted",
                "cross_view_distinct_views",
                "view_reference_status",
                "view_reference_subject_pairs_considered",
                "view_reference_subject_pairs_admitted",
                "view_reference_subject_pairs_refused",
                "cross_revision_status",
                "engineering_complete",
            )
        },
        "timing_seconds": {
            "extract": round(extract_seconds, 2),
            "index": round(index_seconds, 2),
            "detect": round(detect_seconds, 2),
            "total": round(total, 2),
        },
    }
    Path(args.out).write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("run_id", "pages", "annotation_status", "subject_observations", "distinct_subject_identities", "comparisons", "timing_seconds")}, indent=1))
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
