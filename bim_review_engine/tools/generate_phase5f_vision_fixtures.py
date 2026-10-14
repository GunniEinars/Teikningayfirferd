r"""Generate the frozen Phase 5F vision-qualification inspection artifacts.

Writes (all non-confidential, synthetic):

* ``snapshots/phase5f/phase5f-vision-qualification.json`` — the answer-bearing
  manifest (fixture count, categories, per-case ground truth, leak terms) plus
  the bounded live plan and the metric definitions;
* ``snapshots/phase5f/fixtures/<case_id>__<n>.png`` — one rendered image per
  fixture side, so a reviewer can inspect what the model would actually see.

Ground truth is written to this snapshot only; it is never placed in a model
request (the harness's leak guard enforces this at run time).

Usage (PowerShell, from the bim_review_engine directory):
    python tools/generate_phase5f_vision_fixtures.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow running as a plain script from the engine directory.
_ENGINE_DIR = Path(__file__).resolve().parent.parent
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from bim_engine import vision_qualification as vq

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "snapshots" / "phase5f"
FIXTURE_DIR = OUT_DIR / "fixtures"


def main() -> int:
    cases = vq.vision_qualification_cases()
    vq.audit_all(cases)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

    written: list[str] = []
    for case in cases:
        for idx, image in enumerate(case.images):
            name = f"{case.case_id}__{idx}.png"
            (FIXTURE_DIR / name).write_bytes(image.data)
            written.append(name)

    payload = {
        "qualification_id": vq.VISION_QUALIFICATION_ID,
        "version": vq.VISION_QUALIFICATION_VERSION,
        "confidential": False,
        "model_name": vq.LIVE_MODEL_NAME,
        "model_id": vq.LIVE_MODEL_ID,
        "plan": vq.vision_qualification_plan(),
        "metrics": [{"key": d.key, "source": d.source} for d in vq.vision_metric_definitions()],
        "manifest": vq.manifest(cases),
        "fixtures_written": written,
    }
    out = OUT_DIR / "phase5f-vision-qualification.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"wrote {out} ({out.stat().st_size} bytes)")
    print(f"wrote {len(written)} fixture images to {FIXTURE_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
