"""Create a disposable GENERALIZATION-4H native GUI acceptance root.

The existing isolated 44-sheet run database is copied; real PDFs are read only
through the registered source folder. All generated state stays under
``%TEMP%\\kilo\\generalization_4h\\gui``. No installed data, MAIN database,
DEMO21, USB content, provider credential or production project is touched.

Usage:
    python snapshots/generalization_4h/tools/setup_gui.py \
        --db <isolated 44-sheet bim_review.sqlite3> \
        --source-root <authorized corpus src> \
        [--root <disposable root>]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.storage import Database  # noqa: E402

PROJECT_ID = "prj-g4h000000000001"
PROJECT_ID_2 = "prj-g4h000000000002"
PROJECT_NAME = "G4H Authority Audit"
PROJECT_NAME_2 = "G4H Isolation Control"


def _copy_run(db_path: Path, target_dir: Path) -> dict:
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(db_path, target_dir / "bim_review.sqlite3")
    for name in ("visual", "reports"):
        source = db_path.parent / name
        if source.is_dir():
            shutil.copytree(source, target_dir / name, dirs_exist_ok=True)
    db = Database(target_dir / "bim_review.sqlite3")
    try:
        run = db.conn.execute(
            "SELECT run_id, source_root_hash FROM runs ORDER BY created_at LIMIT 1"
        ).fetchone()
        files = db.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM run_files"
        ).fetchone()
    finally:
        db.close()
    return {
        "run_id": run["run_id"],
        "source_root_hash": run["source_root_hash"],
        "pdf_count": int(files[0]),
        "pdf_total_bytes": int(files[1]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--source-root", required=True)
    parser.add_argument(
        "--root",
        default=str(Path(__import__("os").environ["TEMP"]) / "kilo" / "generalization_4h" / "gui"),
    )
    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    source_root = Path(args.source_root).resolve()
    if not db_path.is_file():
        raise SystemExit(f"database not found: {db_path}")
    if not source_root.is_dir():
        raise SystemExit(f"source root not found: {source_root}")

    root = Path(args.root)
    if root.exists():
        shutil.rmtree(root)
    app = root / "app"
    engine_root = root / "engine"
    app.mkdir(parents=True)
    engine_root.mkdir(parents=True)

    primary_dir = engine_root / PROJECT_ID
    primary = _copy_run(db_path, primary_dir)

    control_dir = engine_root / PROJECT_ID_2
    control_dir.mkdir(parents=True)
    control = Database(control_dir / "bim_review.sqlite3")
    try:
        control.init_schema()
    finally:
        control.close()

    entries = [
        {
            "id": PROJECT_ID,
            "name": PROJECT_NAME,
            "description": "GENERALIZATION-4H isolated native acceptance",
            "folder": str(source_root),
            "engine_data_dir": str(primary_dir),
            "run_id": primary["run_id"],
            "kind": "registered",
            "registered_at": "2026-11-07T00:00:00Z",
            "updated_at": "2026-11-07T00:00:00Z",
            "pdf_count": primary["pdf_count"],
            "pdf_total_bytes": primary["pdf_total_bytes"],
            "source_folder_hash": primary["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "",
            "discipline": "",
            "work_package": "",
            "client": "",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": False,
            "cloud_authorized_run": None,
            "cloud_authorized_fingerprint": None,
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        },
        {
            "id": PROJECT_ID_2,
            "name": PROJECT_NAME_2,
            "description": "Empty isolated project for project/run isolation",
            "folder": str(control_dir),
            "engine_data_dir": str(control_dir),
            "run_id": "",
            "kind": "registered",
            "registered_at": "2026-11-07T00:00:00Z",
            "updated_at": "2026-11-07T00:00:00Z",
            "pdf_count": 0,
            "pdf_total_bytes": 0,
            "source_folder_hash": None,
            "notes": "",
            "relink_root": None,
            "project_number": "",
            "discipline": "",
            "work_package": "",
            "client": "",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": False,
            "cloud_authorized_run": None,
            "cloud_authorized_fingerprint": None,
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        },
    ]
    (app / "projects.json").write_text(
        json.dumps({"version": 1, "projects": entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (app / "credentials").mkdir(exist_ok=True)
    summary = {
        "root": str(root),
        "primary": {"project_id": PROJECT_ID, **primary},
        "control": {"project_id": PROJECT_ID_2, "run_id": None},
    }
    (root / "setup-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
