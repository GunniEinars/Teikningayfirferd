"""Phase F — offline concurrency benchmark regression guard.

Consumes the production benchmark harness (``tools/benchmark_visual_concurrency``)
and asserts that concurrency preserves analysis content exactly while achieving a
real throughput improvement. No network access.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
TOOL = ENGINE / "tools" / "benchmark_visual_concurrency.py"


def _load():
    spec = importlib.util.spec_from_file_location("bench_concurrency_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_concurrency_is_deterministic_and_faster():
    mod = _load()
    report = mod.run_benchmark(pages=4, latency_s=0.10, concurrency_levels=[1, 4])
    assert report["deterministic_across_concurrency"] is True, report
    assert report["network_calls"] == 0
    by_c = {r["concurrency"]: r for r in report["results"]}
    assert by_c[1]["status"] == "completed"
    # Every configuration is stable: complete, no re-claims, no duplicates.
    for r in report["results"]:
        assert r["stable"] is True, r
        assert r["observations"] == r["observations_distinct"]
        assert r["findings"] == r["findings_distinct"]
    # Concurrency produces a meaningful wall-clock improvement over serial.
    assert by_c[4]["speedup_vs_serial"] >= 1.3, by_c[4]
    assert report["fastest_stable_concurrency"] in (1, 4)
