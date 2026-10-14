"""Phase 7 safety correction — the "active workers" gauge must be truthful.

The concurrent dispatcher deliberately keeps a bounded prefetch window of up to
``2 x max_concurrency`` tasks *claimed* (marked ``running`` in the database) so
the worker threads never idle. The live-progress payload previously reported
that raw claim count as ``workers.active``, which could read as
``active > max_concurrency`` — an inaccurate worker count.

``workers.active`` must instead report the number of tasks genuinely executing,
which is bounded by the configured worker count. These tests pin that:

* the pure bound helper (the exact regression that produced the report);
* a deterministic integration test that persists the real prefetch-window state
  (``running`` = 2 x concurrency) and asserts the production
  ``VisualController.status`` payload still never reports an ``active`` count
  above ``max_concurrency``.
"""

from __future__ import annotations

from bim_engine.visual_controller import active_worker_count
from bim_engine.visual_planning import VisualBudget

from tests.test_phase7_concurrency import (
    _controller,
    _responses,
    _setup,
)


# ---------------------------------------------------------------------------
# Pure bound helper
# ---------------------------------------------------------------------------


def test_active_workers_is_bounded_by_concurrency() -> None:
    # The claim count may exceed the worker count; the reported active count must
    # not.
    assert active_worker_count(8, 4) == 4
    assert active_worker_count(16, 8) == 8
    assert active_worker_count(2, 4) == 2
    assert active_worker_count(1, 1) == 1
    assert active_worker_count(0, 4) == 0
    # The reported regression exactly.
    assert active_worker_count(8, 4) < 8


def test_active_workers_without_a_known_bound_is_reported_as_claimed() -> None:
    # Older persisted budget data may not carry max_concurrency; never invent a
    # bound in that case.
    assert active_worker_count(5, None) == 5
    assert active_worker_count(5, 0) == 5
    assert active_worker_count(5, "bogus") == 5


# ---------------------------------------------------------------------------
# Integration: the reported live value with a real prefetch-window state
# ---------------------------------------------------------------------------


def test_live_progress_active_never_exceeds_concurrency(tmp_path) -> None:
    db, cfg, run_id, mapping, _src = _setup(tmp_path, n=12)
    vc, _ = _controller(db, cfg, _responses(mapping), concurrency=4)
    vrid, _tasks, _est = vc.plan(
        run_id, phase="discovery", budget=VisualBudget(max_concurrency=4)
    )

    # Reproduce the dispatcher's bounded prefetch window exactly: claim
    # `2 x max_concurrency` tasks as `running` without executing them. This is
    # the persisted state that previously made the gauge read `8 / 4`.
    for _ in range(8):
        assert vc.store.claim_next_pending(vrid) is not None, "not enough planned tasks"

    counts = vc.store.task_counts(vrid)
    assert counts.get("running", 0) == 8, counts

    status = vc.status(run_id, vrid)
    assert status["task_states"]["running"] == 8
    workers = status["progress"]["workers"]
    assert workers["max_concurrency"] == 4
    assert workers["active"] <= 4, (
        f"active ({workers['active']}) must never exceed max_concurrency (4)"
    )
    db.close()
