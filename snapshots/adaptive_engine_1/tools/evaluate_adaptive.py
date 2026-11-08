"""Read-only Adaptive Engine-1 evaluation on a persisted run database.

Usage (never point this at the installed production database for --detect):

    python evaluate_adaptive.py --db <copy.sqlite3> --label "44-sheet" \
        --out result.json [--detect]

Without ``--detect`` the database is opened read-only and only the planner and
the R-I1 evidence check are evaluated. With ``--detect`` the caller must pass a
**disposable copy**; the script then runs the canonical DetectionController on
that copy and records before/after findings. The script refuses to run
``--detect`` against a path under the installed application data directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[3] / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.adaptive_analysis import (  # noqa: E402
    build_adaptive_plan,
    latest_adaptive_plan,
    plan_limitations_for_contract,
)
from bim_engine.config import Config  # noqa: E402
from bim_engine.duplicate_dimension import (  # noqa: E402
    candidate_pages,
    detect_duplicate_dimensions,
)
from bim_engine.storage import Database  # noqa: E402


def _installed_data_root() -> Path:
    return Path(os.path.expandvars(r"%LOCALAPPDATA%\Teikningayfirferd"))


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _finding_counts(db) -> dict[str, int]:
    return {
        str(row[0]): int(row[1])
        for row in db.conn.execute(
            "SELECT category, COUNT(*) FROM findings GROUP BY category"
        )
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--detect", action="store_true")
    args = ap.parse_args()
    db_path = Path(args.db)
    if args.detect and _is_under(db_path, _installed_data_root()):
        raise SystemExit(
            "refusing --detect against installed application data; use a disposable copy"
        )

    if args.detect:
        db = Database(db_path)
    else:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row

        class ReadOnlyDB:
            conn = con

        db = ReadOnlyDB()
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        t0 = time.time()
        plan = build_adaptive_plan(
            db,
            run_id,
            engine_version="adaptive-engine-1-evaluation",
            ocr_requested=False,
            ocr_feature_requested=False,
        )
        plan_seconds = round(time.time() - t0, 3)
        t0 = time.time()
        result = detect_duplicate_dimensions(db, run_id)
        check_seconds = round(time.time() - t0, 3)
        # Aggregate only. Real-corpus evidence must never store a drawing value,
        # footprint, page identifier or source path.
        check_payload = result.to_dict()
        check_payload.pop("groups", None)
        plan_checks = []
        for item in (plan.selection.get("checks") or []):
            if not isinstance(item, dict):
                continue
            plan_checks.append(
                {
                    key: item.get(key)
                    for key in (
                        "check_id",
                        "title_is",
                        "implemented",
                        "selected",
                        "eligible",
                        "not_applicable",
                        "deferred",
                        "unsupported",
                    )
                }
            )
        payload = {
            "type": "adaptive_engine_1.evaluation",
            "label": args.label,
            "db_sha256": _sha256(db_path),
            "run_id_present": bool(run_id),
            "plan_seconds": plan_seconds,
            "check_seconds": check_seconds,
            "plan": {
                "version": plan.version,
                "page_strategies": plan.selection.get("strategies"),
                "checks": plan_checks,
                "unsupported_checks": plan.selection.get("unsupported_checks"),
                "pages_selected_for_duplicate_check": plan.selection.get(
                    "pages_selected_for_duplicate_check"
                ),
            },
            "duplicate_dimension": check_payload,
            "limitations": list(plan_limitations_for_contract(plan.to_dict())),
        }
        if args.detect:
            from bim_engine.detection import DetectionController

            before = _finding_counts(db)
            cfg = Config(data_dir=db_path.parent, db_path=db_path)
            t0 = time.time()
            outcome = DetectionController(db, cfg).detect(run_id)
            detect_seconds = round(time.time() - t0, 3)
            after = _finding_counts(db)
            persisted = latest_adaptive_plan(db, run_id)
            payload["detection"] = {
                "seconds": detect_seconds,
                "status": outcome.status,
                "complete": outcome.complete,
                "rules_total": outcome.rules_total,
                "rules_completed": outcome.rules_completed,
                "rules_failed": outcome.rules_failed,
                "findings_before": before,
                "findings_after": after,
                "new_r_i1_category_findings": int(
                    after.get("conflicting_duplicate_dimension", 0)
                    - before.get("conflicting_duplicate_dimension", 0)
                ),
                "persisted_state": persisted.get("state") if persisted else None,
                "persisted_outcome": persisted.get("outcome") if persisted else None,
            }
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps({k: payload[k] for k in ("label", "plan_seconds", "check_seconds")}))
        return 0
    finally:
        try:
            db.conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
