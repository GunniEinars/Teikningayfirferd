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
from collections import Counter
from pathlib import Path

from bim_engine.constants import (
    CSTATE_COMPARABLE_EQUAL,
    DCMP_EQUAL,
    DIM_BASIS_NATIVE_SPECIFICATION,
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
from bim_engine.v2_durable import V2DurableRun, ensure_v2_durable_schema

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


def _inside_protected_root(path: Path) -> bool:
    """True when a write destination lies in an installed/portable data root."""
    import os

    candidates: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    profile = os.environ.get("USERPROFILE")
    if local:
        candidates.append(Path(local) / "Teikningayfirferd")
        candidates.append(Path(local) / "Teikningayfirferd-DEV")
    if profile:
        candidates.append(Path(profile) / ".teikningayfirferd")
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path.absolute()
    for root in candidates:
        try:
            resolved.relative_to(root.resolve())
            return True
        except (OSError, ValueError):
            continue
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--run-id", default=DEFAULT_RUN)
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--copy-to", default=None,
        help=(
            "write the disposable work copy to this sqlite path (for GUI acceptance) "
            "instead of discarding it; the source is still only read"
        ),
    )
    parser.add_argument(
        "--force", action="store_true",
        help="allow --copy-to to replace an existing non-protected disposable sqlite file",
    )
    args = parser.parse_args(argv)

    source = Path(args.db)
    if not source.is_file():
        print(f"acceptance database not found: {source}", file=sys.stderr)
        return 2
    work_copy = Path(args.copy_to) if args.copy_to else None
    if work_copy is not None:
        try:
            if work_copy.resolve() == source.resolve():
                print("--copy-to must not be the protected source database", file=sys.stderr)
                return 2
        except OSError:
            pass
        if _inside_protected_root(work_copy):
            print(
                f"REFUSED: --copy-to {work_copy} is inside an installed/portable "
                "application data root; acceptance copies must live in disposable storage",
                file=sys.stderr,
            )
            return 2
        if work_copy.exists() and not args.force:
            print(
                f"REFUSED: --copy-to {work_copy} already exists; use --force only for "
                "a disposable acceptance copy",
                file=sys.stderr,
            )
            return 2
    before = _sha256(source)
    temp_ctx = tempfile.TemporaryDirectory(prefix="v2-real-acceptance-")
    try:
        copy = Path(temp_ctx.name) / "bim_review.sqlite3"
        if work_copy is not None:
            work_copy.parent.mkdir(parents=True, exist_ok=True)
            copy = work_copy
            if copy.exists():
                copy.unlink()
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
        # Native evidence and the concrete-cover family are asserted separately
        # from the pre-existing tagged-level equality path. The cover family is
        # read only from native text; no provider is contacted.
        native_dimensions = [
            dimension
            for drawing in collection.drawings
            for dimension in drawing.dimensions
        ]
        cover_observations = []
        cover_page_uids: set[str] = set()
        for drawing in collection.drawings:
            for dimension in drawing.dimensions:
                if dimension.property_name == "concrete_cover":
                    cover_observations.append(dimension)
                    cover_page_uids.add(drawing.page_uid)
        cover_labels = Counter(
            dimension.element_identifier for dimension in cover_observations
        )
        # The real sheets print the cover declarations under the native
        # ``Steypuhulur:`` heading. The extractor admits the exact element-class
        # labels themselves; this acceptance check proves that every admitted
        # page in this source set really carries that cover heading.
        heading_page_uids = {
            drawing.page_uid
            for drawing in collection.drawings
            if any(
                " ".join((span.text or "").casefold().split()).rstrip(":")
                == "steypuhulur"
                for span in drawing.native_text
            )
        }
        fabricated_grid = [
            dimension for dimension in native_dimensions
            if (dimension.element_identifier or "").startswith("GRID")
        ]
        cover_records = [
            record for record in records
            if record.get("property_name") == "concrete_cover"
        ]
        cover_pairs = {
            frozenset((record.get("source_page_uid"), record.get("target_page_uid")))
            for record in cover_records
        }
        level_records = [
            record for record in records
            if record.get("property_name") == "level"
        ]
        persisted = persist_dimension_comparisons(db, args.run_id, execution)
        replay = persist_dimension_comparisons(db, args.run_id, execution)
        # The canonical question ledger is part of the durable acceptance record:
        # persist the complete set (not the bounded run-event preview).
        ensure_v2_durable_schema(db)
        durable = V2DurableRun(db, args.run_id)
        questions_persisted = durable.persist_questions(execution.questions)
        question_counts = durable.question_counts()
        contract = build_review_contract(db, args.run_id)
        pair_coverage = contract["comparisons"].get("pair_coverage", {})
        mat = db.conn.execute(
            "SELECT status, started_at, completed_at FROM visual_runs "
            "WHERE run_id = ? AND phase = 'v2_canonical_materialization' "
            "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
            (args.run_id,),
        ).fetchone()
        materialized_status = dict(mat) if mat is not None else {}
        db.close()
    finally:
        after = _sha256(source)
        if work_copy is None:
            temp_ctx.cleanup()
        else:
            temp_ctx.cleanup()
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
        "native_evidence": {
            "native_dimension_observations": len(native_dimensions),
            "concrete_cover_observations": len(cover_observations),
            "concrete_cover_labels": dict(sorted(cover_labels.items())),
            "concrete_cover_pages": len(cover_page_uids),
            "concrete_cover_pages_with_steypuhulur_heading": len(
                cover_page_uids & heading_page_uids
            ),
            "fabricated_grid_observations": len(fabricated_grid),
        },
        "concrete_cover_family": {
            "records": len(cover_records),
            "pairs": len(cover_pairs),
            "level_records_preserved": len(level_records),
            "all_equal": all(
                record.get("outcome") == DCMP_EQUAL for record in cover_records
            ),
            "all_native": all(
                (record.get("source") or {}).get("basis")
                == DIM_BASIS_NATIVE_SPECIFICATION
                and (record.get("target") or {}).get("basis")
                == DIM_BASIS_NATIVE_SPECIFICATION
                for record in cover_records
            ),
        },
        "pair_coverage": pair_coverage,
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
        "questions": {
            "persisted": questions_persisted,
            "counts": question_counts,
            "contract_total": contract["questions"]["total"],
        },
        "disposable_copy": str(copy) if work_copy is not None else None,
        "assertions": {
            "source_unchanged": before == after,
            "ts10_equal_persisted": bool(ts_equal),
            "all_ts10_equal_state": all(
                r.get("comparison_state") == CSTATE_COMPARABLE_EQUAL for r in ts_equal
            ),
            "cover_family_present": bool(cover_records),
            "cover_pages_carry_cover_heading": (
                bool(cover_page_uids) and cover_page_uids <= heading_page_uids
            ),
            "cover_family_all_equal": all(
                record.get("outcome") == DCMP_EQUAL for record in cover_records
            ),
            "cover_family_native_only": all(
                (record.get("source") or {}).get("basis")
                == DIM_BASIS_NATIVE_SPECIFICATION
                and (record.get("target") or {}).get("basis")
                == DIM_BASIS_NATIVE_SPECIFICATION
                for record in cover_records
            ),
            "level_family_preserved": bool(level_records),
            "no_fabricated_grid_observations": not fabricated_grid,
            "pair_coverage_consistent": (
                bool(pair_coverage)
                and pair_coverage.get("planned_pairs")
                == pair_coverage.get("pairs_compared")
                and pair_coverage.get("pairs_refused") == 0
                and pair_coverage.get("pairs_unexamined") == 0
                and pair_coverage.get("candidate_pairs_total", 0)
                == (
                    pair_coverage.get("planned_pairs", 0)
                    + pair_coverage.get("pairs_not_eligible", 0)
                    + pair_coverage.get("pairs_refused", 0)
                    + pair_coverage.get("pairs_unexamined", 0)
                )
            ),
            "replay_does_not_duplicate": replay["inserted"] == 0,
            "contract_sees_records": (
                contract["counts"]["comparisons"] == len(records)
            ),
            "contract_sees_questions": (
                contract["questions"]["total"] == len(execution.questions)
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
