"""CORE-Q5 before/after scenario harness (production pipeline).

Runs each synthetic scene through the real engine (extraction → indexing →
reference resolution → view detection → native comparison) and writes an
aggregate JSON. The fixtures live in ``bim_review_engine/tests/_core_q5_fixture.py``.

Usage (from the repository root, with ``bim_review_engine`` importable)::

    python snapshots/core_q5/tools/run_scenarios.py --json out.json
    python snapshots/core_q5/tools/run_scenarios.py --json out.json --scene same_subject_different

The output deliberately omits the disposable data directory; only engineering
counts, persisted records and timings are kept.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.offline_review import build_full_review_config  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._core_q5_fixture import SCENES  # noqa: E402


def run_scene(scene_name: str, scene: dict) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"q5_{scene_name}_"))
    src = tmp / "src"
    src.mkdir()
    for rel, builder in scene["pdfs"].items():
        builder(src / rel)
    cfg = build_full_review_config(tmp / "data", source_root=src, ocr_enabled=False)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    started = time.perf_counter()
    outcome = ProcessingController(db, cfg).start_run(src)
    run_id = outcome.run_id
    IndexingController(db, cfg).index_run(run_id)
    indexed = time.perf_counter()
    detection = DetectionController(db, cfg).detect(run_id)
    detected = time.perf_counter()
    db.conn.row_factory = sqlite3.Row

    def rows(sql, params=()):
        return [dict(row) for row in db.conn.execute(sql, params)]

    def ident(page_uid):
        row = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id=? AND page_uid=?",
            (run_id, page_uid),
        ).fetchone()
        return row["full_identifier"] if row else page_uid[:8]

    references = rows(
        "SELECT page_uid, reference_type, normalized_identifier, resolution_status, "
        "resolved_target_page_uid FROM 'references' WHERE run_id=?",
        (run_id,),
    )
    edges = rows(
        "SELECT evidence_json FROM relationship_edges WHERE run_id=? "
        "AND edge_type='view_references_view'",
        (run_id,),
    )
    annotations = rows(
        "SELECT page_uid, printed_value, identity_scope, property_name, view_key, "
        "view_assignment, evidence_json FROM dimension_annotations WHERE run_id=?",
        (run_id,),
    )
    comparisons = rows(
        "SELECT source_page_uid, target_page_uid, outcome, comparison_state, "
        "deterministic_json FROM visual_comparisons WHERE run_id=?",
        (run_id,),
    )
    findings = rows(
        "SELECT category, source_identifier, comparison_json FROM visual_findings "
        "WHERE run_id=?",
        (run_id,),
    )
    report = dict(detection.native_dimension_comparison or {})
    payload = {
        "expected": scene["expected"],
        "scenario": scene_name,
        "pages": len(rows("SELECT 1 FROM run_pages WHERE run_id=?", (run_id,))),
        "references": [
            {
                "source": ident(row["page_uid"]),
                "target": (
                    ident(row["resolved_target_page_uid"])
                    if row["resolved_target_page_uid"]
                    else None
                ),
                "type": row["reference_type"],
                "identifier": row["normalized_identifier"],
                "status": row["resolution_status"],
            }
            for row in references
            if row["reference_type"] == "callout_target"
        ],
        "view_edges": [
            {
                "status": json.loads(row["evidence_json"] or "{}").get(
                    "relationship_status"
                ),
                "callout": json.loads(row["evidence_json"] or "{}").get(
                    "printed_marker_label"
                ),
                "source_view": (
                    json.loads(row["evidence_json"] or "{}").get("source_view")
                    or {}
                ).get("heading"),
                "target_view": (
                    (
                        json.loads(row["evidence_json"] or "{}").get(
                            "target_view_resolution"
                        )
                        or {}
                    ).get("target_view")
                    or {}
                ).get("heading"),
            }
            for row in edges
        ],
        "annotations": [
            {
                "page": ident(row["page_uid"]),
                "value": row["printed_value"],
                "scope": row["identity_scope"],
                "property": row["property_name"],
                "view_key": row["view_key"],
                "assignment": row["view_assignment"],
                "subject": (
                    json.loads(row["evidence_json"] or "{}").get(
                        "mark_association"
                    )
                    or {}
                ).get("subject_identifier"),
            }
            for row in annotations
        ],
        "comparisons": [
            {
                "source": ident(row["source_page_uid"]),
                "target": ident(row["target_page_uid"]),
                "outcome": row["outcome"],
                "state": row["comparison_state"],
                "scope": json.loads(row["deterministic_json"] or "{}").get("scope"),
                "pipeline": json.loads(row["deterministic_json"] or "{}").get(
                    "pipeline"
                ),
                "relationship": (
                    json.loads(row["deterministic_json"] or "{}").get("relationship")
                    or {}
                ).get("kind"),
                "values": (
                    (
                        json.loads(row["deterministic_json"] or "{}").get("source")
                        or {}
                    ).get("value"),
                    (
                        json.loads(row["deterministic_json"] or "{}").get("target")
                        or {}
                    ).get("value"),
                ),
            }
            for row in comparisons
        ],
        "findings": [
            {
                "category": row["category"],
                "source": row["source_identifier"],
                "scope": json.loads(row["comparison_json"] or "{}").get("scope"),
                "pipeline": json.loads(row["comparison_json"] or "{}").get("pipeline"),
            }
            for row in findings
        ],
        "report": {
            key: report.get(key)
            for key in (
                "status",
                "version",
                "pairs_considered",
                "pairs_admitted",
                "pairs_refused",
                "equal_comparisons",
                "different_comparisons",
                "incompatible_comparisons",
                "findings_inserted",
                "refusal_counts",
                "view_reference_status",
                "view_reference_subject_pairs_considered",
                "view_reference_subject_pairs_admitted",
                "view_reference_subject_pairs_refused",
                "view_reference_refusal_counts",
                "engineering_complete",
                "engineering_gap_reason",
            )
        },
        "timing_s": {
            "index": round(indexed - started, 3),
            "detect": round(detected - indexed, 3),
        },
    }
    db.close()
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", default=None)
    parser.add_argument("--scene", action="append", default=None)
    args = parser.parse_args()
    wanted = args.scene or list(SCENES)
    results = {}
    for name in wanted:
        results[name] = run_scene(name, SCENES[name])
        report = results[name]["report"]
        print(
            name,
            json.dumps(
                {
                    "pairs_admitted": report.get("pairs_admitted"),
                    "different": report.get("different_comparisons"),
                    "equal": report.get("equal_comparisons"),
                    "view_reference_refused": report.get(
                        "view_reference_subject_pairs_refused"
                    ),
                },
                ensure_ascii=False,
            ),
        )
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
