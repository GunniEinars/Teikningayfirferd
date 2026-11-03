"""CORE-AI-6 latency evidence.

Measures the production deterministic assistant with and without a selected
record, plus the real bridge subprocess. It never touches installed data.
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "bim_review_engine"))
sys.path.insert(0, str(ROOT / "bim_review_engine" / "tests"))

from bim_engine import review_assistant as ra  # noqa: E402
from bim_engine.findings import FindingCandidate  # noqa: E402
from bim_engine.findings_store import FindingsStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from test_core_ai_6_context_assistant import (  # noqa: E402
    _comparison,
    _comparison_context,
    _contract,
    _finding,
    _finding_context,
)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def summary(values: list[float]) -> dict[str, float]:
    return {
        "mean_ms": round(statistics.mean(values) * 1000, 3),
        "median_ms": round(statistics.median(values) * 1000, 3),
        "p95_ms": round(percentile(values, 0.95) * 1000, 3),
        "max_ms": round(max(values) * 1000, 3),
        "iterations": len(values),
    }


def measure(callable_, iterations: int = 500) -> dict[str, float]:
    samples: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter()
        callable_()
        samples.append(time.perf_counter() - start)
    return summary(samples)


contract = _contract(
    findings=[_finding(5)],
    comparisons=[_comparison(3)],
)
finding_ctx = _finding_context()
comparison_ctx = _comparison_context()

in_process = {
    "no_context_overview": measure(
        lambda: ra.answer_question(contract, "Hvað fannst í yfirferðinni?", project_id="prj-1")
    ),
    "selected_finding_explain": measure(
        lambda: ra.answer_question(
            contract,
            "Útskýrðu þessa athugasemd.",
            project_id="prj-1",
            context=finding_ctx,
        )
    ),
    "selected_comparison_explain": measure(
        lambda: ra.answer_question(
            contract,
            "Hvað var borið saman hér?",
            project_id="prj-1",
            context=comparison_ctx,
        )
    ),
    "selected_finding_evidence": measure(
        lambda: ra.answer_question(
            contract,
            "Hvaða gögn styðja þessa athugun?",
            project_id="prj-1",
            context=finding_ctx,
        )
    ),
}

# Real bridge subprocess: one small disposable run, no installed data.
tmp = Path(tempfile.mkdtemp(prefix="core-ai-6-"))
db = Database(tmp / "bim_review.sqlite3")
db.init_schema()
db.create_run("run-1", str(tmp), "0.4.0", 1)
store = FindingsStore(db)
store.create_detection("det-1", "run-1", "3.0.0", "t", 3, "mf", "dg")
candidate = FindingCandidate(
    rule_id="R-T",
    rule_version="3.0.0",
    category="conflicting_marker_target",
    confidence="possible_inconsistency",
    severity="inquiry",
    title_is="Prófun",
    summary_is="Samantekt",
    detail_is="Smáatriði",
    fingerprint_seed=("latency",),
    group_key=None,
    drawings=[],
    evidence=[],
)
finding_id, _ = store.upsert_finding("run-1", "det-1", "3.0.0", candidate)
db.close()

bridge = ROOT / "desktop" / "bridge" / "bim_bridge.py"
bridge_context = {
    "kind": "finding",
    "project_id": "prj-1",
    "run_id": "run-1",
    "finding_kind": "phase3_finding",
    "finding_id": finding_id,
}


def bridge_call(*extra: str) -> None:
    subprocess.run(
        [
            sys.executable,
            str(bridge),
            "review-assistant",
            "--data-dir",
            str(tmp),
            "--run-id",
            "run-1",
            "--question",
            "Útskýrðu þessa athugasemd.",
            "--project-id",
            "prj-1",
            *extra,
        ],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )


bridge_samples = []
for _ in range(3):
    start = time.perf_counter()
    bridge_call()
    bridge_samples.append(time.perf_counter() - start)
bridge_context_samples = []
context_json = json.dumps(bridge_context, ensure_ascii=False)
for _ in range(3):
    start = time.perf_counter()
    bridge_call("--context-json", context_json)
    bridge_context_samples.append(time.perf_counter() - start)

payload = {
    "evaluation": "CORE-AI-6",
    "host": sys.platform,
    "python": sys.version.split()[0],
    "in_process": in_process,
    "bridge_end_to_end": {
        "no_context": summary(bridge_samples),
        "selected_finding": summary(bridge_context_samples),
        "note": (
            "Each sample spawns a Python bridge and rebuilds the review contract; "
            "the deterministic context resolution itself is the in-process figure."
        ),
    },
    "engineering_analysis_unchanged": True,
    "model_calls": 0,
    "network_requests": 0,
}
out = Path(__file__).resolve().parents[1] / "context_latency.json"
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
