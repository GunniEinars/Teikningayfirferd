"""Stage 4C-1R2-F1: legacy provider attempt accounting correction regressions.

The independent Stage 4C-1R2 review reproduced one remaining defect (F1): when
``begin_provider_attempt`` conservatively reclassifies a pre-history legacy
``failed`` provider row to ``uncertain``, the synthetic
``reclassified_legacy_unknown`` history marker made the accounting projection take
the "history is present" path. The durable attempt counter (five historical
attempts) was ignored, so the reported external/unclassified totals dropped from
five to one, ``history_limited`` became false, and the per-content retry budget
dropped from five to two without any external activity.

These regressions exercise the production durable ledger, the production retry
budget projection, the production accounting envelope and a fresh OS process. They
use disposable synthetic SQLite databases and persisted rows only; no live
provider, installed application, credential or production data is touched.

They fail against the reviewed Stage 4C-1R2 baseline and pass only after the
bounded F1 correction.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.v2_dev_runtime import ENV_V2_DEV, ENV_V2_SYNTHETIC_ROOTS
from bim_engine.v2_durable import (
    ATTEMPT_NOT_DISPATCHED,
    ATTEMPT_RESPONSE_RECEIVED,
    STATE_COMPLETED,
    STATE_FAILED,
    STATE_UNCERTAIN,
    V2_DURABLE_VERSION,
    V2_PROVIDER_ACCOUNTING_VERSION,
    _provider_requirement_id,
)

from tests.test_v2_stage4c1r_remediation import _durable
from tests._v2_phase5_fixtures import project_unreadable_page

ENV = {
    ENV_V2_DEV: "1",
    ENV_V2_SYNTHETIC_ROOTS: os.environ.get("TEMP") or os.environ.get("TMP") or ".",
}

_PROVENANCE = {"provider": "deepseek", "model": "deepseek-flash"}


def _seed_legacy_row(
    project,
    durable,
    fingerprint: str,
    *,
    attempts: int,
    status: str = STATE_FAILED,
    content_key: str = "CK-f1",
    history: list | None = None,
    usage: dict | None = None,
    attempt_class: str | None = None,
):
    """Persist a pre-history provider row (no synthetic marker unless supplied).

    The provider provenance is a live-shaped legacy context and there is no
    ``provider_live`` flag, so the projection's conservative provider-kind
    fallback classifies it as possibly external.
    """
    payload = {
        "status": "unusable_response",
        "content_key": content_key,
        "provenance": dict(_PROVENANCE),
    }
    if history is not None:
        payload["attempt_history"] = list(history)
    if usage is not None:
        payload["usage"] = dict(usage)
    if attempt_class is not None:
        payload["attempt_class"] = attempt_class
    project.db.conn.execute(
        "INSERT INTO v2_requirement_results (run_id, requirement_id, plan_digest, "
        "wave, priority, skill_id, skill_version, status, attempts, result_json, "
        "created_at, updated_at) VALUES (?, ?, ?, 0, 0, 'provider_visual_read', ?, "
        "?, ?, ?, '2026-10-01T00:00:00Z', '2026-10-01T00:00:00Z')",
        (
            durable.run_id,
            _provider_requirement_id(fingerprint),
            durable._plan_digest(),
            V2_DURABLE_VERSION,
            status,
            attempts,
            json.dumps(payload, sort_keys=True, ensure_ascii=False),
        ),
    )
    project.db.conn.commit()
    return fingerprint


def _accounting(durable):
    return durable.provider_accounting(model="deepseek-flash")


def _history(outcome: str, *, attempt_class: str, attempt: int = 1, usage=None):
    entry = {
        "outcome": outcome,
        "attempt_class": attempt_class,
        "attempt": attempt,
        "at": "2026-10-01T00:00:00Z",
    }
    if usage is not None:
        entry["usage"] = dict(usage)
    return entry


# ---------------------------------------------------------------------------
# F1 core reproduction and no-count-loss invariants
# ---------------------------------------------------------------------------


def test_f1_no_dispatch_reclassification_preserves_five_legacy_attempts(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-five", attempts=5)

    before = _accounting(durable)
    assert before["external_requests"] == 5
    assert before["unclassified_attempts"] == 5
    assert before["history_limited"] is True
    assert before["history_incomplete_rows"] == 1
    assert before.get("history_legacy_rows") == 0
    assert durable.provider_failed_attempts_by_content("CK-f1") == 5
    assert durable.provider_request_count() == 5

    # A conservative no-dispatch reclassification; nothing is sent.
    assert durable.begin_provider_attempt(fp) == "uncertain"

    after = _accounting(durable)
    assert after["external_requests"] == 5, (
        "a no-dispatch reclassification must not reduce the historical total"
    )
    assert after["cumulative_external_attempts"] == 5
    assert after["possibly_external_attempts"] == 5
    assert after["unclassified_attempts"] == 5
    assert after["history_limited"] is True
    assert after.get("history_legacy_rows") == 1
    assert after["history_incomplete_rows"] == 0
    assert after["history_truncated_rows"] == 0
    assert after["confirmed_response_attempts"] == 0
    assert after["failed_attempts"] == 0, "do not fabricate five known responses"
    assert after["uncertain_attempts"] == 1
    assert after["current_request_status"] == {STATE_UNCERTAIN: 1}
    assert after["unresolved_uncertain_requests"] == 1
    assert after["measured_cost_usd"] is None
    assert after["uncertain_cost_usd"] is None
    assert after["cost_unknown_attempts"] == 5
    assert durable.provider_failed_attempts_by_content("CK-f1") == 5
    assert durable.provider_request_count() == 5, (
        "the durable experiment-wide ceiling must not decrease"
    )


@pytest.mark.parametrize("attempts", [1, 2, 5])
def test_f1_legacy_counts_one_two_five_survive_reclassification(tmp_path, attempts):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, f"fp-f1-n{attempts}", attempts=attempts)

    before = _accounting(durable)
    assert before["external_requests"] == attempts
    assert before["unclassified_attempts"] == attempts
    assert before["history_limited"] is True
    assert durable.provider_failed_attempts_by_content("CK-f1") == attempts

    assert durable.begin_provider_attempt(fp) == "uncertain"

    after = _accounting(durable)
    assert after["external_requests"] == attempts
    assert after["unclassified_attempts"] == attempts
    assert after["history_limited"] is True
    assert after.get("history_legacy_rows") == 1
    assert after["measured_cost_usd"] is None
    assert after["cost_unknown_attempts"] == attempts
    assert durable.provider_failed_attempts_by_content("CK-f1") == attempts


# ---------------------------------------------------------------------------
# Release and later-attempt arithmetic
# ---------------------------------------------------------------------------


def test_f1_legacy_marker_then_authorized_release_preserves_totals(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-release", attempts=5)

    assert durable.begin_provider_attempt(fp) == "uncertain"
    released = durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator reviewed the legacy uncertainty",
        authorized_by="synthetic-test-operator",
    )
    assert released["released"] == 1
    assert released["attempts_at_release"] == 5

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 5
    assert accounting["unclassified_attempts"] == 5
    assert accounting["released_uncertain_attempts"] == 1
    assert accounting["history_limited"] is True
    assert accounting.get("history_legacy_rows") == 1
    assert accounting["measured_cost_usd"] is None
    assert accounting["uncertain_cost_usd"] is None
    assert durable.provider_failed_attempts_by_content("CK-f1") == 5
    assert durable.provider_request_count() == 5


def test_f1_legacy_marker_then_later_committed_response_totals_six(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-later-success", attempts=5)

    assert durable.begin_provider_attempt(fp) == "uncertain"
    durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator authorized one retry",
        authorized_by="synthetic-test-operator",
    )
    assert durable.begin_provider_attempt(fp, content_key="CK-f1") == "started"
    durable.commit_provider_result(
        fp,
        {
            "status": "dispatched",
            "usage": {"input_tokens": 10, "cost_estimate": 0.02},
            "provenance": dict(_PROVENANCE),
            "provider_live": True,
        },
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 6, (
        "five legacy attempts plus one genuinely recorded later response"
    )
    assert accounting["confirmed_response_attempts"] == 1
    assert accounting["failed_attempts"] == 0
    assert accounting["uncertain_attempts"] == 1
    assert accounting["unclassified_attempts"] == 5
    assert accounting.get("history_legacy_rows") == 1
    assert accounting["history_limited"] is True
    assert accounting["measured_cost_usd"] == pytest.approx(0.02)
    assert accounting["uncertain_cost_usd"] is None
    assert accounting["cost_unknown_attempts"] == 5
    assert accounting["current_request_status"] == {STATE_COMPLETED: 1}
    assert durable.provider_request_count() == 6
    assert durable.provider_failed_attempts_by_content("CK-f1") == 5, (
        "the successful later response is not a budget-relevant failure"
    )


def test_f1_legacy_marker_then_later_known_failure_totals_six(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-later-failure", attempts=5)

    assert durable.begin_provider_attempt(fp) == "uncertain"
    durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator authorized one retry",
        authorized_by="synthetic-test-operator",
    )
    assert durable.begin_provider_attempt(fp, content_key="CK-f1") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "unusable_response",
            "attempt_class": ATTEMPT_RESPONSE_RECEIVED,
            "usage": {"input_tokens": 5, "cost_estimate": 0.01},
            "provenance": dict(_PROVENANCE),
            "provider_live": True,
        },
        increment_attempts=False,
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 6
    assert accounting["confirmed_response_attempts"] == 1
    assert accounting["failed_attempts"] == 1
    assert accounting["uncertain_attempts"] == 1
    assert accounting["unclassified_attempts"] == 5
    assert accounting.get("history_legacy_rows") == 1
    assert accounting["history_limited"] is True
    assert accounting["measured_cost_usd"] == pytest.approx(0.01)
    assert accounting["uncertain_cost_usd"] is None
    assert accounting["cost_unknown_attempts"] == 5
    assert durable.provider_request_count() == 6
    assert durable.provider_failed_attempts_by_content("CK-f1") == 6


# ---------------------------------------------------------------------------
# Complete, truncated and contradictory history distinctions
# ---------------------------------------------------------------------------


def test_f1_complete_history_and_matching_counter_are_not_double_counted(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    history = [
        _history("in_flight", attempt_class="in_flight", attempt=1),
        _history(
            "failed",
            attempt_class=ATTEMPT_RESPONSE_RECEIVED,
            attempt=1,
            usage={"input_tokens": 3, "cost_estimate": 0.01},
        ),
        _history("in_flight", attempt_class="in_flight", attempt=2),
        _history(
            "failed",
            attempt_class=ATTEMPT_RESPONSE_RECEIVED,
            attempt=2,
            usage={"input_tokens": 4, "cost_estimate": 0.02},
        ),
    ]
    _seed_legacy_row(
        project, durable, "fp-f1-complete", attempts=2, history=history
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 2
    assert accounting["confirmed_response_attempts"] == 2
    assert accounting["failed_attempts"] == 2
    assert accounting["unclassified_attempts"] == 0
    assert accounting["history_limited"] is False
    assert accounting.get("history_legacy_rows") == 0
    assert accounting["measured_cost_usd"] == pytest.approx(0.03)
    assert durable.provider_failed_attempts_by_content("CK-f1") == 2


def _truncated_history(count: int):
    return [
        _history(
            "failed",
            attempt_class=ATTEMPT_RESPONSE_RECEIVED,
            attempt=i + 1,
        )
        for i in range(count)
    ]


@pytest.mark.parametrize("history_len", [100, 101])
def test_f1_truncated_history_at_and_above_the_boundary_is_reconciled(
    tmp_path, history_len
):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    attempts = history_len + 5
    _seed_legacy_row(
        project,
        durable,
        f"fp-f1-truncated-{history_len}",
        attempts=attempts,
        history=_truncated_history(history_len),
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == attempts
    assert accounting["confirmed_response_attempts"] == history_len
    assert accounting["failed_attempts"] == history_len
    assert accounting["unclassified_attempts"] == 5, (
        "the five attempts dropped by the bounded history stay conservatively "
        "classified, never fabricated into known responses"
    )
    assert accounting["history_truncated_rows"] == 1
    assert accounting["history_limited"] is True
    assert durable.provider_failed_attempts_by_content("CK-f1") == attempts


def test_f1_counter_larger_than_retained_history_is_incomplete_not_double(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _seed_legacy_row(
        project,
        durable,
        "fp-f1-counter-gap",
        attempts=5,
        history=_truncated_history(2),
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 5
    assert accounting["confirmed_response_attempts"] == 2
    assert accounting["failed_attempts"] == 2
    assert accounting["unclassified_attempts"] == 3
    assert accounting["history_incomplete_rows"] == 1
    assert accounting["history_limited"] is True
    assert durable.provider_failed_attempts_by_content("CK-f1") == 5


# ---------------------------------------------------------------------------
# Local refusals, abandoned reservations and cost uncertainty
# ---------------------------------------------------------------------------


def test_f1_proven_local_not_dispatched_events_stay_non_external(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-f1-local-refusal"

    assert durable.begin_provider_attempt(fp, content_key="CK-f1") == "started"
    durable.record_provider_attempt(
        fp,
        {
            "status": "provider_refused",
            "attempt_class": ATTEMPT_NOT_DISPATCHED,
            "provenance": dict(_PROVENANCE),
        },
        increment_attempts=False,
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 0
    assert accounting["not_dispatched_attempts"] == 1
    assert accounting["failed_attempts"] == 0
    assert accounting["uncertain_attempts"] == 0
    assert accounting["unclassified_attempts"] == 0
    assert accounting["history_limited"] is False
    assert accounting["measured_cost_usd"] is None
    assert accounting["uncertain_cost_usd"] is None
    assert durable.provider_failed_attempts_by_content("CK-f1") == 0
    assert durable.provider_request_count() == 0


def test_f1_legacy_counter_with_proven_refusal_does_not_become_external(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    _seed_legacy_row(
        project,
        durable,
        "fp-f1-refusal-counter",
        attempts=1,
        history=[
            _history("in_flight", attempt_class="in_flight", attempt=1),
            _history(
                "not_dispatched",
                attempt_class=ATTEMPT_NOT_DISPATCHED,
                attempt=1,
            ),
        ],
        attempt_class=ATTEMPT_NOT_DISPATCHED,
    )

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 0, (
        "a proven local refusal must not become external merely because a legacy "
        "counter exists"
    )
    assert accounting["not_dispatched_attempts"] == 1
    assert accounting["history_limited"] is False
    assert durable.provider_failed_attempts_by_content("CK-f1") == 0
    assert durable.provider_request_count() == 1  # the legacy counter itself


def test_f1_abandoned_pre_send_reservations_consume_no_budget(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = "fp-f1-abandoned"

    assert durable.begin_provider_attempt(fp, content_key="CK-f1") == "started"
    assert durable.abandon_provider_attempt(fp, reason="pre-send pause") is True

    accounting = _accounting(durable)
    assert accounting["external_requests"] == 0
    assert accounting["not_dispatched_attempts"] == 1
    assert accounting["history_limited"] is False
    assert durable.provider_failed_attempts_by_content("CK-f1") == 0
    assert durable.provider_request_count() == 0


def test_f1_legacy_unknown_attempts_create_no_measured_or_tentative_cost(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(
        project,
        durable,
        "fp-f1-cost",
        attempts=5,
        usage={"input_tokens": 900, "output_tokens": 100, "cost_estimate": 1.25},
    )

    assert durable.begin_provider_attempt(fp) == "uncertain"
    accounting = _accounting(durable)
    assert accounting["external_requests"] == 5
    assert accounting["measured_cost_usd"] is None, (
        "historical uncertainty must never become measured spend"
    )
    assert accounting["uncertain_cost_usd"] is None
    assert accounting["tentative_uncertain_cost_usd"] is None
    assert accounting["measured_outcomes"] == 0
    assert accounting["cost_unknown_attempts"] == 5


# ---------------------------------------------------------------------------
# Fresh process, runtime envelope and bridge exposure
# ---------------------------------------------------------------------------


def test_f1_corrected_totals_survive_a_fresh_process_reopen(tmp_path):
    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-reopen", attempts=5)

    assert durable.begin_provider_attempt(fp) == "uncertain"
    durable.release_uncertain(
        request_fingerprint=fp,
        reason="operator authorized one retry",
        authorized_by="synthetic-test-operator",
    )
    assert durable.begin_provider_attempt(fp, content_key="CK-f1") == "started"
    durable.commit_provider_result(
        fp,
        {
            "status": "dispatched",
            "usage": {"input_tokens": 10, "cost_estimate": 0.02},
            "provenance": dict(_PROVENANCE),
            "provider_live": True,
        },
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
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    data = json.loads(completed.stdout)
    accounting = data["accounting"]
    assert accounting["external_requests"] == 6
    assert accounting["confirmed_response_attempts"] == 1
    assert accounting["uncertain_attempts"] == 1
    assert accounting["unclassified_attempts"] == 5
    assert accounting.get("history_legacy_rows") == 1
    assert accounting["history_limited"] is True
    assert accounting["measured_cost_usd"] == pytest.approx(0.02)
    assert accounting["cost_unknown_attempts"] == 5
    assert accounting["accounting_version"] == V2_PROVIDER_ACCOUNTING_VERSION
    assert data["provider_request_count"] == 6


def test_f1_runtime_envelope_exposes_the_corrected_projection(tmp_path):
    from bim_engine.v2_dev_runtime import aggregate_run_accounting

    project = project_unreadable_page(tmp_path)
    durable = _durable(project)
    fp = _seed_legacy_row(project, durable, "fp-f1-envelope", attempts=5)
    assert durable.begin_provider_attempt(fp) == "uncertain"

    durable_accounting = durable.provider_accounting(model="deepseek-flash")
    envelope = aggregate_run_accounting(
        [], model="deepseek-flash", durable_accounting=durable_accounting
    )

    assert envelope["provider_requests"] == 5
    assert envelope["provider_usage"]["cumulative_external_attempts"] == 5
    assert envelope["unclassified_attempts"] == 5
    assert envelope.get("history_legacy_rows") == 1
    assert envelope["history_limited"] is True
    assert envelope["accounting_version"] == V2_PROVIDER_ACCOUNTING_VERSION
    assert envelope["provider_usage"]["external_requests"] == 5
    assert envelope["provider_usage"]["unclassified_attempts"] == 5
    assert envelope["cost_unknown_attempts"] == 5


def test_f1_real_bridge_exposes_the_legacy_history_fields(tmp_path):
    """The actual desktop bridge subprocess carries the marker semantics.

    The bridge's raw ``provider_accounting`` object is the production projection,
    so the new diagnostic field is present for an ordinary (non-legacy) run with
    zero marker rows. The nonzero marker projection itself is exercised by the
    runtime-envelope and fresh-process tests above.
    """
    from tests.test_v2_live_desktop import _consent, _run_bridge
    from tests._v2_realistic_fixture import project_realistic_conflict

    project = project_realistic_conflict(tmp_path)
    consent = _consent(project)
    extra = ("--live-provider", "tests._v2_binding_support:live_ab_provider")
    try:
        result = _run_bridge(project, tmp_path, consent=consent, extra=extra)
        assert result["ok"] is True, result
        data = result["data"]
        accounting = data["provider_accounting"]
        assert accounting.get("history_legacy_rows") == 0
        assert accounting["history_limited"] is False
        assert data.get("history_legacy_rows") == 0
        assert data["history_limited"] is False
        assert data["accounting_version"] == V2_PROVIDER_ACCOUNTING_VERSION
    finally:
        project.db.close()
