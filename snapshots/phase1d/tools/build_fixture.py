"""Build the PHASE-1D isolated synthetic acceptance fixture.

Bounded copy of ``snapshots/phase1v/tools/build_fixture.py`` (the original is
not edited). It keeps the same production extract -> index -> detect path and
adds one project C whose single synthetic sheet contains a printed body-text
reference (`P0 000`) to a drawing that is not in the collection. That gives the
Results missing-drawings card real production evidence so the three Phase 1D
re-analysis strings can be read in the running application.

Nothing here claims engineering accuracy. All data stays under a disposable
temp root and is never written into installed production data.

Usage (from the repository root):

    python snapshots/phase1d/tools/build_fixture.py --force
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

import fitz  # noqa: E402

from bim_engine import constants  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.native_dimension_comparison import (  # noqa: E402
    NATIVE_DIMENSION_COMPARISON_PHASE,
)
from bim_engine.reconcile import reconcile  # noqa: E402
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.review_mutation import apply_review  # noqa: E402
from tests._core_q5_fixture import (  # noqa: E402
    build_source_sheet,
    build_target_sheet,
)
from tests._pdf_fixture import drawing_pdf, run_pdf_run  # noqa: E402

PROJECT_A = "prj-phase1va01"
PROJECT_B = "prj-phase1vb01"
PROJECT_C = "prj-phase1dc01"

STALE_RUN_ID = "vrun-phase1v-synthetic-stale"
STALE_REASON = "synthetic_phase1v_superseded_native_comparison"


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
                # finding receives a review decision. They are not written into
                # any sanitized snapshot evidence.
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


def _insert_synthetic_stale_finding(db: Any, run_id: str) -> int:
    """Copy one real visual finding under an older native comparison run.

    The contract marks a finding stale when its container run is not the latest
    native comparison run, so an older synthetic container makes exactly this
    copied, undecided row stale while every real finding stays current.
    """
    source = db.conn.execute(
        "SELECT * FROM visual_runs WHERE run_id = ? AND phase = ? "
        "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
        (run_id, NATIVE_DIMENSION_COMPARISON_PHASE),
    ).fetchone()
    if source is None:
        raise RuntimeError("no native comparison visual run to base the stale row on")
    source_finding = db.conn.execute(
        "SELECT * FROM visual_findings WHERE visual_run_id = ? "
        "ORDER BY visual_finding_id LIMIT 1",
        (str(source["visual_run_id"]),),
    ).fetchone()
    if source_finding is None:
        raise RuntimeError("no visual finding to copy for the stale row")

    db.conn.execute(
        "INSERT INTO visual_runs ("
        "visual_run_id, run_id, phase, status, provider, model, model_version, "
        "prompt_version, response_schema_version, visual_rule_version, "
        "visual_config_json, manifest_fingerprint, index_digest, detection_id, "
        "engine_version, schema_version, authorized, is_live, budget_json, "
        "started_at, completed_at, notes"
        ") SELECT ?, run_id, phase, status, provider, model, model_version, "
        "prompt_version, response_schema_version, visual_rule_version, "
        "visual_config_json, manifest_fingerprint, index_digest, detection_id, "
        "engine_version, schema_version, authorized, is_live, budget_json, "
        "?, ?, ? FROM visual_runs WHERE visual_run_id = ?",
        (
            STALE_RUN_ID,
            "2000-01-01T00:00:00Z",
            "2000-01-01T00:00:01Z",
            STALE_REASON,
            str(source["visual_run_id"]),
        ),
    )
    db.conn.execute(
        "INSERT INTO visual_findings ("
        "visual_run_id, run_id, fingerprint, category, confidence, severity, "
        "title_is, summary_is, detail_is, reviewer_action_is, uncertainty_is, "
        "source_identifier, source_page_uid, target_identifiers_json, "
        "target_page_uids_json, comparison_json, observation_id, provider, model, "
        "prompt_version, response_schema_version, review_status, review_note, "
        "reviewed_by, reviewed_at, duplicate_of_finding_id, duplicate_group_key, "
        "created_at, updated_at"
        ") SELECT ?, run_id, ?, category, confidence, severity, title_is, "
        "summary_is, detail_is, reviewer_action_is, uncertainty_is, "
        "source_identifier, source_page_uid, target_identifiers_json, "
        "target_page_uids_json, comparison_json, observation_id, provider, model, "
        "prompt_version, response_schema_version, ?, NULL, NULL, NULL, NULL, NULL, "
        "?, ? FROM visual_findings WHERE visual_finding_id = ?",
        (
            STALE_RUN_ID,
            f"phase1v-stale-{int(source_finding['visual_finding_id'])}",
            constants.REVIEW_UNREVIEWED,
            "2000-01-01T00:00:00Z",
            "2000-01-01T00:00:00Z",
            int(source_finding["visual_finding_id"]),
        ),
    )
    db.conn.commit()
    row = db.conn.execute(
        "SELECT visual_finding_id FROM visual_findings WHERE visual_run_id = ? "
        "ORDER BY visual_finding_id DESC LIMIT 1",
        (STALE_RUN_ID,),
    ).fetchone()
    return int(row["visual_finding_id"])


def _build_project(
    *,
    root: Path,
    project_id: str,
    name: str,
    description: str,
    pairs: list[dict[str, Callable[[Path], Any]]],
    reviews: list[dict[str, Any]] | None = None,
    add_stale: bool = False,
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

        applied: list[int] = []
        for directive in reviews or []:
            values = set(directive["values"])
            reviewed_id = None
            for item in findings:
                if values.issubset(set(item["_values"])):
                    reviewed_id = item["finding_id"]
                    break
            if reviewed_id is None:
                raise RuntimeError(
                    f"{project_id}: no finding matched the review-value pair {sorted(values)}"
                )
            apply_review(
                db,
                run_id=run_id,
                finding_kind=constants.REVIEW_KIND_VISUAL,
                finding_id=reviewed_id,
                new_status=directive["status"],
                note=directive.get("note"),
                reviewed_by="PHASE-1D synthetic fixture",
            )
            applied.append(reviewed_id)

        stale_id = _insert_synthetic_stale_finding(db, run_id) if add_stale else None

        # Rebuild the contract and prove the presentation prerequisites before
        # the GUI is ever opened.
        contract = build_review_contract(db, run_id)
        findings = _finding_summary(db, contract)
        for item in findings:
            assert item["source_pdf_available"], f"{project_id}: source PDF unavailable"
            assert item["target_pdf_available"], f"{project_id}: target PDF unavailable"
            assert item["source_rel_path"] and item["target_rel_path"]
            assert item["source_location_status"] in {"approximate", "exact"}
            assert item["target_location_status"] in {"approximate", "exact"}
            assert item["source_point"] or item["source_rect"]
            assert item["target_point"] or item["target_rect"]

        if add_stale:
            stale = next(item for item in findings if item["finding_id"] == stale_id)
            assert stale["machine_stale"] is True, "synthetic stale row is not marked stale"
            assert stale["review_status"] == constants.REVIEW_UNREVIEWED
            current = [item for item in findings if not item["machine_stale"]]
            assert all(not item["machine_stale"] for item in current)
            assert len(current) == len(pairs), "current finding count != pair count"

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
            "registered_at": "2026-11-12T12:00:00Z",
            "updated_at": "2026-11-12T12:00:00Z",
            "pdf_count": len(pdfs),
            "pdf_total_bytes": sum(p.stat().st_size for p in source_dir.glob("*.pdf")),
            "source_folder_hash": None,
            "notes": "PHASE-1D isolated synthetic acceptance fixture",
            "relink_root": None,
            "project_number": "PHASE-1D",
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
            "reviewed_finding_ids": applied,
            "stale_finding_id": stale_id,
            "finding_count": len(findings),
            "current_finding_count": len([i for i in findings if not i["machine_stale"]]),
            "current_undecided_count": len(
                [
                    i
                    for i in findings
                    if not i["machine_stale"]
                    and i["review_status"] == constants.REVIEW_UNREVIEWED
                ]
            ),
            "findings": findings,
        }
        return project, metadata
    finally:
        db.close()


def _body_pdf(path: Path, number: str, lines: tuple[str, ...]) -> Path:
    """A normal synthetic sheet plus native body text outside the title block."""
    drawing_pdf(path, number=number)
    doc = fitz.open(path)
    page = doc[0]
    for index, line in enumerate(lines):
        page.insert_text((60.0, 230.0 + index * 16.0), line, fontsize=9.0)
    temporary = path.with_suffix(".body.pdf")
    doc.save(str(temporary))
    doc.close()
    temporary.replace(path)
    return path


def _build_missing_project(
    *, root: Path, project_id: str, name: str, description: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """One sheet with a real printed reference to an absent drawing (R-D1)."""
    work = root / "engine" / project_id
    work.mkdir(parents=True, exist_ok=True)
    pdfs = {
        "notes.pdf": lambda path: _body_pdf(
            path,
            "P1 -11",
            ("Almennar skyringar sja teikningu P0 000.",),
        )
    }
    db, cfg, run_id, _mapping = run_pdf_run(work, pdfs)
    try:
        reconcile(db, IndexStore(db), run_id)
        DetectionController(db, cfg).detect(run_id)
        contract = build_review_contract(db, run_id)
        missing = [
            finding
            for finding in contract.get("findings", [])
            if finding.get("issue_class") == "document_completeness"
            and not finding.get("machine_stale")
        ]
        if not missing:
            raise RuntimeError(
                f"{project_id}: production detection produced no document-completeness finding"
            )
        targets = {
            reference.get("reference_identifier")
            for finding in missing
            for reference in (finding.get("evidence") or {}).get("target_references", [])
        }
        if "P0000" not in targets:
            raise RuntimeError(f"{project_id}: expected missing target P0000, got {targets}")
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
            "registered_at": "2026-11-12T12:00:00Z",
            "updated_at": "2026-11-12T12:00:00Z",
            "pdf_count": len(pdfs),
            "pdf_total_bytes": sum(p.stat().st_size for p in source_dir.glob("*.pdf")),
            "source_folder_hash": None,
            "notes": "PHASE-1D isolated synthetic acceptance fixture",
            "relink_root": None,
            "project_number": "PHASE-1D",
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
            "missing_finding_ids": [f["finding_id"] for f in missing],
            "missing_targets": sorted(targets),
        }
        return project, metadata
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(tempfile.gettempdir()) / "kilo" / "phase1d" / "gui"),
        help="Disposable isolated root (must contain phase1d).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Recreate the isolated root when it already exists.",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if "phase1d" not in str(root).lower():
        raise SystemExit("refusing to clean a root outside the PHASE-1D temp fixture")
    if root.exists() and not args.force:
        raise SystemExit(f"fixture root already exists: {root} (use --force)")
    if root.exists():
        shutil.rmtree(root)
    (root / "app").mkdir(parents=True)
    (root / "engine").mkdir(parents=True)
    (root / "webview2").mkdir(parents=True)

    review_note = "PHASE-1D synthetic acceptance review decision."
    project_a, meta_a = _build_project(
        root=root,
        project_id=PROJECT_A,
        name="PHASE-1D A",
        description="Five current synthetic findings plus one stale undecided row",
        pairs=[
            _pdf_set(
                "alpha", source_number="C50.900", target_number="C50.901",
                mark="U1", source_value=2000, target_value=2100,
            ),
            _pdf_set(
                "beta", source_number="C50.902", target_number="C50.903",
                mark="U2", source_value=3000, target_value=3110,
            ),
            _pdf_set(
                "gamma", source_number="C50.904", target_number="C50.905",
                mark="U3", source_value=4000, target_value=4130,
            ),
            _pdf_set(
                "delta", source_number="C50.906", target_number="C50.907",
                mark="U4", source_value=5000, target_value=5120,
            ),
            _pdf_set(
                "epsilon", source_number="C50.908", target_number="C50.909",
                mark="U5", source_value=6000, target_value=6140,
            ),
        ],
        reviews=[
            {"values": {2000.0, 2100.0}, "status": constants.REVIEW_ACCEPTED, "note": review_note},
            {"values": {3000.0, 3110.0}, "status": constants.REVIEW_REJECTED, "note": review_note},
        ],
        add_stale=True,
    )
    project_b, meta_b = _build_project(
        root=root,
        project_id=PROJECT_B,
        name="PHASE-1D B",
        description="Two synthetic findings, both decided (default active view)",
        pairs=[
            _pdf_set(
                "zeta", source_number="C50.920", target_number="C50.921",
                mark="U6", source_value=7000, target_value=7110,
            ),
            _pdf_set(
                "eta", source_number="C50.922", target_number="C50.923",
                mark="U7", source_value=8000, target_value=8120,
            ),
        ],
        reviews=[
            {"values": {7000.0, 7110.0}, "status": constants.REVIEW_ACCEPTED, "note": review_note},
            {"values": {8000.0, 8120.0}, "status": constants.REVIEW_REJECTED, "note": review_note},
        ],
        add_stale=False,
    )

    project_c, meta_c = _build_missing_project(
        root=root,
        project_id=PROJECT_C,
        name="PHASE-1D C",
        description="One sheet referencing an absent drawing (missing-drawings card)",
    )

    registry = {"version": 1, "projects": [project_a, project_b, project_c]}
    (root / "app" / "projects.json").write_text(
        json.dumps(registry, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    fixture = {
        "environment": "isolated synthetic production-pipeline fixture",
        "root": str(root),
        "projects": {"A": meta_a, "B": meta_b, "C": meta_c},
    }
    (root / "fixture.json").write_text(
        json.dumps(fixture, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    summary = {
        "root": str(root),
        "project_count": 3,
        "projects": {
            "A": {
                "current_findings": meta_a["current_finding_count"],
                "current_undecided": meta_a["current_undecided_count"],
                "stale_finding_id": meta_a["stale_finding_id"],
                "reviewed_finding_ids": meta_a["reviewed_finding_ids"],
                "statuses": [
                    f["review_status"] for f in meta_a["findings"] if not f["machine_stale"]
                ],
            },
            "B": {
                "current_findings": meta_b["current_finding_count"],
                "current_undecided": meta_b["current_undecided_count"],
                "statuses": [
                    f["review_status"] for f in meta_b["findings"] if not f["machine_stale"]
                ],
            },
            "C": {
                "missing_finding_ids": meta_c["missing_finding_ids"],
                "missing_targets": meta_c["missing_targets"],
            },
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
