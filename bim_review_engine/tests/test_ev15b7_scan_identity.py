"""EV-15B-7: identity of rotated and long-identifier scans (no OCR runtime needed).

A rotation-tolerant recogniser can read vertical text at applied rotation 0, so
the observation claims a horizontal reading direction on a tall box. The fusion
takes the stored axis in that one case only (never for a line applied at 90/270
with a wide box, which keeps the established projection), resolves the sign of
the vertical axis from the title-block layout, and lets short tokens inherit the
direction of the long lines around them.
"""

from __future__ import annotations

from bim_engine.drawing_identity import extract_titleblock
from bim_engine.ocr_fusion import (
    fuse_native_and_ocr,
    has_axis_contradiction,
    observation_to_span,
)
from bim_engine.ocr_integration import (
    TITLEBLOCK_PRIOR_LEFT_FRACTION,
    _fuse_identity_observations,
    _titleblock_layout_fit,
)
from bim_engine.profiles import get_profile
from tests.test_ocr_fusion import _obs

# A title block turned a quarter turn: text reads bottom-to-top, so each line is a
# tall narrow box; the value sits on the next row (to the right) of its label.
BOXES = {
    "label": ("DRAWING NO.", (418.3, 763.6, 439.2, 863.3)),
    "value": ("A-101", (441.0, 787.7, 472.7, 865.1)),
    "rev_label": ("REVISION", (477.0, 793.1, 496.8, 863.7)),
    "rev": ("C", (500.0, 836.3, 524.5, 864.4)),
    "scale_label": ("SCALE", (532.4, 812.9, 553.0, 865.5)),
    "scale": ("1:50", (556.3, 815.4, 580.0, 861.0)),
}


def _observations():
    return [
        _obs(text, bbox, orientation=0, region_id="r", line_index=i)
        for i, (text, bbox) in enumerate(BOXES.values())
    ]


def test_tall_box_with_horizontal_claim_is_a_contradiction():
    observations = _observations()
    assert has_axis_contradiction(observations[0])
    assert has_axis_contradiction(observations[1])
    # A short token has no reliable axis and is not itself the contradiction.
    assert not has_axis_contradiction(observations[3])


def test_applied_quarter_turn_with_wide_box_keeps_the_established_projection():
    observation = _obs("S-203", (2100, 1450, 2160, 1462), orientation=90)
    assert not has_axis_contradiction(observation)
    span = observation_to_span(observation, 0)
    # direction is the applied-rotation direction, unchanged by the contradiction rule
    assert abs(span.direction_y) > abs(span.direction_x)


def test_horizontal_text_is_untouched():
    observation = _obs("DRAWING NO.", (10, 10, 110, 22), orientation=0)
    assert not has_axis_contradiction(observation)
    span = observation_to_span(observation, 0)
    assert abs(span.direction_x) > abs(span.direction_y)


def test_layout_trial_resolves_the_vertical_sign_and_short_tokens_follow():
    profile = get_profile(None)
    observations = _observations()
    fusion = _fuse_identity_observations(
        [],
        observations,
        profile=profile,
        page_width=842.0,
        page_height=1191.0,
        collection_hints=None,
        native_runs=(),
    )
    titleblock = extract_titleblock(list(fusion.runs), profile, 842.0, 1191.0)
    fields = {o.key: o.value for o in titleblock.field_observations}
    assert fields.get("drawing_number") == "A-101"
    assert fields.get("issue") == "C"
    assert fields.get("scale") == "1:50"
    assert _titleblock_layout_fit(fusion.runs, profile, 842.0, 1191.0) >= 3


def test_wrong_sign_scores_lower_than_the_right_sign():
    profile = get_profile(None)
    observations = _observations()
    fits = {}
    for sign in (1, -1):
        fusion = fuse_native_and_ocr(
            [], observations, profile=profile, page_width=842.0, page_height=1191.0,
            vertical_sign=sign,
        )
        fits[sign] = _titleblock_layout_fit(fusion.runs, profile, 842.0, 1191.0)
    assert max(fits.values()) >= 3
    assert fits[1] != fits[-1]


def test_title_block_prior_starts_at_half_the_width():
    # A long label/value line must stay in one crop; 0.65 clipped it on a real scan.
    assert TITLEBLOCK_PRIOR_LEFT_FRACTION == 0.50


def test_two_vertical_dimension_strings_do_not_turn_an_upright_block_sideways():
    # An upright title block (horizontal lines, short value tokens) that also sits in
    # a crop with two vertical dimension strings must keep its short tokens horizontal.
    profile = get_profile(None)
    upright = [
        _obs("DRAWING NO.", (520, 800, 620, 812), region_id="r", line_index=0),
        _obs("A-101", (520, 814, 570, 828), region_id="r", line_index=1),
        _obs("REVISION", (520, 840, 590, 852), region_id="r", line_index=2),
        _obs("C", (520, 854, 532, 868), region_id="r", line_index=3),
        _obs("SCALE", (520, 880, 570, 892), region_id="r", line_index=4),
        _obs("1:50", (520, 894, 560, 908), region_id="r", line_index=5),
        _obs("3200", (700, 600, 716, 700), region_id="r", line_index=6),
        _obs("4500", (730, 600, 746, 720), region_id="r", line_index=7),
    ]
    fusion = fuse_native_and_ocr(
        [], upright, profile=profile, page_width=842.0, page_height=1191.0
    )
    titleblock = extract_titleblock(list(fusion.runs), profile, 842.0, 1191.0)
    fields = {o.key: o.value for o in titleblock.field_observations}
    assert fields.get("drawing_number") == "A-101"
    assert fields.get("issue") == "C"
    assert fields.get("scale") == "1:50"
    short = [r for r in fusion.runs if r.text in ("C", "1:50")]
    assert short and all(abs(r.direction_x) > abs(r.direction_y) for r in short)


def test_body_tile_fallback_refuses_a_single_labelled_number():
    from bim_engine.indexing import fallback_block_is_title_block

    profile = get_profile(None)
    block = [
        _obs("DRAWING NO.", (60, 700, 160, 712), region_id="a", line_index=0),
        _obs("A-101", (60, 714, 110, 728), region_id="a", line_index=1),
        _obs("REVISION", (60, 740, 130, 752), region_id="a", line_index=2),
        _obs("C", (60, 754, 72, 768), region_id="a", line_index=3),
        _obs("SCALE", (60, 780, 110, 792), region_id="a", line_index=4),
        _obs("1:50", (60, 794, 100, 808), region_id="a", line_index=5),
        _obs("DATE", (60, 820, 100, 832), region_id="a", line_index=6),
        _obs("16.03.2024", (60, 834, 130, 846), region_id="a", line_index=7),
    ]
    notes = [
        _obs("DRAWING NO.", (60, 100, 160, 112), region_id="b", line_index=0),
        _obs("A-102", (60, 114, 110, 128), region_id="b", line_index=1),
    ]
    for observations, expected in ((block, True), (notes, False)):
        fusion = fuse_native_and_ocr(
            [], observations, profile=profile, page_width=842.0, page_height=1191.0
        )
        titleblock = extract_titleblock(list(fusion.runs), profile, 842.0, 1191.0)
        evidence = {"titleblock_region": list(titleblock.region)}
        assert fallback_block_is_title_block(evidence, fusion.runs, profile, 842.0, 1191.0) is expected
    assert not fallback_block_is_title_block({}, [], profile, 842.0, 1191.0)


def test_fallback_label_count_is_local_to_the_block_not_the_whole_sheet():
    from bim_engine.indexing import fallback_block_is_title_block

    profile = get_profile(None)
    # A notes pair at the top left plus an unrelated lone "SCALE" label far away.
    observations = [
        _obs("DRAWING NO.", (60, 100, 160, 112), region_id="b", line_index=0),
        _obs("A-102", (60, 114, 110, 128), region_id="b", line_index=1),
        _obs("SCALE", (600, 1100, 650, 1112), region_id="c", line_index=2),
        _obs("1:50", (600, 1114, 640, 1128), region_id="c", line_index=3),
    ]
    fusion = fuse_native_and_ocr(
        [], observations, profile=profile, page_width=842.0, page_height=1191.0
    )
    titleblock = extract_titleblock(list(fusion.runs), profile, 842.0, 1191.0)
    evidence = {"titleblock_region": list(titleblock.region)}
    assert fallback_block_is_title_block(evidence, fusion.runs, profile, 842.0, 1191.0) is False
