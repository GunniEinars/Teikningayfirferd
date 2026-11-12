"""CONSTRUCTION REVIEW-15/16 — imperial/architectural scale convention recognition.

These tests prove the shared scale parser and its production use. CR15 recorded
that an imperial sheet's *linear dimension units* were not the engine's
millimetre convention and were therefore refused. CONSTRUCTION REVIEW-16 adds
the unified ``engineering_quantity`` parser, so an imperial ``5'-6"`` is now
normalised to 1676.4 mm (exact 5.5 ft at 304.8 mm/ft) and can be validated
against the declared imperial scale. The guard against a false *bare-number*
unit basis (treating ``5`` or ``6`` as millimetres) is retained.
"""

from __future__ import annotations

import pytest

from bim_engine.dimension_annotations import (
    STATUS_AMBIGUOUS,
    STATUS_OBSERVED,
    STATUS_SUPPORTED,
    detect_dimension_annotations,
)
from bim_engine.drawing_views import detect_drawing_views
from bim_engine.scale_convention import (
    is_scale_notation,
    parse_scale_denominator,
    scale_denominator_in_text,
    strip_scale_notation,
)


# ---------------------------------------------------------------------------
# Parser unit proofs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text,expected",
    [
        # Metric ratio path is unchanged.
        ("1:50", 50),
        ("1 : 100", 100),
        ("1 : 20", 20),
        # Imperial architectural scales (US convention).
        ('1/8" = 1\'-0"', 96),
        ('3/32" = 1\'-0"', 128),
        ('1/4" = 1\'-0"', 48),
        ('3/8" = 1\'-0"', 32),
        ('1/2" = 1\'-0"', 24),
        ('3/4" = 1\'-0"', 16),
        ('1" = 1\'-0"', 12),
        ('1 1/2" = 1\'-0"', 8),
        ('3" = 1\'-0"', 4),
        ('12" = 1\'-0"', 1),
        ('1" = 30\'-0"', 360),
        ('1/2" = 1\'', 24),
        ('1/4" = 1\' - 0"', 48),
    ],
)
def test_parse_scale_denominator_recognises_both_conventions(text, expected):
    assert parse_scale_denominator(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "A101",
        "Grunnmynd 1/4",     # a title, not a scale label
        'PLAN 1/4" = 1\'-0"',  # a scale embedded in a title is not a full label
        "1:52 kN",           # a load note is not a standalone scale label
        "NOT A SCALE",
    ],
)
def test_parse_scale_denominator_refuses_non_labels(text):
    assert parse_scale_denominator(text) is None
    assert is_scale_notation(text) is False


def test_scale_in_text_and_heading_cleanup():
    assert scale_denominator_in_text('PLAN 1/4" = 1\'-0"') == 48
    assert scale_denominator_in_text("ÁSÝND 1:50") == 50
    assert scale_denominator_in_text("A101") is None
    assert strip_scale_notation('PLAN 1/4" = 1\'-0"').strip() == "PLAN"
    assert strip_scale_notation("ÁSÝND 1:50").strip() == "ÁSÝND"


def test_imperial_scale_is_recognised_as_notation():
    assert is_scale_notation('1/8" = 1\'-0"') is True
    assert is_scale_notation("1:50") is True


# ---------------------------------------------------------------------------
# Production integration: a real view declares an imperial scale
# ---------------------------------------------------------------------------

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


def test_imperial_scale_declaration_becomes_an_explicit_view_scale():
    spans = [
        _span('1/4" = 1\'-0"', 100, 60, 150, 76),
    ]
    geometry = [_seg(100, 120, 500, 120)]
    detection = detect_drawing_views(
        page_uid="page-imperial",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        rotation=0,
    )
    assert detection.views, "an imperial declaration must create a view"
    view = detection.views[0]
    assert view.scale_status == "explicit"
    assert view.applicable_scales == (48,)
    assert [d.denominator for d in view.scale_declarations] == [48]
    assert view.scale_declarations[0].text == '1/4" = 1\'-0"'


def test_metric_scale_declaration_is_unchanged():
    spans = [_span("1:50", 100, 60, 130, 76)]
    geometry = [_seg(100, 120, 500, 120)]
    detection = detect_drawing_views(
        page_uid="page-metric",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        rotation=0,
    )
    view = detection.views[0]
    assert view.scale_status == "explicit"
    assert view.applicable_scales == (50,)


def test_imperial_scale_governs_measurement():
    """A drawn span is validated against an imperial declaration, not merely read.

    ``mm_per_pt = 25.4 / 72 * 48`` at ``1/4" = 1'-0"``. A 100 pt span is
    therefore 1693.33 mm of model length, which a printed value of 1693 agrees
    with inside the existing 2 % tolerance.
    """
    spans = [
        _span('1/4" = 1\'-0"', 100, 60, 150, 76),
        _span("1693", 145, 240, 175, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = detect_dimension_annotations(
        page_uid="page-imperial-measure",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        scale=None,
    )
    annotation = next(item for item in detection.annotations if item.printed_value == 1693)
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.declared_scale_denominator == 48
    assert annotation.applicable_scales == (48,)
    assert annotation.view_scale_status == "explicit"


def test_imperial_scale_does_not_admit_a_span_that_does_not_agree():
    # The same 100 pt span is 3386.67 mm at 1/8" = 1'-0"; a printed 1693 must not
    # be validated against a scale it does not corroborate.
    spans = [
        _span('1/8" = 1\'-0"', 100, 60, 150, 76),
        _span("1693", 145, 240, 175, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = detect_dimension_annotations(
        page_uid="page-imperial-mismatch",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        scale=None,
    )
    annotation = next(item for item in detection.annotations if item.printed_value == 1693)
    assert annotation.status != STATUS_SUPPORTED
    assert annotation.status in (STATUS_AMBIGUOUS, STATUS_OBSERVED)
    assert annotation.scale_agreement is False


def test_imperial_linear_dimension_is_normalised_not_read_as_bare_mm():
    """An imperial feet/inches dimension is normalised to exact millimetres.

    CR16: ``5'-6"`` is 1676.4 mm. The 100 pt line at ``1/4" = 1'-0"`` measures
    1693.3 mm, which agrees within tolerance, so the annotation is supported on
    its *correct* imperial basis. The historical hazard — reading the bare ``5``
    or ``6`` as millimetres — must never happen.
    """
    spans = [
        _span('1/4" = 1\'-0"', 100, 60, 150, 76),
        _span('5\'-6"', 145, 240, 175, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = detect_dimension_annotations(
        page_uid="page-imperial-units",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        scale=None,
    )
    assert all(item.printed_value not in (5.0, 6.0, 66.0) for item in detection.annotations)
    imperial = next(
        item for item in detection.annotations if abs(item.printed_value - 1676.4) < 1e-6
    )
    assert imperial.status == STATUS_SUPPORTED
    assert imperial.scale_agreement is True
    assert imperial.printed_unit == "mm"
    assert imperial.unit_status == "explicit_imperial_value_notation"
    quantity = imperial.evidence["quantity"]
    assert quantity["original_unit"] == "ft"
    assert quantity["unit_authority"] == "explicit_imperial_notation"
    assert quantity["raw_text"] == '5\'-6"'
