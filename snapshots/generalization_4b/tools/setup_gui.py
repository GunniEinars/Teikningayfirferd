"""Create a disposable GENERALIZATION-4B GUI acceptance root.

The real case PDFs are only read. All generated state is written under
``%TEMP%\\kilo\\generalization_4b\\gui``; no installed data, MAIN database,
DEMO21, USB content, provider credential or production project is touched.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / "tests"))

from bim_engine.detection import DetectionController  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402

CORPUS_CASE = Path(os.environ["BIM_G4B_CASE"])
ROOT = Path(
    os.environ.get(
        "BIM_G4B_GUI_ROOT",
        str(Path(os.environ["TEMP"]) / "kilo" / "generalization_4b" / "gui"),
    )
)
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"
PROJECT_ID = "prj-g4b000000000001"
PROJECT_NAME = "G4B View Segmentation"


def main() -> None:
    if not CORPUS_CASE.is_dir():
        raise SystemExit(f"corpus case not found: {CORPUS_CASE}")
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for path in (APP, ENGINE_ROOT, PROJECTS):
        path.mkdir(parents=True, exist_ok=True)

    source = PROJECTS / "family"
    source.mkdir(parents=True, exist_ok=True)
    pdfs = {}
    for pdf in sorted(CORPUS_CASE.glob("*.pdf")):
        def copy_into(destination, src=pdf):
            shutil.copy2(src, destination)

        pdfs[pdf.name] = copy_into

    db, cfg, run_id, _mapping = run_pdf_run(source, pdfs)
    try:
        cfg.native_dimension_comparison_enabled = True
        detection = DetectionController(db, cfg).detect(run_id)
        report = dict(detection.native_dimension_comparison or {})
        run = db.get_run(run_id)
        pdf_count = int(
            db.conn.execute(
                "SELECT COUNT(*) FROM run_files WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        pdf_total_bytes = int(
            db.conn.execute(
                "SELECT COALESCE(SUM(size_bytes),0) FROM run_files WHERE run_id = ?",
                (run_id,),
            ).fetchone()[0]
        )
        comparison_count = int(
            db.conn.execute(
                "SELECT COUNT(*) FROM visual_comparisons WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        finding_count = int(
            db.conn.execute(
                "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        views = int(
            db.conn.execute("SELECT COUNT(*) FROM drawing_views").fetchone()[0]
        )
        geometry_views = int(
            db.conn.execute(
                "SELECT COUNT(*) FROM drawing_views WHERE region_basis='geometry_cluster'"
            ).fetchone()[0]
        )
        annotations = int(
            db.conn.execute("SELECT COUNT(*) FROM dimension_annotations").fetchone()[0]
        )
    finally:
        db.close()

    data_dir = ENGINE_ROOT / PROJECT_ID
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source / "data"), str(data_dir))
    entry = {
        "id": PROJECT_ID,
        "name": PROJECT_NAME,
        "description": "GENERALIZATION-4B isolated native acceptance",
        "folder": str(source / "src"),
        "engine_data_dir": str(data_dir),
        "run_id": run_id,
        "kind": "registered",
        "registered_at": "2026-11-07T00:00:00Z",
        "updated_at": "2026-11-07T00:00:00Z",
        "pdf_count": pdf_count,
        "pdf_total_bytes": pdf_total_bytes,
        "source_folder_hash": run["source_root_hash"],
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
    }
    (APP / "projects.json").write_text(
        json.dumps({"version": 1, "projects": [entry]}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (APP / "credentials").mkdir(exist_ok=True)
    summary = {
        "root": str(ROOT),
        "project": entry,
        "run_id": run_id,
        "views": views,
        "geometry_cluster_views": geometry_views,
        "annotations": annotations,
        "comparison_count": comparison_count,
        "finding_count": finding_count,
        "engineering_complete": report.get("engineering_complete"),
        "cross_view_status": report.get("cross_view_status"),
        "duplicate_submission_status": report.get("duplicate_submission_status"),
    }
    (ROOT / "setup-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
