"""V2 Phase 6 — generate the expanded offline A/B qualification artifact.

Runs every synthetic fixture (Phase 5 + Phase 6) through the V1 baseline and the
V2 orchestrator on identical source drawings, exercises the deterministic-mock
provider boundary and the durable lifecycle, and writes a **deterministic,
offline** artifact to ``snapshots/phase6/v2-ab-qualification.json`` (no timing, no
live provider, no production data).

Usage (from ``bim_review_engine``)::

    python tools/phase6_v2_ab.py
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

from bim_engine.orchestrator import orchestrate  # noqa: E402
from bim_engine.v2_durable import V2DurableRun  # noqa: E402
from bim_engine.v2_provider_integration import (  # noqa: E402
    dispatch_provider_requests,
)
from bim_engine.v2_provider_boundary import plan_provider_dispatch  # noqa: E402
from bim_engine.v2_qualification import (  # noqa: E402
    compare_outcomes,
    measure_determinism,
    run_v1_engineering_analysis,
    run_v2_engineering_analysis,
)
from bim_engine.vision import ImageInput, ScriptedVisionProvider  # noqa: E402
from bim_engine.visual_schema import ValidationContext  # noqa: E402
from tests import _v2_phase5_fixtures as p5  # noqa: E402
from tests import _v2_phase6_fixtures as p6  # noqa: E402

ARTIFACT = REPO / "snapshots" / "phase6" / "v2-ab-qualification.json"

MOCK_BODY = json.dumps(
    {
        "observations": [
            {
                "observation_type": "visible_text",
                "text_seen": "7500",
                "evidence_text": "7500 mm malikvardi",
            }
        ]
    }
)

#: Gaps that require a *new* Engineering Skill rather than better perception.
SKILL_GAPS: dict[str, str] = {}
#: Gaps that require better visual interpretation (perception), not a new skill.
VISUAL_GAPS = {"visual_only_conflict"}


def _detected_by(truth_count: int, recall_v1: float, recall_v2: float) -> str:
    if truth_count == 0:
        return "nothing_planted"
    full_v1 = recall_v1 >= 1.0
    full_v2 = recall_v2 >= 1.0
    if full_v1 and full_v2:
        return "both"
    if full_v2 and not full_v1:
        return "v2_only"
    if full_v1 and not full_v2:
        return "v1_only"
    if recall_v1 > 0.0 or recall_v2 > 0.0:
        return "partial"
    return "neither"


def build_artifact() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="phase6-ab-"))
    cases = []
    regressions: list[str] = []
    divergences: list[str] = []
    gaps: list[str] = []
    builders = (
        [(m, "phase6") for m in p6.ALL_PROJECTS]
        + [(m, "phase5") for m in p5.ALL_PROJECTS]
        + [(m, "phase5") for m in p5.DIVERGENCE_PROJECTS]
    )
    divergence_names = set(p5.DIVERGENCE_NAMES)
    for builder, phase in builders:
        project = builder(tmp)
        v1 = run_v1_engineering_analysis(project.db, project.config, project.run_id)
        v2, execution = run_v2_engineering_analysis(project.db, project.run_id)
        comparison = compare_outcomes(project.name, project.truth, v1, v2)
        determinism = measure_determinism(project.db, project.run_id, repeats=3)
        verdict = comparison.verdict()
        truth_count = len(project.truth.discrepancies)
        detected_by = _detected_by(truth_count, comparison.recall_v1, comparison.recall_v2)
        if verdict.startswith("regress"):
            if project.name in divergence_names:
                divergences.append(project.name)
            else:
                regressions.append(project.name)
        if detected_by == "neither" and truth_count:
            gaps.append(project.name)
        payload = comparison.to_dict()
        for key in ("v1", "v2"):
            payload[key].pop("duration_ms", None)
        cases.append(
            {
                "case": project.name,
                "phase": phase,
                "verdict": verdict,
                "detected_by": detected_by,
                "documented_divergence": project.name in divergence_names,
                "requires_new_skill": project.name in SKILL_GAPS,
                "requires_visual_interpretation": project.name in VISUAL_GAPS,
                "metrics": payload["metrics"],
                "ground_truth": payload["ground_truth"],
                "v1_finding_count": len(v1.findings),
                "v2_finding_count": len(v2.findings),
                "v2_open_question_origins": list(v2.open_question_origins),
                "v2_necessary_follow_ups": v2.necessary_follow_ups,
                "v2_unnecessary_follow_ups": v2.unnecessary_follow_ups,
                "determinism_identical": determinism["identical"],
            }
        )

    provider = _provider_smoke(tmp)
    durable = _durable_smoke(tmp)
    return {
        "artifact": "v2-phase6-ab-qualification",
        "harness_version": "1.0.0",
        "offline": True,
        "provider_requests": 0,
        "live_provider_calls": 0,
        "fixture_count": len(builders),
        "case_count": len(cases),
        "regression_cases": sorted(regressions),
        "divergence_cases": sorted(divergences),
        "gap_cases": sorted(gaps),
        "skill_gap_cases": sorted(SKILL_GAPS),
        "visual_interpretation_gap_cases": sorted(VISUAL_GAPS),
        "recall_parity_excluding_documented_divergences": all(
            c["metrics"]["recall_v2"] >= c["metrics"]["recall_v1"]
            for c in cases if not c["documented_divergence"]
        ),
        "no_false_positive_regression_all_cases": all(
            c["metrics"]["false_positives_v2"] <= c["metrics"]["false_positives_v1"]
            for c in cases
        ),
        "determinism_all_cases": all(c["determinism_identical"] for c in cases),
        "provider_integration": provider,
        "durable_lifecycle": durable,
        "cases": cases,
    }


def _provider_smoke(tmp: Path) -> dict:
    """Exercise the deterministic-mock provider boundary end to end (no live call)."""
    project = p6.project_visual_only_conflict(tmp)
    execution = orchestrate(project.db, project.run_id)
    provider = ScriptedVisionProvider(
        responses={"native_evidence_incomplete": MOCK_BODY}, authorized=True
    )
    durable = V2DurableRun(project.db, project.run_id)
    durable.plan(
        plan_digest=execution.plan_digest,
        snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version,
        requirements=[],
    )
    necessary = [f for f in execution.follow_up if f.necessary]
    question_page = {
        str(q.get("question_id")): q.get("page_uid") for q in execution.questions
    }
    page_by_region = {f.region_key: question_page.get(f.question_id) for f in necessary}
    contexts = {
        (p or ""): ValidationContext(page_uid=p or "") for p in page_by_region.values()
    }
    images = {
        f.region_key: [ImageInput(
            media_type="image/png", data=b"mock", label=f.region_key,
            page_uid=page_by_region[f.region_key] or f.region_key,
        )]
        for f in necessary
    }
    first = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    second = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    return {
        "necessary_regions": len(necessary),
        "first_dispatched": first.dispatched,
        "first_reused_canonical": first.reused_canonical,
        "second_dispatched": second.dispatched,
        "second_reused_durable": second.reused_durable,
        "no_duplicate_billing": second.dispatched == 0,
        "live": False,
    }


def _durable_smoke(tmp: Path) -> dict:
    project = p6.project_multi_conflict(tmp)
    execution = orchestrate(project.db, project.run_id)
    durable = V2DurableRun(project.db, project.run_id)
    inserted = durable.plan(
        plan_digest=execution.plan_digest,
        snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version,
        requirements=[(0, r) for r in execution.orchestration.requirements],
    )
    replan = durable.plan(
        plan_digest=execution.plan_digest,
        snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version,
        requirements=[(0, r) for r in execution.orchestration.requirements],
    )
    committed = 0
    while True:
        task = durable.next_pending()
        if task is None:
            break
        durable.claim(task.requirement_id)
        durable.commit(task.requirement_id, {"requirement_id": task.requirement_id})
        committed += 1
    return {
        "requirements": len(execution.orchestration.requirements),
        "inserted": inserted,
        "idempotent_replan_inserted": replan,
        "committed": committed,
        "coverage_complete": all(c["satisfied"] for c in durable.coverage()),
        "content_fingerprint": durable.content_fingerprint(),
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
        f"divergences={artifact['divergence_cases']} gaps={artifact['gap_cases']} "
        f"determinism={artifact['determinism_all_cases']} "
        f"provider_no_dup={artifact['provider_integration']['no_duplicate_billing']}"
    )
    return 0 if not artifact["regression_cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
