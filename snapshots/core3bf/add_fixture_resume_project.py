"""Add a visible-UI V1 resume project that uses the existing DEV offline fixture.

The bridge's ``BIM_TEST_VISUAL_FIXTURE=1`` seam overrides the provider to the
deterministic scripted provider (``is_live=False``), so the visible UI resume can
complete a real full visual pass without constructing a live provider or opening
a network connection. The fixture is not a real-model accuracy claim.
"""
from __future__ import annotations

import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.detection import DetectionController  # noqa: E402
from tests._core3b_revision_fixture import build_revision_column_pdf  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3bf\gui")
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"
NUMBER = "21031-TC-902-20000-1"
PID = "prj-3bf1000000000006"
NAME = "CORE3BF Changed V1 Fixture"

DISCOVERY_MIN = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [],
    "potential_inconsistencies": [],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
}
CANDIDATE_VERIFY = {
    "assessment": "insufficient_visual_evidence",
    "both_sides_examined": False,
    "confidence": "medium",
    "explanation_is": "Engin viðbótargögn í prófunargagni.",
    "limitations_is": "",
}


def main() -> None:
    (ROOT / "visual-fixture.json").write_text(
        json.dumps(
            {
                "page_overview": DISCOVERY_MIN,
                "region_discovery": DISCOVERY_MIN,
                "candidate_verify": CANDIDATE_VERIFY,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    projects_file = APP / "projects.json"
    data = json.loads(projects_file.read_text(encoding="utf-8"))
    if any(p["id"] == PID for p in data["projects"]):
        print("project already exists")
        return
    root = PROJECTS / "changed-v1-fixture"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, _mapping = run_pdf_run(
        root,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)
    run = db.get_run(run_id)
    info = {
        "run_id": run_id,
        "source_root_hash": run["source_root_hash"],
        "pdf_count": db.conn.execute(
            "SELECT COUNT(*) FROM run_files WHERE run_id = ?", (run_id,)
        ).fetchone()[0],
        "pdf_total_bytes": sum(
            int(row[0] or 0)
            for row in db.conn.execute(
                "SELECT size_bytes FROM run_files WHERE run_id = ?", (run_id,)
            )
        ),
    }
    db.close()
    data_dir = ENGINE_ROOT / PID
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(root / "data"), str(data_dir))
    data["projects"].append(
        {
            "id": PID,
            "name": NAME,
            "description": "CORE 3B-F visible-UI V1 resume with the DEV offline scripted visual fixture",
            "folder": str(root / "src"),
            "engine_data_dir": str(data_dir),
            "run_id": info["run_id"],
            "kind": "registered",
            "registered_at": "2026-10-27T10:00:00Z",
            "updated_at": "2026-10-27T10:00:00Z",
            "pdf_count": info["pdf_count"],
            "pdf_total_bytes": info["pdf_total_bytes"],
            "source_folder_hash": info["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "FIXTURE",
            "discipline": "",
            "work_package": "",
            "client": "QA",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": True,
            "cloud_authorized_run": info["run_id"],
            "cloud_authorized_fingerprint": info["source_root_hash"],
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        }
    )
    projects_file.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"project": data["projects"][-1]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
