"""V2 Phase 7 — real-process crash/restart helper for the durable DEV lifecycle.

Run in a **separate OS process** (never imported by the engine) so a hard crash
between durable writes is genuine, not simulated in-process:

    python tools/v2_phase7_crash.py <data_dir> <source_root> <run_id> <action>

Actions:
  ``partial``    plan the run, commit the first requirement, claim (but do not
                 commit) the second, then hard-exit — leaving committed work plus
                 one in-flight (``running``) row.
  ``cancel``     terminally cancel the run.
  ``try-commit`` attempt to commit the first requirement (must fail on a
                 cancelled run) and print the outcome.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.config import Config  # noqa: E402
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import (  # noqa: E402
    ORCHESTRATOR_VERSION,
    build_evidence_snapshot,
    dependency_waves,
)
from bim_engine.specialist_planning import plan_specialist_work  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    authorize_synthetic_data_dir,
    plan_dev_durable,
    require_dev,
)
from bim_engine.v2_evidence_materialization import (  # noqa: E402
    existing_materialized_visual_run_id,
)
from bim_engine.v2_durable import V2DurableRun  # noqa: E402


class _DReq:
    def __init__(self, requirement_id, skill_id, skill_version):
        self.requirement_id = requirement_id
        self.skill_id = skill_id
        self.skill_version = skill_version


def _plan_durable(durable, plan, snapshot):
    # Delegate to the runtime's single-sourced run-scoped, source-bound durable
    # identity so a restart can never misfire the fail-closed plan guard.
    return plan_dev_durable(durable, plan, snapshot)


def main(argv):
    data_dir, source_root, run_id, action = argv[1], argv[2], argv[3], argv[4]
    # Fail closed: this tool writes V2 rows, so it is bound by the same DEV gate
    # and synthetic-data allowlist as the runtime it simulates a crash for.
    require_dev()
    authorize_synthetic_data_dir(data_dir)
    cfg = Config(data_dir=Path(data_dir), source_root=Path(source_root))
    db = Database(cfg.db_path)
    db.init_schema()
    durable = V2DurableRun(db, run_id)

    if action == "cancel":
        durable.cancel()
        print("cancelled")
        return 0

    if action == "try-commit":
        keys = _keys(db, cfg, run_id)
        try:
            durable.commit(keys[0], {"probe": True})
        except Exception as exc:  # noqa: BLE001
            print(f"refused:{type(exc).__name__}")
            return 0
        print("committed")
        return 0

    if action != "partial":
        print(f"unknown action {action!r}")
        return 2

    # Pin the canonical model evidence exactly as the runtime does, so the helper's
    # plan and committed keys match the runtime's for the same run.
    collection = build_collection_model(
        db, run_id, visual_run_id=existing_materialized_visual_run_id(db, run_id)
    )
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    _plan_durable(durable, plan, snapshot)

    keys = [r.dedupe_key() for r in plan.requirements]
    if not keys:
        print("no requirements to crash on")
        return 3
    durable.claim(keys[0])
    durable.commit(keys[0], {"crash": "committed-before-crash"})
    if len(keys) > 1:
        durable.claim(keys[1])  # left ``running`` by the crash below
    # Hard crash: no cleanup, no connection close, no atexit handler.
    sys.stdout.flush()
    os._exit(0)


def _keys(db, cfg, run_id):
    collection = build_collection_model(
        db, run_id, visual_run_id=existing_materialized_visual_run_id(db, run_id)
    )
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    return [r.dedupe_key() for r in plan.requirements]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
