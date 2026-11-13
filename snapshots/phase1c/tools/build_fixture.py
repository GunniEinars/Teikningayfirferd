"""Build the PHASE-1C isolated synthetic acceptance fixture.

This is a bounded copy of ``snapshots/phase1v/tools/build_fixture.py`` (the
original is not edited). It keeps the same production extract -> index -> detect
path and adds presentation-only geometry so the evidence-focus behaviour can be
exercised natively:

* one finding keeps a native point anchor (no verified rectangle);
* one finding is given a readable stored rectangle (160 x 60 pt);
* one finding is given a tiny stored rectangle (10 x 8 pt);
* the synthetic stale finding is made sheet-only (no rect and no point);
* one target drawing is written with a 90-degree page rotation;
* one extra two-page PDF is registered for the different-page test.

Nothing here claims engineering accuracy. The rectangle overrides are
presentation geometry only: they do not create a comparison, finding or review
decision. All data stays under a disposable temp root.

Usage (from the repository root):

    python snapshots/phase1c/tools/build_fixture.py --force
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
from bim_engine.native_dimension_comparison import (  # noqa: E402
    NATIVE_DIMENSION_COMPARISON_PHASE,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.review_mutation import apply_review  # noqa: E402
from tests._core_q1_fixture import H, W  # noqa: E402
from tests._core_q5_fixture import (  # noqa: E402
    build_source_sheet,
    build_target_sheet,
)
from tests._pdf_fixture import run_pdf_run  # noqa: E402

PROJECT_A = "prj-phase1ca01"
STALE_RUN_ID = "vrun-phase1c-synthetic-stale"
STALE_REASON = "synthetic_phase1c_superseded_native_comparison"

#: Presentation-only stored rectangles keyed by the comparison value pair.
#: The source/target values remain the production-detected values.
RECT_OVERRIDES: dict[frozenset[float], dict[str, list[float]]] = {
    frozenset({4000.0, 4130.0}): {  # readable rectangle
        "source": [180.0, 520.0, 340.0, 580.0],
        "target": [180.0, 520.0, 340.0, 580.0],
    },
    frozenset({5000.0, 5120.0}): {  # tiny rectangle (< 40 pt both axes)
        "source": [251.0, 556.0, 261.0, 564.0],
        "target": [251.0, 556.0, 261.0, 564.0],
    },
}


def build_two_page_pdf(path: Path) -> Path:
    """A registered two-page PDF used only for different-page navigation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for index in range(2):
        page = doc.new_page(width=W, height=H)
        page.insert_text((60.0, 200.0), f"PHASE-1C multi page {index + 1}", fontsize=12.0)
    doc.save(path)
    doc.close()
    return path


def _pdf_set(
    prefix: str,
    *,
    source_number: str,
    target_number: str,
    mark: str,
    source_value: int,
    target_value: int,
    rotate_target: int = 0,
) -> dict[str, Callable[[Path], Any]]:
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
            rotate_view=rotate_target,
        ),
    }


def _comparison_values(db: Any, finding: dict[str, Any]) -> list[float]:
    row = db.conn.execute(
        "SELECT comparison_json FROM visual_findings WHERE visual_finding_id = ?",
        (int(finding["finding_id"]),),
    ).fetchone()
    raw = row[0] if row else None
    try:
        payload = json.loads(raw or "{}")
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
                "source_frame": source.get("frame"),
                "target_frame": target.get("frame"),
                "source_location_status": source_location.get("status"),
                "target_location_status": target_location.get("status"),
                "source_point": source_location.get("point"),
                "target_point": target_location.get("point"),
                "source_rect": source_location.get("rect"),
                "target_rect": target_location.get("rect"),
                "source_locations": len(evidence.get("source_locations") or []),
                "target_locations": len(evidence.get("target_locations") or []),
                "target_references": len(evidence.get("target_references") or []),
                "_values": _comparison_values(db, finding),
            }
        )
    return summaries


def _insert_synthetic_stale_finding(db: Any, run_id: str) -> int:
    """Copy one real visual finding under an older comparison run (stale)."""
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
            f"phase1c-stale-{int(source_finding['visual_finding_id'])}",
            constants.REVIEW_UNREVIEWED,
            "2000-01-01T00:00:00Z",
            "2000-01-01T00:00:00Z",
            int(source_finding["visual_finding_id"]),
        ),
    )
    row = db.conn.execute(
        "SELECT visual_finding_id FROM visual_findings WHERE visual_run_id = ? "
        "ORDER BY visual_finding_id DESC LIMIT 1",
        (STALE_RUN_ID,),
    ).fetchone()
    stale_id = int(row["visual_finding_id"])
    _make_sheet_only(db, stale_id)
    db.conn.commit()
    return stale_id


def _make_sheet_only(db: Any, finding_id: int) -> None:
    """Remove every coordinate from the stale row so it focuses its page only."""
    row = db.conn.execute(
        "SELECT comparison_json FROM visual_findings WHERE visual_finding_id = ?",
        (finding_id,),
    ).fetchone()
    try:
        payload = json.loads(row[0] or "{}") if row else {}
    except (TypeError, ValueError):
        payload = {}
    for side in ("source", "target"):
        anchor = payload.get(side)
        if isinstance(anchor, dict):
            anchor.pop("pdf_x", None)
            anchor.pop("pdf_y", None)
            anchor.pop("evidence_geometry", None)
    db.conn.execute(
        "UPDATE visual_findings SET observation_id = NULL, comparison_json = ? "
        "WHERE visual_finding_id = ?",
        (json.dumps(payload, ensure_ascii=False), finding_id),
    )


def _apply_rect_override(db: Any, finding_id: int, source_bbox: list[float], target_bbox: list[float]) -> None:
    """Presentation-only stored rectangle on an already-detected finding."""
    row = db.conn.execute(
        "SELECT comparison_json FROM visual_findings WHERE visual_finding_id = ?",
        (finding_id,),
    ).fetchone()
    payload = json.loads(row[0] or "{}") if row else {}
    for side, bbox in (("source", source_bbox), ("target", target_bbox)):
        anchor = payload.setdefault(side, {})
        anchor["approx"] = False
        anchor["approximate"] = False
        anchor["evidence_geometry"] = {
            "kind": "duplicate_submission_layout_dimension",
            "evidence_bbox": list(bbox),
        }
    db.conn.execute(
        "UPDATE visual_findings SET comparison_json = ? WHERE visual_finding_id = ?",
        (json.dumps(payload, ensure_ascii=False), finding_id),
    )


def _insert_synthetic_phase3_two_source(db: Any, run_id: str) -> int:
    """A presentation-only finding with two real source-page rectangles.

    It exists only so the source-pane location navigator has more than one
    entry; every coordinate is a real registered page and the evidence is
    marked as this synthetic fixture, never as an engineering result.
    """
    detection = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY started_at DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    if detection is None:
        raise RuntimeError("no detection run for the source-navigation fixture")
    pages = db.conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? AND rf.rel_path = ? ORDER BY rp.page_index",
        (run_id, "multi-source.pdf"),
    ).fetchall()
    if len(pages) < 2:
        raise RuntimeError("multi-source.pdf does not expose two pages")
    now = "2026-11-12T15:00:00Z"
    cur = db.conn.execute(
        "INSERT INTO findings ("
        "run_id, detection_id, first_seen_detection_id, last_seen_detection_id, "
        "finding_fingerprint, group_key, rule_id, rule_version, rule_set_version, "
        "category, confidence, severity, machine_status, review_status, title_is, "
        "summary_is, detail_is, source_identifier, target_identifiers_json, "
        "comparison_json, created_at, updated_at"
        ") VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            run_id,
            str(detection["detection_id"]),
            str(detection["detection_id"]),
            str(detection["detection_id"]),
            "phase1c-synthetic-source-navigation",
            "R-XP1C",
            "1.0.0",
            "3.14.0",
            "phase1c_presentation",
            "possible_inconsistency",
            "inquiry",
            "machine_detected",
            constants.REVIEW_UNREVIEWED,
            "PHASE-1C synthetic source locations",
            "Presentation-only two-location finding",
            "This row exists only to exercise the source-pane location navigator.",
            "MULTI",
            "[]",
            "{}",
            now,
            now,
        ),
    )
    finding_id = int(cur.lastrowid)
    for ordinal, page in enumerate(pages[:2]):
        db.conn.execute(
            "INSERT INTO finding_drawings ("
            "finding_id, relation, ordinal, page_uid, drawing_identifier, rel_path"
            ") VALUES (?, 'source', ?, ?, NULL, ?)",
            (finding_id, ordinal, str(page["page_uid"]), str(page["rel_path"])),
        )
        db.conn.execute(
            "INSERT INTO finding_evidence ("
            "finding_id, side, role, ordinal, page_uid, rel_path, block_no, line_no, "
            "span_no, anchor_key, reference_id, marker_id, target_identifier, "
            "anchor_text, x0, y0, x1, y1, note"
            ") VALUES (?, 'source', 'evidence', ?, ?, ?, NULL, NULL, NULL, NULL, "
            "NULL, NULL, NULL, ?, ?, ?, ?, ?, ?)",
            (
                finding_id,
                ordinal,
                str(page["page_uid"]),
                str(page["rel_path"]),
                f"PHASE-1C source location {ordinal + 1}",
                200.0 + ordinal * 100.0,
                500.0 - ordinal * 100.0,
                400.0 + ordinal * 100.0,
                560.0 - ordinal * 100.0,
                "PHASE-1C synthetic presentation evidence",
            ),
        )
    db.conn.commit()
    return finding_id


def _build_project(*, root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    work = root / "engine" / PROJECT_A
    work.mkdir(parents=True, exist_ok=True)
    pdfs: dict[str, Callable[[Path], Any]] = {
        "alpha-source.pdf": lambda p: build_source_sheet(
            p, number="C50.900", target_number="C50.901", value=2000, mark="U1"
        ),
        "alpha-target.pdf": lambda p: build_target_sheet(
            p, number="C50.901", value=2100, mark="U1"
        ),
        "beta-source.pdf": lambda p: build_source_sheet(
            p, number="C50.902", target_number="C50.903", value=3000, mark="U2"
        ),
        # 90-degree target page: rotation-aware production extraction.
        "beta-target.pdf": lambda p: build_target_sheet(
            p, number="C50.903", value=3110, mark="U2", rotate_view=90
        ),
        "gamma-source.pdf": lambda p: build_source_sheet(
            p, number="C50.904", target_number="C50.905", value=4000, mark="U3"
        ),
        "gamma-target.pdf": lambda p: build_target_sheet(
            p, number="C50.905", value=4130, mark="U3"
        ),
        "delta-source.pdf": lambda p: build_source_sheet(
            p, number="C50.906", target_number="C50.907", value=5000, mark="U4"
        ),
        "delta-target.pdf": lambda p: build_target_sheet(
            p, number="C50.907", value=5120, mark="U4"
        ),
        "epsilon-source.pdf": lambda p: build_source_sheet(
            p, number="C50.908", target_number="C50.909", value=6000, mark="U5"
        ),
        "epsilon-target.pdf": lambda p: build_target_sheet(
            p, number="C50.909", value=6140, mark="U5"
        ),
        "multi-source.pdf": build_two_page_pdf,
    }

    db, cfg, run_id, _mapping = run_pdf_run(work, pdfs, edges=())
    cfg.native_dimension_comparison_enabled = True
    try:
        DetectionController(db, cfg).detect(run_id)
        contract = build_review_contract(db, run_id)
        findings = _finding_summary(db, contract)
        if len([f for f in findings if not f["machine_stale"]]) < 3:
            raise RuntimeError("production detection produced too few current findings")

        reviews = [
            (frozenset({2000.0, 2100.0}), constants.REVIEW_ACCEPTED),
            (frozenset({3000.0, 3110.0}), constants.REVIEW_REJECTED),
        ]
        rect_ids: dict[tuple[float, ...], int] = {}
        for values, status in reviews:
            match = next(
                (f for f in findings if values.issubset(set(f["_values"]))),
                None,
            )
            if match is None:
                continue
            apply_review(
                db,
                run_id=run_id,
                finding_kind=constants.REVIEW_KIND_VISUAL,
                finding_id=match["finding_id"],
                new_status=status,
                note="PHASE-1C synthetic presentation fixture.",
                reviewed_by="PHASE-1C synthetic fixture",
            )

        for values, boxes in RECT_OVERRIDES.items():
            match = next(
                (
                    f
                    for f in findings
                    if values.issubset(set(f["_values"])) and not f["machine_stale"]
                ),
                None,
            )
            if match is None:
                raise RuntimeError(f"no current finding matched values {sorted(values)}")
            _apply_rect_override(
                db, match["finding_id"], boxes["source"], boxes["target"]
            )
            rect_ids[tuple(sorted(values))] = match["finding_id"]

        stale_id = _insert_synthetic_stale_finding(db, run_id)
        source_multi_id = _insert_synthetic_phase3_two_source(db, run_id)
        db.conn.commit()

        contract = build_review_contract(db, run_id)
        findings = _finding_summary(db, contract)
        source_multi = next(
            (f for f in findings if f["finding_id"] == source_multi_id), None
        )
        if source_multi is None or source_multi["source_locations"] != 2:
            raise RuntimeError("synthetic two-source-location finding was not preserved")
        stale = next((f for f in findings if f["finding_id"] == stale_id), None)
        if stale is None or not stale["machine_stale"]:
            raise RuntimeError("synthetic stale sheet-only row was not preserved as stale")

        source_dir = work / "src"
        data_dir = work / "data"
        project = {
            "id": PROJECT_A,
            "name": "PHASE-1C",
            "description": "Synthetic evidence-focus geometry fixture",
            "folder": str(source_dir),
            "engine_data_dir": str(data_dir),
            "run_id": run_id,
            "kind": "imported",
            "registered_at": "2026-11-12T12:00:00Z",
            "updated_at": "2026-11-12T12:00:00Z",
            "pdf_count": len(pdfs),
            "pdf_total_bytes": sum(p.stat().st_size for p in source_dir.glob("*.pdf")),
            "source_folder_hash": None,
            "notes": "PHASE-1C isolated synthetic acceptance fixture",
            "relink_root": None,
            "project_number": "PHASE-1C",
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
        point_finding = next(
            (
                f
                for f in findings
                if frozenset({6000.0, 6140.0}).issubset(set(f.get("_values") or []))
                and not f["machine_stale"]
            ),
            None,
        )
        rotated_page = db.conn.execute(
            "SELECT p.* FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "JOIN pages p ON p.page_uid = rp.page_uid "
            "WHERE rp.run_id = ? AND rf.rel_path = ? LIMIT 1",
            (run_id, "beta-target.pdf"),
        ).fetchone()
        geometry = {
            "normal_rect": {
                "values": [4000, 4130],
                "finding_id": rect_ids[(4000.0, 4130.0)],
            },
            "tiny_rect": {
                "values": [5000, 5120],
                "finding_id": rect_ids[(5000.0, 5120.0)],
            },
            "point_anchor": {
                "values": [6000, 6140],
                "finding_id": point_finding["finding_id"] if point_finding else None,
            },
            "rotated_target": {
                "target_rel_path": "beta-target.pdf",
                "target_frame": {
                    "cropbox": [
                        rotated_page["crop_x0"],
                        rotated_page["crop_y0"],
                        rotated_page["crop_x1"],
                        rotated_page["crop_y1"],
                    ]
                    if rotated_page
                    else None,
                    "page_rect": [
                        rotated_page["rect_x0"],
                        rotated_page["rect_y0"],
                        rotated_page["rect_x1"],
                        rotated_page["rect_y1"],
                    ]
                    if rotated_page
                    else None,
                    "rotation": int(rotated_page["rotation"] or 0) if rotated_page else None,
                    "coordinate_origin": "top-left",
                    "coordinate_unit": "pt",
                },
            },
            "sheet_only": {"finding_id": stale_id},
            "source_multi": {"finding_id": source_multi_id},
            "multi_page_rel_path": "multi-source.pdf",
        }
        metadata = {
            "project_id": PROJECT_A,
            "run_id": run_id,
            "stale_finding_id": stale_id,
            "finding_count": len(findings),
            "current_finding_count": len([f for f in findings if not f["machine_stale"]]),
            "findings": [
                {k: v for k, v in f.items() if k not in {"_values"}}
                for f in findings
            ],
            "geometry": geometry,
        }
        return project, metadata
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(tempfile.gettempdir()) / "kilo" / "phase1c" / "gui"),
        help="Disposable isolated root (must contain phase1c).",
    )
    parser.add_argument("--force", action="store_true", help="Recreate the isolated root.")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if "phase1c" not in str(root).lower():
        raise SystemExit("refusing to clean a root outside the PHASE-1C temp fixture")
    if root.exists() and not args.force:
        raise SystemExit(f"fixture root already exists: {root} (use --force)")
    if root.exists():
        shutil.rmtree(root)
    (root / "app").mkdir(parents=True)
    (root / "engine").mkdir(parents=True)
    (root / "webview2").mkdir(parents=True)

    project, metadata = _build_project(root=root)
    (root / "app" / "projects.json").write_text(
        json.dumps({"version": 1, "projects": [project]}, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    fixture = {
        "environment": "isolated synthetic production-pipeline fixture",
        "root": str(root),
        "projects": {"A": metadata},
    }
    (root / "fixture.json").write_text(
        json.dumps(fixture, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "root": str(root),
                "run_id": metadata["run_id"],
                "current_findings": metadata["current_finding_count"],
                "stale_finding_id": metadata["stale_finding_id"],
                "geometry": metadata["geometry"],
                "findings": [
                    {
                        "finding_id": f["finding_id"],
                        "kind": f["kind"],
                        "review_status": f["review_status"],
                        "machine_stale": f["machine_stale"],
                        "source_location_status": f["source_location_status"],
                        "target_location_status": f["target_location_status"],
                        "source_rect": f["source_rect"],
                        "target_rect": f["target_rect"],
                        "source_point": f["source_point"],
                        "target_point": f["target_point"],
                        "source_locations": f["source_locations"],
                        "target_locations": f["target_locations"],
                    }
                    for f in metadata["findings"]
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
