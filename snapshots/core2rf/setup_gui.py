"""Create disposable Core 2R-F GUI acceptance roots.

Synthetic PDFs only. No installed data, DEMO21/SLN21, provider or credential is
read or written.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / "tests"))

from tests._offline_core1r_fixture import (  # noqa: E402
    FakeOcrEngine,
    build_tagged_column_pdf,
    run_ocr_pdf_run,
)

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core2rf\gui")
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"


def project_id() -> str:
    return "prj-" + uuid.uuid4().hex[:16]


def make_pdfs(source: Path) -> dict:
    source.mkdir(parents=True, exist_ok=True)
    return {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A41", size=500
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A42", size=550
        ),
    }


def engine_for(_rel, _builder):
    return FakeOcrEngine(number="", absolute_lines=())


def create_analysed(project_root: Path, *, accept: bool = False, fail_v2: bool = False):
    source = project_root / "src"
    pdfs = make_pdfs(source)
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = run_ocr_pdf_run(
        project_root, pdfs, engine_for=engine_for
    )
    try:
        if accept:
            from bim_engine.visual_store import VisualStore

            row = db.conn.execute(
                "SELECT visual_finding_id FROM visual_findings WHERE run_id = ? "
                "ORDER BY visual_finding_id LIMIT 1",
                (run_id,),
            ).fetchone()
            assert row is not None
            VisualStore(db).set_visual_finding_review(
                int(row["visual_finding_id"]),
                "accepted",
                note="2R-F GUI acceptance review note",
                reviewed_by="GUI-ACCEPTANCE",
            )
        if fail_v2:
            os.environ["BIM_V2_DEV"] = "1"
            os.environ["BIM_V2_SYNTHETIC_ROOTS"] = str(ROOT)
            from bim_engine import orchestrator
            from bim_engine.v2_dev_runtime import run_v2_dev_analysis

            original = orchestrator.execute_specialists

            def _boom(*_a, **_k):
                raise RuntimeError("2R-F GUI induced V2 failure")

            orchestrator.execute_specialists = _boom
            try:
                try:
                    run_v2_dev_analysis(
                        db, cfg, run_id, provider=None, render=False,
                        max_workers=8, localized_escalation=False,
                        persist_findings=True,
                    )
                except RuntimeError:
                    pass
            finally:
                orchestrator.execute_specialists = original
        status = cfg  # keep reference for db path
        run = db.get_run(run_id)
        return {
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
    finally:
        db.close()


def move_data(project_root: Path, pid: str) -> Path:
    target = ENGINE_ROOT / pid
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(project_root / "data"), str(target))
    return target


def main() -> None:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    APP.mkdir(parents=True)
    ENGINE_ROOT.mkdir(parents=True)
    PROJECTS.mkdir(parents=True)

    entries = []

    # Main project: B1 fresh-review transition + B3 real V2 materialization.
    pid = project_id()
    main_root = PROJECTS / "main"
    info = create_analysed(main_root)
    data_dir = move_data(main_root, pid)
    entries.append(
        {
            "id": pid,
            "name": "CORE2RF Main",
            "description": "2R-F fresh review and materialization acceptance",
            "folder": str(main_root / "src"),
            "engine_data_dir": str(data_dir),
            "run_id": info["run_id"],
            "kind": "registered",
            "registered_at": "2026-10-26T12:40:00Z",
            "updated_at": "2026-10-26T12:40:00Z",
            "pdf_count": info["pdf_count"],
            "pdf_total_bytes": info["pdf_total_bytes"],
            "source_folder_hash": info["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "2RF-MAIN",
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

    # Failed V2 project: Results and both PDFs must report failure.
    pid = project_id()
    fail_root = PROJECTS / "failed"
    info = create_analysed(fail_root, fail_v2=True)
    data_dir = move_data(fail_root, pid)
    entries.append(
        {
            "id": pid,
            "name": "CORE2RF FailedV2",
            "description": "2R-F induced orchestration failure",
            "folder": str(fail_root / "src"),
            "engine_data_dir": str(data_dir),
            "run_id": info["run_id"],
            "kind": "registered",
            "registered_at": "2026-10-26T12:40:00Z",
            "updated_at": "2026-10-26T12:40:00Z",
            "pdf_count": info["pdf_count"],
            "pdf_total_bytes": info["pdf_total_bytes"],
            "source_folder_hash": info["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "2RF-FAIL",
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

    # Unavailable-source project: accepted review must survive; current
    # confirmation withheld with a visible warning.
    pid = project_id()
    unavailable_root = PROJECTS / "unavailable"
    info = create_analysed(unavailable_root, accept=True)
    data_dir = move_data(unavailable_root, pid)
    (unavailable_root / "src").rename(unavailable_root / "src-moved")
    entries.append(
        {
            "id": pid,
            "name": "CORE2RF Unavailable",
            "description": "2R-F source verification limitation",
            "folder": str(unavailable_root / "src"),
            "engine_data_dir": str(data_dir),
            "run_id": info["run_id"],
            "kind": "registered",
            "registered_at": "2026-10-26T12:40:00Z",
            "updated_at": "2026-10-26T12:40:00Z",
            "pdf_count": info["pdf_count"],
            "pdf_total_bytes": info["pdf_total_bytes"],
            "source_folder_hash": info["source_root_hash"],
            "notes": "",
            "relink_root": None,
            "project_number": "2RF-UNVER",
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

    (APP / "projects.json").write_text(
        json.dumps({"version": 1, "projects": entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (APP / "credentials").mkdir(exist_ok=True)
    print(json.dumps({"root": str(ROOT), "projects": entries}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
