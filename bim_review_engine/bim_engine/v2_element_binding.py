"""Deterministic visual-to-element binding verification (off by default).

The central V2 defect demonstrated by the targeted live qualification at revision
``e663f5c`` was: a dimension *value* was read correctly, but nothing connected it
to the engineering element it measures (``0/2`` element bindings). A first
correction (the E-1 bridge, ``skill_dimension.canonical_dimension_from_observation``)
admitted an ``element_identifier`` the model *declared* — but a declared element is
still only a proposal. The governing principle is:

    Reading a dimension is not the same as knowing what it measures.

This module is the missing check. It verifies a model-proposed grid-span binding
against the **located source evidence** the model reported from the *same*
acquisition: the visible grid-axis labels, each with its own source coordinate.
A binding is admitted only when

* the declared element parses as a recognised grid span (two single-token letter
  or numeral axes);
* BOTH bounding axis labels were actually located in the acquisition;
* the two labels lie on one grid band (a horizontal span's labels share a row; a
  vertical span's labels share a column); and
* the measured value's source coordinate lies **between** the two labels along the
  span direction.

If any condition fails the binding is refused, with a machine-readable reason —
never guessed. In particular a crop containing only an isolated number (no located
grid labels) can never manufacture an element binding, and a value that is not
bracketed by the claimed span's labels is never bound to it merely because the
inspection task was named after that span.

The module is **pure** (no I/O, no provider, no database) and is only reached from
the opt-in V2 localized path. It introduces no parallel engineering graph: it is a
bounded, geometric consistency check over already-located, already-materialized
observations.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Mapping, Sequence

from .constants import (
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_UNKNOWN,
    DIM_DIRECTION_VERTICAL,
)

#: Version of the binding-verification rule set. A behavioural change is a new
#: version (it is recorded in diagnostics so a decision is never mistaken for one
#: made under a different rule set).
ELEMENT_BINDING_VERSION = "1.0.0"

#: Two axis labels bounding one span must share a grid band. This is generous
#: (labels are on a common border row/column) but bounded, so two labels on
#: *different* rows can never define a horizontal span.
BAND_TOL_PT = 24.0
#: A value exactly on a label's coordinate is legitimate; a value off by more than
#: this is not bracketed.
BRACKET_TOL_PT = 1.0

#: The engine's own axis-label alphabets (identical to the native extractor's).
_AXIS_LETTERS = set("ABCDEFGH")
_AXIS_DIGITS = set("123456789")

#: Same shape as the native extractor's grid-span recogniser. The optional
#: ``GRID`` prefix is canonicalised; a bare ``A-B`` is accepted only when both
#: tokens are single axis letters or single axis digits.
_GRID_SPAN_RE = re.compile(
    r"^(?:grid[\s.:]*)?([A-Za-z0-9]{1,3})\s*[-\u2013\u2014]\s*([A-Za-z0-9]{1,3})$",
    re.I,
)


@dataclass(frozen=True)
class GridSpan:
    """A recognised grid span: its canonical label, direction and endpoints."""

    element: str
    direction: str
    endpoints: tuple[str, str]


def parse_grid_span(element_identifier: str | None) -> GridSpan | None:
    """Parse an element label into a canonical grid span (or ``None``).

    Only a single letter pair (horizontal) or a single numeral pair (vertical)
    qualifies; any other label (``beam:B12``, ``AB-CD``) yields ``None`` so the
    caller must refuse it.
    """
    text = (element_identifier or "").strip()
    if not text:
        return None
    m = _GRID_SPAN_RE.match(text)
    if m is None:
        return None
    a, b = m.group(1).upper(), m.group(2).upper()
    if a == b:
        return None
    if len(a) == 1 and len(b) == 1 and a in _AXIS_LETTERS and b in _AXIS_LETTERS:
        lo, hi = sorted((a, b))
        return GridSpan(f"GRID {lo}-{hi}", DIM_DIRECTION_HORIZONTAL, (lo, hi))
    if len(a) == 1 and len(b) == 1 and a in _AXIS_DIGITS and b in _AXIS_DIGITS:
        lo, hi = sorted((a, b))
        return GridSpan(f"GRID {lo}-{hi}", DIM_DIRECTION_VERTICAL, (lo, hi))
    return None


def direction_for_element(element_identifier: str | None) -> tuple[str, str]:
    """``(canonical_element, direction)`` — the single source of this convention."""
    text = (element_identifier or "").strip()
    span = parse_grid_span(text)
    if span is None:
        return text, DIM_DIRECTION_UNKNOWN
    return span.element, span.direction


def axis_token(text: str | None) -> str | None:
    """A single visible axis label (``A``..``H`` / ``1``..``9``) or ``None``."""
    value = (text or "").strip().upper()
    if len(value) != 1:
        return None
    if value in _AXIS_LETTERS or value in _AXIS_DIGITS:
        return value
    return None


@dataclass(frozen=True)
class ContextLabel:
    """A located grid-axis label from one acquisition (source coordinates)."""

    token: str
    pdf_x: float
    pdf_y: float
    acquisition_key: tuple | None = None

    def to_dict(self) -> dict:
        return {
            "token": self.token,
            "pdf_x": self.pdf_x,
            "pdf_y": self.pdf_y,
        }


@dataclass(frozen=True)
class BindingDecision:
    """The deterministic outcome of verifying one proposed element binding."""

    bound: bool
    element: str | None
    direction: str
    reason: str
    supporting: tuple[ContextLabel, ...] = ()
    version: str = ELEMENT_BINDING_VERSION

    def to_dict(self) -> dict:
        return {
            "bound": self.bound,
            "element": self.element,
            "direction": self.direction,
            "reason": self.reason,
            "supporting": [s.to_dict() for s in self.supporting],
            "binding_version": self.version,
        }


def _finite(value: float) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def _refuse(reason: str, *, element: str | None, direction: str) -> BindingDecision:
    return BindingDecision(
        bound=False, element=element, direction=direction, reason=reason
    )


def verify_span_binding(
    value_pdf_x: float | None,
    value_pdf_y: float | None,
    element_identifier: str | None,
    labels: Sequence[ContextLabel],
    *,
    band_tol_pt: float = BAND_TOL_PT,
    bracket_tol_pt: float = BRACKET_TOL_PT,
) -> BindingDecision:
    """Verify a proposed grid-span binding against located context labels.

    Deterministic and fail-closed. ``labels`` are the located axis-label
    observations from the *same* acquisition as the value; the caller is
    responsible for that acquisition scoping.
    """
    span = parse_grid_span(element_identifier)
    if span is None:
        return _refuse(
            f"declared element {element_identifier!r} is not a recognised grid span",
            element=None, direction=DIM_DIRECTION_UNKNOWN,
        )
    if value_pdf_x is None or value_pdf_y is None:
        return _refuse(
            "the value has no source coordinate to bind", element=span.element,
            direction=span.direction,
        )

    by_token: dict[str, list[ContextLabel]] = {}
    for label in labels:
        token = axis_token(label.token)
        if token is None:
            continue
        by_token.setdefault(token, []).append(label)

    def _nearest(token: str) -> ContextLabel | None:
        items = by_token.get(token) or []
        if not items:
            return None
        return min(
            items,
            key=lambda l: (
                abs(float(l.pdf_x) - float(value_pdf_x))
                + abs(float(l.pdf_y) - float(value_pdf_y)),
                float(l.pdf_x),
                float(l.pdf_y),
            ),
        )

    la = _nearest(span.endpoints[0])
    lb = _nearest(span.endpoints[1])
    # A non-finite coordinate can never define a span: NaN comparisons are always
    # False, which would silently skip the band/bracket checks. Treat it as absent.
    if la is not None and not (_finite(la.pdf_x) and _finite(la.pdf_y)):
        la = None
    if lb is not None and not (_finite(lb.pdf_x) and _finite(lb.pdf_y)):
        lb = None
    if la is None or lb is None:
        missing = span.endpoints[0] if la is None else span.endpoints[1]
        return _refuse(
            f"bounding grid label {missing!r} was not located in the acquisition; "
            "the binding cannot be supported by source evidence",
            element=span.element, direction=span.direction,
        )

    if span.direction == DIM_DIRECTION_HORIZONTAL:
        if abs(float(la.pdf_y) - float(lb.pdf_y)) > band_tol_pt:
            return _refuse(
                f"grid labels {span.endpoints[0]!r}/{span.endpoints[1]!r} are not on "
                "one grid row; the horizontal span is not established",
                element=span.element, direction=span.direction,
            )
        lo, hi = sorted((float(la.pdf_x), float(lb.pdf_x)))
        if not (lo - bracket_tol_pt <= float(value_pdf_x) <= hi + bracket_tol_pt):
            return _refuse(
                f"the value is not bracketed by grid labels "
                f"{span.endpoints[0]!r}/{span.endpoints[1]!r} along x",
                element=span.element, direction=span.direction,
            )
    else:
        if abs(float(la.pdf_x) - float(lb.pdf_x)) > band_tol_pt:
            return _refuse(
                f"grid labels {span.endpoints[0]!r}/{span.endpoints[1]!r} are not on "
                "one grid column; the vertical span is not established",
                element=span.element, direction=span.direction,
            )
        lo, hi = sorted((float(la.pdf_y), float(lb.pdf_y)))
        if not (lo - bracket_tol_pt <= float(value_pdf_y) <= hi + bracket_tol_pt):
            return _refuse(
                f"the value is not bracketed by grid labels "
                f"{span.endpoints[0]!r}/{span.endpoints[1]!r} along y",
                element=span.element, direction=span.direction,
            )

    supporting = tuple(sorted((la, lb), key=lambda l: (l.pdf_x, l.pdf_y, l.token)))
    return BindingDecision(
        bound=True, element=span.element, direction=span.direction,
        reason=(
            "value is bracketed by both located bounding grid labels of the "
            f"declared span {span.element}"
        ),
        supporting=supporting,
    )


def context_labels_from_observations(
    observations: Sequence[object],
    *,
    trusted_statuses: frozenset[str],
    localized_render_kind: str,
    observation_field,
    observation_float,
) -> tuple[ContextLabel, ...]:
    """Collect located axis-label observations (deterministically ordered).

    ``observation_field``/``observation_float`` are the caller's field accessors so
    this module does not import the drawing model (no cycle).
    """
    out: list[ContextLabel] = []
    for obs in observations or ():
        token = axis_token(str(observation_field(obs, "text_seen") or ""))
        if token is None:
            continue
        status = str(observation_field(obs, "validation_status") or "")
        if status not in trusted_statuses:
            continue
        acquisition = observation_field(obs, "acquisition")
        if not isinstance(acquisition, Mapping):
            continue
        if str(acquisition.get("render_kind") or "").lower() != localized_render_kind:
            continue
        pdf_x = observation_float(obs, "pdf_x")
        pdf_y = observation_float(obs, "pdf_y")
        if pdf_x is None or pdf_y is None:
            continue
        out.append(
            ContextLabel(
                token=token, pdf_x=float(pdf_x), pdf_y=float(pdf_y),
                acquisition_key=acquisition_key(acquisition),
            )
        )
    out.sort(key=lambda l: (l.token, l.pdf_x, l.pdf_y))
    return tuple(out)


def acquisition_key(acquisition: Mapping | None) -> tuple | None:
    """A stable identity for one acquisition's pixels/region.

    Two observations are from the same acquisition only when they share the
    rendered image (``image_sha256``); region/crop identity is a bounded fallback.
    A missing identity yields ``None`` (never conflated with another acquisition).
    """
    if not isinstance(acquisition, Mapping):
        return None
    sha = str(acquisition.get("image_sha256") or "")
    if sha:
        return ("sha", sha)
    region = str(acquisition.get("region_key") or "")
    if region:
        return ("region", region)
    try:
        crop = (
            round(float(acquisition.get("crop_x0")), 1),
            round(float(acquisition.get("crop_y0")), 1),
            round(float(acquisition.get("crop_x1")), 1),
            round(float(acquisition.get("crop_y1")), 1),
        )
    except (TypeError, ValueError):
        return None
    return ("crop", *crop)


__all__ = [
    "ELEMENT_BINDING_VERSION",
    "BAND_TOL_PT",
    "BRACKET_TOL_PT",
    "GridSpan",
    "parse_grid_span",
    "direction_for_element",
    "axis_token",
    "ContextLabel",
    "BindingDecision",
    "verify_span_binding",
    "context_labels_from_observations",
    "acquisition_key",
]
