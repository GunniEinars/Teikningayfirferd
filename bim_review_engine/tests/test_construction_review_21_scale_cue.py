"""CONSTRUCTION REVIEW-21 — explicit printed scale-cue recognition.

The shared scale parser already understood a *bare* complete metric or imperial
architectural label. A real unfamiliar architectural set (Wikimedia/Amatect
farmhouse, CC BY-SA 3.0) prints the label as one run with a cue prefix:

    SCALE: 1/4" =1'-0"

Every sheet therefore resolved to ``scale_status = unresolved`` and no
scale-dependent dimension could be supported. The fix recognises one explicit
leading cue (``SCALE:``, ``MÁLSTIKA:``, ``MÆLIKVARÐI@A1:``) before a complete
label while still refusing a ratio embedded in prose. These tests prove the
parser contract and the production view/annotation consequences; they do not
change any comparison, subject or finding rule.
"""

from __future__ import annotations

import os

import pytest

from bim_engine.dimension_annotations import (
    STATUS_AMBIGUOUS,
    STATUS_OBSERVED,
    STATUS_SUPPORTED,
    detect_dimension_annotations,
)
from bim_engine.drawing_views import detect_drawing_views
from bim_engine.scale_convention import (
    SCALE_CONVENTION_VERSION,
    is_scale_notation,
    parse_scale_denominator,
    strip_scale_notation,
)


@pytest.mark.parametrize(
    "text,expected",
    [
        ('1 1/2" = 1\'-0"', 8),
        ('1-1/2" = 1\'-0"', 8),
        ('SCALE: 1-1/2" =1\'-0"', 8),
        # The real unfamiliar-producer form.
        ('SCALE: 1/4" =1\'-0"', 48),
        ('SCALE: 1/2" =1\'-0"', 24),
        ('SCALE 1/8" = 1\'-0"', 96),
        ("SCALE: 1:50", 50),
        ("Scale: 1:200", 200),
        # Icelandic title-block forms, with and without an @A1 qualifier.
        ("MÁLSTIKA: 1:100", 100),
        ("MÆLIKVARÐI@A1: 1:50", 50),
        ("Kvarði: 1:50", 50),
        # ASCII spellings observed from damaged/OCR text.
        ("MALSTIKA: 1:100", 100),
        ("MAELIKVARDI: 1:50", 50),
    ],
)
def test_explicit_cue_before_a_complete_label_is_recognised(text, expected):
    assert parse_scale_denominator(text) == expected
    assert is_scale_notation(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "SCALE:",
        "SCALE: typical details",
        "SCALE NOTE 1:50",          # extra words between cue and label
        "see scale 1:50 for details",
        "drawing 1:50",
        'PLAN 1/4" = 1\'-0"',       # cue is not a scale cue
        "A101",
    ],
)
def test_cue_does_not_admit_an_embedded_or_incomplete_ratio(text):
    assert parse_scale_denominator(text) is None
    assert is_scale_notation(text) is False


def test_cue_prefixed_label_is_fully_removed_by_heading_cleanup():
    assert strip_scale_notation("SCALE: 1:50") == ""
    # A heading that merely contains a ratio keeps its non-scale text.
    assert strip_scale_notation("ÁSÝND 1:50").strip() == "ÁSÝND"


def test_scale_convention_version_advanced():
    assert SCALE_CONVENTION_VERSION == "1.1.0"


# ---------------------------------------------------------------------------
# Production integration (same helper shape as test_scale_convention.py)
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


def test_cue_prefixed_scale_becomes_an_explicit_view_declaration():
    spans = [_span('SCALE: 1/4" =1\'-0"', 100, 60, 210, 76)]
    geometry = [_seg(100, 120, 500, 120)]
    detection = detect_drawing_views(
        page_uid="page-cue-view",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        rotation=0,
    )
    assert detection.views
    view = detection.views[0]
    assert view.scale_status == "explicit"
    assert view.applicable_scales == (48,)
    assert view.scale_declarations[0].text == 'SCALE: 1/4" =1\'-0"'
    # The value, not the cue, is the printed scale.
    assert view.scale_declarations[0].denominator == 48


def test_cue_prefixed_scale_governs_a_real_measurement():
    spans = [
        _span('SCALE: 1/4" =1\'-0"', 100, 60, 210, 76),
        _span("1693", 145, 240, 175, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = detect_dimension_annotations(
        page_uid="page-cue-measure",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        scale=None,
    )
    annotation = next(item for item in detection.annotations if item.printed_value == 1693)
    assert annotation.status == STATUS_SUPPORTED
    assert annotation.declared_scale_denominator == 48
    assert annotation.view_scale_status == "explicit"


def test_cue_prefixed_scale_does_not_admit_a_contradiction():
    # The same 100 pt span is 3386.67 mm at 1/8" = 1'-0"; a printed 1693 must
    # not be validated against a scale it does not corroborate.
    spans = [
        _span('SCALE: 1/8" =1\'-0"', 100, 60, 210, 76),
        _span("1693", 145, 240, 175, 248),
    ]
    geometry = [
        _seg(100, 250, 200, 250),
        _tick(100, 250),
        _tick(200, 250),
    ]
    detection = detect_dimension_annotations(
        page_uid="page-cue-mismatch",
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


def test_title_block_cue_token_is_not_a_view_declaration():
    # Preserve the existing rule: a scale printed in the title-block strip is
    # sheet metadata, not a view declaration.
    spans = [_span('SCALE: 1/4" =1\'-0"', 860, 620, 970, 636)]
    geometry = [_seg(100, 120, 500, 120)]
    detection = detect_drawing_views(
        page_uid="page-cue-titleblock",
        spans=spans,
        geometry=geometry,
        page_width=1000.0,
        page_height=700.0,
        rotation=0,
    )
    assert detection.views[0].scale_status == "unresolved"
    assert any(d.kind == "title_block" for d in detection.excluded_declarations)


# ---------------------------------------------------------------------------
# Opt-in real-source check (bytes stay outside Git)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.environ.get("BIM_CR21_FARMHOUSE_PDF"),
    reason="set BIM_CR21_FARMHOUSE_PDF to the CC BY-SA 3.0 farmhouse PDF",
)
def test_real_farmhouse_set_yields_an_explicit_scale():
    import fitz

    doc = fitz.open(os.environ["BIM_CR21_FARMHOUSE_PDF"])
    found = set()
    explicit_pages = 0
    for page in doc:
        spans = []
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    x0, y0, x1, y1 = span["bbox"]
                    spans.append(
                        {
                            "text": span["text"],
                            "x0": x0,
                            "y0": y0,
                            "x1": x1,
                            "y1": y1,
                            "size": span["size"],
                            "direction_x": line.get("dir", (1, 0))[0],
                            "direction_y": line.get("dir", (1, 0))[1],
                        }
                    )
        geometry = []
        for path in page.get_drawings():
            for item in path.get("items", []):
                if item[0] == "l":
                    p1, p2 = item[1], item[2]
                    geometry.append(
                        {
                            "k": "s", "x0": p1.x, "y0": p1.y, "x1": p2.x, "y1": p2.y,
                            "style": "solid", "w": 1.0, "path": 1, "item": 0,
                            "seqno": 1, "layer": "",
                        }
                    )
        detection = detect_drawing_views(
            page_uid=f"real-farmhouse-p{page.number}",
            spans=spans,
            geometry=geometry,
            page_width=page.rect.width,
            page_height=page.rect.height,
            rotation=page.rotation,
        )
        if any(v.scale_status == "explicit" for v in detection.views):
            explicit_pages += 1
        found.update(
            d.denominator for v in detection.views for d in v.scale_declarations
        )
    assert explicit_pages >= 20
    assert 48 in found          # 1/4" = 1'-0"
    assert 8 in found           # 1-1/2" = 1'-0"
