"""Stage 4C-1 — durable V2 pause, resume, recovery and truthful progress.

These tests exercise the *production* durable ledger, the real orchestrator and
the real bridge-visible progress projection on isolated synthetic PDFs. No live
provider is used and no production data directory is touched.

The process-boundary case runs ``tools/v2_stage4c1_crash.py`` in a separate OS
process, kills it during an external-request boundary, and then reopens the same
SQLite file to prove recovery never silently re-sends a possibly-billed request.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from bim_engine.constants import PROVIDER_SCRIPTED
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevError,
    run_v2_dev_analysis,
    v2_dev_recover,
    v2_dev_release_uncertain,
    v2_dev_status,
    v2_progress_view,
)
from bim_engine.v2_durable import (
    RUN_COMPLETED,
    STATE_UNCERTAIN,
    V2DurableError,
    V2DurableRun,
)
from bim_engine.visual_controller import AnalysisControl

from tests._v2_phase5_fixtures import (
    project_many_unreadable,
    project_unreadable_page,
)
from tests._v2_phase6_fixtures import project_multi_conflict

ENV = {
    ENV_V2_DEV: "1",
    ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir(),
}

VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "8200",
            "evidence_text": "8200 mm malikvardi",
        }
    ]
}
RESPONSES = {"native_evidence_incomplete": json.dumps(VALID_BODY)}

REPO_ROOT = Path(__file__).resolve().parents[2]
CRASH_HELPER = REPO_ROOT / "bim_review_engine" / "tools" / "v2_stage4c1_crash.py"


def _provider() -> InstrumentedMockProvider:
    return InstrumentedMockProvider(responses=dict(RESPONSES))


def _control(project) -> AnalysisControl:
    return AnalysisControl.for_run(project.config.data_dir, project.run_id)


def _request_pause(control: AnalysisControl) -> None:
    control.path.write_text(
        json.dumps({"action": "pause", "requested_at": "2026-10-24T00:00:00Z"}),
        encoding="utf-8",
    )


def _run(project, *, provider=None, resume=False, persist_findings=False):
    return run_v2_dev_analysis(
        project.db, project.config, project.run_id,
        provider=provider, env=ENV, resume=resume,
        persist_findings=persist_findings,
        max_workers=1,
    )


def _counts(project) -> dict[str, int]:
    return V2DurableRun(project.db, project.run_id).task_counts()


def _shell_counts(project) -> dict[str, int]:
    view = v2_progress_view(project.db, project.run_id)
    assert view is not None
    return view["task_states"]


def test_start_persists_the_task_plan_and_truthful_counts(tmp_path):
    project = project_unreadable_page(tmp_path)
    report = _run(project, provider=_provider())
    counts = _counts(project)
    assert sum(counts.values()) == sum(report.durable_counts.values())
    assert counts["completed"] > 0
    view = v2_progress_view(project.db, project.run_id)
    assert view is not None
    assert view["task_states"]["completed"] == counts["completed"]
    assert view["progress"]["overall"]["total"] == sum(counts.values())
    assert view["analysis_mode"] == "v2_engineering"


def test_pause_before_work_persists_paused_and_dispatches_nothing(tmp_path):
    project = project_many_unreadable(tmp_path)
    _request_pause(_control(project))
    provider = _provider()
    started = time.perf_counter()
    report = _run(project, provider=provider)
    pause_latency_s = time.perf_counter() - started

    assert report.paused is True
    assert report.run_status == "paused"
    assert report.execution_status == "paused"
    assert provider.calls == [], "a paused pass must not dispatch provider work"
    counts = _counts(project)
    assert counts["pending"] > 0
    assert counts["completed"] == 0
    assert not _control(project).path.exists(), "the pause request is consumed"

    view = v2_progress_view(project.db, project.run_id)
    assert view["status"] == "paused"
    assert view["progress"]["overall"]["percent"] < 100
    assert view["progress"]["resumable"] is True

    # Resume continues the *same* durable run and only then dispatches.
    resume_provider = _provider()
    resumed = _run(project, provider=resume_provider, resume=True)
    assert resumed.paused is False
    assert resumed.run_status in ("insufficient", "completed")
    assert len(resume_provider.calls) > 0
    assert _counts(project)["pending"] == 0
    assert pause_latency_s < 60.0, "synthetic pause must settle promptly"


def test_pause_during_dispatch_stops_further_work_and_resume_never_duplicates(tmp_path):
    project = project_many_unreadable(tmp_path)
    control = _control(project)

    class PausingProvider(InstrumentedMockProvider):
        def analyze(self, request):
            if not control.path.exists():
                _request_pause(control)
            return super().analyze(request)

    first = PausingProvider(responses=dict(RESPONSES))
    report = _run(project, provider=first)
    assert report.paused is True
    assert report.run_status == "paused"
    # The in-flight call reached a safe checkpoint; no *new* request was started.
    assert len(first.calls) == 1
    assert _counts(project)["pending"] == 0

    second = _provider()
    resumed = _run(project, provider=second, resume=True)
    assert resumed.paused is False
    fingerprints = [c.request_fingerprint for c in first.calls + second.calls]
    assert len(fingerprints) == len(set(fingerprints)), "no duplicate provider request"
    assert resumed.run_status in ("insufficient", "completed")


def test_resume_reuses_committed_deterministic_results(tmp_path):
    project = project_unreadable_page(tmp_path)
    first = _run(project)
    completed = _counts(project)["completed"]
    assert completed > 0

    # A resume that is immediately paused still reuses every committed result:
    # the pause boundary cancels new work, not already durable work.
    _request_pause(_control(project))
    paused = _run(project, resume=True)
    assert paused.paused is True
    assert paused.reused_results == completed
    assert _counts(project)["completed"] == completed

    final = _run(project, resume=True)
    assert final.reused_results == completed
    assert final.content_fingerprint == first.content_fingerprint


def test_repeated_pause_resume_keeps_progress_monotonic(tmp_path):
    project = project_unreadable_page(tmp_path)
    first = _run(project)
    completed = _counts(project)["completed"]

    for _ in range(3):
        _request_pause(_control(project))
        paused = _run(project, resume=True)
        assert paused.paused is True
        now = _counts(project)
        assert now["completed"] >= completed
        completed = now["completed"]
        resumed = _run(project, resume=True)
        assert resumed.paused is False
        assert resumed.content_fingerprint == first.content_fingerprint


def test_cancel_of_one_run_does_not_affect_another(tmp_path):
    project = project_unreadable_page(tmp_path)
    _run(project)
    before = _counts(project)
    run_a_status = V2DurableRun(project.db, project.run_id).checkpoint().status

    other = V2DurableRun(project.db, "run-stage4c1-isolated")
    from types import SimpleNamespace

    other.plan(
        plan_digest="plan-isolated",
        snapshot_id="snap-isolated",
        orchestrator_version="1.0.0",
        requirements=[
            (0, SimpleNamespace(requirement_id="r1", skill_id="s", skill_version="1")),
        ],
    )
    other.cancel()

    assert V2DurableRun(project.db, project.run_id).checkpoint().status == run_a_status
    assert _counts(project) == before
    assert other.checkpoint().status == "cancelled"


def test_wrong_run_identity_and_incompatible_checkpoint_are_refused(tmp_path):
    project = project_unreadable_page(tmp_path)
    _run(project)
    checkpoint = V2DurableRun(project.db, project.run_id).checkpoint()

    with pytest.raises(V2DurableError):
        V2DurableRun(project.db, "another-run").resume(checkpoint)
    with pytest.raises(V2DurableError):
        V2DurableRun(
            project.db, project.run_id, lifecycle_version="0.0.1"
        ).resume(checkpoint)


def test_changed_source_collection_is_refused_on_resume(tmp_path):
    project = project_many_unreadable(tmp_path)
    _run(project)
    # Simulate a re-extraction of changed source bytes: repoint one page at a
    # *different existing* source file (valid FK), so the persisted source
    # fingerprint no longer matches the durable checkpoint.
    page = project.db.conn.execute(
        "SELECT page_uid, sha256 FROM pages ORDER BY page_uid LIMIT 1"
    ).fetchone()
    other = project.db.conn.execute(
        "SELECT sha256 FROM source_files WHERE sha256 != ? LIMIT 1", (page["sha256"],)
    ).fetchone()
    assert other is not None, "fixture needs at least two distinct source files"
    project.db.conn.execute(
        "UPDATE pages SET sha256 = ?, page_index = 999 WHERE page_uid = ?",
        (other["sha256"], page["page_uid"]),
    )
    project.db.conn.commit()
    with pytest.raises(V2DevError) as excinfo:
        _run(project, resume=True)
    assert "source evidence changed" in str(excinfo.value)


def test_findings_and_review_decisions_survive_resume(tmp_path):
    from bim_engine.review_mutation import apply_review

    # A fixture whose deterministic synthesis materializes real visual findings,
    # so the review-decision path is genuinely exercised (not a zero-row no-op).
    project = project_multi_conflict(tmp_path)
    _run(project, persist_findings=True)
    findings = project.db.conn.execute(
        "SELECT visual_finding_id, review_status, review_revision FROM visual_findings "
        "WHERE run_id = ? ORDER BY visual_finding_id",
        (project.run_id,),
    ).fetchall()
    assert findings, "the fixture must materialize at least one durable finding"
    apply_review(
        project.db,
        run_id=project.run_id,
        finding_kind="visual_finding",
        finding_id=int(findings[0]["visual_finding_id"]),
        new_status="accepted",
        note="synthetic stage 4c-1 review decision",
        reviewed_by="stage4c1-test",
    )
    findings = project.db.conn.execute(
        "SELECT visual_finding_id, review_status, review_revision "
        "FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
        (project.run_id,),
    ).fetchall()
    events_before = project.db.conn.execute(
        "SELECT COUNT(*) n FROM review_events"
    ).fetchone()["n"]

    _request_pause(_control(project))
    _run(project, resume=True)
    _run(project, resume=True)

    after = project.db.conn.execute(
        "SELECT visual_finding_id, review_status, review_revision "
        "FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
        (project.run_id,),
    ).fetchall()
    assert [tuple(r) for r in after] == [tuple(r) for r in findings]
    assert project.db.conn.execute(
        "SELECT COUNT(*) n FROM review_events"
    ).fetchone()["n"] == events_before


def test_uncertain_request_is_not_replayed_automatically(tmp_path):
    project = project_many_unreadable(tmp_path)
    env = dict(os.environ)
    env.update(ENV)
    proc = subprocess.run(
        [
            sys.executable, str(CRASH_HELPER), str(project.config.data_dir),
            project.run_id, "in-flight",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    assert proc.returncode == 0, proc.stderr
    fingerprint = (proc.stdout or "").strip().splitlines()[-1]

    # A *fresh* process/connection reopens the same persistent database.
    conn = sqlite3.connect(project.config.db_path)
    row = conn.execute(
        "SELECT status FROM v2_requirement_results WHERE run_id = ? AND status = ?",
        (project.run_id, "running"),
    ).fetchone()
    conn.close()
    assert row is not None, "the crash must leave a durable in-flight intent"

    recovered = v2_dev_recover(project.db, project.run_id, env=ENV)
    assert recovered["uncertain"] == 1
    assert recovered["requeued"] == 0
    assert recovered["status"] == "stopped"
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.provider_request_uncertain(fingerprint)
    assert durable.provider_uncertain_count() == 1
    before = durable.provider_request_count()

    provider = _provider()
    report = _run(project, provider=provider, resume=True)
    assert report.provider_uncertain >= 1
    assert report.engineering_complete is False
    # The exact uncertain request is never re-sent automatically.
    assert fingerprint not in {c.request_fingerprint for c in provider.calls}
    assert durable.provider_request_count() == before + len(provider.calls), (
        "cost counters must not reset; they grow by exactly the new requests"
    )
    view = v2_progress_view(project.db, project.run_id)
    assert view["task_states"]["uncertain"] == 1
    assert view["progress"]["overall"]["percent"] < 100

    # Only an explicit operator release makes it retryable, and the retry is a new
    # counted attempt (still never marked completed by the uncertainty itself).
    released = v2_dev_release_uncertain(
        project.db, project.run_id, request_fingerprint=fingerprint,
        reason="stage 4c-1 synthetic acceptance", env=ENV,
    )
    assert released["released"] == 1
    retry_provider = _provider()
    retried = _run(project, provider=retry_provider, resume=True)
    assert fingerprint in {c.request_fingerprint for c in retry_provider.calls}
    assert retried.provider_uncertain == 0


def test_plain_start_on_a_paused_run_is_refused_without_mutation(tmp_path):
    project = project_many_unreadable(tmp_path)
    _request_pause(_control(project))
    paused = _run(project, provider=_provider())
    assert paused.paused is True
    before = V2DurableRun(project.db, project.run_id).checkpoint()
    counts_before = _counts(project)

    with pytest.raises(V2DevError) as excinfo:
        _run(project, provider=_provider(), resume=False)
    assert "Resume explicitly" in str(excinfo.value)
    after = V2DurableRun(project.db, project.run_id).checkpoint()
    assert after.status == "paused" and after.paused is True
    assert _counts(project) == counts_before


def test_failed_attempts_are_not_erased_by_a_successful_retry(tmp_path):
    from types import SimpleNamespace

    project = project_unreadable_page(tmp_path)
    durable = V2DurableRun(project.db, "run-stage4c1-accounting")
    durable.plan(
        plan_digest="plan-accounting",
        snapshot_id="snap-accounting",
        orchestrator_version="1.0.0",
        requirements=[
            (0, SimpleNamespace(
                requirement_id="provider_req", skill_id="provider_visual_read",
                skill_version="1",
            )),
        ],
    )
    fp = "fingerprint-accounting"
    assert durable.begin_provider_attempt(fp, content_key="content") == "started"
    durable.record_provider_attempt(
        fp, {"status": "malformed", "content_key": "content"}, increment_attempts=False
    )
    assert durable.provider_request_count() == 1
    assert durable.begin_provider_attempt(fp) == "started"
    durable.commit_provider_result(fp, {"status": "dispatched"})
    # Two external calls happened (one failed, one succeeded): never 1.
    assert durable.provider_request_count() == 2
    assert durable.progress()["provider"]["known_requests"] == 2


def test_progress_reaches_100_only_when_the_run_is_completed(tmp_path):
    from types import SimpleNamespace

    db_project = project_unreadable_page(tmp_path)
    durable = V2DurableRun(db_project.db, "run-stage4c1-progress")
    durable.plan(
        plan_digest="plan-progress",
        snapshot_id="snap-progress",
        orchestrator_version="1.0.0",
        requirements=[
            (0, SimpleNamespace(requirement_id="r1", skill_id="s", skill_version="1")),
        ],
    )
    durable.begin_execution()
    progress = durable.progress()
    assert progress["percent"] < 100
    assert progress["outstanding"] == 1

    durable.claim("r1")
    durable.commit("r1", {"status": "completed"})
    # All tasks are complete, but the run has not settled as a completed review.
    assert durable.progress()["percent"] < 100
    terminal = durable.finish_execution(
        execution_status="completed", engineering_complete=True
    )
    assert terminal == RUN_COMPLETED
    progress = durable.progress()
    assert progress["percent"] == 100
    assert progress["outstanding"] == 0


def test_paused_checkpoint_survives_a_process_restart_then_recovers(tmp_path):
    project = project_many_unreadable(tmp_path)
    _request_pause(_control(project))
    report = _run(project, provider=_provider())
    assert report.paused is True

    env = dict(os.environ)
    env.update(ENV)
    proc = subprocess.run(
        [
            sys.executable, str(CRASH_HELPER), str(project.config.data_dir),
            project.run_id, "inspect",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    assert proc.returncode == 0, proc.stderr
    observed = json.loads((proc.stdout or "").strip().splitlines()[-1])
    assert observed["status"] == "paused"
    assert observed["paused"] is True
    assert observed["counts"]["pending"] > 0
    assert observed["progress"]["percent"] < 100

    # Recovery must not turn a deliberate pause into a crash/stop: a paused run
    # stays paused (and resumable). Recovery only rewrites genuinely interrupted
    # `running` state, which this run does not have.
    recovered = v2_dev_recover(project.db, project.run_id, env=ENV)
    assert recovered["status"] == "paused"
    assert recovered["uncertain"] == 0
    resumed = _run(project, provider=_provider(), resume=True)
    assert resumed.paused is False
    assert _counts(project)["pending"] == 0


def test_a_declared_live_provider_without_authorization_is_refused(tmp_path):
    from bim_engine.v2_provider_integration import ProviderIntegrationError

    project = project_unreadable_page(tmp_path)

    class DeclaredLiveProvider(InstrumentedMockProvider):
        is_live = True
        requires_authorization = True

    with pytest.raises(ProviderIntegrationError):
        _run(project, provider=DeclaredLiveProvider(responses=dict(RESPONSES)))


def test_measured_pause_and_resume_overhead(tmp_path):
    project = project_unreadable_page(tmp_path)
    first = _run(project)
    completed = _counts(project)["completed"]

    _request_pause(_control(project))
    t0 = time.perf_counter()
    paused = _run(project, resume=True)
    pause_overhead_ms = (time.perf_counter() - t0) * 1000.0
    t0 = time.perf_counter()
    resumed = _run(project, resume=True)
    resume_overhead_ms = (time.perf_counter() - t0) * 1000.0

    assert paused.paused is True
    assert paused.reused_results == completed
    assert resumed.reused_results == completed
    assert resumed.content_fingerprint == first.content_fingerprint
    # Reported, not asserted as a performance target: synthetic fixtures only.
    print(
        f"\nSTAGE4C1 pause_settle_ms={pause_overhead_ms:.1f} "
        f"resume_ms={resume_overhead_ms:.1f} "
        f"duplicated_work={completed - resumed.reused_results} "
        f"reused={resumed.reused_results}"
    )


def test_v1_run_has_no_v2_projection(tmp_path):
    project = project_unreadable_page(tmp_path)
    # Never planned as V2: the read-only projection refuses to fabricate a ledger.
    assert v2_progress_view(project.db, project.run_id) is None
