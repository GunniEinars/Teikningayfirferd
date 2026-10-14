"""V2 Phase 5 — generate the offline A/B qualification artifact.

Runs every synthetic fixture through the V1 baseline and the V2 orchestrator on
the same source drawings and writes a **deterministic, offline** artifact to
``snapshots/phase5/v2-ab-qualification.json`` (no timing, no provider, no
production data). Re-running the tool reproduces the artifact byte-for-byte.

Usage (from ``bim_review_engine``)::

    python tools/phase5_v2_ab.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
ENGINE = REPO / "bim_review_engine"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from bim_engine.v2_lifecycle import V2RunBoundary  # noqa: E402
from bim_engine.v2_provider_boundary import (  # noqa: E402
    plan_provider_dispatch,
)
from bim_engine.v2_qualification import (  # noqa: E402
    compare_outcomes,
    measure_determinism,
    run_v1_engineering_analysis,
    run_v2_engineering_analysis,
)
from bim_engine.vision import (  # noqa: E402
    PROVIDER_NULL,
    VisionConfig,
)
from tests import _v2_phase5_fixtures as fx  # noqa: E402

ARTIFACT = REPO / "snapshots" / "phase5" / "v2-ab-qualification.json"


def build_artifact() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="phase5-ab-"))
    cases = []
    regressions: list[str] = []
    divergences: list[str] = []
    improvements = 0
    matches = 0
    divergence_names = set(fx.DIVERGENCE_NAMES)
    builders = list(fx.ALL_PROJECTS) + list(fx.DIVERGENCE_PROJECTS)
    for builder in builders:
        project = builder(tmp)
        v1 = run_v1_engineering_analysis(project.db, project.config, project.run_id)
        v2, execution = run_v2_engineering_analysis(project.db, project.run_id)
        comparison = compare_outcomes(project.name, project.truth, v1, v2)
        determinism = measure_determinism(project.db, project.run_id, repeats=3)
        boundary = V2RunBoundary(project.db, project.run_id)
        checkpoint = boundary.checkpoint(execution)
        provider = plan_provider_dispatch(
            execution,
            VisionConfig(provider=PROVIDER_NULL, model="deepseek-v4.1-flash"),
        )
        verdict = comparison.verdict()
        if verdict.startswith("regress"):
            if project.name in divergence_names:
                divergences.append(project.name)
            else:
                regressions.append(project.name)
        elif verdict.startswith("improve"):
            improvements += 1
        else:
            matches += 1
        payload = comparison.to_dict()
        # Timing is telemetry, not part of the deterministic artifact.
        for key in ("v1", "v2"):
            payload[key].pop("duration_ms", None)
        cases.append(
            {
                "case": project.name,
                "verdict": verdict,
                "documented_divergence": project.name in divergence_names,
                "metrics": payload["metrics"],
                "ground_truth": payload["ground_truth"],
                "v1_finding_count": len(v1.findings),
                "v2_finding_count": len(v2.findings),
                "v1_has_coverage_ledger": comparison.v1_has_coverage_ledger,
                "v2_has_coverage_ledger": comparison.v2_has_coverage_ledger,
                "v2_open_question_origins": list(v2.open_question_origins),
                "v2_necessary_follow_ups": v2.necessary_follow_ups,
                "v2_unnecessary_follow_ups": v2.unnecessary_follow_ups,
                "determinism_identical": determinism["identical"],
                "checkpoint_status": checkpoint.status,
                "checkpoint_provider_requests": checkpoint.provider_requests,
                "provider_dispatch_plans": len(provider.plans),
                "provider_dispatch_allowed": any(
                    p.dispatch_allowed for p in provider.plans
                ),
            }
        )
    return {
        "artifact": "v2-phase5-ab-qualification",
        "harness_version": "1.0.0",
        "offline": True,
        "provider_requests": 0,
        "live_provider_calls": 0,
        "fixture_count": len(builders),
        "case_count": len(cases),
        "regression_cases": sorted(regressions),
        "expected_divergences": sorted(divergence_names),
        "divergence_cases": sorted(divergences),
        "improve_count": improvements,
        "match_count": matches,
        "recall_parity_all_cases": all(
            c["metrics"]["recall_v2"] >= c["metrics"]["recall_v1"] for c in cases
        ),
        "recall_parity_excluding_documented_divergences": all(
            c["metrics"]["recall_v2"] >= c["metrics"]["recall_v1"]
            for c in cases if not c["documented_divergence"]
        ),
        "no_false_positive_regression_all_cases": all(
            c["metrics"]["false_positives_v2"] <= c["metrics"]["false_positives_v1"]
            for c in cases
        ),
        "determinism_all_cases": all(c["determinism_identical"] for c in cases),
        "cases": cases,
    }


def main() -> int:
    artifact = build_artifact()
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(
        json.dumps(artifact, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {ARTIFACT}")
    print(
        f"cases={artifact['case_count']} regressions={artifact['regression_cases']} "
        f"divergences={artifact['divergence_cases']} "
        f"parity_ex_divergence={artifact['recall_parity_excluding_documented_divergences']} "
        f"determinism={artifact['determinism_all_cases']} "
        f"provider_requests={artifact['provider_requests']}"
    )
    return 0 if not artifact["regression_cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
