"""Cross-producer finding provenance.

A logical engineering observation can be produced by more than one execution
pathway: ordinary V1 detection, the deterministic V2 engineering pipeline, or a
visual/provider discovery pass.  The durable ``visual_findings`` table keeps one
row per ``(run_id, fingerprint)`` because the fingerprint identifies the stable
engineering claim, not the producer.  Before this module, the last writer
silently overwrote the earlier producer's machine interpretation (scope,
``evidence_class``, provider attribution and evidence metadata).

This module keeps the logical row but preserves every producer's evidence in a
``provenance_variants`` object inside the existing ``comparison_json`` column.
The projected machine fields (the row's display/attribution fields) are chosen
by a deterministic, order-independent ranking of *evidence quality* rather than
by whichever producer happened to write last.  No schema change and no second
finding store is introduced.

The claim digest deliberately covers the engineering claim (subject, values,
anchors, scope, category/severity/confidence) and excludes producer-specific
metadata.  A producer switch therefore does not invalidate a human review when
the claim is unchanged; a genuinely changed machine claim does.
"""

from __future__ import annotations

from typing import Any, Mapping

from .index_store import stable_hash

PRODUCER_V1_NATIVE = "v1_native"
PRODUCER_V1_DUPLICATE_SUBMISSION = "v1_duplicate_submission"
PRODUCER_V1_OCR_ASSISTED = "v1_ocr_assisted"
PRODUCER_V2_DETERMINISTIC = "v2_deterministic"
PRODUCER_VISUAL_DISCOVERY = "visual_discovery"
PRODUCER_UNKNOWN = "unknown"

DETERMINISTIC_PRODUCERS = frozenset(
    {
        PRODUCER_V1_NATIVE,
        PRODUCER_V1_DUPLICATE_SUBMISSION,
        PRODUCER_V1_OCR_ASSISTED,
        PRODUCER_V2_DETERMINISTIC,
    }
)

_ORIGIN_NATIVE = "native_dimension_comparison"
_ORIGIN_DUPLICATE_SUBMISSION = "duplicate_submission_comparison"
_ORIGIN_V1_OCR_ASSISTED = "v1_ocr_assisted_comparison"
_ORIGIN_V2_DETERMINISTIC = "v2_deterministic_comparison"
_ORIGIN_VISUAL = "visual_discovery"

_AUTHORITY_RANK = {
    "verified_native": 3,
    "ai_supported_candidate": 2,
    "no_source_evidence": 1,
}
_EVIDENCE_CLASS_RANK = {
    "verified": 3,
    "native_geometry_layout_correspondence": 3,
    "native_geometry_mark_association": 3,
    "extracted": 2,
    "interpreted": 1,
    "unvalidated": 0,
}


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def producer_key(
    comparison: Mapping[str, Any],
    *,
    provider: str | None = None,
    skill_id: str | None = None,
) -> str:
    """Classify the actual producing pathway from persisted evidence.

    Explicit pipeline markers win.  Otherwise the comparison's evidence provenance
    is used; a provider is only treated as a visual producer when the evidence did
    not come from the deterministic dimension skill.  Nothing is inferred from the
    container phase alone, because a deterministic V1/V2 comparison may legitimately
    be stored in a materialization container.
    """
    pipeline = _text(
        comparison.get("pipeline") or comparison.get("comparison_pipeline")
    ).strip()
    if pipeline == PRODUCER_V1_OCR_ASSISTED:
        # OCR-assisted V1 is deterministic, but it is a distinct producer with
        # its own evidence authority. It must never be projected as V2 or as a
        # purely native V1 comparison.
        return PRODUCER_V1_OCR_ASSISTED
    if pipeline == PRODUCER_V1_DUPLICATE_SUBMISSION:
        # Native geometry, but a distinct correspondence scope. It must not be
        # conflated with a same-sheet mark comparison.
        return PRODUCER_V1_DUPLICATE_SUBMISSION
    if pipeline == PRODUCER_V1_NATIVE or comparison.get(
        "native_dimension_comparison_version"
    ):
        return PRODUCER_V1_NATIVE
    if pipeline == PRODUCER_V2_DETERMINISTIC:
        return PRODUCER_V2_DETERMINISTIC

    origin = _text(comparison.get("origin")).strip()
    authority = _text(comparison.get("evidence_authority")).strip()
    evidence_class = _text(comparison.get("evidence_class")).strip().lower()
    scope = _text(comparison.get("scope")).strip()

    if origin == "skill:dimension_consistency" and (
        evidence_class in {"verified", "extracted"}
        or authority == "verified_native"
        or scope == "type_level"
    ):
        return PRODUCER_V2_DETERMINISTIC
    if origin == "visual_discovery":
        return PRODUCER_VISUAL_DISCOVERY
    if provider and provider not in {"deterministic", "none"}:
        return PRODUCER_VISUAL_DISCOVERY
    if evidence_class in {"interpreted", "unvalidated"}:
        return PRODUCER_VISUAL_DISCOVERY
    if authority == "ai_supported_candidate":
        return PRODUCER_VISUAL_DISCOVERY
    return PRODUCER_UNKNOWN


def origin_for_producer(producer: str, *, fallback: str | None = None) -> str:
    if producer == PRODUCER_V1_NATIVE:
        return _ORIGIN_NATIVE
    if producer == PRODUCER_V1_DUPLICATE_SUBMISSION:
        return _ORIGIN_DUPLICATE_SUBMISSION
    if producer == PRODUCER_V1_OCR_ASSISTED:
        return _ORIGIN_V1_OCR_ASSISTED
    if producer == PRODUCER_V2_DETERMINISTIC:
        return _ORIGIN_V2_DETERMINISTIC
    if producer == PRODUCER_VISUAL_DISCOVERY:
        return _ORIGIN_VISUAL
    return fallback or _ORIGIN_VISUAL


def is_deterministic_origin(origin: str | None) -> bool:
    return origin in {
        _ORIGIN_NATIVE,
        _ORIGIN_DUPLICATE_SUBMISSION,
        _ORIGIN_V1_OCR_ASSISTED,
        _ORIGIN_V2_DETERMINISTIC,
    }


def _anchor_claim(anchor: Any) -> dict[str, Any] | None:
    """A producer-independent projection of one evidence anchor.

    V1 anchors store ``value``/``raw_value`` directly; V2 anchors may nest the
    canonical value under ``normalized_value``.  Both are reduced to the same
    claim fields so a producer switch with identical evidence produces the same
    digest.
    """
    if not isinstance(anchor, Mapping):
        return None
    normalized = anchor.get("normalized_value")
    normalized_map = normalized if isinstance(normalized, Mapping) else {}
    value = anchor.get("value")
    if value is None:
        value = normalized_map.get("value")
    unit = anchor.get("unit") or normalized_map.get("unit")
    raw = anchor.get("raw_value")
    if raw is None:
        raw = anchor.get("observed_label")
    basis = anchor.get("basis") or anchor.get("image_evidence")
    validation = anchor.get("validation_status") or anchor.get(
        "verification_status"
    )
    return {
        "page_uid": _text(anchor.get("page_uid")),
        "source_identifier": _text(anchor.get("source_identifier")),
        "element_identifier": _text(anchor.get("element_identifier")),
        "property_name": _text(anchor.get("property_name")),
        "direction": _text(anchor.get("direction")),
        "raw_value": _text(raw),
        "value": value,
        "unit": _text(unit),
        "basis": _text(basis),
        "validation_status": _text(validation),
        "pdf_x": anchor.get("pdf_x"),
        "pdf_y": anchor.get("pdf_y"),
    }


def _claim_anchor(anchor: Any) -> dict[str, Any] | None:
    """The part of an anchor that can materially change the engineering claim.

    Coordinates, raw formatting and display labels are acquisition/rendering
    details. They remain preserved in the producer variant, but two producers
    locating the same reading a few points apart have not made a different claim.
    """
    projected = _anchor_claim(anchor)
    if projected is None:
        return None
    return {
        key: projected[key]
        for key in (
            "page_uid", "source_identifier", "element_identifier",
            "property_name", "direction", "value", "unit", "basis",
            "validation_status",
        )
    }


def claim_digest(
    *,
    category: str | None,
    severity: str | None,
    confidence: str | None,
    comparison: Mapping[str, Any],
) -> str:
    """Deterministic digest of the engineering claim a reviewer decided on.

    Producer text, provider attribution, display title, coordinates, scope label
    and provenance metadata are excluded.  Evidence class is excluded because it
    describes acquisition, not the compared engineering values; the anchors' basis
    and validation are included.
    """
    targets = comparison.get("target_identifiers")
    target_list = (
        sorted(_text(t) for t in targets)
        if isinstance(targets, (list, tuple))
        else []
    )
    return stable_hash(
        "visual-finding-claim",
        _text(category),
        _text(severity),
        _text(confidence),
        _text(comparison.get("element_identifier")),
        _text(comparison.get("property_name")),
        _text(comparison.get("direction")),
        _claim_anchor(comparison.get("source")),
        _claim_anchor(comparison.get("target")),
        target_list,
        comparison.get("delta"),
    )


def _variant_rank(variant: Mapping[str, Any]) -> tuple:
    comparison = variant.get("comparison")
    comparison = comparison if isinstance(comparison, Mapping) else {}
    authority = _text(comparison.get("evidence_authority"))
    evidence_class = _text(comparison.get("evidence_class")).lower()
    source = _anchor_claim(comparison.get("source"))
    target = _anchor_claim(comparison.get("target"))
    completeness = 0
    for anchor in (source, target):
        if not anchor:
            continue
        for key in ("page_uid", "value", "unit", "basis", "validation_status"):
            if anchor.get(key) not in (None, ""):
                completeness += 1
    producer = _text(variant.get("producer"))
    display = " ".join(
        _text(variant.get(key))
        for key in ("title_is", "summary_is", "detail_is", "uncertainty_is")
    ).casefold()
    display_scope = (
        1
        if any(token in display for token in (
            "gerðarstig", "gerdarstig", "skilgreindri gerð",
            "skilgreindri gerd", "type-level", "type_level",
        ))
        else 0
    )
    return (
        _AUTHORITY_RANK.get(authority, 0),
        _EVIDENCE_CLASS_RANK.get(evidence_class, 0),
        1 if producer in DETERMINISTIC_PRODUCERS else 0,
        completeness,
        1 if _text(comparison.get("scope")) else 0,
        display_scope,
        # The producer that actually observed an OCR-corroborated value owns the
        # canonical projection. A legacy/misclassified V2 variant of the same
        # claim must not outrank it merely because both are deterministic.
        1
        if producer == PRODUCER_V1_OCR_ASSISTED
        and bool(comparison.get("ocr_assisted"))
        else 0,
        # When two producers carry equivalent verified evidence, the direct
        # persisted native acquisition is not a second, independently acquired
        # observation: it is the same evidence before the V2 re-projection. Prefer
        # it as the canonical projection *only after* all evidence-quality,
        # validation, completeness and scope comparisons have tied. This is not a
        # blanket native-over-V2 precedence: weaker/incomplete native evidence
        # still loses on the earlier ranks.
        1 if producer == PRODUCER_V1_NATIVE else 0,
        # Stable, order-independent final tie-break.
        tuple(sorted((_text(k), _text(v)) for k, v in comparison.items()
                     if isinstance(v, (str, int, float, bool)))),
    )


def _variant_from(
    comparison: Mapping[str, Any],
    *,
    producer: str,
    provider: str | None,
    model: str | None,
    prompt_version: str | None,
    response_schema_version: str | None,
    skill_id: str | None,
    skill_version: str | None,
    category: str | None,
    severity: str | None,
    confidence: str | None,
    title_is: str | None,
    summary_is: str | None,
    detail_is: str | None,
    uncertainty_is: str | None,
) -> dict[str, Any]:
    payload = {
        k: v
        for k, v in comparison.items()
        if k not in {"provenance_variants", "projection_producer",
                     "machine_claim_digest", "provenance_class"}
    }
    return {
        "producer": producer,
        "comparison": payload,
        "provider": provider,
        "model": model,
        "prompt_version": prompt_version,
        "response_schema_version": response_schema_version,
        "skill_id": skill_id,
        "skill_version": skill_version,
        "category": category,
        "severity": severity,
        "confidence": confidence,
        "title_is": title_is,
        "summary_is": summary_is,
        "detail_is": detail_is,
        "uncertainty_is": uncertainty_is,
    }


def _existing_variants(
    existing_comparison: Mapping[str, Any],
    existing_row: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    if not existing_comparison and not existing_row:
        # First write: do not invent an "unknown" variant from an empty row.
        return {}
    raw = existing_comparison.get("provenance_variants")
    if isinstance(raw, Mapping):
        return {
            str(key): dict(value)
            for key, value in raw.items()
            if isinstance(value, Mapping)
        }
    producer = producer_key(
        existing_comparison,
        provider=existing_row.get("provider"),
        skill_id=existing_row.get("skill_id"),
    )
    return {
        producer: _variant_from(
            existing_comparison,
            producer=producer,
            provider=existing_row.get("provider"),
            model=existing_row.get("model"),
            prompt_version=existing_row.get("prompt_version"),
            response_schema_version=existing_row.get("response_schema_version"),
            skill_id=existing_row.get("skill_id"),
            skill_version=existing_row.get("skill_version"),
            category=existing_row.get("category"),
            severity=existing_row.get("severity"),
            confidence=existing_row.get("confidence"),
            title_is=existing_row.get("title_is"),
            summary_is=existing_row.get("summary_is"),
            detail_is=existing_row.get("detail_is"),
            uncertainty_is=existing_row.get("uncertainty_is"),
        )
    }


def _canonical_comparison(
    variants: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Project one canonical interpretation from all producer variants.

    Ranking uses evidence authority, evidence class, deterministic acquisition,
    anchor completeness and scope presence.  The final tie-break is a stable
    serialisation, never insertion order.  Missing additive keys (for example a
    V2 variant that did not label ``scope``) are filled from the other variants so
    no valid evidence silently disappears.
    """
    ordered = sorted(
        variants.items(),
        key=lambda item: (_variant_rank(item[1]), item[0]),
        reverse=True,
    )
    _best_key, best = ordered[0]
    comparison = dict(best.get("comparison") or {})
    comparison["provenance_variants"] = {
        key: dict(value) for key, value in sorted(variants.items())
    }
    comparison["projection_producer"] = _text(best.get("producer"))
    best_comparison = best.get("comparison")
    best_comparison = (
        best_comparison if isinstance(best_comparison, Mapping) else {}
    )
    best_evidence_class = _text(
        best_comparison.get("evidence_class")
    ).strip().lower()
    best_authority = _text(best_comparison.get("evidence_authority"))
    best_ocr_assisted = bool(best_comparison.get("ocr_assisted"))
    if _text(best.get("producer")) == PRODUCER_V1_OCR_ASSISTED or (
        _text(best.get("producer")) in DETERMINISTIC_PRODUCERS
        and best_ocr_assisted
        and best_authority == "ocr_corroborated_candidate"
    ):
        comparison["provenance_class"] = "deterministic_ocr_corroborated"
    elif _text(best.get("producer")) in DETERMINISTIC_PRODUCERS:
        comparison["provenance_class"] = (
            "deterministic_ai_supported"
            if best_evidence_class in {"interpreted", "unvalidated"}
            or best_authority == "ai_supported_candidate"
            else "deterministic_native"
        )
    elif _text(best.get("producer")) == PRODUCER_VISUAL_DISCOVERY:
        comparison["provenance_class"] = "provider_visual"
    else:
        comparison["provenance_class"] = "unknown"
    # Fill additive evidence fields from weaker variants when the canonical
    # variant omitted them. Conflicting non-empty values are never overwritten.
    for _key, variant in ordered[1:]:
        other = variant.get("comparison")
        if not isinstance(other, Mapping):
            continue
        for field, value in other.items():
            if field in {
                "provenance_variants", "projection_producer",
                "machine_claim_digest", "provenance_class", "pipeline",
                "comparison_pipeline", "origin", "evidence_class",
                "evidence_authority",
            }:
                continue
            if comparison.get(field) in (None, "", [], {}):
                comparison[field] = value
    if not comparison.get("pipeline") and not comparison.get(
        "comparison_pipeline"
    ):
        comparison["pipeline"] = _text(best.get("producer"))
    comparison["machine_claim_digest"] = claim_digest(
        category=_text(best.get("category")) or None,
        severity=_text(best.get("severity")) or None,
        confidence=_text(best.get("confidence")) or None,
        comparison=comparison,
    )
    return comparison, dict(best)


def merge_producer_finding(
    *,
    existing_comparison: Mapping[str, Any] | None,
    existing_row: Mapping[str, Any] | None,
    incoming_comparison: Mapping[str, Any] | None,
    producer: str,
    provider: str | None,
    model: str | None,
    prompt_version: str | None,
    response_schema_version: str | None,
    skill_id: str | None,
    skill_version: str | None,
    category: str | None,
    severity: str | None,
    confidence: str | None,
    title_is: str | None,
    summary_is: str | None,
    detail_is: str | None,
    uncertainty_is: str | None,
) -> tuple[dict[str, Any], dict[str, Any], str, str | None]:
    """Return the merged comparison, canonical display fields and claim digest.

    The fourth value is the previous stored claim digest (``None`` for a new row
    or a legacy row without one).
    """
    existing_comparison = dict(existing_comparison or {})
    if existing_row is not None and hasattr(existing_row, "keys"):
        existing_row = {key: existing_row[key] for key in existing_row.keys()}
    else:
        existing_row = dict(existing_row or {})
    incoming_comparison = dict(incoming_comparison or {})
    variants = _existing_variants(existing_comparison, existing_row)
    # An incoming producer refreshes its own variant only; other producers'
    # evidence is retained verbatim.
    variants[producer] = _variant_from(
        incoming_comparison,
        producer=producer,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        response_schema_version=response_schema_version,
        skill_id=skill_id,
        skill_version=skill_version,
        category=category,
        severity=severity,
        confidence=confidence,
        title_is=title_is,
        summary_is=summary_is,
        detail_is=detail_is,
        uncertainty_is=uncertainty_is,
    )
    merged, best = _canonical_comparison(variants)
    previous_digest = existing_comparison.get("machine_claim_digest")
    if not previous_digest and existing_row:
        previous_digest = claim_digest(
            category=_text(existing_row.get("category")) or None,
            severity=_text(existing_row.get("severity")) or None,
            confidence=_text(existing_row.get("confidence")) or None,
            comparison=existing_comparison,
        )
    canonical = {
        "category": _text(best.get("category")) or None,
        "severity": _text(best.get("severity")) or None,
        "confidence": _text(best.get("confidence")) or None,
        "title_is": _text(best.get("title_is")) or None,
        "summary_is": _text(best.get("summary_is")) or None,
        "detail_is": _text(best.get("detail_is")) or None,
        "uncertainty_is": _text(best.get("uncertainty_is")) or None,
        "provider": _text(best.get("provider")) or None,
        "model": _text(best.get("model")) or None,
        "prompt_version": _text(best.get("prompt_version")) or None,
        "response_schema_version": (
            _text(best.get("response_schema_version")) or None
        ),
        "skill_id": _text(best.get("skill_id")) or None,
        "skill_version": _text(best.get("skill_version")) or None,
    }
    if _text(best.get("producer")) in DETERMINISTIC_PRODUCERS:
        # A deterministic comparison is never presented as a provider call.
        canonical["provider"] = "deterministic"
        canonical["model"] = None
    return merged, canonical, merged["machine_claim_digest"], (
        _text(previous_digest) or None
    )


def provenance_summary(comparison: Mapping[str, Any]) -> dict[str, Any]:
    """A bounded, read-only projection for the review contract/report."""
    variants = comparison.get("provenance_variants")
    items: list[dict[str, Any]] = []
    if isinstance(variants, Mapping):
        for key, variant in sorted(variants.items()):
            if not isinstance(variant, Mapping):
                continue
            comp = variant.get("comparison")
            comp = comp if isinstance(comp, Mapping) else {}
            items.append(
                {
                    "producer": _text(variant.get("producer")),
                    "provider": _text(variant.get("provider")) or None,
                    "model": _text(variant.get("model")) or None,
                    "scope": comp.get("scope"),
                    "evidence_authority": comp.get("evidence_authority"),
                    "evidence_class": comp.get("evidence_class"),
                    "source_page_uid": comp.get("source_page_uid"),
                    "target_page_uid": comp.get("target_page_uid"),
                }
            )
    return {
        "producer": _text(comparison.get("projection_producer")) or None,
        "provenance_class": _text(comparison.get("provenance_class")) or None,
        "variants": items,
    }


__all__ = [
    "PRODUCER_V1_NATIVE",
    "PRODUCER_V1_DUPLICATE_SUBMISSION",
    "PRODUCER_V1_OCR_ASSISTED",
    "PRODUCER_V2_DETERMINISTIC",
    "PRODUCER_VISUAL_DISCOVERY",
    "PRODUCER_UNKNOWN",
    "DETERMINISTIC_PRODUCERS",
    "claim_digest",
    "is_deterministic_origin",
    "merge_producer_finding",
    "origin_for_producer",
    "producer_key",
    "provenance_summary",
]
