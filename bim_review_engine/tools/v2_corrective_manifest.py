"""Build the corrective-action, content-bound requalification manifest.

Emits ``snapshots/phase9-corrective/deepseek-requalification-manifest.json``: a
reproducible, fully content-bound description of the *new* synthetic collection
(the model-dependent discrepancy fixture) for a future, **separately authorized**
live experiment. The manifest is PROPOSED — it does not authorize any call, and it
is deliberately kept out of the previous authorized Phase 9 manifest.

Usage::

    python -m tools.v2_corrective_manifest            # writes the manifest
    python -m tools.v2_corrective_manifest --check    # verifies it is current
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

from tests._v2_corrective_fixture import (  # noqa: E402
    CONTROL_BAND,
    PLANTED_CONFLICT,
    UNRELATED_NEARBY_LABELS,
    project_model_dependent_conflict,
)
from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION  # noqa: E402
from bim_engine.deepseek import (  # noqa: E402
    DEEPSEEK_BASE_URL,
    DEEPSEEK_CHAT_PATH,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from bim_engine.orchestration import FOLLOWUP_NECESSITY_POLICY_VERSION  # noqa: E402
from bim_engine.v2_response_schema import (  # noqa: E402
    V2_RESPONSE_SCHEMA_VERSION,
    schema_digest,
)
from bim_engine.skill_dimension import DIMENSION_ADAPTER_VERSION  # noqa: E402
from bim_engine.specialist_planning import SPECIALIST_PLANNER_VERSION  # noqa: E402
from bim_engine.v2_localized_contract import LOCALIZED_CONTRACT_VERSION  # noqa: E402
from bim_engine.v2_localized_inspection import LOCALIZED_INSPECTION_VERSION  # noqa: E402
from bim_engine.v2_provider_boundary import (  # noqa: E402
    V2_PROVIDER_BOUNDARY_VERSION,
    V2_REGION_READ_PROMPT_VERSION,
)

MANIFEST_PATH = REPO / "snapshots" / "phase9-corrective" / "deepseek-requalification-manifest.json"


def build_manifest() -> dict:
    with tempfile.TemporaryDirectory(prefix="v2corrective-") as tmp:
        project = project_model_dependent_conflict(Path(tmp))
        files = {
            r["rel_path"]: r["sha256"]
            for r in project.db.conn.execute(
                "SELECT rf.rel_path, rf.sha256 FROM run_files rf WHERE rf.run_id = ? "
                "ORDER BY rf.rel_path",
                (project.run_id,),
            ).fetchall()
        }
        project.db.close()
    content_fingerprint = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return {
        "manifest_version": "1.1.0",
        "created": "2026-10-15",
        "status": "PROPOSED",
        "authorization": "NONE — requires explicit, content-bound operator consent",
        "purpose": (
            "Targeted live requalification of the corrected localized-inspection "
            "coordinate + dimension-binding contract and the model-dependent "
            "engineering discrepancy case (now reachable through the E-1 "
            "localized-dimension bridge)."
        ),
        "collection": {
            "kind": "fully synthetic; no client material",
            "sheets": 2,
            "files": files,
            "content_fingerprint": content_fingerprint,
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
                "specialist_planner_version": SPECIALIST_PLANNER_VERSION,
                "followup_necessity_policy_version": FOLLOWUP_NECESSITY_POLICY_VERSION,
            },
        },
        "planted_ground_truth": {
            "conflict": PLANTED_CONFLICT,
            "control_band": CONTROL_BAND,
            "unrelated_nearby_labels": list(UNRELATED_NEARBY_LABELS),
            "native_only_detects": False,
        },
        "workload": {
            "sheets": 2,
            "overview_reads": 1,
            "justified_localized_crops": 1,
            "control_localized_crops": 1,
            "content_identities": 3,
            "max_external_requests": 6,
            "notes": (
                "The DEV runtime renders either whole pages OR localized crops for "
                "a pass, never both: the overview is dispatched in the non-localized "
                "pass and crops in the localized pass. Measured on the fixture, the "
                "GRID A-B subject alone is 2 content identities (1 overview on "
                "scan-b + 1 crop); native-a is natively complete and generates no "
                "mandatory read. The intended experiment adds the GRID B-C control "
                "crop (3 content identities), which assumes the model reports the "
                "control reading in the same overview. The corrected localized "
                "contract is not yet proven against real DeepSeek, and "
                "MAX_CONTENT_ATTEMPTS = 2 permits at most two attempts per content "
                "identity; the engine's worst case for 3 identities is therefore 6 "
                "external requests. A ceiling of 4 covers only the measured 2-identity "
                "path and would be exceeded by a single contract-compliance failure "
                "once the control crop is added; 6 is the bounded worst case under the "
                "engine's own retry ceiling, not an arbitrary increase. A second "
                "question about the same page content must NOT re-transmit the image "
                "(content reuse)."
            ),
        },
        "authorization_requirements": [
            "V2 remains disabled by default.",
            "Explicit content-bound consent to the exact file hashes above.",
            "No reuse of the previous Phase 9 authorization.",
            "Stop after the run; no Phase 10.",
        ],
        "prerequisites": [
            "COMPLETE (E-1): the localized-dimension bridge is wired — a trusted, "
            "source-bound, in-crop, element-bound localized observation is converted "
            "into a DimensionObservation by "
            "skill_dimension.canonical_dimension_from_observation "
            f"(DIMENSION_ADAPTER_VERSION {DIMENSION_ADAPTER_VERSION}) and consumed by the "
            "dimension_consistency specialist "
            f"(SPECIALIST_PLANNER_VERSION {SPECIALIST_PLANNER_VERSION}); a "
            "model-involved conflict is an AI-supported candidate, never a verified "
            "fact. Proven offline (test_v2_corrective_e1_dimension_bridge.py).",
            "COMPLETE (schema alignment): the model-facing region-read schema now "
            "advertises the element_identifier/property/unit fields the pipeline "
            "consumes (V2_RESPONSE_SCHEMA_VERSION "
            f"{V2_RESPONSE_SCHEMA_VERSION}), and inspection necessity is separated "
            "from evidence authority (FOLLOWUP_NECESSITY_POLICY_VERSION "
            f"{FOLLOWUP_NECESSITY_POLICY_VERSION}), so an unverified-but-located "
            "overview dimension still justifies exactly one localized crop. Proven "
            "offline (test_v2_live_schema_escalation.py).",
            "OPEN LIMITATION: V2_REGION_READ_PROMPT_VERSION "
            f"{V2_REGION_READ_PROMPT_VERSION} and the V2 response-schema extension are "
            "proven offline only; no real DeepSeek response has yet been shown to "
            "follow them. This experiment is the first live test of them.",
        ],
        "expected_measures": [
            "correct localized observations (GRID A-B = 9700 bound to the correct element)",
            "zero out-of-frame coordinates admitted",
            "whole-page image retransmissions for the same content = 0",
            "follow-up fan-out bounded (no mandatory question from a non-engineering marker)",
            "model-dependent discrepancy candidate found (AI-supported / interpreted, never a verified fact); control band not flagged; total external requests <= 6",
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
