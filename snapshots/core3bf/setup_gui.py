"""Create disposable CORE 3B-F GUI acceptance roots.

Synthetic PDFs only. No installed data, production database, DEMO21/SLN21,
provider, credential or network state is read, written or required.

Two kinds of persisted evidence are seeded deliberately:

* ``changed-v1`` has a durable ``phase=v1_native_dimension_comparison`` visual
  run and **no** ``phase=full`` run. This is the exact checkpoint shape that made
  an explicit V1 Full Review resume fail with ``VisualRunNotFoundError``.
* ``ocr`` and ``mixed`` contain persisted synthetic identity evidence with an
  OCR-only printed identity and an OCR revision field respectively. This
  exercises the production admission path; it does not claim real OCR accuracy.

The normal GUI Full Review action is still required for every project.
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
WEBVIEW = ROOT / "webview"
LOGS = ROOT / "logs"
NUMBER = "21031-TC-902-20000-1"
OTHER = "21031-TC-902-20000-2"


IDENTITY_SQL = """
SELECT di.identity_id, di.evidence_json
FROM drawing_identities di
JOIN run_pages rp ON rp.page_uid = di.page_uid AND rp.run_id = di.run_id
JOIN run_files rf ON rf.run_file_id = rp.run_file_id
WHERE di.run_id = ? AND rf.rel_path = ?
ORDER BY di.identity_id
"""


def _patch_identity(db, run_id: str, rel_path: str, mutate, *, columns=None) -> None:
    row = db.conn.execute(IDENTITY_SQL, (run_id, rel_path)).fetchone()
    if row is None:
        raise SystemExit(f"no identity for {rel_path}")
    evidence = json.loads(row["evidence_json"] or "{}")
    mutate(evidence)
    assignments = ["evidence_json = ?"]
    params: list = [json.dumps(evidence, ensure_ascii=False, sort_keys=True)]
    for column, value in (columns or {}).items():
        assignments.append(f"{column} = ?")
        params.append(value)
    params.append(int(row["identity_id"]))
    db.conn.execute(
        f"UPDATE drawing_identities SET {', '.join(assignments)} "
        "WHERE identity_id = ?",
        params,
    )
    db.conn.commit()


def _project(
    pid: str,
    name: str,
    description: str,
    root: Path,
    info: dict,
    *,
    cloud_authorized: bool,
) -> dict:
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
        "registered_at": "2026-10-27T10:00:00Z",
        "updated_at": "2026-10-27T10:00:00Z",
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
        "cloud_authorized": cloud_authorized,
        "cloud_authorized_run": info["run_id"] if cloud_authorized else None,
        "cloud_authorized_fingerprint": (
            info["source_root_hash"] if cloud_authorized else None
        ),
        "ai_metadata_authorized_at": None,
        "ai_metadata_scope": None,
    }


def _analysed(root: Path, pdfs: dict, *, pre_detect: bool = False):
    db, cfg, run_id, _mapping = run_pdf_run(root, pdfs)
    if pre_detect:
        # Production detection with the accepted V1 native comparison enabled.
        # This materialises the durable `v1_native_dimension_comparison`
        # visual run while deliberately creating no `phase=full` run.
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
    return info, db, cfg


def _make_ocr_only(evidence: dict) -> None:
    evidence["titleblock_evidence_origin"] = "ocr"
    evidence["ocr_only_titleblock_identity"] = True


def _make_ocr_revision(evidence: dict) -> None:
    origins = dict(evidence.get("titleblock_field_origins") or {})
    origins["issue"] = "ocr"
    evidence["titleblock_field_origins"] = origins


def main() -> None:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for path in (APP, ENGINE_ROOT, PROJECTS, WEBVIEW, LOGS):
        path.mkdir(parents=True, exist_ok=True)

    entries = []

    # 1 — ordinary V2 Full Review, fresh action, native A/B 500/550.
    p1 = PROJECTS / "changed-v2"
    info, db, _ = _analysed(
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
    db.close()
    entries.append(
        _project(
            "prj-3bf1000000000001",
            "CORE3BF Changed V2",
            "CORE 3B-F normal V2 offline Full Review",
            p1,
            info,
            cloud_authorized=False,
        )
    )

    # 2 — V1 resume with a comparison-only visual run and no full visual run.
    p2 = PROJECTS / "changed-v1"
    info, db, _ = _analysed(
        p2,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
        pre_detect=True,
    )
    db.close()
    entries.append(
        _project(
            "prj-3bf1000000000002",
            "CORE3BF Changed V1",
            "CORE 3B-F V1 resume with no phase=full visual run",
            p2,
            info,
            cloud_authorized=True,
        )
    )

    # 3 — two OCR-only identities that claim the same printed base even though
    # the source drawings print different numbers. Seed AFTER indexing.
    p3 = PROJECTS / "ocr"
    info, db, _ = _analysed(
        p3,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=OTHER, issue="B", size=550
            ),
        },
    )
    for rel_path in ("rev-a.pdf", "rev-b.pdf"):
        _patch_identity(
            db,
            info["run_id"],
            rel_path,
            _make_ocr_only,
            columns={
                "titleblock_identifier": NUMBER,
                "full_identifier": NUMBER,
                "normalized_identifier": NUMBER,
            },
        )
    db.close()
    entries.append(
        _project(
            "prj-3bf1000000000003",
            "CORE3BF Ocr Only",
            "CORE 3B-F OCR-only identity refusal",
            p3,
            info,
            cloud_authorized=False,
        )
    )

    # 4 — native printed base, but the revision field itself was OCR-read.
    p4 = PROJECTS / "mixed"
    info, db, _ = _analysed(
        p4,
        {
            "rev-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "rev-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    _patch_identity(db, info["run_id"], "rev-b.pdf", _make_ocr_revision)
    db.close()
    entries.append(
        _project(
            "prj-3bf1000000000004",
            "CORE3BF Mixed Origin",
            "CORE 3B-F native base with OCR revision field",
            p4,
            info,
            cloud_authorized=False,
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
