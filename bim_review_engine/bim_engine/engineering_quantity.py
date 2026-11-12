"""Unified engineering quantity model: metric-first linear measurement parsing.

This module is the single, shared parser for *printed measurement text* in the
engineering review pipeline. It exists because the original pipeline admitted
only bare 2-5 digit integers and treated every admitted value as a millimetre
length:

* a genuine imperial dimension (``9' - 0"``, ``3 1/2"``, ``20' - 2 3/8"``) never
  matched ``^\\d{2,5}$`` and was dropped before any geometry was examined;
* a metric value carrying its own unit (``2400 mm``, ``240 cm``, ``2,40 m``) was
  dropped for the same reason;
* quantity semantics (datum, diameter, nominal pipe designation, slope, ratio,
  area, component designation) were not modelled, so any number could in
  principle become a "length".

The design goals are deliberately conservative:

1. **Metric-first.** Millimetres, centimetres and metres are the primary
   conventions, including the Icelandic decimal comma (``2,40``).
2. **International.** Imperial architectural feet-and-inches notation is
   parsed exactly (1 in = 25.4 mm, 1 ft = 304.8 mm) using rational arithmetic.
3. **One canonical representation.** Every accepted linear quantity is
   normalised to an exact millimetre value (``exact_mm`` as a ``Fraction`` and
   ``normalized_mm`` as a float for persistence), while the original printed
   text, original unit, parsed number, unit authority and precision are all
   preserved.
4. **No quantity laundering.** A nominal designation (``DN100``), diameter
   (``Ø110``), slope (``8"/12"``), scale ratio (``1:50``), angle, area or a
   cross-section designation (``2x6``) is *not* a linear length and is
   refused with an explicit reason. Two values that normalise to the same
   millimetre count are never silently treated as the same engineering
   property.

A ``None`` return from :func:`parse_linear_quantity` means "this is not a
usable linear measurement"; a :class:`RefusedQuantity` can be obtained with
:func:`classify_quantity` when the caller needs the exact refusal reason.
"""

from __future__ import annotations

import re as _re
from dataclasses import dataclass
from fractions import Fraction

__all__ = [
    "ENGINEERING_QUANTITY_VERSION",
    "KIND_LINEAR_LENGTH",
    "KIND_ELEVATION",
    "KIND_DIAMETER",
    "KIND_NOMINAL_DESIGNATION",
    "KIND_SLOPE",
    "KIND_ANGLE",
    "KIND_SCALE_OR_RATIO",
    "KIND_AREA",
    "KIND_VOLUME",
    "KIND_COMPONENT_DESIGNATION",
    "KIND_DRAWING_IDENTIFIER",
    "KIND_UNKNOWN",
    "UNIT_MM",
    "UNIT_CM",
    "UNIT_M",
    "UNIT_IN",
    "UNIT_FT",
    "AUTHORITY_BARE_NUMBER",
    "AUTHORITY_EXPLICIT_METRIC_UNIT",
    "AUTHORITY_EXPLICIT_IMPERIAL",
    "LinearQuantity",
    "RefusedQuantity",
    "parse_linear_quantity",
    "classify_quantity",
    "normalize_to_mm",
]

#: Bump when classification or parsing materially changes. Persisted derived
#: values must be recomputed when this changes.
ENGINEERING_QUANTITY_VERSION = "1.0.0"

#: Exact international conversions.
_INCH_MM = Fraction(254, 10)   # 25.4 mm
_FOOT_MM = Fraction(3048, 10)  # 304.8 mm
_CM_MM = Fraction(10, 1)
_M_MM = Fraction(1000, 1)

KIND_LINEAR_LENGTH = "linear_length"
KIND_ELEVATION = "elevation_datum"
KIND_DIAMETER = "diameter"
KIND_NOMINAL_DESIGNATION = "nominal_designation"
KIND_SLOPE = "slope"
KIND_ANGLE = "angle"
KIND_SCALE_OR_RATIO = "scale_or_ratio"
KIND_AREA = "area"
KIND_VOLUME = "volume"
KIND_COMPONENT_DESIGNATION = "component_designation"
KIND_DRAWING_IDENTIFIER = "drawing_identifier"
KIND_UNKNOWN = "unknown"

UNIT_MM = "mm"
UNIT_CM = "cm"
UNIT_M = "m"
UNIT_IN = "in"
UNIT_FT = "ft"

#: How the unit was established. ``BARE_NUMBER`` means the printed text carried
#: no unit of its own; the caller decides whether a drawing convention may infer
#: one. The other two are explicit source evidence and must never be downgraded
#: to an inference.
AUTHORITY_BARE_NUMBER = "bare_number"
AUTHORITY_EXPLICIT_METRIC_UNIT = "explicit_metric_unit"
AUTHORITY_EXPLICIT_IMPERIAL = "explicit_imperial_notation"

#: Refusal reasons surfaced to the reviewer and the admission audit.
REASON_NON_LENGTH = "quantity_is_not_a_linear_length"
REASON_NEGATIVE = "negative_value_is_not_a_physical_length"
REASON_UNPARSABLE = "printed_text_is_not_a_recognised_linear_quantity"
REASON_AMBIGUOUS_UNIT = "decimal_value_without_unit_is_ambiguous"


@dataclass(frozen=True)
class LinearQuantity:
    """A printed text that is a definite linear length."""

    raw_text: str
    unit: str | None
    unit_authority: str
    #: The parsed numeric value in its own printed unit (``None`` for a bare
    #: number where no unit is asserted).
    printed_number: Fraction
    #: Exact millimetre value.
    exact_mm: Fraction
    #: Millimetre value as a float for persistence. Always derived from exact_mm.
    normalized_mm: float
    #: Number of decimal places printed on the value, for round-trip evidence.
    precision: int

    @property
    def is_imperial(self) -> bool:
        return self.unit in (UNIT_IN, UNIT_FT)

    @property
    def is_bare(self) -> bool:
        return self.unit_authority == AUTHORITY_BARE_NUMBER

    @property
    def unit_status(self) -> str:
        """A unit-status token consistent with the pipeline's vocabulary."""
        if self.unit_authority == AUTHORITY_EXPLICIT_IMPERIAL:
            return "explicit_imperial_value_notation"
        if self.unit_authority == AUTHORITY_EXPLICIT_METRIC_UNIT:
            return "explicit_metric_value_unit"
        return "bare_number_no_unit"

    def to_evidence(self) -> dict[str, object]:
        return {
            "engineering_quantity_version": ENGINEERING_QUANTITY_VERSION,
            "raw_text": self.raw_text,
            "quantity_kind": KIND_LINEAR_LENGTH,
            "original_unit": self.unit,
            "unit_authority": self.unit_authority,
            "printed_number": _fraction_str(self.printed_number),
            "exact_mm": _fraction_str(self.exact_mm),
            "normalized_mm": self.normalized_mm,
            "precision": self.precision,
            "conversion_applied": not self.is_bare,
        }


@dataclass(frozen=True)
class RefusedQuantity:
    """A printed text that was examined and deliberately refused."""

    raw_text: str
    quantity_kind: str
    reason: str

    def to_evidence(self) -> dict[str, object]:
        return {
            "engineering_quantity_version": ENGINEERING_QUANTITY_VERSION,
            "raw_text": self.raw_text,
            "quantity_kind": self.quantity_kind,
            "refused": True,
            "reason": self.reason,
        }


def _fraction_str(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def _normalize_quotes(text: str) -> str:
    # Typographic prime/double-prime and curly apostrophes used by real
    # producers are equivalent to the ASCII foot/inch marks.
    return (
        text.replace("\u2019", "'")
        .replace("\u2032", "'")
        .replace("\u201d", '"')
        .replace("\u2033", '"')
    )


def _parse_mixed_fraction(whole: str | None, num: str | None, den: str | None) -> Fraction | None:
    base = Fraction(int(whole)) if whole else Fraction(0)
    if num is None:
        return base
    if den is None or int(den) == 0:
        return None
    return base + Fraction(int(num), int(den))


# ---------------------------------------------------------------------------
# Classification helpers for non-length quantities.
# ---------------------------------------------------------------------------

_FEET_INCHES_RE = _re.compile(
    r"""^\s*
    (?P<feet>\d{1,3})\s*'\s*
    (?:-\s*)?
    (?P<inch_whole>\d{1,2})?
    (?:\s+(?P<num>\d{1,2})\s*/\s*(?P<den>\d{1,2}))?
    \s*"?\s*$
    """,
    _re.VERBOSE,
)

_INCHES_ONLY_RE = _re.compile(
    r"""^\s*
    (?:(?P<whole>\d{1,3})\s+)?
    (?:
        (?P<num>\d{1,2})\s*/\s*(?P<den>\d{1,2})
        |
        (?P<dec>\d{1,3}(?:[.,]\d+)?)
    )
    \s*"\s*$
    """,
    _re.VERBOSE,
)

#: Metric value with an explicit unit suffix. The number may use a decimal
#: comma or point. Space-grouped thousands are accepted only with ``mm``.
_METRIC_RE = _re.compile(
    r"""^\s*
    (?P<value>
        \d{1,3}(?:[ ]\d{3})+(?:[.,]\d+)?   # 2 400 / 12 500,5
        |
        \d+(?:[.,]\d+)?                     # 2400 / 2,40
    )
    \s*(?P<unit>mm|cm|m)
    \s*$
    """,
    _re.VERBOSE | _re.IGNORECASE,
)

_BARE_INT_RE = _re.compile(r"^\d{2,5}$")

_SLOPE_RE = _re.compile(r'^\s*\d+\s*(?:"|\u2033)\s*/\s*\d+\s*(?:"|\u2033)\s*$')
_DIAMETER_RE = _re.compile(r"^\s*[\u00d8\u2300\u2205\u03c6\u03a6]\s*\d+(?:[.,]\d+)?(?:\s*mm)?\s*$")
_NOMINAL_RE = _re.compile(r"^\s*dn\s*\d+\s*$", _re.IGNORECASE)
_ANGLE_RE = _re.compile(r"^\s*[-+]?\d+(?:[.,]\d+)?\s*\u00b0")
_AREA_RE = _re.compile(r"(?i)^\s*[-+]?\d+(?:[.,]\d+)?\s*(?:m2|m\u00b2|m\^2|sq\s*m|sqm|sq\s*ft)\s*$")
_VOLUME_RE = _re.compile(r"(?i)^\s*[-+]?\d+(?:[.,]\d+)?\s*(?:m3|m\u00b3|m\^3|cu\s*m)\s*$")
_DESIGNATION_RE = _re.compile(r"^\s*\d+\s*[x\u00d7]\s*\d+(?:\.\d+)?\s*$")
_SCALE_RE = _re.compile(r"^\s*1\s*:\s*\d+(?:[.,]\d+)?\s*$")
_ELEVATION_RE = _re.compile(r"^\s*[+\-\u2212]\s*\d")
_DRAWING_ID_RE = _re.compile(
    r"^(?:[A-Z]{1,3}[- ]?\d{1,4}(?:[.\-]\d{1,4})*|[A-Z]{2,4}[.\-]\d{2,4})$",
    _re.IGNORECASE,
)


def _metric_mm(value_text: str, unit: str) -> tuple[Fraction, int]:
    normalized = value_text.replace(" ", "").replace(",", ".")
    precision = 0
    if "." in normalized:
        precision = len(normalized.split(".", 1)[1])
    number = Fraction(normalized)
    unit = unit.lower()
    if unit == UNIT_MM:
        return number, precision
    if unit == UNIT_CM:
        return number * _CM_MM, precision
    return number * _M_MM, precision


def classify_quantity(text: str | None) -> RefusedQuantity | None:
    """If ``text`` is not a usable linear length, return the refusal reason.

    Returns ``None`` when the text is a linear length (parse it with
    :func:`parse_linear_quantity`) or is simply not measurement-like at all.
    """
    value = _normalize_quotes((text or "").strip())
    if not value:
        return None
    if _SLOPE_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_SLOPE, REASON_NON_LENGTH)
    if _DIAMETER_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_DIAMETER, REASON_NON_LENGTH)
    if _NOMINAL_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_NOMINAL_DESIGNATION, REASON_NON_LENGTH)
    if _ANGLE_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_ANGLE, REASON_NON_LENGTH)
    if _AREA_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_AREA, REASON_NON_LENGTH)
    if _VOLUME_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_VOLUME, REASON_NON_LENGTH)
    if _DESIGNATION_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_COMPONENT_DESIGNATION, REASON_NON_LENGTH)
    if _SCALE_RE.fullmatch(value) or (
        "=" in value and "1" in value and ('"' in value or "'" in value or ":" in value)
    ):
        return RefusedQuantity(text or "", KIND_SCALE_OR_RATIO, REASON_NON_LENGTH)
    if _ELEVATION_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_ELEVATION, REASON_NON_LENGTH)
    if _DRAWING_ID_RE.fullmatch(value):
        return RefusedQuantity(text or "", KIND_DRAWING_IDENTIFIER, REASON_NON_LENGTH)
    return None


def normalize_to_mm(quantity: LinearQuantity | None) -> float | None:
    """Return the canonical millimetre value for a parsed quantity, else None."""
    return None if quantity is None else quantity.normalized_mm


def _feet_inches(text: str) -> LinearQuantity | None:
    match = _FEET_INCHES_RE.fullmatch(text)
    if not match:
        return None
    feet = int(match.group("feet"))
    inch_whole = match.group("inch_whole")
    inches = Fraction(int(inch_whole)) if inch_whole else Fraction(0)
    fraction = _parse_mixed_fraction(None, match.group("num"), match.group("den"))
    if fraction is None:
        return None
    inches += fraction
    if feet == 0 and inches == 0:
        return None
    exact_mm = feet * _FOOT_MM + inches * _INCH_MM
    printed_number = feet * 12 + inches
    return LinearQuantity(
        raw_text=text,
        unit=UNIT_FT,
        unit_authority=AUTHORITY_EXPLICIT_IMPERIAL,
        printed_number=printed_number,
        exact_mm=exact_mm,
        normalized_mm=float(exact_mm),
        precision=0,
    )


def _inches_only(text: str) -> LinearQuantity | None:
    match = _INCHES_ONLY_RE.fullmatch(text)
    if not match:
        return None
    if match.group("num") is not None:
        inches = _parse_mixed_fraction(match.group("whole"), match.group("num"), match.group("den"))
    else:
        dec = (match.group("dec") or "").replace(",", ".")
        inches = Fraction(dec)
    if inches is None or inches <= 0:
        return None
    exact_mm = inches * _INCH_MM
    precision = 0
    if "." in (match.group("dec") or ""):
        precision = len((match.group("dec") or "").split(".", 1)[1])
    return LinearQuantity(
        raw_text=text,
        unit=UNIT_IN,
        unit_authority=AUTHORITY_EXPLICIT_IMPERIAL,
        printed_number=inches,
        exact_mm=exact_mm,
        normalized_mm=float(exact_mm),
        precision=precision,
    )


def _metric(text: str) -> LinearQuantity | None:
    match = _METRIC_RE.fullmatch(text)
    if not match:
        return None
    value_text = match.group("value")
    unit = match.group("unit").lower()
    number, precision = _metric_mm(value_text, unit)
    if number <= 0:
        return None
    exact_mm = number
    return LinearQuantity(
        raw_text=text,
        unit=unit,
        unit_authority=AUTHORITY_EXPLICIT_METRIC_UNIT,
        printed_number=number,
        exact_mm=exact_mm,
        normalized_mm=float(exact_mm),
        precision=precision,
    )


def parse_linear_quantity(text: str | None) -> LinearQuantity | None:
    """Parse printed text as a linear length, or return ``None``.

    Order matters: explicit imperial feet-and-inches and explicit metric units
    are checked before the bare-integer form. Non-length quantities are refused
    by :func:`classify_quantity` and never reach the bare-number path.
    """
    if text is None:
        return None
    raw = _normalize_quotes(str(text).strip())
    if not raw:
        return None
    # Leading sign is never a physical length here (it is an elevation datum or
    # a temperature/datum value), so refuse before parsing.
    if raw[0] in "+-\u2212":
        return None
    if classify_quantity(raw) is not None:
        return None
    if _FEET_INCHES_RE.fullmatch(raw):
        return _feet_inches(raw)
    if _INCHES_ONLY_RE.fullmatch(raw):
        return _inches_only(raw)
    if _METRIC_RE.fullmatch(raw):
        return _metric(raw)
    if _BARE_INT_RE.fullmatch(raw):
        value = int(raw)
        exact = Fraction(value)
        return LinearQuantity(
            raw_text=raw,
            unit=None,
            unit_authority=AUTHORITY_BARE_NUMBER,
            printed_number=exact,
            exact_mm=exact,
            normalized_mm=float(exact),
            precision=0,
        )
    return None
