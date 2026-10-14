"""Phase 6D — live DeepSeek model→deterministic comparison acceptance (opt-in).

Runs the **actual analysis pipeline** over the synthetic, non-confidential
two-sheet set (``data/phase6d/phase6d_comparison_synth``) with a *live* DeepSeek
vision provider, then records exactly what the model read and how the
deterministic comparison engine judged it.

This is deliberately bounded and only ever uses the synthetic fixture: it never
touches a real/confidential drawing. The owner must explicitly authorize the
live call by setting ``BIM_PHASE6D_LIVE=1`` and providing ``DEEPSEEK_API_KEY``.

    $env:BIM_PHASE6D_LIVE = "1"
    python -m tools.phase6d_live_comparison_acceptance

Evidence (raw model status, persisted observations, comparison rows and usage) is
written to ``data/phase6d/evidence/`` as JSON. The credential value is never
recorded.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data" / "phase6d"))

import phase6d_comparison_synth as FX  # noqa: E402

from bim_engine.constants import (  # noqa: E402
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
    VTASK_PAGE_OVERVIEW,
)
from bim_engine.vision import VisionConfig  # noqa: E402
from bim_engine.visual_controller import VisualController  # noqa: E402
from bim_engine.visual_planning import VisualBudget  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def main() -> int:
    if os.environ.get("BIM_PHASE6D_LIVE") != "1":
        print("opt-in required: set BIM_PHASE6D_LIVE=1 (synthetic non-confidential scope)")
        return 2
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("DEEPSEEK_API_KEY is not configured in the environment")
        return 2

    scratch = Path(tempfile.mkdtemp(prefix="p6d_live_"))
    cfg, db, run_id, det = FX.build_and_extract(scratch)
    # Bounded task cap: keeps the acceptance run cheap while remaining a genuine
    # live call. It is NOT a financial gate; the mission forbids those.
    budget = VisualBudget(max_tasks=24)

    vcfg = VisionConfig(
        provider="deepseek",
        model="deepseek-flash",
        authorized=True,
        collection_authorized=True,
        dpi=150.0,
        max_pixels=8_000_000,
        # Use the engine's per-task output budgets (12288 overview / 8192
        # comparison & extraction). Setting these too low truncates the model's
        # JSON answer (finish_reason=length) and is the concrete cause of an
        # otherwise-successful task being reported as incomplete.
        max_output_tokens=None,
        timeout_s=150.0,
        max_retries=1,
        json_mode=True,
        adaptive_tiling=False,
    )
    vc = VisualController(db, cfg, vision_config=vcfg)
    outcome = vc.run(run_id, phase="full", budget=budget, allow_unbounded=False)

    vrid = outcome.visual_run_id
    obs = [dict(r) for r in db.conn.execute(
        "SELECT observation_type, comparison_type, comparison_role, element_identifier, "
        "property_name, text_seen, unit, validation_status, page_uid "
        "FROM visual_observations WHERE visual_run_id = ?", (vrid,))]
    comps = [dict(r) for r in db.conn.execute(
        "SELECT comparison_type, deterministic_outcome, disagreement_status, "
        "comparison_state, source_observation_id, target_observation_id, "
        "deterministic_json FROM visual_comparisons WHERE visual_run_id = ?", (vrid,))]
    usage = vc.store.usage_totals(vrid)
    kinds = vc.store.task_kind_counts(vrid)
    evidence = {
        "phase": "6D-live-comparison",
        "captured_at": _now(),
        "run_id": run_id,
        "visual_run_id": vrid,
        "provider": outcome.provider,
        "model": outcome.model,
        "is_live": outcome.is_live,
        "status": outcome.status,
        "detection": det,
        "task_kinds": kinds,
        "task_states": vc.store.task_counts(vrid),
        "coverage": outcome.coverage,
        "observations": obs,
        "comparisons": comps,
        "usage": usage,
    }
    out_dir = ROOT / "data" / "phase6d" / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"live_comparison_{_now()}.json"
    out_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": outcome.status,
        "visual_run_id": vrid,
        "task_kinds": kinds,
        "observations": len(obs),
        "comparisons": [(c["comparison_type"], c["deterministic_outcome"]) for c in comps],
        "usage": usage,
        "evidence": str(out_path),
    }, ensure_ascii=False, indent=2))
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
