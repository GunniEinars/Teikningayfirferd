"""Phase C/D — bounded concurrency, durable control, and exact persistence.

These exercise the *production* controller/store paths offline (scripted
provider only, no network):

* atomic, exactly-once task claiming under concurrent threads;
* serial and concurrent runs persist equivalent analysis content;
* priority-band ordering is preserved (no task runs before its inputs);
* tasks genuinely run in parallel with ``max_concurrency > 1``;
* cooperative Pause settles in-flight work and is durable and resumable;
* a fresh process restores the persisted progress and resumes without repeats.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
import time
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_COMPLETED,
    VIS_STATUS_PAUSED,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import AnalysisControl, VisualController
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"

DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": A41, "image_x": 100, "image_y": 100,
         "evidence_text": "bubble with number 1", "confidence": "high",
         "requires_further_inspection": False},
    ],
    "potential_inconsistencies": [],
    "markers": [{"marker_label": "1", "marker_kind": "section",
                 "image_x": 100, "image_y": 100, "evidence_text": "SNIÐ 1"}],
    "regions_requiring_deeper_inspection": [],
}


def _pages(n=4):
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41) + callout_spans(A41, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    for i in range(2, n):
        pages.append({"rel_path": f"sheet{i}.pdf", "spans": title_block_spans(A41)})
    return pages


def _setup(tmp_path, *, run_id="run-conc", n=4):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(db, tmp_path, _pages(n), run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping, src


def _responses(mapping):
    return {f"page_overview:{uid}": DISCOVERY for uid in mapping.values()}


def _controller(db, cfg, responses, *, concurrency=1, provider=None):
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
        authorized=True, adaptive_tiling=False,
    )
    from bim_engine.visual_planning import VisualBudget

    budget = VisualBudget(max_concurrency=concurrency)
    return VisualController(
        db, cfg, vision_config=vcfg,
        provider=provider or ScriptedVisionProvider(responses=responses),
    ), budget


def _signature(db, vrid):
    obs = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT observation_fingerprint) d "
        "FROM visual_observations WHERE visual_run_id = ?", (vrid,),
    ).fetchone()
    find = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT fingerprint) d "
        "FROM visual_findings WHERE visual_run_id = ?", (vrid,),
    ).fetchone()
    counts = {
        r["status"]: int(r["n"]) for r in db.conn.execute(
            "SELECT status, COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? GROUP BY status",
            (vrid,),
        )
    }
    kinds = {
        r["task_kind"]: int(r["n"]) for r in db.conn.execute(
            "SELECT task_kind, COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? GROUP BY task_kind",
            (vrid,),
        )
    }
    fps = tuple(sorted(
        r["fingerprint"] for r in db.conn.execute(
            "SELECT fingerprint FROM visual_findings WHERE visual_run_id = ?", (vrid,)
        )
    ))
    return (
        int(obs["n"]), int(obs["d"]), int(find["n"]), int(find["d"]),
        counts, kinds, fps,
    )


# ---------------------------------------------------------------------------
# Atomic claiming
# ---------------------------------------------------------------------------


def test_concurrent_claim_is_exactly_once(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=1)
    vc, _ = _controller(db, cfg, _responses(mapping))
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    # Add enough independent same-priority work to race over.
    from bim_engine.visual_planning import PlannedTask

    extra = []
    for i in range(40):
        t = PlannedTask(task_kind="region_discovery", page_uid=None, priority=40,
                        context={"i": i})
        t.compute_dedupe_key()
        t.dedupe_key = f"race-{i}"
        extra.append(t)
    vc.store.enqueue_tasks(vrid, run_id, extra)

    claimed: list[int] = []
    lock = threading.Lock()

    def worker():
        # Each thread uses its own connection, exactly like a real worker.
        local = Database(tmp_path / "data" / "bim_review.sqlite3")
        store = vc.store.__class__(local)
        while True:
            row = store.claim_next_pending(vrid, priority=40)
            if row is None:
                break
            with lock:
                claimed.append(int(row["task_id"]))
        local.close()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(claimed) == 40, f"expected all 40 tasks claimed once, got {len(claimed)}"
    assert len(claimed) == len(set(claimed)), "a task was claimed more than once"
    remaining_40 = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? AND priority = 40 "
        "AND status = 'pending'", (vrid,),
    ).fetchone()["n"]
    assert remaining_40 == 0, "all priority-40 tasks must have been claimed"
    db.close()


# ---------------------------------------------------------------------------
# Determinism: serial == concurrent content
# ---------------------------------------------------------------------------


def test_serial_and_concurrent_persist_equivalent_content(tmp_path):
    responses = None
    serial = tmp_path / "serial"
    concurrent = tmp_path / "concurrent"
    serial.mkdir()
    concurrent.mkdir()

    db1, cfg1, run1, mapping1, _ = _setup(serial, run_id="run-serial")
    vc1, budget1 = _controller(db1, cfg1, _responses(mapping1), concurrency=1)
    out1 = vc1.run(run1, phase=VIS_PHASE_DISCOVERY, budget=budget1)
    sig_serial = _signature(db1, out1.visual_run_id)

    db2, cfg2, run2, mapping2, _ = _setup(concurrent, run_id="run-conc")
    vc2, budget2 = _controller(db2, cfg2, _responses(mapping2), concurrency=4)
    out2 = vc2.run(run2, phase=VIS_PHASE_DISCOVERY, budget=budget2)
    sig_concurrent = _signature(db2, out2.visual_run_id)

    assert out1.status == out2.status == VIS_STATUS_COMPLETED
    assert sig_serial == sig_concurrent, (
        "serial and concurrent runs must persist equivalent analysis content"
    )
    db1.close()
    db2.close()


# ---------------------------------------------------------------------------
# Priority-band dependency ordering
# ---------------------------------------------------------------------------


class _OrderProbeProvider(ScriptedVisionProvider):
    """Fails if a higher-priority-band task starts before a lower one finishes."""

    def __init__(self, responses, prerequisite):
        super().__init__(responses=responses, authorized=True)
        self._prerequisite = prerequisite
        self.completed: set[str] = set()
        self.violation: str | None = None
        self._lock = threading.Lock()

    def analyze(self, request):
        if request.task_kind == "region_discovery":
            with self._lock:
                if self._prerequisite not in self.completed:
                    self.violation = "region_discovery ran before page_overview"
        resp = super().analyze(request)
        with self._lock:
            self.completed.add(request.task_kind)
        return resp


def test_concurrency_preserves_priority_dependency_order(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=1)
    uid = next(iter(mapping.values()))
    responses = {
        f"page_overview:{uid}": DISCOVERY,
        f"region_discovery:{uid}": DISCOVERY,
    }
    provider = _OrderProbeProvider(responses, prerequisite="page_overview")
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
        authorized=True, adaptive_tiling=False,
    )
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    # Inject a higher-priority-number task that must not start before the
    # overview (priority 10) has completed.
    from bim_engine.visual_planning import PlannedTask

    extra = PlannedTask(
        task_kind="region_discovery", page_uid=uid, priority=26,
        region={"anchor_x": 100.0, "anchor_y": 100.0},
        context={"render_role": "followup"},
    )
    extra.compute_dedupe_key()
    vc.store.enqueue_tasks(vrid, run_id, [extra])

    from bim_engine.visual_planning import VisualBudget

    vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_concurrency=4))
    assert provider.violation is None, provider.violation
    db.close()


# ---------------------------------------------------------------------------
# Real parallelism
# ---------------------------------------------------------------------------


class _ConcurrencyProbe(ScriptedVisionProvider):
    def __init__(self, responses):
        super().__init__(responses=responses, authorized=True)
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            time.sleep(0.05)
            return super().analyze(request)
        finally:
            with self._lock:
                self.active -= 1


def test_tasks_run_concurrently(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=4)
    provider = _ConcurrencyProbe(_responses(mapping))
    vc, budget = _controller(db, cfg, None, concurrency=4, provider=provider)
    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget)
    assert out.status == VIS_STATUS_COMPLETED
    assert provider.max_active >= 2, "independent tasks must overlap in time"
    # Exactly-once: no task may have been claimed twice.
    rows = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT task_id) d FROM visual_tasks WHERE visual_run_id = ?",
        (out.visual_run_id,),
    ).fetchone()
    assert int(rows["n"]) == int(rows["d"])
    # No duplicate render rows for identical evidence under concurrency.
    rend = db.conn.execute(
        "SELECT COUNT(*) n, COUNT(DISTINCT image_sha256 || '|' || render_kind) d "
        "FROM visual_renders WHERE visual_run_id = ?", (out.visual_run_id,),
    ).fetchone()
    assert int(rend["n"]) == int(rend["d"])
    db.close()


# ---------------------------------------------------------------------------
# Durable cooperative Pause
# ---------------------------------------------------------------------------


class _PauseAfterN(ScriptedVisionProvider):
    def __init__(self, responses, control, n=1):
        super().__init__(responses=responses, authorized=True)
        self._control = control
        self._n = n
        self._count = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        resp = super().analyze(request)
        with self._lock:
            self._count += 1
            if self._count >= self._n:
                self._control.path.write_text(
                    json.dumps({"action": "pause"}), encoding="utf-8"
                )
        return resp


def test_pause_before_dispatch_makes_no_call(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=2)
    control = AnalysisControl.for_run(cfg.data_dir, run_id)
    control.path.write_text(json.dumps({"action": "pause"}), encoding="utf-8")
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=2)
    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget, control=control)
    assert out.status == VIS_STATUS_PAUSED
    calls = db.conn.execute("SELECT COUNT(*) n FROM visual_model_responses").fetchone()["n"]
    assert calls == 0, "a paused run must not contact the provider"
    status = vc.status(run_id, out.visual_run_id)
    assert status["status"] == VIS_STATUS_PAUSED
    assert status["progress"]["resumable"] is True
    assert status["progress"]["paused"] is True
    assert not control.path.exists(), "the pause request is consumed into durable state"
    db.close()


def test_cooperative_pause_settles_and_is_resumable(tmp_path):
    # More work than the in-flight window (2 x concurrency = 4), so a pause set
    # during the first batch leaves genuinely pending work for the resume.
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=8)
    control = AnalysisControl.for_run(cfg.data_dir, run_id)
    provider = _PauseAfterN(_responses(mapping), control, n=1)
    vc, budget = _controller(db, cfg, None, concurrency=2, provider=provider)
    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget, control=control)
    assert out.status == VIS_STATUS_PAUSED
    counts = vc.store.task_counts(out.visual_run_id)
    assert counts.get("completed", 0) >= 1
    assert counts.get("pending", 0) >= 1
    assert counts.get("running", 0) == 0, "pause must settle in-flight work"

    # Resume on a fresh controller (as a new process would) completes the rest.
    vc2, budget2 = _controller(db, cfg, _responses(mapping), concurrency=2)
    resumed = vc2.run(
        run_id, visual_run_id=out.visual_run_id, resume=True, budget=budget2,
        control=AnalysisControl.for_run(cfg.data_dir, run_id),
    )
    assert resumed.status == VIS_STATUS_COMPLETED
    assert vc2.store.task_counts(out.visual_run_id).get("pending", 0) == 0
    db.close()


# ---------------------------------------------------------------------------
# Progress restoration after a fresh process
# ---------------------------------------------------------------------------


def test_fresh_process_restores_progress_and_resumes(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=4)
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=1)
    first = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1, budget=budget)
    vrid = first.visual_run_id
    assert first.tasks_completed == 1 and first.tasks_pending == 3

    # Simulate application closure / restart: a brand-new connection + controller.
    db.close()
    db2 = Database(tmp_path / "data" / "bim_review.sqlite3")
    cfg2 = Config(data_dir=tmp_path / "data", source_root=src)
    vc2, budget2 = _controller(db2, cfg2, _responses(mapping), concurrency=1)

    status = vc2.status(run_id, vrid)
    assert status["task_states"].get("completed") == 1
    assert status["task_states"].get("pending") == 3
    assert status["progress"]["resumable"] is True
    assert status["progress"]["overall"]["percent"] < 100
    assert status["progress"]["current_stage"] == "page_overview"

    resumed = vc2.run(run_id, visual_run_id=vrid, resume=True, budget=budget2)
    assert resumed.status == VIS_STATUS_COMPLETED
    # No duplicate observations/findings after the resume.
    for table, fp in (
        ("visual_observations", "observation_fingerprint"),
        ("visual_findings", "fingerprint"),
    ):
        row = db2.conn.execute(
            f"SELECT COUNT(*) n, COUNT(DISTINCT {fp}) d FROM {table} WHERE visual_run_id = ?",
            (vrid,),
        ).fetchone()
        assert int(row["n"]) == int(row["d"])
    db2.close()


# ---------------------------------------------------------------------------
# Adversarial: a worker crash must never strand a task
# ---------------------------------------------------------------------------


class _CrashOnNthCall(ScriptedVisionProvider):
    def __init__(self, responses, n=2):
        super().__init__(responses=responses, authorized=True)
        self._n = n
        self._count = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        with self._lock:
            self._count += 1
            hit = self._count == self._n
        if hit:
            raise KeyboardInterrupt("simulated worker interrupt")
        return super().analyze(request)


def test_worker_base_exception_does_not_strand_a_task(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=2)
    provider = _CrashOnNthCall(_responses(mapping), n=2)
    vc, budget = _controller(db, cfg, None, concurrency=4, provider=provider)
    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget)
    counts = vc.store.task_counts(out.visual_run_id)
    assert counts.get("running", 0) == 0, f"no task may stay running: {counts}"
    assert counts.get("failed", 0) == 1
    assert out.status != VIS_STATUS_COMPLETED, "a crashed task must not report clean completion"
    assert out.status in ("completed_with_failures", "running")
    db.close()


class _PauseOnLastCall(ScriptedVisionProvider):
    """Writes a pause request on the Nth (final) provider call."""

    def __init__(self, responses, control, n):
        super().__init__(responses=responses, authorized=True)
        self._control = control
        self._n = n
        self._count = 0
        self._lock = threading.Lock()

    def analyze(self, request):
        resp = super().analyze(request)
        with self._lock:
            self._count += 1
            if self._count >= self._n:
                self._control.path.write_text(
                    json.dumps({"action": "pause"}), encoding="utf-8"
                )
        return resp


def test_late_pause_does_not_mislabel_a_finished_run(tmp_path):
    # Two tasks, concurrency 4: the pause arrives during the last task, when the
    # plan is already fully claimed. The run must finalise as completed (not
    # "paused") and still materialise coverage.
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=2)
    control = AnalysisControl.for_run(cfg.data_dir, run_id)
    provider = _PauseOnLastCall(_responses(mapping), control, n=2)
    vc, budget = _controller(db, cfg, None, concurrency=4, provider=provider)
    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=budget, control=control)
    assert out.status == VIS_STATUS_COMPLETED, out.status
    assert vc.store.task_counts(out.visual_run_id).get("pending", 0) == 0
    cov = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_coverage WHERE visual_run_id = ?",
        (out.visual_run_id,),
    ).fetchone()["n"]
    assert int(cov) > 0, "a completed run must still materialise coverage"
    assert not control.path.exists(), "a moot pause request must be consumed"
    db.close()


# ---------------------------------------------------------------------------
# Budget accounting under concurrency (max_tasks ceiling)
# ---------------------------------------------------------------------------


def test_max_tasks_ceiling_is_respected_without_premature_skips(tmp_path):
    # A band smaller than the in-flight window (2 x concurrency) must not make
    # completed futures count as in-flight, which would skip planned work early.
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=4)
    vc, _ = _controller(db, cfg, _responses(mapping), concurrency=4)
    from bim_engine.visual_planning import VisualBudget

    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_tasks=4, max_concurrency=4))
    counts = vc.store.task_counts(out.visual_run_id)
    assert counts.get("completed", 0) == 4, counts
    assert counts.get("skipped", 0) == 0, counts
    assert out.status == VIS_STATUS_COMPLETED
    db.close()


def test_max_tasks_is_not_overshot(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=4)
    vc, _ = _controller(db, cfg, _responses(mapping), concurrency=4)
    from bim_engine.visual_planning import VisualBudget

    out = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_tasks=2, max_concurrency=4))
    counts = vc.store.task_counts(out.visual_run_id)
    assert counts.get("completed", 0) <= 2, counts
    assert counts.get("completed", 0) + counts.get("skipped", 0) == 4, counts
    db.close()


# ---------------------------------------------------------------------------
# Fingerprint reservation primitive (prevents duplicate concurrent calls)
# ---------------------------------------------------------------------------


def test_fingerprint_guard_is_shared_and_mutually_exclusive(tmp_path):
    # request_fingerprint embeds the (unique) planner dedupe key, so duplicate
    # fingerprints cannot normally occur; this verifies the reservation
    # mechanism that would serialize them if they ever did.
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=1)
    vc, _ = _controller(db, cfg, _responses(mapping))
    lock_a1 = vc._fingerprint_guard("fp-a")
    lock_a2 = vc._fingerprint_guard("fp-a")
    lock_b = vc._fingerprint_guard("fp-b")
    assert lock_a1 is lock_a2, "same fingerprint must map to one shared lock"
    assert lock_b is not lock_a1, "distinct fingerprints must not contend"

    acquired = []
    lock_a1.acquire()
    t = threading.Thread(target=lambda: (lock_a2.acquire(), acquired.append(True), lock_a2.release()))
    t.start()
    time.sleep(0.05)
    assert acquired == [], "a held fingerprint lock must block an identical request"
    lock_a1.release()
    t.join(timeout=5)
    assert acquired == [True]
    db.close()


# ---------------------------------------------------------------------------
# Structured follow-up accounting + completed_at invariant
# ---------------------------------------------------------------------------


def test_followup_accounting_is_structured_and_scoped(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=1)
    vc, _ = _controller(db, cfg, _responses(mapping))
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    db.add_event(run_id, "visual_followup_enqueued",
                 json.dumps({"visual_run_id": vrid, "enqueued": 7, "round": 1}))
    db.add_event(run_id, "visual_followup_enqueued",
                 json.dumps({"visual_run_id": vrid, "enqueued": 3, "round": 2}))
    # A different visual run's events must not be attributed here.
    db.add_event(run_id, "visual_followup_enqueued",
                 json.dumps({"visual_run_id": "other", "enqueued": 99, "round": 1}))
    assert vc._followup_tasks_added(run_id, vrid) == 10
    assert vc._followup_tasks_added(run_id, "other") == 99
    db.close()


def test_completed_at_only_set_when_nothing_outstanding(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, n=4)
    vc, budget = _controller(db, cfg, _responses(mapping), concurrency=1)
    partial = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, limit=1, budget=budget)
    row = db.conn.execute(
        "SELECT status, completed_at FROM visual_runs WHERE visual_run_id = ?",
        (partial.visual_run_id,),
    ).fetchone()
    assert row["completed_at"] is None, "a partial run must not be stamped complete"
    assert vc.status(run_id, partial.visual_run_id)["progress"]["overall"]["percent"] < 100

    done = vc.run(run_id, visual_run_id=partial.visual_run_id, resume=True, budget=budget)
    row = db.conn.execute(
        "SELECT status, completed_at FROM visual_runs WHERE visual_run_id = ?",
        (done.visual_run_id,),
    ).fetchone()
    assert row["status"] == VIS_STATUS_COMPLETED
    assert row["completed_at"] is not None
    assert vc.status(run_id, done.visual_run_id)["progress"]["overall"]["percent"] == 100
    db.close()


# ---------------------------------------------------------------------------
# Bridge argument surface
# ---------------------------------------------------------------------------


def _load_bridge_module():
    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_conc", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    saved = sys.stdout
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.stdout = saved
    return mod


def test_bridge_parser_accepts_concurrency_and_control():
    mod = _load_bridge_module()
    parser = mod.build_parser()
    ns = parser.parse_args([
        "pipeline", "--data-dir", "d", "--run-id", "r", "--step", "visual",
        "--max-concurrency", "4",
    ])
    assert ns.max_concurrency == 4
    ns2 = parser.parse_args([
        "visual-control", "--data-dir", "d", "--run-id", "r", "--action", "pause",
    ])
    assert ns2.func is mod.cmd_visual_control
    assert ns2.action == "pause"
