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
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    CONF_POSSIBLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_AXIS_SPAN,
    DIM_BASIS_NATIVE_LEVEL,
    DIM_BASIS_NATIVE_MEASUREMENT,
    DIM_BASIS_NATIVE_SPECIFICATION,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_LEVEL,
    DIM_DIRECTION_NOT_APPLICABLE,
    DIM_DIRECTION_UNKNOWN,
    DIM_DIRECTION_VERTICAL,
    OBS_DIMENSION,
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_QUARANTINED,
    OBS_EVIDENCE_VERIFIED,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VALID_APPROXIMATE,
    VALID_OK,
    VALID_QUARANTINED,
    VALID_SHORT_LABEL_SUPPORTED,
    VCAT_DIMENSION_CONFLICT,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
)
from .index_store import stable_hash
from .profiles import norm_identifier
from .skills import SkillContext
from .tagged_dimensions import (
    chain_component_provenance,
    chain_context_is_native,
    chain_evidence_compatibility,
)
from .v2_element_binding import (
    BASIS_RECONSTRUCTED,
    DECL_ABSENT,
    DECL_INCONSISTENT,
    DECL_RECOGNISED,
    ContextLabel,
    acquisition_key,
    context_labels_from_observations,
    direction_for_element as _direction_for_element,
    grid_span_declaration_state,
    parse_grid_span,
    reconstruct_span_binding,
    verify_span_binding,
)
from .visual_comparison import (
    ComparisonResult,
    Quantity,
    StructuredObservation,
    compare_observations,
    parse_quantity,
    to_base_value,
)

#: Version of the deterministic **native** dimension extractor (a behavioural
#: change is a new version). ``1.1.0`` stops the extractor treating the ISO
#: drawing-frame (sheet-ruler) zone ticks and already-extracted section/detail
#: marker glyphs as structural grid axes: the first real five-drawing trial bound
#: dimensions to those glyphs and fabricated ``GRID 3-2``/``GRID 1-4`` element
#: identities. Genuine in-drawing axes (clear of the frame band) still bind.
#: ``1.2.0`` adds *tagged level annotations* (``+59.75_TS50``): the printed level
#: tag is the element identity and the project number from the title block is the
#: datum identity, so the same named level on two related sheets can be compared.
#: An untagged level (``+40.610``) is deliberately not admitted: without a tag its
#: physical property cannot be established. ``1.3.0`` adds the native
#: element-class specification note family and hardens section-marker/axis
#: identity. ``1.4.0`` restricts that family to the native ``Steypuhulur:``
#: note block, removes two non-cover layer-thickness labels from the whitelist,
#: admits the same declarations with or without the label/value colon inside
#: that block, and consumes the whole block so a split value cannot become a
#: fabricated grid span. ``1.5.0`` adds the persisted element-bound dimension
#: chain adapter (``native_tagged_dimension_chain``). ``1.6.0`` adopts the
#: spatial extractor (solid/dashed footprints, arbitrary printed chains, printed
#: column-class evidence and candidate audit). Any durable V2 plan produced under
#: an older version must fail closed rather than resume and reuse old requirement
#: results. ``1.7.0`` requires the current persisted chain
#: ``evidence_admission_version`` and a complete per-component provenance record;
#: legacy chains (including pre-1R-C rows mislabelled native) are preserved but
#: are not current observations.
NATIVE_DIMENSION_EXTRACTOR_VERSION = "1.7.0"

#: V2 relationship-skill identity. It participates in V2 requirement ids and
#: stored comparison provenance; because 1.6.0 changes the native evidence and
#: comparison family, an old durable V2 plan must not be resumable.
V2_DIMENSION_COMPARISON_SKILL_VERSION = "1.6.0"

#: A reading projected from the deterministic general printed-dimension
#: annotation layer with a conservative printed element-mark association. It is
#: native text + native line geometry, but the mark association itself is an
#: inference, so comparisons using it are advisory type-level candidates.
DIM_BASIS_NATIVE_GENERAL_ANNOTATION = "native_text_general_annotation"

__all__ = [
    "NATIVE_DIMENSION_EXTRACTOR_VERSION",
    "DIM_BASIS_NATIVE_GENERAL_ANNOTATION",
    "DimensionObservation",
    "DimensionConflict",
    "DimensionAnalysis",
    "DimensionConsistencySkill",
    "extract_native_dimensions",
    "native_tagged_dimension_observations",
    "normalize_dimension_quantity",
    "detect_default_unit",
    "compare_dimension_pairs",
    "dimension_subject",
    "classify_dimension_text",
    "classify_level_text",
    "classify_untagged_level_text",
    "direction_for_element",
    "canonical_dimension_from_observation",
    "dimension_admission",
    "DimensionAdmission",
    "localized_dimension_observations",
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


#: A printed level/elevation annotation with an explicit level tag, e.g.
#: ``+59.75_TS50``. The tag (``TS50``) is the identity of the level; the sign and
#: two/three-decimal value are the project level in metres. An untagged level is
#: deliberately *not* matched by this pattern.
_LEVEL_ANNOTATION_RE = re.compile(
    r"^\s*([+-])\s*(\d{1,3})([.,])(\d{1,3})\s*[_\-\s]\s*"
    r"([A-Za-z][A-Za-z0-9]*(?:\.[A-Za-z0-9]+)*)\s*$"
)


@dataclass(frozen=True)
class LevelText:
    """A parsed tagged level annotation (canonical value in millimetres)."""

    raw_value: str
    element_identifier: str
    value_mm: float
    unit_basis: str = "level_notation_metres"


def classify_level_text(text: str | None) -> LevelText | None:
    """Parse a *tagged* level annotation, or return ``None``.

    Engineering basis: the printed tag is an explicit level/property identity
    (e.g. ``TS50`` = a named top-of-steel level), so two related sheets printing
    the same tag describe the same property. The value is a metric project level
    written with a sign and 1-3 decimals (``+59.75`` = 59.75 m = 59750 mm). A bare
    level without a tag is refused because its physical property is not
    established by the drawing.
    """
    raw = (text or "").strip()
    if not raw or len(raw) > 24:
        return None
    m = _LEVEL_ANNOTATION_RE.match(raw)
    if m is None:
        return None
    tag = (m.group(5) or "").strip()
    if len(tag) < 2 or len(tag) > 16:
        return None
    if norm_identifier(tag) in {
        "MM", "CM", "M", "KM", "FT", "IN", "KN", "MPA", "M2", "MM2", "CM2",
    }:
        return None  # a unit suffix is not a level identity
    sign = -1.0 if m.group(1) == "-" else 1.0
    metres = float(f"{m.group(2)}.{m.group(4)}")
    return LevelText(
        raw_value=raw,
        element_identifier=norm_identifier(tag),
        value_mm=round(sign * metres * 1000.0, 3),
    )


#: A **signed** numeric token without a level tag, e.g. ``+40.610``, ``+40``,
#: ``+40.6100`` or ``+40.610 m``. It may be a genuine level, but it has no
#: property identity; it must never fall through to the grid-span path (which
#: would bind it to an arbitrary axis pair and could turn two levels into a
#: dimension "conflict"). Signed dimensions are unusual; refusing to compare
#: them is the fail-closed choice.
_UNTAGGED_LEVEL_RE = re.compile(
    r"^\s*([+-])\s*(\d{1,6})(?:[.,](\d{1,6}))?\s*(mm|cm|m|km|ft|in)?\s*$",
    re.IGNORECASE,
)

_UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "km": 1_000_000.0, "ft": 304.8, "in": 25.4}


@dataclass(frozen=True)
class UntaggedLevelText:
    """A bare signed level-like token (value normalised to millimetres)."""

    value_mm: float
    unit_basis: str


def classify_untagged_level_text(text: str | None) -> UntaggedLevelText | None:
    """Parse a bare *signed* level-like token, or return ``None``.

    Kept separate from :func:`classify_level_text` so the caller can preserve the
    reading as an explicit, incomparable uncertainty instead of passing it to the
    ordinary grid-span association. Unit conventions:
    ``mm/cm/m/km/ft/in`` are converted explicitly; an unsuffixed decimal is the
    metric level notation (metres); an unsuffixed integer with a small magnitude
    is also metres, while a larger integer is read as millimetres. The value is
    only for human investigation — the reading is never compared.
    """
    raw = (text or "").strip()
    if not raw or len(raw) > 24:
        return None
    m = _UNTAGGED_LEVEL_RE.match(raw)
    if m is None:
        return None
    frac = m.group(3)
    number = float(f"{m.group(2)}.{frac}" if frac else m.group(2))
    sign = -1.0 if m.group(1) == "-" else 1.0
    number *= sign
    unit = (m.group(4) or "").lower()
    if unit:
        return UntaggedLevelText(round(number * _UNIT_TO_MM[unit], 3), "explicit_unit")
    if frac is not None:
        return UntaggedLevelText(round(number * 1000.0, 3), "level_notation_metres")
    if abs(number) <= 200:
        return UntaggedLevelText(round(number * 1000.0, 3), "level_notation_metres")
    return UntaggedLevelText(round(number, 3), "millimetres")


def _page_project_datum(db, run_id: str, page_uid: str) -> str | None:
    """The drawing set's declared datum identity, from the title-block project no.

    This is an identity key, not a guessed zero: sheets of one project share the
    project datum only when their title blocks declare the same project number.
    The lookup is scoped to the current run (``page_uid`` is content-derived and
    can recur in another run) and fails closed when the field/table is absent.
    """
    try:
        row = db.conn.execute(
            "SELECT field_value FROM titleblock_fields "
            "WHERE run_id = ? AND page_uid = ? AND field_key = 'project_number' "
            "ORDER BY confidence DESC, field_id LIMIT 1",
            (run_id, page_uid),
        ).fetchone()
        row_keys = set(row.keys()) if row is not None else set()
        raw = row["field_value"] if row is not None and "field_value" in row_keys else ""
        # A legacy/malformed row may hold a non-text value; fail closed.
        value = raw.strip() if isinstance(raw, str) else ""
        # Identity only (never a path/query): allow ordinary project-number
        # punctuation and non-ASCII characters, but no control characters.
        if not re.fullmatch(r"[^\x00-\x1f]{2,64}", value):
            return None
    except Exception:  # missing table / legacy fixture: no datum is established
        return None
    return f"project:{norm_identifier(value)}"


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
    datum: str | None = None
    # Why a preserved observation could not be admitted to a comparison. Set
    # only where a real deterministic reason exists (never a fabricated one).
    validation_note: str | None = None
    # Element-bound native evidence (optional for backward compatibility). The
    # geometry is the exact source evidence used to bind the printed value to the
    # element; it is never synthesised downstream.
    element_type: str | None = None
    evidence_geometry: Mapping[str, Any] | None = None
    matching_basis: str | None = None
    #: The persisted drawing view this reading belongs to, when the caller has
    #: projected per-view chain evidence. ``None`` keeps the existing page-level
    #: comparison semantics unchanged (including the same-page refusal).
    view_key: str | None = None

    def comparable(self) -> bool:
        # A quarantined reading (combined/ambiguous/unsupported) is preserved for
        # human investigation but never participates in a comparison.
        if self.validation_status in (VALID_QUARANTINED,) or not self.element_identifier:
            return False
        if self.family == "level":
            # A level is comparable only when it was read from native text, its
            # printed tag provides the identity, and the drawing set's datum
            # identity is known. A model-localized or datum-less reading is
            # preserved but never compared.
            return self.basis == DIM_BASIS_NATIVE_LEVEL and bool(self.datum)
        return self.family in ("length", "unitless")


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
    # Coverage of the comparison attempt itself:
    # * refused_unrelated: the same element/property appears on two pages, but no
    #   explicit relationship edge permits a comparison (a fail-closed refusal);
    # * unpaired: a comparable reading has no same-subject reading on another page.
    refused_unrelated: list[tuple[DimensionObservation, DimensionObservation]] = field(
        default_factory=list
    )
    # Related pages whose readings could not be compared (datum/unit/subject
    # compatibility failed). Preserved so the refusal is visible in coverage.
    incompatible_pairs: list[tuple[DimensionObservation, DimensionObservation]] = field(
        default_factory=list
    )
    unpaired: list[DimensionObservation] = field(default_factory=list)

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
        "datum": o.datum,
        "validation_status": o.validation_status,
        "validation_note": o.validation_note,
        "pdf_x": o.pdf_x,
        "pdf_y": o.pdf_y,
        "basis": o.basis,
        "element_type": o.element_type,
        "matching_basis": o.matching_basis,
        "view_key": o.view_key,
        "evidence_geometry": dict(o.evidence_geometry) if o.evidence_geometry else None,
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


#: The outer fraction of a sheet that carries the drawing-frame (ISO 5457) zone
#: ruler — the row letters and column numbers printed in the border band. These
#: are a *sheet-management* artefact, never a structural grid axis, so a
#: dimension must never be bound to a frame span. A genuine in-drawing axis label
#: (the real-fixture layout prints them at ~5-11 % from the edge) is clear of the
#: band. The value is a bounded fraction of the sheet, not a fixed length, so it
#: behaves identically at any sheet size or scale.
_FRAME_BAND_FRAC = 0.04


def _in_frame_band(s, width: float, height: float) -> bool:
    """Whether a glyph lies in the outer drawing-frame border band on any edge."""
    if not width or not height:
        return False
    bx = _FRAME_BAND_FRAC * width
    by = _FRAME_BAND_FRAC * height
    return (
        float(s["x0"]) < bx
        or float(s["y0"]) < by
        or float(s["x1"]) > width - bx
        or float(s["y1"]) > height - by
    )


def _is_marker_glyph(s, boxes) -> bool:
    """Whether a span *is* an already-extracted marker glyph (not merely near one).

    A marker box is the glyph run the indexing stored, so the marker's own span
    essentially coincides with it (overlap ≥ half the span's area). A genuine
    in-drawing grid-axis label that merely sits next to a section bubble is only
    marginally overlapped and is kept as an axis candidate — an unguarded
    "overlaps any marker" test would silently drop it.
    """
    if not boxes or not _has_coords(s):
        return False
    sx0, sy0, sx1, sy1 = (
        float(s["x0"]), float(s["y0"]), float(s["x1"]), float(s["y1"]),
    )
    span_area = max(0.0, sx1 - sx0) * max(0.0, sy1 - sy0)
    if span_area <= 0.0:
        return False
    for bx0, by0, bx1, by1 in boxes:
        ix = min(sx1, bx1) - max(sx0, bx0)
        iy = min(sy1, by1) - max(sy0, by0)
        if ix > 0.0 and iy > 0.0 and (ix * iy) / span_area >= 0.5:
            return True
    return False


_DRAWING_REFERENCE_RE = re.compile(r"\d{3,}-[A-Z]{2,}-\d{2,}", re.IGNORECASE)


def _is_section_marker_glyph(s, spans, width: float, height: float) -> bool:
    """Whether a single-character span is a section/detail marker numeral.

    A section marker is printed as a numeral with a short leader dash directly
    below it (``3`` over ``-``) or next to a full drawing-number reference
    (``5`` beside ``99999-XX-999-00000-1-ZZ-017``). The marker table already
    catches most of these, but a marker the indexer did not classify would
    otherwise become a fake structural-grid axis and bind arbitrary nearby
    dimensions (including rebar designations) to a fabricated ``GRID`` span.
    Structural axis bubbles carry neither this standalone dash nor an adjacent
    drawing reference.
    """
    if not _has_coords(s):
        return False
    cx = (float(s["x0"]) + float(s["x1"])) / 2.0
    cy = (float(s["y0"]) + float(s["y1"])) / 2.0
    glyph_bottom = float(s["y1"])
    max_dx = 0.05 * width
    max_dy = 0.05 * height
    for other in spans:
        if other is s or not _has_coords(other):
            continue
        text = (other["text"] or "").strip()
        if not text:
            continue
        ocx = (float(other["x0"]) + float(other["x1"])) / 2.0
        ocy = (float(other["y0"]) + float(other["y1"])) / 2.0
        if text in ("-", "\u2013", "\u2014"):
            dy = float(other["y0"]) - glyph_bottom
            if abs(ocx - cx) <= 15.0 and -2.0 <= dy <= 32.0:
                return True
            continue
        if (
            _DRAWING_REFERENCE_RE.search(text)
            and abs(ocx - cx) <= max_dx
            and abs(ocy - cy) <= max_dy
        ):
            return True
    return False


def _axis_labels(
    spans, width: float, height: float, *, marker_boxes: Sequence[Any] = ()
) -> tuple[list[_Axis], list[_Axis]]:
    vertical: list[_Axis] = []
    horizontal: list[_Axis] = []
    for s in spans:
        if not _has_coords(s):
            continue
        text = (s["text"] or "").strip()
        if len(text) != 1:
            continue
        # A drawing-frame zone tick (any border), an already-extracted marker
        # glyph (a section/detail bubble number), or an unclassified marker
        # numeral with its leader dash/drawing reference is not a structural
        # grid axis: binding a dimension to such a glyph would fabricate an
        # element identity (the real trial produced ``GRID 3-2``/``GRID 1-4``
        # from a frame ruler and from section-marker numerals). Never treat them
        # as axes.
        if (
            _in_frame_band(s, width, height)
            or _is_marker_glyph(s, marker_boxes)
            or _is_section_marker_glyph(s, spans, width, height)
        ):
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        # A letter axis sits in the top border strip and defines a vertical grid
        # line; a digit axis sits in the left border strip and defines a
        # horizontal grid line.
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
    if (b.x - a.x) < 0.05 * width or abs(a.y - b.y) > 0.02 * height:
        return None
    return pair


def _valid_h_pair(pair, width: float, height: float):
    """A grid column: two digits, ordered along y, roughly collinear."""
    if pair is None:
        return None
    a, b = pair
    if (b.y - a.y) < 0.05 * height or abs(a.x - b.x) > 0.02 * width:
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


# ---------------------------------------------------------------------------
# Native specification notes (element-class properties)
# ---------------------------------------------------------------------------
#
# The real SLN21 structural sheets declare concrete cover as an explicitly
# labelled, element-class note ("Undirstöður: 40 mm", "Veggir að utanverðu:
# 40 mm", ...). The label names the element class and the value carries an
# explicit millimetre unit, so the property is readable without guessing which
# nearby dimension line or graphical element it belongs to. Only the exact
# labels below are admitted; an arbitrary nearby number, a rebar designation, a
# section/detail number or an ISO frame tick can never become cover evidence.
_COVER_ELEMENT_LABELS: dict[str, str] = {
    "undirstöður": "Undirstöður",
    "botnplötur að neðan": "Botnplötur að neðan",
    "botnplötur að ofan": "Botnplötur að ofan",
    "berandi plötur inni": "Berandi plötur inni",
    "veggir að utanverðu": "Veggir að utanverðu",
    "veggir að innanverðu": "Veggir að innanverðu",
    "súlur": "Súlur",
    "súlur og bitar": "Súlur og bitar",
}

# The declarations are printed under a native ``Steypuhulur:`` (concrete cover)
# heading. The heading is the property declaration; the exact element-class
# label then names the physical element class. ``Slitplata að ofan`` and
# ``Ásteypulag á stálplötur`` are layer thicknesses on the same sheets, not
# concrete cover, and are deliberately not in this whitelist.
_COVER_HEADING = "steypuhulur"
# The declaration list shares the heading's note column and sits immediately
# below it. These bounds keep an unrelated whitelisted-looking phrase elsewhere
# on the sheet (including the far-right sheet metadata/revision column) out.
# The block starts at the heading's left edge (the declaration column) and
# extends only across that declaration's value width. A wider rectangle was
# found to consume unrelated numbers printed to the left of the note, including
# an untagged level, so the left edge is authoritative and the right allowance
# is tight enough to exclude the far-right metadata/revision column.
_COVER_BLOCK_LEFT_SLACK_PT = 2.0
_COVER_BLOCK_VALUE_FRACTION = 0.05
_COVER_BLOCK_Y_FRACTION = 0.10
_COVER_HEADING_MAX_X_FRACTION = 0.82
_COVER_LABEL_PATTERN = "|".join(
    r"\s+".join(re.escape(part) for part in key.split())
    for key in sorted(_COVER_ELEMENT_LABELS, key=len, reverse=True)
)
# A declaration is ``<known label>: <value> [mm]`` or the same line without the
# colon (the real sheets print some declarations either way). A colon-less line
# is only a declaration candidate when its remainder starts with a digit, so a
# prose sentence that merely begins with the label is not quarantined as one.
_COVER_PREFIX_RE = re.compile(
    rf"^\s*(?P<label>{_COVER_LABEL_PATTERN})\s*(?P<sep>:?)\s*"
    rf"(?P<rest>.*?)\s*$",
    re.IGNORECASE,
)
_COVER_VALUE_RE = re.compile(
    r"^(?P<value>\d{1,4})\s*(?P<unit>mm)?$", re.IGNORECASE
)
_COVER_MIN_MM = 10
_COVER_MAX_MM = 100


def _fold_label(value: str | None) -> str:
    return " ".join((value or "").casefold().split())


def _cover_observation(
    *,
    label: str,
    declaration: Mapping[str, Any],
    page_uid: str,
    source_identifier: str | None,
    quarantined: bool,
    reason: str | None,
) -> DimensionObservation:
    value = (
        float(declaration["value"])
        if declaration.get("value") is not None
        else 0.0
    )
    unit = (
        "mm"
        if declaration.get("value") is not None and declaration.get("unit_ok")
        else ""
    )
    family = "length" if unit else "ambiguous"
    cx, cy = float(declaration["cx"]), float(declaration["cy"])
    text = str(declaration["text"])
    if quarantined:
        evidence = (
            f"{text} at ({cx:.0f}, {cy:.0f}) pt — {reason}; "
            "preserved but not compared"
        )
    else:
        evidence = (
            f"{text} at ({cx:.0f}, {cy:.0f}) pt — {label} concrete cover, "
            "explicit mm; orientation/datum not applicable"
        )
    return DimensionObservation(
        page_uid=page_uid,
        source_identifier=source_identifier,
        raw_value=text,
        value=value,
        unit=unit,
        family=family,
        direction=DIM_DIRECTION_NOT_APPLICABLE,
        element_identifier=label,
        property_name="concrete_cover",
        pdf_x=cx,
        pdf_y=cy,
        evidence_text=evidence,
        basis=DIM_BASIS_NATIVE_SPECIFICATION,
        validation_status=VALID_QUARANTINED if quarantined else VALID_OK,
        unit_basis=("explicit" if unit else None),
        validation_note=reason if quarantined else None,
    )


def _cover_headings(
    spans: Sequence[Any], width: float, height: float
) -> list[tuple[float, float, float]]:
    """Locate the native ``Steypuhulur:`` headings that declare cover.

    A heading in the bottom-right title block or in the far-right sheet
    metadata/revision column is not an engineering cover note. The heading
    itself is the property declaration; a whitelisted label without it is never
    admitted.
    """
    tb_x, tb_y = _title_block_region(width, height)
    out: list[tuple[float, float, float]] = []
    for s in spans:
        if not _has_coords(s):
            continue
        if _fold_label(s["text"]).strip().rstrip(":") != _COVER_HEADING:
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        if cx > tb_x and cy > tb_y:
            continue
        if width > 0 and cx > _COVER_HEADING_MAX_X_FRACTION * width:
            continue
        out.append((float(s["x0"]), float(s["x1"]), cy))
    return out


def _specification_note_observations(
    spans: Sequence[Any],
    width: float,
    height: float,
    page_uid: str,
    source_identifier: str | None,
) -> tuple[list[DimensionObservation], set[int]]:
    """Read explicit element-class concrete-cover declarations from native text.

    A declaration is admitted only inside the native ``Steypuhulur:`` note block:
    the declaration column (heading left edge) and its value width, immediately
    below the heading. Every span in that block is consumed, so a split
    label/value line can never be re-read by the ordinary dimension path as a
    fabricated grid span. Numbers printed to the left of the note column, and the
    far-right metadata/revision column, are outside the block. Returns the
    observations plus the ids of the consumed spans.
    """
    if width <= 0 or height <= 0:
        return [], set()
    headings = _cover_headings(spans, width, height)
    if not headings:
        return [], set()
    y_tol = _COVER_BLOCK_Y_FRACTION * height
    value_width = _COVER_BLOCK_VALUE_FRACTION * width
    block_ids: set[int] = set()
    for s in spans:
        if not _has_coords(s):
            continue
        sx = float(s["x0"])
        sy = (float(s["y0"]) + float(s["y1"])) / 2.0
        for hx0, hx1, hy in headings:
            if (
                hx0 - _COVER_BLOCK_LEFT_SLACK_PT <= sx < hx1 + value_width
                and hy - 2.0 <= sy <= hy + y_tol
            ):
                block_ids.add(id(s))
                break
    if not block_ids:
        return [], set()
    consumed: set[int] = set(block_ids)
    by_label: dict[str, list[dict[str, Any]]] = {}
    for s in spans:
        if id(s) not in block_ids:
            continue
        text = (s["text"] or "").strip()
        if not text:
            continue
        prefix = _COVER_PREFIX_RE.match(text)
        if prefix is None:
            continue
        label = _COVER_ELEMENT_LABELS.get(_fold_label(prefix.group("label")))
        if label is None:
            continue
        rest = (prefix.group("rest") or "").strip()
        has_colon = bool(prefix.group("sep"))
        if not rest:
            # A bare label ("Súlur:") is consumed but is not a declaration.
            continue
        if not has_colon and not rest[:1].isdigit():
            # A prose line that merely starts with a whitelisted label is not a
            # declaration candidate. It is consumed but not guessed.
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        value: int | None = None
        unit_ok = False
        reason: str | None = None
        value_match = _COVER_VALUE_RE.match(rest)
        if value_match is None:
            reason = (
                "cover declaration is not a single numeric value with an "
                "explicit millimetre unit"
            )
        else:
            value = int(value_match.group("value"))
            unit_ok = bool(value_match.group("unit"))
            if not unit_ok:
                reason = "cover declaration lacks an explicit millimetre unit"
            elif not (_COVER_MIN_MM <= value <= _COVER_MAX_MM):
                reason = (
                    f"cover value {value} mm is outside the defensible "
                    f"{_COVER_MIN_MM}-{_COVER_MAX_MM} mm range"
                )
        by_label.setdefault(label, []).append(
            {
                "value": value,
                "unit_ok": unit_ok,
                "reason": reason,
                "text": text,
                "cx": cx,
                "cy": cy,
            }
        )

    out: list[DimensionObservation] = []
    emitted: set[tuple[str, str | None, str | None]] = set()

    def emit(label: str, item: Mapping[str, Any], *, reason: str | None) -> None:
        key = (label, str(item.get("value")), reason)
        if key in emitted:
            return
        emitted.add(key)
        out.append(
            _cover_observation(
                label=label,
                declaration=item,
                page_uid=page_uid,
                source_identifier=source_identifier,
                quarantined=reason is not None,
                reason=reason,
            )
        )

    for label in sorted(by_label):
        items = sorted(
            by_label[label], key=lambda c: (c["cy"], c["cx"], c["text"])
        )
        invalid = [c for c in items if c["reason"] is not None]
        valid = [c for c in items if c["reason"] is None]
        values = sorted({int(c["value"]) for c in valid})
        if invalid:
            # Fail closed: an invalid/ambiguous declaration for the same element
            # class makes the page's cover value undecidable.
            for item in items:
                reason = item["reason"] or (
                    "the same element class has another invalid or conflicting "
                    "cover declaration on this page"
                )
                emit(label, item, reason=reason)
            continue
        if len(values) > 1:
            all_values = ", ".join(f"{v} mm" for v in values)
            reason = (
                "conflicting cover declarations on the same page: " + all_values
            )
            for item in items:
                emit(label, item, reason=reason)
            continue
        if valid:
            emit(label, valid[0], reason=None)

    out.sort(key=lambda o: (o.element_identifier or "", o.pdf_y, o.pdf_x, o.raw_value))
    return out, consumed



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
    # Marker glyph boxes (section/detail bubble numerals) are excluded from the
    # axis candidates: such a glyph is a reference marker, never a grid axis.
    marker_boxes = [
        (float(m["x0"]), float(m["y0"]), float(m["x1"]), float(m["y1"]))
        for m in db.conn.execute(
            "SELECT x0, y0, x1, y1 FROM markers WHERE page_uid = ?", (page_uid,)
        ).fetchall()
        if all(m[k] is not None for k in ("x0", "y0", "x1", "y1"))
    ]
    vertical, horizontal = _axis_labels(spans, width, height, marker_boxes=marker_boxes)
    tb_x, tb_y = _title_block_region(width, height)
    # One datum lookup per page (never one SQL query per printed level).
    project_datum = _page_project_datum(db, run_id, page_uid)
    out: list[DimensionObservation] = []
    specification, specification_spans = _specification_note_observations(
        spans, width, height, page_uid, source_identifier
    )
    out.extend(specification)
    seen: set[tuple[float, float, str]] = set()
    for s in spans:
        if id(s) in specification_spans:
            # Already read as an explicit element-class specification note; the
            # ordinary dimension path must not reinterpret the same text.
            continue
        if not _has_coords(s):
            continue
        text = (s["text"] or "").strip()
        if not text:
            continue
        level = classify_level_text(text) if len(text) <= 24 else None
        if level is None and len(text) > 16:
            continue
        cx = (float(s["x0"]) + float(s["x1"])) / 2.0
        cy = (float(s["y0"]) + float(s["y1"])) / 2.0
        if cx > tb_x and cy > tb_y:
            continue  # title block / scale field, not a drawing reading

        if level is not None:
            # A tagged level carries its own identity, so it does not need a grid
            # span. It is admitted only with a declared project datum; otherwise it
            # is preserved but cannot be compared.
            datum = project_datum
            key = (round(cx, 1), round(cy, 1), text)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                DimensionObservation(
                    page_uid=page_uid,
                    source_identifier=source_identifier,
                    raw_value=text,
                    value=level.value_mm,
                    unit="mm",
                    family="level",
                    direction=DIM_DIRECTION_LEVEL,
                    element_identifier=level.element_identifier,
                    property_name="level",
                    pdf_x=cx,
                    pdf_y=cy,
                    evidence_text=(
                        f"{text} at ({cx:.0f}, {cy:.0f}) pt — level "
                        f"{level.element_identifier} on datum {datum or 'unresolved'}"
                    ),
                    basis=DIM_BASIS_NATIVE_LEVEL,
                    unit_basis=level.unit_basis,
                    datum=datum,
                )
            )
            continue

        untagged_level = classify_untagged_level_text(text)
        if untagged_level is not None:
            # A bare signed level without a tag has no property identity. Preserve
            # it as a located, explicitly incomparable reading; never let the
            # ordinary dimension path bind it to a grid span.
            key = (round(cx, 1), round(cy, 1), text)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                DimensionObservation(
                    page_uid=page_uid,
                    source_identifier=source_identifier,
                    raw_value=text,
                    value=untagged_level.value_mm,
                    unit="mm",
                    family="level",
                    direction=DIM_DIRECTION_LEVEL,
                    element_identifier=None,
                    property_name="level",
                    pdf_x=cx,
                    pdf_y=cy,
                    evidence_text=(
                        f"{text} at ({cx:.0f}, {cy:.0f}) pt — untagged level on datum "
                        f"{project_datum or 'unresolved'}; no level identity, not compared"
                    ),
                    basis=DIM_BASIS_NATIVE_LEVEL,
                    unit_basis=untagged_level.unit_basis,
                    datum=project_datum,
                )
            )
            continue

        classified = classify_dimension_text(text)
        if classified.kind == "invalid":
            continue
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
    out.extend(_tagged_chain_dimensions(db, run_id, page_uid, source_identifier))
    return out


def _tagged_chain_dimensions(
    db: Any,
    run_id: str,
    page_uid: str,
    source_identifier: str | None = None,
    *,
    include_ocr: bool = False,
    view_by_chain_key: Mapping[str, str] | None = None,
) -> tuple[DimensionObservation, ...]:
    """Comparison-ready readings from persisted, geometrically bound chains.

    This is a value adapter over persisted deterministic evidence, not a second
    extractor: the detection and admission decision were made and persisted at
    index time by :mod:`bim_engine.tagged_dimensions`. A row marked quarantined is
    preserved as an observation but never becomes comparable.

    ``include_ocr`` defaults to ``False`` so the ordinary V2/native drawing model
    remains exactly native-equivalent. The Offline Core 1R V1 comparison adapter
    explicitly opts in; an OCR-origin chain is then projected with the distinct
    ``DIM_BASIS_OCR_CORROBORATED_CHAIN`` basis and is never labelled as a fully
    native text reading.

    ``view_by_chain_key`` is the additive CORE 3A projection: when a caller has
    independently established that exact persisted chains belong to distinct,
    unambiguous drawing views, the same rows are grouped per view instead of per
    page. Without it every reading stays page-level and the historical same-page
    quarantine/refusal is unchanged.
    """
    import json

    try:
        rows = db.conn.execute(
            """
            SELECT * FROM dimension_chains
            WHERE run_id = ? AND page_uid = ?
            ORDER BY element_mark, property_name, chain_key
            """,
            (run_id, page_uid),
        ).fetchall()
    except Exception:  # pre-v10 database: no chained evidence exists
        return ()
    grouped: dict[tuple, list[dict[str, Any]]] = {}
    for row in rows:
        try:
            footprint = json.loads(row["footprint_json"])
            chain = json.loads(row["chain_json"])
            leader = json.loads(row["leader_json"]) if row["leader_json"] else None
            tag_bbox = json.loads(row["tag_bbox_json"]) if row["tag_bbox_json"] else None
            value = float(row["value"])
            direction = str(row["direction"])
            if str(row["extractor_version"]) != TAGGED_DIMENSION_EXTRACTOR_VERSION:
                continue
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
        compatible, _reason = chain_evidence_compatibility(chain)
        if not compatible:
            # A chain from an older evidence-admission interpretation is kept
            # in the database for history, but it is not a current observation.
            # In particular a legacy row labelled native without explicit
            # component provenance is never inferred to be fully native.
            continue
        chain_key = str(row["chain_key"] or "") if "chain_key" in row.keys() else ""
        view_key = (
            view_by_chain_key.get(chain_key)
            if view_by_chain_key is not None and chain_key
            else None
        )
        evidence_origin = str(chain.get("evidence_origin") or "").strip().lower()
        if evidence_origin not in ("native", "ocr"):
            continue
        if evidence_origin == "ocr" and not include_ocr:
            continue
        component_provenance = chain_component_provenance(chain) or {}
        try:
            boundaries = [float(v) for v in chain["boundaries"]]
            if len(boundaries) >= 4:
                # Historical 1.0.0 chains stored four boundaries; the middle
                # pair brackets the bounded segment.
                span = (boundaries[1], boundaries[2])
            elif len(boundaries) == 2:
                span = (boundaries[0], boundaries[1])
            else:
                raise ValueError("unsupported chain boundary count")
            # ``direction`` is the displayed engineering orientation. The
            # persisted boundary/dimension-line coordinates are stored-frame, so
            # locate the anchor with the chain's stored axis. Legacy chains have
            # no marker and predate rotation support, so their displayed and
            # stored axes are the same.
            if direction not in (DIM_DIRECTION_HORIZONTAL, DIM_DIRECTION_VERTICAL):
                px = py = None
            else:
                stored_axis = str(chain.get("stored_orientation") or "").upper()
                if stored_axis not in ("H", "V"):
                    stored_axis = (
                        "H" if direction == DIM_DIRECTION_HORIZONTAL else "V"
                    )
                if stored_axis == "H":
                    px = (span[0] + span[1]) / 2.0
                    py = float(chain["dimension_line"])
                else:
                    px = float(chain["dimension_line"])
                    py = (span[0] + span[1]) / 2.0
        except (KeyError, IndexError, TypeError, ValueError):
            px = py = None
        if px is None or py is None:
            # The persisted chain has no usable dimension-line anchor; keep the
            # row as source evidence but do not invent an observation location.
            continue
        mark = str(row["element_mark"])
        key = (
            view_key or "",
            mark,
            str(row["property_name"]),
            direction,
            str(row["unit"]),
        )
        grouped.setdefault(key, []).append(
            {
                # Test/legacy adapters may supply an already-validated row
                # without the newer column; the identity is then absent and
                # the read-side check fails closed rather than guessing.
                "chain_key": chain_key,
                "view_key": view_key,
                "value": value,
                "direction": direction,
                "mark": mark,
                "property_name": str(row["property_name"]),
                "unit": str(row["unit"]),
                "unit_basis": row["unit_basis"],
                "validation_status": str(row["validation_status"]),
                "validation_note": row["validation_note"],
                "element_type": str(row["element_type"]),
                "px": px,
                "py": py,
                "footprint": footprint,
                "chain": chain,
                "leader": leader,
                "tag_bbox": tag_bbox,
                "scale": row["scale"],
                "extractor_version": row["extractor_version"],
                "evidence_text": str(row["evidence_text"]),
                "element_class_evidence": chain.get("element_class_evidence"),
                "element_class_basis": chain.get("element_class_basis"),
                "geometry_provenance": chain.get("geometry_provenance"),
                "candidate_stage": chain.get("candidate_stage"),
                "alternatives": chain.get("alternatives") or [],
                "evidence_origin": evidence_origin,
                "evidence_admission_version": chain.get(
                    "evidence_admission_version"
                ),
                "comparison_context_origin": chain.get(
                    "comparison_context_origin"
                ),
                "component_provenance": component_provenance,
                "ocr_provenance": chain.get("ocr_provenance"),
            }
        )

    out: list[DimensionObservation] = []
    for key in sorted(grouped):
        grouped_occurrences = grouped[key]
        # Repeated occurrences of the same marked element/property on one sheet
        # (for example two S2 columns) corroborate one reading; they are not
        # independent subjects and must not inflate pairwise comparison counts.
        # If the same page carries *different* values for one mark/property, the
        # disagreement is preserved but quarantined: a cross-sheet comparison
        # must not silently choose one of the two values.
        by_value: dict[float, list[dict[str, Any]]] = {}
        for occurrence in grouped_occurrences:
            by_value.setdefault(round(float(occurrence["value"]), 3), []).append(
                occurrence
            )
        same_page_disagreement = len(by_value) > 1
        for value in sorted(by_value):
            occurrences = by_value[value]
            first = occurrences[0]
            origins = {str(o["evidence_origin"]) for o in occurrences}
            # Native text is authoritative. If the same subject/value is visible
            # both natively and through OCR, the observation keeps the native
            # basis so it cannot be double-counted as a second reading.
            origin = "ocr" if origins == {"ocr"} else "native"
            ocr_occurrence = next(
                (o for o in occurrences if o["evidence_origin"] == "ocr"), None
            )
            evidence_geometry = {
                # The durable identity of the exact chain this reading consumed.
                # It is additive provenance for the read-side freshness check;
                # it is not a new evidence store.
                "chain_key": first["chain_key"],
                "view_key": first.get("view_key"),
                "element_mark": first["mark"],
                "element_type": first["element_type"],
                "footprint": first["footprint"],
                "chain": first["chain"],
                "leader": first["leader"],
                "tag_bbox": first["tag_bbox"],
                "scale": first["scale"],
                "extractor_version": first["extractor_version"],
                "evidence_admission_version": first[
                    "evidence_admission_version"
                ],
                "element_class_evidence": first["element_class_evidence"],
                "element_class_basis": first["element_class_basis"],
                "candidate_stage": first["candidate_stage"],
                "alternatives": first["alternatives"],
                "geometry_provenance": first["geometry_provenance"],
                "evidence_origins": sorted(origins),
                "comparison_context_origins": sorted(
                    {
                        str(o.get("comparison_context_origin") or "unknown")
                        for o in occurrences
                    }
                ),
                "component_provenance": first["component_provenance"],
                "ocr_provenance": (
                    ocr_occurrence["ocr_provenance"] if ocr_occurrence else None
                ),
                "occurrence_count": len(occurrences),
                "occurrences": [
                    {
                        "chain_key": o["chain_key"],
                        "footprint": o["footprint"],
                        "chain": o["chain"],
                        "leader": o["leader"],
                        "tag_bbox": o["tag_bbox"],
                        "evidence_origin": o["evidence_origin"],
                    }
                    for o in occurrences
                ],
            }
            evidence_text = " | ".join(
                dict.fromkeys(o["evidence_text"] for o in occurrences)
            )
            status = first["validation_status"]
            note = first["validation_note"]
            if any(
                o["validation_status"] == VALID_QUARANTINED for o in occurrences
            ):
                status = VALID_QUARANTINED
            # Fail closed for an OCR-involved chain unless the *whole* comparison
            # context was independently native. A legacy OCR chain without an
            # explicit context record cannot prove that its mark/class/unit/scale
            # were native, so it is preserved but not compared.
            context_origins = {
                str(o.get("comparison_context_origin") or "")
                for o in occurrences
                if str(o.get("evidence_origin")) == "ocr"
            }
            ocr_context_is_native = all(
                chain_context_is_native(o.get("chain"))
                for o in occurrences
                if str(o.get("evidence_origin")) == "ocr"
            )
            if origin == "ocr" and (
                context_origins != {"native"} or not ocr_context_is_native
            ):
                status = VALID_QUARANTINED
                if not note:
                    note = (
                        "the OCR-assisted chain does not carry an explicit "
                        "native-only comparison-context record; it is preserved "
                        "but not admitted to comparison"
                    )
            if same_page_disagreement:
                status = VALID_QUARANTINED
                values = ", ".join(f"{v:g}" for v in sorted(by_value))
                scope_label = (
                    "same-view" if first.get("view_key") else "same-page"
                )
                note = (
                    f"{scope_label} occurrences of {first['mark']} "
                    f"{first['property_name']} disagree ({values} {first['unit']}); "
                    "refused for cross-sheet comparison"
                )
                evidence_text = (
                    f"{evidence_text} | {scope_label.upper()} DISAGREEMENT: {values} "
                    f"{first['unit']} for {first['mark']} {first['property_name']}"
                )
            out.append(
                DimensionObservation(
                    page_uid=page_uid,
                    source_identifier=source_identifier,
                    raw_value=f"{first['value']:g}",
                    value=float(first["value"]),
                    unit=first["unit"],
                    family="length",
                    direction=first["direction"],
                    element_identifier=f"COLUMN TYPE {first['mark']}",
                    property_name=first["property_name"],
                    pdf_x=float(first["px"]),
                    pdf_y=float(first["py"]),
                    evidence_text=evidence_text,
                    basis=(
                        DIM_BASIS_OCR_CORROBORATED_CHAIN
                        if origin == "ocr"
                        else DIM_BASIS_NATIVE_TAGGED_CHAIN
                    ),
                    validation_status=status,
                    unit_basis=first["unit_basis"],
                    validation_note=note,
                    element_type=first["element_type"],
                    view_key=first.get("view_key"),
                    matching_basis=(
                        "explicit_element_mark+closed_footprint+"
                        "dual_axis_dimension_segments+separate_leader"
                        f"|element_class={first['element_class_basis'] or 'unverified'}"
                    ),
                    evidence_geometry=evidence_geometry,
                )
            )
    return tuple(out)


def native_tagged_dimension_observations(
    db: Any,
    run_id: str,
    page_uid: str,
    source_identifier: str | None = None,
    *,
    include_ocr: bool = False,
    view_by_chain_key: Mapping[str, str] | None = None,
) -> tuple[DimensionObservation, ...]:
    """Public value adapter over the existing persisted tagged-chain evidence.

    Stage 4B-2's V1 integration uses this instead of re-parsing a PDF. The
    admission decision was already made at index time by
    :mod:`bim_engine.tagged_dimensions`; this function only projects those rows
    into the same ``DimensionObservation`` shape the existing
    :func:`compare_dimension_pairs` already consumes.

    ``include_ocr=True`` is the Offline Core 1R V1 opt-in. It projects only
    chains whose printed number was recovered by local OCR *and* that passed
    every independent native geometric gate; those keep the distinct OCR basis.

    ``view_by_chain_key`` is the additive CORE 3A view projection. It maps an
    exact persisted ``chain_key`` to an independently established view key; the
    rows are then grouped per view (so two distinct views on one sheet are not
    collapsed into a same-page ambiguity). A chain absent from the mapping stays
    page-level and is never view-inferred.
    """

    return _tagged_chain_dimensions(
        db,
        run_id,
        page_uid,
        source_identifier,
        include_ocr=include_ocr,
        view_by_chain_key=view_by_chain_key,
    )


# ---------------------------------------------------------------------------
# Canonical localized (model) dimension adapter
# ---------------------------------------------------------------------------
#
# A trusted, source-bound *localized* model observation may contribute a
# dimension to the deterministic comparison, but only when every necessary
# condition holds (mission E-1). The adapter is deliberately strict and
# fail-closed: anything it cannot establish deterministically is refused and the
# observation is preserved (as canonical evidence) rather than turned into a
# comparison-ready dimension. It introduces no second parser and no second
# comparison: it reuses ``classify_dimension_text`` and the shared unit
# normalisation, and produces the *same* ``DimensionObservation`` the native
# extractor produces (only ``basis`` differs).

#: Version of the canonical localized-dimension adapter (a behavioural change is
#: a new version). ``1.1.0`` adds the deterministic **binding-evidence** check:
#: a model-proposed ``element_identifier`` is admitted only when it is verified
#: against the located grid-axis labels of the same acquisition
#: (:mod:`bim_engine.v2_element_binding`), never merely declared. The schema
#: alignment correction (``V2_REGION_READ_PROMPT_VERSION`` 3.3.0) deliberately does
#: **not** add a ``target_identifier`` -> element mapping: that field means a
#: cross-drawing reference and a span used there is a schema misuse that must fail
#: closed (the reading is classified ``unverified_target_reference`` and refused),
#: never be silently re-read as the measured element. ``1.2.0`` adds
#: **source-grounded span reconstruction**: when the model's element field is absent
#: or a grid-shaped-but-inconsistent declaration (e.g. the live ``GRID 1 - B``,
#: which mixes the section-marker numeral ``1`` with axis ``A``), the adapter
#: reconstructs the measured span from the located labels alone (unambiguous
#: immediate same-family bracket only) instead of losing the reading. The declared
#: field is never silently *replaced* with the expected identifier, and a recognised
#: but geometry-inconsistent declaration still fails closed. ``1.3.0`` adds the
#: Offline Core 1R-D persisted-evidence gate: a tagged chain must carry the
#: current ``evidence_admission_version`` and complete per-component provenance,
#: and a legacy row labelled native is never inferred to be fully native.
DIMENSION_ADAPTER_VERSION = "1.3.0"

#: Validation statuses under which a *model* localized reading may be trusted.
#: Mirrors ``drawing_model._OBSERVATION_TRUSTED`` (the single trust authority);
#: kept local so this module does not import the drawing model (no cycle).
_MODEL_LOCALIZED_TRUSTED = frozenset(
    {VALID_OK, VALID_APPROXIMATE, VALID_SHORT_LABEL_SUPPORTED}
)

#: The render regime of a genuine localized crop. It must match
#: ``v2_localized_inspection.LOCALIZED_RENDER_KIND``; only a bounded
#: high-resolution crop (never a whole-page overview) can support a trusted short
#: numeric dimension.
_LOCALIZED_RENDER_KIND = "region"

#: "GRID A-B" / "A-B": an engine-recognised grid-span element label. The single
#: source of this convention (shared with the visual binding verifier) is
#: :func:`bim_engine.v2_element_binding.direction_for_element`; it canonicalises a
#: bare ``A-B`` to ``GRID A-B`` only when both tokens are a single axis letter or a
#: single axis digit, so an arbitrary "A-B"-shaped label is never fabricated into a
#: grid span.
direction_for_element = _direction_for_element


def general_annotation_dimensions(
    db: Any,
    run_id: str,
    page_uid: str,
    source_identifier: str | None = None,
) -> tuple[DimensionObservation, ...]:
    """Project admitted general printed-dimension annotations into observations.

    This is a *value adapter* over persisted deterministic evidence, not a second
    extractor and not a second comparator. Only a row that is:

    * ``status == "supported"`` (real line + termination geometry + an agreeing
      declared scale),
    * on an ordinary drawing sheet (never a schedule/notes sheet), and
    * associated with a standalone printed element mark by
      :mod:`bim_engine.dimension_annotations`

    becomes comparable. The mark association is a deterministic geometric
    inference, not proof that the dimension is a property of a physical instance;
    the resulting comparison is deliberately type-level and advisory.
    """
    import json

    try:
        rows = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "ORDER BY orientation, text_bbox_json, annotation_key",
            (run_id, page_uid),
        ).fetchall()
    except Exception:  # pre-v12 database: no general annotation layer
        return ()
    out: list[DimensionObservation] = []
    for row in rows:
        try:
            if str(row["status"] or "") != "supported":
                continue
            if not int(row["scale_agreement"] or 0):
                continue
            evidence = json.loads(row["evidence_json"] or "{}")
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(evidence, dict):
            continue
        if str(evidence.get("page_role") or "drawing") != "drawing":
            continue
        mark_association = evidence.get("mark_association")
        if not isinstance(mark_association, dict):
            continue
        if str(mark_association.get("status") or "") != "associated":
            continue
        mark = str(mark_association.get("mark") or "").strip().upper()
        subject_identifier = str(
            mark_association.get("subject_identifier") or ""
        ).strip()
        if not mark or not subject_identifier:
            continue
        # ``orientation`` is the engineering orientation on the displayed
        # sheet; ``coordinate_orientation`` (recorded with the evidence) is the
        # stored-frame axis the coordinate columns use. Older rows have no
        # coordinate marker and used the same value for both.
        orientation = str(row["orientation"] or "").upper()
        if orientation not in ("H", "V"):
            continue
        coordinate_orientation = str(
            evidence.get("coordinate_orientation") or orientation
        ).upper()
        if coordinate_orientation not in ("H", "V"):
            coordinate_orientation = orientation
        try:
            text_bbox = [float(value) for value in json.loads(row["text_bbox_json"])]
            dimension_line = float(row["dimension_line"])
            boundary0 = float(row["boundary0"])
            boundary1 = float(row["boundary1"])
            value = float(row["printed_value"])
            span_pt = float(row["span_pt"]) if row["span_pt"] is not None else None
            scale = (
                int(row["declared_scale_denominator"])
                if row["declared_scale_denominator"] is not None
                else None
            )
            scale_error = (
                float(row["scale_error"]) if row["scale_error"] is not None else None
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
        if not (20.0 <= value <= 20000.0):
            continue
        direction = (
            DIM_DIRECTION_HORIZONTAL
            if orientation == "H"
            else DIM_DIRECTION_VERTICAL
        )
        if coordinate_orientation == "H":
            pdf_x = (boundary0 + boundary1) / 2.0
            pdf_y = dimension_line
        else:
            pdf_x = dimension_line
            pdf_y = (boundary0 + boundary1) / 2.0
        printed_unit = str(row["printed_unit"] or "").strip().lower()
        unit_status = str(row["unit_status"] or "")
        unit = (
            "mm"
            if printed_unit == "mm"
            or unit_status == "inferred_construction_mm_convention"
            else ""
        )
        family = "length" if unit else "unitless"
        property_name = str(
            mark_association.get("property_name") or "marked_element_extent"
        )
        association_kind = str(mark_association.get("kind") or "")
        if association_kind == "leader_bound_component_designation":
            # GENERALIZATION-4E correctness guard. A leader-bound material or
            # profile designation is a *local type-level* identity, not a
            # component instance key: ``Flatstál t=6mm`` and ``RHS 70x70x4``
            # may name many unrelated components in different views. Matching
            # that label alone must never create a comparison. The stage-E
            # evidence remains available to the stage-F correspondence layer,
            # which requires an explicit printed callout and one target
            # component instance. This adapter therefore does not emit a
            # comparison observation for it.
            continue
        member_profile = association_kind == "member_profile_designation"
        mark_bbox = mark_association.get("mark_bbox")
        out.append(
            DimensionObservation(
                page_uid=page_uid,
                source_identifier=source_identifier,
                raw_value=str(row["printed_text"] or "").strip(),
                value=value,
                unit=unit,
                family=family,
                direction=direction,
                element_identifier=f"TYPELEVEL:{mark}",
                property_name=property_name,
                pdf_x=pdf_x,
                pdf_y=pdf_y,
                evidence_text=(
                    f"{str(row['printed_text'] or '').strip()} at "
                    f"({pdf_x:.1f}, {pdf_y:.1f}) pt, printed mark {mark} "
                    f"(annotation {str(row['annotation_key'] or '')[:12]})"
                ),
                basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
                unit_basis=f"annotation_{str(row['unit_status'] or 'unresolved')}",
                element_type=(
                    "profiled_member" if member_profile else "marked_element"
                ),
                evidence_geometry={
                    "kind": "general_dimension_annotation",
                    "annotation_key": str(row["annotation_key"] or ""),
                    "annotation_extractor_version": str(
                        row["extractor_version"] or ""
                    ),
                    "text_bbox": text_bbox,
                    "dimension_line": dimension_line,
                    "boundaries": [boundary0, boundary1],
                    "span_pt": span_pt,
                    "declared_scale": scale,
                    "scale_error": scale_error,
                    "view_key": row["view_key"],
                    "mark": mark,
                    "mark_bbox": mark_bbox,
                    "association_distance_pt": mark_association.get(
                        "distance_pt"
                    ),
                    "association_tolerance_pt": mark_association.get(
                        "tolerance_pt"
                    ),
                    "association_kind": mark_association.get("kind"),
                    "association_perpendicular_offset_pt": (
                        mark_association.get("perpendicular_offset_pt")
                    ),
                    "association_long_axis": mark_association.get("long_axis"),
                    "association_footprint_aspect": mark_association.get(
                        "footprint_aspect"
                    ),
                },
                matching_basis=(
                    "member_profile_designation+dimension_line_association"
                    if member_profile
                    else "printed_element_mark+dimension_line_association"
                ),
                # The persisted view assignment is part of the reading's
                # evidence. CORE-Q5 uses it to scope a cross-drawing subject to
                # the referenced view; it never changes the page-level subject.
                view_key=str(row["view_key"]) if row["view_key"] else None,
            )
        )
    return tuple(out)


def _obs_field(obs: Any, name: str, default: Any = None) -> Any:
    """Read a canonical-observation field from an object or a mapping."""
    if isinstance(obs, Mapping):
        return obs.get(name, default)
    return getattr(obs, name, default)


def _obs_float(obs: Any, name: str) -> float | None:
    return _float_or_none(_obs_field(obs, name))


def _acquisition_complete(acquisition: Any) -> bool:
    return isinstance(acquisition, Mapping) and bool(acquisition)


def _within_localized_crop(x: float, y: float, acquisition: Mapping) -> bool:
    """True when a reading's source coordinate lies inside the crop that was sent.

    A localized reading mapped *outside* the requested source region is not
    localized evidence of that region, so it is refused (fail closed).
    """
    try:
        x0 = float(acquisition.get("crop_x0"))
        y0 = float(acquisition.get("crop_y0"))
        x1 = float(acquisition.get("crop_x1"))
        y1 = float(acquisition.get("crop_y1"))
    except (TypeError, ValueError):
        return False
    tol = 1.0
    return (x0 - tol) <= x <= (x1 + tol) and (y0 - tol) <= y <= (y1 + tol)


@dataclass(frozen=True)
class DimensionAdmission:
    """The outcome of admitting one canonical observation as a dimension.

    ``reason`` is a machine-readable, deterministic decision code (the *first*
    condition that failed), so the pipeline can distinguish — without logging any
    confidential payload — "observation received", "coordinate/containment passed",
    "value parsed", "unit established", "element binding refused" and
    "comparison-ready admitted". ``binding`` carries the binding-verification
    decision when a binding was attempted.
    """

    dimension: DimensionObservation | None
    reason: str
    binding: Any = None

    @property
    def admitted(self) -> bool:
        return self.dimension is not None


def _admit_dimension(
    obs: Any,
    *,
    page_uid: str | None = None,
    source_identifier: str | None = None,
    page_source_sha256: str | None = None,
    default_unit: str | None = None,
    context_labels: Sequence[ContextLabel] | None = None,
) -> DimensionAdmission:
    """Admit one observation as a comparison-ready dimension, with a reason.

    Every refusal returns a stable reason code. When ``context_labels`` is not
    ``None`` the model-proposed element must additionally be **verified** against
    the located grid-axis labels of the same acquisition
    (:func:`bim_engine.v2_element_binding.verify_span_binding`); when it is
    ``None`` the caller has explicitly opted out of binding verification (a
    low-level caller that has no acquisition context to check against).
    """
    if str(_obs_field(obs, "observation_type") or "") != OBS_DIMENSION:
        return DimensionAdmission(None, "not_a_dimension_observation")
    status = str(_obs_field(obs, "validation_status") or "")
    if status not in _MODEL_LOCALIZED_TRUSTED:
        return DimensionAdmission(None, "reading_not_trusted")
    # The canonical envelope authority quarantines on the structured evidence level
    # as well as the validation status; honour both so the adapter can never admit a
    # reading the shared evidence ladder classifies as quarantined/unsupported.
    if str(_obs_field(obs, "evidence_level") or "") == OBS_EVIDENCE_QUARANTINED:
        return DimensionAdmission(None, "evidence_quarantined")
    acquisition = _obs_field(obs, "acquisition")
    if not _acquisition_complete(acquisition):
        # No versioned acquisition provenance: the source cannot be bound.
        return DimensionAdmission(None, "no_acquisition_provenance")
    if str(acquisition.get("render_kind") or "").lower() != _LOCALIZED_RENDER_KIND:
        # Only a genuine bounded crop may yield a trusted short numeric dimension
        # (a whole-page overview is orientation only).
        return DimensionAdmission(None, "not_a_localized_crop")
    recorded_source = str(acquisition.get("source_content_fingerprint") or "")
    if (
        page_source_sha256 is None
        or not recorded_source
        or recorded_source != str(page_source_sha256)
    ):
        # Acquired from a different/superseded source revision — or the page's
        # current source could not be established — is not evidence about the
        # current source. Fail closed; never admit on a missing binding.
        return DimensionAdmission(None, "source_content_mismatch")

    pdf_x = _obs_float(obs, "pdf_x")
    pdf_y = _obs_float(obs, "pdf_y")
    if pdf_x is None or pdf_y is None:
        return DimensionAdmission(None, "no_source_coordinate")
    if not _within_localized_crop(pdf_x, pdf_y, acquisition):
        return DimensionAdmission(None, "coordinate_outside_crop")

    declared_text = str(_obs_field(obs, "element_identifier") or "")
    declaration = grid_span_declaration_state(declared_text)
    labels = (
        _labels_for_acquisition(context_labels, acquisition)
        if context_labels is not None
        else None
    )
    binding = None
    if declaration == DECL_RECOGNISED:
        element, direction = direction_for_element(declared_text)
    elif context_labels is None:
        # Explicit low-level opt-out (unit tests only): there is no acquisition
        # context to verify or reconstruct from, so a non-recognised element is
        # refused — production always supplies context labels and fails closed.
        return DimensionAdmission(None, "element_not_a_grid_span")
    else:
        # No usable declaration. Reconstruct the span from the located source
        # geometry only when the model itself asserted a grid span
        # (``inconsistent``: two valid axis tokens the strict single-family rule
        # rejects) or declared no element at all — and in either case only when it
        # did not put a span in the cross-reference field. A non-grid label
        # (e.g. "beam:B12") or a ``target_identifier`` is NEVER re-read as a grid
        # span from geometry.
        target_present = bool(str(_obs_field(obs, "target_identifier") or "").strip())
        reconstructable = (
            declaration in (DECL_INCONSISTENT, DECL_ABSENT) and not target_present
        )
        if not reconstructable:
            return DimensionAdmission(None, "element_not_a_grid_span")
        binding = reconstruct_span_binding(pdf_x, pdf_y, labels or ())
        if not binding.bound:
            if declaration == DECL_INCONSISTENT:
                # The model declared a span but the located geometry does not
                # establish one unambiguously: preserve, do not compare.
                return DimensionAdmission(None, "binding_not_supported", binding)
            return DimensionAdmission(None, "element_not_a_grid_span", binding)
        element, direction = binding.element, binding.direction
    if direction == DIM_DIRECTION_UNKNOWN or not element:
        # The element/direction cannot be established deterministically: preserve
        # the observation, do not compare it.
        return DimensionAdmission(None, "element_not_a_grid_span")

    text = str(_obs_field(obs, "text_seen") or "").strip()
    # Shared rule set: the native extractor ignores tokens longer than 16 chars;
    # mirror it so a pathological model token can never become an ``inf`` dimension.
    if not text or len(text) > 16:
        return DimensionAdmission(None, "text_missing_or_too_long")
    classified = classify_dimension_text(text)
    if classified.kind != "single" or classified.ambiguous:
        return DimensionAdmission(None, "not_a_single_measurement")
    quantity = classified.quantity
    if quantity is None:
        return DimensionAdmission(None, "value_not_parsed")
    # Shared rule set (identical to the native extractor and the model-dimension
    # validator): a bare single-digit token with no printed unit is a grid-bubble
    # label or a marker glyph, never a dimension. This is exactly what keeps the
    # fixture's unrelated nearby labels ("1", "A") out of the comparison.
    if not quantity.unit and len(re.sub(r"[^0-9]", "", text)) < 2:
        return DimensionAdmission(None, "bare_marker_token")

    declared_unit = str(_obs_field(obs, "unit") or "").strip().lower() or None
    # Shared rule set: the unit printed in the verbatim text always wins under the
    # shipped model contract, and a printed/declared disagreement is *quarantined*
    # rather than silently resolved — so the adapter refuses it too (the canonical
    # row is preserved; it is simply not comparison-ready).
    if quantity.unit and declared_unit and quantity.unit != declared_unit:
        return DimensionAdmission(None, "printed_declared_unit_disagreement")
    if quantity.unit:
        unit_source, unit_basis = quantity.unit, "explicit"
    elif declared_unit:
        unit_source, unit_basis = declared_unit, "model_declared"
    elif default_unit:
        unit_source, unit_basis = default_unit, "declared_default"
    else:
        # A bare number with no printed unit, no declared unit and no drawing-set
        # default cannot be interpreted: preserve, never guess.
        return DimensionAdmission(None, "unit_not_established")
    # Normalise the resolved unit before use so a caller-supplied default that is not
    # already lower-case (e.g. "MM") is handled identically to the printed/declared
    # paths, and can never raise from the shared unit table.
    unit_source = str(unit_source).strip().lower()
    # Only a length unit is comparable here (a scale ratio / non-length unit is not
    # a dimension). Probe the unit family with a small value so a large magnitude
    # never changes the decision.
    probe = parse_quantity(f"1 {unit_source}")
    if probe is None or probe.family != "length":
        return DimensionAdmission(None, "not_a_length_unit")
    base_value = to_base_value(Quantity(quantity.value, unit_source, "length"))
    if base_value is None:
        return DimensionAdmission(None, "non_length_value")

    # The model's declared element is only a proposal: verify it against the
    # located source geometry of the same acquisition before it becomes
    # comparison-ready. A value is never bound to GRID A-B merely because the
    # inspection task was named GRID A-B (or because the model said so). A span that
    # was *reconstructed* from geometry above is already source-grounded, so it is
    # not verified a second time.
    if declaration == DECL_RECOGNISED and context_labels is not None:
        binding = verify_span_binding(pdf_x, pdf_y, declared_text, labels or ())
        if not binding.bound:
            return DimensionAdmission(None, "binding_not_supported", binding)

    region_key = str(acquisition.get("region_key") or "")
    model_value_basis = str(
        _obs_field(obs, "normalized_value") or ""
    ).strip()
    binding_note = ""
    if binding is not None and binding.supporting:
        b = binding.supporting
        how = (
            "reconstructed from" if binding.basis == BASIS_RECONSTRUCTED
            else "verified against"
        )
        binding_note = (
            f"element binding {how} located grid labels "
            f"{b[0].token}({b[0].pdf_x:.0f},{b[0].pdf_y:.0f})/"
            f"{b[1].token}({b[1].pdf_x:.0f},{b[1].pdf_y:.0f})"
        )
    provenance = (
        f"{text} — model-localized reading of region {region_key or '?'} "
        f"(render_kind={_LOCALIZED_RENDER_KIND}); {DIM_BASIS_MODEL_LOCALIZED}; "
        "requires human verification (not an independently verified fact)"
    )
    if binding_note:
        provenance = f"{provenance}; {binding_note}"
    if model_value_basis and model_value_basis != text:
        # Keep any model-declared normalized value verbatim for provenance only.
        provenance = f"{provenance}; model normalized_value={model_value_basis}"
    resolved_page = page_uid if page_uid is not None else _obs_field(obs, "page_uid")
    resolved_source = (
        source_identifier
        if source_identifier is not None
        else _obs_field(obs, "source_identifier")
    )
    # Coerce to ``str`` so the deterministic ordering key (which includes the source
    # identifier) is always comparable, whatever a caller supplies.
    resolved_source = str(resolved_source) if resolved_source is not None else None
    dimension = DimensionObservation(
        page_uid=str(resolved_page or ""),
        source_identifier=resolved_source,
        raw_value=text,
        value=float(base_value),
        unit="mm",
        family="length",
        direction=direction,
        element_identifier=element,
        # The engine's own convention for a grid-span dimension (the native
        # extractor uses exactly this whenever an element is present). The model's
        # declared `property` is retained on the canonical observation as metadata
        # but is not used to key the comparison: a non-grid property has no
        # deterministically established direction and is refused above.
        property_name="span_length",
        pdf_x=float(pdf_x),
        pdf_y=float(pdf_y),
        evidence_text=provenance,
        basis=DIM_BASIS_MODEL_LOCALIZED,
        validation_status=status,
        unit_basis=unit_basis,
    )
    return DimensionAdmission(dimension, "comparison_ready_admitted", binding)


def _labels_for_acquisition(
    labels: Sequence[ContextLabel] | None, acquisition: Mapping
) -> tuple[ContextLabel, ...]:
    """The located labels from the **same acquisition** as the value (fail closed).

    A label without a recorded acquisition identity is never used to corroborate a
    binding (it cannot be shown to come from the pixels the model actually read).
    """
    key = acquisition_key(acquisition)
    if key is None:
        return ()
    return tuple(l for l in (labels or ()) if l.acquisition_key == key)


def canonical_dimension_from_observation(
    obs: Any,
    *,
    page_uid: str | None = None,
    source_identifier: str | None = None,
    page_source_sha256: str | None = None,
    default_unit: str | None = None,
    context_labels: Sequence[ContextLabel] | None = None,
) -> DimensionObservation | None:
    """Convert one canonical observation into a comparison-ready dimension.

    Returns a :class:`DimensionObservation` only when the observation is a
    dimension reading that is, simultaneously:

    * trusted (a validation status that may be trusted);
    * acquired from a genuine **localized crop** (``render_kind == "region"``) with
      a complete, versioned acquisition identity;
    * bound to the page's **current source content** (its recorded source-content
      fingerprint matches ``page_source_sha256``);
    * located **inside** the crop that was actually sent;
    * associated with a **specific engineering element** that resolves to a
      recognised grid span (so a direction is established deterministically);
    * a **single, valid, non-ambiguous** measurement with a length unit (printed,
      model-declared, or the drawing set's declared default);
    * when ``context_labels`` is supplied, **verified** against the located
      grid-axis labels of the same acquisition — a declared element is never
      accepted on its own.

    Otherwise it returns ``None``: the observation stays canonical evidence /
    a human-review candidate and never becomes a comparison-ready dimension. Use
    :func:`dimension_admission` for the machine-readable refusal reason.

    NOTE: ``context_labels=None`` is an explicit *low-level opt-out* from binding
    verification (used only by direct unit tests). Production must never use it:
    :func:`localized_dimension_observations` always supplies the acquisition's
    located labels (``require_binding_evidence=True``), so production fails closed.
    """
    return _admit_dimension(
        obs,
        page_uid=page_uid,
        source_identifier=source_identifier,
        page_source_sha256=page_source_sha256,
        default_unit=default_unit,
        context_labels=context_labels,
    ).dimension


def dimension_admission(
    obs: Any,
    *,
    page_uid: str | None = None,
    source_identifier: str | None = None,
    page_source_sha256: str | None = None,
    default_unit: str | None = None,
    context_labels: Sequence[ContextLabel] | None = None,
) -> DimensionAdmission:
    """The full admission decision (dimension + deterministic reason code)."""
    return _admit_dimension(
        obs,
        page_uid=page_uid,
        source_identifier=source_identifier,
        page_source_sha256=page_source_sha256,
        default_unit=default_unit,
        context_labels=context_labels,
    )


def localized_dimension_observations(
    observations: Any,
    *,
    page_uid: str | None = None,
    source_identifier: str | None = None,
    page_source_sha256: str | None = None,
    default_unit: str | None = None,
    require_binding_evidence: bool = True,
    decisions: list[DimensionAdmission] | None = None,
) -> tuple[DimensionObservation, ...]:
    """Every comparison-ready dimension among a page's canonical observations.

    Deterministically ordered so a replay yields the same list. One canonical
    observation yields at most one dimension, so two observations of the same
    acquisition can never be counted as two independent sources. ``page_uid`` and
    ``source_identifier`` are supplied by the caller because a canonical
    observation row carries its page only through the owning drawing.

    When ``require_binding_evidence`` is true (the production default), the
    model-proposed element of every candidate is verified against the located
    grid-axis labels of the *same* acquisition; a candidate whose binding cannot
    be supported by located source evidence is refused (an isolated number, a
    mis-bound element or missing evidence never becomes comparison-ready). Pass
    ``False`` only from a caller with no acquisition context (e.g. a focused unit
    test of the ordering rule).
    """
    observations = tuple(observations or ())
    context = (
        context_labels_from_observations(
            observations,
            trusted_statuses=_MODEL_LOCALIZED_TRUSTED,
            localized_render_kind=_LOCALIZED_RENDER_KIND,
            observation_field=_obs_field,
            observation_float=_obs_float,
        )
        if require_binding_evidence
        else None
    )
    out: list[DimensionObservation] = []
    for obs in observations:
        admission = dimension_admission(
            obs,
            page_uid=page_uid,
            source_identifier=source_identifier,
            page_source_sha256=page_source_sha256,
            default_unit=default_unit,
            context_labels=context,
        )
        if decisions is not None:
            decisions.append(admission)
        if admission.dimension is not None:
            out.append(admission.dimension)
    out.sort(
        key=lambda o: (
            o.page_uid, o.pdf_x, o.pdf_y, o.raw_value, o.unit or "", o.value,
            o.element_identifier or "", o.property_name or "", o.direction,
            o.source_identifier or "",
        )
    )
    return tuple(out)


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
    # A model-localized reading (including a reconstructed element) is *localized*
    # evidence, not verified text: it is never labelled with the strongest,
    # native-corroborated evidence level. (Finding-level authority is derived
    # independently; this keeps the embedded structured label honest too.)
    model_localized = o.basis == DIM_BASIS_MODEL_LOCALIZED
    # An OCR-assisted chain is *localized* evidence (a rendered crop + exact PDF
    # coordinates) whose metrics were corroborated by native geometry. It is not
    # a native-text reading, so it must never claim source-text corroboration.
    ocr_corroborated = o.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
    is_level = o.family == "level"
    return StructuredObservation(
        comparison_type=(
            COMPARISON_TYPE_ELEVATION if is_level else COMPARISON_TYPE_NUMERIC
        ),
        observed_label=label,
        page_uid=o.page_uid,
        source_identifier=o.source_identifier,
        element_identifier=o.element_identifier,
        property_name=o.property_name,
        unit=o.unit or None,
        datum=o.datum if is_level else None,
        pdf_x=o.pdf_x,
        pdf_y=o.pdf_y,
        image_evidence=o.basis,
        native_text_corroborated=not (model_localized or ocr_corroborated),
        evidence_level=(
            OBS_EVIDENCE_LOCALIZED
            if (model_localized or ocr_corroborated)
            else OBS_EVIDENCE_VERIFIED
        ),
        interpretation_confidence="high",
        verification_status=VALID_OK,
        comparison_group=None,
    )


def compare_dimension_pairs(
    observations: Sequence[DimensionObservation],
    *,
    connected_pairs: frozenset[frozenset[str]] | set[tuple[str, str]],
    tolerance_mm: float | None = None,
    same_page_view_pairs: (
        frozenset[frozenset[tuple[str, str]]]
        | set[frozenset[tuple[str, str]]]
        | None
    ) = None,
) -> DimensionAnalysis:
    """Compare comparable dimensions across *related* drawings only.

    Two observations are compared only when they share the same element,
    property and direction and their pages are related (an explicit
    relationship edge, or the same page set when no edge data exists). This is
    what prevents two unrelated building elements from being compared.

    ``same_page_view_pairs`` is the only additive exception: a caller that has
    independently established two distinct views on one page (and why they are
    comparable) may pass the exact ``(page_uid, view_key)`` pairs. A same-page
    pair is still refused unless both observations carry different view keys and
    their exact view pair is present. The default ``None`` preserves the
    historical same-page refusal.
    """
    analysis = DimensionAnalysis(observations=list(observations))
    allowed = _normalise_pairs(connected_pairs)
    allowed_view_pairs = _normalise_view_pairs(same_page_view_pairs)
    by_subject: dict[tuple[str, str, str], list[DimensionObservation]] = {}
    for o in observations:
        if not o.comparable():
            analysis.incomparable.append(o)
            continue
        by_subject.setdefault(dimension_subject(o), []).append(o)
    paired_ids: set[int] = set()
    refused_ids: set[int] = set()
    for _subject, group in sorted(by_subject.items()):
        group = sorted(group, key=lambda o: (o.page_uid, o.value, o.raw_value))
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a.page_uid == b.page_uid:
                    # Historical behaviour: two readings of one page are never
                    # independent corroboration. The only exception is an
                    # explicitly admitted distinct-view pair.
                    if not _same_page_view_pair_allowed(a, b, allowed_view_pairs):
                        continue
                elif not _related(a.page_uid, b.page_uid, allowed):
                    analysis.refused_unrelated.append((a, b))
                    refused_ids.add(id(a))
                    refused_ids.add(id(b))
                    continue
                paired_ids.add(id(a))
                paired_ids.add(id(b))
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
                else:
                    analysis.incompatible_pairs.append((a, b))
    analysis.unpaired = [
        o
        for o in analysis.comparable_observations
        if id(o) not in paired_ids and id(o) not in refused_ids
    ]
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


def _normalise_view_pairs(
    pairs: (
        frozenset[frozenset[tuple[str, str]]]
        | set[frozenset[tuple[str, str]]]
        | None
    ),
) -> frozenset[frozenset[tuple[str, str]]]:
    out: set[frozenset[tuple[str, str]]] = set()
    for pair in pairs or ():
        try:
            values = tuple(tuple(item) for item in pair)
        except Exception:
            continue
        if len(values) != 2:
            continue
        a, b = values
        if len(a) != 2 or len(b) != 2:
            continue
        if not all(isinstance(v, str) and v for v in (*a, *b)):
            continue
        if a == b:
            continue
        out.add(frozenset((a, b)))
    return frozenset(out)


def _same_page_view_pair_allowed(
    a: DimensionObservation,
    b: DimensionObservation,
    allowed: frozenset[frozenset[tuple[str, str]]],
) -> bool:
    if not a.view_key or not b.view_key or a.view_key == b.view_key:
        return False
    return frozenset(
        ((a.page_uid, a.view_key), (b.page_uid, b.view_key))
    ) in allowed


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
            "element_identifier": "<the element or grid span the dimension belongs to, e.g. 'GRID 1-2'>",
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
        f = float(v)
    except (TypeError, ValueError):
        return None
    # Reject non-finite coordinates/values: NaN would silently defeat every
    # comparison (``abs(nan - x) > tol`` is always False), so a non-finite number
    # is treated exactly like a missing one (fail closed).
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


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
    # A conflict with any model-localized side is an *AI-supported* potential
    # discrepancy: the visual component still requires human verification and must
    # never be presented as an independently verified native fact. The candidate is
    # surfaced either way (never silently dropped), only its stated authority
    # differs.
    model_involved = (
        s.basis == DIM_BASIS_MODEL_LOCALIZED or t.basis == DIM_BASIS_MODEL_LOCALIZED
    )
    # Offline Core 1R: the number was recovered by local OCR, while the leader,
    # footprint, dimension terminations and scale agreement are independent
    # native vector evidence. The finding is still an advisory candidate.
    ocr_involved = (
        s.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
        or t.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
    )
    annotation_involved = (
        s.basis == DIM_BASIS_NATIVE_GENERAL_ANNOTATION
        or t.basis == DIM_BASIS_NATIVE_GENERAL_ANNOTATION
    )
    # A scalar element-class specification is not a measured span; its conflict
    # text must not tell the reviewer to look for an axis/size dimension line.
    specification = (
        s.basis == DIM_BASIS_NATIVE_SPECIFICATION
        or t.basis == DIM_BASIS_NATIVE_SPECIFICATION
    )
    property_label = {
        "cross_section_width": "breidd",
        "cross_section_depth": "dýpt",
        "cross_section_area": "flatarmál",
        "marked_element_extent": "málsett lengd við prentað merki",
        "member_transverse_extent": "málsett þverbreidd við prentað prófílsmerki",
    }.get(conflict.property_name, conflict.property_name)
    summary = (
        f"Mögulegt ósamræmi í málsetningu ({property_label}): {element} er "
        f"{s.raw_value} á {drawing} en {t.raw_value} á {other}."
    )
    evidence_line = (
        "Heimild: annar hvor gildisins er lesinn sjónrænt úr staðbundnu útskoti "
        "(AI-studdir lesning; ekki óháð staðfest frumtextalesning). "
        "Staðfesta þarf lesninguna sjónrænt."
        if model_involved
        else (
            "Heimild: annar hvor talnanna var lesinn með staðbundnu OCR og "
            "studdur óháðri frumtextarúmfræði, endum málsetningarlína og "
            "mælikvarða; þetta er samt aðeins vísbending sem krefst yfirferðar, "
            "ekki staðfest frumtextalesning."
            if ocr_involved
            else (
                "Heimild: annar eða báðir hlutar eru almenn málsetningarskráning "
                "sem var tengd prentuðu gerðarmerki með rúmfræði "
                "málsetningarlínunnar. Tengingin er ályktuð og aðeins vísbending; "
                "staðfesta þarf hvort merkið eigi við sama byggingarhluta."
                if annotation_involved
                else (
                    "Heimild: deterministic samanburður á frumtexta teikninganna "
                    "(enga túlkun þarf til að lesa tölurnar)."
                )
            )
        )
    )
    if specification:
        detail = (
            f"Hvað fannst: skilgreiningin „{element}“ "
            f"({conflict.property_name}) er {s.raw_value} á {drawing} en "
            f"{t.raw_value} á {other}. Munur: {conflict.delta:g} mm.\n"
            f"Hvaða teikningar eiga í hlut: {drawing} og {other}.\n"
            f"Hvar upplýsingarnar eru staðsettar: "
            f"({s.evidence_text}; {t.evidence_text}).\n"
            f"{evidence_line}"
        )
        reviewer_action = (
            "Opnaðu báðar teikningarnar, staðfestu hvort skilgreiningin eigi við "
            "sama byggingarhlutaflokk og ákvarðaðu hvort gildin eigi að vera þau sömu."
            + (
                " Athugaðu sérstaklega hina sjónrænu lesninguna (staðbundið útskot)."
                if model_involved
                else (
                    " Athugaðu sérstaklega OCR-lesnu töluna á móti prentaðri tölu "
                    "og rúmfræði hennar."
                    if ocr_involved
                    else ""
                )
            )
        )
    else:
        detail = (
            f"Hvað fannst: stærðin „{element}“ ({conflict.property_name}) mælist "
            f"{s.raw_value} á {drawing} en {t.raw_value} á {other} "
            f"({conflict.direction}). Munur: {conflict.delta:g} mm.\n"
            f"Hvaða teikningar eiga í hlut: {drawing} og {other}.\n"
            f"Hvar upplýsingarnar eru staðsettar: "
            f"({s.evidence_text}; {t.evidence_text}).\n"
            f"{evidence_line}"
        )
        reviewer_action = (
            "Opnaðu báðar teikningarnar, staðfestu ása-/stærðarmerkinguna á við sama "
            "byggingarhluta og ákvarðaðu hvort tölurnar eigi að vera þær sömu."
            + (
                " Athugaðu sérstaklega hina sjónrænu lesninguna (staðbundið útskot)."
                if model_involved
                else (
                    " Athugaðu sérstaklega OCR-lesnu töluna á móti prentaðri tölu "
                    "og rúmfræði hennar."
                    if ocr_involved
                    else (
                        " Staðfestu að prentaða gerðarmerkið við málsetningarlínuna "
                        "eigi við sama byggingarhlutaflokk og að málsetningin sé "
                        "eiginleiki hans."
                        if annotation_involved
                        else ""
                    )
                )
            )
        )
    uncertainty_is = (
        (
            "Önnur hlið samanburðarins er sjónræn lesning líkans úr staðbundnu "
            "útskoti (AI-studdir möguleiki, ekki staðfest staðreynd) og hún krefst "
            "sjónrænnar staðfestingar áður en hún telst staðfest. "
            if model_involved
            else (
                "Önnur hlið samanburðarins er tala sem staðbundið OCR las úr "
                "hnitbundinni mynd og óháð frumtextarúmfræði, endar málsetningarlína "
                "og mælikvarði studdu; OCR-lesning er samt vélræn og krefst "
                "yfirferðar. "
                if ocr_involved
                else (
                    "Annar eða báðir hlutar eru almenn málsetningarskráning sem var "
                    "tengd prentuðu gerðarmerki með rúmfræði málsetningarlínunnar; "
                    "tengingin er ályktuð og krefst yfirferðar. "
                    if annotation_involved
                    else "Tölugildin eru lesin úr prentuðum texta og samanburðurinn er vélrænn. "
                )
            )
        )
        + "Efnislegur munur er ekki staðfesting á villu og segir ekki til um hvort gildið "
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
        # Honest evidence authority of the candidate: a conflict resting on any
        # model-localized reading is at most an AI-supported candidate and is never
        # upgraded to a verified native fact.
        "evidence_authority": (
            "ai_supported_candidate"
            if model_involved
            else (
                "ocr_corroborated_candidate"
                if ocr_involved
                else (
                    "native_mark_association_candidate"
                    if annotation_involved
                    else "verified_native"
                )
            )
        ),
        "annotation_association_assisted": annotation_involved,
        "localized_dimension_adapter_version": DIMENSION_ADAPTER_VERSION,
        "ocr_assisted": ocr_involved,
        "ocr_corroborated_sides": sorted(
            basis_role
            for basis_role, obs in (("source", s), ("target", t))
            if obs.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
        ),
        "model_localized_sides": sorted(
            basis_role
            for basis_role, obs in (("source", s), ("target", t))
            if obs.basis == DIM_BASIS_MODEL_LOCALIZED
        ),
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
    skill_version = V2_DIMENSION_COMPARISON_SKILL_VERSION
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
    #: A stored relationship edge makes a pair *eligible for investigation*, but it
    #: does not prove that arbitrary values on the two sheets measure the same
    #: engineering subject. The router schedules a pair only when both endpoints
    #: carry at least one comparable ``(element, property, direction)`` slot in
    #: common; otherwise the pair stays unexamined rather than producing a vacuous
    #: "compared nothing" requirement.
    requires_shared_subject = True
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
