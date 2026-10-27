"""Add a disposable equal-value CORE 3A-R GUI project to the isolated roots."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / "tests"))

from tests._core3a_cross_view_fixture import build_cross_view_column_pdf  # noqa: E402
from tests._offline_core1r_fixture import FakeOcrEngine, run_ocr_pdf_run  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3ar\gui")
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"
PID = "prj-3a00000000000004"


def main() -> None:
    registry_path = APP / "projects.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["projects"] = [p for p in registry["projects"] if p["id"] != PID]
    root = PROJECTS / "equal"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    db, _cfg, run_id, _m, _d, _o, _det = run_ocr_pdf_run(
        root,
        {
            "equal.pdf": lambda path: build_cross_view_column_pdf(
                path,
                number="21031-TC-902-20000-1-00-A44",
                size_a=500,
                size_b=500,
            )
        },
        engine_for=lambda _rel, _builder: FakeOcrEngine(number="", absolute_lines=()),
        detect=True,
    )
    try:
        run = db.get_run(run_id)
        pdf_count = db.conn.execute(
            "SELECT COUNT(*) FROM run_files WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        total = sum(
            int(row[0] or 0)
            for row in db.conn.execute(
                "SELECT size_bytes FROM run_files WHERE run_id = ?", (run_id,)
            )
        )
        finding_count = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
    finally:
        db.close()
    data_dir = ENGINE_ROOT / PID
    if data_dir.exists():
        shutil.rmtree(data_dir)
    shutil.move(str(root / "data"), str(data_dir))
    registry["projects"].append(
        {
            "id": PID,
            "name": "CORE3AR Equal",
            "description": "CORE 3A-R equal readings must create no finding",
            "folder": str(root / "src"),
            "engine_data_dir": str(data_dir),
            "run_id": run_id,
            "kind": "registered",
            "registered_at": "2026-10-26T19:50:00Z",
            "updated_at": "2026-10-26T19:50:00Z",
            "pdf_count": pdf_count,
            "pdf_total_bytes": total,
            "source_folder_hash": run["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "EQUAL",
            "discipline": "",
            "work_package": "",
            "client": "QA",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": False,
            "cloud_authorized_run": None,
            "cloud_authorized_fingerprint": None,
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        }
    )
    registry_path.write_text(
        json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"run_id": run_id, "findings": finding_count}))


if __name__ == "__main__":
    main()
