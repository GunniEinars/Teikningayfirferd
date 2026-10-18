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
    "build_dimension_interpretation_task",
]

DIMENSION_INTERPRETATION_VERSION = "1.0.0"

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
