"""Offline DeepSeek 1017 task-construction tests (no live dispatch)."""

from __future__ import annotations

from bim_engine.dimension_interpretation import (
    API_MODEL_IDENTIFIER,
    DIMENSION_INTERPRETATION_VERSION,
    build_dimension_interpretation_task,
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
