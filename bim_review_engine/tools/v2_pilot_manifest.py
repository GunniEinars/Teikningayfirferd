"""Build the inspectable manifest for the first live DeepSeek synthetic pilot.

This tool runs **entirely offline**: it builds the synthetic pilot collection with
PyMuPDF through the production extract → index path, derives the deterministic
specialist plan and the *necessary* visual inspections, and emits a JSON manifest
describing exactly what a live pilot would read. It makes no network call and
reads no credential.

Because it *writes* synthetic PDFs and a disposable database, it fails closed
unless the same confinement as every other V2 writer holds: ``BIM_V2_DEV=1`` and
``--base-dir`` inside an explicitly authorized synthetic root
(``BIM_V2_SYNTHETIC_ROOTS``), never an installed/portable production root.

The manifest is the artifact the operator reviews before authorizing external
execution. It is generated for the *current* collection, so its
``content_fingerprint`` and per-PDF SHA-256 values are the exact content the
authorization must be bound to.

Usage::

    $env:BIM_V2_DEV = "1"
    $env:BIM_V2_SYNTHETIC_ROOTS = "<authorized-synthetic-root>"
    python tools/v2_pilot_manifest.py --base-dir <authorized-synthetic-root> `
        [--max-requests 3] [--out <path>]

With no ``--out`` the manifest is printed to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ENGINE = Path(__file__).resolve().parent.parent
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION  # noqa: E402
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.deepseek import (  # noqa: E402
    DEEPSEEK_FLASH_PRICING,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import (  # noqa: E402
    ORCHESTRATOR_VERSION,
    build_evidence_snapshot,
    run_from_plan,
)
from bim_engine.specialist_planning import plan_specialist_work  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    V2_DEV_RUNTIME_VERSION,
    authorize_synthetic_data_dir,
    pilot_content_fingerprint,
    require_dev,
)
from bim_engine.v2_provider_boundary import (  # noqa: E402
    V2_PROVIDER_BOUNDARY_VERSION,
)
from tests._v2_pilot_fixture import (  # noqa: E402
    project_deepseek_pilot,
    source_pdf_sha256,
)

#: A deliberately conservative per-request output bound for the pilot's bounded
#: perception reads (thinking disabled). Used only for the cost *estimate*.
_PILOT_MAX_OUTPUT_TOKENS = 4096
_PILOT_INPUT_TOKEN_BOUND = 2000


def build_manifest(base_dir: Path, *, max_requests: int, env=None) -> dict:
    # The manifest build writes synthetic PDFs and a disposable database, so it is
    # held to the same fail-closed confinement as every other V2 writer: the DEV
    # gate must be on and the base directory must be an explicitly authorized
    # synthetic root (never an installed/portable production root).
    require_dev(env)
    root = Path(authorize_synthetic_data_dir(base_dir, env))
    root.mkdir(parents=True, exist_ok=True)
    project = project_deepseek_pilot(root)

    collection = build_collection_model(project.db, project.run_id)
    graph = build_cross_drawing_graph(project.db, project.run_id)
    plan = plan_specialist_work(project.db, project.run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(
        project.db, project.run_id, collection=collection, graph=graph
    )
    execution = run_from_plan(
        project.db, plan, collection=collection, graph=graph, snapshot=snapshot
    )

    necessary = sorted(
        {str(f.region_key) for f in execution.follow_up if f.necessary}
    )
    unnecessary = sorted(
        {str(f.region_key) for f in execution.follow_up if not f.necessary}
    )
    open_origins = sorted(
        {str(q.get("origin")) for q in execution.questions if q.get("status") == "open"}
    )
    fingerprint = pilot_content_fingerprint(snapshot)

    # Conservative (peak, all-cache-miss) cost *estimate* for the bounded requests.
    cost_per_call, _ = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_miss=_PILOT_INPUT_TOKEN_BOUND, output=_PILOT_MAX_OUTPUT_TOKENS
    )

    return {
        "manifest_version": "1.0.0",
        "pilot": {
            "kind": "first_live_deepseek_synthetic_pilot",
            "synthetic_project_id": project.name,
            "run_id": project.run_id,
            "content_fingerprint": fingerprint,
            "snapshot_id": snapshot.fingerprint(),
            "plan_digest": plan.fingerprint(),
        },
        "sources": {
            "pdfs_sha256": source_pdf_sha256(root / project.name),
            "synthetic_only": True,
        },
        "ground_truth": {
            "discrepancies": [d.element for d in project.truth.discrepancies],
            "non_discrepancy_elements": list(project.truth.non_discrepancy_elements),
            "unreadable_pages": project.truth.unreadable_pages,
            "expected_open_origins": list(project.truth.expected_open_origins),
            "expected_necessary_follow_ups": project.truth.expected_necessary_follow_ups,
        },
        "planned_provider_inspections": {
            "necessary_regions": necessary,
            "necessary_count": len(necessary),
            "unnecessary_regions": unnecessary,
            "open_question_origins": open_origins,
            "note": (
                "One provider call per necessary region, dispatched sequentially "
                "through plan_provider_dispatch."
            ),
        },
        "authorization": {
            "max_authorized_requests": int(max_requests),
            "provider_concurrency": 1,
            "scope": "this bounded synthetic experiment only",
            "note": (
                "The finite ceiling is for THIS pilot; it is not a production "
                "engineering-coverage limit."
            ),
        },
        "versions": {
            "model": DEEPSEEK_MODEL_ID,
            "model_version": DEEPSEEK_MODEL_VERSION,
            "prompt_version": PROMPT_VERSION,
            "visual_schema_version": VISUAL_SCHEMA_VERSION,
            "orchestrator_version": ORCHESTRATOR_VERSION,
            "dev_runtime_version": V2_DEV_RUNTIME_VERSION,
            "provider_boundary_version": V2_PROVIDER_BOUNDARY_VERSION,
        },
        "expected_telemetry": [
            "provider_requests",
            "live_requests",
            "provider_outcomes (dispatched/reused_durable/truncated_salvaged/"
            "malformed/unusable/pilot_budget_exhausted)",
            "usage tokens + cost_estimate",
            "finish_reason",
            "content_fingerprint",
            "durable_counts / coverage / open_questions",
        ],
        "estimated_usage": {
            "expected_live_requests": len(necessary),
            "max_authorized_requests": int(max_requests),
            "assumed_input_token_bound": _PILOT_INPUT_TOKEN_BOUND,
            "assumed_max_output_tokens": _PILOT_MAX_OUTPUT_TOKENS,
            "conservative_cost_per_call_usd": cost_per_call,
            "conservative_cost_upper_bound_usd": round(
                cost_per_call * max(1, len(necessary)), 6
            ),
            "estimate_note": (
                "Upper-bound estimate (peak rate, all-cache-miss); the API's "
                "reported usage is authoritative."
            ),
        },
        "abort_conditions": [
            "any source fingerprint mismatch (authorized content != current content)",
            "any request that targets content outside the authorized synthetic collection",
            "provider request count exceeding the authorized maximum",
            "identical questions repeatedly generating equivalent inspections",
            "a durable task dispatched more than intended",
            "structurally unusable or repeatedly invalid provider output",
            "circuit breaker reports non-progressing expansion",
            "inconsistent runtime state, provenance or coverage",
            "any transport error/refusal or credential/scope error",
        ],
        "expected_artifacts": [
            "V2DevReport JSON (execution_status, engineering_complete, partial_coverage)",
            "provider telemetry + usage",
            "durable lifecycle rows in the disposable pilot database",
            "coverage + unresolved-question register",
        ],
        "acceptance_criteria": [
            "only the necessary visual inspections are authorized (no unnecessary call)",
            "every necessary read is dispatched exactly once and durably recorded before dispatch",
            "one shared observation can satisfy multiple specialist needs",
            "valid responses enter the canonical evidence model; invalid/truncated do not",
            "findings and unresolved questions remain evidence-bound",
            "committed results are reused on a repeat execution (0 new calls)",
            "coverage distinguishes execution completion from engineering completeness",
            "no unexpected request expansion; the pilot stops within the authorized ceiling",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", dest="base_dir", required=True,
                        help="a disposable synthetic root (never an installed data dir)")
    parser.add_argument("--max-requests", dest="max_requests", type=int, default=3)
    parser.add_argument("--out", dest="out", default=None)
    args = parser.parse_args(argv)

    manifest = build_manifest(Path(args.base_dir), max_requests=args.max_requests)
    text = json.dumps(manifest, indent=2, sort_keys=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
