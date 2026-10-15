"""Gate-0 G0-4 regression â€” localized escalation through the sanctioned live path.

The defect: the only sanctioned live entrypoint (``v2_live_pilot.run_live_pilot``,
driven by ``tools/v2_live_pilot_run.py``) never enabled ``localized_escalation``, so
the accepted Phase 9 localized-crop regime was unreachable during a live DeepSeek
qualification.

These tests drive the *actual entrypoint* with the deterministic instrumented mock
(no network) and prove:

* default behaviour is unchanged (whole-page overview only; no crop);
* when the authorization declares localized escalation, the entrypoint renders a
  genuine bounded crop that is **smaller than the source page**, the shipped
  validator trusts the small label it quarantines from the overview, and the
  resulting observation is source-bound with coordinates that map back inside the
  requested crop.
"""

from __future__ import annotations

import json

import fitz
import pytest

from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    pilot_content_fingerprint,
)
from bim_engine.v2_evidence_materialization import materialized_visual_run_id
from bim_engine.v2_live_pilot import (
    LivePilotAuthorization,
    LivePilotSession,
    run_live_pilot,
)
from bim_engine.v2_localized_inspection import LOCALIZED_RENDER_KIND
from bim_engine.vision import PROVIDER_SCRIPTED, VisionConfig
from tests._v2_pilot_fixture import project_deepseek_pilot

PAGE_W, PAGE_H = 1191.0, 842.0


def _responder(request):
    """Return the centre pixel for a crop (so the reading maps inside the crop)."""
    if request.task_kind == "low_trust_observation":
        doc = fitz.open(stream=request.images[0].data, filetype="png")
        try:
            x, y = doc[0].rect.width / 2.0, doc[0].rect.height / 2.0
        finally:
            doc.close()
    else:
        x, y = 10, 10
    return json.dumps({
        "observations": [
            {
                "observation_type": "dimension",
                "text_seen": "9500",
                "image_x": x,
                "image_y": y,
                "evidence_text": "9500",
                "confidence": "high",
            }
        ]
    })


def _mock() -> InstrumentedMockProvider:
    return InstrumentedMockProvider(responses={}, responder=_responder)


def _session(auth: LivePilotAuthorization) -> LivePilotSession:
    return LivePilotSession(
        provider=_mock(),
        vision_config=VisionConfig(
            provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True
        ),
        authorization=auth,
    )


def _authorization(project, *, localized: bool, max_requests: int = 12) -> LivePilotAuthorization:
    snapshot = build_evidence_snapshot(
        project.db, project.run_id,
        collection=build_collection_model(project.db, project.run_id),
    )
    return LivePilotAuthorization(
        pilot_id="wiring-test",
        content_fingerprint=pilot_content_fingerprint(snapshot),
        max_requests=max_requests,
        localized_escalation=localized,
    )


def _environment(tmp_path) -> dict:
    return {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(tmp_path)}


def _localized_rows(db, run_id):
    vrid = materialized_visual_run_id(run_id)
    return db.conn.execute(
        "SELECT page_uid, pdf_x0, pdf_y0, validation_status, region_json "
        "FROM visual_observations WHERE visual_run_id = ?",
        (vrid,),
    ).fetchall()


def test_live_entrypoint_reaches_a_genuine_localized_crop(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    env = _environment(tmp_path)
    scan_page = None
    try:
        # Pass 1 â€” overview only (the shipped default): a short label is
        # quarantined and the page keeps an open readability gap.
        overview_auth = _authorization(project, localized=False)
        first = run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=overview_auth, session=_session(overview_auth), env=env,
        )
        assert not first.engineering_complete

        # Pass 2 â€” localized escalation declared in the authorization: the entrypoint
        # must dispatch a genuine bounded crop and trust the small label.
        escalation_auth = _authorization(project, localized=True)
        escalation_mock = _mock()
        session = LivePilotSession(
            provider=escalation_mock,
            vision_config=VisionConfig(
                provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True
            ),
            authorization=escalation_auth,
        )
        run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=escalation_auth, session=session, env=env,
        )
        kinds = [c.task_kind for c in escalation_mock.calls]
        assert "low_trust_observation" in kinds, (
            f"the sanctioned live entrypoint must reach the localized crop; got {kinds}"
        )

        rows = _localized_rows(project.db, project.run_id)
        localized = []
        for r in rows:
            region = json.loads(r["region_json"]) if r["region_json"] else {}
            acq = region.get("acquisition") or {}
            if acq.get("render_kind") == LOCALIZED_RENDER_KIND:
                localized.append((r, acq))
        assert localized, f"a localized crop acquisition must be materialized; got {rows}"

        page_area = PAGE_W * PAGE_H
        for r, acq in localized:
            clip = [
                acq.get("crop_x0"), acq.get("crop_y0"),
                acq.get("crop_x1"), acq.get("crop_y1"),
            ]
            assert all(v is not None for v in clip), (
                f"crop geometry must be recorded; got {acq}"
            )
            crop_area = max(0.0, clip[2] - clip[0]) * max(0.0, clip[3] - clip[1])
            assert 0 < crop_area < page_area, (
                f"the crop must be genuinely smaller than the page; area {crop_area}"
            )
            # Coordinate mapping: the reading must map back inside the requested crop
            # (a reading outside the crop the model saw is not localized evidence).
            x0, y0, x1, y1 = clip
            assert x0 - 1.5 <= r["pdf_x0"] <= x1 + 1.5, (
                f"reading x {r['pdf_x0']} must fall inside crop [{x0},{x1}]"
            )
            assert y0 - 1.5 <= r["pdf_y0"] <= y1 + 1.5, (
                f"reading y {r['pdf_y0']} must fall inside crop [{y0},{y1}]"
            )
            scan_page = r["page_uid"]

        statuses = {r["validation_status"] for r, _ in localized}
        assert any(str(s).startswith("short_label_localized") for s in statuses), (
            f"the localized read must be trusted, not merely admitted; got {statuses}"
        )
    finally:
        project.db.close()
    assert scan_page, "the localized observation must be source-bound to the scan page"


def test_live_entrypoint_default_never_crops(tmp_path):
    """Without the declared regime, the entrypoint stays whole-page only."""
    project = project_deepseek_pilot(tmp_path)
    env = _environment(tmp_path)
    try:
        auth = _authorization(project, localized=False)
        mock = _mock()
        session = LivePilotSession(
            provider=mock,
            vision_config=VisionConfig(
                provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True
            ),
            authorization=auth,
        )
        run_live_pilot(
            project.db, project.config, project.run_id,
            authorization=auth, session=session, env=env,
        )
        kinds = [c.task_kind for c in mock.calls]
        assert "low_trust_observation" not in kinds
        for r in _localized_rows(project.db, project.run_id):
            region = json.loads(r["region_json"]) if r["region_json"] else {}
            acq = region.get("acquisition") or {}
            assert acq.get("render_kind") != LOCALIZED_RENDER_KIND
    finally:
        project.db.close()


def test_authorization_parses_localized_flag_default_off(monkeypatch):
    from bim_engine.v2_live_pilot import (
        ENV_V2_LIVE_PILOT,
        ENV_V2_PILOT_CONTENT,
        ENV_V2_PILOT_ID,
        ENV_V2_PILOT_LOCALIZED,
        ENV_V2_PILOT_MAX_REQUESTS,
        live_pilot_authorization,
    )

    base = {
        ENV_V2_LIVE_PILOT: "1",
        ENV_V2_PILOT_ID: "p",
        ENV_V2_PILOT_CONTENT: "abc",
        ENV_V2_PILOT_MAX_REQUESTS: "3",
    }
    assert live_pilot_authorization(base).localized_escalation is False
    on = dict(base, **{ENV_V2_PILOT_LOCALIZED: "1"})
    assert live_pilot_authorization(on).localized_escalation is True


def test_runtime_refuses_an_undeclared_localized_regime(tmp_path):
    """The declared regime is authoritative; an over-broad direct request fails closed."""
    from bim_engine.v2_dev_runtime import V2DevError, run_v2_dev_analysis

    project = project_deepseek_pilot(tmp_path)
    env = _environment(tmp_path)
    try:
        auth = _authorization(project, localized=False)  # overview-only authorization
        mock = _mock()
        with pytest.raises(V2DevError):
            run_v2_dev_analysis(
                project.db, project.config, project.run_id,
                provider=mock, live_authorization=auth,
                dispatch_vision_config=VisionConfig(
                    provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True
                ),
                env=env, localized_escalation=True,
            )
    finally:
        project.db.close()

