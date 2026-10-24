"""V2 Phase 6 — controlled provider integration (deterministic mock provider).

These tests exercise the full 10-step provider boundary through the *existing*
``VisualModelProvider`` abstraction using the deterministic
``ScriptedVisionProvider`` mock. **No live provider call is made** and no content
is transmitted: a live provider is refused by construction.

Coverage: canonical-evidence reuse, versioned task provenance, durable
idempotency (no duplicate billing), output validation, truncation salvage,
malformed handling, duplicate-region suppression and unusable responses.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.constants import PROVIDER_SCRIPTED
from bim_engine.orchestrator import orchestrate
from bim_engine.profiles import norm_identifier  # noqa: F401 - parity with fixtures
from bim_engine.v2_durable import V2DurableRun
from bim_engine.v2_provider_boundary import plan_provider_dispatch
from bim_engine.v2_provider_integration import (
    OUTCOME_DISPATCHED,
    OUTCOME_MALFORMED,
    OUTCOME_REUSED_CANONICAL,
    OUTCOME_REUSED_DURABLE,
    OUTCOME_TRUNCATED_SALVAGED,
    OUTCOME_UNCERTAIN,
    OUTCOME_UNUSABLE,
    V2_PROVIDER_INTEGRATION_ENABLED,
    ProviderIntegrationError,
    build_provider_task,
    dispatch_provider_requests,
    dispatch_task,
    validate_provider_response,
)
from bim_engine.vision import (
    PROVIDER_NULL,
    ImageInput,
    NullVisionProvider,
    ScriptedVisionProvider,
    VisionConfig,
    VisionResponse,
    VisionUsage,
)
from bim_engine.visual_schema import ValidationContext

from tests._v2_phase5_fixtures import project_unreadable_page


VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "8200",
            "evidence_text": "8200 mm malikvardi",
        }
    ]
}


def _png(label: str) -> ImageInput:
    return ImageInput(
        media_type="image/png", data=b"\x89PNG" + label.encode(), label=label,
        page_uid=label,
    )


def _unreadable_run(tmp_path):
    project = project_unreadable_page(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    necessary = [f for f in execution.follow_up if f.necessary]
    assert necessary, "fixture must produce a necessary follow-up"
    question_page = {
        str(q.get("question_id")): q.get("page_uid") for q in execution.questions
    }
    page_by_region = {
        f.region_key: question_page.get(f.question_id) for f in necessary
    }
    durable = V2DurableRun(project.db, project.run_id)
    durable.plan(
        plan_digest=execution.plan_digest,
        snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version,
        requirements=[],
    )
    images = {f.region_key: [_png(f.region_key)] for f in necessary}
    contexts = {
        page_uid or "": ValidationContext(page_uid=page_uid or "")
        for page_uid in page_by_region.values()
    }
    return project, execution, durable, page_by_region, images, contexts


def test_provider_integration_is_off_by_default():
    assert V2_PROVIDER_INTEGRATION_ENABLED is False


def test_live_provider_is_refused(tmp_path):
    task = build_provider_task(
        plan_provider_dispatch(
            orchestrate(*_run_for_refusal(tmp_path)), _scripted_provider()
        ).plans[0],
        page_uid="page-x",
    )

    class _Live:
        kind = "deepseek"
        is_live = True
        requires_authorization = True

    durable = _dummy_durable(tmp_path)
    with pytest.raises(ProviderIntegrationError):
        dispatch_task(
            task, provider=_Live(), durable=durable,
            ctx=ValidationContext(page_uid="page-x"),
            images=[_png("r")],
        )


def test_null_provider_is_refused(tmp_path):
    project = project_unreadable_page(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    durable = V2DurableRun(project.db, project.run_id)
    durable.plan(
        plan_digest=execution.plan_digest, snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version, requirements=[],
    )
    with pytest.raises(ProviderIntegrationError):
        dispatch_provider_requests(
            execution, NullVisionProvider(authorized=True), provider=NullVisionProvider(
                authorized=True
            ), durable=durable, contexts={}, images={},
        )


def _scripted_provider(body=None) -> ScriptedVisionProvider:
    return ScriptedVisionProvider(
        responses={"native_evidence_incomplete": json.dumps(body or VALID_BODY)},
        authorized=True,
    )


class _TruncatingProvider(ScriptedVisionProvider):
    """A mock provider whose response was cut off by the output budget."""

    def analyze(self, request):
        response = super().analyze(request)
        response.finish_reason = "length"
        return response


def _dummy_durable(tmp_path):
    from bim_engine.config import Config
    from bim_engine.storage import Database

    cfg = Config(data_dir=tmp_path / "d", source_root=tmp_path / "s")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    rt = V2DurableRun(db, "run-refusal")
    rt.plan(
        plan_digest="pd", snapshot_id="snap", orchestrator_version="1.0.0",
        requirements=[],
    )
    return rt


def _run_for_refusal(tmp_path):
    project = project_unreadable_page(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    return project.db, project.run_id


def test_canonical_evidence_is_reused_without_dispatch(tmp_path):
    """A question the canonical evidence no longer holds open is never dispatched."""
    project, execution, durable, page_by_region, images, contexts = _unreadable_run(tmp_path)
    provider = _scripted_provider()
    # Take the real execution but declare its questions already resolved.
    resolved = _ResolvedExecution(execution)
    report = dispatch_provider_requests(
        resolved, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    assert report.dispatched == 0
    assert report.reused_canonical == len(report.outcomes)
    assert report.provider_requests == 0
    assert all(o.status == OUTCOME_REUSED_CANONICAL for o in report.outcomes)


class _ResolvedExecution:
    """An execution view whose questions are all resolved (canonical reuse)."""

    def __init__(self, execution):
        self._ex = execution
        self.questions = tuple(
            {**dict(q), "status": "resolved"} for q in execution.questions
        )

    def __getattr__(self, name):
        return getattr(self._ex, name)


def test_dispatch_validates_commits_and_is_idempotent(tmp_path):
    project, execution, durable, page_by_region, images, contexts = _unreadable_run(tmp_path)
    provider = _scripted_provider()
    first = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    assert first.dispatched == len(first.outcomes)
    assert first.provider_requests == len(first.outcomes)
    dispatched_obs = [o for o in first.outcomes if o.observations]
    assert dispatched_obs and dispatched_obs[0].observations[0].text_seen == "8200"

    # A second identical dispatch is served from the durable result: no billing.
    second = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    assert second.dispatched == 0
    assert second.reused_durable == len(second.outcomes)
    assert second.provider_requests == 0


def _single_task(tmp_path):
    project, execution, durable, page_by_region, images, contexts = _unreadable_run(tmp_path)
    boundary = plan_provider_dispatch(execution, _scripted_provider())
    intent = boundary.plans[0]
    page_uid = page_by_region[intent.region_key]
    task = build_provider_task(intent, page_uid=page_uid)
    return durable, task, ValidationContext(page_uid=page_uid), [
        _png(intent.region_key)
    ]


def test_responses_are_validated_before_entering_the_evidence_model(tmp_path):
    durable, task, ctx, images = _single_task(tmp_path)

    # Malformed body: rejected, never a partial success.
    malformed = ScriptedVisionProvider(
        responses={task.task_kind: "this is not json"}, authorized=True
    )
    out = dispatch_task(task, provider=malformed, durable=durable, ctx=ctx, images=images)
    assert out.status == OUTCOME_MALFORMED
    assert out.observations == ()

    # Truncated body: complete objects salvaged, still marked truncated.
    truncated = _TruncatingProvider(
        responses={
            task.task_kind: (
                '{"observations":[{"observation_type":"visible_text",'
                '"text_seen":"8200","evidence_text":"8200 mm"},{"observation_type":"dim'
            )
        },
        authorized=True,
    )
    out2 = dispatch_task(
        task, provider=truncated, durable=V2DurableRun(durable.db, durable.run_id),
        ctx=ctx, images=images,
    )
    assert out2.status == OUTCOME_TRUNCATED_SALVAGED
    assert out2.observations


def test_ambiguous_transport_error_is_uncertain(tmp_path):
    """Stage 4C-1R: a connection-level error without a server response is uncertain.

    It cannot prove that the request was never transmitted, so it must not become
    a silently retryable failure.
    """
    durable, task, ctx, images = _single_task(tmp_path)

    class _ErrProvider(ScriptedVisionProvider):
        def analyze(self, request):
            return VisionResponse(
                ok=False, transport_status="error", provider=self.kind,
                model=self.model, error="boom", http_status=None,
            )

    out = dispatch_task(
        task, provider=_ErrProvider(authorized=True), durable=durable, ctx=ctx,
        images=images,
    )
    assert out.status == OUTCOME_UNCERTAIN
    assert out.observations == ()
    assert durable.provider_task_counts()["uncertain"] == 1


def test_truncated_without_complete_object_is_unusable(tmp_path):
    durable, task, ctx, images = _single_task(tmp_path)
    provider = _TruncatingProvider(
        responses={task.task_kind: '{"observations":[{"observation_type":"visible_text"'}
    )
    out = dispatch_task(
        task, provider=provider, durable=durable, ctx=ctx, images=images,
    )
    assert out.status == OUTCOME_UNUSABLE
    assert out.observations == ()


def test_duplicate_region_is_deduplicated(tmp_path):
    """Two proposals for one region authorize exactly one provider request."""
    project, execution, durable, page_by_region, images, contexts = _unreadable_run(tmp_path)
    provider = _scripted_provider()
    report = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts=contexts, images=images, page_by_region=page_by_region,
    )
    regions = [o.task.region_key for o in report.outcomes]
    assert len(regions) == len(set(regions))
    fingerprints = [o.task.request_fingerprint for o in report.outcomes]
    assert len(fingerprints) == len(set(fingerprints))


def test_truncated_salvage_is_not_committed_as_a_resolved_result(tmp_path):
    """Regression (review B F1/F5/F6): a truncated read is retained but never
    counts as a resolved, committed result, and is retried."""
    durable, task, ctx, images = _single_task(tmp_path)
    provider = _TruncatingProvider(
        responses={
            task.task_kind: (
                '{"observations":[{"observation_type":"visible_text",'
                '"text_seen":"8200","evidence_text":"8200 mm"},{"observation_type":"dim'
            )
        }
    )
    out = dispatch_task(task, provider=provider, durable=durable, ctx=ctx, images=images)
    assert out.status == OUTCOME_TRUNCATED_SALVAGED
    assert out.observations
    assert out.resolved_question is False
    # The salvaged observations are marked incomplete so they cannot be mistaken
    # for a complete read.
    assert all(o.validation_status == "incomplete_output" for o in out.observations)
    # Nothing is committed: an identical re-dispatch is attempted again, not reused.
    assert durable.provider_result(task.request_fingerprint) is None
    again = dispatch_task(
        task, provider=provider, durable=durable, ctx=ctx, images=images
    )
    assert again.status == OUTCOME_TRUNCATED_SALVAGED


def test_wellformed_but_empty_response_is_unusable_not_malformed(tmp_path):
    """Regression (review B F4): parsed JSON with no observation is unusable."""
    durable, task, ctx, images = _single_task(tmp_path)
    provider = ScriptedVisionProvider(
        responses={task.task_kind: json.dumps({"observations": []})}
    )
    out = dispatch_task(task, provider=provider, durable=durable, ctx=ctx, images=images)
    assert out.status == OUTCOME_UNUSABLE
    assert out.errors
    assert durable.provider_result(task.request_fingerprint) is None


def test_provider_task_records_full_provenance(tmp_path):
    project, execution, durable, page_by_region, images, contexts = _unreadable_run(tmp_path)
    provider = _scripted_provider()
    boundary = plan_provider_dispatch(execution, provider)
    intent = boundary.plans[0]
    task = build_provider_task(intent, page_uid=page_by_region[intent.region_key])
    assert task.provider == PROVIDER_SCRIPTED
    assert task.model
    assert task.prompt_version
    assert task.response_schema_version
    assert task.max_output_tokens > 0
    assert task.request_fingerprint


# ---------------------------------------------------------------------------
# Regression (Phase 6 final review): durable reuse and committed provenance
# ---------------------------------------------------------------------------


def test_durable_reuse_does_not_require_source_images(tmp_path):
    """A result already durably committed fully answers the request, so a resume
    that no longer holds the rendered region reuses it (no error, no re-billing)
    instead of failing the idempotency check on a missing image."""
    durable, task, ctx, images = _single_task(tmp_path)
    first = dispatch_task(
        task, provider=_scripted_provider(), durable=durable, ctx=ctx, images=images
    )
    assert first.status == OUTCOME_DISPATCHED
    again = dispatch_task(
        task, provider=_scripted_provider(), durable=durable, ctx=ctx, images=[]
    )
    assert again.status == OUTCOME_REUSED_DURABLE
    assert again.resolved_question is True


def test_committed_provenance_records_task_kind_and_timeout(tmp_path):
    """The committed payload ties a result back to the task kind actually
    requested (and the timeout used), not just provider/model/prompt."""
    durable, task, ctx, images = _single_task(tmp_path)
    out = dispatch_task(
        task, provider=_scripted_provider(), durable=durable, ctx=ctx, images=images
    )
    assert out.status == OUTCOME_DISPATCHED
    stored = durable.provider_result(task.request_fingerprint)
    provenance = stored["provenance"]
    assert provenance["task_kind"] == task.task_kind
    assert provenance["timeout_s"] == task.timeout_s
    assert provenance["page_uid"] == task.page_uid


def test_durable_reuse_surfaces_the_stored_observations(tmp_path):
    """A reused result must still return the paid-for reading (in its durable
    serialized form) rather than dropping it while claiming resolution."""
    durable, task, ctx, images = _single_task(tmp_path)
    first = dispatch_task(
        task, provider=_scripted_provider(), durable=durable, ctx=ctx, images=images
    )
    assert first.status == OUTCOME_DISPATCHED
    again = dispatch_task(
        task, provider=_scripted_provider(), durable=durable, ctx=ctx, images=[]
    )
    assert again.status == OUTCOME_REUSED_DURABLE
    assert again.resolved_question is True
    # The cached observations are surfaced, not discarded.
    assert again.observations
    assert again.observations[0]["text_seen"] == "8200"


def test_incomplete_transport_is_not_committed_as_a_resolved_result(tmp_path):
    """A response that stopped early (``transport_status='incomplete'``) but
    carries no ``finish_reason`` must still be treated as incomplete, salvaged
    and never committed as a resolved result."""
    durable, task, ctx, images = _single_task(tmp_path)

    class _IncompleteProvider(ScriptedVisionProvider):
        def analyze(self, request):
            r = super().analyze(request)
            r.transport_status = "incomplete"
            r.finish_reason = None
            return r

    provider = _IncompleteProvider(
        responses={task.task_kind: json.dumps(VALID_BODY)}, authorized=True
    )
    out = dispatch_task(task, provider=provider, durable=durable, ctx=ctx, images=images)
    assert out.status == OUTCOME_TRUNCATED_SALVAGED
    assert out.resolved_question is False
    assert durable.provider_result(task.request_fingerprint) is None


def test_open_member_question_is_not_suppressed_by_a_resolved_authority(tmp_path):
    """If one necessary question about a region is resolved by canonical evidence
    but another necessary question about the SAME region is still open, the region
    must still be dispatched (one intent), never silently reused as answered."""
    from dataclasses import dataclass

    from bim_engine.config import Config
    from bim_engine.storage import Database

    cfg = Config(data_dir=tmp_path / "d", source_root=tmp_path / "s")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    durable = V2DurableRun(db, "run-suppress")
    durable.plan(
        plan_digest="pd", snapshot_id="snap", orchestrator_version="1.0.0",
        requirements=[],
    )

    @dataclass
    class _FU:
        question_id: str
        region_key: str
        origin: str
        necessary: bool

    class _Exec:
        snapshot_id = "snap"
        questions = (
            {"question_id": "qC", "status": "resolved", "page_uid": "page-1"},
            {"question_id": "qD", "status": "open", "page_uid": "page-1"},
        )
        # qC is the authoritative (first necessary) proposal and is resolved;
        # qD is a necessary proposal on the same region that is still open.
        follow_up = (
            _FU("qC", "REGION", "native_evidence_incomplete", True),
            _FU("qD", "REGION", "dimension_unresolved", True),
        )

    provider = _scripted_provider()
    report = dispatch_provider_requests(
        _Exec(), provider, provider=provider, durable=durable,
        contexts={"page-1": ValidationContext(page_uid="page-1")},
        images={"REGION": [_png("REGION")]},
        page_by_region={"REGION": "page-1"},
    )
    assert report.dispatched == 1
    assert not any(o.status == OUTCOME_REUSED_CANONICAL for o in report.outcomes)
    assert len(report.outcomes) == 1  # one intent per region, still deduplicated

