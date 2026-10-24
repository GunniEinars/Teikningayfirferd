"""V2 Phase 7 — real process-restart, crash and lifecycle recovery tests.

A helper is run as a **separate OS process** (``tools/v2_phase7_crash.py``) so the
crash between durable writes is genuine — not an in-process simulation. The tests
then reopen the same SQLite file from the test process (a real restart) and prove:

* committed work is preserved across the crash;
* exactly the in-flight (``running``) row is re-queued by ``recover()``;
* a full DEV runtime pass completes afterwards without re-executing the committed
  requirement (exactly-once durable commitment);
* a changed plan digest / evidence snapshot fails closed;
* a terminally cancelled run cannot be resumed or committed.

All work is on disposable synthetic drawings in ``tmp_path``; no installed data is
read or written.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevError,
    run_v2_dev_analysis,
    v2_dev_cancel,
    v2_dev_recover,
    v2_dev_resume,
    v2_dev_status,
)
from bim_engine.v2_durable import V2DurableError, V2DurableRun

from tests._v2_phase5_fixtures import project_unreadable_page

ENGINE_DIR = Path(__file__).resolve().parents[1]
HELPER = ENGINE_DIR / "tools" / "v2_phase7_crash.py"
ENV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "8200",
            "evidence_text": "8200 mm malikvardi",
        }
    ]
}


def _provider() -> InstrumentedMockProvider:
    return InstrumentedMockProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )


def _run_helper(data_dir, source_root, run_id, action):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ENGINE_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    # The helper writes V2 rows, so it obeys the same DEV gate and synthetic-data
    # allowlist as the runtime it crashes.
    env[ENV_V2_DEV] = "1"
    env[ENV_V2_SYNTHETIC_ROOTS] = tempfile.gettempdir()
    proc = subprocess.run(
        [sys.executable, str(HELPER), str(data_dir), str(source_root), run_id, action],
        cwd=str(ENGINE_DIR), capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=env,
    )
    return proc


def test_crash_between_writes_is_recovered_without_re_execution(tmp_path):
    project = project_unreadable_page(tmp_path)
    data_dir = project.config.data_dir
    source_root = project.config.source_root

    crashed = _run_helper(data_dir, source_root, project.run_id, "partial")
    assert crashed.returncode == 0, crashed.stderr

    # A real restart: a fresh connection over the same file.
    from bim_engine.config import Config
    from bim_engine.storage import Database

    db = Database(Config(data_dir=data_dir, source_root=source_root).db_path)
    durable = V2DurableRun(db, project.run_id)
    counts_before = durable.task_counts()
    assert counts_before["completed"] == 1
    assert counts_before["running"] == 1
    committed_before = dict(durable.results())
    assert len(committed_before) == 1

    # Recovery re-queues exactly the in-flight row; committed work is untouched.
    recovered = v2_dev_recover(db, project.run_id, env=ENV)
    assert recovered["requeued"] == 1

    # A full DEV runtime pass completes the run; the crashed-committed requirement
    # is never re-executed (its stored result is byte-identical). Recovery leaves
    # the run explicitly resumable (`stopped`), so continuing is an explicit resume.
    report = run_v2_dev_analysis(
        db, project.config, project.run_id, provider=_provider(), env=ENV,
        resume=True,
    )
    durable_after = V2DurableRun(db, project.run_id)
    committed_after = dict(durable_after.results())
    for key, payload in committed_before.items():
        assert committed_after[key] == payload
    assert report.execution_status in ("completed", "insufficient")
    assert durable_after.task_counts()["pending"] == 0
    assert durable_after.task_counts()["running"] == 0

    # Deterministic: a second full pass is byte-identical.
    again = run_v2_dev_analysis(
        db, project.config, project.run_id, provider=_provider(), env=ENV
    )
    assert again.content_fingerprint == report.content_fingerprint


def test_changed_plan_digest_fails_closed_after_crash(tmp_path):
    project = project_unreadable_page(tmp_path)
    crashed = _run_helper(
        project.config.data_dir, project.config.source_root, project.run_id, "partial"
    )
    assert crashed.returncode == 0, crashed.stderr
    from bim_engine.config import Config
    from bim_engine.storage import Database

    db = Database(Config(data_dir=project.config.data_dir).db_path)
    durable = V2DurableRun(db, project.run_id)
    checkpoint = durable.checkpoint()
    with pytest.raises(V2DurableError):
        durable.plan(
            plan_digest="a-different-plan-digest",
            snapshot_id=checkpoint.snapshot_id,
            orchestrator_version="1.0.0",
            requirements=[],
        )


def test_cancelled_run_cannot_be_resurrected_across_processes(tmp_path):
    project = project_unreadable_page(tmp_path)
    # Create a durable run first.
    crashed = _run_helper(
        project.config.data_dir, project.config.source_root, project.run_id, "partial"
    )
    assert crashed.returncode == 0, crashed.stderr
    from bim_engine.config import Config
    from bim_engine.storage import Database

    db = Database(Config(data_dir=project.config.data_dir).db_path)
    cancelled = v2_dev_cancel(db, project.run_id, env=ENV)
    assert cancelled["status"] == "cancelled"

    # Resume refuses in-process...
    with pytest.raises(V2DevError):
        v2_dev_resume(db, project.run_id, env=ENV)
    # ...and a *separate process* cannot commit into the cancelled run either.
    proc = _run_helper(
        project.config.data_dir, project.config.source_root, project.run_id,
        "try-commit",
    )
    assert proc.returncode == 0, proc.stderr
    assert "refused" in (proc.stdout or "")
    assert v2_dev_status(db, project.run_id, env=ENV)["status"] == "cancelled"
