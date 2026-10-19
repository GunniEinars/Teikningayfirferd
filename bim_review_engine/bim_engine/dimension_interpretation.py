"""Offline request construction for selective dimension interpretation.

The milestone authorises no new live provider transmission. This module only
builds a bounded, source-grounded task description from native evidence. It is
pure: no network, no credential access, no comparison admission. A future
provider experiment must pass through source-bound project consent and a
separately reviewed benchmark; a model answer is always a *proposal* that the
deterministic engine must validate against the cited native evidence.
"""

from __future__ import annotations

from typing import Any, Mapping

__all__ = [
    "DIMENSION_INTERPRETATION_VERSION",
    "REFERENCE_INTERPRETATION_VERSION",
    "build_dimension_interpretation_task",
    "build_reference_interpretation_task",
    "validate_reference_proposal",
]

DIMENSION_INTERPRETATION_VERSION = "1.0.0"
REFERENCE_INTERPRETATION_VERSION = "1.0.0"

#: Preserve the currently working API model identifier. The human-facing
#: release label is a proposal only and requires official provider verification
#: before any dispatch.
API_MODEL_IDENTIFIER = "deepseek-flash"
PROPOSED_RELEASE_LABEL = "DeepSeek V4.1 Flash 1017 (proposal; provider verification pending)"


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def build_dimension_interpretation_task(
    annotation: Mapping[str, Any],
    *,
    page_context: Mapping[str, Any] | None = None,
    alternatives: list[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a deterministic, provider-neutral interpretation task.

    The task contains only the annotation's own printed value, reconstructed
    geometry, declared-scale evidence, recorded ambiguity and optional local
    page context. It deliberately does not contain a proposed comparison,
    element instance identity or a yes/no admission question.
    """
    source_evidence = {
        "printed_text": annotation.get("printed_text"),
        "printed_value": annotation.get("printed_value"),
        "printed_unit": annotation.get("printed_unit"),
        "unit_status": annotation.get("unit_status") or "unresolved",
        "orientation": annotation.get("orientation"),
        "text_bbox": annotation.get("text_bbox"),
        "dimension_line": annotation.get("dimension_line"),
        "boundaries": annotation.get("boundaries")
        or [annotation.get("boundary0"), annotation.get("boundary1")],
        "span_pt": annotation.get("span_pt"),
        "declared_scale_denominator": annotation.get("declared_scale_denominator"),
        "scale_error": annotation.get("scale_error"),
        "scale_agreement": annotation.get("scale_agreement"),
        "view_key": annotation.get("view_key"),
        "view_assignment": annotation.get("view_assignment"),
        "view_scale_status": annotation.get("view_scale_status"),
        "applicable_scales": annotation.get("applicable_scales"),
        "scale_authority": annotation.get("scale_authority"),
        "annotation_kind": annotation.get("annotation_kind"),
        "property_status": annotation.get("property_status"),
        "termination": annotation.get("termination"),
        "association": annotation.get("association"),
        "note_binding": annotation.get("note_binding"),
        "alternatives": alternatives if alternatives is not None else annotation.get("alternatives"),
    }
    context = _plain(page_context or {})
    return {
        "type": "dimension_interpretation_task",
        "version": DIMENSION_INTERPRETATION_VERSION,
        "api_model_identifier": API_MODEL_IDENTIFIER,
        "proposed_release_label": PROPOSED_RELEASE_LABEL,
        "live_dispatch_authorized": False,
        "proposal_only": True,
        "may_create_comparison": False,
        "question": (
            "Given this actual printed dimension annotation and its native "
            "geometry, which engineering property, if any, does the printed "
            "value most plausibly describe? Cite the source evidence and list "
            "any competing interpretations. Do not invent an element identity."
        ),
        "required_answer_shape": {
            "property_hypothesis": "string or null",
            "confidence": "low | medium | high",
            "source_evidence_citations": "list of exact field names and values",
            "competing_interpretations": "list of strings",
            "missing_source_evidence": "list of strings",
            "must_not_claim": [
                "a physical element instance identity",
                "a cross-drawing counterpart",
                "an admitted comparison",
            ],
        },
        "source_evidence": _plain(source_evidence),
        "page_context": context,
        "engine_validation_rule": (
            "The deterministic engine validates any proposal against the cited "
            "native evidence. A proposal alone never admits a property, identity "
            "or comparison."
        ),
    }


def build_reference_interpretation_task(
    link: Mapping[str, Any],
    *,
    source_context: Mapping[str, Any] | None = None,
    target_candidate_context: list[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build an offline task for an unresolved printed view reference.

    The task is built only from the Phase 20 projection: the source printed
    callout, its grounded source view, the resolved target page (when unique),
    the printed target-view candidates, and any explicit type-level subject
    already observed. It asks for a *proposal* about printed correspondence or
    meaning. It never authorizes a dispatch, an element identity, a property
    comparison or a Findings change.
    """

    target = link.get("target_view_resolution") or {}
    return {
        "type": "reference_interpretation_task",
        "version": REFERENCE_INTERPRETATION_VERSION,
        "api_model_identifier": API_MODEL_IDENTIFIER,
        "proposed_release_label": PROPOSED_RELEASE_LABEL,
        "live_dispatch_authorized": False,
        "proposal_only": True,
        "may_create_comparison": False,
        "may_create_finding": False,
        "question": (
            "Given only the printed callout, its grounded source view and the "
            "listed printed target-view candidates, which candidate (if any) is "
            "the most plausible printed target of this callout? Cite exact "
            "source fields. If the evidence is insufficient, answer null. Do not "
            "invent an element identity, a property meaning or a comparison."
        ),
        "required_answer_shape": {
            "target_view_key_hypothesis": "string or null",
            "target_page_uid_hypothesis": "string or null",
            "correspondence_hypothesis": "string or null",
            "confidence": "low | medium | high",
            "source_evidence_citations": "list of exact field names and values",
            "competing_interpretations": "list of strings",
            "missing_source_evidence": "list of strings",
            "must_not_claim": [
                "a physical element instance identity",
                "an engineering property meaning",
                "an admitted comparison",
                "a verified design defect",
            ],
        },
        "source_evidence": _plain(
            {
                "link_key": link.get("link_key"),
                "reference_id": link.get("reference_id"),
                "printed_marker_label": link.get("printed_marker_label"),
                "raw_identifier": link.get("raw_identifier"),
                "source_drawing_identifier": link.get("source_drawing_identifier"),
                "source_revision": link.get("source_revision"),
                "source_view": link.get("source_view"),
                "source_view_basis": link.get("source_view_basis"),
                "evidence_bbox": link.get("evidence_bbox"),
                "relationship_status": link.get("relationship_status"),
                "relationship_basis": link.get("relationship_basis"),
                "target_drawing_identifier": link.get("target_drawing_identifier"),
                "target_page_uid": link.get("target_page_uid"),
                "target_revision": link.get("target_revision"),
                "target_drawing_candidates": link.get("target_candidates") or [],
                "target_view_candidates": target.get("candidates") or [],
                "target_subjects": link.get("target_subjects") or [],
                "missing_evidence": link.get("missing_evidence") or [],
            }
        ),
        "source_visual_context": _plain(source_context or {}),
        "target_candidate_context": _plain(target_candidate_context or []),
        "engine_validation_rule": (
            "A proposal is accepted only when its cited source fields exist, its "
            "proposed target page/view is one of the supplied candidates, and no "
            "element/property/comparison claim is made. Acceptance is still a "
            "review aid, not an admitted relationship."
        ),
    }


def validate_reference_proposal(
    proposal: Mapping[str, Any],
    *,
    allowed_candidates: list[Mapping[str, Any]],
    allowed_source_fields: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically validate a model proposal without admitting anything.

    A model may propose one of the supplied (page, view) candidate pairs, or
    answer null when the evidence is insufficient. It cannot create a page/view
    relationship, an element identity, a property or a comparison. Only an exact
    candidate-pair match and cited source fields survive validation.
    """

    reasons: list[str] = []
    page = proposal.get("target_page_uid_hypothesis")
    view = proposal.get("target_view_key_hypothesis")
    citations = proposal.get("source_evidence_citations") or []
    missing = proposal.get("missing_source_evidence") or []
    candidate_pairs = {
        (str(item.get("target_page_uid")), str(item.get("target_view_key")))
        for item in allowed_candidates
    }
    if page is None and view is None:
        if not missing:
            reasons.append("a null candidate must state the missing source evidence")
    elif page is None or view is None:
        reasons.append("target page and target view must be proposed together or both null")
    elif (str(page), str(view)) not in candidate_pairs:
        reasons.append("proposed target page/view pair is not one of the supplied candidates")
    if not isinstance(citations, list) or not citations:
        reasons.append("no source evidence citations supplied")
    else:
        for citation in citations:
            if not isinstance(citation, Mapping):
                reasons.append("each source evidence citation must be an object")
                continue
            field = citation.get("field")
            if not field:
                reasons.append("each source evidence citation must name a field")
            elif allowed_source_fields is not None and str(field) not in allowed_source_fields:
                reasons.append(f"cited field {field!r} is not in the supplied source evidence")
            if citation.get("value") is None:
                reasons.append(f"cited field {field!r} has no value")
    for key in (
        "may_create_comparison",
        "may_create_finding",
        "comparison_admitted",
        "finding_admitted",
        "element_identity",
    ):
        if proposal.get(key):
            reasons.append(f"model proposal may not set {key}")
    accepted = not reasons
    return {
        "accepted_as_review_hypothesis": accepted,
        "reasons": reasons,
        "proposal_only": True,
        "may_create_comparison": False,
        "may_create_finding": False,
        "admitted_relationship": False,
    }
