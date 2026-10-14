"""Phase 8 skill: **Dimension Consistency**.

Purpose
-------
Extract individual dimensions (never a combined dimension string), normalise
equivalent measurements, match genuinely comparable dimensions across related
drawings (plan / section / elevation / detail) and surface real numerical
discrepancies as investigation *candidates*.

Engineering correctness rules enforced here (the application — not the model —
owns them):

* a dimension is only compared when it identifies the **same element**, the same
  **property** and the same **measurement direction**; two different grid spans
  or two unrelated elements are never compared (no false positives);
* unitless dimensions are only interpreted as millimetres when the drawing set
  states that default (``Allar víddir í mm ...``); ``7.2 m`` and ``7200 mm``
  normalise to the same value and are *not* a discrepancy;
* a genuine numerical difference is reported as a candidate (``inquiry``),
  never as a confirmed engineering defect and never above the candidate tier;
* ambiguous/unaligned dimensions are preserved as observations, not dropped.

The deterministic extractor reads only the drawing's **own native text and axis
geometry** — the authoritative source — so a model can never fabricate a
dimension match. A model extraction contract is provided for drawings where the
native text is insufficient; its output is validated by the same deterministic
rules and may only *add* observations, never override native evidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    CMP_ROLE_SOURCE,
    CMP_ROLE_TARGET,
    COMPARISON_TYPE_NUMERIC,
    CONF_POSSIBLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_AXIS_SPAN,
    DIM_BASIS_NATIVE_MEASUREMENT,
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_UNKNOWN,
    DIM_DIRECTION_VERTICAL,
    OBS_DIMENSION,
    OBS_EVIDENCE_VERIFIED,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VALID_APPROXIMATE,
    VALID_OK,
    VALID_QUARANTINED,
    VCAT_DIMENSION_CONFLICT,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
)
from .index_store import stable_hash
from .profiles import norm_identifier
from .skills import SkillContext
from .visual_comparison import (
    ComparisonResult,
    Quantity,
    StructuredObservation,
    compare_observations,
    parse_quantity,
    to_base_value,
)

__all__ = [
    "DimensionObservation",
    "DimensionConflict",
    "DimensionAnalysis",
    "DimensionConsistencySkill",
    "extract_native_dimensions",
    "normalize_dimension_quantity",
    "detect_default_unit",
    "compare_dimension_pairs",
    "dimension_subject",
    "classify_dimension_text",
    "DIMENSION_SCHEMA_DOC",
    "dimension_extraction_user_prompt",
    "validate_dimension_observations",
    "build_dimension_candidate",
]

_AXIS_LETTERS = set("ABCDEFGH")
_AXIS_DIGITS = set("123456789")
# Fold Icelandic/other accented letters to ASCII before matching a declaration,
# so the check is about wording, not glyph encoding.
_ASCII_FOLD = str.maketrans({
    "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ý": "y", "ð": "d",
    "þ": "th", "æ": "ae", "ö": "o", "å": "a", "ä": "a", "ø": "o", "ã": "a",
    "â": "a", "à": "a", "ü": "u", "û": "u", "ì": "i", "î": "i", "è": "e",
    "ê": "e", "ï": "i", "ñ": "n", "ç": "c",
})
# A *dimension-unit declaration* ("Allar víddir í mm ..."), not merely the
# substring "mm" anywhere on the sheet: a plumbing note ("Allar lagnir eru 110
# mm að þekju.") must never be read as a dimension-unit declaration.
_DEFAULT_MM_RE = re.compile(
    r"(allar\s+)?(viddir|malsetningar|dimensions?)\b[^.]{0,25}\bmm\b", re.I
)


def _fold_ascii(text: str | None) -> str:
    return (text or "").translate(_ASCII_FOLD).lower()


_EXPLICIT_UNIT_RE = re.compile(r"(mm|cm|km|ft|in|m)\s*$", re.I)


def _explicit_length_unit(text: str | None) -> bool:
    return bool(_EXPLICIT_UNIT_RE.search((text or "").strip()))


# A single clean measurement: an optional sign, digits, an optional decimal
# separator, and an optional length unit.
_SINGLE_MEASUREMENT_RE = re.compile(
    r"^([+-]?\d+(?:[.,]\d+)?)\s*(mm|cm|m|km|ft|in)?$", re.I
)
_SLASH_LIST_RE = re.compile(r"\d\s*/\s*\d")


@dataclass(frozen=True)
class DimensionText:
    """The classification of one printed measurement-like string.

    ``kind`` is one of ``"single"`` (one comparable measurement), ``"combined"``
    (two or more values joined by a separator), or ``"invalid"`` (not a single
    measurement at all). ``ambiguous`` marks a value whose separator could be
    read as either a decimal or a group separator ("7200,54").
    """

    kind: str
    quantity: Quantity | None = None
    reason: str | None = None
    ambiguous: bool = False


def classify_dimension_text(text: str | None) -> DimensionText:
    """Classify a printed measurement string deterministically.

    This is the single shared rule set used by BOTH the native extractor and the
    model-output validator, so a combined annotation ("7200,5400 mm",
    "7200 / 5400") is never silently read as one number, while a genuine decimal
    ("7,2 m", "7.2 m") is. A combined or ambiguous string is quarantined for
    investigation rather than normalised or discarded.
    """
    t = (text or "").strip()
    if not t:
        return DimensionText("invalid", None, "empty")
    m = _SINGLE_MEASUREMENT_RE.match(t)
    # "7200 / 5400", "7200/5400": a list of values, never one measurement.
    if _SLASH_LIST_RE.search(t):
        return DimensionText("combined", None, "values separated by '/'")
    if m is None:
        # Multiple numeric groups joined by separators/spaces is a combination.
        if len(re.findall(r"\d+(?:[.,]\d+)?", t)) >= 2:
            return DimensionText("combined", None, "multiple values in one token")
        return DimensionText("invalid", None, "not a single measurement")
    number, unit = m.group(1), (m.group(2) or "").lower()
    if "," in number:
        left, right = number.split(",", 1)
        digits_left = len(re.sub(r"[^0-9]", "", left))
        if len(right) >= 3:
            return DimensionText("combined", None, "comma separates grouped values")
        if len(right) == 2 and digits_left >= 4:
            return DimensionText(
                "single", None, "comma may be a decimal or a separator", ambiguous=True
            )
    q = parse_quantity(t)
    if q is None:
        return DimensionText("invalid", None, "not parseable")
    return DimensionText("single", q)


@dataclass(frozen=True)
class DimensionObservation:
    """One individual, normalised dimension reading.

    ``value`` is the measurement expressed in the canonical comparison unit
    (millimetres for a length family) and ``unit`` is that canonical unit. The
    original printed text is kept in ``raw_value`` for provenance.
    """

    page_uid: str
    source_identifier: str | None
    raw_value: str
    value: float
    unit: str
    family: str
    direction: str
    element_identifier: str | None
    property_name: str
    pdf_x: float
    pdf_y: float
    evidence_text: str
    basis: str = DIM_BASIS_NATIVE_AXIS_SPAN
    validation_status: str = VALID_OK
    unit_basis: str | None = None

    def comparable(self) -> bool:
        # A quarantined reading (combined/ambiguous/unsupported) is preserved for
        # human investigation but never participates in a comparison.
        return (
            self.validation_status not in (VALID_QUARANTINED,)
            and bool(self.element_identifier)
            and self.family in ("length", "unitless")
        )


@dataclass(frozen=True)
class DimensionConflict:
    """A genuine numerical disagreement between two comparable dimensions."""

    element_identifier: str | None
    property_name: str
    direction: str
    source: DimensionObservation
    target: DimensionObservation
    delta: float
    comparison: ComparisonResult

    def to_dict(self) -> dict:
        return {
            "element_identifier": self.element_identifier,
            "property_name": self.property_name,
            "direction": self.direction,
            "source": _obs_dict(self.source),
            "target": _obs_dict(self.target),
            "delta": round(self.delta, 6),
            "comparison": self.comparison.to_dict(),
        }


@dataclass
class DimensionAnalysis:
    """The deterministic result of a dimension-consistency pass."""

    observations: list[DimensionObservation] = field(default_factory=list)
    conflicts: list[DimensionConflict] = field(default_factory=list)
    equal_pairs: list[tuple[DimensionObservation, DimensionObservation]] = field(default_factory=list)
    incomparable: list[DimensionObservation] = field(default_factory=list)

    @property
    def comparable_observations(self) -> list[DimensionObservation]:
        return [o for o in self.observations if o.comparable()]


def _obs_dict(o: DimensionObservation) -> dict:
    return {
        "page_uid": o.page_uid,
        "source_identifier": o.source_identifier,
        "value": o.value,
        "unit": o.unit,
        "family": o.family,
        "direction": o.direction,
        "element_identifier": o.element_identifier,
        "property_name": o.property_name,
        "raw_value": o.raw_value,
        "unit_basis": o.unit_basis,
        "validation_status": o.validation_status,
        "pdf_x": o.pdf_x,
        "pdf_y": o.pdf_y,
        "basis": o.basis,
    }


# ---------------------------------------------------------------------------
# Deterministic native extraction
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Axis:
    label: str
    x: float            # centre x (PDF points)
    y: float            # centre y (PDF points)
    kind: str           # "vertical" (letter, spans x) | "horizontal" (digit, spans y)


def _page_size(db, page_uid: str) -> tuple[float, float]:
    row = db.conn.execute(
        "SELECT width_pt, height_pt FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if row is None:
        return (0.0, 0.0)
    return (float(row["width_pt"] or 0), float(row["height_pt"] or 0))


def detect_default_unit(db, run_id: str) -> str | None:
    """Return the drawing set's declared default length unit (or ``None``).

    Only an explicit *dimension-unit declaration* ("Allar víddir í mm nema annað
    sé tekið fram.") enables interpreting a bare number as that unit. Without it a
    bare number stays ``unitless`` and is only comparable to another unitless
    value.
    """
    rows = db.conn.execute(
        "SELECT ts.text FROM text_spans ts JOIN run_pages rp ON rp.page_uid = ts.page_uid "
        "WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    for row in rows:
        folded = _fold_ascii(row["text"])
        if not folded.strip():
            continue
        if _DEFAULT_MM_RE.search(folded):
            return "mm"
    return None


def _has_coords(s) -> bool:
    return all(s[k] is not None for k in ("x0", "y0", "x1", "y1"))


def _axis_labels(spans, width: float, height: float) -> tuple[list[_Axis], list[_Axis]]:
    vertical: list[_Axis] = []
    horizontal: list[_Axis] = []
    for s in spans:
        if not _has_coords(s):
            continue
        text = (s["text"] or "").strip()
        if len(text) != 1:
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        # A letter axis sits in the top border strip and defines a vertical grid
        # line; a digit axis sits in the left border strip and defines a
        # horizontal grid line. A section/detail marker glyph never qualifies
        # (it is not in a border strip).
        if text.upper() in _AXIS_LETTERS and height and float(s["y0"]) < 0.25 * height:
            vertical.append(_Axis(text.upper(), cx, cy, "vertical"))
        elif text in _AXIS_DIGITS and width and float(s["x0"]) < 0.25 * width:
            horizontal.append(_Axis(text, cx, cy, "horizontal"))
    vertical.sort(key=lambda a: a.x)
    horizontal.sort(key=lambda a: a.y)
    return vertical, horizontal


def _bracket(axes: Sequence[_Axis], pos: float, *, along: str) -> tuple[_Axis, _Axis] | None:
    """The consecutive axis pair that brackets ``pos`` along the given axis."""
    key = (lambda a: a.x) if along == "x" else (lambda a: a.y)
    for a, b in zip(axes, axes[1:]):
        if key(a) < pos < key(b):
            return a, b
    return None


def _valid_v_pair(pair, width: float, height: float):
    """A grid row: two letters, ordered along x, roughly collinear."""
    if pair is None:
        return None
    a, b = pair
    if (b.x - a.x) < 0.05 * width or abs(a.y - b.y) > 0.05 * height:
        return None
    return pair


def _valid_h_pair(pair, width: float, height: float):
    """A grid column: two digits, ordered along y, roughly collinear."""
    if pair is None:
        return None
    a, b = pair
    if (b.y - a.y) < 0.05 * height or abs(a.x - b.x) > 0.05 * width:
        return None
    return pair


def _associate(
    cx: float, cy: float, vertical: Sequence[_Axis], horizontal: Sequence[_Axis],
    width: float, height: float,
) -> tuple[str | None, str]:
    """Map a dimension token's position to (element identifier, direction).

    A horizontal span is bounded by two *vertical* axis lines and is printed
    clear of (below) the axis row; a vertical span is bounded by two *horizontal*
    axes and is printed clear of (right of) the axis column. Requiring the token
    to sit outside the grid band — plus a collinear, minimum-gap axis pair —
    prevents a stray label glyph from defining a spurious grid span.
    """
    v_pair = _valid_v_pair(_bracket(vertical, cx, along="x"), width, height)
    h_pair = _valid_h_pair(_bracket(horizontal, cy, along="y"), width, height)
    if v_pair is not None:
        a, b = v_pair
        if cy > max(a.y, b.y) + 0.05 * height:
            return f"GRID {a.label}-{b.label}", DIM_DIRECTION_HORIZONTAL
    if h_pair is not None:
        a, b = h_pair
        if cx > max(a.x, b.x) + 0.05 * width:
            return f"GRID {a.label}-{b.label}", DIM_DIRECTION_VERTICAL
    return None, DIM_DIRECTION_UNKNOWN


def _title_block_region(width: float, height: float) -> tuple[float, float]:
    # The title block lives bottom-right; a dimension is never read from it.
    return (0.6 * width, 0.6 * height)


def normalize_dimension_quantity(
    quantity: Quantity, default_unit: str | None
) -> tuple[str, float, str, str | None]:
    """The single, shared unit/normalisation rule for a native measurement.

    Returns ``(unit, value, family, unit_basis)``. This is the *only* place the
    engine converts a parsed quantity into a normalized dimension value, so the
    deterministic extractor (:func:`extract_native_dimensions`) and the Phase-2
    semantic verifier can never silently diverge. The verifier still independently
    locates the source span and re-derives the element binding and the claim value;
    only this arithmetic conversion is shared.
    """
    if quantity.family == "unitless":
        if default_unit == "mm":
            return "mm", quantity.value, "length", "declared_default"
        return "", quantity.value, "unitless", None
    if quantity.family == "length":
        # Shared conversion implementation: never a private unit table.
        return "mm", to_base_value(quantity), "length", "explicit"
    # Non-length unit families are not comparable here; keep the raw reading as an
    # incomparable observation.
    return quantity.unit, quantity.value, quantity.family, "explicit"


def extract_native_dimensions(
    db,
    run_id: str,
    page_uid: str,
    source_identifier: str | None,
    *,
    default_unit: str | None = None,
) -> list[DimensionObservation]:
    """Deterministically extract individual dimensions from a page's native text.

    Only a text span that is *itself* a clean measurement is considered, so a
    dimension number embedded in a prose note ("... milli ása A-B: 7200.") is
    never mistaken for a dimension. The associated element comes from the page's
    own axis-label geometry, not from the model.
    """
    width, height = _page_size(db, page_uid)
    if width <= 0 or height <= 0:
        return []
    spans = db.conn.execute(
        "SELECT text, x0, y0, x1, y1, size FROM text_spans WHERE page_uid = ? "
        "ORDER BY y0, x0",
        (page_uid,),
    ).fetchall()
    vertical, horizontal = _axis_labels(spans, width, height)
    tb_x, tb_y = _title_block_region(width, height)
    out: list[DimensionObservation] = []
    seen: set[tuple[float, float, str]] = set()
    for s in spans:
        if not _has_coords(s):
            continue
        text = (s["text"] or "").strip()
        if not text or len(text) > 16:
            continue
        classified = classify_dimension_text(text)
        if classified.kind == "invalid":
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        if cx > tb_x and cy > tb_y:
            continue  # title block / scale field, not a drawing dimension
        element, direction = _associate(cx, cy, vertical, horizontal, width, height)

        if classified.kind != "single" or classified.ambiguous:
            # A combined ("7200,5400 mm", "7200 / 5400") or ambiguous annotation is
            # quarantined: preserved for human investigation, never normalised into
            # a single measurement. Only a token in a plausible dimension position
            # is preserved; arbitrary prose containing several numbers is ignored.
            # A combined/ambiguous token is preserved when it is in a dimension
            # position OR carries an explicit length unit (both make it clearly a
            # measurement); arbitrary prose containing several numbers is ignored.
            if element is None and not _explicit_length_unit(text):
                continue
            key = (round(cx, 1), round(cy, 1), text)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                DimensionObservation(
                    page_uid=page_uid,
                    source_identifier=source_identifier,
                    raw_value=text,
                    value=0.0,
                    unit="",
                    family="ambiguous",
                    direction=direction,
                    element_identifier=element,
                    property_name="measurement",
                    pdf_x=cx,
                    pdf_y=cy,
                    evidence_text=(
                        f"{text} at ({cx:.0f}, {cy:.0f}) pt between axes {element} "
                        f"— {classified.reason}; quarantined for investigation"
                    ),
                    basis=DIM_BASIS_NATIVE_AXIS_SPAN,
                    validation_status=VALID_QUARANTINED,
                )
            )
            continue

        q = classified.quantity
        if q is None:
            continue
        # A bare single-digit token is a grid-bubble label or a marker glyph, not
        # a dimension; a real dimension has at least two digits or an explicit
        # unit. This keeps axis labels and section markers out of the comparison.
        if not q.unit and len(re.sub(r"[^0-9]", "", text)) < 2:
            continue
        unit, value, family, unit_basis = normalize_dimension_quantity(q, default_unit)
        key = (round(cx, 1), round(cy, 1), text)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            DimensionObservation(
                page_uid=page_uid,
                source_identifier=source_identifier,
                raw_value=text,
                value=value,
                unit=unit,
                family=family,
                direction=direction,
                element_identifier=element,
                property_name="span_length" if element else "measurement",
                pdf_x=cx,
                pdf_y=cy,
                evidence_text=f"{text} at ({cx:.0f}, {cy:.0f}) pt"
                + (f" between axes {element}" if element else ""),
                basis=(DIM_BASIS_NATIVE_AXIS_SPAN if element else DIM_BASIS_NATIVE_MEASUREMENT),
                unit_basis=unit_basis,
            )
        )
    return out


# ---------------------------------------------------------------------------
# Deterministic comparison
# ---------------------------------------------------------------------------


def dimension_subject(o: DimensionObservation) -> tuple[str, str, str]:
    return (
        norm_identifier(o.element_identifier or ""),
        norm_identifier(o.property_name or ""),
        o.direction,
    )


def _to_structured(o: DimensionObservation) -> StructuredObservation:
    label = f"{o.value:g} {o.unit}".strip() if o.unit else f"{o.value:g}"
    return StructuredObservation(
        comparison_type=COMPARISON_TYPE_NUMERIC,
        observed_label=label,
        page_uid=o.page_uid,
        source_identifier=o.source_identifier,
        element_identifier=o.element_identifier,
        property_name=o.property_name,
        unit=o.unit or None,
        pdf_x=o.pdf_x,
        pdf_y=o.pdf_y,
        image_evidence=o.basis,
        native_text_corroborated=o.basis != DIM_BASIS_MODEL_LOCALIZED,
        evidence_level=OBS_EVIDENCE_VERIFIED,
        interpretation_confidence="high",
        verification_status=VALID_OK,
        comparison_group=None,
    )


def compare_dimension_pairs(
    observations: Sequence[DimensionObservation],
    *,
    connected_pairs: frozenset[frozenset[str]] | set[tuple[str, str]],
    tolerance_mm: float | None = None,
) -> DimensionAnalysis:
    """Compare comparable dimensions across *related* drawings only.

    Two observations are compared only when they share the same element,
    property and direction and their pages are related (an explicit
    relationship edge, or the same page set when no edge data exists). This is
    what prevents two unrelated building elements from being compared.
    """
    analysis = DimensionAnalysis(observations=list(observations))
    allowed = _normalise_pairs(connected_pairs)
    by_subject: dict[tuple[str, str, str], list[DimensionObservation]] = {}
    for o in observations:
        if not o.comparable():
            analysis.incomparable.append(o)
            continue
        by_subject.setdefault(dimension_subject(o), []).append(o)
    for _subject, group in sorted(by_subject.items()):
        group = sorted(group, key=lambda o: (o.page_uid, o.value, o.raw_value))
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a.page_uid == b.page_uid:
                    continue
                if not _related(a.page_uid, b.page_uid, allowed):
                    continue
                result = compare_observations(
                    _to_structured(a), _to_structured(b), numeric_tolerance_mm=tolerance_mm
                )
                if result.outcome == DCMP_DIFFERENT:
                    analysis.conflicts.append(
                        DimensionConflict(
                            element_identifier=a.element_identifier,
                            property_name=a.property_name,
                            direction=a.direction,
                            source=a,
                            target=b,
                            delta=abs(float(result.normalized_source) - float(result.normalized_target)),
                            comparison=result,
                        )
                    )
                elif result.outcome == DCMP_EQUAL:
                    analysis.equal_pairs.append((a, b))
    analysis.conflicts.sort(
        key=lambda c: (c.element_identifier or "", c.direction, c.source.page_uid, c.target.page_uid)
    )
    return analysis


def _normalise_pairs(pairs) -> frozenset[frozenset[str]]:
    out = set()
    for p in pairs or ():
        try:
            a, b = tuple(p)
        except Exception:
            continue
        if a and b and a != b:
            out.add(frozenset((a, b)))
    return frozenset(out)


def _related(a: str, b: str, allowed: frozenset[frozenset[str]]) -> bool:
    # Fail closed: without an explicit relationship edge we cannot establish that
    # two pages are related, so two same-labelled grid spans on unrelated sheets
    # are never compared. A false negative (an unlinked related drawing) is
    # preferred over a false positive on unrelated building elements.
    return frozenset((a, b)) in allowed


# ---------------------------------------------------------------------------
# Model extraction contract (used where native text is insufficient)
# ---------------------------------------------------------------------------

# One observation per individual dimension. Every field the deterministic match
# needs is required; the model must not emit a combined dimension string.
DIMENSION_SCHEMA_DOC: dict[str, Any] = {
    "observations": [
        {
            "observation_type": "dimension",
            "text_seen": "<the individual printed dimension, e.g. '7200' or '7.2 m'>",
            "comparison_type": "numeric_measurement",
            "element_identifier": "<the element or grid span the dimension belongs to, e.g. 'GRID A-B'>",
            "property": "<measured property, e.g. 'span_length'>",
            "unit": "<mm|cm|m, or empty when the drawing set's default applies>",
            "direction": "horizontal|vertical",
            "pdf_x": "<x of the dimension text in PDF points>",
            "pdf_y": "<y of the dimension text in PDF points>",
            "evidence_text": "<the printed text and its location, quoted verbatim>",
            "confidence": "high|medium|low",
        }
    ],
    "notes": (
        "Emit ONE observation per individual dimension. Never merge two dimensions "
        "into one string. If the element is not identifiable, omit element_identifier "
        "rather than guessing; such a dimension is not compared."
    ),
}


def dimension_extraction_user_prompt(context: Mapping[str, Any]) -> str:
    return (
        "You are extracting individual engineering dimensions from one drawing.\n\n"
        "Return ONLYJSON matching:\n"
        f"{_json(DIMENSION_SCHEMA_DOC)}\n\n"
        "Rules: read each dimension separately; record its unit, direction and the "
        "element/grid span it measures where the drawing supports it; never invent an "
        "element; never certify a defect. Context:\n"
        f"{_json({k: v for k, v in dict(context).items() if k != 'rendered_images'})}"
    )


def validate_dimension_observations(
    obj: Mapping[str, Any],
    *,
    page_uid: str,
    source_identifier: str | None,
    comparison_group: str | None,
    comparison_role: str | None,
    default_unit: str | None = None,
) -> list[Any]:
    """Validate a model dimension-extraction response into validated observations.

    The model's declared element/property/unit are trusted only as *metadata*;
    the normalised value is recomputed deterministically and a non-parseable or
    unit-inconsistent value is quarantined. The returned objects are
    :class:`~bim_engine.visual_schema.ValidatedObservation` instances so the
    existing persistence path is reused unchanged.
    """
    from .visual_schema import ValidatedObservation

    obs_in = obj.get("observations") if isinstance(obj, Mapping) else None
    if not isinstance(obs_in, list):
        return []
    out: list[Any] = []
    for raw in obs_in:
        if not isinstance(raw, Mapping):
            continue
        text = str(raw.get("text_seen") or raw.get("value") or "").strip()
        classified = classify_dimension_text(text)
        if classified.kind == "invalid":
            continue
        element = (str(raw.get("element_identifier") or "").strip() or None)
        prop = (str(raw.get("property") or raw.get("property_name") or "").strip()
                or ("span_length" if element else "measurement"))
        direction = str(raw.get("direction") or "").strip().lower()
        if direction not in (DIM_DIRECTION_HORIZONTAL, DIM_DIRECTION_VERTICAL):
            direction = DIM_DIRECTION_UNKNOWN
        px = _float_or_none(raw.get("pdf_x"))
        py = _float_or_none(raw.get("pdf_y"))
        approx = px is None or py is None

        if classified.kind != "single" or classified.ambiguous:
            # A combined/ambiguous model dimension is quarantined (preserved for
            # investigation), never normalised into one measurement nor dropped,
            # using the SAME classifier as the native extractor.
            vo = ValidatedObservation(
                observation_type=OBS_DIMENSION,
                text_seen=text,
                pdf_x=px,
                pdf_y=py,
                coordinate_approximate=approx,
                evidence_text=str(raw.get("evidence_text") or text)[:500],
                confidence=str(raw.get("confidence") or "") or None,
                comparison_type=COMPARISON_TYPE_NUMERIC,
                element_identifier=element,
                property_name=prop,
                unit=None,
                validation_status=VALID_QUARANTINED,
                validation_note=f"{classified.reason}; quarantined for investigation",
                comparison={"structured": {
                    "direction": direction,
                    "element_identifier": element,
                    "property_name": prop,
                    "origin": "skill:dimension_consistency",
                    "quarantined": True,
                    "reason": classified.reason,
                }},
            )
            vo.comparison_group = comparison_group
            vo.comparison_role = comparison_role
            vo.compute_fingerprint(page_uid)
            out.append(vo)
            continue

        q = classified.quantity
        if q is None:
            continue
        # Shared rule set: a bare single-digit token is never a dimension.
        if not q.unit and len(re.sub(r"[^0-9]", "", text)) < 2:
            continue
        # Unit resolution: the unit printed in the verbatim text always wins over a
        # separate declared field; a disagreement between them is quarantined rather
        # than silently resolved. The drawing set's declared default is applied only
        # as a flagged assumption.
        printed_unit = q.unit
        declared = (str(raw.get("unit") or "").strip().lower())
        if printed_unit and declared and printed_unit != declared:
            vo = ValidatedObservation(
                observation_type=OBS_DIMENSION,
                text_seen=text,
                pdf_x=px,
                pdf_y=py,
                coordinate_approximate=approx,
                evidence_text=str(raw.get("evidence_text") or text)[:500],
                confidence=str(raw.get("confidence") or "") or None,
                comparison_type=COMPARISON_TYPE_NUMERIC,
                element_identifier=element,
                property_name=prop,
                unit=None,
                validation_status=VALID_QUARANTINED,
                validation_note=(
                    f"printed unit {printed_unit!r} disagrees with declared unit "
                    f"{declared!r}; quarantined for investigation"
                ),
                comparison={"structured": {
                    "direction": direction,
                    "element_identifier": element,
                    "property_name": prop,
                    "origin": "skill:dimension_consistency",
                    "quarantined": True,
                    "reason": "unit mismatch",
                    "printed_unit": printed_unit,
                    "declared_unit": declared,
                }},
            )
            vo.comparison_group = comparison_group
            vo.comparison_role = comparison_role
            vo.compute_fingerprint(page_uid)
            out.append(vo)
            continue
        if printed_unit:
            unit, unit_basis = printed_unit, "explicit"
        elif declared:
            unit, unit_basis = declared, "model_declared"
        elif default_unit:
            unit, unit_basis = default_unit, "declared_default"
        else:
            unit, unit_basis = None, None
        normalized = None
        if unit in ("mm", "cm", "m"):
            normalized = round(to_base_value(Quantity(q.value, unit, "length")), 6)
        elif not unit:
            normalized = q.value
        vo = ValidatedObservation(
            observation_type=OBS_DIMENSION,
            text_seen=text,
            pdf_x=px,
            pdf_y=py,
            coordinate_approximate=approx,
            evidence_text=str(raw.get("evidence_text") or text)[:500],
            confidence=str(raw.get("confidence") or "") or None,
            comparison_type=COMPARISON_TYPE_NUMERIC,
            element_identifier=element,
            property_name=prop,
            unit=unit or None,
            validation_status=(VALID_APPROXIMATE if approx else VALID_OK),
            comparison={
                "structured": {
                    "direction": direction,
                    "unit": unit,
                    "element_identifier": element,
                    "property_name": prop,
                    "origin": "skill:dimension_consistency",
                    "unit_basis": unit_basis,
                    "default_unit": default_unit,
                    "normalized_value": normalized,
                }
            },
        )
        vo.comparison_group = comparison_group
        vo.comparison_role = comparison_role
        vo.compute_fingerprint(page_uid)
        out.append(vo)
    return out


def _float_or_none(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _json(obj: Any) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Candidate construction
# ---------------------------------------------------------------------------


def build_dimension_candidate(
    conflict: DimensionConflict,
    *,
    run_id: str,
    source_identifier: str | None,
    rel_path: str | None,
    page_index: int | None,
    target_identifier: str | None,
    target_page_index: int | None = None,
    dedupe_index: Mapping[str, Any] | None = None,
) -> Any:
    """Build a candidate finding for a verified dimension conflict.

    The candidate is *advisory*: severity is ``inquiry`` and the uncertainty text
    states explicitly that a numerical difference is not a confirmed defect.
    """
    from .visual_discovery import DiscoveredCandidate, build_phase3_dedupe_index, find_duplicate

    if dedupe_index is None:
        dedupe_index = {"source": {}, "target": {}}
    s, t = conflict.source, conflict.target
    element = conflict.element_identifier or "óþekkt"
    subject = norm_identifier(conflict.element_identifier or "") or norm_identifier(conflict.property_name)
    fingerprint = stable_hash(
        "vfind",
        VCAT_DIMENSION_CONFLICT,
        subject,
        conflict.direction,
        norm_identifier(s.source_identifier or ""),
        norm_identifier(t.source_identifier or ""),
        round(s.value, 3),
        round(t.value, 3),
    )
    targets = [x for x in (t.source_identifier, target_identifier) if x]
    dup = find_duplicate(dedupe_index, VCAT_DIMENSION_CONFLICT, source_identifier, targets)
    drawing = source_identifier or s.page_uid
    other = t.source_identifier or t.page_uid
    summary = (
        f"Mögulegt ósamræmi í málsetningu: {element} er {s.raw_value} á {drawing} "
        f"en {t.raw_value} á {other}."
    )
    detail = (
        f"Hvað fannst: stærðin „{element}“ ({conflict.property_name}) mælist "
        f"{s.raw_value} á {drawing} en {t.raw_value} á {other} "
        f"({conflict.direction}). Munur: {conflict.delta:g} mm.\n"
        f"Hvaða teikningar eiga í hlut: {drawing} og {other}.\n"
        f"Hvar upplýsingarnar eru staðsettar: lesið úr prentuðum texta teikninganna "
        f"({s.evidence_text}; {t.evidence_text}).\n"
        f"Heimild: deterministic samanburður á frumtexta teikninganna "
        f"(enga túlkun þarf til að lesa tölurnar)."
    )
    reviewer_action = (
        "Opnaðu báðar teikningarnar, staðfestu hvort ása-/stærðarmerkingin á við sama "
        "byggingarhluta og ákvarðaðu hvort tölurnar eiga að vera þær sömu."
    )
    uncertainty_is = (
        "Tölugildin eru lesin úr prentuðum texta og samanburðurinn er vélrænn. "
        "Efnislegur munur er ekki staðfesting á villu og segir ekki til um hvort gildið "
        "er rétt; staðfesta þarf hvort um sama byggingarhluta er að ræða."
    )
    comparison = {
        "skill_id": SKILL_DIMENSION_CONSISTENCY,
        "skill_version": SKILL_DIMENSION_CONSISTENCY_VERSION,
        "canonical_category": VCAT_DIMENSION_CONFLICT,
        "visual_category": VCAT_DIMENSION_CONFLICT,
        "element_identifier": conflict.element_identifier,
        "property_name": conflict.property_name,
        "direction": conflict.direction,
        "source": _obs_dict(s),
        "target": _obs_dict(t),
        "delta": round(conflict.delta, 6),
        "comparison": conflict.comparison.to_dict(),
        "origin": "skill:dimension_consistency",
        "coordinate_approximate": False,
    }
    return DiscoveredCandidate(
        category=VCAT_DIMENSION_CONFLICT,
        canonical_category=VCAT_DIMENSION_CONFLICT,
        severity=SEV_INQUIRY,
        confidence=CONF_POSSIBLE,
        title_is="Sjónrænt: mögulega misvísandi málsetning milli teikninga",
        summary_is=summary,
        detail_is=detail,
        reviewer_action_is=reviewer_action,
        uncertainty_is=uncertainty_is,
        source_identifier=source_identifier,
        source_page_uid=s.page_uid,
        target_identifiers=targets,
        target_page_uids=[t.page_uid],
        comparison=comparison,
        fingerprint=fingerprint,
        duplicate_of_finding_id=dup,
        duplicate_group_key=stable_hash(
            "vgroup", VCAT_DIMENSION_CONFLICT, subject, conflict.direction
        ),
    )


# ---------------------------------------------------------------------------
# Skill contract
# ---------------------------------------------------------------------------


class DimensionConsistencySkill:
    """Versioned skill contract for the dimension-consistency analysis."""

    skill_id = SKILL_DIMENSION_CONSISTENCY
    skill_version = SKILL_DIMENSION_CONSISTENCY_VERSION
    title_is = "Samræmi málsetningar"
    description = (
        "Les einstakar másetningartölur, eðlilegar einingar, passar saman sambærilegar "
        "málsetningar milli tengdra teikninga og vekur athygli á raunverulegum tölulegum "
        "ósamræmum sem rannsóknarefni (aldrei staðfesting á villu)."
    )
    task_kinds = (VTASK_OBSERVATION_EXTRACT, VTASK_CROSS_COMPARE)
    # Phase 9: this skill is scheduled both per drawing and across a stored
    # relationship (the deterministic dimension comparison is inherently a
    # two-drawing operation).
    relationship_scope = True
    evidence_requirements = (
        "source_drawing_and_page",
        "individual_dimension_value",
        "unit_or_declared_default",
        "element_or_property",
        "pdf_coordinates_or_declared_uncertainty",
    )
    failure_policy = (
        "A missing element/unit makes a dimension incomparable and it is preserved as an "
        "observation; an unreadable dimension is queued for higher-resolution review; a "
        "difference is reported as a candidate, never as a confirmed defect."
    )

    def applies_to(self, ctx: SkillContext) -> bool:
        if not ctx.has_dimension_evidence:
            return False
        # A drawing participates in dimension consistency when it carries a native
        # dimension, or when it is a type where dimensions are expected and it is
        # connected to the drawing set.
        if ctx.has_comparable_dimensions:
            return True
        if ctx.dimension_token_count > 0:
            return True
        if ctx.has_axis_grid and ctx.relationship_edge_count > 0:
            return True
        return False

    def applicability_reason(self, ctx: SkillContext) -> str:
        if ctx.has_comparable_dimensions:
            return "drawing carries individually-resolvable native dimensions"
        if ctx.dimension_token_count > 0:
            return "drawing carries native dimension tokens"
        return "drawing exposes an axis grid and is related to the drawing set"

    def required_context(self, ctx: SkillContext) -> Mapping[str, Any]:
        return {
            "drawing_identifier": ctx.drawing_identifier,
            "drawing_category": ctx.drawing_category,
            "scale": ctx.scale,
            "dimension_token_count": ctx.dimension_token_count,
            "has_axis_grid": ctx.has_axis_grid,
        }
