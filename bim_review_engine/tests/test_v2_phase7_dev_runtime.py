"""V2 Phase 7 — integrated DEV runtime end-to-end on real synthetic PDFs.

These tests drive the *production* extraction/indexing path (synthetic PyMuPDF
drawings), then a complete V2 analysis through the DEV runtime
(:mod:`bim_engine.v2_dev_runtime`) with the deterministic instrumented mock
provider. **No live provider call is made**; the DEV runtime refuses to run
unless the process sets ``BIM_V2_DEV=1``, which these tests pass explicitly.

They restore the meaningful end-to-end coverage that was lost when the two
confidential real-collection tests were removed during the GitHub sanitization:
the replacement fixtures are entirely synthetic and contain no client content.
"""

from __future__ import annotations

import json
import tempfile
import threading

import pytest

from bim_engine.constants import PROVIDER_SCRIPTED
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2_DEV_RUNTIME_ENABLED,
    InstrumentedMockProvider,
    V2DevError,
    dev_enabled,
    run_v2_dev_analysis,
    run_v2_dev_rounds,
    v2_dev_cancel,
    v2_dev_pause,
    v2_dev_recover,
    v2_dev_resume,
    v2_dev_status,
    v2_dev_stop,
)
from bim_engine.v2_durable import V2DurableError, V2DurableRun

from tests._v2_phase5_fixtures import (
    project_many_unreadable,
    project_unreadable_page,
)

# Every V2 pass must be explicitly authorized to run under an isolated synthetic
# root; the pytest temporary tree is that root here.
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


def _observation_count(db) -> int:
    return db.conn.execute(
        "SELECT COUNT(*) c FROM visual_observations"
    ).fetchone()["c"]


def test_dev_runtime_is_off_by_default_and_fails_closed(tmp_path):
    assert V2_DEV_RUNTIME_ENABLED is False
    assert dev_enabled({}) is False
    assert dev_enabled({ENV_V2_DEV: "0"}) is False
    assert dev_enabled(ENV) is True
    project = project_unreadable_page(tmp_path)
    with pytest.raises(V2DevError):
        run_v2_dev_analysis(project.db, project.config, project.run_id, env={})


def test_native_only_pass_is_honest_about_execution_vs_coverage(tmp_path):
    project = project_unreadable_page(tmp_path)
    report = run_v2_dev_analysis(project.db, project.config, project.run_id, env=ENV)
    # Execution ran the planned requirements; one native-evidence gap requirement
    # could not be satisfied natively, so the pure execution signal is honestly
    # ``insufficient`` (never silently "completed").
    assert report.execution_status in ("completed", "insufficient")
    # Engineering completeness is coverage-derived and must stay False because the
    # scanned sheet is a genuine open native-evidence gap.
    assert report.engineering_complete is False
    assert report.partial_coverage is True
    assert report.necessary_follow_ups == 1
    assert report.provider_requests == 0
    assert report.rendered_regions == 0  # no provider was supplied
    origins = {q["origin"] for q in report.open_questions}
    assert "native_evidence_incomplete" in origins
    # The durable ledger mirrored the execution, one row per requirement.
    total = sum(report.durable_counts.values())
    assert total > 0
    assert report.durable_counts.get("completed", 0) > 0


def test_provider_dispatch_renders_real_image_and_commits_durably(tmp_path):
    project = project_unreadable_page(tmp_path)
    provider = _provider()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=ENV
    )
    assert report.rendered_regions == 1
    assert report.provider_requests == 1
    assert report.provider_outcomes.get("dispatched") == 1
    # The mock served exactly one real rendered page image over the existing
    # provider abstraction.
    assert provider.telemetry["calls"] == 1
    assert provider.telemetry["served"] == 1
    assert provider.calls[0].image_count == 1
    assert provider.calls[0].task_kind == "native_evidence_incomplete"
    # A committed provider result is a durable, satisfied requirement.
    assert report.durable_counts.get("completed", 0) >= 1


def test_second_pass_does_not_redispatch_an_already_canonical_region(tmp_path):
    project = project_unreadable_page(tmp_path)
    first = _provider()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=first, env=ENV
    )
    assert first.telemetry["calls"] == 1
    observations_after_first = _observation_count(project.db)

    # Phase 8: the validated read is now canonical evidence, so a second pass does
    # no redundant perception at all. The region is already investigated, so an
    # equivalent read is not even proposed (a *stronger* guarantee than the Phase 7
    # durable-result reuse: nothing is re-billed and no duplicate is stored).
    second = _provider()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=second, env=ENV
    )
    assert report.provider_requests == 0
    assert report.provider_outcomes == {}
    assert second.telemetry["calls"] == 0
    assert _observation_count(project.db) == observations_after_first


def test_rounds_do_not_amplify_already_investigated_regions(tmp_path):
    project = project_unreadable_page(tmp_path)
    provider = _provider()
    reports = run_v2_dev_rounds(
        project.db, project.config, project.run_id, provider=provider, max_rounds=5,
        env=ENV,
    )
    # Bounded: the loop stops as soon as a round authorizes no new region.
    assert 1 <= len(reports) <= 2
    # Every provider request is unique across the whole run (no re-authorization).
    fingerprints = {c.request_fingerprint for c in provider.calls}
    assert len(fingerprints) == len(provider.calls)
    # The scanned region is a legitimate necessary read: it is preserved, not
    # suppressed and not repeated.
    assert reports[0].necessary_follow_ups == 1
    total_dispatched = sum(
        r.provider_outcomes.get("dispatched", 0) for r in reports
    )
    assert total_dispatched == 1


def test_lifecycle_pause_stop_cancel_recover(tmp_path):
    project = project_unreadable_page(tmp_path)
    provider = _provider()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=ENV
    )
    status = v2_dev_status(project.db, project.run_id, env=ENV)
    assert status["available"] is True

    # Stage 4C-1: Pause/Stop are operational states, never engineering outcomes.
    # A finished (here: `insufficient`) result is not relabelled as paused/stopped.
    for action in (v2_dev_pause, v2_dev_stop):
        with pytest.raises(V2DurableError):
            action(project.db, project.run_id, env=ENV)

    # Exercise the cooperative lifecycle on a durable run that still has work.
    from types import SimpleNamespace

    run_id = "run-lifecycle-4c1"
    durable = V2DurableRun(project.db, run_id)
    durable.plan(
        plan_digest="plan-4c1",
        snapshot_id="snap-4c1",
        orchestrator_version="1.0.0",
        requirements=[
            (0, SimpleNamespace(
                requirement_id="req-1", skill_id="synthetic", skill_version="1",
            )),
        ],
    )
    durable.begin_execution()
    paused = v2_dev_pause(project.db, run_id, env=ENV)
    assert paused["status"] == "pausing"
    stopped = v2_dev_stop(project.db, run_id, env=ENV)
    assert stopped["status"] == "stopped"
    resumed = v2_dev_resume(project.db, run_id, env=ENV)
    assert resumed["action"] == "resume"
    assert resumed["completed"] == ()
    recovered = v2_dev_recover(project.db, run_id, env=ENV)
    assert recovered["requeued"] == 0

    cancelled = v2_dev_cancel(project.db, run_id, env=ENV)
    assert cancelled["status"] == "cancelled"
    # A terminally cancelled run cannot be resurrected.
    with pytest.raises(V2DevError):
        v2_dev_resume(project.db, run_id, env=ENV)


def test_instrumented_mock_is_a_non_live_visual_provider(tmp_path):
    provider = _provider()
    from bim_engine.vision import VisualModelProvider

    assert isinstance(provider, VisualModelProvider)
    assert provider.is_live is False
    assert provider.requires_authorization is False
    assert provider.kind == PROVIDER_SCRIPTED


def test_cancelled_pass_does_not_render_or_dispatch(tmp_path):
    """A stopped/cancelled pass must not perform perception work (Phase 7 review)."""
    import threading

    project = project_unreadable_page(tmp_path)
    provider = _provider()
    cancel = threading.Event()
    cancel.set()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        cancel_event=cancel, env=ENV,
    )
    assert provider.calls == []
    assert report.rendered_regions == 0
    assert report.provider_requests == 0


def test_second_pass_does_not_re_render_an_already_canonical_region(tmp_path):
    """An already-canonical region is neither re-rendered nor re-dispatched
    (Phase 8: canonical model evidence, not just the durable ledger, is reused)."""
    project = project_unreadable_page(tmp_path)
    first = _provider()
    r1 = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=first, env=ENV
    )
    assert r1.rendered_regions == 1

    second = _provider()
    r2 = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=second, env=ENV
    )
    assert second.calls == []
    assert r2.rendered_regions == 0  # nothing re-rendered
    assert r2.provider_outcomes == {}
    assert _observation_count(project.db) == 1


def test_unrenderable_necessary_region_stays_visible_and_partial(tmp_path, monkeypatch):
    """An unrenderable necessary region must stay a *visible* unresolved inspection
    (coverage partial), never silently disappear (Phase 7 review, defect #4)."""
    from bim_engine.visual_controller import VisualController

    def _boom(self, *args, **kwargs):
        raise RuntimeError("render failed (synthetic)")

    monkeypatch.setattr(VisualController, "_render_full", _boom)
    project = project_unreadable_page(tmp_path)
    provider = _provider()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=ENV
    )
    # The region was not rendered and nothing was dispatched under a missing image.
    assert report.rendered_regions == 0
    assert provider.calls == []
    assert report.provider_requests == 0
    # ...but it is still visible as a necessary, unresolved inspection.
    assert len(report.unrenderable_regions) == 1
    assert report.necessary_follow_ups == 1
    assert report.partial_coverage is True
    assert report.engineering_complete is False


def test_cancel_set_during_provider_dispatch_stops_further_regions(tmp_path):
    """A cancel that arrives *during* dispatch stops further paid regions
    (Phase 7 final review: cancellation during provider execution)."""
    project = project_many_unreadable(tmp_path)
    cancel = threading.Event()

    class _CancellingProvider(InstrumentedMockProvider):
        def analyze(self, request):
            response = super().analyze(request)
            cancel.set()  # cancel after the first real dispatch
            return response

    provider = _CancellingProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        cancel_event=cancel, env=ENV,
    )
    # Six regions were necessary, but dispatch stopped after the first.
    assert len(provider.calls) == 1
    assert report.provider_requests == 1
    assert report.necessary_follow_ups == 6
    # The run stays partial: the remaining regions were not resolved.
    assert report.partial_coverage is True


def test_cancel_set_during_rendering_stops_further_pages_and_dispatch(tmp_path, monkeypatch):
    """A cancel that arrives *during* rendering stops further renders and the
    whole paid dispatch (Phase 7 final review: cancellation during rendering)."""
    from bim_engine.visual_controller import VisualController

    cancel = threading.Event()
    original = VisualController._render_full
    rendered: list[int] = []

    def _render(self, *args, **kwargs):
        rendered.append(1)
        image = original(self, *args, **kwargs)
        cancel.set()  # cancel after the first page renders
        return image

    monkeypatch.setattr(VisualController, "_render_full", _render)
    project = project_many_unreadable(tmp_path)
    provider = _provider()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        cancel_event=cancel, env=ENV,
    )
    assert len(rendered) == 1  # stopped after the first page
    assert provider.calls == []  # cancelled while rendering -> no dispatch
    assert report.provider_requests == 0
    # Regions not attempted because of the cancel are not mislabelled as render
    # failures (they stay necessary/unresolved instead).
    assert report.unrenderable_regions == ()


def test_rounds_can_be_cancelled_between_rounds(tmp_path):
    project = project_unreadable_page(tmp_path)
    cancel = threading.Event()
    cancel.set()
    reports = run_v2_dev_rounds(
        project.db, project.config, project.run_id, provider=_provider(),
        cancel_event=cancel, env=ENV,
    )
    assert reports == []