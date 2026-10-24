"""Stage 4C-1 — real-process crash helper for the V2 external-request boundary.

Run in a **separate OS process** (never imported by the engine) so the crash is
genuine, not simulated in-process:

    python tools/v2_stage4c1_crash.py <data_dir> <run_id> in-flight

``in-flight`` plans the run exactly as the runtime does, persists the durable
plan, derives the first external request intent, durably records that the request
is in flight (``begin_provider_attempt``), and then hard-exits before any
response can be committed. The test then reopens the same SQLite file and proves
that recovery marks exactly that request ``uncertain`` and that a resume never
re-sends it automatically.

Only disposable synthetic data is touched: the helper enforces the same DEV gate
and synthetic-root allowlist as the runtime it simulates a crash for.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.config import Config  # noqa: E402
from bim_engine.constants import PROVIDER_SCRIPTED  # noqa: E402
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import (  # noqa: E402
    build_evidence_snapshot,
    run_from_plan,
)
from bim_engine.specialist_planning import plan_specialist_work  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    authorize_synthetic_data_dir,
    plan_dev_durable,
    require_dev,
    source_snapshot_id,
)
from bim_engine.v2_durable import V2DurableRun  # noqa: E402
from bim_engine.v2_evidence_materialization import (  # noqa: E402
    existing_materialized_visual_run_id,
)
from bim_engine.v2_provider_boundary import plan_provider_dispatch  # noqa: E402
from bim_engine.vision import VisionConfig  # noqa: E402


def main(argv):
    data_dir, run_id, action = argv[1], argv[2], argv[3]
    require_dev()
    authorize_synthetic_data_dir(data_dir)
    cfg = Config(data_dir=Path(data_dir))
    db = Database(cfg.db_path)
    db.init_schema()

    if action == "inspect":
        # A fresh process reads only the persisted state; proves a paused/stopped
        # checkpoint survives an application restart.
        import json

        durable = V2DurableRun(db, run_id, ensure_schema=False)
        print(json.dumps({
            "run_id": run_id,
            "status": durable.checkpoint().status,
            "paused": durable.checkpoint().paused,
            "counts": durable.task_counts(),
            "progress": durable.progress(),
        }, sort_keys=True))
        return 0

    if action != "in-flight":
        print(f"unknown action {action!r}")
        return 2

    collection = build_collection_model(
        db, run_id, visual_run_id=existing_materialized_visual_run_id(db, run_id)
    )
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)

    durable = V2DurableRun(db, run_id)
    plan_dev_durable(durable, plan, snapshot)
    durable.begin_execution()

    # Mirror the runtime's deterministic execution and dispatch intent exactly.
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=1,
    )
    vision_config = VisionConfig(
        provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True,
    )
    intents = plan_provider_dispatch(
        execution, vision_config, source_digest=source_snapshot_id(snapshot),
    ).plans
    if not intents:
        print("no provider intent to crash on")
        return 3
    fingerprint = intents[0].request_fingerprint
    state = durable.begin_provider_attempt(fingerprint)
    if state != "started":
        print(f"unexpected attempt state {state!r}")
        return 4
    print(fingerprint)
    sys.stdout.flush()
    # Hard crash: no cleanup, no connection close, no atexit handler.
    os._exit(0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
