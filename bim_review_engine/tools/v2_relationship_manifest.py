"""Build the source-grounded relationship, content-bound requalification manifest.

Emits ``snapshots/phase9-relationship/deepseek-requalification-manifest.json``: a
reproducible, fully content-bound description of the relationship-reconciliation
correction for a future, **separately authorized** live experiment.

It is deliberately separate from the earlier Phase 9 / corrective / binding /
schema-escalation manifests: those allowances are CLOSED and are not reused. This
manifest is PROPOSED — it authorizes nothing.

The correction it describes is the response to the last completed live DeepSeek
V4.1 Flash qualification (revision ``0143be9``), in which the model read the raster
``GRID A-B`` value (``9700``) and located both bounding labels ``A``/``B`` correctly
but declared the span as ``GRID 1 - B`` (mixing the section-marker numeral ``1``
with axis ``A``). The engine now reconstructs the measured span from the located
source geometry alone when the declaration is absent or inconsistent — never by
substituting the expected identifier.

Usage::

    python -m tools.v2_relationship_manifest            # writes the manifest
    python -m tools.v2_relationship_manifest --check    # verifies it is current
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
from bim_engine.skill_dimension import DIMENSION_ADAPTER_VERSION  # noqa: E402
from bim_engine.specialist_planning import SPECIALIST_PLANNER_VERSION  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    pilot_content_fingerprint,
    source_snapshot_id,
)
from bim_engine.v2_element_binding import (  # noqa: E402
    BASIS_DECLARED_VERIFIED,
    BASIS_RECONSTRUCTED,
    ELEMENT_BINDING_VERSION,
    MAX_SPAN_OFFSET_PT,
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
from bim_engine.v2_provider_integration import MAX_CONTENT_ATTEMPTS  # noqa: E402
from bim_engine.v2_response_schema import (  # noqa: E402
    V2_RESPONSE_SCHEMA_VERSION,
    schema_digest,
    schema_field_names,
)

MANIFEST_PATH = (
    REPO / "snapshots" / "phase9-relationship"
    / "deepseek-requalification-manifest.json"
)


def _measure_dry_run(root: Path) -> tuple[dict, dict, dict, dict]:
    """The corrected dry run (live ``GRID 1 - B`` shape) + control measurements."""
    from tests.test_v2_relationship_reconciliation import (
        measure_relationship_controls,
        run_live_shape_passes,
    )

    project, reports = run_live_shape_passes(root)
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
        final = reports[-1]
        # Pass 1 is the overview read only; pass 2 is the localized-crop pass, so its
        # own request count is the number of localized crops actually dispatched.
        overview_reads = int(reports[0].provider_requests)
        localized_crops = int(final.provider_requests)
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
    controls = measure_relationship_controls()
    controls_summary = {
        k: controls[k] for k in ("tp", "fp", "fn", "unresolved", "total")
    }
    return workload, files, mixed, controls_summary


def build_manifest() -> dict:
    with tempfile.TemporaryDirectory(prefix="v2rel-") as tmp:
        workload, files, mixed, controls = _measure_dry_run(Path(tmp))

    per_file_fingerprint = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode("utf-8")
    ).hexdigest()

    content_identities = max(int(workload.get("measured_content_identities") or 0), 1)
    max_external_requests = MAX_CONTENT_ATTEMPTS * content_identities

    return {
        "manifest_version": "1.0.0",
        "created": "2026-10-15",
        "status": "PROPOSED",
        "authorization": "NONE — requires explicit, content-bound operator consent",
        "purpose": (
            "Targeted live requalification of the source-grounded relationship "
            "reconciliation: a model that reads the raster GRID A-B value and locates "
            "both bounding axis labels — but declares an inconsistent span (the live "
            "'GRID 1 - B') or omits the element — must still have the measured span "
            "reconstructed from the located source geometry and admitted as an "
            "AI-supported (interpreted) native-vs-model discrepancy. A recognised but "
            "geometry-inconsistent declaration must stay refused; a target_identifier "
            "must never be read as the measured element."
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
        "relationship_reconciliation": {
            "binding_bases": [BASIS_DECLARED_VERIFIED, BASIS_RECONSTRUCTED],
            "max_span_offset_pt": MAX_SPAN_OFFSET_PT,
            "rule": (
                "A recognised declaration is verified against the located labels and "
                "fails closed if the geometry disagrees. An absent or grid-shaped but "
                "inconsistent declaration may be reconstructed from located geometry: "
                "the value must be printed clear of (not inside) one grid band and "
                "within a bounded perpendicular offset of it, bracketed by the "
                "immediate same-family neighbours, and exactly one candidate span may "
                "exist. A two-token label that is not two axis tokens (e.g. a beam) "
                "and a target_identifier are never read as the measured element."
            ),
            "control_measurements": controls,
        },
        "planted_ground_truth": {
            "conflict": {
                "element": "GRID A-B", "native_value": "9400", "raster_value": "9700",
            },
            "control_band": {"element": "GRID B-C", "value": "5000"},
            "unrelated_detail": {"value": "2600", "element": None},
            "live_mis_declaration": "GRID 1 - B",
            "native_only_detects": False,
        },
        "scenarios": {
            "overview": (
                "The whole-page overview reports GRID A-B 9700 as a proposal; the "
                "region is escalated to one bounded 300 dpi contextual crop."
            ),
            "positive_discrepancy": (
                "In the A-B crop the model reads 9700, locates labels A and B and the "
                "unrelated numeral 1, and mis-declares 'GRID 1 - B'. The engine "
                "reconstructs GRID A-B from the located A/B labels and the native 9400 "
                "vs raster 9700 discrepancy surfaces as an interpreted candidate."
            ),
            "matching_control": (
                "GRID B-C 5000 declared correctly is admitted, compared equal and "
                "produces no finding."
            ),
            "binding_negative": (
                "A mis-bound recognised declaration, a target_identifier-only reading, "
                "a non-grid label, an isolated value and ambiguous families must each "
                "stay refused (never a comparison-ready dimension from geometry alone)."
            ),
        },
        "expected_measures": [
            "the live 'GRID 1 - B' mis-declaration is reconciled to GRID A-B from located geometry, never by substitution",
            "a declared-and-verified binding is reported distinctly from a reconstructed one (diagnostics basis)",
            "a recognised but geometry-inconsistent declaration is refused (fail closed)",
            "a target_identifier is never read as the measured element",
            "the planted GRID A-B discrepancy surfaces as an AI-supported/interpreted candidate, never a verified fact",
            "the GRID B-C matching control is admitted and compared and is not flagged",
            "ambiguous or missing geometry stays an explicit unresolved relationship",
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
                "CLOSED. The Phase 9, corrective-action, binding and schema-escalation "
                "allowances are not reused; the last live experiment's unused attempts "
                "are not transferable."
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
            "COMPLETE (relationship reconciliation): a binding is verified against "
            "located labels and reconstructed from them when the declaration is "
            f"inconsistent (ELEMENT_BINDING_VERSION {ELEMENT_BINDING_VERSION}); proven "
            "offline (test_v2_relationship_reconciliation.py).",
            "COMPLETE (contract): V2_REGION_READ_PROMPT_VERSION "
            f"{V2_REGION_READ_PROMPT_VERSION} states the same-family axis rule and "
            "prefers a null element over a mixed span.",
            "OPEN LIMITATION: the mapping from a located point to a grid span is a "
            "bounded geometric consistency check over the labels the model reported; "
            "it is proven offline only and this experiment is its first live test.",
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
