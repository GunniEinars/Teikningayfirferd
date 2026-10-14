"""V2 live-pilot provider accounting — a paid response is never silently verified.

Verification (not new remediation code) for the pilot's accounting guarantees,
including the fail-safe attempt recorded on the remediation's dispatch path. No
live call is made. Specifically:

* a paid external attempt that returns HTTP 200 but produces **no admissible
  observation** is durably counted (``provider_request_count`` +1), recorded as a
  retryable failure and **never** committed as a verified result;
* the experiment-wide request ceiling counts those attempts across invocations, so
  repeated invocations cannot multiply external requests;
* an offline replay (``provider=None``) dispatches nothing externally.

The provider used here is a *declared-live* mock whose ``analyze`` never touches
the network; it exists only to exercise the live-admission and accounting paths
deterministically.
"""

from __future__ import annotations

import json
import tempfile

import pytest

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    pilot_content_fingerprint,
    run_v2_dev_analysis,
)
from bim_engine.v2_durable import V2DurableRun
from bim_engine.v2_live_pilot import (
    LivePilotAuthorization,
    LivePilotSession,
    run_live_pilot,
)
from bim_engine.vision import VisionConfig
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

# The shape the live pilot returned: HTTP 200, structured JSON, no admissible
# observation. A paid attempt that must never be treated as verified.
FAILURE_SHAPE = json.dumps(
    {"observations": [{"type": "dimension", "value": "9500",
                       "location": "grid A-B"}]}
)


class LiveMockProvider(InstrumentedMockProvider):
    """A declared-live mock that records calls and never performs network I/O."""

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


def _live_config() -> VisionConfig:
    return VisionConfig(
        provider=PROVIDER_DEEPSEEK, model="deepseek-flash", authorized=True,
        collection_authorized=True, thinking=False, max_output_tokens=4096,
    )


def _fingerprint(project) -> str:
    collection = build_collection_model(project.db, project.run_id)
    snapshot = build_evidence_snapshot(
        project.db, project.run_id, collection=collection
    )
    return pilot_content_fingerprint(snapshot)


def test_paid_unusable_response_is_counted_and_never_verified(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    fingerprint = _fingerprint(project)
    authorization = LivePilotAuthorization(
        pilot_id="acct-1", content_fingerprint=fingerprint, max_requests=3
    )
    provider = LiveMockProvider(
        responses={"native_evidence_incomplete": FAILURE_SHAPE}
    )
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        live_authorization=authorization, dispatch_vision_config=_live_config(),
        env=DEV,
    )
    # The external request happened (and is billed)...
    assert provider.analyze_calls == 1
    assert report.live_requests == 1
    assert report.provider_outcomes.get("unusable_response") == 1
    # ...it is durably counted as an attempt...
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.provider_request_count() == 1
    # ...and it is NOT committed as a verified result.
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results WHERE skill_id = "
        "'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 0
    # The scanned sheet stays an explicit open gap.
    assert report.engineering_complete is False
    assert report.partial_coverage is True


def test_cumulative_ceiling_counts_failed_attempts_across_invocations(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    fingerprint = _fingerprint(project)
    authorization = LivePilotAuthorization(
        pilot_id="acct-2", content_fingerprint=fingerprint, max_requests=1
    )
    provider = LiveMockProvider(
        responses={"native_evidence_incomplete": FAILURE_SHAPE}
    )
    session = LivePilotSession(
        provider=provider, vision_config=_live_config(), authorization=authorization
    )
    env = {**DEV, ENV_V2_SYNTHETIC_ROOTS: str(tmp_path)}
    for _ in range(4):
        run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=authorization, session=session, env=env,
        )
    # The single authorized attempt is not multiplied by repeated invocations.
    assert provider.analyze_calls == 1
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.provider_request_count() == 1


class _RaisingProvider(LiveMockProvider):
    def analyze(self, request):
        self.analyze_calls += 1
        raise RuntimeError("transport blew up after transmission")


def test_a_dispatch_that_raises_is_still_durably_counted(tmp_path):
    """Fail safe: a paid call whose response handling raises is counted, not lost,
    so a hard ceiling can never be under-counted."""
    project = project_deepseek_pilot(tmp_path)
    fingerprint = _fingerprint(project)
    authorization = LivePilotAuthorization(
        pilot_id="acct-3", content_fingerprint=fingerprint, max_requests=3
    )
    provider = _RaisingProvider(responses={})
    with pytest.raises(RuntimeError):
        run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=provider,
            live_authorization=authorization, dispatch_vision_config=_live_config(),
            env=DEV,
        )
    assert provider.analyze_calls == 1
    durable = V2DurableRun(project.db, project.run_id)
    assert durable.provider_request_count() == 1
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results WHERE skill_id = "
        "'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 0


def test_offline_replay_dispatches_nothing_externally(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=None, env=DEV
    )
    assert report.live_requests == 0
    assert report.provider_requests == 0
    assert report.rendered_regions == 0
    assert report.provider_outcomes == {}
    assert report.engineering_complete is False
