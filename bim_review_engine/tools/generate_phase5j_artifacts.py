"""Phase 5J artifact generator (offline, deterministic, reproducible).

Writes the Phase 5J preflight-correction artifacts under ``snapshots/phase5j/``:

* the frozen 23-case fixture manifest (per-case identity: images, prompts,
  expected outcomes, dataset versions);
* the recorded production provider-retry issue and its smallest correction;
* the bounded plan (limits, stop-condition semantics, run command).

No wall-clock timestamp is embedded, so re-running the generator with unchanged
inputs produces byte-identical files. Performs **no** network call and never
rewrites any Phase 5F/5G/5H/5I artifact.

Run:  python tools/generate_phase5j_artifacts.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

from bim_engine import phase5j_runner as r  # noqa: E402
from bim_engine.benchmark import answer_leak_terms  # noqa: E402
from bim_engine.vision import VisionConfig, build_provider  # noqa: E402

OUT = REPO / "snapshots" / "phase5j"


def _sha256_text(text: str | None) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(name: str, payload: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def fixture_manifest() -> dict:
    cases = r.load_frozen_cases()
    identity = r.frozen_dataset_identity()
    return {
        "type": "bim_review_engine.phase5j_fixture_manifest",
        "qualification_id": r.QUALIFICATION_ID,
        "version": r.QUALIFICATION_VERSION,
        "confidential": False,
        "case_count": len(cases),
        "image_count": sum(len(c.images) for c in cases),
        "datasets": identity,
        "cases": [
            {
                "case_id": c.case_id,
                "task_kind": c.task_kind,
                "category": c.provenance.get("vision_category"),
                "negative": c.negative,
                "objective": c.objective,
                "expected": dict(c.expected),
                "leak_terms": answer_leak_terms(c),
                "system_prompt_sha256": _sha256_text(c.system_prompt),
                "user_prompt_sha256": _sha256_text(c.user_prompt),
                "images": [
                    {
                        "label": img.label,
                        "sha256": _sha256_bytes(img.data),
                        "bytes": len(img.data),
                    }
                    for img in c.images
                ],
            }
            for c in cases
        ],
    }


def provider_retry_issue() -> dict:
    # Compute the corrected behaviour from the live provider object (evidence).
    built = build_provider(
        VisionConfig(provider="deepseek", model=r.MODEL_ID, authorized=True, max_retries=0)
    )
    returned_default = build_provider(
        VisionConfig(provider="deepseek", model=r.MODEL_ID, authorized=True)
    )
    return {
        "type": "bim_review_engine.phase5j_provider_retry_issue",
        "issue": "build_provider coerced an explicit max_retries=0 into 2",
        "location": "bim_engine/vision.py::build_provider (deepseek branch)",
        "previous_expression": (
            "max_retries=config.max_retries if config.max_retries else 2"
        ),
        "corrected_expression": (
            "max_retries=config.max_retries if config.max_retries is not None else 2"
        ),
        "config_change": (
            "VisionConfig.max_retries default is now None: unset => provider default 2; "
            "an explicit 0 => zero retries"
        ),
        "preflight_observation": {
            "config_max_retries": 0,
            "provider_max_retries": 2,
            "http_attempts_per_retryable_case": 3,
            "note": (
                "Observed in the Phase 5J preflight probe against the previous "
                "implementation; worst case 23 cases x 3 = 69 HTTP attempts."
            ),
        },
        "corrected_observation": {
            "explicit_zero_provider_max_retries": built.max_retries,
            "unset_provider_max_retries": returned_default.max_retries,
            "http_attempts_per_case": 1,
        },
        "effective_provenance": {
            "change": (
                "VisionConfig.provenance() now records the effective retry budget "
                "(deepseek unset -> 2, other providers unset -> 0, an explicit value "
                "as-is) instead of a misleading null"
            ),
            "resume_compatibility": (
                "resume matching (VisualController._resume_incompatibilities) never "
                "reads visual_config / max_retries, so historical visual runs remain "
                "resumable and no frozen manifest is modified"
            ),
            "recorded_in": "bim_engine/vision.py::VisionConfig.effective_max_retries",
        },
        "preserved_defaults": {
            "deepseek_unset_via_build_provider": 2,
            "deepseek_direct_constructor_default": 2,
            "openai_compatible_via_build_provider_default": 0,
        },
        "containment": (
            "The Phase 5J runner constructs DeepSeekVisionProvider directly (bypassing "
            "build_provider) and asserts max_retries == 0; it never calls the live CLI "
            "path that selects persisted drawing pages."
        ),
        "regression_test": "tests/test_phase5j_runner.py::test_build_provider_honours_explicit_zero_retries",
    }


def plan() -> dict:
    identity = r.frozen_dataset_identity()
    return {
        "type": "bim_review_engine.phase5j_plan",
        "phase": "5J",
        "qualification_id": r.QUALIFICATION_ID,
        "version": r.QUALIFICATION_VERSION,
        "live_execution": "NOT EXECUTED - awaiting explicit separate user authorization",
        "runner": {
            "module": "bim_engine.phase5j_runner",
            "entrypoint": "run_qualification(cases=None, provider=..., recorder=...)",
            "inputs": "load_frozen_cases() only (23 synthetic fixtures); no database, no run id",
            "provider": "build_synthetic_provider(api_key) - constructed directly, max_retries=0",
            "retention": "make_recorder() -> RawResponseStore (credential-free, replayable)",
        },
        "model": {
            "name": r.MODEL_NAME,
            "id": r.MODEL_ID,
            "base_url": "https://api.deepseek.com",
            "thinking": r.THINKING,
            "reasoning_effort": r.REASONING_EFFORT,
            "image_detail": r.IMAGE_DETAIL,
            "json_mode": r.JSON_MODE,
            "max_output_tokens": r.MAX_OUTPUT_TOKENS,
            "max_retries": r.MAX_RETRIES,
        },
        "datasets": identity,
        "request_budget": {
            "scored_cases": r.EXPECTED_CASE_COUNT,
            "intended_requests_per_case": r.INTENDED_REQUESTS_PER_CASE,
            "max_retries": r.MAX_RETRIES,
            "max_http_attempts": r.MAX_HTTP_ATTEMPTS,
            "rule": (
                "Every actual HTTP attempt (including failures) counts. With "
                "max_retries=0 there is exactly one attempt per case. A structural "
                "pre-check refuses any plan whose worst case exceeds the ceiling."
            ),
        },
        "cost_budget": {
            "currency": "USD",
            "internal_guard_usd": r.INTERNAL_MAX_COST_USD,
            "external_proposed_max_usd": r.EXTERNAL_MAX_COST_USD,
            "expansion": "forbidden without new explicit user authorization",
        },
        "stop_conditions": {
            "http_attempt_ceiling": {
                "limit": r.MAX_HTTP_ATTEMPTS,
                "denominator": "sum of actual HTTP attempts across all cases",
            },
            "spending_ceiling": {
                "limit_usd": r.INTERNAL_MAX_COST_USD,
                "denominator": "accumulated reported cost estimate",
            },
            "consecutive_transport_errors": {
                "limit": r.CONSECUTIVE_TRANSPORT_ERROR_LIMIT,
                "semantics": "stop before the next request after N consecutive ok=False results",
            },
            "schema_invalid_ratio": {
                "threshold": r.SCHEMA_INVALID_RATIO_THRESHOLD,
                "denominator": (
                    "completed cases (transport ok); schema-invalid = completed but "
                    "truncated or not a JSON object"
                ),
                "semantics": "stop before the next request when invalid > 0.5 x completed",
            },
        },
        "configuration_caveat": (
            "Phase 5G ran thinking=disabled, max_output_tokens=1024. This plan runs "
            "thinking=disabled, max_output_tokens=2048. The configurations differ "
            "(output budget), so aggregate scores must NOT be presented as a directly "
            "controlled model-performance comparison against Phase 5G."
        ),
        "confidentiality": {
            "all_inputs_synthetic": True,
            "contains_real_project_drawings": False,
            "contains_credentials": False,
            "requires_production_database": False,
        },
        "executed": False,
        "requires_new_authorization": True,
    }


def main() -> int:
    written = [
        _write("phase5j-fixture-manifest.json", fixture_manifest()),
        _write("phase5j-provider-retry-issue.json", provider_retry_issue()),
        _write("phase5j-plan.json", plan()),
    ]
    for path in written:
        print(f"wrote {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
