"""Unit proofs for general printed-dimension annotation reconstruction.

These tests use small synthetic strokes to prove the *plumbing* of the
reconstruction rules (line/termination/scale/footprint-edge/note binding). They
are not evidence about the real SLN21 drawings; the real-source evaluation is a
separate development tool and report.
"""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.constants import VALID_OK
from bim_engine.dimension_annotations import (
    DIMENSION_ANNOTATION_VERSION,
    PROPERTY_DEPTH,
    PROPERTY_WIDTH,
    STATUS_AMBIGUOUS,
    STATUS_OBSERVED,
    STATUS_SUPPORTED,
    STAGE_NOTE_BOUND,
    detect_dimension_annotations,
)
from bim_engine.spatial_geometry import SpatialIndex


def _seg(x0, y0, x1, y1, style="solid", kind="s"):
    return {
        "k": kind,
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
    # A short 45-degree termination tick crossing the dimension line.
    return _seg(x - size / 2, y - size / 2, x + size / 2, y + size / 2)


def _detect(spans, geometry, *, width=600.0, height=400.0, scale="1:50"):
    return detect_dimension_annotations(
        page_uid="page-test",
        spans=spans,
        geometry=geometry,
        page_width=width,
        page_height=height,
        scale=scale,
    )


def test_single_supported_dimension_line():
    # 100 pt at 1:50 = 1763.9 mm; the printed value is the source of value.
    geometry = [
        _seg(100, 100, 200, 100),
        _tick(100, 100),
        _tick(200, 100),
    ]
    detection = _detect([_span("1764", 145, 90, 155, 98)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.printed_value == 1764
    assert annotation.span_pt == 100
    assert annotation.scale_agreement
    assert annotation.comparison_eligible is False
    assert annotation.extractor_version == DIMENSION_ANNOTATION_VERSION


def test_broken_dimension_line_around_text():
    geometry = [
        _seg(100, 100, 144, 100),
        _seg(156, 100, 200, 100),
        _tick(100, 100),
        _tick(200, 100),
    ]
    detection = _detect([_span("1764", 145, 90, 155, 98)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.termination["reconstruction"] == "broken_line"
    assert annotation.boundaries == (100.0, 200.0)


def test_scale_mismatch_is_not_admitted():
    # A 200 mm rebar-spacing-looking value beside a 500 mm line: both
    # terminations exist, but no declared scale agrees. It must stay ambiguous.
    geometry = [
        _seg(100, 100, 200, 100),
        _tick(100, 100),
        _tick(200, 100),
    ]
    detection = _detect([_span("200", 145, 90, 155, 98)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_AMBIGUOUS
    assert annotation.comparison_eligible is False
    assert "scale" in annotation.reason


def test_footprint_edge_is_not_used_as_dimension_line():
    # A 100x100 pt footprint whose top edge is also a scale-consistent line,
    # and a separate dimension line 10 pt above it. The footprint edge must be
    # rejected; the separate line is the annotation.
    geometry = [
        _seg(100, 100, 200, 100),
        _seg(200, 100, 200, 200),
        _seg(200, 200, 100, 200),
        _seg(100, 200, 100, 100),
        _seg(100, 90, 200, 90),
        _tick(100, 90),
        _tick(200, 90),
    ]
    detection = _detect([_span("1764", 145, 80, 155, 88)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.dimension_line == 90


def test_printed_size_note_binds_one_local_detail_view():
    # 500 mm at 1:20 is 70.866 pt.
    s = 500.0 / (25.4 / 72.0 * 20.0)
    x0, y0 = 100.0, 200.0
    x1, y1 = x0 + s, y0 + s
    geometry = [
        # The measured footprint.
        _seg(x0, y0, x1, y0),
        _seg(x1, y0, x1, y1),
        _seg(x1, y1, x0, y1),
        _seg(x0, y1, x0, y0),
        # Horizontal dimension line above it.
        _seg(x0, y0 - 10, x1, y0 - 10),
        _tick(x0, y0 - 10),
        _tick(x1, y0 - 10),
        # Vertical dimension line to its right.
        _seg(x1 + 10, y0, x1 + 10, y1),
        _seg(x1 + 4, y0, x1 + 16, y0),
        _seg(x1 + 16, y1, x1 + 4, y1),
        _tick(x1 + 10, y0),
        _tick(x1 + 10, y1),
    ]
    spans = [
        _span("1:20", 100, 150, 130, 160, size=9),
        _span("Steypt sýla 500x500mm", 100, 165, 180, 175, size=9),
        _span("500", x0 + s / 2 - 5, y0 - 20, x0 + s / 2 + 5, y0 - 12),
        _span("500", x1 + 14, y0 + s / 2 - 5, x1 + 22, y0 + s / 2 + 5, dx=0.0, dy=1.0),
    ]
    detection = _detect(spans, geometry, scale="1:20")
    assert len(detection.annotations) == 2
    for annotation in detection.annotations:
        assert annotation.stage == STAGE_NOTE_BOUND
        assert annotation.note_binding is not None
        assert annotation.note_binding["element_type"] == "column"
        assert annotation.identity_scope == "type_level_local_detail"
        assert annotation.comparison_eligible is False
    assert {a.property_name for a in detection.annotations} == {
        PROPERTY_WIDTH,
        PROPERTY_DEPTH,
    }


def test_rectangle_at_requires_all_four_drawn_sides():
    geometry = [
        _seg(100, 100, 200, 100),
        _seg(200, 100, 200, 200),
        _seg(200, 200, 100, 200),
        _seg(100, 200, 100, 100),
    ]
    index = SpatialIndex(geometry)
    rectangle = index.rectangle_at(100, 100, 200, 200)
    assert rectangle is not None
    assert rectangle.bbox == (100.0, 100.0, 200.0, 200.0)
    assert index.rectangle_at(100, 100, 202, 200) is None


def test_value_without_line_is_persisted_as_observed():
    detection = _detect([_span("300", 145, 90, 155, 98)], [])
    assert detection.printed_values == 1
    assert detection.values_without_line == 1
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_OBSERVED
    assert annotation.dimension_line is None
    assert annotation.boundaries is None
    assert annotation.comparison_eligible is False
    assert "stage A" in annotation.reason


def test_extension_lines_crossing_the_line_are_not_a_footprint_edge():
    # The classic layout: a separate dimension line above a rectangle, with
    # extension lines from the object edges that pass through the dimension
    # line. The line must not be rejected as the rectangle's top side.
    geometry = [
        _seg(100, 100, 200, 100),
        _seg(200, 100, 200, 200),
        _seg(200, 200, 100, 200),
        _seg(100, 200, 100, 100),
        _seg(100, 90, 200, 90),
        _seg(100, 100, 100, 80),
        _seg(200, 100, 200, 80),
        _tick(100, 90),
        _tick(200, 90),
    ]
    detection = _detect([_span("1764", 145, 80, 155, 88)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.dimension_line == 90


def test_non_crossing_extension_lines_are_conservatively_ambiguous():
    # If extension lines stop exactly at the line and are closed by an opposite
    # side, the evidence is indistinguishable from a footprint side by the
    # current rules. The layer refuses to guess and records the specific reason.
    # This is a documented recall limitation, not a silent false success.
    geometry = [
        _seg(100, 100, 200, 100),
        _seg(200, 100, 200, 200),
        _seg(200, 200, 100, 200),
        _seg(100, 200, 100, 100),
        _seg(100, 90, 200, 90),
        _seg(100, 100, 100, 90),
        _seg(200, 100, 200, 90),
        _tick(100, 90),
        _tick(200, 90),
    ]
    detection = _detect([_span("1764", 145, 80, 155, 88)], geometry)
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_AMBIGUOUS
    assert "closed-footprint side" in annotation.reason


def test_embedded_ratio_is_not_a_declared_scale():
    # 100 pt at 1:52 is 1834 mm; a load note "1:52 kN" must not be read as a
    # drawing scale. Without a real scale label the result stays ambiguous.
    geometry = [
        _seg(100, 100, 200, 100),
        _tick(100, 100),
        _tick(200, 100),
    ]
    detection = _detect(
        [
            _span("1834", 145, 90, 155, 98),
            _span("1:52 kN", 100, 80, 130, 88, size=8),
        ],
        geometry,
        scale=None,
    )
    assert len(detection.annotations) == 1
    annotation = detection.annotations[0]
    assert annotation.status == STATUS_AMBIGUOUS
    assert annotation.declared_scale_denominator is None
    assert annotation.evidence["declared_scales"] == []


def test_link_to_existing_chain_requires_the_printed_value():
    s = 500.0 / (25.4 / 72.0 * 20.0)
    x0, y0 = 100.0, 200.0
    x1, y1 = x0 + s, y0 + s
    geometry = [
        _seg(x0, y0, x1, y0),
        _seg(x1, y0, x1, y1),
        _seg(x1, y1, x0, y1),
        _seg(x0, y1, x0, y0),
        _seg(x0, y0 - 10, x1, y0 - 10),
        _tick(x0, y0 - 10),
        _tick(x1, y0 - 10),
    ]
    spans = [
        _span("1:20", 100, 150, 130, 160, size=9),
        _span("500", x0 + s / 2 - 5, y0 - 20, x0 + s / 2 + 5, y0 - 12),
    ]

    def chain(value):
        return SimpleNamespace(
            validation_status=VALID_OK,
            footprint=(x0, y0, x1, y1),
            direction="horizontal",
            property_name="cross_section_width",
            value=value,
            unit="mm",
            chain_key=f"chain-{value}",
            element_mark="S2",
            element_type="column",
        )

    matching = _detect(spans, geometry, scale="1:20")
    # Re-run with the admitted chain; the helper does not accept chains, so use
    # the public function directly.
    with_chain = detect_dimension_annotations(
        page_uid="page-test",
        spans=spans,
        geometry=geometry,
        page_width=600.0,
        page_height=400.0,
        scale="1:20",
        admitted_chains=[chain(500.0)],
    )
    assert len(matching.annotations) == 1
    assert with_chain.annotations[0].linkage is not None
    assert with_chain.annotations[0].linkage["new_comparison"] is False
    mismatch = detect_dimension_annotations(
        page_uid="page-test",
        spans=spans,
        geometry=geometry,
        page_width=600.0,
        page_height=400.0,
        scale="1:20",
        admitted_chains=[chain(600.0)],
    )
    assert mismatch.annotations[0].linkage is None


def test_title_block_numerals_are_not_annotations():
    # Same geometry as a real annotation, but the text sits in the bottom-right
    # title-block region. It must not be promoted.
    geometry = [
        _seg(100, 100, 200, 100),
        _tick(100, 100),
        _tick(200, 100),
    ]
    detection = _detect(
        [_span("1764", 520, 360, 530, 368)],
        geometry,
        width=600.0,
        height=400.0,
    )
    assert detection.printed_values == 0
    assert detection.annotations == ()
