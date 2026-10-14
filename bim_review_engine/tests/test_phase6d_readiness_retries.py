"""Phase 6D readiness — bounded structured-response retry + honest parse status.

These tests exercise the **production** controller and a queueing scripted
provider, offline, to prove the remaining structured-response reliability
requirements:

* a non-empty provider response that is not parseable JSON is retried a small,
  finite number of times and recovered from a later valid response;
* the retry budget is bounded by the persisted per-task ``max_attempts`` and,
  when exhausted, the task fails honestly instead of silently accepting a
  malformed engineering observation;
* an ambiguous payload (two JSON documents) is never accepted, with or without
  retry;
* every raw response (including the malformed one) and a non-silent
  ``visual_format_retry`` audit event are preserved;
* ``visual_model_responses.parsed_ok`` honestly records success vs failure;
* a truncated response is not retried (the same request would truncate again);
* an already-completed task is not re-sent on resume;
* the bridge resolves an unset provider-retry budget to the provider's
  documented default while still honouring an explicit ``0``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.constants import VIS_PHASE_DISCOVERY
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import (
    ScriptedVisionProvider,
    VRESP_INCOMPLETE,
    VRESP_OK,
    VisionConfig,
    VisionResponse,
    VisionUsage,
)
from bim_engine.visual_controller import VisualController
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "99999-TC-902-20000-1-10-A41"

DISCOVERY_JSON = json.dumps({
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [{
        "observation_type": "visible_text",
        "text_seen": "OK",
        "image_x": 120,
        "image_y": 120,
        "evidence_text": "verbatim label 'OK' printed on the sheet",
        "confidence": "high",
        "requires_further_inspection": False,
    }],
    "potential_inconsistencies": [],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
})

# Two genuinely different documents on one stream: never one object.
AMBIGUOUS = '{"sheet_summary": {}}{"observations": []}'


def _setup(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(
        db, tmp_path,
        [{"rel_path": "plan.pdf", "spans": title_block_spans(A41)}],
        run_id="run-readiness-retries",
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def _vcfg():
    return VisionConfig(
        provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
        authorized=True, adaptive_tiling=False,
    )


class _SequenceProvider(ScriptedVisionProvider):
    """Scripted provider that returns a queued (text, finish_reason) sequence.

    Once the queue is exhausted the last entry is repeated, so the *same* request
    can be answered differently on a retry, exactly like a live provider.
    """

    def __init__(self, sequence, cost=None):
        super().__init__(authorized=True)
        assert sequence
        self._sequence = list(sequence)
        self._cost = cost
        self.calls = 0

    def analyze(self, request):
        index = min(self.calls, len(self._sequence) - 1)
        text, finish = self._sequence[index]
        self.calls += 1
        truncated = finish == "length"
        return VisionResponse(
            ok=True,
            transport_status=VRESP_INCOMPLETE if truncated else VRESP_OK,
            text=text,
            provider=self.kind,
            model=self.model,
            finish_reason=finish,
            usage=VisionUsage(
                images=len(request.images),
                # A non-None cost makes the controller record per-attempt usage,
                # which is what an explicit budget is measured against.
                cost_estimate=self._cost,
                currency="USD" if self._cost is not None else None,
            ),
        )


class _FirstMalformedThenValid(_SequenceProvider):
    def __init__(self):
        super().__init__([("not json at all", "stop"), (DISCOVERY_JSON, "stop")])


def _controller(db, cfg, provider):
    return VisualController(db, cfg, vision_config=_vcfg(), provider=provider)


def _counts(db, vrid, *, parsed=None):
    sql = "SELECT COUNT(*) n FROM visual_model_responses WHERE visual_run_id = ?"
    params = [vrid]
    if parsed is not None:
        sql += " AND parsed_ok = ?"
        params.append(int(parsed))
    return db.conn.execute(sql, tuple(params)).fetchone()["n"]


# ---------------------------------------------------------------------------
# Bounded retry of a recoverable format failure
# ---------------------------------------------------------------------------


def test_malformed_then_valid_is_retried_and_completes(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _FirstMalformedThenValid()
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    assert outcome.tasks_failed == 0, outcome.to_dict()
    assert outcome.status == "completed"
    # Exactly one bounded retry across the run: the first malformed response was
    # retried, the valid response then completed the task.
    assert provider.calls == outcome.tasks_total + 1
    vrid = outcome.visual_run_id

    texts = {
        r["text_seen"]
        for r in db.conn.execute(
            "SELECT text_seen FROM visual_observations WHERE visual_run_id = ?", (vrid,)
        )
    }
    assert "OK" in texts

    # parsed_ok honestly distinguishes the failed attempt from the successful one,
    # and the original malformed bytes are preserved verbatim.
    rows = db.conn.execute(
        "SELECT raw_response, parsed_ok FROM visual_model_responses WHERE visual_run_id = ?",
        (vrid,),
    ).fetchall()
    assert any(r["parsed_ok"] == 1 for r in rows)
    assert any(
        r["raw_response"] == "not json at all" and r["parsed_ok"] == 0 for r in rows
    )

    # The retry decision is non-silent in the audit trail.
    events = [e for e in db.get_events(run_id) if e["kind"] == "visual_format_retry"]
    assert events
    assert "bounded technical" in events[0]["detail"]
    db.close()


def test_format_failure_is_bounded_and_reported_honestly(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([("not json at all", "stop")])
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    assert outcome.tasks_total >= 1
    assert outcome.tasks_failed == outcome.tasks_total
    # Bounded by the persisted per-task budget (planning default max_attempts=2),
    # so a permanently malformed provider can never make a task unbounded.
    assert provider.calls == outcome.tasks_total * 2
    vrid = outcome.visual_run_id
    assert _counts(db, vrid, parsed=0) >= 1
    assert _counts(db, vrid, parsed=1) == 0
    # Nothing was silently accepted from the malformed responses.
    n_obs = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert n_obs == 0
    # One retry decision per task (attempts - 1).
    events = [e for e in db.get_events(run_id) if e["kind"] == "visual_format_retry"]
    assert len(events) == outcome.tasks_total
    db.close()


def test_ambiguous_payload_is_never_accepted(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([(AMBIGUOUS, "stop")])
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    assert outcome.tasks_failed >= 1
    vrid = outcome.visual_run_id
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"] == 0
    assert _counts(db, vrid, parsed=1) == 0
    db.close()


# ---------------------------------------------------------------------------
# parsed_ok honest persistence and no-retry classes
# ---------------------------------------------------------------------------


def test_parsed_ok_records_success(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([(DISCOVERY_JSON, "stop")])
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    vrid = outcome.visual_run_id
    assert _counts(db, vrid, parsed=1) == outcome.tasks_total
    assert _counts(db, vrid, parsed=0) == 0
    db.close()


def test_truncation_is_not_retried(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([('{"observations": [', "length")])
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    assert outcome.tasks_failed == outcome.tasks_total >= 1
    # A truncation is incomplete, not a format failure: it is salvaged and
    # reported incomplete, never re-sent (the same request would truncate again).
    assert provider.calls == outcome.tasks_total
    assert not [e for e in db.get_events(run_id) if e["kind"] == "visual_format_retry"]
    db.close()


def test_unparsed_ok_row_is_never_reused_as_success(tmp_path):
    """An HTTP-OK but unparsed response must not count as a completed task.

    A provider response whose body is malformed still has ``ok = 1`` (the
    transport succeeded). The duplicate-call probe must key on the honest
    ``parsed_ok`` signal, so forcing that task back to pending and re-running it
    actually re-executes the request instead of silently completing the task with
    zero observations (a false ``full`` coverage).
    """
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([("not json at all", "stop")])
    vc = _controller(db, cfg, provider)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert first.tasks_failed >= 1
    vrid = first.visual_run_id
    # Rows exist with ok=1 (transport ok) but parsed_ok=0, and nothing was stored.
    assert _counts(db, vrid, parsed=1) == 0
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"] == 0

    # Force the failed work back to pending (as recovery does) and answer validly.
    db.conn.execute(
        "UPDATE visual_tasks SET status='pending' WHERE visual_run_id = ? AND status='failed'",
        (vrid,),
    )
    db.conn.commit()
    provider._sequence = [(DISCOVERY_JSON, "stop")]
    provider.calls = 0

    second = vc.run(run_id, visual_run_id=vrid, resume=True)
    assert provider.calls >= 1, "an unparsed response must never be reused as success"
    assert second.tasks_failed == 0
    assert _counts(db, vrid, parsed=1) >= 1
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"] >= 1
    db.close()


def test_completed_task_is_not_retried_on_resume(tmp_path):
    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _FirstMalformedThenValid()
    vc = _controller(db, cfg, provider)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    vrid = first.visual_run_id
    calls_after_first = provider.calls

    second = vc.run(run_id, visual_run_id=vrid, resume=True)
    assert second.visual_run_id == vrid
    assert provider.calls == calls_after_first, "completed requests must not be repeated"
    db.close()


def test_explicit_budget_suppresses_additional_retry(tmp_path):
    """A bounded retry must never breach an explicit caller ceiling.

    With no ceiling the retry always runs (see the success test); with an
    explicit ceiling the remaining allowance is re-checked before the extra
    call, and the task fails honestly instead of spending past the limit.
    """
    from bim_engine.visual_planning import VisualBudget

    db, cfg, run_id, _ = _setup(tmp_path)
    # First attempt records usage (images=1, cost=0.01); the retry would exceed
    # max_images=1.
    provider = _SequenceProvider([("not json at all", "stop"), (DISCOVERY_JSON, "stop")], cost=0.01)
    vc = _controller(db, cfg, provider)
    outcome = vc.run(
        run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_images=1)
    )
    assert outcome.tasks_total >= 1
    assert provider.calls == outcome.tasks_total, "no additional attempt beyond the ceiling"
    assert outcome.tasks_failed == outcome.tasks_total
    vrid = outcome.visual_run_id
    lim = [e for e in db.get_events(run_id) if e["kind"] == "visual_format_retry_budget_limited"]
    assert len(lim) == outcome.tasks_total
    assert not [e for e in db.get_events(run_id) if e["kind"] == "visual_format_retry"]
    assert _counts(db, vrid, parsed=0) >= 1
    db.close()


def test_plan_effective_followups_reports_candidate_count(tmp_path):
    """Finding 5: one planner pass provides both the tasks and the count."""
    from bim_engine.visual_planning import VisualPlanner

    db, cfg, run_id, _ = _setup(tmp_path)
    provider = _SequenceProvider([(DISCOVERY_JSON, "stop")])
    vc = _controller(db, cfg, provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    vrid = outcome.visual_run_id

    planner = VisualPlanner(db)
    raw = planner.plan_followup_inspection(run_id, vrid)
    stats: dict = {}
    tasks = planner.plan_effective_followups(run_id, vrid, stats=stats)
    # The count reported by the single pass matches a separate scan, so the
    # bridge can report planned/skipped without running the scan twice.
    assert stats["planned"] == len(raw)
    assert len(tasks) <= stats["planned"]
    db.close()


# ---------------------------------------------------------------------------
# Bridge retry configuration
# ---------------------------------------------------------------------------

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


@pytest.mark.skipif(not BRIDGE.is_file(), reason="bridge script not present")
def test_bridge_resolves_retry_budget(tmp_path):
    """An unset provider-retry budget uses the provider default; explicit 0 stays 0."""

    def resolve(provider_retries_literal: str) -> dict:
        out = tmp_path / f"retries-{provider_retries_literal}.json"
        code = (
            "import argparse, importlib.util, json\n"
            f"spec = importlib.util.spec_from_file_location('bim_bridge', r'{BRIDGE}')\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "ns = argparse.Namespace(provider='deepseek', model=None, base_url=None,\n"
            "    timeout_s=None, max_output_tokens=None, dpi=None, max_pixels=None,\n"
            "    authorize=True, authorize_collection=True, reasoning_effort=None,\n"
            "    image_detail=None, no_adaptive_tiling=False, data_dir='.',\n"
            f"    provider_retries={provider_retries_literal})\n"
            "cfg = m._vision_config_from_args(ns)\n"
            "open(r'" + str(out) + "', 'w').write(json.dumps(\n"
            "    {'raw': cfg.max_retries, 'effective': cfg.effective_max_retries()}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True
        )
        assert proc.returncode == 0, proc.stderr
        return json.loads(out.read_text())

    # Unset -> provider documented default (DeepSeek: 2), never 0.
    assert resolve("None") == {"raw": None, "effective": 2}
    # Explicit 0 is still exactly zero (Phase 5J correction preserved).
    assert resolve("0") == {"raw": 0, "effective": 0}
    assert resolve("3") == {"raw": 3, "effective": 3}
