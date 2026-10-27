"""Create disposable CORE 3B-R GUI acceptance roots.

Synthetic PDFs only. No installed data, DEMO21/SLN21, provider, credential or
production database is read or written. The GUI must still perform the normal
offline Full Review action; this script only registers isolated source folders
and pre-indexes their synthetic pages.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from tests._core3b_revision_fixture import build_revision_column_pdf  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3br\gui")
APP = ROOT / "app"
ENGINE_ROOT = ROOT / "engine"
PROJECTS = ROOT / "projects"
NUMBER = "21031-TC-902-20000-1"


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
        "registered_at": "2026-10-27T08:00:00Z",
        "updated_at": "2026-10-27T08:00:00Z",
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
    db, _cfg, run_id, _mapping = run_pdf_run(root, pdfs)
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

    # 1 — verified printed title-block identity, explicit A/B, changed 500/550.
    p1 = PROJECTS / "changed"
    info = _analysed(
        p1,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b10000000000001",
            "CORE3BR Changed",
            "CORE 3B-R verified printed revision pair",
            p1,
            info,
        )
    )

    # 2 — same filename in different folders, no printed title-block number.
    p2 = PROJECTS / "filenameonly"
    info = _analysed(
        p2,
        {
            f"one/{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="A", size=500
            ),
            f"two/{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="B", size=550
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b10000000000002",
            "CORE3BR Filenameonly",
            "CORE 3B-R filename-only identity refusal",
            p2,
            info,
        )
    )

    # 3 — competing printed title-block identifiers on both pages.
    p3 = PROJECTS / "ambiguous"
    info = _analysed(
        p3,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path,
                number=NUMBER,
                extra_number="99999-TC-902-20000-9",
                issue="A",
                size=500,
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path,
                number=NUMBER,
                extra_number="88888-TC-902-20000-8",
                issue="B",
                size=550,
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b10000000000003",
            "CORE3BR Ambiguous",
            "CORE 3B-R competing printed identity refusal",
            p3,
            info,
        )
    )

    # 4 — verified printed identity, equal measurement (no finding).
    p4 = PROJECTS / "equal"
    info = _analysed(
        p4,
        {
            "alpha.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "beta.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=500
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b10000000000004",
            "CORE3BR Equal",
            "CORE 3B-R equal printed revision pair",
            p4,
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
