"""Shared deterministic model-like responder for the visual-binding tests.

The corrected binding contract (``V2_REGION_READ_PROMPT_VERSION`` 3.2.0) asks the
model, for a dimension reading, to also report every visible grid-axis label inside
the crop as its own located ``visible_text`` observation. This module reproduces
that contract deterministically so the *real* parser/validator/materializer/adapter/
binding-verifier path is exercised without any provider call.

It never contains planted ground-truth identifiers: the caller supplies the value
and element it wants the "model" to report, exactly as a real model would.
"""

from __future__ import annotations

import json
import tempfile

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_localized_inspection import DIMENSION_CONTEXT_PT, plan_localized_region
from tests._v2_realistic_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    W,
    H,
    project_realistic_conflict,
)

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

#: The raster GRID A-B dimension value's intended source coordinate.
AB_VALUE_PT = (296.0, 200.0)
#: The raster GRID B-C control value's intended source coordinate.
BC_VALUE_PT = (536.0, 200.0)
#: Located bounding grid-axis bubbles (source coordinates).
AB_LABELS = (("A", (176.0, 99.0)), ("B", (416.0, 99.0)))
BC_LABELS = (("B", (416.0, 99.0)), ("C", (656.0, 99.0)))


def crop_bbox(cx: float, cy: float) -> tuple:
    """The crop the engine plans for a dimension value at ``(cx, cy)``."""
    return plan_localized_region(
        "page", reason="low_trust_observation", centre_pt=(cx, cy),
        bounds=(0.0, 0.0, W, H), context_pt=DIMENSION_CONTEXT_PT,
    ).crop_bbox


def norm(pdf, bbox) -> tuple[float, float]:
    """A source coordinate as a normalized ``[0, 1]`` image coordinate."""
    x0, y0, x1, y1 = bbox
    return ((pdf[0] - x0) / (x1 - x0), (pdf[1] - y0) / (y1 - y0))


def responder(
    *,
    value: str = PLANTED_CONFLICT["raster_value"],
    element: str = PLANTED_CONFLICT["element"],
    value_pt=AB_VALUE_PT,
    labels=AB_LABELS,
    report_labels: bool = True,
    wrong_label_coords=None,
    raw_pixels: bool = False,
):
    """An overview weak read followed by a localized crop read.

    ``raw_pixels`` reproduces the historical live failure shape (raw pixels far
    outside the crop) to prove the containment validator still fails closed.
    """
    bbox = crop_bbox(*value_pt)

    def _respond(request):
        if not request.images:
            return json.dumps({"observations": []})
        origin = str((request.context or {}).get("v2_origin") or "")
        if origin == "low_trust_observation":
            if raw_pixels:
                return json.dumps({"observations": [{
                    "observation_type": "dimension", "text_seen": value,
                    "image_x": 5000, "image_y": 5000, "evidence_text": value,
                    "confidence": "high",
                }]})
            obs = [{
                "observation_type": "dimension",
                "text_seen": value,
                "coordinate_space": "normalized",
                "x_norm": 0.5, "y_norm": 0.5,
                "element_identifier": element,
                "property": "span_length", "unit": "mm",
                "evidence_text": f"{value} printed on its grid dimension line",
                "confidence": "high",
            }]
            if report_labels:
                for tok, pdf in labels:
                    if wrong_label_coords and tok == wrong_label_coords[0]:
                        pdf = wrong_label_coords[1]
                    x, y = norm(pdf, bbox)
                    obs.append({
                        "observation_type": "visible_text",
                        "text_seen": tok,
                        "coordinate_space": "normalized",
                        "x_norm": x, "y_norm": y,
                        "evidence_text": f"grid axis label {tok}",
                        "confidence": "high",
                    })
            return json.dumps({"observations": obs})
        x, y = norm(value_pt, (0.0, 0.0, W, H))
        return json.dumps({"observations": [{
            "observation_type": "dimension",
            "text_seen": value,
            "coordinate_space": "normalized",
            "x_norm": x, "y_norm": y,
            "evidence_text": value,
            "confidence": "low",
        }]})

    return _respond


#: Module-level responders for the DEV-only bridge seam (`module:attr`), which
#: takes a plain callable rather than a factory. ``fixture_ab_responder`` reports
#: the planted GRID A-B raster reading; ``fixture_bc_responder`` reports the GRID
#: B-C matching control. Both are deterministic and offline.
#: The unrelated section-marker numeral the live model conflated with axis A
#: (source coordinate on the raster sheet). The A-B fixture reports the exact live
#: mis-declaration so the engine's geometry-based *reconstruction* is exercised.
MARKER_LABEL = (("1", (150.0, 240.0)),)
LIVE_MIS_DECLARATION = "GRID 1 - B"

_AB_RESPOND = responder(
    element=LIVE_MIS_DECLARATION, labels=tuple(AB_LABELS) + MARKER_LABEL,
)
_BC_RESPOND = responder(
    value=CONTROL_BAND["raster_value"],
    element=CONTROL_BAND["element"],
    value_pt=BC_VALUE_PT,
    labels=BC_LABELS,
)


def fixture_ab_responder(request) -> str:
    """DEV offline fixture: the planted GRID A-B raster reading (9700)."""
    return _AB_RESPOND(request)


def fixture_bc_responder(request) -> str:
    """DEV offline fixture: the GRID B-C matching control (equal, 5000)."""
    return _BC_RESPOND(request)


class LiveBindingProvider(InstrumentedMockProvider):
    """A *declared-live* deterministic provider that performs no network I/O.

    It exists so the integrated desktop live-admission path can be exercised
    offline: the provider boundary admits it only through a valid, content-bound
    live authorization, and it records every ``analyze`` invocation so a refused
    dispatch is provable (zero calls).
    """

    kind = PROVIDER_DEEPSEEK
    name = "v2_binding_live"
    is_live = True
    requires_authorization = True

    def __init__(self, *, responder=None):
        super().__init__(
            responses={}, model="deepseek-flash", responder=responder, authorized=True
        )
        self.analyze_calls = 0

    def analyze(self, request):
        self.analyze_calls += 1
        return super().analyze(request)


def live_ab_provider() -> "LiveBindingProvider":
    """DEV live test provider factory: planted GRID A-B raster reading (9700)."""
    return LiveBindingProvider(responder=_AB_RESPOND)


def live_bc_provider() -> "LiveBindingProvider":
    """DEV live test provider factory: GRID B-C matching control (equal, 5000)."""
    return LiveBindingProvider(responder=_BC_RESPOND)


def run_two_passes(tmp_path, **kwargs):
    """An overview pass then a localized pass; returns ``(project, reports)``."""
    project = project_realistic_conflict(tmp_path)
    reports = []
    for localized in (False, True):
        mock = InstrumentedMockProvider(responses={}, responder=responder(**kwargs))
        reports.append(
            run_v2_dev_analysis(
                project.db, project.config, project.run_id, provider=mock, env=DEV,
                render=True, localized_escalation=localized,
            )
        )
    return project, reports


__all__ = [
    "DEV",
    "AB_VALUE_PT",
    "BC_VALUE_PT",
    "AB_LABELS",
    "BC_LABELS",
    "crop_bbox",
    "norm",
    "responder",
    "fixture_ab_responder",
    "fixture_bc_responder",
    "LiveBindingProvider",
    "live_ab_provider",
    "live_bc_provider",
    "run_two_passes",
]
