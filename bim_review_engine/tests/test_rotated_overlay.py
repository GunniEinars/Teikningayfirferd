"""Intrinsic-rotation evidence-overlay coordinate verification (Phase 5B A2).

The engine stores text coordinates in the *unrotated* page frame (PyMuPDF's
``get_text`` frame), while the native PDF.js viewer renders the page with its
intrinsic ``/Rotate`` applied. This test proves the two agree for pages rotated
by 0/90/180/270 degrees, and for a rotated page with a non-zero CropBox.

It reproduces the *exact* transform chain used by ``desktop/src/pdf/viewer.ts``:

    engine rect  --rectToUser-->  PDF user space (bottom-left origin)
                 --pdf.js PageViewport.convertToViewportPoint-->  viewport pixels

and compares the result with PyMuPDF's own ``page.rotation_matrix`` mapping,
which is the ground truth for where the text is actually displayed.
"""

from __future__ import annotations

from dataclasses import dataclass

import fitz
import pytest

from bim_engine.extraction import extract_page


# ---------------------------------------------------------------------------
# Faithful ports of the viewer's transform + pdf.js PageViewport
# ---------------------------------------------------------------------------


def rect_to_user(rect: dict, frame: dict) -> tuple[float, float, float, float]:
    """Exact port of ``rectToUser`` in viewer.ts."""
    page_rect = frame.get("page_rect") or [0, 0, 0, 0]
    crop = frame.get("cropbox") or None
    rx0 = float(page_rect[0] or 0)
    ry0 = float(page_rect[1] or 0)
    cx0 = float((crop[0] if crop else None) or rx0)
    cy1 = float((crop[3] if crop else None) or (page_rect[3] or 0))
    ux0 = cx0 + (rect["x0"] - rx0)
    uy0 = cy1 - (rect["y0"] - ry0)
    ux1 = cx0 + (rect["x1"] - rx0)
    uy1 = cy1 - (rect["y1"] - ry0)
    return ux0, uy0, ux1, uy1


@dataclass
class PageViewport:
    """Port of pdf.js ``display_utils.PageViewport`` (rotation + scale only)."""

    view_box: tuple[float, float, float, float]
    scale: float
    rotation: int

    def __post_init__(self) -> None:
        vx0, vy0, vx1, vy1 = self.view_box
        cx = (vx1 + vx0) / 2.0
        cy = (vy1 + vy0) / 2.0
        rot = self.rotation % 360
        table = {
            180: (-1, 0, 0, 1),
            90: (0, 1, 1, 0),
            270: (0, -1, -1, 0),
            0: (1, 0, 0, -1),
        }
        if rot not in table:
            raise ValueError(f"unsupported rotation {rot}")
        ra, rb, rc, rd = table[rot]
        s = self.scale
        if ra == 0:
            off_x = abs(cy - vy0) * s
            off_y = abs(cx - vx0) * s
            self.width = abs(vy1 - vy0) * s
            self.height = abs(vx1 - vx0) * s
        else:
            off_x = abs(cx - vx0) * s
            off_y = abs(cy - vy0) * s
            self.width = abs(vx1 - vx0) * s
            self.height = abs(vy1 - vy0) * s
        self.transform = (
            ra * s,
            rb * s,
            rc * s,
            rd * s,
            off_x - ra * s * cx - rc * s * cy,
            off_y - rb * s * cx - rd * s * cy,
        )

    def convert_to_viewport_point(self, x: float, y: float) -> tuple[float, float]:
        m = self.transform
        return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_rotated(path, *, rotation: int, cropbox=None):
    doc = fitz.open()
    page = doc.new_page(width=400, height=300)
    page.insert_text((50, 80), "TOKEN-X", fontsize=20)
    if cropbox is not None:
        page.set_cropbox(fitz.Rect(*cropbox))
    if rotation:
        page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()


def _token_span(doc):
    page = doc[0]
    pe = extract_page(doc, 0)
    span = next(s for s in pe.spans if "TOKEN-X" in s.text)
    return page, pe, span


def _viewer_box(pe, span):
    frame = {
        "page_rect": list(pe.rect),
        "cropbox": list(pe.cropbox),
        "mediabox": list(pe.mediabox),
        "rotation": pe.rotation,
    }
    rect = {"x0": span.x0, "y0": span.y0, "x1": span.x1, "y1": span.y1}
    ux0, uy0, ux1, uy1 = rect_to_user(rect, frame)
    vp = PageViewport(view_box=tuple(pe.cropbox), scale=1.0, rotation=pe.rotation)
    p0 = vp.convert_to_viewport_point(ux0, uy0)
    p1 = vp.convert_to_viewport_point(ux1, uy1)
    return p0, p1, vp


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_overlay_matches_intrinsic_rotation(tmp_path, rotation):
    path = tmp_path / f"rot{rotation}.pdf"
    _make_rotated(path, rotation=rotation)
    doc = fitz.open(str(path))
    try:
        page, pe, span = _token_span(doc)
        assert pe.rotation == rotation
        # Ground truth: where PyMuPDF places the text on the *displayed* page.
        rm = page.rotation_matrix
        gt_tl = fitz.Point(span.x0, span.y0) * rm
        gt_br = fitz.Point(span.x1, span.y1) * rm
        (p0, p1, _vp) = _viewer_box(pe, span)
        assert p0[0] == pytest.approx(gt_tl.x, abs=0.5)
        assert p0[1] == pytest.approx(gt_tl.y, abs=0.5)
        assert p1[0] == pytest.approx(gt_br.x, abs=0.5)
        assert p1[1] == pytest.approx(gt_br.y, abs=0.5)
    finally:
        doc.close()


@pytest.mark.parametrize("rotation", [90, 270])
def test_overlay_matches_rotation_with_cropbox_offset(tmp_path, rotation):
    path = tmp_path / f"rot_crop{rotation}.pdf"
    _make_rotated(path, rotation=rotation, cropbox=(40, 40, 360, 260))
    doc = fitz.open(str(path))
    try:
        page, pe, span = _token_span(doc)
        assert pe.rotation == rotation
        # PyMuPDF's rotation_matrix is relative to the (unrotated) CropBox frame
        # that get_text uses; the viewer must land on the same displayed point.
        rm = page.rotation_matrix
        gt_tl = fitz.Point(span.x0, span.y0) * rm
        gt_br = fitz.Point(span.x1, span.y1) * rm
        (p0, p1, vp) = _viewer_box(pe, span)
        assert p0[0] == pytest.approx(gt_tl.x, abs=0.5)
        assert p0[1] == pytest.approx(gt_tl.y, abs=0.5)
        assert p1[0] == pytest.approx(gt_br.x, abs=0.5)
        assert p1[1] == pytest.approx(gt_br.y, abs=0.5)
        # The viewport dimensions must be the rotated CropBox size.
        crop_w = pe.cropbox[2] - pe.cropbox[0]
        crop_h = pe.cropbox[3] - pe.cropbox[1]
        assert vp.width == pytest.approx(crop_h, abs=1.0)
        assert vp.height == pytest.approx(crop_w, abs=1.0)
    finally:
        doc.close()


def test_zoom_scales_linearly(tmp_path):
    path = tmp_path / "rot90.pdf"
    _make_rotated(path, rotation=90)
    doc = fitz.open(str(path))
    try:
        page, pe, span = _token_span(doc)
        (p0_1, _p1_1, vp1) = _viewer_box(pe, span)
        frame = {"page_rect": list(pe.rect), "cropbox": list(pe.cropbox)}
        ux0, uy0, _, _ = rect_to_user(
            {"x0": span.x0, "y0": span.y0, "x1": span.x1, "y1": span.y1}, frame
        )
        vp2 = PageViewport(view_box=tuple(pe.cropbox), scale=2.0, rotation=pe.rotation)
        p0_2 = vp2.convert_to_viewport_point(ux0, uy0)
        assert p0_2[0] == pytest.approx(p0_1[0] * 2.0, abs=0.5)
        assert p0_2[1] == pytest.approx(p0_1[1] * 2.0, abs=0.5)
    finally:
        doc.close()
