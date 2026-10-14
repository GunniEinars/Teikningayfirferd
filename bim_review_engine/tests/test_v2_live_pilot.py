"""V2 live-pilot preparation — gated adapter, content binding and bounded scope.

These tests prove the *preparation* guarantees of the first synthetic DeepSeek
pilot **without making any live request**:

* the live path is refused by default and cannot be enabled by an environment
  variable alone (a content-bound, bounded authorization is required);
* a declared live provider is refused unless a valid authorization permits it;
* the authorization is bound to the run's exact content fingerprint and fails
  closed on changed content;
* the external-request ceiling is enforced, and an exhausted budget leaves the
  remaining regions *visible and unresolved* (never silently dropped);
* the mock workflow measures planted ground truth and reuses committed results;
* the credential is never printed or exported.

Every test either uses the deterministic instrumented mock or a *declared-live
mock* whose ``analyze`` never touches the network.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevError,
    pilot_content_fingerprint,
    run_v2_dev_analysis,
)
from bim_engine.v2_live_pilot import (
    ENV_V2_LIVE_PILOT,
    ENV_V2_PILOT_CONTENT,
    ENV_V2_PILOT_ID,
    ENV_V2_PILOT_MAX_REQUESTS,
    LivePilotAuthorization,
    LivePilotSession,
    V2LivePilotError,
    authorize_live_pilot,
    build_deepseek_provider,
    live_pilot_authorization,
    run_live_pilot,
)
from bim_engine.v2_provider_integration import ProviderIntegrationError
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._v2_phase6_fixtures import project_visual_only_conflict
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "9500",
            "evidence_text": "9500 mm malikvardi",
        }
    ]
}


def _snapshot(project):
    collection = build_collection_model(project.db, project.run_id)
    return build_evidence_snapshot(
        project.db, project.run_id, collection=collection
    )


def _pilot_env(content: str, *, max_requests: str = "2", pilot_id: str = "pilot-test-1"):
    return {
        **DEV,
        ENV_V2_LIVE_PILOT: "1",
        ENV_V2_PILOT_ID: pilot_id,
        ENV_V2_PILOT_CONTENT: content,
        ENV_V2_PILOT_MAX_REQUESTS: max_requests,
    }


def _live_mock() -> "LiveMockProvider":
    return LiveMockProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )


def _live_vision_config() -> VisionConfig:
    return VisionConfig(
        provider=PROVIDER_DEEPSEEK,
        model="deepseek-flash",
        authorized=True,
        collection_authorized=True,
        thinking=False,
        max_output_tokens=4096,
    )


class LiveMockProvider(InstrumentedMockProvider):
    """A *declared-live* mock that never performs network I/O.

    It exists so the live-admission path (``is_live``/``requires_authorization``)
    can be exercised deterministically: it is admitted only through a valid
    authorization, and it records every ``analyze`` invocation.
    """

    kind = PROVIDER_DEEPSEEK
    name = "v2_live_mock"
    is_live = True
    requires_authorization = True

    def __init__(self, responses=None):
        super().__init__(responses or {}, model="deepseek-flash", authorized=True)
        self.analyze_calls = 0

    def analyze(self, request):
        self.analyze_calls += 1
        return super().analyze(request)


# ---------------------------------------------------------------------------
# Authorization parsing / content binding
# ---------------------------------------------------------------------------


def test_no_pilot_declared_returns_none():
    assert live_pilot_authorization({}) is None
    assert live_pilot_authorization({ENV_V2_LIVE_PILOT: "0"}) is None
    assert live_pilot_authorization(DEV) is None


@pytest.mark.parametrize(
    "override",
    [
        {ENV_V2_PILOT_ID: ""},
        {ENV_V2_PILOT_CONTENT: ""},
        {ENV_V2_PILOT_MAX_REQUESTS: "0"},
        {ENV_V2_PILOT_MAX_REQUESTS: "-3"},
        {ENV_V2_PILOT_MAX_REQUESTS: "many"},
    ],
)
def test_declared_but_incomplete_pilot_fails_closed(override):
    env = {
        ENV_V2_LIVE_PILOT: "1",
        ENV_V2_PILOT_ID: "p",
        ENV_V2_PILOT_CONTENT: "abc",
        ENV_V2_PILOT_MAX_REQUESTS: "2",
        **override,
    }
    with pytest.raises(V2LivePilotError):
        live_pilot_authorization(env)


def test_authorization_is_content_bound_and_requires_dev_gate(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    snapshot = _snapshot(project)
    fingerprint = pilot_content_fingerprint(snapshot)

    # No pilot declared -> refused.
    with pytest.raises(V2LivePilotError):
        authorize_live_pilot(snapshot, DEV)
    # Wrong content fingerprint -> refused (historical authorization is not
    # consent for changed files).
    with pytest.raises(V2LivePilotError):
        authorize_live_pilot(snapshot, _pilot_env("not-the-fingerprint"))
    # Correct fingerprint -> permitted.
    authorization = authorize_live_pilot(snapshot, _pilot_env(fingerprint))
    assert authorization.pilot_id == "pilot-test-1"
    assert authorization.max_requests == 2
    assert authorization.permits_content(fingerprint) is True
    # The DEV gate is required even for a correct fingerprint.
    with pytest.raises(V2LivePilotError):
        authorize_live_pilot(
            snapshot,
            {
                ENV_V2_LIVE_PILOT: "1",
                ENV_V2_PILOT_ID: "p",
                ENV_V2_PILOT_CONTENT: fingerprint,
                ENV_V2_PILOT_MAX_REQUESTS: "2",
            },
        )


def test_pilot_content_fingerprint_is_deterministic_and_content_bound(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    first = pilot_content_fingerprint(_snapshot(project))
    second = pilot_content_fingerprint(_snapshot(project))
    assert first == second  # deterministic for identical evidence

    # A different collection (different drawings) has a different fingerprint.
    other_root = tmp_path / "other"
    other_root.mkdir()
    db, cfg, run_id, _ = run_pdf_run(
        other_root,
        {
            "x.pdf": lambda p: drawing_pdf(p, number="90071-AR-902-99999-1-00-A41",
                                           dimensions=((297.0, "1111"),)),
        },
    )
    other = pilot_content_fingerprint(
        build_evidence_snapshot(
            db, run_id, collection=build_collection_model(db, run_id)
        )
    )
    assert other != first


# ---------------------------------------------------------------------------
# Live admission: default refusal, explicit permission, bounded scope
# ---------------------------------------------------------------------------


def test_declared_live_provider_refused_without_authorization(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    provider = _live_mock()
    with pytest.raises(ProviderIntegrationError):
        run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=provider, env=DEV
        )
    assert provider.analyze_calls == 0


def test_live_authorization_bound_to_wrong_content_blocks_before_dispatch(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    provider = _live_mock()
    stale = LivePilotAuthorization(
        pilot_id="stale", content_fingerprint="deadbeef", max_requests=5
    )
    with pytest.raises(V2DevError):
        run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=provider,
            live_authorization=stale, dispatch_vision_config=_live_vision_config(),
            env=DEV,
        )
    assert provider.analyze_calls == 0


def test_authorized_live_pilot_dispatches_and_respects_budget(tmp_path):
    """Two genuinely necessary regions, a budget of one: exactly one external
    request, the second region left visible and unresolved."""
    project = project_visual_only_conflict(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="budget-1", content_fingerprint=fingerprint, max_requests=1
    )
    provider = _live_mock()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        live_authorization=authorization, dispatch_vision_config=_live_vision_config(),
        env=DEV,
    )
    assert report.provider_live is True
    assert report.live_requests == 1
    assert provider.analyze_calls == 1
    assert report.provider_requests == 1
    assert report.provider_outcomes.get("pilot_budget_exhausted") == 1
    # The unbudgeted region stays a visible, necessary, unresolved inspection.
    assert report.necessary_follow_ups == 2
    assert report.engineering_complete is False
    assert report.partial_coverage is True


def test_authorized_live_pilot_within_budget_dispatches_all_necessary(tmp_path):
    project = project_visual_only_conflict(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="budget-2", content_fingerprint=fingerprint, max_requests=4
    )
    provider = _live_mock()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        live_authorization=authorization, dispatch_vision_config=_live_vision_config(),
        env=DEV,
    )
    assert report.live_requests == 2
    assert provider.analyze_calls == 2
    assert report.provider_outcomes.get("pilot_budget_exhausted") is None
    assert report.provider_outcomes.get("dispatched") == 2


class LiveProviderWithoutTelemetry(ScriptedVisionProvider):
    """A declared-live provider that exposes no ``telemetry`` property.

    This mirrors the *shipped* DeepSeek provider (only the instrumented mock has
    ``telemetry``). Regression for the first live pilot, which crashed while
    building the report *after* a paid external request because the report path
    assumed every provider exposes ``telemetry``.
    """

    kind = PROVIDER_DEEPSEEK
    name = "v2_live_no_telemetry"
    is_live = True
    requires_authorization = True


def test_live_provider_without_telemetry_still_builds_report(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="no-telemetry", content_fingerprint=fingerprint, max_requests=3
    )
    provider = LiveProviderWithoutTelemetry(
        {"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )
    # The stand-in must not expose telemetry, or the regression is not exercised.
    assert not hasattr(provider, "telemetry")
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        live_authorization=authorization, dispatch_vision_config=_live_vision_config(),
        env=DEV,
    )
    assert report.provider_live is True
    assert report.live_requests == 1
    # A live provider without telemetry reports an empty telemetry mapping rather
    # than crashing; the real usage lives in the durable outcomes.
    assert report.provider_telemetry == {}
    assert report.provider_outcomes.get("dispatched") == 1


def test_exhausted_budget_still_reuses_committed_results(tmp_path):
    """The ceiling must never block a *free* durable reuse."""
    project = project_visual_only_conflict(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="reuse", content_fingerprint=fingerprint, max_requests=2
    )
    first = _live_mock()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=first,
        live_authorization=authorization, dispatch_vision_config=_live_vision_config(),
        env=DEV,
    )
    assert first.analyze_calls == 2

    second = _live_mock()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=second,
        live_authorization=authorization, dispatch_vision_config=_live_vision_config(),
        env=DEV,
    )
    assert second.analyze_calls == 0
    assert report.live_requests == 0
    # Phase 8: both reads are canonical evidence, so no equivalent region is
    # re-proposed; the ceiling never even needs to be consulted.
    assert report.provider_outcomes == {}


def test_run_live_pilot_budget_is_cumulative_across_invocations(tmp_path):
    """A bounded pilot cannot multiply requests by being invoked twice."""
    project = project_visual_only_conflict(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="cumulative", content_fingerprint=fingerprint, max_requests=1
    )
    provider = _live_mock()
    session = LivePilotSession(
        provider=provider, vision_config=_live_vision_config(),
        authorization=authorization,
    )
    env = {**DEV, ENV_V2_SYNTHETIC_ROOTS: str(tmp_path)}
    first = run_live_pilot(
        project.db, project.config, project.run_id,
        authorization=authorization, session=session, env=env,
    )
    assert first.live_requests == 1
    assert provider.analyze_calls == 1
    # The remaining region was left visible/unresolved by the exhausted budget.
    assert first.provider_outcomes.get("pilot_budget_exhausted") == 1

    # A second invocation cannot exceed the single authorized maximum: the
    # cumulative provider-task count already satisfies it, so nothing is sent.
    second = run_live_pilot(
        project.db, project.config, project.run_id,
        authorization=authorization, session=session, env=env,
    )
    assert provider.analyze_calls == 1  # unchanged: no further external request
    assert second.live_requests == 0


def test_run_live_pilot_requires_dev_gate(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    authorization = LivePilotAuthorization(
        pilot_id="p", content_fingerprint="x", max_requests=1
    )
    session = LivePilotSession(
        provider=_live_mock(),
        vision_config=_live_vision_config(),
        authorization=authorization,
    )
    with pytest.raises(V2DevError):
        run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=authorization, session=session, env={},
        )


# ---------------------------------------------------------------------------
# Credential boundary
# ---------------------------------------------------------------------------


def test_build_deepseek_provider_fails_closed_without_credential(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    authorization = LivePilotAuthorization(
        pilot_id="p", content_fingerprint="x", max_requests=1
    )
    with pytest.raises(V2LivePilotError):
        build_deepseek_provider(authorization, env={})


def test_deepseek_provider_never_exposes_the_credential(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-a-real-key")
    authorization = LivePilotAuthorization(
        pilot_id="p", content_fingerprint="x", max_requests=1
    )
    session = build_deepseek_provider(authorization)
    assert session.provider.is_live is True
    assert session.provider.kind == PROVIDER_DEEPSEEK
    assert session.vision_config.model == "deepseek-flash"
    # Provenance is safe-for-storage and never contains the credential value.
    rendered = json.dumps(session.provider.provenance(), default=str)
    assert "sk-test-not-a-real-key" not in rendered
    assert "api_key" not in rendered.lower() or "api_key_env" in rendered.lower()


# ---------------------------------------------------------------------------
# Mock workflow: ground truth + reuse (no live call)
# ---------------------------------------------------------------------------


def _recall(truth, findings) -> int:
    return sum(
        1
        for d in truth.discrepancies
        if any(d.matches(f) for f in findings)
    )


def _false_positives(truth, findings):
    from bim_engine.profiles import norm_identifier

    non = {norm_identifier(e) for e in truth.non_discrepancy_elements}
    return [
        f for f in findings
        if norm_identifier(f.element) in non
        and not any(d.matches(f) for d in truth.discrepancies)
    ]


def test_mock_pilot_measures_ground_truth_without_any_live_call(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    provider = InstrumentedMockProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=DEV
    )
    truth = project.truth

    assert provider.is_live is False  # a non-live mock never needs authorization
    assert report.provider_live is False
    assert report.live_requests == 0
    # The planted native conflict is found with no provider call; the equivalent
    # band must not become a false finding, and no other finding may appear.
    assert report.findings
    assert _recall(truth, report.findings) == len(truth.discrepancies)
    assert _false_positives(truth, report.findings) == []
    assert len(report.findings) == len(truth.discrepancies)
    # Exactly one genuinely necessary visual read (the scanned sheet); no others.
    assert report.necessary_follow_ups == truth.expected_necessary_follow_ups
    assert report.provider_requests == 1
    # A scanned sheet keeps the *execution* honestly insufficient while
    # engineering completeness (coverage-derived) is separately False.
    assert report.execution_status == "insufficient"
    assert report.engineering_complete is False
    assert report.partial_coverage is True

    # A second identical pass reuses the durable result: no new provider request.
    second = InstrumentedMockProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )
    report2 = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=second, env=DEV
    )
    assert second.telemetry["calls"] == 0
    assert report2.provider_requests == 0
    # Phase 8: the read is canonical evidence, so nothing is re-dispatched.
    assert report2.provider_outcomes == {}


# ---------------------------------------------------------------------------
# Pilot storage isolation + manifest
# ---------------------------------------------------------------------------


def test_pilot_storage_is_isolated_and_authorized(tmp_path):
    """The pilot project lives entirely inside an authorized synthetic root."""
    from bim_engine.v2_dev_runtime import authorize_synthetic_data_dir

    authorized = tmp_path / "authorized-root"
    authorized.mkdir()
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(authorized)}
    project = project_deepseek_pilot(authorized)

    resolved = authorize_synthetic_data_dir(project.config.data_dir, env)
    assert str(resolved).startswith(str(authorized.resolve()))
    db_dir = authorize_synthetic_data_dir(Path(project.db.db_path).parent, env)
    assert str(db_dir).startswith(str(authorized.resolve()))
    # The database actually written to is inside the authorized root.
    assert Path(project.db.db_path).resolve().is_relative_to(authorized.resolve())

    # A database outside the authorized root is refused outright.
    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(V2DevError):
        authorize_synthetic_data_dir(outside, env)


def test_pilot_manifest_matches_ground_truth(tmp_path):
    from tools.v2_pilot_manifest import build_manifest

    authorized = tmp_path / "pilot-root"
    authorized.mkdir()
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(authorized)}
    manifest = build_manifest(authorized, max_requests=3, env=env)
    assert manifest["planned_provider_inspections"]["necessary_count"] == 1
    assert manifest["planned_provider_inspections"]["necessary_regions"]
    assert manifest["ground_truth"]["discrepancies"] == ["GRID A-B"]
    assert manifest["ground_truth"]["non_discrepancy_elements"] == ["GRID B-C"]
    assert manifest["authorization"]["max_authorized_requests"] == 3
    assert manifest["authorization"]["provider_concurrency"] == 1
    assert manifest["versions"]["model"] == "deepseek-flash"
    assert manifest["versions"]["prompt_version"]
    assert manifest["versions"]["visual_schema_version"]
    assert set(manifest["sources"]["pdfs_sha256"]) == {
        "plan-a.pdf",
        "burd-b.pdf",
        "scan-c.pdf",
    }
    assert manifest["abort_conditions"]
    assert manifest["acceptance_criteria"]


def test_live_pilot_runner_refuses_without_authorization(tmp_path, monkeypatch):
    """The live runner CLI fails closed without the DEV gate or a declaration."""
    from tools.v2_live_pilot_run import main as run_pilot_tool

    authorized = tmp_path / "root"
    authorized.mkdir()
    project = project_deepseek_pilot(authorized)
    data_dir = str(project.config.data_dir)
    argv = ["--data-dir", data_dir, "--run-id", project.run_id]

    # DEV + synthetic root, but no PILOT declaration -> refused (exit 2).
    monkeypatch.setenv(ENV_V2_DEV, "1")
    monkeypatch.setenv(ENV_V2_SYNTHETIC_ROOTS, str(authorized))
    monkeypatch.delenv(ENV_V2_LIVE_PILOT, raising=False)
    assert run_pilot_tool(argv) == 2

    # No DEV gate at all -> refused (exit 2).
    monkeypatch.delenv(ENV_V2_DEV, raising=False)
    assert run_pilot_tool(argv) == 2


def test_cumulative_ceiling_counts_retryable_failures(tmp_path):
    """Regression (independent review, HIGH): the experiment-wide ceiling must
    count *external attempts*, including failed/retried ones, so repeated
    invocations can never multiply the authorized maximum."""
    project = project_visual_only_conflict(tmp_path)
    fingerprint = pilot_content_fingerprint(_snapshot(project))
    authorization = LivePilotAuthorization(
        pilot_id="retryable", content_fingerprint=fingerprint, max_requests=2
    )
    provider = LiveMockProvider(
        responses={"native_evidence_incomplete": json.dumps({"observations": []})}
    )
    session = LivePilotSession(
        provider=provider, vision_config=_live_vision_config(),
        authorization=authorization,
    )
    env = {**DEV, ENV_V2_SYNTHETIC_ROOTS: str(tmp_path)}
    for _ in range(5):
        run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=authorization, session=session, env=env,
        )
    # Two necessary regions, one authorized ceiling of two: no retry may exceed it.
    assert provider.analyze_calls == 2
    assert session.authorization.max_requests == 2


def test_manifest_tool_refuses_unauthorized_or_production_root(tmp_path):
    from tools.v2_pilot_manifest import build_manifest

    # No DEV gate -> refused before any write.
    with pytest.raises(V2DevError):
        build_manifest(tmp_path / "x", max_requests=1, env={})
    # DEV on, but the base dir is not an authorized synthetic root -> refused.
    other = tmp_path / "not-root"
    other.mkdir()
    with pytest.raises(V2DevError):
        build_manifest(
            other, max_requests=1,
            env={ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(tmp_path / "elsewhere")},
        )
