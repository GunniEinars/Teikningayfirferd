"""Grounded localized escalation for an unresolved dimension — offline controls.

The second real five-drawing DEV run made five whole-page reads but **no** localized
crop reads. This file pins the escalation decision deterministically against the
production runtime, so the presence and the *absence* of a crop are both provable
offline:

* **positive control** — a genuinely located, unresolved measurement produces
  exactly one authorized, source-grounded localized crop dispatch whose
  observation is persisted with the source page/region identity preserved;
* **negative controls** — an ungroundable ambiguity does not invent a crop
  location; an unauthorized whole-page read is refused (never widened to a crop);
  overview and crop request identities are distinct; a grounded crop is bounded
  (dispatched once, then reused/attempts-exhausted, never re-billed).

Only the deterministic instrumented mock is used; no provider call is made and no
real drawing is read.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_localized_inspection import (
    DIMENSION_CONTEXT_PT,
    LOCALIZED_RENDER_KIND,
    plan_localized_region,
)

from tests._pdf_fixture import drawing_pdf, run_pdf_run

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}
PAGE_W, PAGE_H = 1191.0, 842.0
ID_A = "90071-AR-902-30000-1-00-A41"

# A located dimension reading the "model" returns (text + a coordinate in its own
# image frame; the engine maps it through the transmitted render).
DIMENSION_BODY = {
    "observations": [
        {
            "observation_type": "dimension",
            "text_seen": "7200",
            "image_x": 10,
            "image_y": 10,
            "evidence_text": "7200",
            "confidence": "high",
        }
    ]
}
_RESPONSES = {
    kind: json.dumps(DIMENSION_BODY)
    for kind in (
        "page_overview",
        "region_discovery",
        "followup_inspection",
        "dimensions_not_comparable",
        "low_trust_observation",
    )
}


def _project(tmp_path: Path, dims, *, axes: bool = False):
    """One sheet whose only dimension(s) are located but unassociated (no axes)."""
    return run_pdf_run(
        tmp_path,
        {"a.pdf": lambda p: drawing_pdf(p, number=ID_A, axes=axes, dimensions=dims)},
    )


def _mock() -> InstrumentedMockProvider:
    return InstrumentedMockProvider(responses=dict(_RESPONSES))


def _acquisitions(db) -> list[dict]:
    out = []
    for row in db.conn.execute(
        "SELECT region_json FROM visual_observations"
    ).fetchall():
        raw = row["region_json"]
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        acquisition = payload.get("acquisition") if isinstance(payload, dict) else None
        if acquisition:
            out.append(acquisition)
    return out


def _localized_acquisitions(db) -> list[dict]:
    return [
        a for a in _acquisitions(db)
        if str(a.get("render_kind") or "") == LOCALIZED_RENDER_KIND
    ]


# ---------------------------------------------------------------------------
# Positive control
# ---------------------------------------------------------------------------


def test_located_unresolved_dimension_dispatches_one_grounded_crop(tmp_path):
    db, cfg, run_id, _mapping = _project(tmp_path, ((300.0, "7200"),))

    overview = _mock()
    first = run_v2_dev_analysis(
        db, cfg, run_id, provider=overview, env=DEV, render=True, persist_findings=True,
    )
    assert first.live_requests == 0  # mock: no external request
    assert "dimensions_not_comparable" in {c.task_kind for c in overview.calls}
    assert _localized_acquisitions(db) == []  # the overview pass takes no crop

    escalation = _mock()
    second = run_v2_dev_analysis(
        db, cfg, run_id, provider=escalation, env=DEV, render=True,
        localized_escalation=True, persist_findings=True,
    )
    # Exactly one authorized, source-grounded localized crop was dispatched.
    crop_calls = [
        c for c in escalation.calls if c.image_count == 1
    ]
    assert len(escalation.calls) == 1, [c.task_kind for c in escalation.calls]
    assert crop_calls and crop_calls[0].task_kind == "dimensions_not_comparable"

    observed = _localized_acquisitions(db)
    assert len(observed) == 1, observed
    acquisition = observed[0]
    # The source page/region identity is preserved and the crop is a real crop.
    assert acquisition.get("render_kind") == LOCALIZED_RENDER_KIND
    assert acquisition.get("page_uid")
    assert acquisition.get("region_key")
    assert second.provider_outcomes.get("dispatched") == 1


def test_crop_geometry_is_inside_the_authorized_page():
    # The descriptor centre for a single located dimension is that dimension; the
    # localized plan it produces must stay inside the page frame.
    from bim_engine.v2_dev_runtime import _dimension_region_descriptor

    class _Dim:
        def __init__(self, x, y):
            self.pdf_x, self.pdf_y = x, y

    class _Drawing:
        def __init__(self, points):
            self.dimensions = [_Dim(x, y) for x, y in points]

    centre = _dimension_region_descriptor(_Drawing([(300.0, 200.0)]))
    assert centre is not None
    region = plan_localized_region(
        "page", reason="dimensions_not_comparable", centre_pt=centre,
        bounds=(0.0, 0.0, PAGE_W, PAGE_H), context_pt=DIMENSION_CONTEXT_PT,
    )
    assert region.is_whole_page is False
    x0, y0, x1, y1 = region.crop_bbox
    assert 0.0 <= x0 < x1 <= PAGE_W
    assert 0.0 <= y0 < y1 <= PAGE_H


def test_overview_and_crop_request_identities_are_distinct(tmp_path):
    """A crop is never confused with the whole-page overview it escalates from."""
    db, cfg, run_id, _mapping = _project(tmp_path, ((300.0, "7200"),))
    overview = _mock()
    run_v2_dev_analysis(
        db, cfg, run_id, provider=overview, env=DEV, render=True, persist_findings=True,
    )
    escalation = _mock()
    run_v2_dev_analysis(
        db, cfg, run_id, provider=escalation, env=DEV, render=True,
        localized_escalation=True, persist_findings=True,
    )
    assert overview.calls and escalation.calls
    assert (
        escalation.calls[0].request_fingerprint
        != overview.calls[0].request_fingerprint
    )


# ---------------------------------------------------------------------------
# Negative controls
# ---------------------------------------------------------------------------


def test_ungroundable_ambiguity_never_invents_a_crop_location(tmp_path):
    """Locations that only chain into a span wider than one bounded crop -> no crop."""
    # Four located annotations chained left-to-right, wider than 2 x DIMENSION_CONTEXT_PT,
    # are not one trustworthy crop.
    chained = ((100.0, "a"), (250.0, "b"), (400.0, "c"), (550.0, "d"))
    db, cfg, run_id, _mapping = _project(tmp_path, chained)
    run_v2_dev_analysis(
        db, cfg, run_id, provider=_mock(), env=DEV, render=True, persist_findings=True,
    )
    escalation = _mock()
    run_v2_dev_analysis(
        db, cfg, run_id, provider=escalation, env=DEV, render=True,
        localized_escalation=True, persist_findings=True,
    )
    assert _localized_acquisitions(db) == [], (
        "an ungroundable ambiguity must not produce an invented crop"
    )
    assert all(c.task_kind != "dimensions_not_comparable" for c in escalation.calls)


def test_unauthorized_whole_page_read_is_refused_not_widened_to_a_crop(tmp_path):
    """Without a grounded crop descriptor and without whole-page permission the
    necessary region is refused and left visibly unresolved (never widened)."""
    from tests._v2_pilot_fixture import project_deepseek_pilot

    project = project_deepseek_pilot(tmp_path)
    # The scanned sheet's gap has no localized descriptor (origin is not eligible),
    # so with whole-page permission withheld nothing may be rendered or dispatched.
    provider = _mock()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=DEV,
        render=True, localized_escalation=True, allow_whole_page=False,
        persist_findings=True,
    )
    assert provider.calls == [], "no unauthorized/ungrounded read may be dispatched"
    assert report.provider_outcomes.get("dispatched", 0) == 0
    assert _localized_acquisitions(project.db) == []
    # The requirement stays open and visible.
    assert report.engineering_complete is False
    assert report.partial_coverage is True


def test_grounded_crop_is_bounded_and_never_re_billed(tmp_path):
    """A committed crop is reused on a further pass; it is dispatched exactly once."""
    db, cfg, run_id, _mapping = _project(tmp_path, ((300.0, "7200"),))
    run_v2_dev_analysis(
        db, cfg, run_id, provider=_mock(), env=DEV, render=True, persist_findings=True,
    )
    first_crop = _mock()
    run_v2_dev_analysis(
        db, cfg, run_id, provider=first_crop, env=DEV, render=True,
        localized_escalation=True, persist_findings=True,
    )
    assert len(first_crop.calls) == 1

    # A further escalation pass reuses the committed crop: no new dispatch, and the
    # single crop acquisition is not duplicated.
    second_crop = _mock()
    report = run_v2_dev_analysis(
        db, cfg, run_id, provider=second_crop, env=DEV, render=True,
        localized_escalation=True, persist_findings=True,
    )
    assert second_crop.calls == []
    assert report.provider_outcomes.get("dispatched", 0) == 0
    assert len(_localized_acquisitions(db)) == 1
