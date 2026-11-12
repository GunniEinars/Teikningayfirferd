"""CONSTRUCTION REVIEW-27: advisory raster dimension-apparatus evidence."""

from __future__ import annotations

import numpy as np
import pytest

from bim_engine.dimension_annotations import DimensionAnnotation
from bim_engine.raster_dimensions import (
    RASTER_APPARATUS_VERSION,
    STATUS_AMBIGUOUS,
    STATUS_CORROBORATED,
    STATUS_WITHHELD,
    attach_raster_apparatus,
    detect_page_raster_apparatus,
    segment_proposals,
)


def band(
    *,
    line_y: int = 200,
    ticks=(150, 650),
    text_box=None,
    extra_segments=(),
    width: int = 900,
    height: int = 340,
) -> np.ndarray:
    image = np.full((height, width), 255, dtype=np.uint8)
    image[line_y, ticks[0] : ticks[1]] = 0
    for x in ticks:
        image[line_y - 14 : line_y + 15, x] = 0
    for x0, x1, y in extra_segments:
        image[y, x0:x1] = 0
    if text_box is not None:
        x0, y0, x1, y1 = text_box
        image[y0:y1, x0:x1] = 0
    return image


DPI = 200.0
SCALE = 48
# Ticks at pixels 150 and 650 -> 180 PDF pt at 200 dpi.
# 180 pt at 1:48 -> 180 * 25.4/72*48 = 3048 mm.
SPAN_MM = (650 - 150) * 72.0 / 200.0 * (25.4 / 72.0 * SCALE)


def annotation(
    *,
    text: str = '22\'-0"',
    printed_value: float | None = None,
    bbox=(300.0, 235.0, 420.0, 260.0),
    scales=(SCALE,),
    status: str = "observed",
    origin: str = "ocr",
    dimension_line=None,
    boundaries=None,
) -> DimensionAnnotation:
    value = SPAN_MM if printed_value is None else printed_value
    return DimensionAnnotation(
        annotation_key=f"k-{text}-{value}",
        page_uid="page-1",
        stage="A",
        status=status,
        printed_text=text,
        printed_value=value,
        orientation="H",
        text_bbox=tuple(float(v) for v in bbox),
        dimension_line=dimension_line,
        boundaries=boundaries,
        span_pt=None,
        implied_mm_per_pt=None,
        declared_scale_denominator=None,
        scale_error=None,
        scale_agreement=False,
        termination={},
        alternatives=(),
        association=None,
        note_binding=None,
        linkage=None,
        property_name=None,
        element_type=None,
        identity_scope=None,
        comparison_eligible=False,
        reason="observed",
        evidence={"evidence_origin": origin},
        view_key="v1",
        view_assignment="local_declaration",
        view_scale_status="explicit",
        applicable_scales=scales,
        scale_authority="view_declaration",
        printed_unit="mm",
        unit_status="explicit_imperial_value_notation",
    )


def candidate(
    *,
    status: str = "apparatus",
    span_pt: float = 180.0,
    competing: int = 0,
    text: str = '22\'-0"',
    bbox=(300.0, 235.0, 420.0, 260.0),
    seed_bbox=None,
) -> dict:
    return {
        "seed_text": text,
        "seed_bbox": list(seed_bbox or bbox),
        "orientation": "H",
        "method": "segment_ticks_v1",
        "version": RASTER_APPARATUS_VERSION,
        "status": status,
        "competing": competing,
        "span_pt": span_pt,
        "line": [200.0, 280.0, 380.0, 280.0],
        "boundaries": [200.0, 380.0],
        "gap_pt": 5.0,
        "tick_count": 3,
        "clip": [0.0, 120.0, 900.0, 340.0],
        "dpi": 200.0,
        "render_sha256": "abc",
    }


class TestSegmentProposals:
    def test_recovers_tick_bounded_segment(self):
        proposals, summary = segment_proposals(band(), DPI)
        assert summary["segments"] >= 1
        span = (650 - 150) * 72.0 / 200.0
        matches = [p for p in proposals if abs((p["boundaries"][1] - p["boundaries"][0]) - span) < 2.0]
        assert matches, proposals

    def test_bridges_text_printed_on_the_line(self):
        # Text box sits on the line between the ticks and hides the stroke.
        image = band(text_box=(350, 190, 450, 210))
        proposals, _ = segment_proposals(image, DPI, mask_bbox_pt=(350 * 0.36, 190 * 0.36, 450 * 0.36, 210 * 0.36))
        span = (650 - 150) * 72.0 / 200.0
        assert any(
            abs((p["boundaries"][1] - p["boundaries"][0]) - span) < 4.0 for p in proposals
        ), proposals

    def test_missing_termination_is_not_promoted(self):
        image = band()
        image[186:215, 650] = 255  # remove the right tick
        proposals, _ = segment_proposals(image, DPI)
        span = (650 - 150) * 72.0 / 200.0
        assert not any(
            abs((p["boundaries"][1] - p["boundaries"][0]) - span) < 2.0 for p in proposals
        )


class TestAttach:
    def test_corroborated_candidate_is_advisory_only(self):
        ann = annotation()
        out, summary = attach_raster_apparatus([ann], [candidate()])
        assert summary["corroborated"] == 1
        block = out[0].evidence["raster_apparatus"]
        assert block["status"] == STATUS_CORROBORATED
        assert block["admission"] == "advisory_candidate"
        assert block["comparison_eligible"] is False
        assert block["creates_comparison"] is False
        assert out[0].status == "observed"
        assert out[0].dimension_line is None
        assert out[0].boundaries is None
        assert out[0].comparison_eligible is False

    def test_changed_printed_value_does_not_redirect_geometry(self):
        # Same candidate/geometry, different printed value: no corroboration and
        # the recorded apparatus line is unchanged.
        ann = annotation(printed_value=6000.0)
        out, summary = attach_raster_apparatus([ann], [candidate()])
        block = out[0].evidence["raster_apparatus"]
        assert block["status"] == STATUS_WITHHELD
        assert block["reason"] == "span_does_not_match_declared_scale"
        assert block["line"] == [200.0, 280.0, 380.0, 280.0]
        assert summary["corroborated"] == 0

    def test_no_scale_withholds_but_records_geometry(self):
        ann = annotation(scales=())
        out, _ = attach_raster_apparatus([ann], [candidate()])
        block = out[0].evidence["raster_apparatus"]
        assert block["status"] == STATUS_WITHHELD
        assert block["reason"] == "no_scale_authority"
        assert block["line"] == [200.0, 280.0, 380.0, 280.0]

    def test_competing_segments_are_ambiguous(self):
        ann = annotation()
        out, summary = attach_raster_apparatus(
            [ann], [candidate(status="ambiguous", competing=2)]
        )
        block = out[0].evidence["raster_apparatus"]
        assert block["status"] == STATUS_AMBIGUOUS
        assert out[0].status == "observed"
        assert summary["ambiguous"] == 1

    def test_native_annotation_is_untouched(self):
        ann = annotation(origin="native")
        out, summary = attach_raster_apparatus([ann], [candidate()])
        assert summary["matched"] == 0
        assert out[0] is ann

    def test_native_geometry_annotation_is_untouched(self):
        ann = annotation(dimension_line=280.0, boundaries=(200.0, 380.0))
        out, summary = attach_raster_apparatus([ann], [candidate()])
        assert summary["matched"] == 0
        assert out[0] is ann

    def test_multiple_matching_scales_is_withheld(self):
        # 180 pt at 1:48 = 3048.0 mm and at 1:49 = 3111.5 mm. A printed
        # 3079.75 mm is within 2% of both, so the scale authority is ambiguous
        # even though the geometry is clear.
        ann = annotation(scales=(48, 49), printed_value=3079.75)
        out, _ = attach_raster_apparatus([ann], [candidate(span_pt=180.0)])
        block = out[0].evidence["raster_apparatus"]
        assert block["status"] == STATUS_WITHHELD
        assert block["reason"] == "ambiguous_scale"


class TestDetectBoundaries:
    class FakePage:
        rotation = 90
        rect = None

    class FakeDoc:
        def __getitem__(self, index):
            return TestDetectBoundaries.FakePage()

    def test_disabled_is_noop(self):
        candidates, summary = detect_page_raster_apparatus(
            doc=None,
            page_index=0,
            page_uid="p",
            observations=[],
            config=type("C", (), {"raster_apparatus_enabled": False})(),
        )
        assert candidates == []
        assert summary["reason"] == "disabled"

    def test_rotated_page_is_refused(self):
        candidates, summary = detect_page_raster_apparatus(
            doc=self.FakeDoc(),
            page_index=0,
            page_uid="p",
            observations=[],
            config=type(
                "C",
                (),
                {
                    "raster_apparatus_enabled": True,
                    "raster_apparatus_max_candidates": 4,
                    "ocr_engineering_min_confidence": 0.8,
                    "raster_apparatus_dpi": 200,
                    "raster_apparatus_max_roi_pixels": 1_000_000,
                },
            )(),
        )
        assert candidates == []
        assert summary["reason"] == "rotated_page_refused"
