"""Phase 5B.3.1 — explicit visual resume correctness (Checkpoints A/B/C).

These tests exercise the *production* controller + store paths:

* a resume reuses the correct persisted visual run and never plans a new one;
* completed tasks are never re-executed and outputs are never duplicated;
* an incompatible source/config is refused rather than silently reused;
* an interrupted in-flight task is marked recoverable and surfaced honestly.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_COMPLETED,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import (
    VisualController,
    VisualRunIncompatibleError,
)
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
MISSING = "77031-TC-902-20200-3-10-001"

DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "evidence_text": "bubble with number 1", "confidence": "high",
         "requires_further_inspection": False},
    ],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Merki vísar á teikningu sem ekki er í safninu.",
         "evidence_text": "SNIÐ 1 -> 20200 sem er ekki í safninu", "target_identifier": MISSING,
         "image_x": 100, "image_y": 100, "confidence": "medium",
         "requires_further_inspection": False},
    ],
    "markers": [{"marker_label": "1", "marker_kind": "section",
                 "image_x": 100, "image_y": 100, "evidence_text": "SNIÐ 1"}],
    "regions_requiring_deeper_inspection": [],
}


def _pages():
    return [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]


def _setup(tmp_path, *, run_id="run-vis"):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(db, tmp_path, _pages(), run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping, src


def _responses(mapping):
    return {
        f"page_overview:{mapping['plan.pdf']}": DISCOVERY,
        f"page_overview:{mapping['elev.pdf']}": DISCOVERY,
    }


def _controller(db, cfg, responses):
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
        authorized=True, adaptive_tiling=False,
    )
    return VisualController(
        db, cfg, vision_config=vcfg,
        provider=ScriptedVisionProvider(responses=responses),
    )


def _visual_run_count(db, run_id):
    return db.conn.execute(
        "SELECT COUNT(*) n FROM visual_runs WHERE run_id = ?", (run_id,)
    ).fetchone()["n"]


def test_resume_reuses_the_same_visual_run(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc1 = _controller(db, cfg, responses)
    first = vc1.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    assert first.tasks_completed == 1 and first.tasks_pending == 1
    vrid = first.visual_run_id
    assert _visual_run_count(db, run_id) == 1

    # A fresh controller (as a separate process would) resumes from SQLite.
    vc2 = _controller(db, cfg, responses)
    second = vc2.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)

    assert second.visual_run_id == vrid, "resume must reuse the persisted run"
    assert _visual_run_count(db, run_id) == 1, "resume must not plan a new run"
    assert second.status == VIS_STATUS_COMPLETED
    assert vc2.store.task_counts(vrid).get("completed") == 2
    db.close()


def test_resume_does_not_repeat_completed_tasks_or_duplicate_outputs(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc1 = _controller(db, cfg, responses)
    first = vc1.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = first.visual_run_id

    completed = db.conn.execute(
        "SELECT task_id, attempts FROM visual_tasks WHERE visual_run_id = ? AND status = 'completed'",
        (vrid,),
    ).fetchone()
    assert completed is not None
    completed_id, attempts_before = int(completed["task_id"]), int(completed["attempts"])
    findings_before = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]

    vc2 = _controller(db, cfg, responses)
    vc2.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)

    after = db.conn.execute(
        "SELECT status, attempts FROM visual_tasks WHERE task_id = ?", (completed_id,)
    ).fetchone()
    # The already-completed task was neither re-claimed nor re-executed.
    assert after["status"] == "completed"
    assert int(after["attempts"]) == attempts_before, "a completed task must not be re-claimed"

    # Outputs are unique: no duplicated observations/findings rows.
    for table, fp in (
        ("visual_observations", "observation_fingerprint"),
        ("visual_findings", "fingerprint"),
    ):
        rows = db.conn.execute(
            f"SELECT COUNT(*) n, COUNT(DISTINCT {fp}) d FROM {table} WHERE visual_run_id = ?",
            (vrid,),
        ).fetchone()
        assert rows["n"] == rows["d"], f"{table} rows were duplicated on resume"
    findings_after = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert findings_after >= findings_before
    # Exactly one visual run still exists.
    assert _visual_run_count(db, run_id) == 1
    db.close()


def test_new_run_is_distinct_from_resume(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc = _controller(db, cfg, responses)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    # A deliberate *new* analysis (no resume) must plan a distinct visual run,
    # not silently reuse the completed one.
    second = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert second.visual_run_id != first.visual_run_id
    assert _visual_run_count(db, run_id) == 2
    db.close()


def test_resume_refuses_incompatible_manifest(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc = _controller(db, cfg, responses)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = first.visual_run_id
    # Simulate a source manifest that changed since the run was planned: the
    # run hash is set and differs from the persisted visual-run fingerprint.
    db.conn.execute(
        "UPDATE runs SET source_root_hash = 'manifest-current' WHERE run_id = ?",
        (run_id,),
    )
    db.conn.execute(
        "UPDATE visual_runs SET manifest_fingerprint = 'manifest-old' WHERE visual_run_id = ?",
        (vrid,),
    )
    db.conn.commit()
    with pytest.raises(VisualRunIncompatibleError):
        vc.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)
    # The refused resume must not have planned a replacement run either.
    assert _visual_run_count(db, run_id) == 1
    db.close()


def test_resume_refuses_incompatible_prompt_version(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc = _controller(db, cfg, responses)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = first.visual_run_id
    db.conn.execute(
        "UPDATE visual_runs SET prompt_version = '0.0.0-old' WHERE visual_run_id = ?",
        (vrid,),
    )
    db.conn.commit()
    with pytest.raises(VisualRunIncompatibleError):
        vc.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)
    db.close()


def test_resume_refuses_provider_change(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc = _controller(db, cfg, responses)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = first.visual_run_id
    db.conn.execute(
        "UPDATE visual_runs SET provider = 'deepseek', is_live = 1 WHERE visual_run_id = ?",
        (vrid,),
    )
    db.conn.commit()
    with pytest.raises(VisualRunIncompatibleError):
        vc.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)
    db.close()


# ---------------------------------------------------------------------------
# Checkpoint B — interrupted in-flight tasks
# ---------------------------------------------------------------------------


def test_interrupted_running_task_is_reported_and_recovered(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    vc = _controller(db, cfg, _responses(mapping))
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    pending = vc.store.pending_tasks(vrid)
    vc.store.claim_task(int(pending[0]["task_id"]))
    assert vc.store.task_counts(vrid) == {"running": 1, "pending": 1}

    status = vc.status(run_id, vrid)
    assert status["interrupted_task_count"] == 1
    assert int(pending[0]["task_id"]) in status["interrupted_task_ids"]

    # Recovery performs no model call and leaves no task marked running.
    before_calls = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses"
    ).fetchone()["n"]
    res = vc.recover_interrupted(run_id, vrid)
    assert res["recovered"] == 1
    assert vc.store.task_counts(vrid).get("running", 0) == 0
    assert vc.store.task_counts(vrid).get("pending", 0) == 2
    after_calls = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses"
    ).fetchone()["n"]
    assert after_calls == before_calls == 0
    # Audit trail records the recovery.
    kinds = [e["kind"] for e in db.get_events(run_id)]
    assert "visual_recovery" in kinds
    db.close()


def test_recovery_preserves_completed_tasks(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    vc = _controller(db, cfg, _responses(mapping))
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = outcome.visual_run_id
    completed_id = db.conn.execute(
        "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND status = 'completed'",
        (vrid,),
    ).fetchone()["task_id"]
    pending_id = db.conn.execute(
        "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND status = 'pending'",
        (vrid,),
    ).fetchone()["task_id"]
    vc.store.claim_task(int(pending_id))

    vc.recover_interrupted(run_id, vrid)

    counts = vc.store.task_counts(vrid)
    assert counts.get("completed", 0) == 1
    assert counts.get("pending", 0) == 1
    assert counts.get("running", 0) == 0
    assert db.conn.execute(
        "SELECT status FROM visual_tasks WHERE task_id = ?", (completed_id,)
    ).fetchone()["status"] == "completed"
    db.close()


# ---------------------------------------------------------------------------
# Bridge argument surface
# ---------------------------------------------------------------------------


def _load_bridge_module():
    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_under_test", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    saved_stdout = sys.stdout
    try:
        spec.loader.exec_module(mod)
    finally:
        # The bridge redirects stdout to stderr on import; restore pytest's.
        sys.stdout = saved_stdout
    return mod


def test_bridge_parser_accepts_resume_and_visual_recover():
    mod = _load_bridge_module()
    parser = mod.build_parser()

    ns = parser.parse_args(
        ["pipeline", "--data-dir", "d", "--run-id", "r", "--step", "visual", "--resume"]
    )
    assert ns.resume is True

    ns_fresh = parser.parse_args(
        ["pipeline", "--data-dir", "d", "--run-id", "r", "--step", "visual"]
    )
    assert ns_fresh.resume is False, "a fresh visual step must default to no resume"

    ns_recover = parser.parse_args(["visual-recover", "--data-dir", "d", "--run-id", "r"])
    assert ns_recover.func is mod.cmd_visual_recover


BRIDGE_SCRIPT = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE_SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def test_bridge_pipeline_resume_reuses_the_persisted_run(tmp_path):
    """Real bridge subprocess: `pipeline --step visual --resume` must reuse the
    existing persisted visual run instead of planning a second one, and a fresh
    (non-resume) call must plan a new run."""
    if not BRIDGE_SCRIPT.is_file():
        pytest.skip("bridge script not present")
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    data_dir = str(tmp_path / "data")
    db.close()

    fresh = _run_bridge(
        "pipeline", "--data-dir", data_dir, "--run-id", run_id,
        "--step", "visual", "--phase", "full", "--provider", "null",
    )
    assert fresh["ok"] is True, fresh
    first_vrid = fresh["data"]["visual_run_id"]

    resumed = _run_bridge(
        "pipeline", "--data-dir", data_dir, "--run-id", run_id,
        "--step", "visual", "--phase", "full", "--provider", "null", "--resume",
    )
    assert resumed["ok"] is True, resumed
    assert resumed["data"]["visual_run_id"] == first_vrid, "resume must reuse the run"

    recheck = Database(tmp_path / "data" / "bim_review.sqlite3")
    count = recheck.conn.execute(
        "SELECT COUNT(*) n FROM visual_runs WHERE run_id = ?", (run_id,)
    ).fetchone()["n"]
    assert count == 1, "no extra visual run may be created on resume"
    recheck.close()


def test_resume_ignores_retry_provenance_in_config_snapshot(tmp_path):
    """Phase 5J: retry-default provenance must not affect resume compatibility.

    ``max_retries`` in the persisted ``visual_config`` snapshot is informational;
    the resume gate compares phase, manifest, index digest, prompt/schema/rule
    versions and provider/model only. A historical run whose snapshot holds the
    old (or any) retry value must still resume and reuse the same visual run.
    """
    db, cfg, run_id, mapping, src = _setup(tmp_path)
    responses = _responses(mapping)
    vc = _controller(db, cfg, responses)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1)
    vrid = first.visual_run_id

    row = db.conn.execute(
        "SELECT visual_config_json FROM visual_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchone()
    snapshot = json.loads(row["visual_config_json"])
    snapshot["max_retries"] = 2  # differs from the effective value; must be ignored
    db.conn.execute(
        "UPDATE visual_runs SET visual_config_json = ? WHERE visual_run_id = ?",
        (json.dumps(snapshot), vrid),
    )
    db.conn.commit()

    vc2 = _controller(db, cfg, responses)
    second = vc2.run(run_id, phase=VIS_PHASE_DISCOVERY, resume=True)
    assert second.visual_run_id == vrid, "retry provenance must not block resume"
    assert _visual_run_count(db, run_id) == 1
    db.close()

