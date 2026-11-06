"""Phase 4 rendering + coordinate-transform tests (offline, deterministic)."""

from __future__ import annotations

import fitz
import pytest

from bim_engine.visual_rendering import (
    RenderError,
    clamp_rect,
    context_rect_around,
    open_document,
    open_page_frame,
    plan_tiles,
    render_page,
    render_region,
    render_around_anchor,
)


def _drawing_pdf(tmp_path, *, width=400, height=300, rotation=0, rect=(100, 80, 140, 120)):
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    if rotation:
        page.set_rotation(rotation)
    page.draw_rect(fitz.Rect(*rect), color=(1, 0, 0), fill=(1, 0, 0))
    path = tmp_path / f"drawing_{width}x{height}_r{rotation}.pdf"
    doc.save(str(path))
    doc.close()
    return str(path), rect


def _pixel(pix, x, y):
    return pix.pixel(int(x), int(y))


def test_page_frame_reports_unrotated_geometry(tmp_path):
    src, _ = _drawing_pdf(tmp_path, rotation=90, width=400, height=300)
    doc = open_document(src)
    try:
        frame = open_page_frame(doc, 0)
        assert frame.rotation == 90
        assert frame.width == pytest.approx(400)
        assert frame.height == pytest.approx(300)
        assert frame.rect[2] == pytest.approx(400)
    finally:
        doc.close()


def test_region_render_maps_pixels_back_to_pdf(tmp_path):
    src, rect = _drawing_pdf(tmp_path)
    doc = open_document(src)
    try:
        img = render_region(doc, 0, "p", (50, 50, 250, 200), dpi=144)
    finally:
        doc.close()
    # round-trip of the red rect corners
    for (x, y) in [(rect[0], rect[1]), (rect[2], rect[3])]:
        px, py = img.pdf_to_pixel(x, y)
        bx, by = img.pixel_to_pdf(px, py)
        assert bx == pytest.approx(x, abs=0.01)
        assert by == pytest.approx(y, abs=0.01)
        assert img.pixel_within_image(px, py)
    # the centre of the red rect must actually be red in the rendered PNG
    cx, cy = img.pdf_to_pixel((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
    pix = fitz.Pixmap(img.image_bytes)
    r, g, b = _pixel(pix, cx, cy)[:3]
    assert r > 200 and g < 80 and b < 80


def test_rotation_neutralized_render_matches_stored_coordinates(tmp_path):
    src, rect = _drawing_pdf(tmp_path, rotation=90)
    doc = open_document(src)
    try:
        img = render_page(doc, 0, "p", dpi=72)
    finally:
        doc.close()
    # Unrotated frame: width 400 x height 300 at 72 dpi -> 400x300 px.
    assert img.img_width == 400
    assert img.img_height == 300
    cx, cy = img.pdf_to_pixel((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
    pix = fitz.Pixmap(img.image_bytes)
    r, g, b = _pixel(pix, cx, cy)[:3]
    assert r > 200 and g < 80 and b < 80


def test_adaptive_resolution_respects_max_pixels(tmp_path):
    src, _ = _drawing_pdf(tmp_path, width=2000, height=1000)
    doc = open_document(src)
    try:
        img = render_page(doc, 0, "p", dpi=300, max_pixels=250_000)
    finally:
        doc.close()
    assert img.img_width * img.img_height <= 260_000
    assert img.dpi < 300


def test_plan_tiles_splits_large_page_and_keeps_full_page_when_small():
    small = (0.0, 0.0, 400.0, 300.0)
    assert len(plan_tiles(small, dpi=72, max_pixels=1_000_000)) == 1
    large = (0.0, 0.0, 3000.0, 2000.0)
    tiles = plan_tiles(large, dpi=300, max_pixels=2_000_000)
    assert len(tiles) > 1
    # every tile stays within the page
    for t in tiles:
        assert t[0] >= -0.01 and t[1] >= -0.01
        assert t[2] <= 3000.01 and t[3] <= 2000.01


def test_clamp_rect_and_context_rect_minimum(tmp_path):
    frame = (0.0, 0.0, 100.0, 100.0)
    assert clamp_rect((-10, -10, 50, 50), frame) == (0.0, 0.0, 50.0, 50.0)
    ctx = context_rect_around(frame, 50, 50, context_pt=10, min_pt=40)
    assert ctx[2] - ctx[0] >= 40
    assert ctx[0] >= 0 and ctx[3] <= 100


def test_render_error_for_out_of_range_page(tmp_path):
    src, _ = _drawing_pdf(tmp_path)
    doc = open_document(src)
    try:
        with pytest.raises(RenderError):
            open_page_frame(doc, 5)
    finally:
        doc.close()


def _multi_rotation_pdf(tmp_path, rotations=(0, 90, 180, 270)):
    """One document with several pages, each carrying its own /Rotate value."""

    doc = fitz.open()
    rect = (100, 80, 140, 120)
    for rotation in rotations:
        page = doc.new_page(width=400, height=300)
        if rotation:
            page.set_rotation(rotation)
        # The rectangle is always drawn in the stored (unrotated) frame.
        page.draw_rect(fitz.Rect(*rect), color=(1, 0, 0), fill=(1, 0, 0))
    path = tmp_path / "multi-rotation.pdf"
    doc.save(str(path))
    doc.close()
    return str(path), rect


def test_successive_regions_report_true_rotation_and_restore_page(tmp_path):
    src, _ = _multi_rotation_pdf(tmp_path)
    rotations = [0, 90, 180, 270]
    doc = open_document(src)
    try:
        for index, expected in enumerate(rotations):
            assert doc[index].rotation == expected
            frame = open_page_frame(doc, index)
            assert frame.rotation == expected
            # Reading the frame must not leave the shared page mutated.
            assert doc[index].rotation == expected
            img = render_region(doc, index, f"p{index}", (50, 50, 250, 200), dpi=72)
            assert img.rotation == expected
            # Rendering must also leave the page unmutated for the next region.
            assert doc[index].rotation == expected
            # Unrotated page frame: 400x300, not the rotated 300x400.
            assert img.page_rect == (0.0, 0.0, 400.0, 300.0)
    finally:
        doc.close()


def test_regions_render_correctly_in_reverse_and_repeated_order(tmp_path):
    src, rect = _multi_rotation_pdf(tmp_path)
    rotations = [0, 90, 180, 270]
    order = [3, 1, 0, 2, 3, 3, 1]
    doc = open_document(src)
    try:
        for index in order:
            expected = rotations[index]
            img = render_region(doc, index, f"p{index}", (50, 50, 250, 200), dpi=72)
            assert img.rotation == expected
            assert doc[index].rotation == expected
            # The red source rectangle still maps onto a red rendered pixel in
            # the stored (unrotated) coordinate space for every orientation.
            cx, cy = img.pdf_to_pixel(
                (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            )
            pix = fitz.Pixmap(img.image_bytes)
            r, g, b = _pixel(pix, cx, cy)[:3]
            assert r > 200 and g < 80 and b < 80, (
                f"page {index} rotation {expected} mapped marker to non-red pixel"
            )
            # Round-trip mapping stays exact.
            bx, by = img.pixel_to_pdf(cx, cy)
            assert bx == pytest.approx((rect[0] + rect[2]) / 2, abs=0.01)
            assert by == pytest.approx((rect[1] + rect[3]) / 2, abs=0.01)
    finally:
        doc.close()


def test_page_frame_and_render_do_not_mutate_rotation_metadata(tmp_path):
    src, _ = _multi_rotation_pdf(tmp_path)
    doc = open_document(src)
    try:
        before = [doc[i].rotation for i in range(doc.page_count)]
        for i in range(doc.page_count):
            open_page_frame(doc, i)
            render_page(doc, i, f"p{i}", dpi=72)
        after = [doc[i].rotation for i in range(doc.page_count)]
        assert after == before == [0, 90, 180, 270]
    finally:
        doc.close()


def test_anchor_render_contains_anchor_point(tmp_path):
    src, rect = _drawing_pdf(tmp_path)
    doc = open_document(src)
    try:
        cx = (rect[0] + rect[2]) / 2
        cy = (rect[1] + rect[3]) / 2
        img = render_around_anchor(doc, 0, "p", cx, cy, context_pt=120, dpi=144)
    finally:
        doc.close()
    assert img.contains_pdf(cx, cy)
    px, py = img.pdf_to_pixel(cx, cy)
    assert img.pixel_within_image(px, py)
    bx, by = img.pixel_to_pdf(px, py)
    assert bx == pytest.approx(cx, abs=0.01)
    assert by == pytest.approx(cy, abs=0.01)
