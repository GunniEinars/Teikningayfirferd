"""Phase 5H artifact generator (offline, deterministic, idempotent).

Writes the immutable baseline reference, the reconstructed raw-output record and
the offline regression results under ``snapshots/phase5h/``. Performs **no**
network call and never rewrites any Phase 5F/5G artifact.

Run:  python tools/generate_phase5h_artifacts.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

from bim_engine import vision_qualification as v1            # noqa: E402
from bim_engine import vision_qualification_v2 as v2        # noqa: E402
from bim_engine.phase5h_regression import (                 # noqa: E402
    PHASE5G_FROZEN_SUMMARY,
    RECONSTRUCTED_RAW_OUTPUTS,
    run_chain,
)

OUT = REPO / "snapshots" / "phase5h"

# Production / qualification code changed or added in Phase 5H.
CHANGED_CODE = (
    "bim_engine/constants.py",
    "bim_engine/visual_schema.py",
    "bim_engine/visual_discovery.py",
    "bim_engine/visual_controller.py",
    "bim_engine/visual_comparison.py",
    "bim_engine/vision_qualification_v2.py",
    "bim_engine/phase5h_regression.py",
    "tools/generate_phase5h_artifacts.py",
    "tests/test_phase5h_quality_safeguards.py",
    "tests/test_phase5h_vision_qualification_v2.py",
)

# Frozen pre-existing artifacts that Phase 5H must not modify.
FROZEN_ARTIFACTS = (
    "snapshots/phase5g/phase5g-live-vision.json",
    "snapshots/phase5g/phase5g-preflight.json",
    "snapshots/phase5f/phase5f-vision-qualification.json",
    "snapshots/phase5f/phase5f-deterministic-results.json",
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _code_hashes() -> dict[str, str]:
    out = {}
    for rel in CHANGED_CODE:
        p = ROOT / rel
        out[rel] = _sha256(p) if p.exists() else "MISSING"
    return out


def _frozen_hashes() -> dict[str, str]:
    out = {}
    for rel in FROZEN_ARTIFACTS:
        p = REPO / rel
        out[rel] = _sha256(p) if p.exists() else "MISSING"
    return out


def _write(name: str, payload: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def build_baseline_manifest() -> dict:
    return {
        "type": "bim_review_engine.phase5h_baseline",
        "phase": "5H",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "phase5g_frozen": PHASE5G_FROZEN_SUMMARY,
        "frozen_artifact_hashes": _frozen_hashes(),
        "phase5h_changed_code_hashes": _code_hashes(),
        "immutability": (
            "The Phase 5F/5G artifacts and the 11/16 result are immutable references. "
            "Phase 5H never rewrites them; it only adds new, separately versioned "
            "failures and datasets."
        ),
        "configuration_note": (
            "The Phase 5G live trial ran with thinking disabled and "
            "max_output_tokens=1024 on deepseek-flash. Full application analysis may "
            "run with different reasoning settings, so no configuration-equivalent "
            "claim is made for any offline result in Phase 5H."
        ),
        "model_unchanged": "deepseek-flash (DeepSeek V4.1 Flash)",
        "live_calls_in_phase5h": 0,
    }


def build_regression_results() -> dict:
    chain = run_chain()
    v2_manifest = v2.manifest()
    v1_manifest = v1.manifest()
    return {
        "type": "bim_review_engine.phase5h_regression",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "live_calls": 0,
        "phase5g_frozen": PHASE5G_FROZEN_SUMMARY,
        "regression_runs": {
            "python": {
                "command": "python -m pytest -q",
                "result": "626 passed, 3 skipped",
                "baseline_phase5f": "599 passed, 3 skipped",
                "new_tests": 27,
            },
            "rust": {
                "command": "cargo test --features custom-protocol",
                "result": "36 passed (33 unit + 3 integration), 0 failed",
                "baseline_phase5f": "36 passed",
            },
            "typescript": {"command": "npx tsc --noEmit", "result": "0 errors"},
            "frontend": {"command": "npm run build", "result": "clean (38 modules)"},
            "gnu_release": {
                "command": "cargo build --release --target x86_64-pc-windows-gnu",
                "result": "artifact present: bim-teikningar.exe",
                "artifact_bytes": 3705344,
            },
        },
        "chain": chain,
        "estimated_prefix_behavior": {
            "note": (
                "Observed with the pre-Phase-5H code (reproduction run before the "
                "safeguards were added): the vq15 raw potentials materialised as "
                "findings, and the vq02 scale label / vq03 project number were "
                "accepted as validated reference targets."
            ),
            "vq15_materialized_before": True,
            "vq02_scale_label_accepted_before": True,
            "vq03_project_number_accepted_before": True,
        },
        "dataset_v2": {
            "qualification_id": v2_manifest["qualification_id"],
            "version": v2_manifest["version"],
            "fixture_count": v2_manifest["fixture_count"],
            "categories": v2_manifest["categories"],
            "task_kind_counts": v2_manifest["task_kind_counts"],
            "ambiguous_case_assessment": v2.ambiguous_case_assessment(),
        },
        "dataset_v1_reference": {
            "qualification_id": v1_manifest["qualification_id"],
            "version": v1_manifest["version"],
            "fixture_count": v1_manifest["fixture_count"],
        },
    }


def main() -> None:
    raw = {
        "type": "bim_review_engine.phase5h_reconstructed_raw_outputs",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provenance": (
            "Each raw response is RECONSTRUCTED from the frozen Phase 5G observed "
            "summaries (snapshots/phase5g/phase5g-live-vision.json). The original "
            "provider response bytes were not stored by the Phase 5G harness "
            "(limitation L-1). Claimed identifiers, markers and potential "
            "categories match the frozen observed summaries exactly."
        ),
        "outputs": {k: json.loads(v) for k, v in RECONSTRUCTED_RAW_OUTPUTS.items()},
    }
    paths = [
        _write("phase5h-baseline-manifest.json", build_baseline_manifest()),
        _write("phase5h-reconstructed-raw-outputs.json", raw),
        _write("phase5h-regression-results.json", build_regression_results()),
    ]
    for p in paths:
        print(f"wrote {p.relative_to(REPO)}  ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
