"""Create disposable CORE 3A-R GUI acceptance roots.

Synthetic PDFs only. No installed data, DEMO21/SLN21, provider, credential or
production database is read or written.
"""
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

LONG_A = "1 SNID - STEYPTAR SULUR I GRUNNMYND A-A"
LONG_B = "2 SNID - STEYPTAR SULUR I TVERSNID UM GRUNN B-B"


def _project(pid: str, name: str, description: str, root: Path, info: dict) -> dict:
    data_dir = ENGINE_ROOT / pid
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(root / "data"), str(data_dir))
    return {
        "id": pid,
        "name": name,
        "description": description,
        "folder": str(root / "src"),
        "engine_data_dir": str(data_dir),
        "run_id": info["run_id"],
        "kind": "registered",
        "registered_at": "2026-10-26T19:40:00Z",
        "updated_at": "2026-10-26T19:40:00Z",
        "pdf_count": info["pdf_count"],
        "pdf_total_bytes": info["pdf_total_bytes"],
        "source_folder_hash": info["source_root_hash"],
        "notes": "",
        "relink_root": None,
        "project_number": name.split()[-1].upper(),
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


def _analysed(root: Path, pdfs: dict) -> dict:
    db, _cfg, run_id, _mapping, _dispatcher, _outcome, _detection = run_ocr_pdf_run(
        root,
        pdfs,
        engine_for=lambda _rel, _builder: FakeOcrEngine(number="", absolute_lines=()),
        detect=True,
    )
    try:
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


def main() -> None:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for path in (APP, ENGINE_ROOT, PROJECTS):
        path.mkdir(parents=True, exist_ok=True)

    entries = []

    # 1 — both views, 550 in view A and 500 in view B, long headings.
    p1 = PROJECTS / "oriented"
    info = _analysed(
        p1,
        {
            "cross.pdf": lambda path: build_cross_view_column_pdf(
                path,
                size_a=550,
                size_b=500,
                heading_a=LONG_A,
                heading_b=LONG_B,
            )
        },
    )
    entries.append(
        _project(
            "prj-3a00000000000001",
            "CORE3AR Oriented",
            "CORE 3A-R orientation and long-heading acceptance",
            p1,
            info,
        )
    )

    # 2 — same mark, missing printed column note => truthful partial coverage.
    p2 = PROJECTS / "quarantined"
    info = _analysed(
        p2,
        {
            "cross.pdf": lambda path: build_cross_view_column_pdf(
                path,
                number="21031-TC-902-20000-1-00-A42",
                size_a=500,
                size_b=550,
                include_note=False,
            )
        },
    )
    entries.append(
        _project(
            "prj-3a00000000000002",
            "CORE3AR Quarantined",
            "CORE 3A-R quarantined evidence coverage",
            p2,
            info,
        )
    )

    # 3 — one valid cross-view sheet and one quarantined sheet in one project.
    p3 = PROJECTS / "mixed"
    info = _analysed(
        p3,
        {
            "valid.pdf": lambda path: build_cross_view_column_pdf(
                path,
                number="21031-TC-902-20000-1-00-A41",
                size_a=550,
                size_b=500,
            ),
            "invalid.pdf": lambda path: build_cross_view_column_pdf(
                path,
                number="21031-TC-902-20000-1-00-A43",
                size_a=500,
                size_b=550,
                include_note=False,
            ),
        },
    )
    entries.append(
        _project(
            "prj-3a00000000000003",
            "CORE3AR Mixed",
            "CORE 3A-R valid and invalid subjects in one project",
            p3,
            info,
        )
    )

    (APP / "projects.json").write_text(
        json.dumps({"version": 1, "projects": entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (APP / "credentials").mkdir(exist_ok=True)
    print(json.dumps({"root": str(ROOT), "projects": entries}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
