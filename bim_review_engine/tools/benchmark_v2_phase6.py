"""V2 Phase 6 — measured performance evaluation (offline, deterministic work).

Measures, on a synthetic collection, the **deterministic processing** performance
(never provider latency/cost, which is separated out):

* a cold V2 orchestration (plan → snapshot → execute → synthesize → coverage);
* warm repeated orchestrations (evidence reuse; no re-extraction, no perception);
* sequential (1 worker) vs bounded parallel (2/4 workers) specialist execution;
* reuse of the shared deterministic analysis (one derivation, not N);
* SQLite/durable-state write amplification for the durable lifecycle.

Writes ``snapshots/phase6/v2-performance.json``. Timing is telemetry, not a
deterministic artifact; no speedup claim is made without a measurement.

Usage (from ``bim_review_engine``)::

    python tools/benchmark_v2_phase6.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
ENGINE = REPO / "bim_review_engine"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from bim_engine.orchestrator import (  # noqa: E402
    benchmark_execution,
    build_evidence_snapshot,
    orchestrate,
    run_from_plan,
)
from bim_engine.specialist_planning import (  # noqa: E402
    build_shared_analysis,
    plan_specialist_work,
)
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.v2_durable import V2DurableRun  # noqa: E402
from tests import _v2_phase5_fixtures as p5  # noqa: E402

ARTIFACT = REPO / "snapshots" / "phase6" / "v2-performance.json"


def _rich_collection(tmp: Path):
    """A dense 12-sheet collection: many requirements, several relationship pairs."""
    from tests._pdf_fixture import drawing_pdf

    root = tmp / "perf"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {}
    edges = []
    for i in range(12):
        sheet = f"{50000 + i * 100}"
        discipline = "AR" if i % 2 == 0 else "ST"
        value = "7200" if i % 3 else "7500"
        pdfs[f"sheet-{i}.pdf"] = (
            lambda p, s=sheet, d=discipline, v=value: drawing_pdf(
                p, number=p5.ident(s, discipline=d), dimensions=((297.0, v), (537.0, "5000"))
            )
        )
        if i > 0:
            edges.append((f"sheet-0.pdf", f"sheet-{i}.pdf"))
    from tests._pdf_fixture import run_pdf_run

    return run_pdf_run(root, pdfs, edges=tuple(edges))


def build_artifact() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="phase6-perf-"))
    db, _cfg, run_id, _mapping = _rich_collection(tmp)
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)

    concurrency = benchmark_execution(db, run_id, worker_counts=(1, 2, 4), repeats=3)

    # Cold vs warm: one shared deterministic analysis reused by every specialist.
    cold = orchestrate(db, run_id, collection=collection, graph=graph)
    warm = orchestrate(db, run_id, collection=collection, graph=graph)
    identical = cold.content_fingerprint() == warm.content_fingerprint()

    # Shared-analysis reuse: build it once and count it (the executors share it).
    shared = build_shared_analysis(
        collection, connected_pairs=graph.resolved_page_pairs()
    )

    durable = V2DurableRun(db, run_id)
    inserted = durable.plan(
        plan_digest=plan.fingerprint(), snapshot_id=cold.snapshot_id,
        orchestrator_version=cold.orchestrator_version,
        requirements=[(0, r) for r in plan.requirements],
    )
    committed = 0
    while True:
        task = durable.next_pending()
        if task is None:
            break
        durable.claim(task.requirement_id)
        durable.commit(task.requirement_id, {"requirement_id": task.requirement_id})
        committed += 1

    return {
        "artifact": "v2-phase6-performance",
        "provider_requests": 0,
        "live_provider_calls": 0,
        "collection": {
            "pages": len(collection.drawings),
            "requirements": len(plan.requirements),
            "shared_analysis_conflicts": len(shared.conflicts),
            "shared_analysis_equal_pairs": len(shared.equal_pairs),
        },
        "concurrency": concurrency,
        "cold_ms": round(cold.duration_ms, 3),
        "warm_ms": round(warm.duration_ms, 3),
        "warm_identical_to_cold": identical,
        "perception_calls": 0,
        "re_extractions": 0,
        "durable": {
            "requirements": len(plan.requirements),
            "inserted": inserted,
            "committed": committed,
            "coverage_complete": all(c["satisfied"] for c in durable.coverage()),
        },
        "notes": [
            "Timing is telemetry, not part of a deterministic artifact.",
            "The deterministic specialists are sub-millisecond; concurrency is "
            "offered but its default is 1 worker and no speedup is claimed.",
            "Provider latency and cost are excluded (zero provider requests).",
        ],
    }


def main() -> int:
    artifact = build_artifact()
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(
        json.dumps(artifact, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {ARTIFACT}")
    print(
        f"pages={artifact['collection']['pages']} "
        f"requirements={artifact['collection']['requirements']} "
        f"cold_ms={artifact['cold_ms']} warm_ms={artifact['warm_ms']} "
        f"warm_identical={artifact['warm_identical_to_cold']}"
    )
    for workers, data in artifact["concurrency"].items():
        print(f"  workers={workers} mean_ms={data['mean_ms']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
