"""Phase 4 offline checks against the real drawing collection (rendering only).

These tests prove acceptance criterion 1 on real A1 drawings: pages render,
crops around real anchor coordinates map back to source PDF points, and the
source PDFs are never modified. No model is contacted.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from bim_engine.visual_rendering import (
    open_document,
    render_around_anchor,
    render_page,
    render_region,
)

DRAWINGS = Path(__file__).resolve().parents[2] / "Drawings (images and pdf)"
A43 = DRAWINGS / "77031-TC-902-20000-1-10-A43.pdf"
ZZ17 = DRAWINGS / "77031-TC-902-20000-3-ZZ-017.pdf"

pytestmark = pytest.mark.skipif(not DRAWINGS.exists(), reason="real drawing collection not present")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_real_a1_page_renders_and_anchor_crop_maps_to_pdf():
    if not A43.exists():
        pytest.skip("A43 not present")
    before = _sha(A43)
    doc = open_document(A43)
    try:
        full = render_page(doc, 0, "A43", dpi=150, max_pixels=4_000_000)
        # Known A43 cut marker "1" per the project review ledger: (142, 126)
        crop = render_around_anchor(doc, 0, "A43", 142, 126, context_pt=260, dpi=200,
                                    max_pixels=4_000_000)
    finally:
        doc.close()
    after = _sha(A43)
    assert before == after, "source PDF must never be modified by rendering"

    assert full.img_width > 500 and full.img_height > 400
    assert full.page_rect[2] > 2000 and full.page_rect[3] > 1500  # A1 landscape

    assert crop.contains_pdf(142, 126)
    px, py = crop.pdf_to_pixel(142, 126)
    x, y = crop.pixel_to_pdf(px, py)
    assert abs(x - 142) < 0.01 and abs(y - 126) < 0.01
    # crop must retain surrounding context, not isolate a single glyph
    assert (crop.clip[2] - crop.clip[0]) >= 200


def test_multiple_resolutions_preserve_identical_pdf_mapping():
    if not A43.exists():
        pytest.skip("A43 not present")
    doc = open_document(A43)
    try:
        low = render_page(doc, 0, "A43", dpi=72, max_pixels=8_000_000)
        high = render_region(doc, 0, "A43", (100, 100, 600, 500), dpi=300,
                             max_pixels=8_000_000)
    finally:
        doc.close()
    assert high.dpi > low.dpi
    # the crop's pixel size is exactly crop_width_pt * (dpi/72)
    assert abs(high.img_width - (500.0 * 300.0 / 72.0)) <= 2
    assert low.pdf_to_pixel(200, 200) != high.pdf_to_pixel(200, 200)
    for x, y in [(200.0, 200.0), (500.0, 500.0)]:
        bx, by = low.pixel_to_pdf(*low.pdf_to_pixel(x, y))
        assert abs(bx - x) < 0.01 and abs(by - y) < 0.01


def test_real_elevation_sheet_renders():
    if not ZZ17.exists():
        pytest.skip("ZZ-017 not present")
    doc = open_document(ZZ17)
    try:
        img = render_page(doc, 0, "ZZ17", dpi=120, max_pixels=6_000_000)
    finally:
        doc.close()
    assert img.img_width > 500
    assert img.image_bytes[:8] == b"\x89PNG\r\n\x1a\n"
