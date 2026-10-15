"""Corrective action — localized coordinate contract and evidence preservation.

These are the failing-first regressions for the live Phase 9 DeepSeek V4.1 Flash
qualification failure: a ~121x121 px localized crop was described as "the entire
page", the model answered in an image-independent coordinate frame (e.g.
``image_x=260, image_y=560``), and the shipped containment validator correctly
rejected every reading. The corrections under test are:

* a versioned response contract that states the exact image size and an explicit
  declared normalized ``[0, 1]`` coordinate space (plus a normalized bounding box),
  mapped deterministically to image pixels before the *shipped* validator runs;
* fail-closed behaviour: an out-of-bounds raw pixel is never reinterpreted as
  normalized, and an out-of-range normalized value is refused rather than rescaled;
* a legible localized-crop render resolution;
* a bounded, unambiguous single-candidate binding;
* content-level reuse so a new question does not re-transmit identical pixels.

The tests exercise the real parser (``extract_json``) and the real validator
(``validate_discovery``); they never inject a validation status string.
"""

from __future__ import annotations

import json

import fitz
import pytest

from bim_engine.constants import VALID_QUARANTINED, VALID_REJECTED
from bim_engine.v2_localized_contract import (
    LOCALIZED_CONTRACT_VERSION,
    apply_coordinate_contract,
    box_to_pixel,
    candidates_within,
    contract_prompt_lines,
    geometry_from_render,
    normalized_to_pixel,
    singleton_binding,
    CandidateElement,
)
from bim_engine.v2_localized_inspection import (
    LOCALIZED_CROP_DPI,
    LOCALIZED_RENDER_KIND,
    MIN_LEGIBLE_CROP_PX,
    localized_crop_legibility,
    plan_localized_region,
    render_localized_region,
)
from bim_engine.visual_rendering import render_region
from bim_engine.visual_schema import ValidationContext, validate_discovery


def _crop(tmp_path=None):
    doc = fitz.open()
    page = doc.new_page(width=595.0, height=842.0)
    page.insert_text((104.0, 140.0), "9500", fontsize=9)
    clip = (100.0, 100.0, 172.0, 172.0)  # 72 pt x 72 pt
    img = render_region(doc, 0, "PAGE", clip, dpi=LOCALIZED_CROP_DPI,
                        render_kind=LOCALIZED_RENDER_KIND)
    return doc, img


def _ctx(img):
    return ValidationContext(page_uid="PAGE", render=img, render_kind=LOCALIZED_RENDER_KIND)


def _obs(**fields):
    base = {"observation_type": "dimension", "text_seen": "9500",
            "evidence_text": "9500 printed under grid A"}
    base.update(fields)
    return {"observations": [base]}


# ---------------------------------------------------------------------------
# 1. The exact live failure (raw pixels outside a small crop) is still rejected
# ---------------------------------------------------------------------------


def test_raw_out_of_frame_pixels_reproduce_the_live_failure():
    """The live response shape is rejected by the real validator (containment is
    never weakened)."""
    _doc, img = _crop()
    assert img.img_width >= MIN_LEGIBLE_CROP_PX and img.img_height >= MIN_LEGIBLE_CROP_PX
    assert img.img_width > 121  # the live crop was 121x121
    out = validate_discovery(_obs(image_x=260, image_y=560), _ctx(img))
    assert out.observations, "the observation is parsed (not silently dropped)"
    o = out.observations[0]
    assert o.validation_status == VALID_REJECTED
    assert o.pdf_x is None and o.pdf_y is None
    assert "outside rendered image" in (o.validation_note or "")


def test_out_of_bounds_pixel_is_never_reinterpreted_as_normalized():
    """No guessed rescale: a raw out-of-range pixel is never treated as normalized."""
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    # 260/560 look like they could be "normalized x1000", but nothing declared that.
    obj, notes = apply_coordinate_contract(_obs(image_x=260, image_y=560), geom)
    assert obj["observations"][0]["image_x"] == 260  # untouched
    out = validate_discovery(obj, _ctx(img))
    assert out.observations[0].validation_status == VALID_REJECTED


# ---------------------------------------------------------------------------
# 2. The corrected contract maps a declared normalized coordinate deterministically
# ---------------------------------------------------------------------------


def test_declared_normalized_coordinate_is_mapped_with_the_stated_dimensions():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    obj, notes = apply_coordinate_contract(
        _obs(coordinate_space="normalized", x_norm=0.5, y_norm=0.5), geom
    )
    assert obj["observations"][0]["image_x"] == pytest.approx(img.img_width / 2.0)
    assert obj["observations"][0]["image_y"] == pytest.approx(img.img_height / 2.0)
    out = validate_discovery(obj, _ctx(img))
    o = out.observations[0]
    # A genuine, coordinate-bound, contained localized read of a short label.
    assert o.validation_status not in (VALID_REJECTED, VALID_QUARANTINED)
    assert o.pdf_x is not None and o.pdf_y is not None
    # The pixel maps to the crop centre (100+36, 100+36).
    assert abs(o.pdf_x - 136.0) <= 1.0 and abs(o.pdf_y - 136.0) <= 1.0


def test_normalized_box_is_mapped_to_its_centre():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    obj, _ = apply_coordinate_contract(
        _obs(coordinate_space="normalized", box_norm=[0.25, 0.25, 0.75, 0.75]), geom
    )
    assert obj["observations"][0]["image_x"] == pytest.approx(img.img_width / 2.0)
    assert obj["observations"][0]["image_y"] == pytest.approx(img.img_height / 2.0)


def test_declared_normalized_out_of_range_fails_closed():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    obj, notes = apply_coordinate_contract(
        _obs(coordinate_space="normalized", x_norm=2.6, y_norm=5.6), geom
    )
    # The reading is discarded, not admitted coordinate-less and not rescaled.
    assert obj["observations"] == []
    assert any("discard" in n.lower() for n in notes)


def test_malformed_box_fails_closed():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    obj, _ = apply_coordinate_contract(
        _obs(coordinate_space="normalized", box_norm=[0.1, 0.2, 1.5, 0.5]), geom
    )
    assert obj["observations"] == []


def test_explicit_pixel_space_is_honoured_verbatim():
    """A model that declares ``pixel`` keeps its pixel coordinate even if it also
    echoes a box (no second source of truth overriding the declared space)."""
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    obj, _ = apply_coordinate_contract(
        _obs(coordinate_space="pixel", image_x=12.0, image_y=20.0,
             box_norm=[0.1, 0.1, 0.2, 0.2]), geom
    )
    assert obj["observations"][0]["image_x"] == 12.0
    assert obj["observations"][0]["image_y"] == 20.0


def test_normalized_mapping_uses_the_provider_delivered_frame():
    """A provider-downscaled render must be mapped in the *delivered* frame.

    The shipped validator interprets a raw pixel in the provider-normalized frame
    when the provider downscales. The contract must therefore map a normalized
    coordinate with the provider image dimensions, otherwise the PDF coordinate is
    scaled twice.
    """
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=1684.0)  # A3-ish, exceeds the budget
    page.insert_text((300.0, 600.0), "9500", fontsize=12)
    img = render_region(doc, 0, "PAGE", (200.0, 500.0, 600.0, 900.0), dpi=300,
                        render_kind=LOCALIZED_RENDER_KIND)
    assert img.provider_scale < 1.0, "the crop is downscaled by the provider"
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    assert geom.image_width == img.provider_img_width
    assert geom.image_height == img.provider_img_height
    obj, _ = apply_coordinate_contract(
        _obs(coordinate_space="normalized", x_norm=0.5, y_norm=0.5), geom
    )
    assert obj["observations"][0]["image_x"] == pytest.approx(img.provider_img_width / 2.0)
    out = validate_discovery(obj, _ctx(img))
    o = out.observations[0]
    assert o.pdf_x is not None
    # 0.5 of the crop is the crop centre: (200+600)/2 = 400, (500+900)/2 = 700.
    assert abs(o.pdf_x - 400.0) <= 2.0 and abs(o.pdf_y - 700.0) <= 2.0


def test_geometry_mapping_is_pure_and_versioned():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    assert geom.digest() and geom.digest() == geometry_from_render(
        img, page_uid="PAGE", region_key="r"
    ).digest()
    assert geom.to_dict()["contract_version"] == LOCALIZED_CONTRACT_VERSION
    assert normalized_to_pixel(0.0, 0.0, geom) == (0.0, 0.0)
    assert normalized_to_pixel(1.0, 1.0, geom) == (
        float(img.img_width), float(img.img_height),
    )
    assert box_to_pixel([0.5, 0.5, 0.5, 0.5], geom) == (
        img.img_width / 2.0, img.img_height / 2.0,
    )


# ---------------------------------------------------------------------------
# 3. The prompt states the exact size and the contract; a crop is not "a page"
# ---------------------------------------------------------------------------


def test_prompt_states_crop_size_and_normalized_contract():
    _doc, img = _crop()
    geom = geometry_from_render(img, page_uid="PAGE", region_key="r")
    text = contract_prompt_lines(geom)
    assert "LOCALIZED CROP" in text
    assert str(img.img_width) in text and f"{img.img_height} pixels high" in text
    assert "NORMALIZED" in text.upper()
    assert "top-left" in text
    assert LOCALIZED_CONTRACT_VERSION in text


def test_prompt_is_empty_without_geometry():
    assert contract_prompt_lines(None) == ""


# ---------------------------------------------------------------------------
# 4. Rendering resolution qualification
# ---------------------------------------------------------------------------


def test_localized_crop_is_rendered_at_a_legible_resolution():
    _doc, img = _crop()
    leg = localized_crop_legibility(img)
    assert leg["legible"] is True
    assert leg["short_side_px"] >= MIN_LEGIBLE_CROP_PX
    assert img.dpi == pytest.approx(LOCALIZED_CROP_DPI, rel=1e-3)


def test_crop_remains_a_real_bounded_source_region():
    doc, _img = _crop()
    region = plan_localized_region("PAGE", reason="r", centre_pt=(136.0, 136.0),
                                   bounds=(0.0, 0.0, 595.0, 842.0))
    img = render_localized_region(doc, 0, region)
    assert img.clip[2] - img.clip[0] == pytest.approx(72.0)
    assert img.clip[3] - img.clip[1] == pytest.approx(72.0)
    # The source page is never enlarged: the clip is exactly the planned crop.
    assert img.clip == region.crop_bbox


# ---------------------------------------------------------------------------
# 5. Bounded, unambiguous single-candidate binding
# ---------------------------------------------------------------------------


def test_singleton_binding_binds_only_one_candidate():
    clip = (100.0, 100.0, 172.0, 172.0)
    one = [CandidateElement("obs:a", 136.0, 136.0, "9500")]
    two = one + [CandidateElement("obs:b", 140.0, 140.0, "5400")]
    bound = singleton_binding(clip, one)
    assert bound.bound is True and bound.candidate_count == 1
    assert bound.pdf_x == 136.0
    refused = singleton_binding(clip, two)
    assert refused.bound is False and refused.candidate_count == 2
    empty = singleton_binding(clip, [CandidateElement("obs:c", 500.0, 500.0)])
    assert empty.bound is False and empty.candidate_count == 0


def test_candidates_within_is_containment_only():
    clip = (100.0, 100.0, 172.0, 172.0)
    cands = [
        CandidateElement("in", 130.0, 130.0),
        CandidateElement("out", 500.0, 500.0),
        CandidateElement("nocoord", None, None),
    ]
    inside = candidates_within(clip, cands)
    assert [c.identity_key for c in inside] == ["in"]


# ---------------------------------------------------------------------------
# 6. Content-level identity
# ---------------------------------------------------------------------------


def test_content_key_distinguishes_different_crops_with_identical_bytes():
    """Two different crops that render to identical (e.g. blank) pixels must not
    be conflated: the region is part of the content identity."""
    from bim_engine.v2_provider_integration import _content_key

    class _Task:
        provider = "deepseek"
        model = "deepseek-flash"
        task_kind = "low_trust_observation"

    class _Geom:
        def __init__(self, page, sha, clip):
            self.page_uid = page
            self.image_sha256 = sha
            self.render_kind = "region"
            self.image_width = 300
            self.image_height = 300
            self.clip = clip

    a = _Geom("P1", "samebytes", (10.0, 10.0, 82.0, 82.0))
    b = _Geom("P1", "samebytes", (410.0, 610.0, 482.0, 682.0))
    assert _content_key(a, "follow_up_inspection", _Task()) != _content_key(
        b, "follow_up_inspection", _Task()
    )
    # Same region, same pixels, same contract -> identical content identity.
    assert _content_key(a, "follow_up_inspection", _Task()) == _content_key(
        _Geom("P1", "samebytes", (10.0, 10.0, 82.0, 82.0)),
        "follow_up_inspection", _Task(),
    )
