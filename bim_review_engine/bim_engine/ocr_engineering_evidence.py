"""Offline Core 1: admit local OCR evidence into the existing dimension layer.

This module is a *bridge*, not a second extraction or comparison pipeline. It
projects already-persisted :class:`~bim_engine.ocr_evidence.OcrObservation`
records onto the exact span contract that the existing deterministic
dimension-annotation detector consumes, and it preserves the OCR provenance on
the resulting annotation evidence.

Admission is deliberately conservative:

* an OCR observation that *agrees* with native text is not admitted again; the
  native run is authoritative and already visible to the detector;
* an OCR-only observation (no native text in the region) is admitted;
* a native/OCR conflict keeps both observations. The OCR side is admitted as an
  explicit alternative, never as a replacement for native text;
* a low-confidence observation, or one with no numeric content, is refused here
  and therefore cannot reach the engineering evidence layer at all.

An admitted OCR number is still not a verified physical dimension. The existing
detector decides whether independent vector geometry and scale agreement
corroborate it. This module records that distinction and never marks an OCR
value as comparison-eligible on its own.

Offline Core 1R adds the three explicit engineering-evidence levels:

* **Level A** — OCR text only. A number was recognized, but no independent
  geometric or engineering context supports it. It remains a located advisory
  observation and is never compared.
* **Level B** — OCR text with reliable context (a grounded view, a supported
  dimension line/termination, or a note/footprint association), but without the
  full independent geometry + scale agreement needed for a stronger comparison.
  It remains advisory and is not admitted to a dimensional comparison.
* **Level C** — OCR text plus independently corroborated native vector geometry,
  dimension terminations, scale agreement *and* an existing admitted element-
  bound chain that supplies the comparison subject. Only this level may be
  admitted to the existing deterministic V1 type-level comparison. A high OCR
  confidence alone can never establish Level C or comparison eligibility.

A corroborated OCR annotation without that admitted chain is Level B, not Level
C. It has useful geometry evidence, but it has no comparison subject and makes
no stronger claim. Persisted labels, tests and documentation must keep the two
states distinct.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Iterable, Mapping, Sequence

from .dimension_annotations import (
    DimensionAnnotation,
    DimensionAnnotationDetection,
    STATUS_AMBIGUOUS,
    STATUS_OBSERVED,
    STATUS_PARTIAL,
    STATUS_REFUSED,
    STATUS_SUPPORTED,
)
from .constants import VALID_OK
from .ocr_evidence import OcrObservation
from .ocr_fusion import (
    AGREEMENT,
    CONFLICT,
    OCR_ONLY,
    FusionResult,
    bbox_iou,
    observation_to_span,
)
from .tagged_dimensions import is_supported_dimension_number_text

# Offline Core 1R-C: admission now distinguishes a corroborated annotation from
# a comparison-admitted Level C observation, and rejects OCR candidate strings
# that are not dimension numbers. The persisted contract therefore changes.
OCR_ENGINEERING_EVIDENCE_VERSION = "1.3.0"

ADMISSION_OCR_ONLY = "ocr_only"
ADMISSION_CONFLICT_ALTERNATIVE = "conflict_alternative"
ADMISSION_GEOMETRY_CORROBORATED = "geometry_corroborated"
ADMISSION_ADVISORY = "advisory_ocr_text"

#: Engineering-evidence levels (see the module docstring).
ENGINEERING_LEVEL_A = "A"
ENGINEERING_LEVEL_B = "B"
ENGINEERING_LEVEL_C = "C"

#: Stable comparison-admission states persisted on the annotation evidence.
COMPARISON_ADMITTED = "admitted_to_existing_v1_type_level_comparison"
COMPARISON_NOT_ADMITTED = "not_admitted"

_REFUSED_AGREEMENT = "refused_native_agreement"
_REFUSED_LOW_CONFIDENCE = "refused_low_confidence"
_REFUSED_NON_NUMERIC = "refused_non_numeric"
_REFUSED_UNCLASSIFIED = "refused_unclassified"
_REFUSED_LIMIT = "refused_span_limit"
_REFUSED_ROLE = "refused_non_dimension_role"

#: OCR roles that may contain an engineering dimension value. Title-block,
#: reference and notes text remains inspectable OCR evidence but cannot supply a
#: dimension value (a note such as "5000 mm" or an identifier such as "S2" is
#: not a dimension declaration).
_DIMENSION_VALUE_ROLES = frozenset(
    {"dimensions", "callouts", "body", "unknown", ""}
)


def _has_numeric_content(text: str) -> bool:
    return any(ch.isdigit() for ch in str(text or ""))


def _span_row(observation: OcrObservation, index: int, status: str) -> dict[str, Any]:
    # Engineering evidence uses the stored polygon's reading axis; identity
    # fusion deliberately keeps its established applied-rotation projection.
    span = observation_to_span(observation, index, stored_direction=True)
    return {
        "text": span.text,
        "x0": span.x0,
        "y0": span.y0,
        "x1": span.x1,
        "y1": span.y1,
        "size": span.size,
        "direction_x": span.direction_x,
        "direction_y": span.direction_y,
        "evidence_origin": "ocr",
        "confidence": float(observation.confidence),
        "observation_id": observation.observation_id,
        "region_id": observation.region_id,
        "region_key": observation.region_key,
        "ocr_role": observation.role,
        "ocr_fusion_status": status,
        "ocr_engine": observation.engine,
        "ocr_engine_version": observation.engine_version,
        "ocr_model_id": observation.model_id,
        "ocr_model_sha256": observation.model_sha256,
        "ocr_manifest_id": observation.manifest_id,
        "ocr_preprocessing": observation.preprocessing,
        "ocr_preprocessing_version": observation.preprocessing_version,
        "ocr_render_id": observation.render_id,
        "ocr_orientation": int(observation.orientation),
        "ocr_confidence": float(observation.confidence),
        "ocr_raw_text": observation.raw_text,
        "ocr_normalized_text": observation.normalized_text,
        "ocr_page_index": observation.page_index,
        "ocr_page_uid": observation.page_uid,
        "ocr_source_file_sha256": observation.source_file_sha256,
    }


def admitted_dimension_spans(
    observations: Sequence[OcrObservation],
    *,
    fusion: FusionResult | None,
    page_uid: str,
    min_confidence: float = 0.80,
    max_spans: int = 64,
    require_numeric: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Project admitted OCR observations onto dimension-detector span rows.

    Returns ``(span_rows, summary)``. The summary is bounded and safe to persist
    in identity/coverage evidence; the complete raw observation evidence remains
    in the ``ocr_lines`` table.
    """

    status_by_observation: dict[str, str] = {}
    if fusion is not None:
        for link in fusion.links:
            for observation_id in link.ocr_observation_ids:
                status_by_observation[str(observation_id)] = link.status

    refused = {
        _REFUSED_AGREEMENT: 0,
        _REFUSED_LOW_CONFIDENCE: 0,
        _REFUSED_NON_NUMERIC: 0,
        _REFUSED_UNCLASSIFIED: 0,
        _REFUSED_LIMIT: 0,
        _REFUSED_ROLE: 0,
    }
    admitted: list[dict[str, Any]] = []
    admitted_ocr_only = 0
    admitted_conflict = 0
    ordered = sorted(
        observations,
        key=lambda obs: (
            str(obs.page_uid),
            str(obs.region_key),
            int(obs.line_index),
            round(float(obs.bbox[0]), 2),
            round(float(obs.bbox[1]), 2),
            str(obs.observation_id),
        ),
    )
    for observation in ordered:
        if str(observation.page_uid) != str(page_uid):
            continue
        status = _fusion_status_for(observation, ordered, status_by_observation)
        if status == AGREEMENT:
            refused[_REFUSED_AGREEMENT] += 1
            continue
        if status not in (OCR_ONLY, CONFLICT):
            # Without an explicit fusion status we cannot prove that this
            # observation is not already represented by native text. Fail closed
            # rather than duplicate evidence.
            refused[_REFUSED_UNCLASSIFIED] += 1
            continue
        if float(observation.confidence) < float(min_confidence):
            refused[_REFUSED_LOW_CONFIDENCE] += 1
            continue
        # A title-block, reference or notes line can contain a number, but it is
        # not a dimension declaration. Admitting it here would let title-block
        # priors consume the bounded span budget and crowd out real body
        # dimensions; the annotation detector would reject it later anyway.
        if str(observation.role or "").strip().lower() not in _DIMENSION_VALUE_ROLES:
            refused[_REFUSED_ROLE] += 1
            continue
        if require_numeric and not _has_numeric_content(observation.raw_text):
            refused[_REFUSED_NON_NUMERIC] += 1
            continue
        if len(admitted) >= max(0, int(max_spans)):
            refused[_REFUSED_LIMIT] += 1
            continue
        if status == OCR_ONLY:
            admitted_ocr_only += 1
        else:
            admitted_conflict += 1
        admitted.append(_span_row(observation, len(admitted), str(status)))

    summary = {
        "version": OCR_ENGINEERING_EVIDENCE_VERSION,
        "min_confidence": round(float(min_confidence), 4),
        "admitted_total": len(admitted),
        "admitted_ocr_only": admitted_ocr_only,
        "admitted_conflict_alternative": admitted_conflict,
        "refused": dict(refused),
    }
    return admitted, summary


def unit_declaration_spans(
    observations: Sequence[OcrObservation],
    *,
    page_uid: str,
    max_spans: int = 4,
) -> list[dict[str, Any]]:
    """Return page-level printed unit declarations recovered by OCR.

    A scanned sheet's unit note is normally not a dimension-value token, so it
    never enters :func:`admitted_dimension_spans`. The annotation detector still
    needs it to establish the page's millimetre authority. These context spans
    are added only to the span set used for view/unit detection; they carry no
    numeric length and therefore never create an annotation.
    """

    from .drawing_views import is_page_unit_declaration

    selected: list[dict[str, Any]] = []
    seen: set[tuple[str, tuple[float, ...]]] = set()
    ordered = sorted(
        observations,
        key=lambda obs: (
            str(obs.region_key),
            int(obs.line_index),
            round(float(obs.bbox[0]), 2),
            round(float(obs.bbox[1]), 2),
        ),
    )
    for observation in ordered:
        if str(observation.page_uid) != str(page_uid):
            continue
        text = str(observation.normalized_text or observation.raw_text or "")
        if not is_page_unit_declaration(text):
            continue
        key = (
            " ".join(text.split()).casefold(),
            tuple(round(float(v), 1) for v in observation.bbox),
        )
        if key in seen:
            continue
        seen.add(key)
        if len(selected) >= max(0, int(max_spans)):
            break
        selected.append(_span_row(observation, len(selected), "unit_declaration_context"))
    return selected


def _canonical_text(text: str) -> str:
    return " ".join(str(text or "").split()).casefold()


def _fusion_status_for(
    observation: OcrObservation,
    observations: Sequence[OcrObservation],
    status_by_observation: Mapping[str, str],
) -> str | None:
    """Resolve fusion status for an observation, including suppressed duplicates.

    A fusion link names the canonical observations it represents. A duplicate
    OCR observation that was suppressed by tiling/overlap can therefore be
    absent from every link even though the same visual token *is* represented.
    Without this fallback such a duplicate is refused as ``unclassified`` while
    the canonical copy may be a title-block-role observation that cannot supply
    a dimension value. The body-tile copy is then silently lost. An overlapping
    same-text observation with an explicit OCR-only/conflict status carries the
    same visual evidence, so its status is adopted. The caller still applies the
    role and confidence gates independently.
    """

    status = status_by_observation.get(str(observation.observation_id))
    if status is not None:
        return status
    canonical = _canonical_text(observation.raw_text)
    if not canonical:
        return None
    for other in observations:
        if other is observation or other.page_uid != observation.page_uid:
            continue
        other_status = status_by_observation.get(str(other.observation_id))
        if other_status not in (OCR_ONLY, CONFLICT):
            continue
        if _canonical_text(other.raw_text) != canonical:
            continue
        if bbox_iou(other.bbox, observation.bbox) >= 0.5:
            return other_status
    return None


def _span_key(text: str, bbox: Sequence[float]) -> tuple[str, float, float, float, float]:
    return (
        " ".join(str(text or "").split()),
        round(float(bbox[0]), 2),
        round(float(bbox[1]), 2),
        round(float(bbox[2]), 2),
        round(float(bbox[3]), 2),
    )


def _admission_for(
    annotation: DimensionAnnotation,
    *,
    fusion_status: str | None,
    linkage: Mapping[str, Any] | None = None,
) -> tuple[str, str, str, bool]:
    """Return ``(admission, reason, level, comparison_admitted)``.

    Only independent native vector geometry plus a grounded scale declaration
    moves an OCR-derived printed value out of the purely advisory class. Even
    then it remains a candidate for human review; it is never a confirmed design
    defect. Comparison admission additionally requires an existing admitted
    element-bound chain (the deterministic comparison subject) and an unambiguous
    OCR-only fusion status. A native/OCR conflict alternative is never admitted
    to a comparison because the native text remains authoritative there.
    """

    corroborated = bool(
        annotation.dimension_line is not None
        and annotation.boundaries is not None
        and annotation.termination
        and annotation.scale_agreement
        and annotation.status == STATUS_SUPPORTED
    )
    binding = dict(linkage if linkage is not None else (annotation.linkage or {}))
    # An admitted chain is itself the authority for the comparison subject and
    # for the printed-mm unit basis. When the OCR observation is bound to that
    # chain by its exact observation id, the annotation's own line-association
    # status is not a second admission gate: the chain already resolved the
    # dimensions independently. The annotation status is still preserved.
    chain_ok = bool(
        binding.get("linkage") == "existing_admitted_chain"
        and binding.get("validation_status") == VALID_OK
        and binding.get("element_mark")
        and binding.get("property_name")
        and (
            binding.get("unit_basis") == "printed_mm_declaration"
            or (
                annotation.printed_unit == "mm"
                and annotation.unit_status
                in ("explicit_drawing_declaration", "explicit_note_notation")
            )
        )
    )
    if chain_ok and fusion_status == OCR_ONLY:
        if corroborated:
            reason = (
                "the printed value was recovered by local OCR and independently "
                "corroborated by native vector geometry, dimension terminations, "
                "scale agreement and an existing admitted element-bound chain; it "
                "was admitted to the existing deterministic V1 type-level "
                "comparison as an advisory human-review candidate, not a confirmed "
                "defect"
            )
        else:
            reason = (
                "the printed value was recovered by local OCR; this standalone "
                "annotation's own line association remains "
                f"{annotation.status}, but the exact OCR observation is bound to "
                "an existing admitted element-bound chain whose independent "
                "native footprint, dimension terminations, scale and printed-mm "
                "unit were validated. It was admitted to the existing deterministic "
                "V1 type-level comparison as an advisory human-review candidate, "
                "not a confirmed defect"
            )
        return (
            ADMISSION_GEOMETRY_CORROBORATED,
            reason,
            ENGINEERING_LEVEL_C,
            True,
        )
    if corroborated:
        reason = (
            "the printed value was recovered by local OCR and independently "
            "corroborated by native vector geometry and scale agreement; no "
            "admitted element-bound chain supplies a comparison subject, so it "
            "remains advisory (Level B) and is not compared. Level C is reserved "
            "for an observation actually admitted to the existing comparison"
        )
        if fusion_status != OCR_ONLY:
            reason += (
                " (the OCR reading is a conflict alternative; native text "
                "remains authoritative)"
            )
        return (
            ADMISSION_GEOMETRY_CORROBORATED,
            reason,
            ENGINEERING_LEVEL_B,
            False,
        )
    if annotation.status in (STATUS_AMBIGUOUS, STATUS_PARTIAL, STATUS_REFUSED):
        return (
            ADMISSION_ADVISORY,
            "the printed value was recovered by local OCR and the existing "
            "deterministic detector could not fully corroborate it; it is "
            "retained as ambiguous advisory evidence",
            ENGINEERING_LEVEL_B,
            False,
        )
    if annotation.status == STATUS_OBSERVED:
        has_context = bool(
            annotation.view_key
            or annotation.note_binding is not None
            or annotation.association is not None
        )
        if has_context:
            return (
                ADMISSION_ADVISORY,
                "the printed value was recovered by local OCR and is associated "
                "with grounded view/context evidence, but no independent "
                "geometry-and-scale corroboration was established; it remains "
                "advisory and is not admitted to a dimensional comparison",
                ENGINEERING_LEVEL_B,
                False,
            )
        return (
            ADMISSION_ADVISORY,
            "the printed value was recovered by local OCR with no corroborating "
            "dimension-line geometry; it is a located advisory observation only",
            ENGINEERING_LEVEL_A,
            False,
        )
    return (
        ADMISSION_ADVISORY,
        "the printed value was recovered by local OCR and is advisory; no "
        "confirmed engineering conclusion is derived from OCR text alone",
        ENGINEERING_LEVEL_A,
        False,
    )


def _link_by_ocr_observation(
    annotation: DimensionAnnotation,
    span: Mapping[str, Any],
    admitted_chains: Iterable[Any] | None,
) -> dict[str, Any] | None:
    """Bind one OCR annotation to the admitted chain built from its reading.

    The binding is the exact OCR observation id, plus the chain's own direction,
    value and printed-mm unit. It does not rely on the annotation's own
    line-association guess, which can legitimately be ambiguous on a small
    footprint while the dual-axis chain admission is unique.
    """

    observation_id = str(span.get("observation_id") or "")
    if not observation_id:
        return None
    expected = "horizontal" if annotation.orientation == "H" else "vertical"
    for chain in admitted_chains or ():
        if getattr(chain, "validation_status", None) != VALID_OK:
            continue
        if str(getattr(chain, "evidence_origin", "native") or "native") != "ocr":
            continue
        # The chain may be OCR-involved only through its printed dimension
        # value(s). Every comparison-relevant context component must be
        # explicitly native; a legacy row without that record fails closed.
        if (
            str(
                getattr(chain, "comparison_context_origin", "") or ""
            ).strip()
            != "native"
        ):
            continue
        component = dict(getattr(chain, "component_provenance", None) or {})
        required_native = (
            "element_mark",
            "element_class_note",
            "unit_declaration",
            "scale",
            "footprint_geometry",
            "leader",
            "dimension_terminations",
        )
        if any(str(component.get(key) or "") != "native" for key in required_native):
            continue
        provenance = dict(getattr(chain, "ocr_provenance", None) or {})
        if str(provenance.get("observation_id") or "") != observation_id:
            continue
        if str(getattr(chain, "direction", "") or "") != expected:
            continue
        try:
            if abs(float(getattr(chain, "value")) - float(annotation.printed_value)) > 0.5:
                continue
        except (TypeError, ValueError):
            continue
        if str(getattr(chain, "unit", "") or "") != "mm":
            continue
        return {
            "linkage": "existing_admitted_chain",
            "chain_key": getattr(chain, "chain_key", None),
            "element_mark": getattr(chain, "element_mark", None),
            "element_type": getattr(chain, "element_type", None),
            "property_name": getattr(chain, "property_name", None),
            "validation_status": getattr(chain, "validation_status", None),
            "unit_basis": getattr(chain, "unit_basis", None),
            "comparison_context_origin": getattr(
                chain, "comparison_context_origin", None
            ),
            "component_provenance": dict(
                getattr(chain, "component_provenance", None) or {}
            ),
            "binding": "ocr_observation_id",
            "new_comparison": False,
            "reason": (
                "the exact OCR observation was bound by observation id to an "
                "existing admitted element chain; the chain's native footprint, "
                "dimension terminations, scale and printed-mm unit were validated "
                "independently, so no second comparison is emitted"
            ),
        }
    return None


def enrich_annotation_provenance(
    detection: DimensionAnnotationDetection,
    admitted_spans: Iterable[Mapping[str, Any]],
    *,
    admitted_chains: Iterable[Any] | None = None,
) -> tuple[DimensionAnnotationDetection, int]:
    """Attach OCR provenance/admission to annotations produced from OCR spans.

    Matching is exact on normalized text and rounded PDF bbox. An annotation
    whose text/bbox does not match an admitted OCR span is left untouched, so a
    native annotation is never relabelled as OCR.

    ``admitted_chains`` lets an OCR annotation be linked to the exact chain built
    from the same OCR observation. The chain remains the single comparison
    authority; the annotation never creates a second comparison.
    """

    index: dict[tuple[str, float, float, float, float], Mapping[str, Any]] = {}
    for span in admitted_spans:
        try:
            key = _span_key(
                str(span.get("text") or ""),
                (
                    float(span.get("x0")),
                    float(span.get("y0")),
                    float(span.get("x1")),
                    float(span.get("y1")),
                ),
            )
        except (TypeError, ValueError):
            continue
        index[key] = span

    enriched: list[DimensionAnnotation] = []
    matched = 0
    for annotation in detection.annotations:
        span = index.get(_span_key(annotation.printed_text, annotation.text_bbox))
        if span is None:
            enriched.append(annotation)
            continue
        matched += 1
        fusion_status = str(span.get("ocr_fusion_status") or "") or None
        chain_linkage = _link_by_ocr_observation(annotation, span, admitted_chains)
        admission, admission_reason, level, comparison_admitted = _admission_for(
            annotation,
            fusion_status=fusion_status,
            linkage=chain_linkage,
        )
        linkage = dict(chain_linkage or annotation.linkage or {})
        comparison_subject = (
            {
                "element_mark": linkage.get("element_mark"),
                "element_type": linkage.get("element_type"),
                "property_name": linkage.get("property_name"),
                "chain_key": linkage.get("chain_key"),
                "unit_basis": linkage.get("unit_basis"),
                "binding": linkage.get("binding"),
                "comparison_context_origin": linkage.get(
                    "comparison_context_origin"
                ),
                "component_provenance": linkage.get("component_provenance"),
            }
            if comparison_admitted
            else None
        )
        provenance = {
            "evidence_origin": "ocr",
            "span_source": "local_ocr",
            "fusion_status": span.get("ocr_fusion_status"),
            "observation_id": span.get("observation_id"),
            "region_id": span.get("region_id"),
            "region_key": span.get("region_key"),
            "confidence": round(float(span.get("ocr_confidence") or 0.0), 4),
            "orientation": span.get("ocr_orientation"),
            "engine": span.get("ocr_engine"),
            "engine_version": span.get("ocr_engine_version"),
            "model_id": span.get("ocr_model_id"),
            "model_sha256": span.get("ocr_model_sha256"),
            "manifest_id": span.get("ocr_manifest_id"),
            "preprocessing": span.get("ocr_preprocessing"),
            "preprocessing_version": span.get("ocr_preprocessing_version"),
            "render_id": span.get("ocr_render_id"),
            "page_uid": span.get("ocr_page_uid"),
            "page_index": span.get("ocr_page_index"),
            "source_file_sha256": span.get("ocr_source_file_sha256"),
            "raw_text": span.get("ocr_raw_text"),
            "normalized_text": span.get("ocr_normalized_text"),
        }
        evidence = {
            **dict(annotation.evidence),
            "evidence_origin": "ocr",
            "span_source": "local_ocr",
            # Semantic version of the OCR engineering interpretation persisted on
            # this row. Raw OCR observations/cache entries are versioned
            # separately; this marker governs only the derived admission.
            "ocr_engineering_version": OCR_ENGINEERING_EVIDENCE_VERSION,
            "ocr_provenance": provenance,
            "engineering_admission": admission,
            "engineering_admission_reason": admission_reason,
            "engineering_level": level,
            # OCR text alone never establishes comparison eligibility. Only a
            # geometry-corroborated, element-bound, OCR-only observation is
            # admitted, and even then it is an advisory candidate.
            "ocr_comparison_eligible": comparison_admitted,
            "comparison_admission": (
                COMPARISON_ADMITTED
                if comparison_admitted
                else COMPARISON_NOT_ADMITTED
            ),
            "comparison_subject": comparison_subject,
        }
        reason = f"{annotation.reason}; {admission_reason}"
        enriched.append(
            replace(
                annotation,
                evidence=evidence,
                reason=reason,
                comparison_eligible=comparison_admitted,
                linkage=(chain_linkage or annotation.linkage),
            )
        )
    return (
        replace(detection, annotations=tuple(enriched)),
        matched,
    )


def comparison_candidate_spans(
    span_rows: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """OCR-only dimension values that may be tested by the tagged-chain detector.

    A native/OCR conflict is deliberately excluded: the native text is
    authoritative there and the OCR alternative is advisory annotation evidence
    only. The chain detector still applies every independent geometric gate.

    Only the exact numeric format the chain parser supports is a candidate. A
    surface "contains a digit" test is not sufficient: ``S2`` is an element
    mark, ``5000 mm`` is a unit declaration, and a class note containing digits
    is context text. None of them may be promoted into a dimension-number slot
    and thereby establish a comparison subject. The OCR role must also be one
    that can carry a dimension value; title-block/reference/note text cannot.
    """

    out: list[dict[str, Any]] = []
    for span in span_rows:
        if str(span.get("ocr_fusion_status") or "") != OCR_ONLY:
            continue
        if str(span.get("evidence_origin") or "") != "ocr":
            continue
        role = str(span.get("ocr_role") or "").strip().lower()
        if role not in _DIMENSION_VALUE_ROLES:
            continue
        if not is_supported_dimension_number_text(str(span.get("text") or "")):
            continue
        out.append(dict(span))
    return out


def ocr_annotation_evidence_is_current(evidence: Mapping[str, Any] | None) -> bool:
    """Whether persisted annotation evidence carries the current OCR contract.

    A native annotation (no OCR origin) is not governed by this check. An
    OCR-origin annotation must record the exact OCR engineering-evidence version
    that produced its admission/level labels; a legacy row without that marker is
    preserved but is not current OCR-assisted engineering evidence.
    """

    if not isinstance(evidence, Mapping):
        return False
    if str(evidence.get("evidence_origin") or "") != "ocr":
        return True
    if str(evidence.get("ocr_engineering_version") or "") != (
        OCR_ENGINEERING_EVIDENCE_VERSION
    ):
        return False
    provenance = evidence.get("ocr_provenance")
    return isinstance(provenance, Mapping) and bool(provenance)


def count_ocr_annotations(
    annotations: Sequence[DimensionAnnotation],
) -> dict[str, int]:
    """Bounded accounting for one page's OCR-derived annotations."""

    counts = {
        "ocr_annotations": 0,
        "ocr_supported": 0,
        "ocr_observed": 0,
        "ocr_ambiguous": 0,
        "ocr_advisory": 0,
        "ocr_comparison_admitted": 0,
    }
    for annotation in annotations:
        evidence = dict(annotation.evidence)
        if str(evidence.get("evidence_origin") or "") != "ocr":
            continue
        counts["ocr_annotations"] += 1
        admission = str(evidence.get("engineering_admission") or "")
        if admission == ADMISSION_GEOMETRY_CORROBORATED:
            counts["ocr_supported"] += 1
        elif annotation.status == STATUS_OBSERVED:
            counts["ocr_observed"] += 1
        elif annotation.status == STATUS_AMBIGUOUS:
            counts["ocr_ambiguous"] += 1
        else:
            counts["ocr_advisory"] += 1
        if bool(evidence.get("ocr_comparison_eligible")):
            counts["ocr_comparison_admitted"] += 1
    return counts


__all__ = [
    "ADMISSION_ADVISORY",
    "ADMISSION_CONFLICT_ALTERNATIVE",
    "ADMISSION_GEOMETRY_CORROBORATED",
    "ADMISSION_OCR_ONLY",
    "COMPARISON_ADMITTED",
    "COMPARISON_NOT_ADMITTED",
    "ENGINEERING_LEVEL_A",
    "ENGINEERING_LEVEL_B",
    "ENGINEERING_LEVEL_C",
    "OCR_ENGINEERING_EVIDENCE_VERSION",
    "admitted_dimension_spans",
    "comparison_candidate_spans",
    "count_ocr_annotations",
    "enrich_annotation_provenance",
    "ocr_annotation_evidence_is_current",
]
