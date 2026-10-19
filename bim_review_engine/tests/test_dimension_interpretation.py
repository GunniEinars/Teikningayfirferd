"""Offline DeepSeek 1017 task-construction tests (no live dispatch)."""

from __future__ import annotations

from bim_engine.dimension_interpretation import (
    API_MODEL_IDENTIFIER,
    DIMENSION_INTERPRETATION_VERSION,
    REFERENCE_INTERPRETATION_VERSION,
    build_dimension_interpretation_task,
    build_reference_interpretation_task,
    validate_reference_proposal,
)


def test_task_is_deterministic_and_never_authorizes_dispatch():
    annotation = {
        "printed_text": "300",
        "printed_value": 300,
        "printed_unit": "mm",
        "unit_status": "explicit_drawing_declaration",
        "orientation": "H",
        "text_bbox": [10, 20, 30, 28],
        "dimension_line": 34,
        "boundary0": 100,
        "boundary1": 117,
        "span_pt": 17,
        "declared_scale_denominator": 50,
        "scale_error": 0.0001,
        "scale_agreement": True,
        "termination": {"ends": [{"kind": "extension_line"}, {"kind": "extension_line"}]},
        "association": {"status": "associated", "footprint": [100, 40, 117, 80]},
        "note_binding": None,
        "alternatives": [],
    }
    first = build_dimension_interpretation_task(annotation)
    second = build_dimension_interpretation_task(annotation)
    assert first == second
    assert first["version"] == DIMENSION_INTERPRETATION_VERSION
    assert first["api_model_identifier"] == API_MODEL_IDENTIFIER
    assert first["live_dispatch_authorized"] is False
    assert first["proposal_only"] is True
    assert first["may_create_comparison"] is False
    assert first["source_evidence"]["printed_value"] == 300
    assert first["source_evidence"]["printed_unit"] == "mm"
    assert first["source_evidence"]["unit_status"] == "explicit_drawing_declaration"
    assert "credential" not in str(first).lower()
    assert "secret" not in str(first).lower()
    assert "api_key" not in str(first).lower()


def test_task_does_not_invent_identity_or_comparison():
    task = build_dimension_interpretation_task(
        {
            "printed_text": "300",
            "printed_value": 300,
            "orientation": "V",
            "association": None,
            "note_binding": None,
        }
    )
    assert task["may_create_comparison"] is False
    assert task["source_evidence"]["printed_unit"] is None
    assert task["source_evidence"]["unit_status"] == "unresolved"
    assert any(
        "physical element instance identity" in item
        for item in task["required_answer_shape"]["must_not_claim"]
    )
    assert task["question"].endswith("Do not invent an element identity.")


def test_reference_task_is_deterministic_and_bounded():
    link = {
        "link_key": "link-1",
        "reference_id": 1,
        "printed_marker_label": "3",
        "raw_identifier": "SHEET-3-005",
        "source_drawing_identifier": "PLAN-B44",
        "source_revision": "T01",
        "source_view": {"view_key": "v1", "heading": "Plan B44"},
        "source_view_basis": "page_scope",
        "evidence_bbox": [10, 20, 100, 30],
        "relationship_status": "ambiguous",
        "relationship_basis": "target_view_ambiguous",
        "target_drawing_identifier": None,
        "target_page_uid": None,
        "target_revision": None,
        "target_view_resolution": {
            "status": "ambiguous",
            "candidates": [
                {"view": {"view_key": "a"}, "printed_label": "3 SNIÐ"},
                {"view": {"view_key": "b"}, "printed_label": "3 SNIÐ"},
            ],
        },
        "target_subjects": [],
        "missing_evidence": ["unique printed target view label"],
    }
    first = build_reference_interpretation_task(link)
    second = build_reference_interpretation_task(link)
    assert first == second
    assert first["version"] == REFERENCE_INTERPRETATION_VERSION
    assert first["api_model_identifier"] == API_MODEL_IDENTIFIER
    assert first["live_dispatch_authorized"] is False
    assert first["may_create_comparison"] is False
    assert first["may_create_finding"] is False
    assert len(first["source_evidence"]["target_view_candidates"]) == 2
    assert "a physical element instance identity" in first["required_answer_shape"]["must_not_claim"]


def test_reference_proposal_cannot_escape_candidates_or_admit_anything():
    allowed = [{"target_page_uid": "p1", "target_view_key": "v2"}]
    accepted = validate_reference_proposal(
        {
            "target_page_uid_hypothesis": "p1",
            "target_view_key_hypothesis": "v2",
            "source_evidence_citations": [{"field": "printed_marker_label", "value": "2"}],
            "may_create_comparison": False,
            "may_create_finding": False,
        },
        allowed_candidates=allowed,
        allowed_source_fields=["printed_marker_label"],
    )
    assert accepted["accepted_as_review_hypothesis"] is True
    assert accepted["admitted_relationship"] is False

    rejected = validate_reference_proposal(
        {
            "target_page_uid_hypothesis": "p9",
            "target_view_key_hypothesis": "v9",
            "source_evidence_citations": [],
            "may_create_comparison": True,
        },
        allowed_candidates=allowed,
        allowed_source_fields=["printed_marker_label"],
    )
    assert rejected["accepted_as_review_hypothesis"] is False
    assert rejected["may_create_comparison"] is False
    assert any("not one of the supplied candidates" in reason for reason in rejected["reasons"])
    assert any("no source evidence citations" in reason for reason in rejected["reasons"])

    mismatched = validate_reference_proposal(
        {
            "target_page_uid_hypothesis": "p1",
            "target_view_key_hypothesis": "v-other",
            "source_evidence_citations": [{"field": "printed_marker_label", "value": "2"}],
        },
        allowed_candidates=allowed,
        allowed_source_fields=["printed_marker_label"],
    )
    assert mismatched["accepted_as_review_hypothesis"] is False
    assert any("pair is not one of the supplied candidates" in reason for reason in mismatched["reasons"])

    unknown_field = validate_reference_proposal(
        {
            "target_page_uid_hypothesis": "p1",
            "target_view_key_hypothesis": "v2",
            "source_evidence_citations": [{"field": "invented_field", "value": "x"}],
        },
        allowed_candidates=allowed,
        allowed_source_fields=["printed_marker_label"],
    )
    assert unknown_field["accepted_as_review_hypothesis"] is False
    assert any("not in the supplied source evidence" in reason for reason in unknown_field["reasons"])
