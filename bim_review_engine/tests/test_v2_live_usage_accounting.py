"""V2 live usage accounting — the run summary must span every executed pass.

The second real five-drawing DEV run (``run-20261016-230504-e2e84f59``) made five
real DeepSeek requests in its overview pass, but the run summary reported **zero**
external requests: the summary (and the review contract) read only the *final*
(localized-escalation) pass, and every overview read had been durably reused, so
that pass made no new request.

These offline tests pin the corrected semantics, all against the production
functions (``_provider_usage_and_cost`` / ``aggregate_run_accounting``) and, for
the end-to-end case, the real runtime + live-shaped provider:

* A. new requests in pass one, durable reuses in pass two;
* B. new requests in both passes;
* C. a failed / incomplete second pass is still accounted honestly;
* D. a fully reused run reports zero new paid requests;
* E. measured provider cost is reported distinctly from the conservative estimate.

A reused provider response replays the *original* read's usage mapping, so it must
never be counted as newly billable and the first pass's cost must never be
multiplied. No network call is made: the live-shaped mock declares ``is_live`` but
never touches the network.
"""

from __future__ import annotations

import json
import tempfile

import pytest

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevReport,
    _provider_usage_and_cost,
    aggregate_run_accounting,
    pilot_content_fingerprint,
    run_v2_dev_analysis,
)
from bim_engine.v2_live_pilot import LivePilotAuthorization
from bim_engine.v2_provider_integration import (
    DispatchOutcome,
    ProviderIntegrationReport,
    ProviderTask,
)
from bim_engine.vision import VisionConfig
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

# A valid, self-describing observation body (the scanned sheet's readability gap).
BODY = json.dumps(
    {
        "observations": [
            {
                "observation_type": "visible_text",
                "text_seen": "9500",
                "evidence_text": "9500 printed on the sheet",
                "confidence": "high",
            }
        ]
    }
)


# ---------------------------------------------------------------------------
# Production report builders (no network, deterministic)
# ---------------------------------------------------------------------------


def _task() -> ProviderTask:
    return ProviderTask(
        request_fingerprint="fp-1",
        question_id="q-1",
        region_key="region-1",
        origin="native_evidence_incomplete",
        page_uid="page-1",
        task_kind="follow_up_inspection",
        provider=PROVIDER_DEEPSEEK,
        model="deepseek-flash",
        prompt_version="prompt",
        response_schema_version="schema",
        thinking=False,
        reasoning_effort=None,
        max_output_tokens=4096,
        system_prompt="",
        user_prompt="",
    )


def _outcome(*, usage, provider_called: bool, status: str = "dispatched") -> DispatchOutcome:
    return DispatchOutcome(
        task=_task(),
        status=status,
        observations=(),
        method=None,
        errors=(),
        usage=usage,
        provider_called=provider_called,
    )


def _provider_report(
    outcomes,
    *,
    live_requests: int,
    reused_durable: int = 0,
    reused_content: int = 0,
    reused_canonical: int = 0,
) -> ProviderIntegrationReport:
    return ProviderIntegrationReport(
        integration_version="test",
        outcomes=tuple(outcomes),
        dispatched=sum(1 for o in outcomes if o.status == "dispatched"),
        reused_canonical=reused_canonical,
        reused_durable=reused_durable,
        malformed=0,
        unusable=0,
        truncated_salvaged=0,
        provider_requests=sum(1 for o in outcomes if o.status == "dispatched"),
        live=True,
        live_requests=live_requests,
        reused_content=reused_content,
    )


_MEASURED = {
    "input_tokens": 1000,
    "output_tokens": 500,
    "total_tokens": 1500,
    "images": 1,
    "cost_estimate": 0.001,
}


def _dev_report(
    provider_usage,
    *,
    live_requests: int,
    reused_durable: int = 0,
    provider_outcomes=None,
    provider_requests: int = 0,
    provider_live: bool = True,
) -> V2DevReport:
    """A real ``V2DevReport`` carrying one pass's usage accounting."""
    usage = dict(provider_usage)
    if provider_outcomes is None:
        provider_outcomes = {}
        if live_requests:
            provider_outcomes["dispatched"] = live_requests
        if reused_durable:
            provider_outcomes["reused_durable_result"] = reused_durable
    return V2DevReport(
        run_id="run-x",
        dev_version="test",
        lifecycle_version="test",
        snapshot_id="snap",
        plan_digest="plan",
        execution_status="completed",
        engineering_complete=False,
        suspended=False,
        coverage=(),
        open_questions=(),
        necessary_follow_ups=0,
        unnecessary_follow_ups=0,
        required_regions=0,
        rendered_regions=0,
        unrenderable_regions=(),
        provider_requests=provider_requests,
        provider_outcomes=provider_outcomes,
        provider_telemetry={},
        provider_live=provider_live,
        live_requests=live_requests,
        provider_usage=usage,
    )


# ---------------------------------------------------------------------------
# A. New requests in pass one, durable reuses in pass two
# ---------------------------------------------------------------------------


def test_double_counting_guard_a_reused_usage_mapping_is_never_measured():
    """A reused outcome replays the original read's usage; it is not measured."""
    original = _MEASURED
    reused = _provider_report(
        [_outcome(usage=original, provider_called=False, status="reused_durable_result")],
        live_requests=0,
        reused_durable=1,
    )
    usage, cost = _provider_usage_and_cost(reused, "deepseek-flash")
    assert usage["measured_outcomes"] == 0, usage
    assert usage["input_tokens"] == 0 and usage["output_tokens"] == 0, usage
    assert cost is None, "a pure-reuse pass never prices a replayed read"


def test_pass_one_new_requests_plus_pass_two_reuse_is_summed():
    first = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True) for _ in range(5)],
        live_requests=5,
    )
    # Pass two re-proposes the same five regions; each is durably reused (the
    # provider is not called) and its outcome carries the *original* usage copy.
    second = _provider_report(
        [
            _outcome(usage=_MEASURED, provider_called=False,
                     status="reused_durable_result")
            for _ in range(5)
        ],
        live_requests=0,
        reused_durable=5,
    )
    reports = [
        _dev_report(_provider_usage_and_cost(first, "deepseek-flash")[0], live_requests=5),
        _dev_report(
            _provider_usage_and_cost(second, "deepseek-flash")[0],
            live_requests=0, reused_durable=5,
        ),
    ]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    assert account["live_requests"] == 5
    assert account["provider_usage"]["external_requests"] == 5
    assert account["provider_usage"]["reused_durable"] == 5
    # Tokens/image counts come from pass one only — the reuse never doubles them.
    assert account["provider_usage"]["input_tokens"] == 5000
    assert account["provider_usage"]["output_tokens"] == 2500
    assert account["provider_usage"]["images"] == 5
    assert account["provider_usage"]["measured_outcomes"] == 5
    assert account["measured_cost_usd"] == pytest.approx(0.005)
    assert account["passes"] == 2


# ---------------------------------------------------------------------------
# B. New requests in both passes
# ---------------------------------------------------------------------------


def test_new_requests_in_both_passes_are_summed():
    first = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True) for _ in range(5)],
        live_requests=5,
    )
    second = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True) for _ in range(3)],
        live_requests=3,
    )
    reports = [
        _dev_report(_provider_usage_and_cost(first, "deepseek-flash")[0], live_requests=5),
        _dev_report(_provider_usage_and_cost(second, "deepseek-flash")[0], live_requests=3),
    ]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    assert account["live_requests"] == 8
    assert account["provider_usage"]["external_requests"] == 8
    assert account["provider_usage"]["input_tokens"] == 8000
    assert account["provider_usage"]["measured_outcomes"] == 8
    assert account["provider_outcomes"]["dispatched"] == 8


# ---------------------------------------------------------------------------
# C. Provider failures or an incomplete second pass
# ---------------------------------------------------------------------------


def test_failed_second_pass_is_still_accounted_and_never_under_counted():
    first = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True) for _ in range(5)],
        live_requests=5,
    )
    # A paid attempt whose response was unusable: the request happened (and was
    # billed) but produced no measured observation.
    second = _provider_report(
        [_outcome(usage={}, provider_called=True, status="unusable_response")],
        live_requests=1,
    )
    reports = [
        _dev_report(_provider_usage_and_cost(first, "deepseek-flash")[0], live_requests=5),
        _dev_report(_provider_usage_and_cost(second, "deepseek-flash")[0], live_requests=1),
    ]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    # The attempted external request is counted even though it measured nothing.
    assert account["live_requests"] == 6
    assert account["provider_usage"]["input_tokens"] == 5000


def test_missing_or_aborted_second_pass_does_not_lose_first_pass_requests():
    first = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True)],
        live_requests=5,
    )
    reports = [
        _dev_report(_provider_usage_and_cost(first, "deepseek-flash")[0], live_requests=5),
        None,  # an aborted second pass contributed no report
    ]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    assert account["live_requests"] == 5
    assert account["passes"] == 1


def test_non_live_run_reports_empty_usage_and_no_cost():
    reports = [_dev_report({}, live_requests=0, provider_live=False)]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    assert account["provider_live"] is False
    assert account["provider_usage"] == {}
    assert account["estimated_cost_usd"] is None
    assert account["measured_cost_usd"] is None


# ---------------------------------------------------------------------------
# D. Fully reused runs with zero new paid requests
# ---------------------------------------------------------------------------


def test_fully_reused_run_reports_zero_new_paid_requests():
    reused = _provider_report(
        [
            _outcome(usage=_MEASURED, provider_called=False,
                     status="reused_durable_result")
            for _ in range(5)
        ],
        live_requests=0,
        reused_durable=5,
    )
    usage = _provider_usage_and_cost(reused, "deepseek-flash")[0]
    reports = [_dev_report(usage, live_requests=0, reused_durable=5)]
    account = aggregate_run_accounting(reports, model="deepseek-flash")
    assert account["live_requests"] == 0
    assert account["provider_usage"]["external_requests"] == 0
    assert account["provider_usage"]["reused_durable"] == 5
    assert account["provider_usage"]["input_tokens"] == 0
    assert account["estimated_cost_usd"] is None
    assert account["measured_cost_usd"] is None


# ---------------------------------------------------------------------------
# E. Measured provider cost versus the conservative estimate
# ---------------------------------------------------------------------------


def test_measured_and_conservative_costs_are_reported_distinctly():
    report = _provider_report(
        [_outcome(usage=_MEASURED, provider_called=True)],
        live_requests=1,
    )
    usage, estimated = _provider_usage_and_cost(report, "deepseek-flash")
    # Measured: the provider's own cost for these tokens.
    assert usage["measured_cost_usd"] == pytest.approx(0.001)
    # Estimated: a peak, all-cache-miss upper bound over the same tokens
    # (1000 pt input * $0.30/1M + 500 pt output * $1.20/1M) -> 0.0009.
    assert estimated == pytest.approx(0.0009)
    assert usage["cost_basis"]["note"].startswith("peak, all-cache-miss")
    assert estimated == pytest.approx(
        1000 / 1000.0 * 0.0003 + 500 / 1000.0 * 0.0012
    )
    account = aggregate_run_accounting(
        [_dev_report(usage, live_requests=1)], model="deepseek-flash"
    )
    assert account["measured_cost_usd"] == pytest.approx(0.001)
    assert account["estimated_cost_usd"] == pytest.approx(0.0009)
    assert account["provider_usage"]["measured_cost_usd"] == pytest.approx(0.001)


def test_measured_read_without_token_detail_prices_to_zero_like_before():
    """A measured external read with no provider token detail stays priced at 0.0.

    This preserves the pre-existing single-pass semantics (the estimate is a
    ``0.0`` bound with its cost basis, never ``None``, when a read was measured but
    reported no token counts).
    """
    report = _provider_report(
        [_outcome(usage={"images": 1}, provider_called=True)],
        live_requests=1,
    )
    usage, estimated = _provider_usage_and_cost(report, "deepseek-flash")
    assert usage["measured_outcomes"] == 1
    assert usage["input_tokens"] == 0 and usage["output_tokens"] == 0
    assert estimated == 0.0
    assert usage["cost_basis"]["note"].startswith("peak, all-cache-miss")


# ---------------------------------------------------------------------------
# End-to-end: the real runtime, a live-shaped provider, two passes
# ---------------------------------------------------------------------------


class LiveMockProvider(InstrumentedMockProvider):
    """A declared-live mock that never performs network I/O."""

    kind = PROVIDER_DEEPSEEK
    name = "v2_live_usage_mock"
    is_live = True
    requires_authorization = True

    def __init__(self, responses=None):
        super().__init__(responses or {}, model="deepseek-flash", authorized=True)
        self.analyze_calls = 0

    def analyze(self, request):
        self.analyze_calls += 1
        return super().analyze(request)


def _live_config() -> VisionConfig:
    return VisionConfig(
        provider=PROVIDER_DEEPSEEK,
        model="deepseek-flash",
        authorized=True,
        collection_authorized=True,
        thinking=False,
        max_output_tokens=4096,
    )


def _unresolved_dimension_project(tmp_path):
    """One sheet whose only dimension is located but unassociated (no axes).

    This is the real run's shape: the page keeps an unresolved
    ``dimensions_not_comparable`` reading gap across passes, so the second pass
    re-proposes the region and durably reuses the committed read (no new request).
    """
    from tests._pdf_fixture import drawing_pdf, run_pdf_run

    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(
                p, number="90071-AR-902-30000-1-00-A41", axes=False,
                dimensions=((300.0, "7200"),),
            )
        },
    )


def _fingerprint(db, run_id) -> str:
    collection = build_collection_model(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=collection)
    return pilot_content_fingerprint(snapshot)


def test_two_pass_run_summary_reports_the_first_pass_requests_end_to_end(tmp_path):
    """The exact second-real-run shape: pass one reads, pass two reuses only.

    Before the fix the run summary reported ``external_requests == 0`` (the final
    pass alone); the aggregation must report the first pass's genuine requests and
    the second pass's durable reuse separately.
    """
    db, config, run_id, _mapping = _unresolved_dimension_project(tmp_path)
    body = json.dumps(
        {
            "observations": [
                {
                    "observation_type": "dimension",
                    "text_seen": "7200",
                    "image_x": 10,
                    "image_y": 10,
                    "evidence_text": "7200",
                    "confidence": "high",
                }
            ]
        }
    )
    authorization = LivePilotAuthorization(
        pilot_id="usage-e2e", content_fingerprint=_fingerprint(db, run_id),
        max_requests=None,
    )
    first_provider = LiveMockProvider(
        responses={"dimensions_not_comparable": body, "follow_up_inspection": body}
    )
    first = run_v2_dev_analysis(
        db, config, run_id, provider=first_provider,
        live_authorization=authorization, dispatch_vision_config=_live_config(), env=DEV,
    )
    assert first.live_requests == 1

    second_provider = LiveMockProvider(
        responses={"dimensions_not_comparable": body, "follow_up_inspection": body}
    )
    second = run_v2_dev_analysis(
        db, config, run_id, provider=second_provider,
        live_authorization=authorization, dispatch_vision_config=_live_config(), env=DEV,
    )
    # The second pass is a pure replay: no new external request, one durable reuse.
    assert second_provider.analyze_calls == 0
    assert second.live_requests == 0
    assert second.provider_usage.get("external_requests", 0) == 0
    assert second.provider_usage.get("reused_durable") == 1

    account = aggregate_run_accounting([first, second], model="deepseek-flash")
    assert account["live_requests"] == 1
    assert account["provider_usage"]["external_requests"] == 1
    assert account["provider_usage"]["reused_durable"] == 1
    assert account["provider_live"] is True
    # The durable ledger agrees: exactly one external request was made for the run.
    from bim_engine.v2_durable import V2DurableRun

    assert V2DurableRun(db, run_id).provider_request_count() == account["live_requests"]


def test_run_summary_review_contract_and_ledger_agree_through_the_bridge(tmp_path):
    """The normal desktop route records the whole-run accounting, not the last pass.

    The AB consent runs an overview pass *and* a localized-escalation pass, each
    making one new external request (the crop is a different request identity from
    the overview). The final pass alone reports one; the run summary, the review
    contract and the durable ledger must all agree on the whole-run total.
    """
    from tests.test_v2_live_desktop import _consent, _run_bridge
    from tests._v2_realistic_fixture import project_realistic_conflict

    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project),
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is True, out
        data = out["data"]
        assert data["v2_passes"] == 2
        # Two genuine requests across the two passes: one overview, one crop. The
        # pre-fix summary (final pass only) would have reported one.
        assert data["live_requests"] == 2
        assert data["provider_usage"]["external_requests"] == 2
        assert data["provider_usage"]["reused_durable"] == 0
    finally:
        project.db.close()

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, run_id)
        v2 = contract["analysis_mode"]["v2"]
        assert v2["live_requests"] == 2
        assert v2["provider_usage"]["external_requests"] == 2
        # The durable ledger independently records the same two committed reads.
        from bim_engine.v2_durable import V2DurableRun

        assert V2DurableRun(db, run_id).provider_request_count() == 2
    finally:
        db.close()
