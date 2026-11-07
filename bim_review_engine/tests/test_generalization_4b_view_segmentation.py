"""GENERALIZATION-4B: general view segmentation and view-local membership.

These are deterministic synthetic production-path proofs, not accuracy claims
on the real corpus.  They exercise ``detect_drawing_views`` exactly as the
indexer calls it.  The real-drawing qualification is recorded separately in
``snapshots/generalization_4b/``.
"""

from __future__ import annotations

import fitz

from bim_engine.drawing_views import detect_drawing_views
from bim_engine.extraction import try_page_frame
from tests._pdf_fixture import run_pdf_run
from tests._pdf_save import save_deterministic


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


def _block(x0, y0, x1, y1):
    """A connected, open zigzag of native strokes (no closed frame).

    A closed rectangle would be picked up by the stronger existing
    ``closed_frame`` path.  These tests deliberately exercise the native
    geometry-cluster fallback used for open section/elevation views.
    """

    segments = []
    count = 28
    for i in range(count):
        xa = x0 + (x1 - x0) * i / count
        xb = x0 + (x1 - x0) * (i + 1) / count
        ya = y0 if i % 2 == 0 else y1
        yb = y1 if i % 2 == 0 else y0
        segments.append(_seg(xa, ya, xb, yb))
    return segments


def _titled_view(heading, scale, x, y, width=220.0, height=240.0):
    """Heading + scale token above a connected drawing block."""

    spans = [
        _span(heading, x, y, x + 90.0, y + 12.0, size=10.0),
        _span(scale, x, y + 14.0, x + 30.0, y + 30.0, size=8.0),
    ]
    geometry = _block(x, y + 50.0, x + width, y + 50.0 + height)
    return spans, geometry


def _detect(spans, geometry, *, width=900.0, height=700.0, rotation=0):
    return detect_drawing_views(
        page_uid="page-g4b-test",
        spans=spans,
        geometry=geometry,
        page_width=width,
        page_height=height,
        rotation=rotation,
    )


def _view_at(detection, x, y):
    return detection.assignment_for((x - 1.0, y - 1.0, x + 1.0, y + 1.0))


def test_two_same_scale_sections_are_separated_and_membership_is_local():
    left_spans, left_geometry = _titled_view("SNIÐ I", "1:20", 80.0, 80.0)
    right_spans, right_geometry = _titled_view("SNIÐ J", "1:20", 520.0, 80.0)
    detection = _detect(left_spans + right_spans, left_geometry + right_geometry)

    assert len(detection.views) == 2
    assert {view.region_basis for view in detection.views} == {"geometry_cluster"}
    assert {view.applicable_scales for view in detection.views} == {(20,)}
    assert all(view.scope == "view" for view in detection.views)
    left, right = sorted(detection.views, key=lambda view: view.region[0])

    left_assignment = _view_at(detection, 180.0, 220.0)
    right_assignment = _view_at(detection, 620.0, 220.0)
    assert left_assignment.view_key == left.view_key
    assert right_assignment.view_key == right.view_key
    assert left_assignment.assignment in (
        "geometry_cluster_containment",
        "geometry_cluster_proximity",
    )
    assert left_assignment.applicable_scales == (20,)


def test_dimension_between_two_sections_is_not_awarded_to_the_nearest_view():
    left_spans, left_geometry = _titled_view("SNIÐ I", "1:20", 80.0, 80.0)
    right_spans, right_geometry = _titled_view("SNIÐ J", "1:20", 620.0, 80.0)
    detection = _detect(left_spans + right_spans, left_geometry + right_geometry)
    assert len(detection.views) == 2

    # A label in the printed gutter between the two views.
    assignment = _view_at(detection, 465.0, 260.0)
    assert assignment.view_key is None
    assert assignment.status in ("ambiguous", "unknown")
    assert assignment.applicable_scales == ()
    assert assignment.assignment in (
        "ambiguous_view_boundary",
        "unknown",
    )


def test_one_large_disconnected_drawing_is_not_split_without_headings():
    spans = [
        _span("GRUNNMYND", 80.0, 60.0, 200.0, 74.0, size=10.0),
        _span("1:50", 80.0, 76.0, 110.0, 92.0, size=8.0),
    ]
    geometry = _block(80.0, 140.0, 320.0, 360.0) + _block(
        420.0, 140.0, 700.0, 360.0
    )
    detection = _detect(spans, geometry)
    assert len(detection.views) == 1
    assert detection.views[0].scope == "page"
    assert detection.views[0].region_basis == "page_scope_single_declaration"


def test_two_scale_tokens_without_headings_stay_page_scoped():
    spans = [
        _span("1:50", 80.0, 80.0, 110.0, 96.0, size=8.0),
        _span("1:50", 520.0, 380.0, 550.0, 396.0, size=8.0),
    ]
    geometry = _block(80.0, 140.0, 320.0, 360.0) + _block(
        520.0, 430.0, 760.0, 620.0
    )
    detection = _detect(spans, geometry)
    assert len(detection.views) == 1
    assert detection.views[0].scope == "page"


def test_unmatched_heading_falls_back_instead_of_inventing_a_view():
    left_spans, left_geometry = _titled_view("SNIÐ I", "1:20", 80.0, 80.0)
    # A printed heading with no native drawing geometry beneath it.
    orphan_spans = [
        _span("SNIÐ J", 620.0, 80.0, 710.0, 94.0, size=10.0),
        _span("1:20", 620.0, 94.0, 650.0, 110.0, size=8.0),
    ]
    detection = _detect(left_spans + orphan_spans, left_geometry)
    # The ambiguous heading is not promoted to a native-geometry view.  The
    # established declaration-anchor path may still preserve it as a plainly
    # labelled anchor; no invented view region is created.
    assert all(
        view.region_basis != "geometry_cluster" for view in detection.views
    )
    real = [view for view in detection.views if view.region_basis == "declaration_anchor"]
    assert real
    assert all(view.region == view.anchor_bbox for view in real)


def test_different_denominators_keep_the_existing_scale_qualified_path():
    left_spans, left_geometry = _titled_view("SNIÐ I", "1:50", 80.0, 80.0)
    right_spans, right_geometry = _titled_view("SNIÐ J", "1:10", 520.0, 80.0)
    detection = _detect(left_spans + right_spans, left_geometry + right_geometry)
    assert len(detection.views) == 2
    assert {view.applicable_scales for view in detection.views} == {(50,), (10,)}
    # The established multi-scale path remains authoritative; its anchors are
    # not replaced by the geometry-cluster layer.
    assert {view.region_basis for view in detection.views} == {"declaration_anchor"}


def test_rotated_page_region_is_persisted_in_the_stored_frame():
    frame = try_page_frame(700.0, 900.0, 90)
    assert frame is not None

    def stored_span(text, x0, y0, x1, y1, size=8.0):
        bx = frame.to_stored_box((x0, y0, x1, y1))
        return _span(text, *bx, size=size)

    def stored_block(x0, y0, x1, y1):
        segments = []
        for segment in _block(x0, y0, x1, y1):
            segments.append(
                _seg(
                    *frame.to_stored_point(segment["x0"], segment["y0"]),
                    *frame.to_stored_point(segment["x1"], segment["y1"]),
                )
            )
        return segments

    left_spans = [
        stored_span("SNIÐ I", 80.0, 80.0, 170.0, 94.0, size=10.0),
        stored_span("1:20", 80.0, 96.0, 110.0, 112.0, size=8.0),
    ]
    right_spans = [
        stored_span("SNIÐ J", 420.0, 80.0, 510.0, 94.0, size=10.0),
        stored_span("1:20", 420.0, 96.0, 450.0, 112.0, size=8.0),
    ]
    geometry = stored_block(80.0, 140.0, 300.0, 380.0) + stored_block(
        420.0, 140.0, 640.0, 380.0
    )
    detection = _detect(
        left_spans + right_spans,
        geometry,
        width=700.0,
        height=900.0,
        rotation=90,
    )
    assert len(detection.views) == 2

    left_display_center = frame.to_stored_point(190.0, 260.0)
    right_display_center = frame.to_stored_point(530.0, 260.0)
    left_assignment = detection.assignment_for(
        (
            left_display_center[0] - 1.0,
            left_display_center[1] - 1.0,
            left_display_center[0] + 1.0,
            left_display_center[1] + 1.0,
        )
    )
    right_assignment = detection.assignment_for(
        (
            right_display_center[0] - 1.0,
            right_display_center[1] - 1.0,
            right_display_center[0] + 1.0,
            right_display_center[1] + 1.0,
        )
    )
    assert left_assignment.view_key is not None
    assert right_assignment.view_key is not None
    assert left_assignment.view_key != right_assignment.view_key
    # Persisted regions are inside the stored CropBox frame.
    for view in detection.views:
        assert view.region is not None
        assert 0.0 <= view.region[0] <= 700.0
        assert 0.0 <= view.region[1] <= 900.0
        assert view.region[2] <= 700.0 + 0.5
        assert view.region[3] <= 900.0 + 0.5


def test_shared_scale_is_qualified_per_view_not_as_a_page_rule():
    left_spans, left_geometry = _titled_view("SNIÐ I", "1:20", 80.0, 80.0)
    right_spans, right_geometry = _titled_view("SNIÐ J", "1:20", 520.0, 80.0)
    detection = _detect(left_spans + right_spans, left_geometry + right_geometry)
    for view in detection.views:
        assert view.scale_status == "explicit"
        assert view.applicable_scales == (20,)
        evidence = dict(view.evidence)
        assert evidence.get("segmentation_status") == "supported"
        assert evidence.get("segmentation_version") == "1.0.0"
        assert evidence.get("region_basis") == "geometry_cluster"

def _two_open_sections_pdf(path):
    """Real PDF: two open sections, two printed headings, one shared scale."""

    mm_per_pt = 25.4 / 72.0 * 20.0
    length = 1000.0 / mm_per_pt
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)

    def comb(x0, x1, y0, y1, count=30):
        # An open native structure: one baseline plus perpendicular teeth. It
        # contains no closed rectangle, so the extraction keeps real axis-aligned
        # structural strokes without invoking the stronger closed-frame path.
        page.draw_line((x0, y0), (x1, y0), width=0.6)
        for i in range(count):
            x = x0 + (x1 - x0) * i / (count - 1)
            page.draw_line((x, y0), (x, y1), width=0.6)

    def heading(x, text):
        page.insert_text((x, 110.0), text, fontsize=11.0)
        page.insert_text((x, 130.0), "1:20", fontsize=9.0)

    def dimension(x0, y):
        x1 = x0 + length
        page.draw_line((x0, y), (x1, y), width=0.6)
        for boundary in (x0, x1):
            page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.6)
        page.insert_text(((x0 + x1) / 2.0 - 12.0, y - 4.0), "1000", fontsize=10.0)

    heading(70.0, "SNI\u00d0 I")
    heading(650.0, "SNI\u00d0 J")
    comb(70.0, 500.0, 220.0, 480.0)
    comb(650.0, 1080.0, 220.0, 480.0)
    dimension(150.0, 380.0)
    dimension(750.0, 380.0)

    save_deterministic(doc, path)
    doc.close()


def test_production_extract_index_path_separates_two_open_sections(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"two-sections.pdf": _two_open_sections_pdf}
    )
    try:
        views = [
            dict(row)
            for row in db.conn.execute(
                "SELECT view_key,region_basis,scope,applicable_scales_json "
                "FROM drawing_views ORDER BY view_index"
            )
        ]
        assert len(views) == 2
        assert {row["region_basis"] for row in views} == {"geometry_cluster"}
        assert {row["applicable_scales_json"] for row in views} == {"[20]"}

        annotations = [
            dict(row)
            for row in db.conn.execute(
                "SELECT printed_value,view_key,view_assignment,status,"
                "scale_authority,applicable_scales_json "
                "FROM dimension_annotations ORDER BY annotation_key"
            )
        ]
        asserted = [row for row in annotations if row["printed_value"] == 1000]
        assert asserted
        assert all(
            row["view_assignment"]
            in ("geometry_cluster_containment", "geometry_cluster_proximity")
            for row in asserted
        )
        assert all(row["scale_authority"] == "view_declaration" for row in asserted)
        assert len({row["view_key"] for row in asserted}) == 2
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_comparisons WHERE run_id=?", (run_id,)
        ).fetchone()[0] == 0
    finally:
        db.close()
