"""Create a disposable GENERALIZATION-4F native GUI acceptance root.

Real PDFs are read only. All generated state is written under
``%TEMP%\\kilo\\generalization_4f\\gui``; no installed data, MAIN database,
DEMO21, USB content, provider credential or production project is touched.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / "tests"))

from bim_engine.detection import DetectionController  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402

CORPUS_CASE = (
    Path(os.environ["BIM_G4F_CASE"]) if os.environ.get("BIM_G4F_CASE") else None
)
CORPUS_CASE_2 = (
    Path(os.environ["BIM_G4F_CASE2"]) if os.environ.get("BIM_G4F_CASE2") else None
)
ROOT = Path(
    os.environ.get(
        "BIM_G4F_GUI_ROOT",
        str(Path(os.environ["TEMP"]) / "kilo" / "generalization_4f" / "gui"),
    )
)
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"
PROJECT_ID = "prj-g4f000000000001"
PROJECT_ID_2 = "prj-g4f000000000002"
PROJECT_NAME = "G4F Source Pointer"


def _build(case: Path, project_dir: Path, project_id: str, name: str):
    source = project_dir / "src"
    source.mkdir(parents=True, exist_ok=True)
    pdfs = {}
    for pdf in sorted(case.glob("*.pdf")):
        def copy_into(destination, src=pdf):
            shutil.copy2(src, destination)

        pdfs[pdf.name] = copy_into

    db, cfg, run_id, _mapping = run_pdf_run(project_dir, pdfs)
    try:
        cfg.native_dimension_comparison_enabled = True
        detection = DetectionController(db, cfg).detect(run_id)
        report = dict(detection.native_dimension_comparison or {})

        def q(sql: str) -> int:
            return int(db.conn.execute(sql).fetchone()[0])

        counts = {
            "pages": q("SELECT COUNT(*) FROM pages"),
            "views": q("SELECT COUNT(*) FROM drawing_views"),
            "annotations": q("SELECT COUNT(*) FROM dimension_annotations"),
            "supported": q(
                "SELECT COUNT(*) FROM dimension_annotations WHERE status='supported'"
            ),
            "local_callout_references": q(
                "SELECT COUNT(*) FROM \"references\" WHERE method='local_callout_bubble'"
            ),
            "local_callout_markers": q(
                "SELECT COUNT(*) FROM markers WHERE method='local_callout_bubble'"
            ),
            "comparisons": q("SELECT COUNT(*) FROM visual_comparisons"),
            "findings": q("SELECT COUNT(*) FROM visual_findings"),
        }
        stage_f: dict[str, int] = {}
        source_pointer: dict[str, int] = {}
        for (evidence_json,) in db.conn.execute(
            "SELECT evidence_json FROM dimension_annotations WHERE run_id=?", (run_id,)
        ):
            try:
                evidence = json.loads(evidence_json or "{}")
            except ValueError:
                continue
            subject = evidence.get("geometric_subject") or {}
            correspondence = subject.get("cross_view_correspondence") or {}
            if isinstance(correspondence, dict) and correspondence.get("status"):
                status = str(correspondence["status"])
                stage_f[status] = stage_f.get(status, 0) + 1
                pointer = correspondence.get("source_pointer_localization") or {}
                if isinstance(pointer, dict) and pointer.get("status"):
                    sp = str(pointer["status"])
                    source_pointer[sp] = source_pointer.get(sp, 0) + 1
        run = db.get_run(run_id)
        run_files = db.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(size_bytes),0) FROM run_files WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        project_root_hash = run["source_root_hash"]
    finally:
        db.close()

    data_dir = ENGINE_ROOT / project_id
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(project_dir / "data"), str(data_dir))
    entry = {
        "id": project_id,
        "name": name,
        "description": "GENERALIZATION-4F isolated native acceptance",
        "folder": str(source),
        "engine_data_dir": str(data_dir),
        "run_id": run_id,
        "kind": "registered",
        "registered_at": "2026-11-07T00:00:00Z",
        "updated_at": "2026-11-07T00:00:00Z",
        "pdf_count": int(run_files[0]),
        "pdf_total_bytes": int(run_files[1]),
        "source_folder_hash": project_root_hash,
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
    return entry, {
        "project_id": project_id,
        "run_id": run_id,
        "counts": counts,
        "stage_f": dict(sorted(stage_f.items())),
        "source_pointer": dict(sorted(source_pointer.items())),
        "cross_view_status": report.get("cross_view_status"),
        "engineering_complete": report.get("engineering_complete"),
    }


def main() -> int:
    if CORPUS_CASE is None:
        raise SystemExit("BIM_G4F_CASE must name the real corpus case directory")
    if not CORPUS_CASE.is_dir():
        raise SystemExit(f"corpus case not found: {CORPUS_CASE}")
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for path in (APP, ENGINE_ROOT, PROJECTS):
        path.mkdir(parents=True, exist_ok=True)

    entry, family = _build(CORPUS_CASE, PROJECTS / "family", PROJECT_ID, PROJECT_NAME)
    entries = [entry]
    families = [family]

    if CORPUS_CASE_2 is not None and CORPUS_CASE_2.is_dir():
        entry2, family2 = _build(
            CORPUS_CASE_2,
            PROJECTS / "family2",
            PROJECT_ID_2,
            "G4F Isolation Control",
        )
        entries.append(entry2)
        families.append(family2)

    (APP / "projects.json").write_text(
        json.dumps({"version": 1, "projects": entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (APP / "credentials").mkdir(exist_ok=True)
    summary = {
        "root": str(ROOT),
        "projects": entries,
        "families": families,
    }
    (ROOT / "setup-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
