"""V2 Phase 7 — integrated DEV-runtime performance and reuse measurement.

Measures the DEV runtime end-to-end on fully synthetic drawings (real PyMuPDF
through the production extract/index path) and writes a deterministic JSON
snapshot. It reports the wall-clock stage timings of a DEV pass:

* plan derivation;
* durable plan/mirror (SQLite);
* deterministic orchestration (bounded workers);
* region rendering and provider dispatch (only when the fixture has a necessary
  provider region — the fixture used here, ``multi_conflict``, has **none**, so
  the ``render``/``provider_dispatch`` stages are absent from the snapshot; that
  is disclosed in the report and is not a measurement of those stages).

No provider call is live and no client content is involved.

Usage:  python tools/benchmark_v2_phase7.py [out.json]
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.v2_dev_runtime import (  # noqa: E402
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from tests._v2_phase6_fixtures import project_multi_conflict  # noqa: E402

ENV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}
RESPONSES = {
    "native_evidence_incomplete": json.dumps(
        {
            "observations": [
                {
                    "observation_type": "visible_text",
                    "text_seen": "7200",
                    "evidence_text": "7200 mm",
                }
            ]
        }
    )
}


def _measure(tmp_path: Path, *, workers: int, repeats: int = 5) -> dict:
    project = project_multi_conflict(tmp_path)
    timings: dict[str, list[float]] = {}
    fingerprints = []
    for i in range(repeats):
        provider = InstrumentedMockProvider(responses=RESPONSES)
        # All repeats share the same run identity/database, so repeats 2..N are
        # warm durable-reuse passes (not cold passes). The determinism check is
        # that the content fingerprint is identical across repeats either way.
        report = run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=provider,
            max_workers=workers, env=ENV,
        )
        fingerprints.append(report.content_fingerprint)
        for stage, ms in report.timings_ms.items():
            timings.setdefault(stage, []).append(ms)
    project.db.close()
    out = {
        "workers": workers,
        "repeats": repeats,
        "deterministic": len(set(fingerprints)) == 1,
        "fingerprint": fingerprints[0],
        "stages_ms": {
            stage: {
                "mean": round(statistics.mean(values), 3),
                "min": round(min(values), 3),
                "max": round(max(values), 3),
            }
            for stage, values in sorted(timings.items())
        },
    }
    return out


def main(argv: list[str]) -> int:
    out_path = Path(argv[1]) if len(argv) > 1 else Path(
        "snapshots/phase7/v2-performance.json"
    )
    snapshot: dict = {
        "phase": 7,
        "note": (
            "Synthetic drawings only; deterministic mock provider; no network. "
            "Stage timings are wall-clock for one DEV-runtime pass."
        ),
        "collection": "phase6/multi_conflict (3 related sheets, real PyMuPDF)",
        "sequential": {},
        "bounded_parallelism": {},
    }
    with tempfile.TemporaryDirectory(prefix="v2-phase7-bench-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        snapshot["sequential"] = _measure(base / "seq", workers=1)
        snapshot["bounded_parallelism"] = _measure(base / "par", workers=4)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    started = time.perf_counter()
    raise SystemExit(main(sys.argv))
