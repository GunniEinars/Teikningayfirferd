"""Stage 4C-1R2 — provider attempt accounting and retry-budget regressions.

These tests target the four independently reproduced accounting defects from the
Stage 4C-1R PARTIAL review:

* D-1 — a definitively unsent local refusal is counted as an external request;
* D-2 — releasing an uncertain attempt turns tentative cost into measured cost;
* D-3 — historical failed/uncertain attempt categories disappear after a later
  success;
* D-4 — an abandoned unsent reservation consumes the per-content retry budget.

The tests use the production durable ledger, the production dispatch boundary and
isolated disposable SQLite databases. No live provider, production data, installed
application, credential or paused user run is touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.constants import (
    PROVIDER_SCRIPTED,
    VRESP_ERROR,
)
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    aggregate_run_accounting,
    v2_dev_release_uncertain,
)
from bim_engine.v2_durable import (
    ATTEMPT_NOT_DISPATCHED,
    ATTEMPT_RESPONSE_RECEIVED,
    ATTEMPT_TRANSMISSION_UNKNOWN,
    RUN_RUNNING,
    RUN_STOPPED,
    STATE_FAILED,
    STATE_UNCERTAIN,
    V2DurableError,
)
from bim_engine.v2_provider_integration import (
    MAX_CONTENT_ATTEMPTS,
    OUTCOME_NOT_RUNNING,
    OUTCOME_PAUSED,
    OUTCOME_REFUSED,
    OUTCOME_UNCERTAIN,
    OUTCOME_UNUSABLE,
    dispatch_task,
)
from bim_engine.vision import VisionResponse

from tests.test_v2_stage4c1r_remediation import (
    _ctx,
    _durable,
    _images,
    _Provider,
    _provider_rows,
    _success,
    _task,
)
from tests._v2_phase5_fixtures import project_unreadable_page

ENV = {
    ENV_V2_DEV: "1",
    ENV_V2_SYNTHETIC_ROOTS: os.environ.get("TEMP") or os.environ.get("TMP") or ".",
}


def _payload(project, run_id):
    return json.loads(_provider_rows(project, run_id)[0]["result_json"])


# ---------------------------------------------------------------------------
# D-1 — a definitively unsent local refusal is not external
# ---------------------------------------------------------------------------


def test_d1_local_refusal_is_not_counted_as_an_external_request(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(
        VisionResponse.refused(PROVIDER_SCRIPTED, "external provider not authorized")
    )

    out = dispatch_task(
        _task("fp-d1-refused"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )

    # The local provider method was invoked, but no external transmission occurred.
    assert provider.calls == ["fp-d1-refused"]
    assert out.status == OUTCOME_REFUSED
    assert out.provider_called is False, (
        "a local, pre-transmission refusal is not an external provider call"
    )

    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 0
    assert accounting["failed_attempts"] == 0
    assert accounting["uncertain_attempts"] == 0
    assert accounting["measured_cost_usd"] is None
    assert accounting["uncertain_cost_usd"] is None
    assert durable.provider_request_count() == 0, (
        "an unsent refusal must not consume the external request ceiling"
    )

    # The refusal (and its diagnostic reason) is still recorded durably.
    payload = _payload(project, durable.run_id)
    assert payload["attempt_class"] == ATTEMPT_NOT_DISPATCHED
    assert "not authorized" in json.dumps(payload, ensure_ascii=False)


# ---------------------------------------------------------------------------
# D-2 — release preserves tentative (not measured) cost
# ---------------------------------------------------------------------------


def test_d2_release_does_not_turn_tentative_cost_into_measured_cost(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d2-tentative"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "timeout",
            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
            "usage": {"input_tokens": 10, "output_tokens": 5, "cost_estimate": 0.01},
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            "provider_live": True,
        },
        increment_attempts=False,
    )

    before = durable.provider_accounting(model="deepseek-flash")
    assert before["external_requests"] == 1
    assert before["uncertain_cost_usd"] == pytest.approx(0.01)
    assert before["measured_cost_usd"] is None

    result = durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator accepted the possible duplicate-billing risk",
    )
    assert result["released"] == 1

    after = durable.provider_accounting(model="deepseek-flash")
    assert after["external_requests"] == 1, "release sends nothing"
    assert after["measured_cost_usd"] is None, (
        "release is not evidence that the original request was billed"
    )
    assert after["uncertain_cost_usd"] == pytest.approx(
        0.01
    ), "the historical tentative cost must remain visible after release"
    assert after["cost_unknown_attempts"] == 0
    assert after["failed_attempts"] == 0
    assert after["uncertain_attempts"] == 1
    assert after["unresolved_uncertain_requests"] == 0
    assert after["current_failed_requests"] == 1


# ---------------------------------------------------------------------------
# D-3 — cumulative attempt categories survive a later success
# ---------------------------------------------------------------------------


def test_d3a_known_failed_attempt_survives_a_successful_retry(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d3a-malformed"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp,
        {"status": "malformed", "attempt_class": ATTEMPT_RESPONSE_RECEIVED},
        increment_attempts=False,
    )
    assert durable.begin_provider_attempt(fp) == "started"
    durable.commit_provider_result(fp, {"status": "dispatched"})

    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 2
    assert accounting["confirmed_responses"] == 1
    assert accounting["failed_attempts"] == 1, (
        "the earlier known failed attempt must not be erased by the later success"
    )
    assert accounting["uncertain_attempts"] == 0
    assert accounting["confirmed_response_attempts"] == 2
    assert accounting["unresolved_uncertain_requests"] == 0
    assert accounting["current_completed_requests"] == 1


def test_d3b_uncertain_attempt_survives_release_and_a_successful_retry(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d3b-timeout"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp,
        {"status": "timeout", "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN},
        increment_attempts=False,
    )
    durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator released the possible duplicate for one explicit retry",
    )
    assert durable.begin_provider_attempt(fp) == "started"
    durable.commit_provider_result(fp, {"status": "dispatched"})

    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 2
    assert accounting["confirmed_responses"] == 1
    assert accounting["failed_attempts"] == 0
    assert accounting["uncertain_attempts"] == 1, (
        "an earlier uncertain attempt remains historically uncertain after success"
    )
    assert accounting["released_uncertain_attempts"] == 1
    assert accounting["confirmed_response_attempts"] == 1
    assert accounting["unresolved_uncertain_requests"] == 0
    assert accounting["current_completed_requests"] == 1


def test_d3c_uncertainty_history_and_tentative_cost_survive_a_successful_retry(
    tmp_path,
):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d3c-timeout"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "timeout",
            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
            "usage": {"cost_estimate": 0.01},
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            "provider_live": True,
        },
        increment_attempts=False,
    )
    durable.release_uncertain(
        request_fingerprint=fp, reason="operator accepted the risk for one retry"
    )
    assert durable.begin_provider_attempt(fp) == "started"
    durable.commit_provider_result(
        fp,
        {
            "status": "dispatched",
            "usage": {"cost_estimate": 0.02},
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            "provider_live": True,
        },
    )

    accounting = durable.provider_accounting(model="deepseek-flash")
    assert accounting["measured_cost_usd"] == pytest.approx(0.02)
    assert accounting["uncertain_cost_usd"] == pytest.approx(0.01)
    assert accounting["uncertain_attempts"] == 1
    assert accounting["confirmed_response_attempts"] == 1, (
        "only the successful retry has a confirmed response; the timeout is uncertain"
    )


# ---------------------------------------------------------------------------
# D-4 — abandoned unsent reservations do not consume the retry budget
# ---------------------------------------------------------------------------


def test_d4_abandoned_reservations_do_not_consume_the_content_retry_budget(
    tmp_path,
):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d4-abandon"
    for _ in range(4):
        assert durable.begin_provider_attempt(fp, content_key="CK-d4") == "started"
        assert durable.abandon_provider_attempt(fp, reason="pause at the final gate")

    assert durable.provider_request_count() == 0
    assert durable.provider_accounting()["external_requests"] == 0
    assert durable.provider_failed_attempts_by_content("CK-d4") == 0, (
        "repeated pause/resume must not exhaust a retry budget without sending work"
    )

    # A genuine known failed external attempt is budget-relevant.
    assert durable.begin_provider_attempt(fp, content_key="CK-d4") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "malformed",
            "attempt_class": ATTEMPT_RESPONSE_RECEIVED,
            "content_key": "CK-d4",
        },
        increment_attempts=False,
    )
    assert durable.provider_failed_attempts_by_content("CK-d4") == 1

    # An uncertain possibly transmitted attempt remains budget-relevant.
    assert durable.begin_provider_attempt(fp, content_key="CK-d4") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "timeout",
            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
            "content_key": "CK-d4",
        },
        increment_attempts=False,
    )
    assert durable.provider_failed_attempts_by_content("CK-d4") == 2

    # An explicit release does not rewrite the historical attempt.
    durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator released the uncertain attempt for one retry",
    )
    assert durable.provider_failed_attempts_by_content("CK-d4") == 2


def test_d4_abandoned_row_keeps_a_truthful_current_status(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-d4-status"
    assert durable.begin_provider_attempt(fp, content_key="CK-d4-status") == "started"
    assert durable.abandon_provider_attempt(fp, reason="durable pause") is True

    rows = _provider_rows(project, durable.run_id)
    assert len(rows) == 1
    assert rows[0]["status"] == STATE_FAILED
    assert rows[0]["attempts"] == 0
    assert json.loads(rows[0]["result_json"])["attempt_class"] == ATTEMPT_NOT_DISPATCHED
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 0

# ---------------------------------------------------------------------------
# Required synthetic matrix (Stage 4C-1R2 §11)
# ---------------------------------------------------------------------------


def test_remote_refusal_response_is_external_and_a_known_failure(tmp_path):
    """A provider-side refusal received over the network is a real response."""
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(
        VisionResponse(
            ok=False,
            transport_status=VRESP_ERROR,
            http_status=403,
            provider=PROVIDER_SCRIPTED,
            model="v2-dev-mock-v1",
            error="forbidden",
        )
    )

    out = dispatch_task(
        _task("fp-remote-refusal"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_UNUSABLE
    assert out.provider_called is True
    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 1
    assert accounting["failed_attempts"] == 1
    assert accounting["uncertain_attempts"] == 0
    assert accounting["confirmed_response_attempts"] == 1
    assert durable.provider_request_count() == 1


@pytest.mark.parametrize("http_status", [408, 504])
def test_http_gateway_timeouts_are_uncertain(tmp_path, http_status):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(
        VisionResponse(
            ok=False,
            transport_status=VRESP_ERROR,
            http_status=http_status,
            provider=PROVIDER_SCRIPTED,
            model="v2-dev-mock-v1",
            error="gateway timeout",
        )
    )
    out = dispatch_task(
        _task(f"fp-http-{http_status}"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_UNCERTAIN
    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 1
    assert accounting["uncertain_attempts"] == 1
    assert accounting["failed_attempts"] == 0
    assert durable.provider_request_count() == 1


def test_exception_after_intent_remains_uncertain_and_counted(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(RuntimeError("socket closed after write"))
    with pytest.raises(RuntimeError, match="socket closed"):
        dispatch_task(
            _task("fp-exception-accounting"), provider=provider, durable=durable,
            ctx=_ctx(), images=_images(),
        )
    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 1
    assert accounting["uncertain_attempts"] == 1
    assert accounting["failed_attempts"] == 0
    assert accounting["history_limited"] is False


def test_release_then_a_second_timeout_keeps_both_uncertain_attempts(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-two-timeouts"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp, {"status": "timeout", "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN},
        increment_attempts=False,
    )
    durable.release_uncertain(request_fingerprint=fp, reason="first release")
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp, {"status": "timeout", "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN},
        increment_attempts=False,
    )

    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 2
    assert accounting["uncertain_attempts"] == 2
    assert accounting["released_uncertain_attempts"] == 1
    assert accounting["unresolved_uncertain_requests"] == 1
    assert durable.provider_request_count() == 2
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1

    durable.release_uncertain(request_fingerprint=fp, reason="second release")
    after = durable.provider_accounting()
    assert after["uncertain_attempts"] == 2
    assert after["released_uncertain_attempts"] == 2
    assert after["unresolved_uncertain_requests"] == 0
    assert after["current_failed_requests"] == 1


def test_two_uncertain_requests_only_one_is_released(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    for fp in ("fp-two-a", "fp-two-b"):
        assert durable.begin_provider_attempt(fp) == "started"
        durable.record_provider_attempt(
            fp, {"status": "timeout", "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN},
            increment_attempts=False,
        )
    durable.release_uncertain(request_fingerprint="fp-two-a", reason="release only a")

    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 2
    assert accounting["uncertain_attempts"] == 2
    assert accounting["released_uncertain_attempts"] == 1
    assert accounting["unresolved_uncertain_requests"] == 1
    assert accounting["current_failed_requests"] == 1
    assert accounting["current_request_status"] == {
        STATE_FAILED: 1, STATE_UNCERTAIN: 1,
    }


def test_release_without_authorization_is_refused(tmp_path):
    from bim_engine.v2_dev_runtime import V2DevError

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-no-auth"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp, {"status": "timeout", "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN},
        increment_attempts=False,
    )
    with pytest.raises(V2DevError):
        v2_dev_release_uncertain(
            project.db, durable.run_id, request_fingerprint=fp,
            reason="an operator reason", env={},
        )
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1


def test_content_budget_is_at_and_near_its_limit(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-budget"
    assert MAX_CONTENT_ATTEMPTS == 2

    assert durable.begin_provider_attempt(fp, content_key="CK-budget") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "malformed",
            "attempt_class": ATTEMPT_RESPONSE_RECEIVED,
            "content_key": "CK-budget",
        },
        increment_attempts=False,
    )
    assert durable.provider_failed_attempts_by_content("CK-budget") == 1
    assert durable.provider_failed_attempts_by_content("CK-budget") < MAX_CONTENT_ATTEMPTS

    assert durable.begin_provider_attempt(fp, content_key="CK-budget") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "unusable",
            "attempt_class": ATTEMPT_RESPONSE_RECEIVED,
            "content_key": "CK-budget",
        },
        increment_attempts=False,
    )
    assert durable.provider_failed_attempts_by_content("CK-budget") == MAX_CONTENT_ATTEMPTS

    # An unsent reservation after the limit does not add to the budget.
    assert durable.begin_provider_attempt(fp, content_key="CK-budget") == "started"
    durable.abandon_provider_attempt(fp, reason="pause at the final gate")
    assert durable.provider_failed_attempts_by_content("CK-budget") == MAX_CONTENT_ATTEMPTS

    # A successful retry is historical: the earlier two failures remain visible.
    assert durable.begin_provider_attempt(fp, content_key="CK-budget") == "started"
    durable.commit_provider_result(fp, {"status": "dispatched"})
    assert durable.provider_failed_attempts_by_content("CK-budget") == MAX_CONTENT_ATTEMPTS


def test_pause_and_resume_cycles_do_not_dispatch_or_consume_budget(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_success())

    durable.pause()
    assert durable.mark_paused() is True
    paused = dispatch_task(
        _task("fp-paused"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert paused.status == OUTCOME_PAUSED
    assert provider.calls == []
    assert durable.provider_request_count() == 0
    assert durable.provider_accounting()["external_requests"] == 0

    durable.resume(durable.checkpoint())
    assert durable.checkpoint().status == RUN_RUNNING
    sent = dispatch_task(
        _task("fp-paused"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert sent.status == "dispatched"
    assert provider.calls == ["fp-paused"]
    assert durable.provider_request_count() == 1


def test_reuse_only_resume_preserves_cumulative_cost_and_categories(tmp_path):
    from types import SimpleNamespace

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    for i in range(2):
        fp = f"fp-reuse-{i}"
        assert durable.begin_provider_attempt(fp) == "started"
        durable.commit_provider_result(
            fp,
            {
                "status": "dispatched",
                "usage": {"input_tokens": 10, "cost_estimate": 0.01},
                "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
                "provider_live": True,
            },
        )
    accounting = durable.provider_accounting(model="deepseek-flash")
    assert accounting["external_requests"] == 2
    assert accounting["confirmed_response_attempts"] == 2
    assert accounting["measured_cost_usd"] == pytest.approx(0.02)
    assert accounting["uncertain_cost_usd"] is None

    reuse_only = SimpleNamespace(
        provider_live=True,
        live_requests=0,
        provider_requests=0,
        provider_outcomes={"reused_durable_result": 2},
        provider_usage={"external_requests": 0, "reused_durable": 2},
        measured_cost_usd=None,
        estimated_cost_usd=None,
    )
    envelope = aggregate_run_accounting(
        [reuse_only], model="deepseek-flash", durable_accounting=accounting
    )
    assert envelope["provider_requests"] == 2
    assert envelope["cumulative_live_requests"] == 2
    assert envelope["confirmed_response_attempts"] == 2
    assert envelope["historical_failed_attempts"] == 0
    assert envelope["historical_uncertain_attempts"] == 0
    assert envelope["currently_unresolved_uncertain_requests"] == 0
    assert envelope["measured_cost_usd"] == pytest.approx(0.02)
    assert envelope["tentative_uncertain_cost_usd"] is None
    assert envelope["new_external_requests_invocation"] == 0
    assert envelope["reused_results_invocation"] == 2
    assert envelope["accounting_version"]
    assert envelope["invocation"]["live_requests"] == 0


def test_accounting_survives_a_fresh_process_reopen(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp_measured = "fp-reopen-measured"
    assert durable.begin_provider_attempt(fp_measured) == "started"
    durable.commit_provider_result(
        fp_measured,
        {
            "status": "dispatched",
            "usage": {"input_tokens": 10, "cost_estimate": 0.02},
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            "provider_live": True,
        },
    )
    fp_uncertain = "fp-reopen-uncertain"
    assert durable.begin_provider_attempt(fp_uncertain) == "started"
    durable.record_provider_attempt(
        fp_uncertain,
        {
            "status": "timeout",
            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
            "usage": {"cost_estimate": 0.01},
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            "provider_live": True,
        },
        increment_attempts=False,
    )
    db_path = str(project.db.db_path)
    run_id = durable.run_id
    project.db.close()

    tool = Path(__file__).resolve().parents[1] / "tools" / (
        "v2_stage4c1r2_accounting_reopen.py"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(tool.parents[1])
    completed = subprocess.run(
        [sys.executable, str(tool), db_path, run_id],
        capture_output=True, text=True, env=env, timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    data = json.loads(completed.stdout)
    accounting = data["accounting"]
    assert accounting["external_requests"] == 2
    assert accounting["confirmed_response_attempts"] == 1
    assert accounting["historical_uncertain_attempts"] == 1
    assert accounting["unresolved_uncertain_requests"] == 1
    assert accounting["measured_cost_usd"] == pytest.approx(0.02)
    assert accounting["uncertain_cost_usd"] == pytest.approx(0.01)
    assert data["provider_request_count"] == 2
    assert data["attempt_format_version"] == "1.1.0"


def test_legacy_incomplete_history_is_reported_with_a_limited_classification(tmp_path):
    from bim_engine.v2_durable import _provider_requirement_id
    from bim_engine.v2_durable import V2_DURABLE_VERSION

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-legacy-incomplete"
    rid = _provider_requirement_id(fp)
    project.db.conn.execute(
        "INSERT INTO v2_requirement_results (run_id, requirement_id, plan_digest, "
        "wave, priority, skill_id, skill_version, status, attempts, result_json, "
        "created_at, updated_at) VALUES (?, ?, ?, 0, 0, 'provider_visual_read', ?, "
        "?, 2, ?, '2026-10-01T00:00:00Z', '2026-10-01T00:00:00Z')",
        (
            durable.run_id, rid, durable._plan_digest(), V2_DURABLE_VERSION,
            STATE_FAILED,
            json.dumps({
                "status": "unusable_response",
                "content_key": "CK-legacy",
                "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            }),
        ),
    )
    project.db.conn.commit()

    accounting = durable.provider_accounting(model="deepseek-flash")
    assert accounting["external_requests"] == 2
    assert accounting["history_incomplete_rows"] == 1
    assert accounting["history_limited"] is True
    assert accounting["unclassified_attempts"] == 2
    assert accounting["failed_attempts"] == 0, (
        "a legacy failed row has no proven response; do not fabricate a category"
    )
    assert accounting["uncertain_attempts"] == 0
    assert accounting["measured_cost_usd"] is None
    assert accounting["cost_unknown_attempts"] == 2
    assert accounting["current_failed_requests"] == 1
    assert durable.provider_failed_attempts_by_content("CK-legacy") == 2


def test_completed_run_refuses_cancellation(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    durable.claim("r0")
    durable.commit("r0", {"status": "completed"})
    durable.finish_execution(execution_status="completed", engineering_complete=True)
    with pytest.raises(V2DurableError):
        durable.cancel()
    assert durable.checkpoint().status == "completed"


def test_stopped_run_cannot_start_a_new_provider_attempt(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_success())

    durable.stop()
    assert durable.checkpoint().status == RUN_STOPPED
    assert durable.begin_provider_attempt("fp-after-stop") == "not_running"
    out = dispatch_task(
        _task("fp-after-stop"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_NOT_RUNNING
    assert out.provider_called is False
    assert provider.calls == []
    assert durable.provider_request_count() == 0

    # Only an explicit resume moves the run back to ``running`` and admits work.
    durable.resume(durable.checkpoint())
    assert durable.checkpoint().status == RUN_RUNNING
    sent = dispatch_task(
        _task("fp-after-stop"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert sent.status == "dispatched"
    assert provider.calls == ["fp-after-stop"]

def test_bridge_and_runtime_envelope_expose_attempt_categories(tmp_path):
    """The desktop bridge subprocess must expose the cumulative categories."""
    from tests.test_v2_live_desktop import _consent, _run_bridge
    from tests._v2_realistic_fixture import project_realistic_conflict

    project = project_realistic_conflict(tmp_path)
    consent = _consent(project)
    extra = ("--live-provider", "tests._v2_binding_support:live_ab_provider")
    try:
        first = _run_bridge(project, tmp_path, consent=consent, extra=extra)
        assert first["ok"] is True, first
        data = first["data"]
        accounting = data["provider_accounting"]
        assert accounting["accounting_version"] == "1.1.0"
        assert accounting["attempt_format_version"] == "1.1.0"
        assert data["accounting_version"] == "1.1.0"
        assert data["confirmed_response_attempts"] >= 1
        assert data["historical_failed_attempts"] >= 0
        assert data["historical_uncertain_attempts"] >= 0
        assert data["currently_unresolved_uncertain_requests"] == 0
        assert data["not_dispatched_attempts"] >= 0
        assert data["history_limited"] is False
        assert data["provider_requests"] == accounting["external_requests"]
        cumulative = data["provider_requests"]
    finally:
        project.db.close()

    # A new OS process and a fresh SQLite connection perform a reuse-only resume.
    second = _run_bridge(
        project, tmp_path, consent=consent, extra=extra + ("--resume",)
    )
    assert second["ok"] is True, second
    data = second["data"]
    assert data["live_requests"] == 0
    assert data["provider_requests"] == cumulative
    assert data["confirmed_response_attempts"] >= 1
    assert data["provider_accounting"]["external_requests"] == cumulative
    assert data["new_external_requests_invocation"] == 0
    assert data["reused_results_invocation"] >= 1
    assert data["invocation"]["live_requests"] == 0

def test_live_shaped_local_refusal_consumes_no_live_ceiling(tmp_path):
    """A live-declared provider that refuses locally is still not a transmission."""
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)

    class _Authorization:
        def permits_provider(self, provider):  # noqa: D401 - test double
            return True

    provider = _Provider(
        VisionResponse.refused(PROVIDER_SCRIPTED, "local authorization refused")
    )
    provider.is_live = True
    provider.requires_authorization = True
    out = dispatch_task(
        _task("fp-live-local-refusal"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(), live_authorization=_Authorization(),
    )
    assert out.status == OUTCOME_REFUSED
    assert out.provider_called is False
    accounting = durable.provider_accounting()
    assert accounting["external_requests"] == 0
    assert accounting["live_external_requests"] == 0
    assert accounting["not_dispatched_attempts"] == 1
    assert accounting["measured_cost_usd"] is None
    assert accounting["uncertain_cost_usd"] is None
    assert accounting["cost_unknown_attempts"] == 0
    assert durable.provider_request_count() == 0
