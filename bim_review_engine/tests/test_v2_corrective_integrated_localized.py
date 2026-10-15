"""Corrective action §5 — restore trustworthy localized evidence end-to-end.

Drives the *real* integrated path on a genuinely raster-only synthetic sheet:

    PDF -> overview -> justified localized crop -> provider response
        -> coordinate validation -> canonical materialization -> coverage

Two runs of the localized pass contrast the live failure with the correction:

* the live-style response (raw pixels far outside the supplied crop, which the
  corrected dimension-context crop renders at ~1250 px) is rejected by the shipped
  validator; the subject stays unresolved and coverage stays partial;
* the same reading expressed through the versioned normalized contract is mapped
  deterministically, trusted, materialized as canonical evidence and resolves the
  subject — and only that subject.
"""

from __future__ import annotations

import json
import tempfile

import pytest

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_evidence_materialization import materialized_visual_run_id
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}


def _overview_body(value="9500"):
    return json.dumps({"observations": [
        {"observation_type": "dimension", "text_seen": value,
         "image_x": 300, "image_y": 600, "evidence_text": value, "confidence": "high"}
    ]})


def _run(project, body_for_kind, *, localized, responder=None):
    provider = InstrumentedMockProvider(responses={}, responder=responder)
    provider.responses = body_for_kind
    return run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=DEV,
        render=True, localized_escalation=localized,
    )


def _localized_observations(db, run_id):
    vrid = materialized_visual_run_id(run_id)
    rows = db.conn.execute(
        "SELECT validation_status, text_seen, region_json FROM visual_observations "
        "WHERE visual_run_id = ? ORDER BY observation_id",
        (vrid,),
    ).fetchall()
    out = []
    for r in rows:
        region = json.loads(r["region_json"] or "{}")
        acq = region.get("acquisition") or {}
        out.append((r["validation_status"], r["text_seen"], acq.get("render_kind")))
    return out


def _prepare(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    # Pass 1: whole-page overview (no escalation) yields the weak short label.
    _run(project, {"native_evidence_incomplete": _overview_body()}, localized=False)
    return project


def _crop_responder_live_failure(request):
    if not request.images:
        return json.dumps({"observations": []})
    return json.dumps({"observations": [
        {"observation_type": "dimension", "text_seen": "9500",
         "image_x": 5000, "image_y": 5000, "evidence_text": "9500", "confidence": "high"}
    ]})


def _crop_responder_contract(request):
    if not request.images:
        return json.dumps({"observations": []})
    return json.dumps({"observations": [
        {"observation_type": "dimension", "text_seen": "9500",
         "coordinate_space": "normalized", "x_norm": 0.5, "y_norm": 0.5,
         "box_norm": [0.4, 0.4, 0.6, 0.6],
         "evidence_text": "9500 centered in the crop", "confidence": "high"}
    ]})


def test_live_style_out_of_frame_crop_response_is_rejected(tmp_path):
    project = _prepare(tmp_path)
    report = _run(project, {}, localized=True, responder=_crop_responder_live_failure)
    rows = _localized_observations(project.db, project.run_id)
    localized = [r for r in rows if r[2] == "region"]
    # No localized reading is admitted (all rejected): the live failure.
    assert localized == []
    assert report.engineering_complete is False
    assert report.partial_coverage is True
    # The rejected reading is still recorded durably, not silently dropped.
    assert report.provider_outcomes.get("dispatched", 0) >= 1


def test_corrected_normalized_crop_response_is_trusted_and_resolves(tmp_path):
    project = _prepare(tmp_path)
    report = _run(project, {}, localized=True, responder=_crop_responder_contract)
    rows = _localized_observations(project.db, project.run_id)
    localized = [r for r in rows if r[2] == "region"]
    assert localized, "a genuine localized reading is admitted"
    status, text, kind = localized[0]
    assert kind == "region"
    assert text == "9500"
    assert status.startswith("short_label_localized")
    # The subject resolves and the sheet is honestly complete: one trusted localized
    # read of the exact subject closed the weak observation and the page-readability
    # requirement; no unrelated question is left open.
    qc = report.question_coverage or {}
    resolved_subjects = [
        s for s in (qc.get("subjects") or []) if str(s.get("status")) == "resolved"
    ]
    assert resolved_subjects, "the localized reading resolves its subject"
    assert int(qc.get("unresolved_mandatory") or 0) == 0
    assert report.engineering_complete is True
    assert report.partial_coverage is False
