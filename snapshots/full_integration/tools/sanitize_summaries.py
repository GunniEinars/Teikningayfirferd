"""Reduce run summaries to aggregate engineering evidence.

The raw review contract and pipeline coverage payloads contain drawing
identifiers, question text and filenames. Only counts, states and coverage
figures may be preserved in the repository.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

COVERAGE_KEYS = (
    "coverage_version",
    "pass_status",
    "pages_evaluated",
    "status",
    "task_complete",
    "pages_total",
    "extraction",
    "ocr_required_pages",
    "ocr_completed_pages",
    "ocr_regions_total",
    "ocr_regions_completed",
    "ocr_regions_unread",
    "ocr_regions_inspected_no_text",
    "ocr_regions_no_text",
    "indexing_eligible_pages",
    "indexing_states",
    "engineering_rules",
    "engineering_analysis_status",
    "findings_total",
    "identity_coverage",
    "engineering_evidence",
    "ocr_engineering_evidence",
    "overall_status",
    "native_comparison_considered",
    "native_comparison_complete",
    "visual_pass_complete",
    "v2_results_stale",
)


def _coverage(value):
    if not isinstance(value, dict):
        return None
    return {key: value.get(key) for key in COVERAGE_KEYS}


V2_KEYS = (
    "execution_status",
    "engineering_complete",
    "partial_coverage",
    "failure_reason",
    "durable_status",
    "durable_paused",
    "durable_stopped",
    "task_states",
    "pending_tasks",
    "running_tasks",
    "failed_tasks",
    "provider_live",
    "live_requests",
    "unresolved_mandatory",
    "unresolved_advisory",
)


def _analysis_mode(value):
    if not isinstance(value, dict):
        return None
    v2 = value.get("v2")
    return {
        "mode": value.get("mode"),
        "recorded": value.get("recorded"),
        "pipeline_versions": value.get("pipeline_versions"),
        "v2": ({key: v2.get(key) for key in V2_KEYS} | {"provider_usage": v2.get("provider_usage")})
        if isinstance(v2, dict)
        else None,
        "v1": value.get("v1"),
    }


def sanitize(payload: dict) -> dict:
    for stage in (payload.get("stages") or {}).values():
        if isinstance(stage, dict) and "analysis_coverage" in stage:
            stage["analysis_coverage"] = _coverage(stage.get("analysis_coverage"))
    contract = payload.get("contract")
    if isinstance(contract, dict):
        contract.pop("v1_visual", None)
        if isinstance(contract.get("coverage"), dict):
            contract["coverage"]["analysis_mode"] = _analysis_mode(
                contract["coverage"].get("analysis_mode")
            )
    funnel = payload.get("funnel")
    if isinstance(funnel, dict):
        for key in ("corrected_examples", "comparison_examples"):
            funnel.pop(key, None)
    return payload


def main(paths: list[str]) -> int:
    changed = 0
    for raw in paths:
        path = Path(raw)
        payload = json.loads(path.read_text(encoding="utf-8"))
        before = json.dumps(payload, sort_keys=True)
        payload = sanitize(payload)
        after = json.dumps(payload, sort_keys=True)
        if before != after:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            changed += 1
        print(f"{'sanitized' if before != after else 'unchanged'}: {path}")
    return 0 if changed >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
