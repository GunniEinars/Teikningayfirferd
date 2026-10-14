"""Phase 8 qualification tool: live-fallback measurement (offline, read-only).

These tests exercise ``tools.phase8_qualification`` against small in-memory
databases that mimic the persisted ``visual_runs`` / ``visual_tasks`` /
``visual_usage`` schema. They cover matching data, changed data, genuinely zero
usage, missing usage, and correct run selection, plus the measured /
recorded_historical_baseline / unavailable distinction.
"""

from __future__ import annotations

import sqlite3

from tools.phase8_qualification import (
    LIVE_FALLBACK_COST_USD,
    LIVE_FALLBACK_MODEL_TASKS,
    LIVE_FALLBACK_SOURCE_RUN,
    LIVE_FALLBACK_TOTAL_TOKENS,
    _live_fallback_status,
    build_live_fallback,
    measure_live_fallback,
)

OTHER_RUN = "vis-20260101-000000-deadbeef"


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE visual_runs (
            visual_run_id TEXT PRIMARY KEY,
            skills_enabled INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE visual_tasks (
            task_id INTEGER PRIMARY KEY,
            visual_run_id TEXT NOT NULL,
            run_id TEXT,
            task_kind TEXT,
            status TEXT,
            skill_id TEXT,
            skill_version TEXT
        );
        CREATE TABLE visual_usage (
            usage_id INTEGER PRIMARY KEY,
            visual_run_id TEXT NOT NULL,
            task_id INTEGER,
            total_tokens INTEGER,
            cost_estimate REAL
        );
        """
    )
    return conn


def _add_run(conn, visual_run_id, skills_enabled=1):
    conn.execute(
        "INSERT INTO visual_runs (visual_run_id, skills_enabled) VALUES (?, ?)",
        (visual_run_id, skills_enabled),
    )


def _add_task(conn, task_id, visual_run_id, skill_id="dimension_consistency"):
    conn.execute(
        "INSERT INTO visual_tasks "
        "(task_id, visual_run_id, run_id, task_kind, status, skill_id, skill_version) "
        "VALUES (?, ?, 'run-1', 'observation_extract', 'completed', ?, '1.0.0')",
        (task_id, visual_run_id, skill_id),
    )


def _add_usage(conn, usage_id, visual_run_id, task_id, total_tokens, cost):
    conn.execute(
        "INSERT INTO visual_usage "
        "(usage_id, visual_run_id, task_id, total_tokens, cost_estimate) "
        "VALUES (?, ?, ?, ?, ?)",
        (usage_id, visual_run_id, task_id, total_tokens, cost),
    )


def _seed_accepted(conn):
    """The accepted live fallback: 2 tasks, 3,910 tokens, $0.00130056."""
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 311, LIVE_FALLBACK_SOURCE_RUN)
    _add_usage(conn, 1, LIVE_FALLBACK_SOURCE_RUN, 310, 1861, 0.00053118)
    _add_usage(conn, 2, LIVE_FALLBACK_SOURCE_RUN, 311, 2049, 0.00076938)


def test_matching_data_is_measured_and_matches_recorded_baseline():
    conn = _db()
    _seed_accepted(conn)

    m = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert m is not None
    assert m["model_tasks"] == LIVE_FALLBACK_MODEL_TASKS == 2
    assert m["total_tokens"] == LIVE_FALLBACK_TOTAL_TOKENS == 3910
    assert m["tasks_with_usage"] == 2
    assert m["usage_complete"] is True
    assert m["cost_estimate_usd"] == LIVE_FALLBACK_COST_USD == 0.0013

    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["model_tasks"] == 2
    assert block["tasks_with_usage"] == 2
    assert block["usage_complete"] is True
    assert block["total_tokens"] == 3910
    assert block["measured"]["matches_recorded_baseline"] is True
    # The recorded baseline is still preserved and labelled as not newly measured.
    recorded = block["recorded_historical_baseline"]
    assert recorded["model_tasks"] == LIVE_FALLBACK_MODEL_TASKS
    assert recorded["total_tokens"] == LIVE_FALLBACK_TOTAL_TOKENS
    assert recorded["cost_estimate_usd"] == LIVE_FALLBACK_COST_USD
    assert "NOT a per-run measurement" in recorded["note"]


def test_changed_data_reports_measured_and_does_not_match_baseline():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 311, LIVE_FALLBACK_SOURCE_RUN)
    _add_usage(conn, 1, LIVE_FALLBACK_SOURCE_RUN, 310, 2500, 0.002)
    _add_usage(conn, 2, LIVE_FALLBACK_SOURCE_RUN, 311, 2500, 0.002)

    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["total_tokens"] == 5000  # authoritative = measured, not the 3,910 constant
    assert block["measured"]["matches_recorded_baseline"] is False
    assert block["recorded_historical_baseline"]["total_tokens"] == 3910


def test_genuinely_zero_usage_is_measured_not_substituted():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 311, LIVE_FALLBACK_SOURCE_RUN)
    _add_usage(conn, 1, LIVE_FALLBACK_SOURCE_RUN, 310, 0, 0.0)
    _add_usage(conn, 2, LIVE_FALLBACK_SOURCE_RUN, 311, 0, 0.0)

    m = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert m is not None and m["total_tokens"] == 0 and m["usage_complete"] is True

    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["total_tokens"] == 0  # measured zero, never silently the 3,910 baseline
    assert block["measured"]["matches_recorded_baseline"] is False


def test_zero_skill_tasks_is_a_measured_zero():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 500, LIVE_FALLBACK_SOURCE_RUN, skill_id=None)  # model task, not skill-bound

    m = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert m is not None and m["model_tasks"] == 0
    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["model_tasks"] == 0 and block["total_tokens"] == 0


def test_missing_usage_falls_back_to_recorded_historical_baseline():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 311, LIVE_FALLBACK_SOURCE_RUN)
    # no visual_usage rows

    assert measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN) is None
    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "recorded_historical_baseline"
    assert block["measured"] is None
    assert block["model_tasks"] == LIVE_FALLBACK_MODEL_TASKS
    assert block["total_tokens"] == LIVE_FALLBACK_TOTAL_TOKENS
    assert block["recorded_historical_baseline"]["source_run"] == LIVE_FALLBACK_SOURCE_RUN


def test_absent_run_falls_back_to_recorded_historical_baseline():
    conn = _db()
    assert measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN) is None
    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "recorded_historical_baseline"
    assert block["measured"] is None


def test_partial_usage_is_flagged_incomplete():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 311, LIVE_FALLBACK_SOURCE_RUN)
    _add_usage(conn, 1, LIVE_FALLBACK_SOURCE_RUN, 310, 1861, 0.00053118)
    # task 311 has no usage row -> the total is partial, not complete

    m = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert m is not None
    assert m["model_tasks"] == 2 and m["tasks_with_usage"] == 1
    assert m["usage_complete"] is False

    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["usage_complete"] is False
    assert block["tasks_with_usage"] == 1
    assert block["note"].startswith("PARTIAL measurement")


def test_null_token_usage_is_not_a_measured_zero():
    conn = _db()
    _add_run(conn, LIVE_FALLBACK_SOURCE_RUN)
    _add_task(conn, 310, LIVE_FALLBACK_SOURCE_RUN)
    _add_usage(conn, 1, LIVE_FALLBACK_SOURCE_RUN, 310, None, None)

    m = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert m is not None
    # unknown token/cost data is incomplete, never presented as a measured zero
    assert m["usage_complete"] is False
    block = build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    assert block["status"] == "measured"
    assert block["usage_complete"] is False


def test_incorrect_run_selection_is_isolated():
    conn = _db()
    _seed_accepted(conn)
    # A different skill run with different, larger usage must never leak into the
    # measurement for the accepted source run (correlation is on run_id AND task_id).
    _add_run(conn, OTHER_RUN)
    for tid, tokens in ((401, 100), (402, 200), (403, 300)):
        _add_task(conn, tid, OTHER_RUN)
        _add_usage(conn, tid, OTHER_RUN, tid, tokens, 0.0001)

    m_accepted = measure_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN)
    m_other = measure_live_fallback(conn, OTHER_RUN)
    assert (m_accepted["model_tasks"], m_accepted["total_tokens"]) == (2, 3910)
    assert (m_other["model_tasks"], m_other["total_tokens"]) == (3, 600)


def test_status_helper_distinguishes_unavailable():
    status, mt, tt, cost, note = _live_fallback_status(None, None)
    assert status == "unavailable"
    assert (mt, tt, cost) == (None, None, None)

    block = build_live_fallback(_db(), "vis-absent-run", recorded={})
    assert block["status"] == "unavailable"
    assert block["measured"] is None
    assert block["recorded_historical_baseline"] is None
