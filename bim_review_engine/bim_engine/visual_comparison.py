"""Phase 4C.1 deterministic cross-observation comparison layer.

Phase 4C exposed two reliability limits that this module addresses:

1. a model could read two conflicting values correctly yet still conclude that
   the drawings were ``consistent``; and
2. unequal values were treated as contradictions without first establishing that
   they described the *same property of the same element*.

The fix is to separate the operations the pilot conflated:

* **A** reading source information — ``visual_schema`` validation;
* **B** identifying the engineering element / property — :class:`StructuredObservation`;
* **C** establishing comparability;
* **D** comparing values — :func:`compare_observations`;
* **E** interpreting significance — engineering review, never automatic;
* **F** reporting conclusion and uncertainty — :func:`cross_check_verdict`.

This module performs only B–D deterministically and reports a machine outcome.
It never decides which value is engineeringly correct, never converts a
difference into a defect, and never overrides a model verdict silently: a model
verdict that conflicts with the deterministic evidence is recorded explicitly as
``model_verdict_conflicts_with_evidence``.

The module is pure and offline: it does not touch the database, the network or
the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .constants import (
    COMPARISON_TYPE_DRAWING_VIEW,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
    COMPARISON_TYPES,
    COMPAT_COMPATIBLE,
    COMPAT_INCOMPATIBLE,
    COMPAT_INSUFFICIENT_METADATA,
    COMPAT_INVALID,
    COMPAT_SOURCE_CONFLICT,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    CMP_UNABLE,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_INCOMPLETE,
    CSTATE_INSUFFICIENT,
    CSTATE_MODEL_CONFLICT,
    CSTATE_NOT_COMPARABLE,
    CSTATE_SOURCE_CONFLICT,
    CSTATE_UNSUPPORTED,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_NOT_CROSS_CHECKED,
    DISAGREE_UNSUPPORTED,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_ERROR,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DCMP_SOURCE_CONFLICT,
    OBSERVATION_COMPARABLE_EVIDENCE,
    OBS_EVIDENCE_INFERENCE,
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_QUARANTINED,
    OBS_EVIDENCE_SOURCE_TEXT,
    OBS_EVIDENCE_UNVERIFIED,
    OBS_EVIDENCE_VERIFIED,
    VALID_APPROXIMATE,
    VALID_CONTEXTUAL_LABEL,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VALID_SHORT_LABEL_SUPPORTED,
    VALID_UNVERIFIED_REF,
)
from .profiles import norm_identifier

COMPARISON_RULE_VERSION = "4.3.0"

# Identifier-style comparison types compare canonical strings; numeric types
# compare parsed quantities with unit/datum compatibility.
_IDENTIFIER_TYPES = (
    COMPARISON_TYPE_DRAWING_VIEW,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
)
_NUMERIC_TYPES = (COMPARISON_TYPE_NUMERIC, COMPARISON_TYPE_ELEVATION)

# Length units that convert to a shared millimetre base. ``""`` means the value
# was written without a unit and is only comparable to another unitless value.
_LENGTH_TO_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0}
_DEFAULT_NUMERIC_TOLERANCE_MM = 0.5
_DEFAULT_ELEVATION_TOLERANCE_MM = 1.0

# A clean engineering measurement: one number, an optional trailing unit, and
# nothing else. Anchored so a prose note or an identifier is never parsed.
_MEASURE_RE = re.compile(r"^\s*([+-]?\d+(?:[.,]\d+)?)\s*([A-Za-z]{0,4})\s*$")


@dataclass(frozen=True)
class Quantity:
    """A parsed numeric measurement with an optional unit."""

    value: float
    unit: str  # lower-case; "" = unitless
    family: str  # "unitless" | "length" | "other:<unit>"


def _unit_family(unit: str) -> str:
    if unit == "":
        return "unitless"
    if unit in _LENGTH_TO_MM:
        return "length"
    return f"other:{unit}"


def parse_quantity(label: str | None) -> Quantity | None:
    """Parse a clean engineering measurement from a label.

    Returns ``None`` for anything that is not a single number with an optional
    trailing unit (so a drawing number or a prose note is never mistaken for a
    measurement). The sign is preserved and a leading ``±`` is read as zero.
    """
    if label is None:
        return None
    s = str(label).strip()
    if not s:
        return None
    # Datum-aware elevations: "±0", "+/-0", "EL 0" are all exactly zero.
    compact = s.replace("±", "").replace("+/-", "").replace("+−", "").strip()
    if compact in {"0", "0.0", "0,0", ""}:
        return Quantity(0.0, "", "unitless")
    m = _MEASURE_RE.match(s)
    if not m:
        return None
    unit = (m.group(2) or "").lower()
    value = float(m.group(1).replace(",", "."))
    return Quantity(value, unit, _unit_family(unit))


def to_base_value(q: Quantity) -> float | None:
    """Convert a quantity to a comparable base (mm for lengths, raw otherwise)."""
    if q.family == "length":
        return q.value * _LENGTH_TO_MM[q.unit]
    if q.family == "unitless":
        return q.value
    return None


def normalize_observed_value(label: str | None, comparison_type: str) -> Any:
    """Best-effort normalized value for storage/reporting (never lossy for the source)."""
    if label is None:
        return None
    if comparison_type in _IDENTIFIER_TYPES:
        return norm_identifier(label) or None
    q = parse_quantity(label)
    if q is None:
        return None
    return {"value": q.value, "unit": q.unit, "family": q.family}


def strip_element_from_measurement(label: str | None, element_identifier: str | None) -> str | None:
    """Read the value out of a label that also carries its already-identified element.

    The live model sometimes returns the element mark and its value as one
    string (``"SOJL A 2.0 m"``) while *also* setting ``element_identifier``
    separately. The deterministic numeric parser needs a clean
    ``<number><unit>`` token, so the already-identified element literal is
    removed from the label — but **only** when what remains is itself a clean
    measurement (and the original was not). Nothing is invented: the element is
    taken from the observation's own explicit field, and the remainder must parse
    as a quantity. Otherwise the original label is returned unchanged.
    """
    if not label or not element_identifier:
        return label
    el = str(element_identifier).strip()
    if not el:
        return label
    pattern = re.compile(r"(?i)" + r"\s+".join(re.escape(tok) for tok in el.split()))
    if not pattern.search(label):
        return label
    stripped = pattern.sub(" ", label).strip(" \t:,-|/")
    stripped = re.sub(r"\s{2,}", " ", stripped)
    q = parse_quantity(stripped) if stripped else None
    # Require the remainder to be a *unit-bearing* measurement: this prevents a
    # scale or ratio label (e.g. "SNID 1:50" -> "50") being mistaken for a value.
    if stripped and stripped != label and q is not None and q.unit:
        return stripped
    return label


def evidence_level_for(
    validation_status: str | None,
    *,
    localized: bool,
    source_corroborated: bool,
) -> str:
    """Map a stored validation status to a structured evidence level."""
    if validation_status in (VALID_REJECTED, VALID_SCHEMA_ERROR, VALID_QUARANTINED,
                             VALID_OVERVIEW_ONLY_SMALL_TEXT):
        return OBS_EVIDENCE_QUARANTINED
    if validation_status in (VALID_UNVERIFIED_REF, VALID_CONTEXTUAL_LABEL):
        return OBS_EVIDENCE_UNVERIFIED
    if source_corroborated and localized:
        return OBS_EVIDENCE_VERIFIED
    if source_corroborated:
        return OBS_EVIDENCE_SOURCE_TEXT
    if localized:
        return OBS_EVIDENCE_LOCALIZED
    return OBS_EVIDENCE_INFERENCE


@dataclass
class StructuredObservation:
    """A structured technical observation (Phase 4C.1 §3).

    Never invents a missing element identity, datum, unit or revision context:
    an absent field stays ``None``/empty and makes the observation incomparable
    for types that require it.
    """

    comparison_type: str
    observed_label: str
    # Source page and drawing identifier.
    page_uid: str | None = None
    source_identifier: str | None = None
    # View / section context and the engineering element/property being observed.
    view_context: str | None = None
    element_identifier: str | None = None
    property_name: str | None = None
    # Normalized value / unit / datum.
    normalized_value: Any = None
    unit: str | None = None
    datum: str | None = None
    scale: str | None = None
    revision_context: str | None = None
    # Original PDF location and image evidence.
    pdf_x: float | None = None
    pdf_y: float | None = None
    image_evidence: str | None = None
    # Native PDF text corroboration and strength.
    native_text_value: str | None = None
    native_text_corroborated: bool = False
    evidence_level: str = OBS_EVIDENCE_LOCALIZED
    interpretation_confidence: str | None = None
    verification_status: str | None = None
    comparison_group: str | None = None
    extra: dict = field(default_factory=dict)

    def resolved_normalized(self) -> Any:
        if self.normalized_value is not None:
            return self.normalized_value
        return normalize_observed_value(self.observed_label, self.comparison_type)

    def comparable_evidence(self) -> bool:
        return self.evidence_level in OBSERVATION_COMPARABLE_EVIDENCE

    def to_dict(self) -> dict:
        return {
            "comparison_type": self.comparison_type,
            "observed_label": self.observed_label,
            "page_uid": self.page_uid,
            "source_identifier": self.source_identifier,
            "view_context": self.view_context,
            "element_identifier": self.element_identifier,
            "property_name": self.property_name,
            "normalized_value": self.resolved_normalized(),
            "unit": self.unit,
            "datum": self.datum,
            "scale": self.scale,
            "revision_context": self.revision_context,
            "pdf_x": self.pdf_x,
            "pdf_y": self.pdf_y,
            "image_evidence": self.image_evidence,
            "native_text_value": self.native_text_value,
            "native_text_corroborated": self.native_text_corroborated,
            "evidence_level": self.evidence_level,
            "interpretation_confidence": self.interpretation_confidence,
            "verification_status": self.verification_status,
            "comparison_group": self.comparison_group,
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StructuredObservation":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in (data or {}).items() if k in known})


def observation_from_validated(
    obs,
    *,
    page_uid: str | None,
    render_kind: str | None,
    comparison_type: str,
    element_identifier: str | None = None,
    property_name: str | None = None,
    source_identifier: str | None = None,
    native_text_corroborated: bool = False,
    native_text_value: str | None = None,
    scale: str | None = None,
    revision_context: str | None = None,
    view_context: str | None = None,
) -> StructuredObservation:
    """Build a :class:`StructuredObservation` from a validated model observation."""
    localized = getattr(obs, "pdf_x", None) is not None or getattr(obs, "image_x", None) is not None
    validation_status = getattr(obs, "validation_status", None)
    short_supported = validation_status == VALID_SHORT_LABEL_SUPPORTED
    level = evidence_level_for(
        validation_status,
        localized=localized or short_supported,
        source_corroborated=native_text_corroborated,
    )
    label = (
        getattr(obs, "text_seen", None)
        or getattr(obs, "target_identifier", None)
        or ""
    )
    q = parse_quantity(label)
    return StructuredObservation(
        comparison_type=comparison_type,
        observed_label=str(label),
        page_uid=page_uid,
        source_identifier=source_identifier,
        view_context=view_context or getattr(obs, "view_label", None),
        element_identifier=element_identifier,
        property_name=property_name,
        unit=q.unit if q else None,
        pdf_x=getattr(obs, "pdf_x", None),
        pdf_y=getattr(obs, "pdf_y", None),
        image_evidence=render_kind,
        native_text_value=native_text_value,
        native_text_corroborated=native_text_corroborated,
        evidence_level=level,
        interpretation_confidence=getattr(obs, "confidence", None),
        verification_status=validation_status,
        scale=scale,
        revision_context=revision_context,
    )


@dataclass
class ComparisonResult:
    comparison_type: str
    outcome: str
    comparable: bool
    reason: str
    source: StructuredObservation | None = None
    target: StructuredObservation | None = None
    normalized_source: Any = None
    normalized_target: Any = None
    rule_version: str = COMPARISON_RULE_VERSION
    detail: dict = field(default_factory=dict)

    @property
    def equal(self) -> bool:
        return self.outcome == DCMP_EQUAL

    @property
    def different(self) -> bool:
        return self.outcome == DCMP_DIFFERENT

    def to_dict(self) -> dict:
        return {
            "comparison_type": self.comparison_type,
            "outcome": self.outcome,
            "comparable": self.comparable,
            "reason": self.reason,
            "normalized_source": self.normalized_source,
            "normalized_target": self.normalized_target,
            "rule_version": self.rule_version,
            "detail": self.detail,
            "source": self.source.to_dict() if self.source else None,
            "target": self.target.to_dict() if self.target else None,
        }


@dataclass
class VerdictCrossCheck:
    model_outcome: str
    deterministic_outcome: str
    status: str
    conflicting: bool
    note: str
    unsupported: bool = False
    requires_review: bool = False

    @property
    def is_conflict(self) -> bool:
        return self.status == DISAGREE_MODEL_VS_EVIDENCE

    def to_dict(self) -> dict:
        return {
            "model_outcome": self.model_outcome,
            "deterministic_outcome": self.deterministic_outcome,
            "status": self.status,
            "conflicting": self.conflicting,
            "unsupported": self.unsupported,
            "requires_review": self.requires_review,
            "note": self.note,
        }


# ---------------------------------------------------------------------------
# Comparability + comparison
# ---------------------------------------------------------------------------


def _empty_result(comparison_type: str, outcome: str, reason: str, **kw) -> ComparisonResult:
    return ComparisonResult(
        comparison_type=comparison_type, outcome=outcome,
        comparable=outcome in (DCMP_EQUAL, DCMP_DIFFERENT), reason=reason, **kw,
    )


def _same_element_and_property(a: StructuredObservation, b: StructuredObservation) -> tuple[bool, str, bool]:
    """Return ``(ok, reason, missing)``.

    ``missing`` is True when the failure is simply absent metadata (rather than a
    genuine mismatch), so the compatibility decision can distinguish
    ``insufficient_metadata`` from ``incompatible``.
    """
    if not a.element_identifier or not b.element_identifier:
        return False, "element identity is missing on at least one observation", True
    if norm_identifier(a.element_identifier) != norm_identifier(b.element_identifier):
        return False, (
            "observations describe different elements "
            f"({a.element_identifier!r} vs {b.element_identifier!r})"
        ), False
    if not a.property_name or not b.property_name:
        return False, "technical property is missing on at least one observation", True
    if norm_identifier(a.property_name) != norm_identifier(b.property_name):
        return False, (
            f"observations describe different properties "
            f"({a.property_name!r} vs {b.property_name!r})"
        ), False
    return True, "", False


def _revision_invalidates(a: StructuredObservation, b: StructuredObservation) -> str:
    if a.revision_context and b.revision_context:
        if norm_identifier(a.revision_context) != norm_identifier(b.revision_context):
            return (
                f"revision/issue context differs ({a.revision_context!r} vs "
                f"{b.revision_context!r}); comparison invalidated"
            )
    return ""


def target_identifier_of(obs: StructuredObservation | None) -> str | None:
    """The cross-reference target carried by an observation, if any.

    Kept out of the dataclass fields for backward compatibility with persisted
    rows; read from ``extra`` and never invented.
    """
    if obs is None:
        return None
    val = (obs.extra or {}).get("target_identifier")
    return str(val) if val else None


def _shared_identifier_subject(a: StructuredObservation, b: StructuredObservation) -> str:
    """A non-empty shared subject key for an identifier-style comparison.

    The compared identifiers may only be compared when they describe the *same
    logical slot* — the same element/marker/reference identity. A generic view
    label (both sheets carry ``SNIÐ 1:50``) is NOT a slot, and two drawings' own
    title-block numbers are different subjects, so neither is accepted. Requiring
    a matching element identity prevents two different markers that merely share a
    view label from being reported as a false technical contradiction.
    """
    ea = norm_identifier(a.element_identifier or "")
    eb = norm_identifier(b.element_identifier or "")
    if not ea or not eb or ea != eb:
        return ""
    pa = norm_identifier(a.property_name or "")
    pb = norm_identifier(b.property_name or "")
    if pa and pb and pa != pb:
        return ""
    return f"element_identifier:{ea}"


@dataclass(frozen=True)
class CompatibilityDecision:
    """The *separate* compatibility decision taken before any value comparison.

    Only :data:`COMPAT_COMPATIBLE` may proceed to a deterministic value
    comparison. The other outcomes are retained with their reason so the caller
    can report *why* two observations were not compared instead of coercing them
    into comparable semantics.
    """

    outcome: str
    reason: str
    comparison_type: str | None = None

    @property
    def compatible(self) -> bool:
        return self.outcome == COMPAT_COMPATIBLE

    def to_dict(self) -> dict:
        return {
            "outcome": self.outcome,
            "reason": self.reason,
            "comparison_type": self.comparison_type,
        }


def assess_compatibility(
    a: StructuredObservation | None,
    b: StructuredObservation | None,
    *,
    comparison_type: str | None = None,
) -> CompatibilityDecision:
    """Decide whether two observations may be compared at all.

    This is the explicit semantic-compatibility step (Phase 4E.1 §4). It never
    picks one side's declared type, never converts an elevation comparison into a
    generic numeric one, and never manufactures an element identity to make a
    comparison succeed.
    """
    ctype = (
        comparison_type
        or (a.comparison_type if a else None)
        or (b.comparison_type if b else None)
    )
    if ctype not in COMPARISON_TYPES:
        return CompatibilityDecision(
            COMPAT_INCOMPATIBLE, f"unknown comparison type {ctype!r}", ctype
        )
    if a is None or b is None:
        return CompatibilityDecision(
            COMPAT_INSUFFICIENT_METADATA, "one or both observations are missing", ctype
        )
    if not a.observed_label or not b.observed_label:
        return CompatibilityDecision(
            COMPAT_INSUFFICIENT_METADATA, "an observation has no observed value", ctype
        )
    if not a.comparable_evidence() or not b.comparable_evidence():
        return CompatibilityDecision(
            COMPAT_INVALID,
            "an observation has no valid, verified source evidence "
            f"({a.evidence_level!r} / {b.evidence_level!r})",
            ctype,
        )
    for side in (a, b):
        if side.native_text_value and side.observed_label:
            if norm_identifier(side.native_text_value) != norm_identifier(side.observed_label):
                return CompatibilityDecision(
                    COMPAT_SOURCE_CONFLICT,
                    "the observed value conflicts with the corroborating native "
                    f"source text ({side.native_text_value!r} vs {side.observed_label!r})",
                    ctype,
                )
    rev = _revision_invalidates(a, b)
    if rev:
        return CompatibilityDecision(COMPAT_INCOMPATIBLE, rev, ctype)

    if ctype in _IDENTIFIER_TYPES:
        if ctype == COMPARISON_TYPE_REFERENCE_TARGET:
            for side in (a, b):
                tgt = target_identifier_of(side)
                if (
                    tgt
                    and side.source_identifier
                    and norm_identifier(tgt) == norm_identifier(side.source_identifier)
                ):
                    return CompatibilityDecision(
                        COMPAT_INVALID,
                        "reference_target points at the observation's own drawing "
                        "(self-reference, not a cross-drawing reference)",
                        ctype,
                    )
        subject = _shared_identifier_subject(a, b)
        if not subject:
            return CompatibilityDecision(
                COMPAT_INSUFFICIENT_METADATA,
                "identifier observations do not share the same element identity; "
                "the compared identifiers are not the same logical slot",
                ctype,
            )
        return CompatibilityDecision(
            COMPAT_COMPATIBLE, f"shared subject {subject}", ctype
        )

    ok, why, missing = _same_element_and_property(a, b)
    if not ok:
        return CompatibilityDecision(
            COMPAT_INSUFFICIENT_METADATA if missing else COMPAT_INCOMPATIBLE, why, ctype
        )
    if ctype == COMPARISON_TYPE_ELEVATION:
        da, db = (a.datum or "").strip(), (b.datum or "").strip()
        if not da or not db:
            return CompatibilityDecision(
                COMPAT_INSUFFICIENT_METADATA,
                "reference datum is missing on at least one elevation observation",
                ctype,
            )
        if norm_identifier(da) != norm_identifier(db):
            return CompatibilityDecision(
                COMPAT_INCOMPATIBLE,
                f"elevations reference different datums ({da!r} vs {db!r})",
                ctype,
            )
    qa = parse_quantity(a.observed_label)
    qb = parse_quantity(b.observed_label)
    if qa is None or qb is None:
        return CompatibilityDecision(
            COMPAT_INSUFFICIENT_METADATA, "a measurement could not be parsed", ctype
        )
    if qa.family != qb.family:
        return CompatibilityDecision(
            COMPAT_INCOMPATIBLE,
            f"units are not compatible ({qa.unit or 'unitless'} vs {qb.unit or 'unitless'})",
            ctype,
        )
    return CompatibilityDecision(
        COMPAT_COMPATIBLE, "same element/property with compatible units/datum", ctype
    )


_COMPAT_TO_DCMP = {
    COMPAT_INCOMPATIBLE: DCMP_NOT_COMPARABLE,
    COMPAT_INSUFFICIENT_METADATA: DCMP_INSUFFICIENT,
    COMPAT_INVALID: DCMP_INSUFFICIENT,
    COMPAT_SOURCE_CONFLICT: DCMP_SOURCE_CONFLICT,
}


def compare_observations(
    a: StructuredObservation | None,
    b: StructuredObservation | None,
    *,
    comparison_type: str | None = None,
    numeric_tolerance_mm: float | None = None,
) -> ComparisonResult:
    """Deterministically compare two structured observations.

    Comparability is established *before* any value comparison. A difference is
    only reported when the same logical element/property is involved, both sides
    carry valid source evidence, and units/datums/revision context are compatible.
    """
    ctype = (
        comparison_type
        or (a.comparison_type if a else None)
        or (b.comparison_type if b else None)
    )
    if ctype not in COMPARISON_TYPES:
        return _empty_result(
            ctype or "unknown", DCMP_ERROR, f"unknown comparison type {ctype!r}"
        )
    decision = assess_compatibility(a, b, comparison_type=ctype)
    if not decision.compatible:
        return _empty_result(
            ctype,
            _COMPAT_TO_DCMP.get(decision.outcome, DCMP_INSUFFICIENT),
            decision.reason,
            source=a,
            target=b,
            detail={"compatibility": decision.to_dict()},
        )

    norm_a = a.resolved_normalized()
    norm_b = b.resolved_normalized()
    if ctype in _IDENTIFIER_TYPES:
        if norm_a is None or norm_b is None:
            return _empty_result(ctype, DCMP_INSUFFICIENT, "identifier could not be normalized",
                                 source=a, target=b)
        equal = norm_a == norm_b
        return ComparisonResult(
            comparison_type=ctype,
            outcome=DCMP_EQUAL if equal else DCMP_DIFFERENT,
            comparable=True,
            reason="identifiers are equal" if equal else "identifiers differ",
            source=a, target=b, normalized_source=norm_a, normalized_target=norm_b,
            detail={"compatibility": decision.to_dict()},
        )

    qa = parse_quantity(a.observed_label)
    qb = parse_quantity(b.observed_label)
    va, vb = to_base_value(qa), to_base_value(qb)
    if va is None or vb is None:
        return _empty_result(ctype, DCMP_NOT_COMPARABLE, "units are not comparable",
                             source=a, target=b)
    tol = numeric_tolerance_mm
    if tol is None:
        tol = _DEFAULT_ELEVATION_TOLERANCE_MM if ctype == COMPARISON_TYPE_ELEVATION else _DEFAULT_NUMERIC_TOLERANCE_MM
    equal = abs(va - vb) <= tol
    return ComparisonResult(
        comparison_type=ctype,
        outcome=DCMP_EQUAL if equal else DCMP_DIFFERENT,
        comparable=True,
        reason=(
            f"measurements are equivalent ({a.observed_label} == {b.observed_label})"
            if equal else
            f"measurements differ ({a.observed_label} vs {b.observed_label})"
        ),
        source=a, target=b, normalized_source=va, normalized_target=vb,
        detail={"tolerance": tol, "unit_family": qa.family,
                "compatibility": decision.to_dict()},
    )


# ---------------------------------------------------------------------------
# Model-verdict cross-check
# ---------------------------------------------------------------------------


def cross_check_verdict(
    model_outcome: str | None,
    result: ComparisonResult | None,
    *,
    both_sides_examined: bool = True,
) -> VerdictCrossCheck:
    """Cross-check a model verdict against the deterministic comparison result.

    A model verdict that the deterministic evidence does not support is recorded
    as ``model_verdict_conflicts_with_evidence`` — it is never allowed to
    silently become a clean/successful result.
    """
    det = result.outcome if result is not None else DCMP_ERROR
    base = VerdictCrossCheck(
        model_outcome=model_outcome or CMP_UNABLE, deterministic_outcome=det,
        status=DISAGREE_NOT_CROSS_CHECKED, conflicting=False,
        note="deterministic comparison was not available or not conclusive",
    )
    if result is None or det == DCMP_ERROR:
        return base
    if model_outcome in (None, "", CMP_INSUFFICIENT, CMP_UNABLE):
        base.note = (
            "model deferred (unreadable/insufficient); deterministic result "
            f"recorded as {det}, higher-resolution re-inspection requested"
        )
        return base
    definite = model_outcome in (CMP_CONSISTENT, CMP_CONTRADICTION)
    if definite and not both_sides_examined:
        return VerdictCrossCheck(
            model_outcome=model_outcome, deterministic_outcome=det,
            status=DISAGREE_MODEL_VS_EVIDENCE, conflicting=True,
            note=(
                "model reported a definite verdict but did not examine both "
                "sides; deterministic evidence not honoured"
            ),
        )
    if model_outcome == CMP_CONSISTENT:
        if det == DCMP_EQUAL:
            return VerdictCrossCheck(
                model_outcome, det, DISAGREE_AGREE, False,
                "model verdict agrees: deterministic comparison found equal values",
            )
        if det == DCMP_DIFFERENT:
            return VerdictCrossCheck(
                model_outcome, det, DISAGREE_MODEL_VS_EVIDENCE, True,
                "model reported consistent but deterministic comparison found "
                "different verified values for the same property",
            )
        if det == DCMP_SOURCE_CONFLICT:
            return VerdictCrossCheck(
                model_outcome, det, DISAGREE_MODEL_VS_EVIDENCE, True,
                "model reported consistent but the source evidence itself conflicts",
            )
        return VerdictCrossCheck(
            model_outcome, det, DISAGREE_UNSUPPORTED, False,
            "model reported consistent without a comparable, verified pair "
            f"(deterministic outcome: {det}); the claim is unsupported by the "
            "evidence and requires review, but is not proof that it is false",
            unsupported=True, requires_review=True,
        )
    if model_outcome == CMP_CONTRADICTION:
        if det in (DCMP_DIFFERENT, DCMP_SOURCE_CONFLICT):
            return VerdictCrossCheck(
                model_outcome, det, DISAGREE_AGREE, False,
                "model verdict agrees: deterministic comparison found a verified difference",
            )
        if det == DCMP_EQUAL:
            return VerdictCrossCheck(
                model_outcome, det, DISAGREE_MODEL_VS_EVIDENCE, True,
                "model reported a contradiction but the deterministic comparison "
                "found the values equal/comparable",
            )
        return VerdictCrossCheck(
            model_outcome, det, DISAGREE_UNSUPPORTED, False,
            "model reported a contradiction without establishing comparability "
            f"(deterministic outcome: {det}); the claim is unsupported by the "
            "evidence and requires review, but is not proof of a defect",
            unsupported=True, requires_review=True,
        )
    return base


# ---------------------------------------------------------------------------
# Comparison completeness and final state (Phase 4D.1 §4)
# ---------------------------------------------------------------------------

# Deterministic-outcome -> final-state mapping. A model verdict never overrides
# this: a conflicting verdict is surfaced as its own state instead.
_STATE_BY_OUTCOME = {
    DCMP_EQUAL: CSTATE_COMPARABLE_EQUAL,
    DCMP_DIFFERENT: CSTATE_COMPARABLE_DIFFERENT,
    DCMP_NOT_COMPARABLE: CSTATE_NOT_COMPARABLE,
    DCMP_INSUFFICIENT: CSTATE_INSUFFICIENT,
    DCMP_SOURCE_CONFLICT: CSTATE_SOURCE_CONFLICT,
    DCMP_ERROR: CSTATE_INCOMPLETE,
}


def derive_comparison_state(
    result: ComparisonResult | None, cross: VerdictCrossCheck | None
) -> str:
    """Final reportable state from the deterministic result + verdict cross-check.

    A deterministic source conflict is reported as such. A model verdict that
    conflicts with the deterministic evidence is reported as
    ``model_verdict_conflicts_with_evidence`` — it is never folded into a clean
    result. Otherwise the deterministic outcome is mapped directly, so a
    numerical difference becomes ``comparable_different`` (a candidate
    discrepancy needing review), never a confirmed engineering defect.
    """
    if result is None:
        return CSTATE_INCOMPLETE
    if result.outcome == DCMP_SOURCE_CONFLICT:
        return CSTATE_SOURCE_CONFLICT
    if cross is not None and cross.conflicting:
        return CSTATE_MODEL_CONFLICT
    if cross is not None and cross.unsupported:
        return CSTATE_UNSUPPORTED
    return _STATE_BY_OUTCOME.get(result.outcome, CSTATE_INCOMPLETE)


def build_completeness(
    *,
    source_evidence_available: bool,
    target_evidence_available: bool,
    source_value_extracted: bool,
    target_value_extracted: bool,
    identity_established: bool,
    unit_datum_compatible: bool,
    deterministic_completed: bool,
    model_interpretation_completed: bool,
    disagreement: bool,
    followup_required: bool,
    state: str,
) -> dict:
    """Assemble the independent completeness flags tracked for a comparison.

    These are tracked separately because a successful model response does not
    guarantee a completed technical comparison.
    """
    return {
        "source_evidence_available": bool(source_evidence_available),
        "target_evidence_available": bool(target_evidence_available),
        "source_value_extracted": bool(source_value_extracted),
        "target_value_extracted": bool(target_value_extracted),
        "element_property_identity_established": bool(identity_established),
        "unit_datum_compatibility_established": bool(unit_datum_compatible),
        "deterministic_comparison_completed": bool(deterministic_completed),
        "model_interpretation_completed": bool(model_interpretation_completed),
        "evidence_vs_model_disagreement": bool(disagreement),
        "followup_required": bool(followup_required),
        "comparison_state": state,
    }


# A short section/detail marker or a drawing-number-shaped identifier. Used only
# as a conservative *fallback* type inference; never to invent a value.
_SHORT_MARKER_RE = re.compile(r"^[A-Z]{0,2}-?[0-9]{1,4}$")
_DRAWING_LIKE_RE = re.compile(r"^[0-9A-Z]{2,8}(?:-[0-9A-Z]{1,8}){2,6}$")


def infer_comparison_type(
    a: StructuredObservation | None, b: StructuredObservation | None
) -> str | None:
    """Conservatively infer a comparison type from two persisted observations.

    Used only when neither side declared a type. A numeric elevation is chosen
    when a datum is present; otherwise a clean numeric measurement; otherwise an
    identifier-style comparison. Returns ``None`` when nothing can be inferred,
    so the caller falls back rather than forcing a comparison.
    """
    if a is None or b is None:
        return None
    qa = parse_quantity(a.observed_label)
    qb = parse_quantity(b.observed_label)
    if qa is not None and qb is not None:
        if a.datum or b.datum:
            return COMPARISON_TYPE_ELEVATION
        return COMPARISON_TYPE_NUMERIC
    na = norm_identifier(a.observed_label)
    nb = norm_identifier(b.observed_label)
    if not na or not nb:
        return None
    if _DRAWING_LIKE_RE.match(na) and _DRAWING_LIKE_RE.match(nb):
        if target_identifier_of(a) or target_identifier_of(b):
            return COMPARISON_TYPE_REFERENCE_TARGET
        return COMPARISON_TYPE_DRAWING_VIEW
    if _SHORT_MARKER_RE.match(na) and _SHORT_MARKER_RE.match(nb):
        return COMPARISON_TYPE_SECTION_DETAIL
    return None


def resolve_comparison_type(
    a: StructuredObservation | None, b: StructuredObservation | None
) -> tuple[str | None, str]:
    """Resolve the comparison semantics for two persisted observations.

    Returns ``(comparison_type, reason)``. Compatibility must be *explicit*:
    ``None`` is returned (fail closed) when both sides declare conflicting types
    or when only one side declares a type (the other cannot confirm compatible
    semantics). Silent source-preferred selection and datum-based elevation
    preference are both forbidden. The only inference path is when neither side
    declares a type and the values unambiguously imply one.
    """
    ta = (a.comparison_type if a else None) or None
    tb = (b.comparison_type if b else None) or None
    if ta and tb:
        if ta == tb:
            return ta, ""
        return None, f"declared comparison types differ ({ta!r} vs {tb!r})"
    if not ta and not tb:
        inferred = infer_comparison_type(a, b)
        if inferred:
            return inferred, ""
        return None, "comparison semantics could not be established from the values"
    return None, (
        "comparison semantics are declared on only one side "
        f"({ta or tb!r}); compatibility is not confirmed on both sides"
    )


def incomparable_semantics_result(
    a: StructuredObservation | None, b: StructuredObservation | None, reason: str
) -> ComparisonResult:
    """A fail-closed result for observations whose semantics are incompatible."""
    return ComparisonResult(
        comparison_type="incompatible_semantics",
        outcome=DCMP_NOT_COMPARABLE,
        comparable=False,
        reason=f"not comparable: {reason}",
        source=a, target=b,
    )


def completeness_identity_established(result: ComparisonResult | None) -> bool:
    """True when the deterministic layer established the compared element/property."""
    if result is None:
        return False
    return result.outcome in (
        DCMP_EQUAL, DCMP_DIFFERENT, DCMP_SOURCE_CONFLICT,
    )


def unit_datum_compatibility_established(result: ComparisonResult | None) -> bool:
    """True only when verified unit/datum compatibility was established.

    This is deliberately narrower than generic comparability: an identifier or
    reference-target identity match is *not* evidence of unit/datum compatibility.
    """
    if result is None:
        return False
    return (
        result.comparison_type in _NUMERIC_TYPES
        and result.outcome in (DCMP_EQUAL, DCMP_DIFFERENT)
    )


__all__ = [
    "COMPARISON_RULE_VERSION",
    "Quantity",
    "parse_quantity",
    "to_base_value",
    "normalize_observed_value",
    "strip_element_from_measurement",
    "evidence_level_for",
    "StructuredObservation",
    "observation_from_validated",
    "ComparisonResult",
    "VerdictCrossCheck",
    "CompatibilityDecision",
    "assess_compatibility",
    "target_identifier_of",
    "compare_observations",
    "cross_check_verdict",
    "derive_comparison_state",
    "build_completeness",
    "completeness_identity_established",
    "unit_datum_compatibility_established",
    "infer_comparison_type",
    "resolve_comparison_type",
    "incomparable_semantics_result",
]
