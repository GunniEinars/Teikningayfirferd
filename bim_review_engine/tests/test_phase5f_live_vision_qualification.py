"""Phase 5F — bounded live DeepSeek vision qualification (opt-in, NOT run here).

This test is the *executable form* of :func:`vision_qualification_plan`. It is
deliberately skipped unless BOTH conditions hold:

* ``BIM_LIVE_VISION_QUALIFICATION=1`` is set by an operator, and
* a ``DEEPSEEK_API_KEY`` credential is configured.

Until an operator sets that flag, this file performs **no** network call and the
Phase 5F preparation is complete without fresh live execution. The run is bounded
by a frozen fixture count, a maximum request count and a maximum spend; the
provider's own authorization and evidence validation are never weakened.

Proposed plan (see :func:`bim_engine.vision_qualification.vision_qualification_plan`):

* model ``deepseek-flash`` (DeepSeek V4.1 Flash);
* frozen fixtures: ``DEFAULT_MAX_API_REQUESTS`` = one request per fixture;
* maximum spend: ``DEFAULT_MAX_COST_USD``; no automatic expansion;
* all inputs are synthetic and non-confidential;
* ground truth lives only in ``BenchmarkCase.expected`` and is never prompted.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from bim_engine import vision
from bim_engine import vision_qualification as vq
from bim_engine.benchmark import export_report, run_benchmark

pytestmark = pytest.mark.skipif(
    os.environ.get("BIM_LIVE_VISION_QUALIFICATION") != "1",
    reason="live vision qualification is opt-in (set BIM_LIVE_VISION_QUALIFICATION=1)",
)


def test_live_vision_qualification_is_bounded(tmp_path):
    if not os.environ.get("DEEPSEEK_API_KEY"):
        pytest.skip("no credential configured")

    cases = vq.vision_qualification_cases()
    vq.audit_all(cases)  # integrity gate: refuse to run a leaking fixture

    plan = vq.vision_qualification_plan()
    provider = vision.DeepSeekVisionProvider(
        api_key=os.environ.get("DEEPSEEK_API_KEY"),
        authorized=True,
        thinking=False,
        json_mode=True,
        max_output_tokens=1024,
        image_detail="high",
        max_retries=1,
    )

    report = run_benchmark(
        cases,
        provider,
        mode="live",
        max_requests=plan["max_api_requests"],
        max_cost=plan["max_cost_usd"],
    )

    reports = Path(__file__).resolve().parents[1] / "data" / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    export_report(report, reports / "phase5f_live_vision.json")

    metrics = report.metrics()["totals"]
    print("\n=== LIVE VISION QUALIFICATION ===")
    print(json.dumps({
        "requests": report.requests,
        "fixtures": plan["frozen_fixture_count"],
        "spend_usd": metrics["cost"],
        "correct": metrics["correct"],
        "false_positive": metrics["false_positive"],
        "false_negative": metrics["false_negative"],
        "schema_valid": metrics["schema_valid"],
        "uncertain": metrics["uncertain"],
        "mean_latency_ms": metrics["mean_latency_ms"],
    }, ensure_ascii=False, indent=2))

    # The only hard gate is structural: every completed request must return
    # schema-valid JSON. Accuracy is judged from the printed metrics, not a
    # brittle assertion, so honest abstentions are never scored as failures.
    assert report.requests == len(cases)
    assert metrics["schema_valid"] == report.requests
