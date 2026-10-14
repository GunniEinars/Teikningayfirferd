"""V2 Phase 9 — localized inspection geometry & source binding (offline).

A localized inspection must represent a real bounded part of the source page with a
correct coordinate transform, page/region identity and containment proof. These
tests use a real synthetic PDF through the shipped renderer.

All offline: real PyMuPDF drawings, no network.
"""

from __future__ import annotations

import fitz
import pytest

from bim_engine.index_store import stable_hash
from bim_engine.visual_rendering import open_document, open_page_frame, render_page
from bim_engine.v2_localized_inspection import (
    LOCALIZED_RENDER_KIND,
    is_localized_kind,
    is_overview_kind,
    plan_localized_region,
    render_localized_region,
)
from tests._pdfgen import make_pdf


@pytest.fixture
def page_pdf(tmp_path):
    path = tmp_path / "sheet.pdf"
    make_pdf(path, [{"width": 1191, "height": 842, "text": "9500", "x": 600, "y": 400}])
    return path


def test_localized_region_kind_is_registered():
    # The localized regime must be one the shipped validator already treats as
    # high-resolution/localized, so no frozen artifact is modified.
    from bim_engine.visual_schema import _HIGH_RES_RENDER_KINDS
    assert LOCALIZED_RENDER_KIND in _HIGH_RES_RENDER_KINDS
    assert is_localized_kind(LOCALIZED_RENDER_KIND)
    assert is_overview_kind("page_overview")
    assert not is_overview_kind(LOCALIZED_RENDER_KIND)


def test_crop_is_bounded_not_the_whole_page(page_pdf):
    doc = open_document(page_pdf)
    try:
        frame = open_page_frame(doc, 0)
        page_area = (frame.rect[2] - frame.rect[0]) * (frame.rect[3] - frame.rect[1])
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        assert region.area_pt2 < page_area * 0.5
        image = render_localized_region(doc, 0, region, dpi=150.0)
        assert image.render_kind == LOCALIZED_RENDER_KIND
        # The crop clip is a strict sub-region of the page frame.
        assert (image.clip[2] - image.clip[0]) < (frame.rect[2] - frame.rect[0])
    finally:
        doc.close()


def test_crop_differs_from_whole_page_and_is_page_bound(page_pdf):
    doc = open_document(page_pdf)
    try:
        frame = open_page_frame(doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        crop = render_localized_region(doc, 0, region, dpi=150.0)
        page = render_page(doc, 0, "page-1", dpi=150.0)
        assert crop.image_sha256 != page.image_sha256
        assert crop.render_kind != page.render_kind
        # Region identity is page-bound: an identical crop on another page differs.
        other = plan_localized_region(
            "page-2", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        assert other.region_key != region.region_key
        assert region.region_key != ""
    finally:
        doc.close()


def test_coordinate_transform_round_trips_inside_crop(page_pdf):
    doc = open_document(page_pdf)
    try:
        frame = open_page_frame(doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        image = render_localized_region(doc, 0, region, dpi=150.0)
        # A known page coordinate inside the crop maps to an in-image pixel and back.
        px, py = image.pdf_to_pixel(600.0, 400.0)
        assert image.pixel_within_image(px, py)
        bx, by = image.pixel_to_pdf(px, py)
        assert abs(bx - 600.0) < 0.5 and abs(by - 400.0) < 0.5
        # The claimed reading is inside the requested source region.
        assert region.contains_pdf(600.0, 400.0)
    finally:
        doc.close()


def test_containment_rejects_outside_readings(page_pdf):
    doc = open_document(page_pdf)
    try:
        frame = open_page_frame(doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        assert region.contains_pdf(600.0, 400.0)
        assert not region.contains_pdf(50.0, 50.0)
        assert not region.contains_pdf(None, 400.0)
    finally:
        doc.close()


def test_rotation_neutralised_and_crop_source_unchanged(tmp_path):
    path = tmp_path / "rot.pdf"
    make_pdf(path, [{"width": 842, "height": 1191, "text": "A-1", "rotation": 90}])
    before = path.read_bytes()
    # Plan against one handle (which neutralises rotation in memory)...
    plan_doc = open_document(path)
    try:
        frame = open_page_frame(plan_doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(frame.rect[0] + 40, frame.rect[1] + 40), bounds=frame.rect,
        )
    finally:
        plan_doc.close()
    # ...and render from a *fresh* handle, whose first open captures the original
    # rotation as provenance (the renderer neutralises it only in memory).
    render_doc = open_document(path)
    try:
        image = render_localized_region(render_doc, 0, region, dpi=120.0)
        assert image.rotation == 90  # original rotation retained as provenance
        assert image.img_width > 0 and image.img_height > 0
    finally:
        render_doc.close()
    assert path.read_bytes() == before  # the source PDF is never modified


def test_explicit_source_bbox_is_padded_and_clamped():
    region = plan_localized_region(
        "p", reason="annotation", source_bbox=(100.0, 100.0, 120.0, 110.0),
        context_pt=36.0, bounds=(0.0, 0.0, 500.0, 500.0),
    )
    assert region.source_bbox == (100.0, 100.0, 120.0, 110.0)
    # Padded by the context bleed, but still clamped inside the page bounds.
    assert region.crop_bbox == (64.0, 64.0, 156.0, 146.0)
    assert region.contains_pdf(100.0, 100.0)


def test_min_size_is_enforced_for_tiny_point():
    region = plan_localized_region(
        "p", reason="low_trust_observation", centre_pt=(10.0, 10.0),
        context_pt=36.0, min_pt=8.0, bounds=(0.0, 0.0, 200.0, 200.0),
    )
    x0, y0, x1, y1 = region.crop_bbox
    assert (x1 - x0) >= 8.0 and (y1 - y0) >= 8.0
    assert x0 >= 0.0 and y0 >= 0.0


def test_region_digest_is_deterministic_and_geometry_bound():
    a = plan_localized_region("p", reason="r", source_bbox=(1, 2, 3, 4), context_pt=0)
    b = plan_localized_region("p", reason="r", source_bbox=(1, 2, 3, 4), context_pt=0)
    c = plan_localized_region("p", reason="r", source_bbox=(10, 20, 30, 40), context_pt=0)
    assert a.digest() == b.digest()
    assert a.digest() != c.digest()
    assert a.region_key == b.region_key and a.region_key != c.region_key


def test_a_crop_equal_to_the_page_is_not_localized(tmp_path):
    """A 'crop' equal to the whole page must be detectable as NOT localized."""
    path = tmp_path / "tiny.pdf"
    make_pdf(path, [{"width": 40, "height": 40, "text": "9500", "x": 5, "y": 20}])
    doc = open_document(path)
    try:
        frame = open_page_frame(doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(20.0, 20.0), bounds=frame.rect,
        )
        assert region.area_pt2 == pytest.approx(
            (frame.rect[2] - frame.rect[0]) * (frame.rect[3] - frame.rect[1])
        )
        assert region.is_whole_page is True
    finally:
        doc.close()


def test_normal_crop_is_not_whole_page(page_pdf):
    doc = open_document(page_pdf)
    try:
        frame = open_page_frame(doc, 0)
        region = plan_localized_region(
            "page-1", reason="low_trust_observation",
            centre_pt=(600.0, 400.0), bounds=frame.rect,
        )
        assert region.is_whole_page is False
    finally:
        doc.close()
