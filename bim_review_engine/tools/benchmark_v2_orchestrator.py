"""Phase 4 â€” offline V2 orchestrator concurrency benchmark (deterministic, no network).

Runs the Phase 4 orchestrator over a synthetic, fully offline drawing collection
at 1, 2 and 4 worker threads and reports, for the *same* deterministic work:

* wall-clock time (min/mean) per worker count;
* the wave count and the number of requirements per run;
* a content fingerprint per worker count (to prove the aggregation is identical
  regardless of concurrency);
* the provider-request count (always 0 â€” the deterministic path calls no model).

This measures the *engine's* in-process scheduling overhead. It does **not**
measure provider throughput: the deterministic specialist tasks are pure,
sub-millisecond computations, so this benchmark is expected to show that
concurrency adds overhead rather than improving runtime â€” the honest result for
this workload. No provider is contacted and no production data is touched.

Usage:
    python tools/benchmark_v2_orchestrator.py --pages 12 --out ../../snapshots/phase4/orchestrator-concurrency.json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

_ENGINE = Path(__file__).resolve().parents[1]
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import (  # noqa: E402
    ORCHESTRATOR_VERSION,
    benchmark_execution,
)
from bim_engine.specialist_planning import plan_specialist_work  # noqa: E402
from tests._pdf_fixture import drawing_pdf, run_pdf_run  # noqa: E402


def _build(pages: int, tmp: Path):
    pdfs = {}
    for i in range(pages):
        number = f"77031-TC-902-{20000 + i * 100}-1-00-A41"
        value = str(7000 + i * 100)
        pdfs[f"sheet{i}.pdf"] = (
            lambda p, number=number, value=value: drawing_pdf(
                p, number=number, dimensions=((297.0, value), (537.0, "5400")),
            )
        )
    edges = [(f"sheet{i}.pdf", f"sheet{i + 1}.pdf") for i in range(pages - 1)]
    return run_pdf_run(tmp, pdfs, edges=edges)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=12)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", type=str, default=None)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        db, _cfg, run_id, _mapping = _build(args.pages, tmp)
        collection = build_collection_model(db, run_id)
        plan = plan_specialist_work(db, run_id, collection=collection)
        independent = len(plan.independent_requirement_ids)

        started = time.perf_counter()
        stats = benchmark_execution(
            db, run_id, worker_counts=(1, 2, 4), repeats=args.repeats,
            collection=collection,
        )
        total_ms = (time.perf_counter() - started) * 1000.0
        db.close()

        baseline = stats["1"]["mean_ms"]
        for key, row in stats.items():
            row["speedup_vs_1_worker"] = (
                round(baseline / row["mean_ms"], 3) if row["mean_ms"] else None
            )
        fingerprints = {row["content_fingerprint"] for row in stats.values()}
        result = {
            "orchestrator_version": ORCHESTRATOR_VERSION,
            "pages": args.pages,
            "requirements": len(plan.requirements),
            "independent_requirements": independent,
            "repeats": args.repeats,
            "total_ms": round(total_ms, 3),
            "by_workers": stats,
            "aggregation_identical_across_workers": len(fingerprints) == 1,
            "provider_requests": 0,
            "note": (
                "Wall-clock over the full run_from_plan workflow, which includes "
                "worker-count-invariant setup (snapshot build, availability, shared "
                "analysis, follow-up V3, synthesis, coverage); it does not isolate "
                "execute_specialists. The deterministic specialist tasks are "
                "sub-millisecond, so concurrency is expected to add overhead for "
                "this workload and is therefore not the default (max_workers=1)."
            ),
        }
        text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
        print(text)
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text + "\n", encoding="utf-8")
        return 0 if result["aggregation_identical_across_workers"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
