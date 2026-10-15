"""Build the schema/escalation, content-bound requalification manifest.

Emits ``snapshots/phase9-schema-escalation/deepseek-requalification-manifest.json``:
a reproducible, fully content-bound description of the corrected dry run for a
future, **separately authorized** live experiment.

It is deliberately separate from the earlier Phase 9 / corrective / binding
manifests: those allowances are CLOSED and are not reused. This manifest is
PROPOSED — it authorizes nothing.

It records, from the *actual* corrected dry run (the real parser, coordinate
contract, validator, canonical materializer, E-1 adapter, binding verifier and
planner, with a deterministic mock — no provider call):

* the exact source-file SHA-256 values, the per-file fingerprint, the collection
  fingerprint and the source-snapshot identity;
* the model, provider and endpoint;
* the prompt / schema / contract versions;
* the *actual* overview and crop selection the correction produced;
* the independent engineering ground truth, the positive model-dependent
  discrepancy, the admitted matching control and the binding-negative scenario;
* the attempt ceiling justified by the measured content identities and the
  engine's own retry ceiling;
* the abort, cancellation and replay rules.

Usage::

    python -m tools.v2_schema_escalation_manifest            # writes the manifest
    python -m tools.v2_schema_escalation_manifest --check    # verifies it is current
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
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestration import FOLLOWUP_NECESSITY_POLICY_VERSION  # noqa: E402
from bim_engine.orchestrator import build_evidence_snapshot  # noqa: E402
from bim_engine.skill_dimension import (  # noqa: E402
    DIMENSION_ADAPTER_VERSION,
)
from bim_engine.specialist_planning import SPECIALIST_PLANNER_VERSION  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    pilot_content_fingerprint,
    source_snapshot_id,
)
from bim_engine.v2_element_binding import ELEMENT_BINDING_VERSION  # noqa: E402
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
from bim_engine.v2_provider_integration import MAX_CONTENT_ATTEMPTS  # noqa: E402
from bim_engine.v2_response_schema import (  # noqa: E402
    V2_RESPONSE_SCHEMA_VERSION,
    schema_digest,
    schema_field_names,
)

MANIFEST_PATH = (
    REPO / "snapshots" / "phase9-schema-escalation"
    / "deepseek-requalification-manifest.json"
)


def _measure_dry_run(root: Path) -> tuple[dict, dict, dict]:
    """The corrected dry run (live-shaped overview then localized crops).

    Returns ``(workload, files, mixed)`` where ``files`` are the run's source
    rel_path -> sha256, ``mixed`` the collection/snapshot identities.
    """
    from tests.test_v2_live_schema_escalation import run_live_shaped

    project, _reports, calls = run_live_shaped(root)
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
        content_keys: set[str] = set()
        requests = 0
        for row in project.db.conn.execute(
            "SELECT result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND result_json IS NOT NULL",
            (project.run_id,),
        ).fetchall():
            try:
                payload = json.loads(row["result_json"] or "{}")
            except (TypeError, ValueError):
                continue
            key = str(payload.get("content_key") or "")
            if key:
                content_keys.add(key)
            requests += int(bool(payload.get("provenance")))
        overview_reads = sum(1 for c in calls[0] if c.responded)
        localized_crops = sum(1 for c in calls[1] if c.responded)
    finally:
        project.db.close()
    workload = {
        "measured_overview_reads": overview_reads,
        "measured_localized_crops": localized_crops,
        "measured_content_identities": len(content_keys),
        "measured_provider_requests": requests,
    }
    mixed = {
        "collection_fingerprint": collection_fingerprint,
        "source_snapshot_id": snapshot_identity,
    }
    return workload, files, mixed


def build_manifest() -> dict:
    with tempfile.TemporaryDirectory(prefix="v2schema-") as tmp:
        workload, files, mixed = _measure_dry_run(Path(tmp))

    per_file_fingerprint = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode("utf-8")
    ).hexdigest()

    # The bounded worst case under the engine's own ceiling: every measured content
    # identity (the overview page image + one crop per justified subject) may be
    # re-attempted at most MAX_CONTENT_ATTEMPTS times. This is not an arbitrary
    # allowance, and it is NOT the old manifest's allowance.
    content_identities = max(int(workload.get("measured_content_identities") or 0), 1)
    max_external_requests = MAX_CONTENT_ATTEMPTS * content_identities

    return {
        "manifest_version": "1.0.0",
        "created": "2026-10-15",
        "status": "PROPOSED",
        "authorization": "NONE — requires explicit, content-bound operator consent",
        "purpose": (
            "Targeted live requalification of the schema-alignment + escalation "
            "correction: a model response using the advertised schema is parsed, an "
            "unverified-but-located overview dimension still justifies exactly one "
            "localized context crop, the localized binding is verified against the "
            "located grid labels, and the resulting native-vs-model discrepancy is an "
            "AI-supported (interpreted) candidate — never a verified fact."
        ),
        "collection": {
            "kind": "fully synthetic; drawn grid/dimension geometry; no client material",
            "sheets": 2,
            "files": files,
            "per_file_fingerprint": per_file_fingerprint,
            **mixed,
        },
        "rendering": {
            "overview_dpi": 120,
            "localized_crop_dpi": LOCALIZED_CROP_DPI,
            "dimension_context_pt": DIMENSION_CONTEXT_PT,
            "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
            "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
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
                "v2_response_schema_version": V2_RESPONSE_SCHEMA_VERSION,
                "v2_response_schema_digest": schema_digest(),
                "region_read_prompt_version": V2_REGION_READ_PROMPT_VERSION,
                "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
                "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
                "dimension_adapter_version": DIMENSION_ADAPTER_VERSION,
                "element_binding_version": ELEMENT_BINDING_VERSION,
                "pipeline_diagnostics_version": PIPELINE_DIAGNOSTICS_VERSION,
                "specialist_planner_version": SPECIALIST_PLANNER_VERSION,
                "followup_necessity_policy_version": FOLLOWUP_NECESSITY_POLICY_VERSION,
            },
            "advertised_observation_fields": list(schema_field_names()),
        },
        "fingerprints": {
            "per_file_sha256": "each collection.files[rel_path] value",
            "per_file_fingerprint": "sha256 of the sorted {rel_path: sha256} map",
            "collection_fingerprint": (
                "pilot_content_fingerprint(snapshot) — the run's canonical source "
                "content identity"
            ),
            "source_snapshot_id": "source_snapshot_id(snapshot) — the provider request binding",
            "authorization_gate_checks": (
                "the live authorization is bound to collection_fingerprint "
                "(pilot_content_fingerprint); the provider request fingerprint is bound "
                "to source_snapshot_id; the per-file SHA-256 values are the operator's "
                "out-of-band consent surface"
            ),
        },
        "planted_ground_truth": {
            "conflict": {
                "element": "GRID A-B", "native_value": "9400", "raster_value": "9700",
            },
            "control_band": {"element": "GRID B-C", "value": "5000"},
            "unrelated_detail": {"value": "2600", "element": None},
            "native_only_detects": False,
        },
        "scenarios": {
            "overview": (
                "The whole-page overview reports GRID A-B 9700 (target_identifier, "
                "unverified_target_reference), GRID B-C 5000 and the unrelated 2600 "
                "detail — the actual live response shape."
            ),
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
                "target_identifier-only localized reading, a mis-bound element and an "
                "unrelated detail must each be refused (never a comparison-ready "
                "dimension without located source geometry)."
            ),
        },
        "expected_measures": [
            "the live-shaped overview response is parsed and its unverified reading is materialized (not dropped)",
            "GRID A-B is escalated to exactly one localized context crop despite unverified_target_reference",
            "the unrelated 2600 detail does not displace the GRID A-B engineering question",
            "the localized binding is established from located source geometry, never from the task name",
            "the planted GRID A-B discrepancy surfaces as an AI-supported/interpreted candidate, never a verified fact",
            "the GRID B-C matching control is admitted and compared and is not flagged",
            "an unverified localized target_identifier reading is not auto-accepted as an element binding",
            "identical pixels are never re-transmitted (content reuse); a provider-disabled replay dispatches nothing",
        ],
        "workload": {
            **workload,
            "content_identities": content_identities,
            "max_content_attempts": MAX_CONTENT_ATTEMPTS,
            "max_external_requests": max_external_requests,
            "ceiling_basis": (
                f"{content_identities} measured content identities x "
                f"MAX_CONTENT_ATTEMPTS ({MAX_CONTENT_ATTEMPTS}) = "
                f"{max_external_requests}. The ceiling is the engine's own bounded "
                "worst case for the *measured* plan, not an arbitrary allowance; "
                "identical image content is never re-billed."
            ),
        },
        "cumulative_external_attempt_accounting": {
            "previous_experiments": (
                "CLOSED. The Phase 9, corrective-action and binding allowances are not "
                "reused; the last live experiment's unused attempts are not transferable."
            ),
            "this_manifest_attempts": 0,
            "note": (
                "No external request may be dispatched under this manifest without new "
                "explicit, content-bound authorization."
            ),
        },
        "abort_conditions": [
            "the recomputed per-file SHA-256 / per-file fingerprint / collection fingerprint does not match this manifest",
            "any external request would exceed max_external_requests",
            "V2 is not explicitly enabled for this exact content (no authorization reuse)",
            "the run attempts to modify installed data, DEMO21, SLN21 or any paused run",
        ],
        "cancellation_rules": [
            "cooperative cancellation stops rendering and dispatch; committed results stay committed",
            "a cancelled/incomplete pass never over-claims completeness; remaining questions stay visible",
        ],
        "replay_rules": [
            "a provider-disabled replay reproduces the findings and coverage with zero external dispatch",
            "a crash inside canonical materialization does not change the request identity (durable reuse)",
        ],
        "authorization_requirements": [
            "V2 remains disabled by default.",
            "Explicit content-bound consent to the exact file hashes above.",
            "No reuse of any previous authorization.",
            "Stop after the run; no Phase 10.",
        ],
        "prerequisites": [
            "COMPLETE (schema alignment): the model-facing schema advertises the "
            "element_identifier/property/unit/coordinate fields (V2_RESPONSE_SCHEMA_VERSION "
            f"{V2_RESPONSE_SCHEMA_VERSION}); proven offline "
            "(test_v2_live_schema_escalation.py).",
            "COMPLETE (escalation): inspection necessity is separated from evidence "
            "authority (FOLLOWUP_NECESSITY_POLICY_VERSION "
            f"{FOLLOWUP_NECESSITY_POLICY_VERSION}); an unverified-but-located "
            "engineering measurement remains eligible for one justified crop.",
            "OPEN LIMITATION: V2_REGION_READ_PROMPT_VERSION "
            f"{V2_REGION_READ_PROMPT_VERSION} and the V2 response-schema extension are "
            "proven offline only; this experiment is the first live test of them.",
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
    print(f"per_file_fingerprint={manifest['collection']['per_file_fingerprint']}")
    print(f"max_external_requests={manifest['workload']['max_external_requests']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
