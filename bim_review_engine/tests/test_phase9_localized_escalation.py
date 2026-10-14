"""V2 Phase 9 — overview -> localized escalation (offline, real renderer).

A low-trust overview read must not permanently prevent a justified localized
inspection. When escalation is enabled, a necessary region whose authoritative
question is a ``low_trust_observation`` with a known source coordinate is rendered
as a genuine bounded crop of that region; the shipped validator then trusts a small
label read from the localized regime that it quarantines from a whole-page overview.

All offline: real synthetic PDFs through the shipped renderer + the deterministic
instrumented mock. No network.
"""

from __future__ import annotations

import json
import tempfile

from bim_engine.constants import VALID_SHORT_LABEL_SUPPORTED
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_evidence_materialization import materialized_visual_run_id
from bim_engine.v2_localized_inspection import LOCALIZED_RENDER_KIND
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

# A short label near the top-left of whatever image is sent. The whole-page overview
# quarantines it as overview-only small text; a genuine localized crop trusts it.
BODY = {
    "observations": [
        {
            "observation_type": "dimension",
            "text_seen": "9500",
            "image_x": 10,
            "image_y": 10,
            "evidence_text": "9500",
            "confidence": "high",
        }
    ]
}


def _mock() -> InstrumentedMockProvider:
    payload = json.dumps(BODY)
    return InstrumentedMockProvider(
        responses={
            "page_overview": payload,
            "localized_region": payload,
            "native_evidence_incomplete": payload,
            "low_trust_observation": payload,
        }
    )


def _materialized_rows(db, run_id):
    vrid = materialized_visual_run_id(run_id)
    return db.conn.execute(
        "SELECT validation_status, region_json FROM visual_observations "
        "WHERE visual_run_id = ?", (vrid,),
    ).fetchall()


def test_escalation_produces_a_localized_crop_and_trusts_the_reading(tmp_path):
    project = project_deepseek_pilot(tmp_path)

    # Pass 1: whole-page overview only (no escalation). The short label is
    # quarantined and the page keeps an open readability gap.
    overview_mock = _mock()
    first = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=overview_mock, env=DEV,
    )
    assert not first.engineering_complete
    assert overview_mock.calls, "the overview pass must dispatch a whole-page read"

    # Pass 2: escalation enabled. The low-trust region is escalated to a genuine
    # bounded crop, which the shipped validator trusts.
    escalation_mock = _mock()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=escalation_mock,
        env=DEV, localized_escalation=True,
    )
    kinds = [c.task_kind for c in escalation_mock.calls]
    assert "low_trust_observation" in kinds, (
        f"a justified localized crop must be dispatched; got {kinds}"
    )
    rows = _materialized_rows(project.db, project.run_id)
    localized = [
        json.loads(r["region_json"])["acquisition"]["render_kind"]
        for r in rows
        if r["region_json"] and "acquisition" in (json.loads(r["region_json"]) or {})
    ]
    assert LOCALIZED_RENDER_KIND in localized, (
        f"the escalated acquisition must be a localized crop; got {localized}"
    )
    assert any(r["validation_status"] == VALID_SHORT_LABEL_SUPPORTED for r in rows), (
        "the localized read must be trusted"
    )


def test_escalation_is_not_blanket_applied(tmp_path):
    """Without a prior low-trust coordinate, no justified crop is generated."""
    project = project_deepseek_pilot(tmp_path)
    mock = _mock()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=mock, env=DEV,
        localized_escalation=True,
    )
    rows = _materialized_rows(project.db, project.run_id)
    render_kinds = {
        json.loads(r["region_json"])["acquisition"]["render_kind"]
        for r in rows
        if r["region_json"] and "acquisition" in (json.loads(r["region_json"]) or {})
    }
    assert LOCALIZED_RENDER_KIND not in render_kinds


def test_escalation_converges_when_the_crop_disagrees_with_the_overview(tmp_path):
    """A localized crop that reads a DIFFERENT value must not re-justify forever.

    The overview reads 9500; the crop reads 8500 (a genuine contradiction). The
    region is escalated at most once; the overview's low-trust question is not
    re-authorized on every pass (escalation convergence).
    """
    project = project_deepseek_pilot(tmp_path)

    def responder(request):
        value = "8500" if request.task_kind == "low_trust_observation" else "9500"
        return json.dumps({
            "observations": [
                {
                    "observation_type": "dimension",
                    "text_seen": value,
                    "image_x": 10,
                    "image_y": 10,
                    "evidence_text": value,
                    "confidence": "high",
                }
            ]
        })

    def run():
        return run_v2_dev_analysis(
            project.db, project.config, project.run_id, env=DEV,
            localized_escalation=True,
            provider=InstrumentedMockProvider(responses={}, responder=responder),
        )

    run()
    run()
    third = run()
    assert third.remaining_necessary_follow_ups <= 1, (
        "escalation must converge even when the crop contradicts the overview"
    )
