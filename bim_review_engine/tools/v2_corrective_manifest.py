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
        "manifest_version": "1.0.0",
        "created": "2026-10-15",
        "status": "PROPOSED",
        "authorization": "NONE — requires explicit, content-bound operator consent",
        "purpose": (
            "Targeted live requalification of the corrected localized-inspection "
            "coordinate contract and the model-dependent engineering discrepancy case."
        ),
        "collection": {
            "kind": "fully synthetic; no client material",
            "sheets": 2,
            "files": files,
            "content_fingerprint": content_fingerprint,
        },
        "planted_ground_truth": {
            "conflict": PLANTED_CONFLICT,
            "control_band": CONTROL_BAND,
            "unrelated_nearby_labels": list(UNRELATED_NEARBY_LABELS),
            "native_only_detects": False,
        },
        "workload": {
            "sheets": 2,
            "overview_reads": 2,
            "justified_localized_crops": 1,
            "control_localized_crops": 1,
            "max_external_requests": 4,
            "notes": (
                "One overview read per sheet (2), one justified crop of GRID A-B on "
                "the raster sheet, and one control crop of GRID B-C (2 crops): 4 "
                "external requests maximum. A second question about the same page "
                "must NOT re-transmit the image (content reuse)."
            ),
        },
        "authorization_requirements": [
            "V2 remains disabled by default.",
            "Explicit content-bound consent to the exact file hashes above.",
            "No reuse of the previous Phase 9 authorization.",
            "Stop after the run; no Phase 10.",
        ],
        "prerequisites": [
            "Wire a production bridge that converts a trusted localized "
            "visual observation into a DimensionObservation and feeds the "
            "dimension_consistency skill (currently native-only; see ARCHITECTURE_V2 "
            "M.6). Without it the 'model-dependent discrepancy' measure is not "
            "achievable in production.",
        ],
        "expected_measures": [
            "correct localized observations (GRID A-B = 9700 bound to the correct element)",
            "zero out-of-frame coordinates admitted",
            "whole-page image retransmissions for the same content = 0",
            "follow-up fan-out bounded (no mandatory question from a non-engineering marker)",
            "model-dependent discrepancy candidate found (REQUIRES the localized-dimension bridge above); control band not flagged",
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
