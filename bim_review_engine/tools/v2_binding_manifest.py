"""Build the visual-to-element binding, content-bound requalification manifest.

Emits ``snapshots/phase9-binding/deepseek-requalification-manifest.json``: a
reproducible, fully content-bound description of the *improved realistic* synthetic
collection (drawn grid lines, dimension lines, extension lines, arrowheads and
grid-axis bubbles) for a future, **separately authorized** live experiment.

The manifest is PROPOSED — it authorizes nothing, it does not amend any prior
authorization, and it is deliberately separate from the earlier corrective
manifest. ``--check`` recomputes it and fails if the on-disk copy is stale.

Usage::

    python -m tools.v2_binding_manifest            # writes the manifest
    python -m tools.v2_binding_manifest --check    # verifies it is current
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION  # noqa: E402
from bim_engine.deepseek import (  # noqa: E402
    DEEPSEEK_BASE_URL,
    DEEPSEEK_CHAT_PATH,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from bim_engine.skill_dimension import DIMENSION_ADAPTER_VERSION  # noqa: E402
from bim_engine.specialist_planning import SPECIALIST_PLANNER_VERSION  # noqa: E402
from bim_engine.orchestration import FOLLOWUP_NECESSITY_POLICY_VERSION  # noqa: E402
from bim_engine.v2_element_binding import ELEMENT_BINDING_VERSION  # noqa: E402
from bim_engine.v2_response_schema import (  # noqa: E402
    V2_RESPONSE_SCHEMA_VERSION,
    schema_digest,
)
from bim_engine.v2_localized_contract import LOCALIZED_CONTRACT_VERSION  # noqa: E402
from bim_engine.v2_localized_inspection import (  # noqa: E402
    DIMENSION_CONTEXT_PT,
    LOCALIZED_CROP_DPI,
    LOCALIZED_INSPECTION_VERSION,
)
from bim_engine.v2_pipeline_diagnostics import PIPELINE_DIAGNOSTICS_VERSION  # noqa: E402
from bim_engine.v2_provider_boundary import (  # noqa: E402
    V2_PROVIDER_BOUNDARY_VERSION,
    V2_REGION_READ_PROMPT_VERSION,
)
from tests._v2_realistic_fixture import (  # noqa: E402
    CONTROL_BAND,
    PLANTED_CONFLICT,
    UNRELATED_VALUES,
    project_realistic_conflict,
)

MANIFEST_PATH = REPO / "snapshots" / "phase9-binding" / "deepseek-requalification-manifest.json"


def _measure_workload(root: Path) -> dict:
    """An offline rehearsal of the deterministic mock: real request accounting."""
    from tests._v2_binding_support import DEV, responder
    from bim_engine.v2_dev_runtime import InstrumentedMockProvider, run_v2_dev_analysis

    project = project_realistic_conflict(root)
    try:
        requests = 0
        reused = 0
        content_keys: set[str] = set()
        outcomes: dict[str, int] = {}
        for localized in (False, True):
            mock = InstrumentedMockProvider(responses={}, responder=responder())
            report = run_v2_dev_analysis(
                project.db, project.config, project.run_id, provider=mock, env=DEV,
                render=True, localized_escalation=localized,
            )
            requests += report.provider_requests
            reused += int(report.provider_outcomes.get("reused_content", 0))
            for key, count in report.provider_outcomes.items():
                outcomes[key] = outcomes.get(key, 0) + int(count)
        # Content identity = the durable content key recorded for each provider row.
        rows = project.db.conn.execute(
            "SELECT DISTINCT result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND result_json IS NOT NULL",
            (project.run_id,),
        ).fetchall()
        for row in rows:
            try:
                payload = json.loads(row["result_json"] or "{}")
            except (TypeError, ValueError):
                continue
            key = str(payload.get("content_key") or "")
            if key:
                content_keys.add(key)
        return {
            "measured_provider_requests": requests,
            "measured_content_identities": len(content_keys),
            "measured_reused_content": reused,
            "outcome_counts": dict(sorted(outcomes.items())),
        }
    finally:
        project.db.close()


def build_manifest() -> dict:
    from bim_engine.drawing_model import build_collection_model
    from bim_engine.orchestrator import build_evidence_snapshot
    from bim_engine.v2_dev_runtime import pilot_content_fingerprint, source_snapshot_id

    with tempfile.TemporaryDirectory(prefix="v2binding-") as tmp:
        root = Path(tmp)
        workload = _measure_workload(root / "workload")
        project = project_realistic_conflict(root / "manifest")
        try:
            files = {
                r["rel_path"]: r["sha256"]
                for r in project.db.conn.execute(
                    "SELECT rf.rel_path, rf.sha256 FROM run_files rf WHERE rf.run_id = ? "
                    "ORDER BY rf.rel_path",
                    (project.run_id,),
                ).fetchall()
            }
            snapshot = build_evidence_snapshot(
                project.db, project.run_id,
                collection=build_collection_model(project.db, project.run_id),
            )
            collection_fingerprint = pilot_content_fingerprint(snapshot)
            snapshot_identity = source_snapshot_id(snapshot)
        finally:
            project.db.close()

    per_file_fingerprint = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode("utf-8")
    ).hexdigest()

    # The bounded worst case is (content identities) x MAX_CONTENT_ATTEMPTS (2):
    # the engine re-reads a permanently unreadable region at most twice per
    # content+contract identity (v2_provider_integration.MAX_CONTENT_ATTEMPTS), and
    # identical pixels are never re-transmitted (content reuse). The value is not an
    # arbitrary allowance: the plan generates one overview on the raster sheet (the
    # reference sheet is natively complete) plus one localized crop per weak
    # dimension subject. The deterministic rehearsal measures the GRID A-B path (2
    # identities); the positive experiment additionally requires the GRID B-C
    # matching control crop (1 further identity), because a live overview reports
    # every legible dimension, not only A-B. So the declared plan is 3 content
    # identities and the engine's own retry ceiling bounds it at 6 requests.
    measured = max(int(workload.get("measured_content_identities") or 0), 1)
    declared_identities = measured + 1  # +1: the GRID B-C control crop
    max_requests = 2 * declared_identities

    return {
        "manifest_version": "1.0.0",
        "created": "2026-10-15",
        "status": "PROPOSED",
        "authorization": "NONE — requires explicit, content-bound operator consent",
        "purpose": (
            "Targeted live requalification of the visual-to-element binding "
            "correction: a dimension that was previously read but never bound is "
            "now bound only when the two bounding grid-axis labels are located in "
            "the same acquisition, and the resulting native-vs-model discrepancy is "
            "an AI-supported candidate."
        ),
        "collection": {
            "kind": "fully synthetic; drawn grid/dimension geometry; no client material",
            "sheets": 2,
            "files": files,
            "content_fingerprint": per_file_fingerprint,
            "collection_fingerprint": collection_fingerprint,
            "source_snapshot_id": snapshot_identity,
        },
        "rendering": {
            "overview_dpi": 120,
            "localized_crop_dpi": LOCALIZED_CROP_DPI,
            "dimension_context_pt": DIMENSION_CONTEXT_PT,
            "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
            "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
            "note": (
                "One wider localized crop per dimension subject includes the drawn "
                "grid lines, dimension line, extension lines, arrowheads and the two "
                "bounding grid-axis bubbles; no second composite view is invented."
            ),
        },
        "provider": {
            "name": "deepseek",
            "endpoint": f"{DEEPSEEK_BASE_URL}{DEEPSEEK_CHAT_PATH}",
            "model_id": DEEPSEEK_MODEL_ID,
            "model_version": DEEPSEEK_MODEL_VERSION,
            "live_calls": 0,
            "versions": {
                "v2_provider_boundary": V2_PROVIDER_BOUNDARY_VERSION,
                "prompt_version": PROMPT_VERSION,
                "response_schema_version": VISUAL_SCHEMA_VERSION,
                "region_read_prompt_version": V2_REGION_READ_PROMPT_VERSION,
                "v2_response_schema_version": V2_RESPONSE_SCHEMA_VERSION,
                "v2_response_schema_digest": schema_digest(),
                "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
                "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
                "dimension_adapter_version": DIMENSION_ADAPTER_VERSION,
                "element_binding_version": ELEMENT_BINDING_VERSION,
                "pipeline_diagnostics_version": PIPELINE_DIAGNOSTICS_VERSION,
                "specialist_planner_version": SPECIALIST_PLANNER_VERSION,
                "followup_necessity_policy_version": FOLLOWUP_NECESSITY_POLICY_VERSION,
            },
        },
        "planted_ground_truth": {
            "conflict": PLANTED_CONFLICT,
            "control_band": CONTROL_BAND,
            "unrelated_values": UNRELATED_VALUES,
            "native_only_detects": False,
        },
        "scenarios": {
            "positive_discrepancy": (
                "GRID A-B: native 9400 vs raster-only 9700, bound via the located "
                "A/B grid bubbles that bracket the value."
            ),
            "matching_control": (
                "GRID B-C 5000 vs 5000 must reach the comparison stage and produce "
                "no finding."
            ),
            "binding_negative": (
                "A crop containing only the isolated value (no bounding labels), a "
                "value not bracketed by its claimed span, and an unrelated C-D value "
                "mis-bound to A-B must each be refused (binding_not_supported)."
            ),
        },
        "expected_measures": [
            "a localized observation is admitted only when its bounding grid labels are located (element binding established)",
            "zero bindings accepted without located source geometry (an isolated number is never bound)",
            "the planted GRID A-B discrepancy surfaces as an AI-supported/interpreted candidate, never a verified fact",
            "the GRID B-C matching control is admitted and compared and is not flagged",
            "diagnostics distinguish reading from binding (comparison_ready_admitted vs binding_rejected)",
            "identical pixels are never re-transmitted (content reuse)",
        ],
        "workload": {
            **workload,
            "declared_content_identities": declared_identities,
            "declared_overview_reads": 1,
            "declared_localized_crops": 2,
            "max_external_requests": max_requests,
            "ceiling_basis": (
                "1 overview (raster sheet) + 2 localized crops (GRID A-B positive + "
                "GRID B-C control), x MAX_CONTENT_ATTEMPTS (2) = 6. The measured "
                "rehearsal covers the GRID A-B path; the control crop is declared, not "
                "assumed. A single contract-compliance failure on one identity stays "
                "within the ceiling, and identical content is never re-billed."
            ),
        },
        "cumulative_external_attempt_accounting": {
            "previous_experiments": "CLOSED (the Phase 9 and corrective-action allowances are not reused)",
            "this_manifest_attempts": 0,
            "note": "No external request may be dispatched under this manifest without new explicit authorization.",
        },
        "abort_conditions": [
            "the recomputed per-file SHA-256 or collection fingerprint does not match this manifest",
            "any external request would exceed max_external_requests",
            "V2 is not explicitly enabled for this exact content (no authorization reuse)",
            "the run attempts to modify installed data, DEMO21 or any paused run",
        ],
        "authorization_requirements": [
            "V2 remains disabled by default.",
            "Explicit content-bound consent to the exact file hashes above.",
            "No reuse of any previous authorization.",
            "Stop after the run; no Phase 10.",
        ],
        "prerequisites": [
            "COMPLETE: element binding is verified against located grid-axis labels "
            "(v2_element_binding.ELEMENT_BINDING_VERSION "
            f"{ELEMENT_BINDING_VERSION}); a declared element is never accepted alone.",
            "OPEN LIMITATION: V2_REGION_READ_PROMPT_VERSION "
            f"{V2_REGION_READ_PROMPT_VERSION} is proven offline only; this experiment "
            "is the first live test of the binding-evidence contract.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if the on-disk manifest is not current")
    args = parser.parse_args(argv)
    manifest = build_manifest()
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        existing = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.exists() else ""
        if existing != text:
            print("manifest is stale; re-run without --check", file=sys.stderr)
            return 1
        print("manifest is current")
        return 0
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(text, encoding="utf-8")
    print(f"wrote {MANIFEST_PATH}")
    print(f"content_fingerprint={manifest['collection']['content_fingerprint']}")
    print(f"max_external_requests={manifest['workload']['max_external_requests']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
