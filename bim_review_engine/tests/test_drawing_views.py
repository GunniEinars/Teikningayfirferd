"""Unit proofs for view-local drawing context and unit semantics (Phase 19).

These are synthetic plumbing proofs, not SLN21 accuracy evidence. They prove
that a scale declaration is associated with a grounded local view and that a
conflicting declaration refuses scale-dependent validation instead of silently
using a page-global or nearest value.
"""

from __future__ import annotations

from bim_engine.dimension_annotations import (
    STATUS_AMBIGUOUS,
    STATUS_OBSERVED,
    STATUS_SUPPORTED,
    detect_dimension_annotations,
)
from bim_engine.drawing_views import (
    classify_printed_notation,
    detect_drawing_views,
    detect_unit_authority,
    unit_status_for,
)


def _seg(x0, y0, x1, y1, style="solid"):
    return {
        "k": "s",
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "style": style,
        "w": 1.0,
        "path": 1,
        "item": 0,
        "seqno": 1,
        "layer": "",
    }


def _span(text, x0, y0, x1, y1, size=8.0, dx=1.0, dy=0.0):
    return {
        "text": text,
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "size": size,
        "direction_x": dx,
        "direction_y": dy,
    }


def _tick(x, y, size=8.0):
    return _seg(x - size / 2, y - size / 2, x + size / 2, y + size / 2)


def _detect(spans, geometry, *, width=1000.0, height=600.0, scale=None):
    return detect_dimension_annotations(
        page_uid="page-view-test",
        spans=spans,
        geometry=geometry,
        page_width=width,
        page_height=height,
        scale=scale,
    )


def test_nearby_dimension_value_is_not_joined_into_view_heading():
    # S1-005: "550" is a dimension label printed 55 pt to the left of the real
    # detail heading. It sits on nearly the same baseline and previously became
    # part of the heading ("550 Undirstaða U5"), which is not the printed view
    # title. The heading join must remain local to a short adjacent marker.
    spans = [
        _span("Undirstaða U5", 274.7, 982.2, 335.1, 992.7, size=8.0),
        _span("550", 206.8, 983.6, 219.4, 992.0, size=8.0),
        _span("1:50", 274.7, 993.5, 293.1, 1004.1, size=8.0),
    ]
    detection = _detect(spans, [])
    assert len(detection.views) == 1
    view = detection.views[0]
    assert view.heading == "Undirstaða U5"
    assert view.heading_bbox is not None
    assert view.heading_bbox[0] >= 270.0


def test_two_views_use_their_own_declared_scale():
    spans = [
        _span("PLAN A", 80, 530, 130, 545, size=10.0),
        _span("1:50", 100, 550, 130, 566),
        _span("4 SNIÐ", 790, 60, 840, 75, size=10.0),
        _span("1:10", 800, 80, 830, 96),
        _span("1764", 145, 440, 165, 448),
        _span("353", 845, 290, 865, 298),
    ]
    geometry = [
        _seg(100, 450, 200, 450),
        _tick(100, 450),
        _tick(200, 450),
        _seg(800, 300, 900, 300),
        _tick(800, 300),
        _tick(900, 300),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.views) == 2
    assert {view.applicable_scales for view in detection.views} == {(50,), (10,)}
    assert {view.region_basis for view in detection.views} == {"declaration_anchor"}
    assert all(view.region == view.anchor_bbox for view in detection.views)
    by_value = {annotation.printed_value: annotation for annotation in detection.annotations}
    plan = by_value[1764.0]
    detail = by_value[353.0]
    assert plan.status == STATUS_SUPPORTED
    assert plan.declared_scale_denominator == 50
    assert plan.view_assignment == "local_declaration"
    assert plan.applicable_scales == (50,)
    assert detail.status == STATUS_SUPPORTED
    assert detail.declared_scale_denominator == 10
    assert detail.view_assignment in ("local_declaration", "local_scale_agreement")
    assert detail.applicable_scales == (10,)
    assert plan.view_key != detail.view_key
    # The plan value must not be validated against the nearby detail scale.
    assert plan.evidence["view"]["status"] == "explicit"
    assert detail.evidence["view"]["status"] == "explicit"


def test_scale_agreement_not_distance_resolves_a_view():
    spans = [
        _span("1 SNIÐ", 80, 100, 130, 115, size=10.0),
        _span("1:50", 90, 120, 120, 136),
        _span("2 SNIÐ", 400, 100, 450, 115, size=10.0),
        _span("1:10", 410, 120, 440, 136),
        _span("1764", 145, 240, 165, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = _detect(spans, geometry)
    annotation = detection.annotations[0]
    assert annotation.view_assignment == "local_scale_agreement"
    assert annotation.view_scale_status == "explicit"
    assert annotation.applicable_scales == (50,)
    assert annotation.declared_scale_denominator == 50
    assert annotation.status == STATUS_SUPPORTED
    alternatives = annotation.evidence["view"]["alternatives"]
    assert {item["denominator"] for item in alternatives} == {50, 10}
    assert annotation.evidence["view"]["resolved_by"]


def test_scale_agreement_overrides_a_nearer_wrong_scale_label():
    # The 1:10 detail label is closer, but the printed 1764 over 100 pt agrees
    # only with the 1:50 plan declaration. Distance is not authority.
    spans = [
        _span("4 SNIÐ", 130, 100, 180, 115, size=10.0),
        _span("1:10", 140, 120, 170, 136),
        _span("PLAN A", 360, 100, 410, 115, size=10.0),
        _span("1:50", 370, 120, 400, 136),
        _span("1764", 145, 240, 165, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = _detect(spans, geometry)
    annotation = detection.annotations[0]
    assert annotation.view_assignment == "local_scale_agreement"
    assert annotation.declared_scale_denominator == 50
    assert annotation.applicable_scales == (50,)
    assert annotation.status == STATUS_SUPPORTED
    # Both declarations remain visible in the preserved alternatives.
    assert {
        item["denominator"]
        for item in annotation.evidence["view"]["alternatives"]
    } == {10, 50}


def test_other_page_declaration_is_preserved_but_not_substituted():
    # The nearest declaration is 1:10. The 1:50 declaration is on the same
    # sheet but outside the conservative local radius. Its agreement with the
    # 1764 span is not used to reassign the view; it is preserved as a competing
    # printed declaration and the annotation remains ambiguous.
    spans = [
        _span("1 SNIÐ", 130, 100, 180, 115, size=10.0),
        _span("1:10", 140, 120, 170, 136),
        _span("PLAN A", 1450, 100, 1500, 115, size=10.0),
        _span("1:50", 1460, 120, 1490, 136),
        _span("1764", 145, 240, 165, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = _detect(spans, geometry, width=1600.0)
    annotation = detection.annotations[0]
    assert annotation.view_assignment == "local_declaration"
    assert annotation.declared_scale_denominator == 10
    assert annotation.status == STATUS_AMBIGUOUS
    others = annotation.evidence["view"]["other_page_declarations"]
    assert {item["denominator"] for item in others} == {50}
    assert "not substituted" in annotation.reason
    assert "other printed declarations" in annotation.reason


def test_conflicting_local_declarations_refuse_scale_validation():
    # Two different declarations are both within the local neighborhood of the
    # printed value. The alternatives are preserved; nothing is chosen.
    spans = [
        _span("1 SNIÐ", 280, 100, 330, 115, size=10.0),
        _span("1:50", 290, 120, 320, 136),
        _span("2 SNIÐ", 360, 100, 410, 115, size=10.0),
        _span("1:10", 370, 120, 400, 136),
        _span("500", 345, 240, 365, 248),
    ]
    geometry = [
        _seg(300, 250, 400, 250),
        _tick(300, 250),
        _tick(400, 250),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.views) == 2
    annotation = detection.annotations[0]
    assert annotation.view_assignment == "ambiguous_local"
    assert annotation.view_scale_status == "ambiguous"
    assert annotation.applicable_scales == ()
    assert annotation.view_key is None
    assert annotation.declared_scale_denominator is None
    assert annotation.status == STATUS_AMBIGUOUS
    assert len(annotation.evidence["view"]["alternatives"]) == 2
    assert "refused" in annotation.reason


def test_scale_bar_legend_is_not_a_view_declaration():
    spans = [
        _span("PLAN A", 80, 530, 130, 545, size=10.0),
        _span("1:50", 100, 550, 130, 566),
        _span("0", 690, 390, 695, 400, size=7.0),
        _span("500", 720, 390, 735, 400, size=7.0),
        _span("1000", 760, 390, 780, 400, size=7.0),
        _span("1:5", 700, 400, 720, 411, size=7.0),
        _span("1:10", 700, 420, 720, 431, size=7.0),
        _span("1:50", 700, 440, 720, 451, size=7.0),
        _span("1764", 145, 440, 165, 448),
    ]
    geometry = [
        _seg(100, 450, 200, 450),
        _tick(100, 450),
        _tick(200, 450),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.views) == 1
    assert detection.views[0].scope == "page"
    assert detection.views[0].applicable_scales == (50,)
    assert len(detection.views[0].scale_declarations) == 1
    excluded = detection.views[0].evidence["excluded_declarations"]
    assert {item["kind"] for item in excluded} == {"scale_bar"}
    assert {item["denominator"] for item in excluded} == {5, 10, 50}
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.declared_scale_denominator == 50


def test_title_block_scale_is_not_a_view_declaration():
    spans = [
        _span("PLAN A", 80, 470, 130, 485, size=10.0),
        _span("1:50", 100, 490, 130, 506),
        _span("1:500", 850, 500, 890, 516),
        _span("1764", 145, 380, 165, 388),
    ]
    geometry = [
        _seg(100, 390, 200, 390),
        _tick(100, 390),
        _tick(200, 390),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.views) == 1
    assert detection.views[0].applicable_scales == (50,)


def test_bottom_left_detail_is_not_hidden_by_title_block_rule():
    # The old blanket bottom-10% rule dropped this legitimate detail. The
    # narrow title-block rule must keep it while still rejecting the lower-right
    # title strip.
    spans = [
        _span("2 SNIÐ", 80, 545, 130, 560, size=10.0),
        _span("1:10", 90, 565, 120, 581),
        _span("353", 145, 480, 165, 488),
        _span("1:50", 850, 500, 890, 516),
    ]
    geometry = [
        _seg(100, 490, 200, 490),
        _tick(100, 490),
        _tick(200, 490),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.printed_value == 353
    assert annotation.declared_scale_denominator == 10
    assert annotation.status == STATUS_SUPPORTED


def test_text_adjacent_duplicate_chain_is_resolved_by_print_placement():
    # Two parallel horizontal lines have identical boundaries and both agree
    # with the 1:20 declaration. The printed "2000" sits immediately beside the
    # upper line, so the duplicate parallel line is not a genuine engineering
    # ambiguity. This tie-break uses print placement, not a new termination or
    # scale rule.
    spans = [
        _span("3 SNIÐ", 80, 100, 130, 115, size=10.0),
        _span("1:20", 90, 120, 120, 136),
        _span("2000", 230, 341, 250, 349),
    ]
    geometry = [
        _seg(100, 340, 383.464, 340),
        _tick(100, 340),
        _tick(383.464, 340),
        _seg(100, 353, 383.464, 353),
        _tick(100, 353),
        _tick(383.464, 353),
        _seg(100, 334, 100, 358),
        _seg(383.464, 334, 383.464, 358),
    ]
    detection = _detect(spans, geometry)
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.declared_scale_denominator == 20
    assert annotation.dimension_line is not None
    assert abs(annotation.dimension_line - 340.0) <= 1.0
    assert "placed immediately beside" in annotation.reason


def test_text_placement_tie_break_keeps_a_small_margin_ambiguous():
    # The printed value is almost exactly between two identical 2000 lines.
    # A one-point difference is not a real placement margin, so the ambiguity
    # must remain visible.
    spans = [
        _span("3 SNIÐ", 80, 100, 130, 115, size=10.0),
        _span("1:20", 90, 120, 120, 136),
        _span("2000", 230, 341, 250, 343),
    ]
    geometry = [
        _seg(100, 340, 383.464, 340),
        _tick(100, 340),
        _tick(383.464, 340),
        _seg(100, 344, 383.464, 344),
        _tick(100, 344),
        _tick(383.464, 344),
        _seg(100, 334, 100, 350),
        _seg(383.464, 334, 383.464, 350),
    ]
    detection = _detect(spans, geometry)
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_AMBIGUOUS


def test_unit_authority_distinguishes_explicit_inferred_and_unresolved():
    explicit = detect_unit_authority(
        [_span("ALLAR MÁL Í MM", 10, 10, 120, 20, size=8.0)]
    )
    assert explicit.unit == "mm"
    assert explicit.status == "explicit_drawing_declaration"

    absent = detect_unit_authority([_span("PLAN A", 10, 10, 120, 20, size=8.0)])
    assert absent.unit is None
    assert absent.status == "unresolved"

    # A component-specific note is not a page-level unit declaration.
    component = detect_unit_authority(
        [_span("Þvermál stangar í mm.", 10, 10, 160, 20, size=8.0)]
    )
    assert component.unit is None
    assert component.status == "unresolved"
    local_note = detect_unit_authority(
        [_span("Mál súlu í mm.", 10, 10, 160, 20, size=8.0)]
    )
    assert local_note.unit is None
    assert local_note.status == "unresolved"

    assert unit_status_for(
        annotation_kind="linear_dimension",
        scale_authority="view_declaration",
        unit_authority=absent,
    ) == ("mm", "inferred_construction_mm_convention")
    assert unit_status_for(
        annotation_kind="unclassified_numeric_annotation",
        scale_authority="ambiguous",
        unit_authority=absent,
    ) == (None, "unresolved")
    assert unit_status_for(
        annotation_kind="linear_dimension",
        scale_authority="view_declaration",
        unit_authority=absent,
        note_unit_explicit=True,
    ) == ("mm", "explicit_note_notation")


def test_notation_classifier_does_not_promote_engineering_property():
    assert classify_printed_notation("1764") == "unclassified_numeric_annotation"
    assert classify_printed_notation("Ø20") == "diameter_notation"
    assert classify_printed_notation("R50") == "radius_notation"
    assert classify_printed_notation("+34.550") == "level_or_elevation"
    assert classify_printed_notation("1:20") == "scale_or_slope_notation"
    assert classify_printed_notation("15°") == "angular_measurement"
    assert classify_printed_notation("M10 c/c250") == "spacing_notation"
    assert classify_printed_notation("1000x300mm") == "equipment_or_component_size"


def test_observed_value_keeps_unit_unresolved():
    spans = [_span("500", 100, 100, 120, 108)]
    detection = _detect(spans, [])
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_OBSERVED
    assert annotation.printed_unit is None
    assert annotation.unit_status == "unresolved"
    assert annotation.annotation_kind == "unclassified_numeric_annotation"
    assert annotation.view_assignment == "unknown"


def test_page_scope_uses_only_identical_declarations():
    spans = [
        _span("1:50", 100, 100, 130, 116),
        _span("1:50", 500, 300, 530, 316),
        _span("1764", 245, 240, 265, 248),
    ]
    geometry = [
        _seg(200, 250, 300, 250),
        _tick(200, 250),
        _tick(300, 250),
    ]
    detection = _detect(spans, geometry)
    assert len(detection.views) == 1
    assert detection.views[0].scope == "page"
    assert detection.views[0].applicable_scales == (50,)
    assert detection.annotations[0].status == STATUS_SUPPORTED
