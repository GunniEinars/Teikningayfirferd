"""CORE 3B-F — phase-scoped visual status / resume checkpoint.

The desktop Full Review bug was caused by forwarding ``--resume`` to the V1
visual step when the run had no durable ``phase=full`` visual run. These tests
prove the engine-side authority the shell now consults: the latest comparison
run is not a full visual checkpoint, and resuming a nonexistent full run still
fails closed (the shell is responsible for not asking it to).
"""

from __future__ import annotations

import pytest

from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_PHASE,
    _ensure_visual_run,
)
from bim_engine.visual_controller import VisualController, VisualRunNotFoundError
from bim_engine.visual_store import VisualStore
from tests.test_visual_controller import _controller, _plan_page_pages, _setup


def test_phase_scoped_status_does_not_treat_a_comparison_run_as_full(tmp_path):
    db, cfg, run_id, _mapping, _src = _setup(tmp_path, _plan_page_pages())
    _ensure_visual_run(
        VisualStore(db),
        run_id,
        index_digest="index-digest",
        input_digest="input-digest",
    )
    controller = VisualController(db, cfg, provider=None)

    latest = controller.status(run_id)
    assert latest["phase"] == NATIVE_DIMENSION_COMPARISON_PHASE

    full = controller.status(run_id, phase="full")
    assert full["visual_run_id"] is None
    assert full["status"] == "not_started"
    db.close()


def test_resume_without_a_full_visual_run_still_fails_closed(tmp_path):
    # The engine must keep refusing a resume it cannot honour. The correction is
    # made by the job step, which no longer forwards --resume in this state; it
    # does not weaken this boundary.
    db, cfg, run_id, _mapping, _src = _setup(tmp_path, _plan_page_pages())
    _ensure_visual_run(
        VisualStore(db),
        run_id,
        index_digest="index-digest",
        input_digest="input-digest",
    )
    controller = _controller(db, cfg, {})
    with pytest.raises(VisualRunNotFoundError):
        controller.run(run_id, phase="full", resume=True)
    db.close()
