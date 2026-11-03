"""CORE-AI-8: separate bridge process cost from engine/SQLite execution cost.

Read-only: the preserved fixture database is opened with ``mode=ro`` and no
schema initialisation, exactly like the production bridge read path.
"""

from __future__ import annotations

import json
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "bim_review_engine"
FIXTURE = Path(
    os.environ.get(
        "CORE_AI_8_FIXTURE", Path(tempfile.gettempdir()) / "kilo" / "coreai6r" / "gui"
    )
)
PROJECT = os.environ.get("CORE_AI_8_PROJECT", "prj-a16a000000000001")
RUN_ID = os.environ.get("CORE_AI_8_RUN", "run-20261102-034757-30db723f")
DB = FIXTURE / "engine" / PROJECT / "bim_review.sqlite3"
ROUNDS = 5


def p50(values):
    return round(statistics.median(values) * 1000, 1)


def read_only_db():
    sys.path.insert(0, str(ENGINE))
    from bim_engine.storage import Database

    conn = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    db = Database.__new__(Database)
    db.db_path = DB
    db.conn = conn
    return db


def main():
    sys.path.insert(0, str(ENGINE))
    from bim_engine.config import Config
    from bim_engine.controller import ProcessingController
    from bim_engine.drawing_set_review import (
        build_review_from_context,
        load_view_reference_context,
    )
    from bim_engine.offline_review import build_full_review_config, ocr_status
    from bim_engine.review_contract import build_review_contract

    db = read_only_db()
    cfg = Config(data_dir=DB.parent)
    controller = ProcessingController(db, cfg)
    result = {"fixture": str(FIXTURE), "run_id": RUN_ID, "rounds": ROUNDS}

    def timed(fn):
        values = []
        for _ in range(ROUNDS):
            started = time.perf_counter()
            fn()
            values.append(time.perf_counter() - started)
        return {"p50_ms": p50(values), "values_ms": [round(v * 1000, 1) for v in values]}

    result["build_review_contract"] = timed(lambda: build_review_contract(db, RUN_ID))
    result["run_status_engine"] = timed(lambda: controller.status(RUN_ID))
    result["visual_status_engine"] = timed(lambda: controller.status(RUN_ID))
    result["view_references_engine"] = timed(
        lambda: build_review_from_context(load_view_reference_context(db, RUN_ID))
    )
    result["ocr_status_engine"] = timed(
        lambda: ocr_status(build_full_review_config(DB.parent, ocr_enabled=True))
    )
    db.close()

    # Process-level baselines (no database work).
    def run_process(argv):
        values = []
        for _ in range(ROUNDS):
            started = time.perf_counter()
            proc = subprocess.run(
                argv,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            values.append(time.perf_counter() - started)
            if proc.returncode != 0 and "review-assistant-info" not in argv:
                raise SystemExit(proc.stderr[-400:])
        return {"p50_ms": p50(values), "values_ms": [round(v * 1000, 1) for v in values]}

    result["python_startup"] = run_process([sys.executable, "-c", "pass"])
    result["bridge_no_db"] = run_process(
        [sys.executable, str(ROOT / "desktop" / "bridge" / "bim_bridge.py"), "review-assistant-info"]
    )

    out = Path(__file__).with_name("engine-time.json")
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
