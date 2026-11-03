"""Build the CORE-RESULTS-9 isolated synthetic acceptance fixture.

The fixture is **not** hand-seeded database content. It writes real synthetic
PDFs and drives them through the production extraction -> indexing -> detection
path, exactly as the CORE-Q8 qualification does:

* project ``A`` contains two finding-bearing drawings pairs;
* project ``B`` contains one additional finding-bearing pair used to prove that
  switching projects never displays another run's evidence;
* the first project-A finding receives one validated human review decision
  (``accepted``) so the Results/review status path is exercised with a real
  persisted decision and audit event.

Nothing here claims real engineering accuracy. The PDFs are synthetic drawings
with printed marks, dimension lines, extension lines, view headings, local
scales and a title block. They are isolated under a disposable temp root and are
never written into installed production data.

Usage (from the repository root):

    python snapshots/core_results_9/tools/build_fixture.py --force

The script prints a sanitized summary and writes ``fixture.json`` beside the
isolated ``app``/``engine`` roots for the native acceptance driver.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine import constants  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.review_mutation import apply_review  # noqa: E402
from tests._core_q5_fixture import (  # noqa: E402
    build_source_sheet,
    build_target_sheet,
)
from tests._pdf_fixture import run_pdf_run  # noqa: E402

PROJECT_A = "prj-coreresults9a01"
PROJECT_B = "prj-coreresults9b01"


def _pdf_set(prefix: str, *, source_number: str, target_number: str,
             mark: str, source_value: int, target_value: int) -> dict[str, Callable[[Path], Any]]:
    return {
        f"{prefix}-source.pdf": lambda p: build_source_sheet(
            p,
            number=source_number,
            target_number=target_number,
            value=source_value,
            mark=mark,
        ),
        f"{prefix}-target.pdf": lambda p: build_target_sheet(
            p,
            number=target_number,
            value=target_value,
            mark=mark,
        ),
    }


def _finding_summary(db: Any, contract: dict[str, Any]) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    for finding in contract.get("findings", []):
        evidence = finding.get("evidence") or {}
        source = evidence.get("source") or {}
        target = evidence.get("target") or {}
        source_location = source.get("location") or {}
        target_location = target.get("location") or {}
        summaries.append(
            {
                "finding_id": int(finding["finding_id"]),
                "kind": finding["kind"],
                "review_status": finding.get("review_status"),
                "review_revision": int(finding.get("review_revision") or 0),
                "review_note_present": bool(finding.get("review_note")),
                "reviewed_by_present": bool(finding.get("reviewed_by")),
                "machine_stale": bool(finding.get("machine_stale")),
                "source_identifier": source.get("drawing_identifier"),
                "target_identifier": target.get("drawing_identifier"),
                "source_page_uid": source.get("page_uid"),
                "target_page_uid": target.get("page_uid"),
                "source_page_index": source.get("page_index"),
                "target_page_index": target.get("page_index"),
                "source_pdf_available": bool((source.get("pdf") or {}).get("available")),
                "target_pdf_available": bool((target.get("pdf") or {}).get("available")),
                "source_rel_path": (source.get("pdf") or {}).get("rel_path"),
                "target_rel_path": (target.get("pdf") or {}).get("rel_path"),
                "source_location_status": source_location.get("status"),
                "target_location_status": target_location.get("status"),
                "source_point": source_location.get("point"),
                "target_point": target_location.get("point"),
                "source_rect": source_location.get("rect"),
                "target_rect": target_location.get("rect"),
                "source_locations": len(evidence.get("source_locations") or []),
                "target_locations": len(evidence.get("target_locations") or []),
                "target_references": len(evidence.get("target_references") or []),
                "title_is": finding.get("title_is"),
                "summary_is": finding.get("summary_is"),
                # Internal comparison values are used only to select which
                # finding receives the review decision. They are not written
                # into the sanitized snapshot evidence.
                "_values": _comparison_values(db, contract, finding),
            }
        )
    return summaries


def _comparison_values(db: Any, contract: dict[str, Any], finding: dict[str, Any]) -> list[float]:
    import json as _json

    row = db.conn.execute(
        "SELECT comparison_json FROM visual_findings WHERE visual_finding_id = ?",
        (int(finding["finding_id"]),),
    ).fetchone()
    raw = row[0] if row else None
    try:
        payload = _json.loads(raw or "{}")
    except (TypeError, ValueError):
        return []
    comparison = payload.get("comparison") or {}
    values: list[float] = []
    for side in ("source", "target"):
        anchor = comparison.get(side) or {}
        normalized = anchor.get("normalized_value") or {}
        value = normalized.get("value")
        if isinstance(value, (int, float)):
            values.append(float(value))
    return values


def _build_project(
    *,
    root: Path,
    project_id: str,
    name: str,
    description: str,
    pairs: list[dict[str, Callable[[Path], Any]]],
    review_values: set[float] | None,
    review_note: str | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    work = root / "engine" / project_id
    work.mkdir(parents=True, exist_ok=True)
    pdfs: dict[str, Callable[[Path], Any]] = {}
    for pair in pairs:
        for rel, builder in pair.items():
            # Letter-only file names: a numeric file-name prefix is parsed by
            # the production identity resolver and can conflict with the printed
            # title-block identifier. These names are fixture plumbing only.
            pdfs[rel] = builder

    db, cfg, run_id, _mapping = run_pdf_run(work, pdfs, edges=())
    cfg.native_dimension_comparison_enabled = True
    try:
        DetectionController(db, cfg).detect(run_id)
        contract = build_review_contract(db, run_id)
        findings = _finding_summary(db, contract)
        if not findings:
            raise RuntimeError(f"{project_id}: production detection produced no finding")

        reviewed_id = None
        if review_values:
            for item in findings:
                if review_values.issubset(set(item["_values"])):
                    reviewed_id = item["finding_id"]
                    break
            if reviewed_id is None:
                raise RuntimeError(
                    f"{project_id}: no finding matched the review-value pair"
                )
            apply_review(
                db,
                run_id=run_id,
                finding_kind=constants.REVIEW_KIND_VISUAL,
                finding_id=reviewed_id,
                new_status=constants.REVIEW_ACCEPTED,
                note=review_note,
                reviewed_by="CORE-RESULTS-9 synthetic fixture",
            )
            contract = build_review_contract(db, run_id)
            findings = _finding_summary(db, contract)

        # Rebuild the contract and prove the presentation prerequisites before
        # the GUI is ever opened.
        for item in findings:
            assert item["source_pdf_available"], f"{project_id}: source PDF unavailable"
            assert item["target_pdf_available"], f"{project_id}: target PDF unavailable"
            assert item["source_rel_path"] and item["target_rel_path"]
            assert item["source_location_status"] in {"approximate", "exact"}
            assert item["target_location_status"] in {"approximate", "exact"}
            assert item["source_point"] or item["source_rect"]
            assert item["target_point"] or item["target_rect"]
            assert not item["machine_stale"], f"{project_id}: finding unexpectedly stale"

        by_id = {item["finding_id"]: item for item in findings}
        if reviewed_id is not None:
            reviewed = by_id[reviewed_id]
            assert reviewed["review_status"] == constants.REVIEW_ACCEPTED
            assert reviewed["review_revision"] == 1
            assert reviewed["review_note_present"]
            assert reviewed["reviewed_by_present"]

        for item in findings:
            item.pop("_values", None)
            item.pop("title_is", None)
            item.pop("summary_is", None)

        source_dir = work / "src"
        data_dir = work / "data"
        project = {
            "id": project_id,
            "name": name,
            "description": description,
            "folder": str(source_dir),
            "engine_data_dir": str(data_dir),
            "run_id": run_id,
            "kind": "imported",
            "registered_at": "2026-11-02T20:00:00Z",
            "updated_at": "2026-11-02T20:00:00Z",
            "pdf_count": len(pdfs),
            "pdf_total_bytes": sum(p.stat().st_size for p in source_dir.glob("*.pdf")),
            "source_folder_hash": None,
            "notes": "CORE-RESULTS-9 isolated synthetic acceptance fixture",
            "relink_root": None,
            "project_number": "CORE-RESULTS-9",
            "discipline": "QA",
            "work_package": "",
            "client": "Synthetic",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": False,
            "cloud_authorized_run": None,
            "cloud_authorized_fingerprint": None,
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        }
        metadata = {
            "project_id": project_id,
            "run_id": run_id,
            "reviewed_finding_id": reviewed_id,
            "finding_count": len(findings),
            "findings": findings,
        }
        return project, metadata
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(tempfile.gettempdir()) / "kilo" / "core_results_9" / "gui"),
        help="Disposable isolated root (must contain core_results_9).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Recreate the isolated root when it already exists.",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if "core_results_9" not in str(root).lower():
        raise SystemExit("refusing to clean a root outside the CORE-RESULTS-9 temp fixture")
    if root.exists() and not args.force:
        raise SystemExit(f"fixture root already exists: {root} (use --force)")
    if root.exists():
        shutil.rmtree(root)
    (root / "app").mkdir(parents=True)
    (root / "engine").mkdir(parents=True)
    (root / "webview2").mkdir(parents=True)

    project_a, meta_a = _build_project(
        root=root,
        project_id=PROJECT_A,
        name="CORE-RESULTS-9 A",
        description="Two synthetic findings with two-sided native evidence",
        pairs=[
            _pdf_set(
                "alpha",
                source_number="C50.900",
                target_number="C50.901",
                mark="U1",
                source_value=2000,
                target_value=2100,
            ),
            _pdf_set(
                "beta",
                source_number="C50.902",
                target_number="C50.903",
                mark="U7",
                source_value=3000,
                target_value=3120,
            ),
        ],
        review_values={2000.0, 2100.0},
        review_note="Synthetic CORE-RESULTS-9 acceptance review decision.",
    )
    project_b, meta_b = _build_project(
        root=root,
        project_id=PROJECT_B,
        name="CORE-RESULTS-9 B",
        description="Independent synthetic run for cross-project evidence isolation",
        pairs=[
            _pdf_set(
                "gamma",
                source_number="C50.920",
                target_number="C50.921",
                mark="U9",
                source_value=4000,
                target_value=4120,
            )
        ],
        review_values=None,
        review_note=None,
    )

    registry = {"version": 1, "projects": [project_a, project_b]}
    (root / "app" / "projects.json").write_text(
        json.dumps(registry, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    fixture = {
        "environment": "isolated synthetic production-pipeline fixture",
        "root": str(root),
        "projects": {"A": meta_a, "B": meta_b},
    }
    (root / "fixture.json").write_text(
        json.dumps(fixture, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    summary = {
        "root": str(root),
        "project_count": 2,
        "projects": {
            "A": {
                "findings": meta_a["finding_count"],
                "reviewed_finding_id": meta_a["reviewed_finding_id"],
                "all_have_two_sided_points": all(
                    (f["source_point"] or f["source_rect"])
                    and (f["target_point"] or f["target_rect"])
                    and f["source_pdf_available"]
                    and f["target_pdf_available"]
                    for f in meta_a["findings"]
                ),
            },
            "B": {
                "findings": meta_b["finding_count"],
                "all_have_two_sided_points": all(
                    (f["source_point"] or f["source_rect"])
                    and (f["target_point"] or f["target_rect"])
                    and f["source_pdf_available"]
                    and f["target_pdf_available"]
                    for f in meta_b["findings"]
                ),
            },
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

