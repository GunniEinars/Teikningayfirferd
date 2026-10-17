"""Read-only offline acceptance of the real V2 comparison path.

Copies a completed acceptance database to a disposable directory, runs the
production planner -> deterministic executor -> durable comparison persistence ->
review contract, and asserts the recorded TS.10 tagged-level equalities. The
original database is hashed before and after and must be byte-identical.

No provider is contacted. No historical run is resumed, migrated or rewritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from bim_engine.constants import (
    CSTATE_COMPARABLE_EQUAL,
    DCMP_EQUAL,
)
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.review_contract import build_review_contract
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.v2_comparison import (
    comparison_records_from_execution,
    persist_dimension_comparisons,
)

DEFAULT_DB = (
    r"C:\Users\goe\AppData\Local\Teikningayfirferd-DEV\engine"
    r"\prj-18df52389f284df4\bim_review.sqlite3"
)
DEFAULT_RUN = "run-20261017-125300-aaa2df24"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--run-id", default=DEFAULT_RUN)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    source = Path(args.db)
    if not source.is_file():
        print(f"acceptance database not found: {source}", file=sys.stderr)
        return 2
    before = _sha256(source)
    with tempfile.TemporaryDirectory(prefix="v2-real-acceptance-") as tmp:
        copy = Path(tmp) / "bim_review.sqlite3"
        shutil.copyfile(source, copy)
        db = Database(copy)
        collection = build_collection_model(db, args.run_id)
        graph = build_cross_drawing_graph(db, args.run_id)
        plan = plan_specialist_work(
            db, args.run_id, collection=collection, graph=graph
        )
        snapshot = build_evidence_snapshot(
            db, args.run_id, collection=collection, graph=graph
        )
        execution = run_from_plan(
            db, plan, collection=collection, graph=graph, snapshot=snapshot,
            max_workers=1,
        )
        records = comparison_records_from_execution(execution)
        ts_equal = [
            r for r in records
            if r.get("element_identifier") == "TS.10"
            and r.get("outcome") == DCMP_EQUAL
        ]
        persisted = persist_dimension_comparisons(db, args.run_id, execution)
        replay = persist_dimension_comparisons(db, args.run_id, execution)
        contract = build_review_contract(db, args.run_id)
        mat = db.conn.execute(
            "SELECT status, started_at, completed_at FROM visual_runs "
            "WHERE run_id = ? AND phase = 'v2_canonical_materialization' "
            "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
            (args.run_id,),
        ).fetchone()
        materialized_status = dict(mat) if mat is not None else {}
        db.close()

    after = _sha256(source)
    result = {
        "acceptance": "V2 real cross-drawing comparison (offline, read-only source)",
        "run_id": args.run_id,
        "source_db_sha256_before": before,
        "source_db_sha256_after": after,
        "source_db_unchanged": before == after,
        "plan": {
            "page_dimension_requirements": sum(
                1 for r in plan.requirements
                if r.skill_id == "dimension_consistency" and r.scope == "page"
            ),
            "relationship_dimension_requirements": sum(
                1 for r in plan.requirements
                if r.skill_id == "dimension_consistency" and r.scope == "relationship"
            ),
            "total_requirements": len(plan.requirements),
        },
        "execution": {
            "status": execution.status,
            "engineering_complete": bool(execution.engineering_complete()),
            "comparison_records": len(records),
            "ts10_equal_records": len(ts_equal),
            "ts10_pages": sorted({
                p for r in ts_equal
                for p in (r.get("source_page_uid"), r.get("target_page_uid")) if p
            }),
            "ts10_values": sorted({
                f"{r['source']['raw_value']} == {r['target']['raw_value']}"
                for r in ts_equal if r.get("source") and r.get("target")
            }),
        },
        "persistence": {
            "inserted": persisted["inserted"],
            "deduplicated": persisted["deduplicated"],
            "replay_inserted": replay["inserted"],
            "replay_deduplicated": replay["deduplicated"],
            "summary": persisted["summary"],
            "visual_run_id": persisted["visual_run_id"],
        },
        "review_contract": {
            "comparisons": contract["counts"]["comparisons"],
            "by_state": contract["comparisons"]["by_state"],
            "by_kind": contract["comparisons"]["by_kind"],
            "pair_coverage": contract["comparisons"].get("pair_coverage", {}),
            "observations": contract["counts"]["observations"],
            "v2_visual_run_id": contract["v2_visual_run_id"],
            "materialized_run": materialized_status,
        },
        "assertions": {
            "source_unchanged": before == after,
            "ts10_equal_persisted": bool(ts_equal),
            "all_ts10_equal_state": all(
                r.get("comparison_state") == CSTATE_COMPARABLE_EQUAL for r in ts_equal
            ),
            "replay_does_not_duplicate": replay["inserted"] == 0,
            "contract_sees_records": (
                contract["counts"]["comparisons"] == len(records)
            ),
            "materialization_run_completed": bool(
                materialized_status.get("completed_at")
            ),
        },
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(result["assertions"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
