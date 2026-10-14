"""Phase 4 strict model-output schema and evidence-validation tests."""

from __future__ import annotations

import pytest

from bim_engine.constants import (
    ASSESS_CORROBORATED,
    ASSESS_INSUFFICIENT,
    ASSESS_UNABLE,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    VALID_APPROXIMATE,
    VALID_OK,
    VALID_REJECTED,
    VALID_UNVERIFIED_REF,
)
from bim_engine.visual_rendering import RenderedImage
from bim_engine.visual_schema import (
    SchemaError,
    ValidationContext,
    extract_json,
    looks_like_identifier,
    prompts,
    validate_comparison,
    validate_discovery,
    validate_verification,
)


def _fake_render(img_w=1000, img_h=800, clip=(0.0, 0.0, 500.0, 400.0), zoom=2.0):
    page_rect = (0.0, 0.0, 500.0, 400.0)
    return RenderedImage(
        page_uid="p", page_index=0, render_kind="page_overview", dpi=zoom * 72,
        zoom=zoom, clip=clip, page_rect=page_rect, page_width=500.0, page_height=400.0,
        rotation=0, cropbox=page_rect, mediabox=page_rect, img_width=img_w,
        img_height=img_h, image_bytes=b"", image_sha256="deadbeef",
    )


def _ctx(known=None, allowed=None, render=True):
    return ValidationContext(
        page_uid="p",
        known_identifiers=set(known or []),
        allowed_identifiers=set(allowed or []),
        render=_fake_render() if render else None,
    )


# -- JSON extraction --------------------------------------------------------


def test_extract_json_plain_and_fenced():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('here you go: {"a": [1,2]} hope that helps') == {"a": [1, 2]}


def test_extract_json_rejects_garbage():
    with pytest.raises(SchemaError):
        extract_json("not json at all")
    with pytest.raises(SchemaError):
        extract_json("")


def test_prompts_are_versioned():
    p = prompts()
    assert p["prompt_version"]
    assert p["response_schema_version"]
    assert "discovery" in p and "verification" in p and "comparison" in p
    assert "UNTRUSTED" in p["discovery"]["system"]


# -- discovery validation ---------------------------------------------------


def test_identifier_shape_detection():
    assert looks_like_identifier("77031-TC-902-20000-1-10-A43")
    assert not looks_like_identifier("SNIÐ 3")
    assert not looks_like_identifier("99999-ZZ-ZZZ-00000")


def test_valid_observation_accepted_with_approximate_coordinates():
    obj = {
        "observations": [{
            "observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
            "target_identifier": "77031-TC-902-20000-1-10-A43",
            "image_x": 100, "image_y": 100, "evidence_text": "bubble 1", "confidence": "high",
        }],
        "potential_inconsistencies": [], "markers": [], "regions_requiring_deeper_inspection": [],
    }
    ctx = _ctx(known={"77031-TC-902-20000-1-10-A43"})
    out = validate_discovery(obj, ctx)
    assert out.ok and len(out.observations) == 1
    obs = out.observations[0]
    assert obs.target_identifier_known
    assert obs.pdf_x == pytest.approx(50.0) and obs.pdf_y == pytest.approx(50.0)
    assert obs.validation_status in (VALID_OK, VALID_APPROXIMATE)
    assert obs.fingerprint


def test_fabricated_identifier_is_flagged_not_accepted_as_known():
    obj = {
        "observations": [{
            "observation_type": "cross_reference",
            "text_seen": "see 77031-TC-902-99999-1-10-ZZ9",
            "target_identifier": "77031-TC-902-99999-1-10-ZZ9",
            "image_x": 10, "image_y": 10, "evidence_text": "text", "confidence": "high",
        }],
        "potential_inconsistencies": [], "markers": [], "regions_requiring_deeper_inspection": [],
    }
    out = validate_discovery(obj, _ctx(known={"77031-TC-902-20000-1-10-A41"}))
    assert len(out.observations) == 1
    obs = out.observations[0]
    assert not obs.target_identifier_known
    assert obs.validation_status == VALID_UNVERIFIED_REF


def test_out_of_bounds_coordinate_is_rejected():
    obj = {
        "observations": [{
            "observation_type": "visible_text", "text_seen": "x",
            "image_x": 5000, "image_y": 5000, "evidence_text": "e", "confidence": "low",
        }],
        "potential_inconsistencies": [], "markers": [], "regions_requiring_deeper_inspection": [],
    }
    out = validate_discovery(obj, _ctx())
    assert out.observations[0].validation_status == VALID_REJECTED
    assert out.observations[0].pdf_x is None


def test_unsupported_observation_is_dropped():
    obj = {
        "observations": [{"observation_type": "visible_text"}],  # no text / evidence
        "potential_inconsistencies": [{"category": "other"}],     # no explanation / evidence
        "markers": [], "regions_requiring_deeper_inspection": [],
    }
    out = validate_discovery(obj, _ctx())
    assert out.observations == []
    assert out.potential == []
    assert len(out.errors) == 2


def test_unknown_observation_type_coerced_and_noted():
    obj = {
        "observations": [{
            "observation_type": "martian_symbol", "text_seen": "abc",
            "evidence_text": "seen", "image_x": 1, "image_y": 1, "confidence": "low",
        }],
        "potential_inconsistencies": [], "markers": [], "regions_requiring_deeper_inspection": [],
    }
    out = validate_discovery(obj, _ctx())
    assert out.observations[0].observation_type == "visible_text"
    assert "unknown observation_type" in (out.observations[0].validation_note or "")


def test_non_object_response_is_rejected():
    out = validate_discovery(["not", "an", "object"], _ctx())
    assert not out.ok
    assert out.errors


# -- verification validation ------------------------------------------------


def test_verification_unknown_assessment_becomes_unable():
    a = validate_verification({"assessment": "totally_fine"}, both_sides_available=True)
    assert a.assessment == ASSESS_UNABLE
    assert a.validation_status == VALID_REJECTED


def test_verification_one_sided_verdict_downgraded():
    a = validate_verification(
        {"assessment": ASSESS_CORROBORATED, "both_sides_examined": False}, both_sides_available=True
    )
    assert a.assessment == ASSESS_INSUFFICIENT
    assert not a.both_sides_examined


def test_verification_claims_both_sides_when_only_one_supplied():
    a = validate_verification(
        {"assessment": ASSESS_CORROBORATED, "both_sides_examined": True}, both_sides_available=False
    )
    assert a.assessment == ASSESS_INSUFFICIENT


def test_verification_valid_two_sided():
    a = validate_verification(
        {"assessment": ASSESS_CORROBORATED, "both_sides_examined": True, "confidence": "high",
         "supporting_labels": ["SNIÐ 1", ""], "explanation_is": "x"},
        both_sides_available=True,
    )
    assert a.assessment == ASSESS_CORROBORATED
    assert a.both_sides_examined
    assert a.supporting_labels == ["SNIÐ 1"]


def test_comparison_single_sided_downgraded():
    c = validate_comparison(
        {"outcome": CMP_CONTRADICTION, "both_sides_examined": False}, both_sides_available=True
    )
    assert c.outcome == CMP_INSUFFICIENT


def test_comparison_unknown_outcome():
    c = validate_comparison({"outcome": "maybe"}, both_sides_available=True)
    assert c.outcome == "unable_to_evaluate"
    assert c.validation_status == VALID_REJECTED
