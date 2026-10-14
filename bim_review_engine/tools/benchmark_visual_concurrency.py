"""Phase F — offline visual-concurrency benchmark (deterministic, no network).

Runs the *production* visual controller over a synthetic, fully offline drawing
set at concurrency 1, 2, 4 and 8, with a fixed per-call provider latency, and
reports:

* wall-clock runtime and successful tasks per minute (speedup vs serial);
* duplicate/extra execution (re-claims, duplicated outputs);
* result completeness (every planned task terminal);
* an exact persistence signature, used to prove that different concurrency
  settings produce *equivalent* analysis content on offline fixtures.

A scripted provider stands in for the live model. This measures the engine's
scheduling/throughput characteristics (network wait is emulated by the injected
latency) without contacting any provider. Live-model qualification is a separate
step requiring explicit cloud-processing authorization and is NOT performed here.

Usage:
    python tools/benchmark_visual_concurrency.py --out ../../snapshots/phase7/concurrency-benchmark.json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

_ENGINE = Path(__file__).resolve().parents[1]
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.config import Config  # noqa: E402
from bim_engine.constants import VIS_PHASE_DISCOVERY, VIS_STATUS_COMPLETED  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.vision import ScriptedVisionProvider, VisionConfig  # noqa: E402
from bim_engine.visual_controller import VisualController  # noqa: E402
from bim_engine.visual_planning import VisualBudget  # noqa: E402
from tests._seed import callout_spans, title_block_spans  # noqa: E402
from tests._visualseed import seed_renderable_run  # noqa: E402

DISCOVERY = {
    "sheet_summary": {"drawing_views": ["plan"], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": "77031-TC-902-20000-1-10-A41", "image_x": 100,
         "image_y": 100, "evidence_text": "bubble with number 1",
         "confidence": "high", "requires_further_inspection": False},
    ],
    "potential_inconsistencies": [],
    "markers": [{"marker_label": "1", "marker_kind": "section",
                 "image_x": 100, "image_y": 100, "evidence_text": "SNIÐ 1"}],
    "regions_requiring_deeper_inspection": [],
}


class LatencyProvider(ScriptedVisionProvider):
    """Deterministic scripted provider with a fixed per-call latency."""

    def __init__(self, responses, latency_s: float):
        super().__init__(responses=responses, authorized=True)
        self._latency = max(0.0, float(latency_s))
        self.calls = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        if self._latency:
            time.sleep(self._latency)
        with self._lock:
            self.calls += 1
        return super().analyze(request)


def _pages(n: int):
    pages = []
    for i in range(n):
        ident = f"77031-TC-902-20000-{i + 1}-10-A4{i % 9 + 1}"
        pages.append({
            "rel_path": f"sheet{i:03d}.pdf",
            "width": 2384,
            "height": 1684,
            "spans": title_block_spans(ident)
            + callout_spans(ident, "1", marker_x=900, marker_y=500, block_no=3),
        })
    return pages


def _run_once(root: Path, n_pages: int, concurrency: int, latency_s: float) -> dict:
    data_dir = root / "data"
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(db, root, _pages(n_pages), run_id="run-bench")
    cfg = Config(data_dir=data_dir, source_root=src)
    IndexingController(db, cfg).index_run(run_id)

    responses = {}
    for uid in mapping.values():
        for kind in ("page_overview", "tile", "region_discovery"):
            responses[f"{kind}:{uid}"] = DISCOVERY
    provider = LatencyProvider(responses, latency_s)
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=144.0, max_pixels=4_000_000,
        authorized=True, adaptive_tiling=True,
    )
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    t0 = time.perf_counter()
    outcome = vc.run(
        run_id, phase=VIS_PHASE_DISCOVERY,
        budget=VisualBudget(max_concurrency=concurrency),
    )
    elapsed = time.perf_counter() - t0

    counts = vc.store.task_counts(outcome.visual_run_id)
    terminal = sum(counts.get(k, 0) for k in ("completed", "failed", "skipped"))
    total = sum(counts.values())
    re_claims = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? AND attempts > 1",
        (outcome.visual_run_id,),
    ).fetchone()["n"]
    obs = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT observation_fingerprint) d "
        "FROM visual_observations WHERE visual_run_id = ?", (outcome.visual_run_id,),
    ).fetchone()
    find = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT fingerprint) d "
        "FROM visual_findings WHERE visual_run_id = ?", (outcome.visual_run_id,),
    ).fetchone()
    fps = tuple(sorted(
        r["fingerprint"] for r in db.conn.execute(
            "SELECT fingerprint FROM visual_findings WHERE visual_run_id = ?",
            (outcome.visual_run_id,),
        )
    ))
    result = {
        "concurrency": concurrency,
        "status": outcome.status,
        "elapsed_s": round(elapsed, 3),
        "provider_calls": provider.calls,
        "tasks_total": total,
        "tasks_terminal": terminal,
        "tasks_pending": counts.get("pending", 0),
        "tasks_failed": counts.get("failed", 0),
        "re_claims": int(re_claims),
        "observations": int(obs["n"]),
        "observations_distinct": int(obs["d"]),
        "findings": int(find["n"]),
        "findings_distinct": int(find["d"]),
        "signature": [int(obs["n"]), int(find["n"]), list(fps)],
    }
    db.close()
    return result


def run_benchmark(pages: int, latency_s: float, concurrency_levels) -> dict:
    results = []
    for c in concurrency_levels:
        # Windows may briefly retain a SQLite handle after close; a failed
        # cleanup of a throwaway temp dir must never fail the benchmark.
        with tempfile.TemporaryDirectory(
            prefix=f"bimbench-c{c}-", ignore_cleanup_errors=True
        ) as tmp:
            results.append(_run_once(Path(tmp), pages, c, latency_s))

    baseline = next((r for r in results if r["concurrency"] == 1), results[0])
    signatures = {json.dumps(r["signature"], sort_keys=True) for r in results}
    deterministic = len(signatures) == 1
    for r in results:
        r["speedup_vs_serial"] = round(baseline["elapsed_s"] / r["elapsed_s"], 2) if r["elapsed_s"] else None
        r["tasks_per_min"] = round(r["tasks_terminal"] / r["elapsed_s"] * 60.0, 2) if r["elapsed_s"] else None
        r["stable"] = (
            r["status"] == VIS_STATUS_COMPLETED
            and r["tasks_pending"] == 0
            and r["tasks_terminal"] == r["tasks_total"]
            and r["re_claims"] == 0
            and r["observations"] == r["observations_distinct"]
            and r["findings"] == r["findings_distinct"]
        )

    stable = [r for r in results if r["stable"] and deterministic]
    fastest = min(stable, key=lambda r: r["elapsed_s"]) if stable else None
    return {
        "type": "bim_review_engine.concurrency_benchmark",
        "mode": "offline",
        "provider": "scripted_fixture (deterministic, latency-injected)",
        "pages": pages,
        "injected_latency_s": latency_s,
        "deterministic_across_concurrency": deterministic,
        "results": results,
        "fastest_stable_concurrency": fastest["concurrency"] if fastest else None,
        "fastest_stable_speedup": fastest["speedup_vs_serial"] if fastest else None,
        "selection_note": (
            "Chosen as the fastest configuration that is demonstrably stable and "
            "persists equivalent analysis content across concurrency settings."
        ),
        "network_calls": 0,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=int, default=6)
    parser.add_argument("--latency", type=float, default=0.20)
    parser.add_argument("--concurrency", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    report = run_benchmark(args.pages, args.latency, args.concurrency)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
