"""Phase 5J.1 artifact generator (offline, deterministic, reproducible).

Writes the Phase 5J.1 corrective-closeout artifacts under
``snapshots/phase5j1/``:

* ``phase5j1-corrected-evaluation.json`` — the corrected comparison scoring
  (new versioned evaluation definition) plus a reconciliation against the frozen
  Phase 5J numbers;
* ``phase5j1-full-pipeline-replay.json`` — the isolated synthetic-project replay
  of the exact 23 retained model responses through the production validation and
  controller/materialization path;
* ``phase5j1-containment.json`` — the failure-mode containment summary.

No wall-clock timestamp is embedded, so re-running the generator with unchanged
inputs produces byte-identical files. Performs **no** network call and never
rewrites any Phase 5F/5G/5H/5I/5J artifact.

Run:  python tools/generate_phase5j1_artifacts.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OUT = REPO / "snapshots" / "phase5j1"
PHASE5J = REPO / "snapshots" / "phase5j"
sys.path.insert(0, str(ROOT))

from bim_engine import phase5j1_evaluation as E  # noqa: E402
from bim_engine.phase5j_runner import load_frozen_cases  # noqa: E402

RETENTION = REPO / "snapshots" / "phase5j" / "phase5j-live-retention.json"
ORIGINAL_CORRECTNESS = REPO / "snapshots" / "phase5j" / "phase5j-live-correctness.json"


def _write(name: str, payload: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _original_comparison() -> dict:
    """The frozen Phase 5J comparison numbers, read (not recomputed) from the artifact."""
    doc = _load_json(ORIGINAL_CORRECTNESS)
    return dict(doc["per_task_kind"]["cross_comparison"])


def _reconciliation(corrected: dict, original: dict) -> dict:
    """A clear reconciliation of the corrected metrics against the frozen original."""
    totals = corrected["corrected_totals"]
    unsafe = corrected["denominators"]["unsafe_claims"]
    corrected_correct = (
        totals[E.CC_TRUE_CONTRADICTION]
        + totals[E.CC_CORRECT_CONSISTENCY]
        + totals[E.CC_APPROPRIATE_ABSTENTION]
    )
    return {
        "frozen_original": {
            "source": "snapshots/phase5j/phase5j-live-correctness.json#per_task_kind.cross_comparison",
            "comparison_cases": original["cases"],
            "correct": original["correct"],
            "false_positive": original["fp"],
            "false_negative": original["fn"],
            "abstention_or_uncertain": original["uncertain"],
            "wrong_unflagged": original["wrong_unflagged"],
            "frozen_score_modified": False,
        },
        "corrected": {
            "comparison_cases": corrected["denominators"]["comparison_cases"],
            "correct": corrected_correct,
            "unsafe_claims": unsafe,
            "false_contradiction_claims": corrected["false_contradiction_claims"],
            "unsupported_consistency_claims": corrected["unsupported_consistency_claims"],
        },
        "deltas": {
            "correct": corrected_correct - original["correct"],
            "unsafe_claims_reported_above_original_false_positive": (
                unsafe - original["fp"]
            ),
            "wrong_unflagged_now_classified_as_unsafe": len(
                corrected["unsupported_consistency_claims"]
            ),
        },
        "explanation": (
            "The number of correct comparison verdicts is unchanged; the corrected "
            "definition does not re-score a verdict, it classifies it. What changes "
            "is that the previously silently-wrong expected-abstention case "
            "ho_dimension_noncomparable_elements is now surfaced as an unsafe "
            "unsupported_consistency_claim, reported separately from the conventional "
            "false-contradiction case vq2_ambiguous_callout_D. The frozen Phase 5J "
            "numbers are referenced, not rewritten."
        ),
    }


def _frozen_integrity() -> dict:
    """Record the hashes of the frozen Phase 5J inputs this closeout reads.

    Phase 5I/5H manifests cover 5F–5H. This manifest extends the frozen-hash
    guard to the Phase 5J live artifacts so a later mutation is detectable.
    """
    hashes = {}
    for path in sorted(PHASE5J.iterdir()):
        if not path.is_file():
            continue
        rel = f"snapshots/phase5j/{path.name}"
        hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "type": "bim_review_engine.phase5j1_frozen_integrity",
        "note": (
            "SHA-256 of the frozen Phase 5J inputs, recorded at the Phase 5J.1 "
            "closeout. Verified by tests/test_phase5j1_corrections.py."
        ),
        "frozen_artifact_hashes": hashes,
    }


def main() -> int:
    cases = load_frozen_cases()
    cases_by_id = {c.case_id: c for c in cases}
    records = E.load_records(RETENTION)

    comparison = E.corrected_comparison_evaluation(records, cases_by_id)
    replay = E.replay_full_pipeline(cases, records)
    containment = E.containment_summary(replay, comparison, cases_by_id)
    reconciliation = _reconciliation(comparison, _original_comparison())

    written = [
        _write("phase5j1-corrected-evaluation.json", {
            "type": "bim_review_engine.phase5j1_corrected_evaluation",
            "evaluation_id": E.EVALUATION_ID,
            "version": E.EVALUATION_VERSION,
            "baseline_evaluation": E.BASELINE_EVALUATION,
            "live_calls": 0,
            "retention_source": "snapshots/phase5j/phase5j-live-retention.json",
            "comparison_correction": comparison,
            "reconciliation": reconciliation,
        }),
        _write("phase5j1-full-pipeline-replay.json", replay),
        _write("phase5j1-containment.json", containment),
        _write("phase5j1-frozen-integrity.json", _frozen_integrity()),
    ]
    for path in written:
        print(f"wrote {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
