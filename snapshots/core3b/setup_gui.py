"""Create disposable CORE 3B GUI acceptance roots.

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

from tests._core3b_revision_fixture import build_revision_column_pdf  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3b\gui")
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
        "registered_at": "2026-10-27T01:30:00Z",
        "updated_at": "2026-10-27T01:30:00Z",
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

    # 1 — same base drawing, explicit revisions A/B, changed 500 -> 550.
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
            "prj-3b00000000000001",
            "CORE3B Changed",
            "CORE 3B changed revision acceptance",
            p1,
            info,
        )
    )

    # 2 — same pair, equal values: no false revision change.
    p2 = PROJECTS / "equal"
    info = _analysed(
        p2,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=500
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b00000000000002",
            "CORE3B Equal",
            "CORE 3B equal revision acceptance",
            p2,
            info,
        )
    )

    # 3 — three explicit revisions, no chronology claim, bounded pairs.
    p3 = PROJECTS / "three"
    info = _analysed(
        p3,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
            "rev-c.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="C", size=600
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b00000000000003",
            "CORE3B Three",
            "CORE 3B three-revision bounded-pair acceptance",
            p3,
            info,
        )
    )

    # 4 — similar-looking identifiers: not a proven revision pair.
    p4 = PROJECTS / "unrelated"
    info = _analysed(
        p4,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number="21031-TC-902-20000-2", issue="B", size=550
            ),
        },
    )
    entries.append(
        _project(
            "prj-3b00000000000004",
            "CORE3B Unrelated",
            "CORE 3B unproven base-identifier refusal",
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
