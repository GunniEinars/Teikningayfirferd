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
from .ocr_evidence import OcrObservation
from .ocr_fusion import AGREEMENT, CONFLICT, OCR_ONLY, FusionResult, observation_to_span

OCR_ENGINEERING_EVIDENCE_VERSION = "1.0.0"

ADMISSION_OCR_ONLY = "ocr_only"
ADMISSION_CONFLICT_ALTERNATIVE = "conflict_alternative"
ADMISSION_GEOMETRY_CORROBORATED = "geometry_corroborated"
ADMISSION_ADVISORY = "advisory_ocr_text"

_REFUSED_AGREEMENT = "refused_native_agreement"
_REFUSED_LOW_CONFIDENCE = "refused_low_confidence"
_REFUSED_NON_NUMERIC = "refused_non_numeric"
_REFUSED_UNCLASSIFIED = "refused_unclassified"
_REFUSED_LIMIT = "refused_span_limit"


def _has_numeric_content(text: str) -> bool:
    return any(ch.isdigit() for ch in str(text or ""))


def _span_row(observation: OcrObservation, index: int, status: str) -> dict[str, Any]:
    span = observation_to_span(observation, index)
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
        status = status_by_observation.get(str(observation.observation_id))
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


def _span_key(text: str, bbox: Sequence[float]) -> tuple[str, float, float, float, float]:
    return (
        " ".join(str(text or "").split()),
        round(float(bbox[0]), 2),
        round(float(bbox[1]), 2),
        round(float(bbox[2]), 2),
        round(float(bbox[3]), 2),
    )


def _admission_for(annotation: DimensionAnnotation) -> tuple[str, str]:
    """Return ``(admission, reason)`` for an OCR-derived annotation.

    Only independent native vector geometry plus a grounded scale declaration
    moves an OCR-derived printed value out of the purely advisory class. Even
    then it remains a candidate for human review; it is never a confirmed
    design defect and it is never made comparison-eligible here.
    """

    corroborated = bool(
        annotation.dimension_line is not None
        and annotation.boundaries is not None
        and annotation.termination
        and annotation.scale_agreement
        and annotation.status == STATUS_SUPPORTED
    )
    if corroborated:
        return (
            ADMISSION_GEOMETRY_CORROBORATED,
            "the printed value was recovered by local OCR and independently "
            "corroborated by native vector geometry and scale agreement; it "
            "remains a candidate for human review, not a confirmed defect",
        )
    if annotation.status in (STATUS_AMBIGUOUS, STATUS_PARTIAL, STATUS_REFUSED):
        return (
            ADMISSION_ADVISORY,
            "the printed value was recovered by local OCR and the existing "
            "deterministic detector could not fully corroborate it; it is "
            "retained as ambiguous advisory evidence",
        )
    if annotation.status == STATUS_OBSERVED:
        return (
            ADMISSION_ADVISORY,
            "the printed value was recovered by local OCR with no corroborating "
            "dimension-line geometry; it is a located advisory observation only",
        )
    return (
        ADMISSION_ADVISORY,
        "the printed value was recovered by local OCR and is advisory; no "
        "confirmed engineering conclusion is derived from OCR text alone",
    )


def enrich_annotation_provenance(
    detection: DimensionAnnotationDetection,
    admitted_spans: Iterable[Mapping[str, Any]],
) -> tuple[DimensionAnnotationDetection, int]:
    """Attach OCR provenance/admission to annotations produced from OCR spans.

    Matching is exact on normalized text and rounded PDF bbox. An annotation
    whose text/bbox does not match an admitted OCR span is left untouched, so a
    native annotation is never relabelled as OCR.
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
        admission, admission_reason = _admission_for(annotation)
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
            "ocr_provenance": provenance,
            "engineering_admission": admission,
            "engineering_admission_reason": admission_reason,
            # OCR text alone never establishes comparison eligibility.
            "ocr_comparison_eligible": False,
        }
        reason = f"{annotation.reason}; {admission_reason}"
        enriched.append(
            replace(
                annotation,
                evidence=evidence,
                reason=reason,
                comparison_eligible=False,
            )
        )
    return (
        replace(detection, annotations=tuple(enriched)),
        matched,
    )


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
    }
    for annotation in annotations:
        if str(dict(annotation.evidence).get("evidence_origin") or "") != "ocr":
            continue
        counts["ocr_annotations"] += 1
        admission = str(
            dict(annotation.evidence).get("engineering_admission") or ""
        )
        if admission == ADMISSION_GEOMETRY_CORROBORATED:
            counts["ocr_supported"] += 1
        elif annotation.status == STATUS_OBSERVED:
            counts["ocr_observed"] += 1
        elif annotation.status == STATUS_AMBIGUOUS:
            counts["ocr_ambiguous"] += 1
        else:
            counts["ocr_advisory"] += 1
    return counts


__all__ = [
    "ADMISSION_ADVISORY",
    "ADMISSION_CONFLICT_ALTERNATIVE",
    "ADMISSION_GEOMETRY_CORROBORATED",
    "ADMISSION_OCR_ONLY",
    "OCR_ENGINEERING_EVIDENCE_VERSION",
    "admitted_dimension_spans",
    "count_ocr_annotations",
    "enrich_annotation_provenance",
]
