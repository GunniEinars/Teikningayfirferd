"""Gate-0 E - experiment-wide provider-attempt accounting (independent review R1)."""
from __future__ import annotations

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    pilot_content_fingerprint,
)
from bim_engine.v2_durable import V2DurableRun
from bim_engine.v2_live_pilot import (
    LivePilotAuthorization,
    LivePilotSession,
    run_live_pilot,
)
from bim_engine.vision import VisionConfig
from tests._v2_pilot_fixture import project_deepseek_pilot

_SPENT_ROW = (
    "INSERT INTO v2_requirement_results (run_id, requirement_id, plan_digest, "
    "skill_id, status, attempts, created_at, updated_at) "
    "VALUES (?, ?, 'plan', 'provider_visual_read', 'failed', ?, 'now', 'now')"
)


class _DeclaredLiveMock(InstrumentedMockProvider):
    is_live = True
    kind = PROVIDER_DEEPSEEK
    requires_authorization = True


def _fingerprint(project) -> str:
    snapshot = build_evidence_snapshot(
        project.db, project.run_id,
        collection=build_collection_model(project.db, project.run_id),
    )
    return pilot_content_fingerprint(snapshot)


def _spend_across_an_earlier_run(project, attempts: int) -> None:
    V2DurableRun(project.db, project.run_id)  # ensure the durable schema exists
    project.db.conn.execute(_SPENT_ROW, ("run-earlier", "req-1", attempts))
    project.db.conn.commit()


def test_experiment_wide_count_is_not_reset_by_a_new_run_id(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    try:
        _spend_across_an_earlier_run(project, 3)
        fresh = V2DurableRun(project.db, "run-new")
        assert fresh.provider_request_count() == 0  # per-run view of a fresh run
        assert fresh.provider_request_count_experiment_wide() == 3  # not reset
    finally:
        project.db.close()


def test_entrypoint_enforces_the_experiment_wide_ceiling(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(tmp_path)}
    try:
        _spend_across_an_earlier_run(project, 5)
        auth = LivePilotAuthorization(
            pilot_id="ceiling", content_fingerprint=_fingerprint(project),
            max_requests=5, provider_kind=PROVIDER_DEEPSEEK,
        )
        mock = _DeclaredLiveMock(responses={})
        session = LivePilotSession(
            provider=mock,
            vision_config=VisionConfig(
                provider=PROVIDER_DEEPSEEK, model="deepseek-flash", authorized=True
            ),
            authorization=auth,
        )
        report = run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=auth, session=session, env=env,
        )
        assert mock.calls == [], "a new run id must not reset the experiment-wide ceiling"
        assert report.live_requests == 0
    finally:
        project.db.close()
