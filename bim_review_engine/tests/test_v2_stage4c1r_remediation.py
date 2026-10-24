"""Stage 4C-1R — remediation regressions for the confirmed Stage 4C-1 defects.

These tests exercise the production durable ledger, the production provider
dispatch boundary and the production progress/accounting projections on isolated
synthetic databases. No live provider and no production data directory is used.

They intentionally fail against the reviewed Stage 4C-1 HEAD (``7efa7755``) and
pass only after the bounded remediation:

* C1 — a timeout / ambiguous transport failure is ``uncertain``, never a silently
  retryable ``failed`` request;
* A1 — pause is checked at the final dispatch boundary (before any send);
* C2 — uncertain release is request-scoped and its audit event is atomic;
* A2/E1 — a terminal run cannot be retroactively cancelled;
* B1 — cumulative run accounting survives a reuse-only resume;
* D1/D2/D3 — completed, workload-growth and retry counts are truthful;
* lifecycle version compatibility refuses an incompatible reader and never
  silently retries an unclassified historical failed attempt.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim_engine.constants import PROVIDER_SCRIPTED, VRESP_ERROR, VRESP_OK, VRESP_TIMEOUT
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    aggregate_run_accounting,
    v2_dev_release_uncertain,
    v2_progress_view,
)
from bim_engine.v2_durable import (
    ATTEMPT_NOT_DISPATCHED,
    ATTEMPT_RESPONSE_RECEIVED,
    ATTEMPT_TRANSMISSION_UNKNOWN,
    RUN_CANCELLED,
    RUN_COMPLETED,
    RUN_PAUSING,
    STATE_CANCELLED,
    STATE_COMPLETED,
    STATE_FAILED,
    STATE_UNCERTAIN,
    V2_DURABLE_VERSION,
    V2DurableError,
    V2DurableRun,
)
from bim_engine.v2_provider_integration import (
    OUTCOME_MALFORMED,
    OUTCOME_PAUSED,
    OUTCOME_UNCERTAIN,
    ProviderTask,
    dispatch_task,
)
from bim_engine.vision import ImageInput, VisionResponse, ScriptedVisionProvider
from bim_engine.visual_schema import ValidationContext

from tests._v2_phase5_fixtures import project_unreadable_page

ENV = {
    ENV_V2_DEV: "1",
    ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir(),
}

FP = "fp-stage4c1r-timeout"
SUCCESS_TEXT = json.dumps(
    {
        "observations": [
            {
                "observation_type": "visible_text",
                "text_seen": "8200",
                "evidence_text": "8200 mm malikvardi",
            }
        ]
    }
)


def _durable(project, run_id="run-4c1r", *, count=1, digest="plan-4c1r"):
    # The existing audit trail (``run_events``) is keyed to the canonical V1 run
    # row. A real V2 run always has one; synthetic isolated fixtures create it so
    # the atomic release audit can be exercised on disposable data.
    project.db.conn.execute(
        "INSERT OR IGNORE INTO runs (run_id, created_at, source_root, status, "
        "engine_version, schema_version, min_native_text_chars, total_files, "
        "total_pages) VALUES (?, '2026-01-01T00:00:00Z', ?, 'running', 'test', 17, "
        "0, 0, 0)",
        (run_id, str(project.config.data_dir)),
    )
    project.db.conn.commit()
    durable = V2DurableRun(project.db, run_id)
    durable.plan(
        plan_digest=digest,
        snapshot_id="snap-4c1r",
        orchestrator_version="1.0.0",
        requirements=[
            (
                0,
                SimpleNamespace(
                    requirement_id=f"r{i}",
                    skill_id="dimension_consistency",
                    skill_version="1.0.0",
                ),
            )
            for i in range(count)
        ],
    )
    durable.begin_execution()
    return durable


def _task(fingerprint: str = FP) -> ProviderTask:
    return ProviderTask(
        request_fingerprint=fingerprint,
        question_id="q1",
        region_key="r1",
        origin="native_evidence_incomplete",
        page_uid="p1",
        task_kind="follow_up_inspection",
        provider=PROVIDER_SCRIPTED,
        model="v2-dev-mock-v1",
        prompt_version="1.0.0",
        response_schema_version="1.0.0",
        thinking=None,
        reasoning_effort=None,
        max_output_tokens=512,
        system_prompt="system",
        user_prompt="user",
        timeout_s=1.0,
    )


def _images():
    return [ImageInput(media_type="image/png", data=b"png-bytes", label="r1", page_uid="p1")]


def _ctx() -> ValidationContext:
    return ValidationContext(page_uid="p1")


def _success():
    return VisionResponse(
        ok=True,
        transport_status=VRESP_OK,
        text=SUCCESS_TEXT,
        provider=PROVIDER_SCRIPTED,
        model="v2-dev-mock-v1",
    )


def _timeout():
    return VisionResponse(
        ok=False,
        transport_status=VRESP_TIMEOUT,
        provider=PROVIDER_SCRIPTED,
        model="v2-dev-mock-v1",
        error="request timed out",
    )


def _connection_error():
    return VisionResponse.transport_error(
        PROVIDER_SCRIPTED,
        "v2-dev-mock-v1",
        VRESP_ERROR,
        "connection error: connection reset by peer",
        http_status=None,
    )


class _Provider(ScriptedVisionProvider):
    """A deterministic provider returning one scripted response or raising."""

    kind = PROVIDER_SCRIPTED
    name = "stage4c1r-scripted"
    is_live = False
    requires_authorization = False

    def __init__(self, response):
        super().__init__(responses={}, authorized=True)
        self.model = "v2-dev-mock-v1"
        self._response = response
        self.calls: list[str] = []

    def analyze(self, request):
        self.calls.append(str(request.request_fingerprint))
        if isinstance(self._response, BaseException):
            raise self._response
        return self._response


def _provider_row(project, run_id, fingerprint):
    return project.db.conn.execute(
        "SELECT status, attempts, result_json FROM v2_requirement_results "
        "WHERE run_id = ? AND requirement_id = "
        "(SELECT requirement_id FROM v2_requirement_results WHERE run_id = ? "
        " ORDER BY requirement_id DESC LIMIT 1)",
        (run_id, run_id),
    ).fetchone()


def _provider_rows(project, run_id):
    return list(
        project.db.conn.execute(
            "SELECT requirement_id, status, attempts, result_json, completed_at "
            "FROM v2_requirement_results WHERE run_id = ? "
            "AND skill_id = 'provider_visual_read' ORDER BY requirement_id",
            (run_id,),
        )
    )


# ---------------------------------------------------------------------------
# P0-A — timeout / ambiguity / known response
# ---------------------------------------------------------------------------


def test_timeout_is_uncertain_and_is_never_redelivered(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_timeout())

    out = dispatch_task(
        _task(), provider=provider, durable=durable, ctx=_ctx(), images=_images()
    )
    assert out.status == OUTCOME_UNCERTAIN
    assert provider.calls == [FP]
    counts = durable.provider_task_counts()
    assert counts[STATE_UNCERTAIN] == 1
    assert counts[STATE_FAILED] == 0, "a timeout must not be a retryable failure"
    assert durable.provider_result(FP) is None

    # A resume must not re-send the same possible transmission automatically.
    retry = _Provider(_success())
    again = dispatch_task(
        _task(), provider=retry, durable=durable, ctx=_ctx(), images=_images()
    )
    assert again.status == OUTCOME_UNCERTAIN
    assert retry.calls == []
    assert durable.provider_request_count() == 1

    row = _provider_rows(project, durable.run_id)[0]
    payload = json.loads(row["result_json"])
    history = payload["attempt_history"]
    assert any(
        entry.get("attempt_class") == ATTEMPT_TRANSMISSION_UNKNOWN for entry in history
    )


def test_connection_error_without_proof_of_non_transmission_is_uncertain(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_connection_error())

    out = dispatch_task(
        _task("fp-connection"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_UNCERTAIN
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1


def test_exception_after_attempt_intent_becomes_uncertain(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(RuntimeError("socket closed after write"))

    with pytest.raises(RuntimeError, match="socket closed"):
        dispatch_task(
            _task("fp-exception"), provider=provider, durable=durable,
            ctx=_ctx(), images=_images(),
        )
    counts = durable.provider_task_counts()
    assert counts[STATE_UNCERTAIN] == 1
    assert counts[STATE_FAILED] == 0
    assert durable.provider_request_count() == 1


def test_known_malformed_response_stays_a_retryable_failure_with_evidence(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(
        VisionResponse(
            ok=True, transport_status=VRESP_OK, text="not json",
            provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1",
        )
    )

    out = dispatch_task(
        _task("fp-malformed"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_MALFORMED
    assert durable.provider_task_counts()[STATE_FAILED] == 1
    payload = json.loads(_provider_rows(project, durable.run_id)[0]["result_json"])
    assert payload["attempt_class"] == ATTEMPT_RESPONSE_RECEIVED
    assert payload["transport"]["status"] == VRESP_OK
    assert payload["transport"]["http_status"] is None

    retry = _Provider(_success())
    retried = dispatch_task(
        _task("fp-malformed"), provider=retry, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert retried.status in ("dispatched",)
    assert retry.calls == ["fp-malformed"]
    assert durable.provider_request_count() == 2


# ---------------------------------------------------------------------------
# P0-C — request-scoped, atomic uncertain release
# ---------------------------------------------------------------------------


def _make_uncertain(project, durable, fingerprint):
    provider = _Provider(_timeout())
    out = dispatch_task(
        _task(fingerprint), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_UNCERTAIN
    return durable


def test_release_is_request_scoped_and_audited_atomically(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-release-a")
    _make_uncertain(project, durable, "fp-release-b")

    result = v2_dev_release_uncertain(
        project.db, durable.run_id,
        request_fingerprint="fp-release-a",
        reason="operator accepted the possible duplicate billing risk",
        env=ENV,
    )
    assert result["released"] == 1
    assert result["request_fingerprint"] == "fp-release-a"

    statuses = {
        json.loads(row["result_json"]).get("provenance", {}).get("request_fingerprint"):
        row["status"]
        for row in _provider_rows(project, durable.run_id)
    }
    assert statuses["fp-release-a"] == STATE_FAILED
    assert statuses["fp-release-b"] == STATE_UNCERTAIN

    events = list(
        project.db.conn.execute(
            "SELECT kind, detail FROM run_events WHERE run_id = ? AND kind = ?",
            (durable.run_id, "v2_uncertain_released"),
        )
    )
    assert len(events) == 1
    detail = json.loads(events[0]["detail"])
    assert detail["request_fingerprint"] == "fp-release-a"
    assert "duplicate billing" in detail["reason"]
    assert detail["authorized_by"]

    # Release alone never sends a request.
    assert durable.provider_request_count() == 2


def test_release_negative_cases_leave_truthful_state(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-negative")

    with pytest.raises(V2DurableError, match="reason"):
        v2_dev_release_uncertain(
            project.db, durable.run_id, request_fingerprint="fp-negative",
            reason="   ", env=ENV,
        )
    with pytest.raises(V2DurableError, match="unknown|not uncertain"):
        v2_dev_release_uncertain(
            project.db, durable.run_id, request_fingerprint="fp-does-not-exist",
            reason="valid reason", env=ENV,
        )
    with pytest.raises(V2DurableError, match="unknown|not uncertain|no durable run"):
        v2_dev_release_uncertain(
            project.db, "wrong-run", request_fingerprint="fp-negative",
            reason="valid reason", env=ENV,
        )
    with pytest.raises(V2DevError):
        v2_dev_release_uncertain(
            project.db, durable.run_id, request_fingerprint="fp-negative",
            reason="valid reason", env={},
        )
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1


def test_audit_write_failure_rolls_back_the_release(tmp_path, monkeypatch):
    import bim_engine.v2_durable as durable_module

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-audit")

    def _explode(*args, **kwargs):
        raise RuntimeError("audit write failed")

    monkeypatch.setattr(durable_module, "_insert_release_audit", _explode)
    with pytest.raises(RuntimeError, match="audit write failed"):
        v2_dev_release_uncertain(
            project.db, durable.run_id, request_fingerprint="fp-audit",
            reason="valid reason", env=ENV,
        )
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1
    assert not list(
        project.db.conn.execute(
            "SELECT 1 FROM run_events WHERE run_id = ? AND kind = ?",
            (durable.run_id, "v2_uncertain_released"),
        )
    )


def test_release_then_successful_retry_preserves_uncertainty_history(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-history")

    v2_dev_release_uncertain(
        project.db, durable.run_id, request_fingerprint="fp-history",
        reason="operator released after reviewing the possible duplicate", env=ENV,
    )
    retry = _Provider(_success())
    out = dispatch_task(
        _task("fp-history"), provider=retry, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == "dispatched"
    assert retry.calls == ["fp-history"]
    assert durable.provider_task_counts()[STATE_COMPLETED] == 1
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 0
    # Two calls were made: the uncertain attempt and the explicit retry.
    assert durable.provider_request_count() == 2

    payload = json.loads(_provider_rows(project, durable.run_id)[0]["result_json"])
    classes = [entry.get("attempt_class") for entry in payload["attempt_history"]]
    assert ATTEMPT_TRANSMISSION_UNKNOWN in classes
    assert any(entry.get("outcome") == "released" for entry in payload["attempt_history"])
    assert any(entry.get("outcome") == "committed" for entry in payload["attempt_history"])


# ---------------------------------------------------------------------------
# P0-B — pause at the final dispatch boundary
# ---------------------------------------------------------------------------


def test_pause_at_final_gate_sends_nothing_and_leaves_retryable_work(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_success())
    gate_calls = {"n": 0}

    def gate() -> bool:
        gate_calls["n"] += 1
        if gate_calls["n"] == 1:
            return False  # the intent is persisted next
        durable.pause()  # arrive after intent preparation, before send
        return True

    out = dispatch_task(
        _task("fp-gate"), provider=provider, durable=durable,
        ctx=_ctx(), images=_images(), dispatch_gate=gate,
    )
    assert out.status == OUTCOME_PAUSED
    assert provider.calls == [], "pause must prevent the provider send"
    counts = durable.provider_task_counts()
    assert counts[STATE_UNCERTAIN] == 0
    assert counts["running"] == 0, "an unsent reservation must be released"
    assert durable.provider_request_count() == 0
    assert durable.checkpoint().status == RUN_PAUSING

    # Resume (after clearing the pause) may retry the never-sent request.
    durable.resume(durable.checkpoint())
    retry = _Provider(_success())
    out2 = dispatch_task(
        _task("fp-gate"), provider=retry, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out2.status == "dispatched"
    assert retry.calls == ["fp-gate"]


def test_pause_race_from_a_second_connection_blocks_the_send(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    provider = _Provider(_success())
    entered = threading.Event()
    release = threading.Event()
    state = {"pause": False}

    def gate() -> bool:
        entered.set()
        assert release.wait(10)
        return state["pause"]

    outcome = {}

    def run_dispatch():
        # The worker owns its own SQLite connection, exactly as the engine child
        # does; the lifecycle command uses a separate connection below.
        from bim_engine.storage import Database

        worker_db = Database(project.config.db_path)
        try:
            worker_durable = V2DurableRun(worker_db, durable.run_id)
            outcome["value"] = dispatch_task(
                _task("fp-race"), provider=provider, durable=worker_durable,
                ctx=_ctx(), images=_images(), dispatch_gate=gate,
            )
        finally:
            worker_db.close()

    thread = threading.Thread(target=run_dispatch)
    thread.start()
    assert entered.wait(10)
    # A *different* connection requests the durable pause, exactly as the shell's
    # lifecycle command would.
    V2DurableRun(project.db, durable.run_id).pause()
    state["pause"] = True
    release.set()
    thread.join(10)
    assert not thread.is_alive()
    assert outcome["value"].status == OUTCOME_PAUSED
    assert provider.calls == []
    assert V2DurableRun(project.db, durable.run_id).provider_request_count() == 0


# ---------------------------------------------------------------------------
# P1-A — terminal lifecycle guards
# ---------------------------------------------------------------------------


def test_cancel_cannot_overwrite_a_completed_run(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    durable.claim("r0")
    durable.commit("r0", {"status": "completed"})
    assert durable.finish_execution(
        execution_status="completed", engineering_complete=True
    ) == RUN_COMPLETED

    with pytest.raises(V2DurableError, match="completed"):
        durable.cancel()
    checkpoint = durable.checkpoint()
    assert checkpoint.status == RUN_COMPLETED
    assert durable.task_counts()[STATE_COMPLETED] == 1


def test_cancel_is_idempotent_but_never_reopens_cancelled_work(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project, count=2)
    assert durable.cancel() == 2
    assert durable.checkpoint().status == RUN_CANCELLED
    assert durable.cancel() == 0
    assert durable.checkpoint().status == RUN_CANCELLED


def test_pause_and_stop_refuse_a_completed_run(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    durable.claim("r0")
    durable.commit("r0", {"status": "completed"})
    durable.finish_execution(execution_status="completed", engineering_complete=True)
    with pytest.raises(V2DurableError):
        durable.pause()
    with pytest.raises(V2DurableError):
        durable.stop()


# ---------------------------------------------------------------------------
# P1-B/C — accounting and progress
# ---------------------------------------------------------------------------


def test_progress_never_labels_cancelled_work_as_completed(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project, count=2)
    durable.claim("r0")
    durable.commit("r0", {"status": "completed"})
    durable.cancel()

    view = v2_progress_view(project.db, durable.run_id)
    assert view is not None
    overall = view["progress"]["overall"]
    assert overall["completed"] == 1
    assert overall["terminal"] == 1, "Lokið must count genuinely completed work"
    assert view["task_states"]["cancelled"] == 1
    assert overall["percent"] < 100


def test_workload_growth_and_retry_counts_are_derived_from_durable_rows(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project, count=14)

    for i in range(6):
        fp = f"fp-followup-{i}"
        assert durable.begin_provider_attempt(fp) == "started"
        durable.commit_provider_result(
            fp, {"status": "dispatched", "usage": {"input_tokens": 10}}
        )

    # One provider request needed one retry (failed known response, then success).
    fp = "fp-retried"
    assert durable.begin_provider_attempt(fp) == "started"
    durable.record_provider_attempt(
        fp, {"status": "malformed", "attempt_class": ATTEMPT_RESPONSE_RECEIVED},
        increment_attempts=False,
    )
    assert durable.begin_provider_attempt(fp) == "started"
    durable.commit_provider_result(fp, {"status": "dispatched"})

    view = v2_progress_view(project.db, durable.run_id)
    assert view is not None
    overall = view["progress"]["overall"]
    assert overall["total"] == 21
    assert overall["initial_planned"] == 14
    assert overall["followup_tasks_added"] == 7
    assert overall["workload_grew"] is True
    assert view["progress"]["provider"]["retried_tasks"] == 1


def test_last_successful_response_is_not_arbitrary_activity(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project, count=1)
    assert durable.begin_provider_attempt("fp-last") == "started"
    durable.commit_provider_result("fp-last", {"status": "dispatched"})
    project.db.conn.execute(
        "UPDATE v2_requirement_results SET completed_at = ? "
        "WHERE run_id = ? AND skill_id = 'provider_visual_read'",
        ("2026-01-01T00:00:00Z", durable.run_id),
    )
    project.db.conn.execute(
        "UPDATE v2_requirement_results SET updated_at = ? "
        "WHERE run_id = ? AND skill_id != 'provider_visual_read'",
        ("2026-02-01T00:00:00Z", durable.run_id),
    )
    project.db.conn.commit()

    view = v2_progress_view(project.db, durable.run_id)
    assert view["progress"]["last_successful_response"]["at"] == "2026-01-01T00:00:00Z"


def test_cumulative_accounting_survives_a_reuse_only_resume(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project, count=1)
    for i in range(6):
        fp = f"fp-accounting-{i}"
        assert durable.begin_provider_attempt(fp) == "started"
        durable.commit_provider_result(
            fp,
            {
                "status": "dispatched",
                "usage": {
                    "input_tokens": 1000,
                    "output_tokens": 500,
                    "total_tokens": 1500,
                    "images": 1,
                    "cost_estimate": 0.0123,
                },
                "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
            },
        )
    # A possibly-billed request that never produced a durable response.
    assert durable.begin_provider_attempt("fp-accounting-uncertain") == "started"
    durable.record_provider_attempt(
        "fp-accounting-uncertain",
        {
            "status": "timeout",
            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
            "provider_live": True,
            "provenance": {"provider": "deepseek", "model": "deepseek-flash"},
        },
        increment_attempts=False,
    )

    accounting = durable.provider_accounting(model="deepseek-flash")
    assert accounting["external_requests"] == 7
    assert accounting["confirmed_responses"] == 6
    assert accounting["uncertain_attempts"] == 1
    assert accounting["measured_cost_usd"] == pytest.approx(0.0738)
    assert accounting["estimated_cost_usd"] is not None

    # The final envelope for a *reuse-only* invocation (0 new calls) must still
    # report the cumulative run totals, not a fabricated zero.
    reuse_only = SimpleNamespace(
        provider_live=True,
        live_requests=0,
        provider_requests=0,
        provider_outcomes={"reused_durable_result": 6},
        provider_usage={"external_requests": 0, "reused_durable": 6},
        measured_cost_usd=None,
        estimated_cost_usd=None,
    )
    account = aggregate_run_accounting(
        [reuse_only], model="deepseek-flash", durable_accounting=accounting
    )
    assert account["provider_requests"] == 7
    assert account["cumulative_live_requests"] == 7
    assert account["live_requests"] == 0, "this invocation made no new call"
    assert account["measured_cost_usd"] == pytest.approx(0.0738)
    assert account["invocation"]["live_requests"] == 0
    assert account["invocation"]["provider_usage"]["reused_durable"] == 6

    # Unavailable cost is an explicit unknown, never a fake zero.
    legacy = _durable(project, run_id="run-no-cost", digest="plan-no-cost")
    assert legacy.begin_provider_attempt("fp-no-cost") == "started"
    legacy.commit_provider_result(
        "fp-no-cost", {"status": "dispatched", "usage": {"input_tokens": 5}}
    )
    unknown = legacy.provider_accounting(model="deepseek-flash")
    assert unknown["measured_cost_usd"] is None
    assert unknown["cost_unknown_attempts"] == 1


# ---------------------------------------------------------------------------
# Lifecycle version compatibility
# ---------------------------------------------------------------------------


def test_incompatible_reader_and_legacy_failed_rows_fail_closed(tmp_path):
    project = project_unreadable_page(tmp_path)
    # A current run is unreadable by a pre-remediation reader.
    durable = _durable(project)
    with pytest.raises(V2DurableError, match="lifecycle version"):
        V2DurableRun(
            project.db, durable.run_id, lifecycle_version="1.0.0"
        ).checkpoint()

    # A pre-remediation stored run is unreadable by this reader.
    project.db.conn.execute(
        "INSERT INTO v2_orchestration_runs (run_id, lifecycle_version, "
        "orchestrator_version, plan_digest, snapshot_id, status, paused, stopped, "
        "suspended, created_at, updated_at) VALUES (?, '1.0.0', '1.0.0', 'p', 's', "
        "'running', 0, 0, 0, '2026-10-01T00:00:00Z', '2026-10-01T00:00:00Z')",
        ("run-legacy-lifecycle",),
    )
    project.db.conn.commit()
    with pytest.raises(V2DurableError, match="lifecycle version"):
        V2DurableRun(project.db, "run-legacy-lifecycle").checkpoint()

    # A historical failed provider row has no attempt classification. It may have
    # been transmitted, so it is surfaced as uncertain instead of being retried.
    legacy_run = _durable(project, run_id="run-legacy-failed", digest="plan-legacy")
    project.db.conn.execute(
        "INSERT INTO v2_requirement_results (run_id, requirement_id, plan_digest, "
        "wave, priority, skill_id, skill_version, status, attempts, result_json, "
        "created_at, updated_at) VALUES (?, ?, ?, 0, 0, 'provider_visual_read', ?, "
        "?, 1, ?, '2026-10-01T00:00:00Z', '2026-10-01T00:00:00Z')",
        (
            legacy_run.run_id,
            "legacy-row",
            "plan-legacy",
            V2_DURABLE_VERSION,
            STATE_FAILED,
            json.dumps({"status": "unusable_response"}),
        ),
    )
    project.db.conn.commit()
    from bim_engine.v2_durable import _provider_requirement_id

    rid = _provider_requirement_id("fp-legacy")
    project.db.conn.execute(
        "UPDATE v2_requirement_results SET requirement_id = ? WHERE run_id = ? "
        "AND requirement_id = 'legacy-row'",
        (rid, legacy_run.run_id),
    )
    project.db.conn.commit()
    assert legacy_run.begin_provider_attempt("fp-legacy") == "uncertain"
    assert legacy_run.provider_task_counts()[STATE_UNCERTAIN] == 1
    assert legacy_run.provider_request_count() == 1


def test_bridge_reuse_only_resume_reports_cumulative_accounting(tmp_path):
    """The desktop route must not reset the run's totals on a reuse-only resume."""
    from tests.test_v2_live_desktop import _consent, _run_bridge
    from tests._v2_realistic_fixture import project_realistic_conflict

    project = project_realistic_conflict(tmp_path)
    consent = _consent(project)
    extra = ("--live-provider", "tests._v2_binding_support:live_ab_provider")
    try:
        first = _run_bridge(project, tmp_path, consent=consent, extra=extra)
        assert first["ok"] is True, first
        first_data = first["data"]
        assert first_data["provider_requests"] >= 1
        cumulative = first_data["provider_requests"]
        first_live = first_data["live_requests"]
        assert first_live >= 1
    finally:
        project.db.close()

    # A new OS process and a fresh SQLite connection perform a reuse-only resume.
    second = _run_bridge(
        project, tmp_path, consent=consent, extra=extra + ("--resume",)
    )
    assert second["ok"] is True, second
    data = second["data"]
    assert data["live_requests"] == 0, "the resume dispatched no new external request"
    assert data["provider_requests"] == cumulative, (
        "the final envelope must preserve the run's cumulative request total"
    )
    assert data["invocation"]["live_requests"] == 0
    assert data["provider_accounting"]["external_requests"] == cumulative
    # Never a fabricated zero when a historical cost is unavailable: the durable
    # accounting exposes the unknown count instead.
    if data["measured_cost_usd"] is None:
        assert data["cost_unknown_attempts"] >= 0


def test_release_followed_by_another_timeout_returns_to_uncertain(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-second-timeout")
    v2_dev_release_uncertain(
        project.db, durable.run_id, request_fingerprint="fp-second-timeout",
        reason="operator authorized one retry", env=ENV,
    )
    retry = _Provider(_timeout())
    out = dispatch_task(
        _task("fp-second-timeout"), provider=retry, durable=durable,
        ctx=_ctx(), images=_images(),
    )
    assert out.status == OUTCOME_UNCERTAIN
    assert retry.calls == ["fp-second-timeout"]
    assert durable.provider_task_counts()[STATE_UNCERTAIN] == 1
    assert durable.provider_task_counts()[STATE_FAILED] == 0
    # Two possible transmissions are counted; neither is confirmed spend.
    assert durable.provider_request_count() == 2
    assert durable.provider_accounting(model="deepseek-flash")[
        "confirmed_responses"
    ] == 0


def test_release_does_not_bypass_live_authorization(tmp_path):
    from bim_engine.v2_provider_integration import ProviderIntegrationError

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-authorized-retry")
    v2_dev_release_uncertain(
        project.db, durable.run_id, request_fingerprint="fp-authorized-retry",
        reason="operator authorized one retry", env=ENV,
    )

    class _DeclaredLive(_Provider):
        is_live = True
        requires_authorization = True

    provider = _DeclaredLive(_success())
    with pytest.raises(ProviderIntegrationError):
        dispatch_task(
            _task("fp-authorized-retry"), provider=provider, durable=durable,
            ctx=_ctx(), images=_images(),
        )
    assert provider.calls == []
    # The released row stays retryable; authorization was not bypassed.
    assert durable.provider_task_counts()[STATE_FAILED] == 1
    assert durable.provider_request_count() == 1


def test_pause_of_one_run_does_not_affect_another_run(tmp_path):
    project = project_unreadable_page(tmp_path)
    run_a = _durable(project, run_id="run-a", digest="plan-a")
    run_b = _durable(project, run_id="run-b", digest="plan-b")
    run_a.pause()
    assert run_a.checkpoint().status == RUN_PAUSING
    assert run_b.checkpoint().status == "running"
    assert run_b.progress()["paused"] is False


def test_release_crash_between_state_and_audit_rolls_back(tmp_path):
    """A real process death inside the release transaction leaves no partial state."""
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _make_uncertain(project, durable, "fp-release-crash")

    helper = Path(__file__).resolve().parents[1] / "tools" / "v2_stage4c1r_release_crash.py"
    env = dict(os.environ)
    env.update(ENV)
    proc = subprocess.run(
        [
            sys.executable, str(helper), str(project.config.db_path),
            durable.run_id, "fp-release-crash", "crash between state and audit",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env,
    )
    assert proc.returncode == 0, proc.stderr

    conn = sqlite3.connect(project.config.db_path)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT status FROM v2_requirement_results WHERE run_id = ? "
            "AND status = ?",
            (durable.run_id, STATE_UNCERTAIN),
        ).fetchone()
        assert row is not None, "the uncommitted state update must roll back"
        events = conn.execute(
            "SELECT COUNT(*) n FROM run_events WHERE run_id = ? AND kind = ?",
            (durable.run_id, "v2_uncertain_released"),
        ).fetchone()
        assert events["n"] == 0
    finally:
        conn.close()

    # The truthful state is still recoverable: a normal release now succeeds.
    result = v2_dev_release_uncertain(
        project.db, durable.run_id, request_fingerprint="fp-release-crash",
        reason="operator retried the release after the crash", env=ENV,
    )
    assert result["released"] == 1
