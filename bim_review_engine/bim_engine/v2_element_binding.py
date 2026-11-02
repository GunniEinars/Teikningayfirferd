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

Source-grounded reconstruction (``ELEMENT_BINDING_VERSION 1.1.0``)
-----------------------------------------------------------------
The context-aware live DeepSeek requalification at revision ``0143be9`` read the
raster ``GRID A-B`` value (``9700``) correctly and located both bounding axis labels
``A`` and ``B`` — but declared the measured element as ``GRID 1 - B``: it mixed the
unrelated section-marker numeral ``1`` visible in the same crop with axis ``A``. The
mixed declaration is *not* a recognised grid span, so the adapter refused it and the
planted native-``9400``-vs-raster-``9700`` discrepancy was never compared (TP=0,
FP=0, FN=1). The reading was right; only the model's *identifier* was inconsistent.

The correction is not to substitute the expected identifier. It is to **reconstruct
the relationship from the located source geometry**: when the model's own element
field is absent or a grid-shaped-but-inconsistent span (e.g. one letter mixed with
one numeral), the engine may derive the span purely from the located grid-axis
labels of the same acquisition — the value must be bracketed by the *immediate*
same-family neighbours of one grid band, and the result must be **unambiguous**
(exactly one candidate across both axis families). A reconstructed binding is
recorded with a distinct basis (``reconstructed``), stays an AI-supported candidate
(never a verified fact), and is refused whenever the geometry is missing, ambiguous
or does not enclose the value.

A *recognised but wrong* declaration (e.g. ``GRID B-C`` for a value whose located
labels bracket ``A``/``B``) is **not** overridden by geometry: the model's own
declaration and the located labels conflict, so the binding is refused and the
question stays open. Reconstruction is a bounded, geometric consistency check over
already-located, already-materialized observations; it introduces no parallel
engineering graph, and it never reads ``target_identifier`` as the measured element.

The module is **pure** (no I/O, no provider, no database) and is only reached from
the opt-in V2 localized path.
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
#: made under a different rule set). ``1.1.0`` adds source-grounded span
#: *reconstruction* for an absent/inconsistent model declaration and a distinct
#: ``basis`` on every decision.
ELEMENT_BINDING_VERSION = "1.1.0"

#: Basis of an admitted binding: the model **declared** the span and the located
#: labels corroborated it (a declared+verified binding), or the engine
#: **reconstructed** the span purely from the located source geometry because the
#: model's own element field was absent or internally inconsistent.
BASIS_DECLARED_VERIFIED = "declared_verified"
BASIS_RECONSTRUCTED = "reconstructed"

#: Two axis labels bounding one span must share a grid band. This is generous
#: (labels are on a common border row/column) but bounded, so two labels on
#: *different* rows can never define a horizontal span.
BAND_TOL_PT = 24.0
#: A value exactly on a label's coordinate is legitimate; a value off by more than
#: this is not bracketed.
BRACKET_TOL_PT = 1.0
#: A reconstructed span is admitted only when the value lies *clear of* the label
#: band (a dimension line is printed off the grid band, exactly as the native
#: extractor requires — a value inside the band is a marker/label, not a
#: measurement) and within this perpendicular distance of it. A dimension line sits
#: *near* the grid band it measures; the bound (the localized crop context) is
#: finite, so a value on the far side of a crop can never be bound by coincidence.
MIN_SPAN_OFFSET_PT = BAND_TOL_PT
MAX_SPAN_OFFSET_PT = 150.0

#: The deterministic classification of the model's ``element_identifier`` field.
#: Only ``recognised`` declarations are verified directly; only ``absent`` /
#: ``inconsistent`` ones may be reconstructed from source geometry; a
#: ``not_a_grid_span`` label is never a grid span and is never reconstructed into
#: one (a model that says "beam B12" must not be silently re-read as a grid span).
DECL_RECOGNISED = "recognised"
DECL_INCONSISTENT = "inconsistent"
DECL_ABSENT = "absent"
DECL_NOT_GRID = "not_a_grid_span"

#: The engine's own axis-label alphabets (identical to the native extractor's).
_AXIS_LETTERS = set("ABCDEFGH")
_AXIS_DIGITS = set("123456789")

#: Canonical multi-character axis-label vocabulary (CORE-Q10).
#:
#: The reference collection prints ``A1``..``A15``: a one/two-letter family
#: followed by a one-to-three-digit ordinal. The V2 declaration parser below is
#: deliberately **not** widened to this family: a multi-character span has no
#: intrinsic direction (the same ``A8`` may label a vertical or horizontal grid
#: line depending on the sheet border), so admitting it into the model-driven
#: ``parse_grid_span``/``verify_span_binding`` contract would change V2
#: admission on an unproven basis. This parser is the shared *identity*
#: vocabulary for the read-only native grid classifier, which derives direction
#: from the native grid-line geometry instead.
AXIS_LABEL_SHAPE_LETTER_DIGITS = "letter_digits"
AXIS_LABEL_SHAPE_LETTER = "letter"
AXIS_LABEL_SHAPE_DIGIT = "digit"

#: Family used for a bare numeric axis (``1``..``9``). It can never collide with
#: a printed letter family, so a numeric grid is kept distinct from a letter
#: family within one border.
NUMERIC_AXIS_FAMILY = "#numeric"

_AXIS_ALNUM_RE = re.compile(r"^([A-Z]{1,2})([1-9][0-9]{0,2})$")


@dataclass(frozen=True)
class AxisLabel:
    """One canonical printed axis identity (value-independent).

    ``label`` is the normalized identifier (``A8``, ``A`` or ``1``), ``family``
    is the printed family (``A`` or :data:`NUMERIC_AXIS_FAMILY`), and
    ``ordinal`` is the numeric suffix when one is printed. The original printed
    text is retained verbatim in ``printed``.
    """

    label: str
    family: str
    ordinal: int | None
    printed: str
    shape: str

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "family": self.family,
            "ordinal": self.ordinal,
            "printed": self.printed,
            "shape": self.shape,
            "normalization": "uppercase; inner whitespace removed; no value",
        }


def canonical_axis_label(text: str | None) -> AxisLabel | None:
    """Parse one printed axis label without assigning a direction.

    Accepted forms are the existing single axis letters (``A``..``H``), single
    axis digits (``1``..``9``) and the multi-character family used by the
    reference drawings (one/two letters plus a one-to-three-digit ordinal,
    ``A8``/``A10``/``AB12``). Anything else (``HEB160``, ``A-8``, ``A8-A9``,
    prose) is refused. The function is pure and never reads a dimension value.

    Direction is intentionally **not** returned: a label's family does not
    prove whether it bounds a vertical or horizontal grid line; the caller must
    obtain that from the native border/line geometry.
    """
    raw = str(text or "").strip()
    if not raw:
        return None
    value = re.sub(r"\s+", "", raw).upper()
    if not value:
        return None
    match = _AXIS_ALNUM_RE.match(value)
    if match is not None:
        return AxisLabel(
            label=value,
            family=match.group(1),
            ordinal=int(match.group(2)),
            printed=raw,
            shape=AXIS_LABEL_SHAPE_LETTER_DIGITS,
        )
    if value in _AXIS_LETTERS:
        return AxisLabel(
            label=value,
            family=value,
            ordinal=None,
            printed=raw,
            shape=AXIS_LABEL_SHAPE_LETTER,
        )
    if value in _AXIS_DIGITS:
        return AxisLabel(
            label=value,
            family=NUMERIC_AXIS_FAMILY,
            ordinal=int(value),
            printed=raw,
            shape=AXIS_LABEL_SHAPE_DIGIT,
        )
    return None

#: Same shape as the native extractor's grid-span recogniser. The optional
#: ``GRID`` prefix is canonicalised; a bare ``A-B`` is accepted only when both
#: tokens are single axis letters or single axis digits.
_GRID_SPAN_RE = re.compile(
    r"^(?:grid[\s.:]*)?([A-Za-z0-9]{1,3})\s*[-\u2013\u2014]\s*([A-Za-z0-9]{1,3})$",
    re.I,
)

#: A grid-span-*shaped* label is one that matches the span recogniser above but
#: fails :func:`parse_grid_span`'s single-family rule — a mixed axis-family label
#: (``GRID 1-B``), a degenerate span (``A-A``) or a multi-character token. Such a
#: label is classified ``inconsistent`` and is eligible for source-grounded
#: reconstruction (never accepted as declared, never treated as a confirmed fact).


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


def grid_span_declaration_state(element_identifier: str | None) -> str:
    """Classify the model's declared element (deterministic, fail-closed).

    * :data:`DECL_RECOGNISED` — a single-family grid span (``GRID A-B`` / ``3-4``);
    * :data:`DECL_INCONSISTENT` — the model named **two valid axis tokens** (a
      single letter ``A``..``H`` or a single numeral ``1``..``9``) but mixed their
      families (``GRID 1-B``) or repeated one (``A-A``). Only this case is eligible
      for source-grounded reconstruction: the model asserted a grid span but could
      not name it cleanly;
    * :data:`DECL_ABSENT` — no element was declared;
    * :data:`DECL_NOT_GRID` — a label that is not a grid span at all. A beam/detail
      identifier (``B-12``, ``S-1``, ``AB-CD``) has no *axis* tokens, so it is
      ``not_a_grid_span`` and is never re-read as a grid span from geometry.

    Only ``recognised`` is verified directly. ``absent``/``inconsistent`` may be
    reconstructed from the located source geometry.
    """
    text = (element_identifier or "").strip()
    if not text:
        return DECL_ABSENT
    if parse_grid_span(text) is not None:
        return DECL_RECOGNISED
    m = _GRID_SPAN_RE.match(text)
    if m is None:
        return DECL_NOT_GRID
    # Both tokens must be genuine single-character axis tokens; anything else
    # (a two-digit number, an out-of-alphabet letter, a multi-character token) is
    # not a grid span and must never be reconstructed into one.
    if axis_token(m.group(1)) is None or axis_token(m.group(2)) is None:
        return DECL_NOT_GRID
    return DECL_INCONSISTENT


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
    #: :data:`BASIS_DECLARED_VERIFIED` when the model declared the span and the
    #: located labels corroborated it, or :data:`BASIS_RECONSTRUCTED` when the span
    #: was derived from the located source geometry alone.
    basis: str = BASIS_DECLARED_VERIFIED

    def to_dict(self) -> dict:
        return {
            "bound": self.bound,
            "element": self.element,
            "direction": self.direction,
            "reason": self.reason,
            "supporting": [s.to_dict() for s in self.supporting],
            "binding_version": self.version,
            "basis": self.basis,
        }


def _finite(value: float) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def _refuse(
    reason: str, *, element: str | None, direction: str,
    basis: str = BASIS_DECLARED_VERIFIED,
) -> BindingDecision:
    return BindingDecision(
        bound=False, element=element, direction=direction, reason=reason, basis=basis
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
        basis=BASIS_DECLARED_VERIFIED,
    )


def _valid_axis_labels(
    labels: Sequence[ContextLabel],
) -> list[ContextLabel]:
    """Finite, single-token axis labels, de-duplicated and canonically ordered."""
    out: list[ContextLabel] = []
    seen: set[tuple[str, float, float]] = set()
    for label in labels or ():
        token = axis_token(label.token)
        if token is None:
            continue
        if not (_finite(label.pdf_x) and _finite(label.pdf_y)):
            continue
        key = (token, round(float(label.pdf_x), 3), round(float(label.pdf_y), 3))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            ContextLabel(
                token=token,
                pdf_x=float(label.pdf_x),
                pdf_y=float(label.pdf_y),
                acquisition_key=label.acquisition_key,
            )
        )
    out.sort(key=lambda l: (l.token, l.pdf_x, l.pdf_y))
    return out


def _band_groups(
    labels: Sequence[ContextLabel], *, along: str, band_tol_pt: float
) -> list[list[ContextLabel]]:
    """Cluster labels into grid bands (rows along ``y``, columns along ``x``).

    Deterministic and *symmetric*: labels are ordered by band coordinate (then the
    cross coordinate, then token) and a label joins the running cluster whose
    **mean** band coordinate is within ``band_tol_pt``. Anchoring on the running
    mean (never the first label in x-order) prevents an adjacent-row label from
    splitting a genuine row and thereby exposing a wide, wrong span.
    """
    def band_coordinate(l: ContextLabel) -> float:
        return float(l.pdf_y) if along == "y" else float(l.pdf_x)

    def cross_coordinate(l: ContextLabel) -> float:
        return float(l.pdf_x) if along == "y" else float(l.pdf_y)

    ordered = sorted(
        labels, key=lambda l: (band_coordinate(l), cross_coordinate(l), l.token)
    )
    groups: list[list[ContextLabel]] = []
    means: list[float] = []
    for label in ordered:
        placed = False
        for index, mean in enumerate(means):
            if abs(mean - band_coordinate(label)) <= band_tol_pt:
                groups[index].append(label)
                means[index] = (
                    sum(band_coordinate(l) for l in groups[index]) / len(groups[index])
                )
                placed = True
                break
        if not placed:
            groups.append([label])
            means.append(band_coordinate(label))
    return groups


def _immediate_bracket(
    value: float, group: Sequence[ContextLabel], *, along: str, bracket_tol_pt: float
) -> tuple[ContextLabel, ContextLabel] | None:
    """The immediate same-band neighbours of ``value`` along the span axis.

    The left/below neighbour is the greatest label coordinate not past
    ``value + tol``; the right/above neighbour is the smallest coordinate not before
    ``value - tol``. Using the *immediate* neighbours (not any enclosing pair) is
    what stops a wide span (``A-C``) from being reconstructed when a nearer label
    (``B``) lies between the value and an endpoint.
    """
    def coordinate(l: ContextLabel) -> float:
        return float(l.pdf_y) if along == "y" else float(l.pdf_x)

    lo: ContextLabel | None = None
    hi: ContextLabel | None = None
    for label in group:
        c = coordinate(label)
        if c <= value + bracket_tol_pt:
            if lo is None or c > coordinate(lo):
                lo = label
        if c >= value - bracket_tol_pt:
            if hi is None or c < coordinate(hi):
                hi = label
    if lo is None or hi is None or lo is hi:
        return None
    if coordinate(lo) >= coordinate(hi):
        return None
    if lo.token == hi.token:
        return None
    return (lo, hi)


def _candidate_decision(
    span: GridSpan, supporting: tuple[ContextLabel, ...]
) -> BindingDecision:
    tokens = sorted(l.token for l in supporting)
    return BindingDecision(
        bound=True,
        element=span.element,
        direction=span.direction,
        reason=(
            f"reconstructed {span.element} from the located grid-axis labels: the "
            f"value is bracketed by the immediate labels {tokens[0]}/{tokens[1]}"
        ),
        supporting=supporting,
        basis=BASIS_RECONSTRUCTED,
    )


def reconstruct_span_binding(
    value_pdf_x: float | None,
    value_pdf_y: float | None,
    labels: Sequence[ContextLabel],
    *,
    band_tol_pt: float = BAND_TOL_PT,
    bracket_tol_pt: float = BRACKET_TOL_PT,
    min_offset_pt: float = MIN_SPAN_OFFSET_PT,
    max_offset_pt: float = MAX_SPAN_OFFSET_PT,
) -> BindingDecision:
    """Reconstruct the measured span from located source geometry alone.

    Used only when the model's own element field is absent or a grid-shaped but
    inconsistent declaration (see :func:`grid_span_declaration_state`). The span is
    derived from the located grid-axis labels of the *same* acquisition and is
    admitted only when it is **unambiguous**:

    * letters (vertical axes) form one family (horizontal spans) and numerals
      (horizontal axes) form the other (vertical spans);
    * the labels of a candidate span must share one grid band and bracket the value
      along the span direction; the value must lie **clear of** the band
      (``min_offset_pt``) yet within ``max_offset_pt`` of it — a printed dimension
      line is offset from, not inside, the grid band;
    * the two labels must be the *immediate* same-family neighbours of the value
      (no nearer same-family label may sit between the value and an endpoint);
    * exactly **one** span may exist across both families; two or more distinct
      spans (e.g. a letter pair and a numeral pair both enclosing the value) is
      ambiguous and refused. Repeated bubble rows for the *same* span are not
      ambiguous: the band nearest the value supplies the supporting labels.

    Fail-closed: no located labels, a single label, a value inside or beyond the
    band window, or any ambiguity yields ``bound=False`` with a machine-readable
    reason (and ``basis=reconstructed``, so a declined reconstruction is never
    reported as a declined declared binding). A reconstructed binding is never a
    verified fact — it stays a model-localized AI-supported candidate at the caller.
    """
    if not (_finite(value_pdf_x) and _finite(value_pdf_y)):
        return _refuse(
            "the value has no finite source coordinate to reconstruct a span from",
            element=None, direction=DIM_DIRECTION_UNKNOWN, basis=BASIS_RECONSTRUCTED,
        )
    vx = float(value_pdf_x)
    vy = float(value_pdf_y)
    valid = _valid_axis_labels(labels)
    letters = [l for l in valid if l.token in _AXIS_LETTERS]
    digits = [l for l in valid if l.token in _AXIS_DIGITS]

    candidates: dict[tuple[str, str], tuple[float, BindingDecision]] = {}

    def _add(decision: BindingDecision, offset: float) -> None:
        """Keep the candidate span nearest the value (repeated rows are not ambiguous)."""
        key = (str(decision.element), str(decision.direction))
        existing = candidates.get(key)
        if existing is None or offset < existing[0]:
            candidates[key] = (offset, decision)

    def _clear_of_band(offset: float) -> bool:
        return min_offset_pt < offset <= max_offset_pt

    # Horizontal spans: two letter labels on one row, bracketing x.
    for group in _band_groups(letters, along="y", band_tol_pt=band_tol_pt):
        row_y = sum(float(l.pdf_y) for l in group) / len(group)
        if not _clear_of_band(abs(vy - row_y)):
            continue
        bracket = _immediate_bracket(vx, group, along="x", bracket_tol_pt=bracket_tol_pt)
        if bracket is None:
            continue
        span = parse_grid_span(f"{bracket[0].token}-{bracket[1].token}")
        if span is None or span.direction != DIM_DIRECTION_HORIZONTAL:
            continue
        supporting = tuple(sorted(bracket, key=lambda l: (l.pdf_x, l.pdf_y, l.token)))
        _add(_candidate_decision(span, supporting), abs(vy - row_y))

    # Vertical spans: two numeral labels on one column, bracketing y.
    for group in _band_groups(digits, along="x", band_tol_pt=band_tol_pt):
        col_x = sum(float(l.pdf_x) for l in group) / len(group)
        if not _clear_of_band(abs(vx - col_x)):
            continue
        bracket = _immediate_bracket(vy, group, along="y", bracket_tol_pt=bracket_tol_pt)
        if bracket is None:
            continue
        span = parse_grid_span(f"{bracket[0].token}-{bracket[1].token}")
        if span is None or span.direction != DIM_DIRECTION_VERTICAL:
            continue
        supporting = tuple(sorted(bracket, key=lambda l: (l.pdf_y, l.pdf_x, l.token)))
        _add(_candidate_decision(span, supporting), abs(vx - col_x))

    if not candidates:
        return _refuse(
            "no unambiguous enclosing grid span could be reconstructed from the "
            "located grid-axis labels",
            element=None, direction=DIM_DIRECTION_UNKNOWN, basis=BASIS_RECONSTRUCTED,
        )
    if len(candidates) > 1:
        names = ", ".join(sorted(key[0] for key in candidates))
        return _refuse(
            f"{len(candidates)} distinct enclosing grid spans ({names}) remain "
            "plausible; the measured relationship is unresolved",
            element=None, direction=DIM_DIRECTION_UNKNOWN, basis=BASIS_RECONSTRUCTED,
        )
    return next(iter(candidates.values()))[1]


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
    "BASIS_DECLARED_VERIFIED",
    "BASIS_RECONSTRUCTED",
    "BAND_TOL_PT",
    "BRACKET_TOL_PT",
    "MIN_SPAN_OFFSET_PT",
    "MAX_SPAN_OFFSET_PT",
    "DECL_RECOGNISED",
    "DECL_INCONSISTENT",
    "DECL_ABSENT",
    "DECL_NOT_GRID",
    "GridSpan",
    "AxisLabel",
    "canonical_axis_label",
    "AXIS_LABEL_SHAPE_LETTER_DIGITS",
    "AXIS_LABEL_SHAPE_LETTER",
    "AXIS_LABEL_SHAPE_DIGIT",
    "NUMERIC_AXIS_FAMILY",
    "parse_grid_span",
    "direction_for_element",
    "grid_span_declaration_state",
    "axis_token",
    "ContextLabel",
    "BindingDecision",
    "verify_span_binding",
    "reconstruct_span_binding",
    "context_labels_from_observations",
    "acquisition_key",
]
