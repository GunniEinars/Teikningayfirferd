"""Phase 5I artifact generator (offline, deterministic, reproducible).

Writes the frozen independent-holdout manifest, the raw-vs-final evaluation, an
example of the raw-response retention document (built from an offline scripted
run — synthetic only) and the bounded live-run plan under ``snapshots/phase5i/``.

The output is byte-reproducible: no wall-clock timestamps are embedded and the
retention example uses a fixed recording timestamp. Re-running the generator with
unchanged inputs produces identical files.

Performs **no** network call and never rewrites any Phase 5F/5G/5H artifact.

Run:  python tools/generate_phase5i_artifacts.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

from bim_engine import vision_qualification as v1                    # noqa: E402
from bim_engine import vision_qualification_v2 as v2                 # noqa: E402
from bim_engine import vision_qualification_holdout as ho           # noqa: E402
from bim_engine.benchmark import run_benchmark                       # noqa: E402
from bim_engine.phase5i_evaluation import full_evaluation            # noqa: E402
from bim_engine.raw_response_store import RawResponseStore           # noqa: E402
from bim_engine.vision import ScriptedVisionProvider                 # noqa: E402

OUT = REPO / "snapshots" / "phase5i"

# Fixed timestamp so the evidence example is byte-reproducible (synthetic only).
FIXED_RECORDED_AT = "2026-10-09T00:00:00+00:00"

FROZEN_ARTIFACTS = (
    "snapshots/phase5g/phase5g-live-vision.json",
    "snapshots/phase5g/phase5g-preflight.json",
    "snapshots/phase5f/phase5f-vision-qualification.json",
    "snapshots/phase5f/phase5f-deterministic-results.json",
    "snapshots/phase5h/phase5h-baseline-manifest.json",
)

# Phase 5I production/qualification code added or changed.
CHANGED_CODE = (
    "bim_engine/vision_qualification_holdout.py",
    "bim_engine/phase5i_evaluation.py",
    "bim_engine/raw_response_store.py",
    "bim_engine/benchmark.py",
    "tools/generate_phase5i_artifacts.py",
    "tests/test_phase5i_holdout.py",
    "tests/test_phase5i_safeguards.py",
    "tests/test_phase5i_frozen_artifacts.py",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(name: str, payload: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def build_holdout_manifest() -> dict:
    cases = ho.vision_qualification_cases_holdout()
    doc = ho.manifest(cases)
    doc.update({
        "type": "bim_review_engine.phase5i_holdout_manifest",
        "coverage": ho.coverage_report(cases),
        "fixture_hashes": ho.holdout_fixture_hash_map(cases),
        "immutability": (
            "The Phase 5F (1.0.0), Phase 5H (2.0.0) and this holdout dataset are "
            "independent and frozen. The Phase 5I safeguards were designed without "
            "reference to these fixtures."
        ),
    })
    return doc


def build_raw_retention_example() -> dict:
    """Demonstrate the retention mechanism with an offline scripted run."""
    from bim_engine.benchmark import _ctx_for_case
    from bim_engine.raw_response_store import replay_validation

    cases = ho.vision_qualification_cases_holdout()
    by_fp = {c.request_fingerprint(): c for c in cases}
    perfect, _ = v1.reference_responders(cases)
    store = RawResponseStore(recorded_at=FIXED_RECORDED_AT)
    run_benchmark(
        cases,
        ScriptedVisionProvider(responder=perfect),
        mode="offline",
        raw_recorder=store.record,
    )
    doc = store.to_document()
    # Attach the deterministic validation/qualification decisions and the final
    # persisted outcome for each retained response, so the document alone is
    # enough to audit — and replay — the whole chain offline.
    decisions = {}
    for rec in store.records:
        case = by_fp.get(rec.request_fingerprint)
        if case is None:
            continue
        ctx = _ctx_for_case(case)
        # Preserve the Phase 5H grounding inputs for replay: the run's known /
        # allowed reference identifiers. The synthetic benchmark context has no
        # native source text, so nothing is native-text corroborated here.
        grounded = ctx.known_identifiers | ctx.allowed_identifiers
        decisions[rec.case_id] = replay_validation(
            rec, ctx, grounded_targets=grounded,
        )
    doc["decisions"] = decisions
    doc["live_calls"] = 0
    doc["example"] = True
    doc["example_note"] = (
        "Built from the offline scripted responder to exercise the retention path; "
        "no network call was made. A real controlled run would use the same schema "
        "with live provider metadata and the same 'decisions' replay block."
    )
    return doc


def build_integrity() -> dict:
    frozen = {}
    for rel in FROZEN_ARTIFACTS:
        p = REPO / rel
        frozen[rel] = _sha256(p) if p.exists() else "MISSING"
    code = {}
    for rel in CHANGED_CODE:
        p = ROOT / rel
        code[rel] = _sha256(p) if p.exists() else "MISSING"
    return {
        "type": "bim_review_engine.phase5i_integrity",
        "live_calls": 0,
        "frozen_artifact_hashes": frozen,
        "phase5i_changed_code_hashes": code,
        "note": (
            "The frozen Phase 5F/5G/5H evaluation artifacts are referred to by hash "
            "only and are never rewritten by Phase 5I."
        ),
    }


def build_live_plan() -> dict:
    v2_cases = v2.vision_qualification_cases_v2()
    ho_cases = ho.vision_qualification_cases_holdout()
    v2_n, ho_n = len(v2_cases), len(ho_cases)
    total = v2_n + ho_n
    # Strict per-case worst-case estimate at thinking-disabled settings:
    #   input  ~ 5000 tokens * $0.15/1M  = $0.00075  (peak miss rate)
    #   output ~ 2048 tokens * $0.60/1M  = $0.00123
    #   -> ~ $0.002/case; 23 cases ~= $0.046. Ceiling set 10x above that.
    return {
        "type": "bim_review_engine.phase5i_live_plan",
        "phase": "5I",
        "live_execution": "NOT EXECUTED - awaiting explicit user authorization",
        "model": {
            "name": "DeepSeek V4.1 Flash",
            "id": "deepseek-flash",
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com",
            "thinking": False,
            "reasoning_effort": "none",
            "image_detail": "high",
            "json_mode": True,
            "max_output_tokens": 2048,
            "max_retries": 0,
            "temperature": "forced 0 by the engine (not sent for DeepSeek thinking)",
        },
        "datasets": {
            "phase5h_v2": {"qualification_id": v2.VISION_QUALIFICATION_ID_V2,
                           "version": v2.VISION_QUALIFICATION_VERSION_V2,
                           "fixtures": v2_n},
            "phase5i_holdout": {"qualification_id": ho.HOLDOUT_ID,
                                "version": ho.HOLDOUT_VERSION,
                                "fixtures": ho_n},
        },
        "request_budget": {
            "scored_cases": total,
            "max_retries": 0,
            "http_attempts_per_case": 1,
            "max_http_attempts": total,
            "rule": (
                "Every HTTP attempt, including failures, counts toward the ceiling. "
                "With max_retries=0 there are exactly one attempt per case, so the "
                "scored-case count and the HTTP-attempt ceiling are identical."
            ),
            "on_transport_failure": "recorded as a failed case; no retry; counted",
        },
        "cost_budget": {
            "currency": "USD",
            "strict_ceiling_usd": 0.50,
            "estimated_worst_case_usd": 0.046,
            "phase5g_reference_usd": 0.012199482,
            "phase5g_reference_cases": 16,
            "expansion": "forbidden without new explicit user authorization",
            "stop_conditions": [
                "max_http_attempts reached",
                "strict_ceiling_usd reached",
                "2 consecutive transport errors",
                "schema-invalid output on more than half of completed cases",
            ],
        },
        "configuration_caveat": (
            "Phase 5G ran thinking=disabled, max_output_tokens=1024. This plan runs "
            "thinking=disabled, max_output_tokens=2048. The configurations differ "
            "(output budget), so aggregate scores must NOT be presented as a "
            "directly controlled model-performance comparison against Phase 5G."
        ),
        "retention": (
            "Every request/response pair is captured through the Phase 5I raw-response "
            "retention mechanism (bim_engine.raw_response_store) for deterministic "
            "offline replay; credentials and Authorization headers are never stored."
        ),
        "ground_truth": (
            "Scored against each dataset's frozen BenchmarkCase.expected by "
            "benchmark.run_benchmark; ground truth is never placed in a prompt."
        ),
        "confidentiality": {
            "all_inputs_synthetic": True,
            "contains_real_project_drawings": False,
            "contains_credentials": False,
            "model_id": "deepseek-flash only",
        },
        "execution_command": (
            "python -m bim_engine deepseek-benchmark --live --run-id <synthetic-run> "
            "--provider deepseek --model deepseek-flash --authorize "
            "--authorize-collection --no-thinking --reasoning-effort none "
            "--image-detail high --max-output-tokens 2048 --provider-retries 0 "
            "--max-requests 23 --max-cost 0.50 --out snapshots/phase5i/phase5i-live-result.json"
        ),
        "requires_new_authorization": True,
        "executed": False,
    }


def main() -> None:
    paths = [
        _write("holdout-manifest.json", build_holdout_manifest()),
        _write("phase5i-evaluation.json", full_evaluation()),
        _write("phase5i-raw-retention-example.json", build_raw_retention_example()),
        _write("phase5i-integrity.json", build_integrity()),
        _write("phase5i-live-plan.json", build_live_plan()),
    ]
    for p in paths:
        print(f"wrote {p.relative_to(REPO)}  ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
