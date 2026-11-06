"""Stage 3 native/OCR fusion tests (no OCR runtime required).

These tests prove the canonical fusion contract, coordinate provenance,
agreement/conflict handling, duplicate suppression, ambiguity retention and
that OCR-derived runs enter the *existing* Stage 2 identity/reference parsers.
They use explicit synthetic observations; real OCR inference is covered by the
separate Stage 3 real-OCR acceptance test.
"""

from __future__ import annotations

import pytest

from bim_engine.drawing_identity import build_identity
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_fusion import (
    AGREEMENT,
    CONFLICT,
    OCR_ONLY,
    dedupe_ocr_observations,
    dedupe_references,
    fuse_native_and_ocr,
    observation_to_span,
)
from bim_engine.profiles import CollectionIdentityHints, get_profile
from bim_engine.references import Reference, extract_markers_and_references
from bim_engine.textgroups import SpanRef, group_text_runs, orientation_key

PAGE = "p" * 64


def _span(text, x0, y0, x1, y1, *, size=10.0, block=1, line=0, span_no=0, dx=1.0, dy=0.0):
    return SpanRef(
        block_no=block,
        line_no=line,
        span_no=span_no,
        text=text,
        x0=float(x0),
        y0=float(y0),
        x1=float(x1),
        y1=float(y1),
        font="Arial",
        size=size,
        direction_x=dx,
        direction_y=dy,
    )


def _obs(
    text,
    bbox,
    *,
    confidence=0.92,
    region_id="region-1",
    region_key="titleblock",
    line_index=0,
    orientation=0,
    obs_id=None,
):
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    return OcrObservation(
        observation_id=obs_id or f"ocr-{text}-{bbox[0]}-{bbox[1]}",
        source_file_sha256="a" * 64,
        page_uid=PAGE,
        page_index=0,
        region_id=region_id,
        region_key=region_key,
        role="title_block",
        raw_text=text,
        normalized_text=" ".join(text.split()),
        polygon=polygon,
        bbox=tuple(float(v) for v in bbox),
        pixel_polygon=polygon,
        confidence=float(confidence),
        engine="fake",
        engine_version="1.0",
        model_id="fake",
        model_sha256="0" * 64,
        manifest_id="fake",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="render-1",
        line_index=int(line_index),
        orientation=int(orientation),
    )


def _titleblock_native(number="A-101"):
    return [
        _span("Drawing No.", 2040, 1200, 2160, 1212, size=8, block=1, line=0),
        _span(number, 2040, 1214, 2100, 1226, size=11, block=1, line=1),
        _span("Revision", 2040, 1240, 2130, 1252, size=8, block=1, line=2),
        _span("C", 2040, 1254, 2060, 1266, size=11, block=1, line=3),
        _span("Scale", 2040, 1280, 2100, 1292, size=8, block=1, line=4),
        _span("1:50", 2040, 1294, 2075, 1306, size=11, block=1, line=5),
    ]


def test_agreement_creates_one_canonical_run_linked_to_both_sources():
    native = [_span("A-101", 2040, 1214, 2100, 1226, size=11)]
    ocr = [_obs("A-101", (2040, 1214, 2100, 1226))]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    assert len(result.runs) == 1
    run = result.runs[0]
    assert run.text == "A-101"
    assert run.evidence_origin == "fused"
    assert result.links[0].status == AGREEMENT
    assert result.links[0].native_addresses
    assert result.links[0].ocr_observation_ids == ("ocr-A-101-2040-1214",)
    assert result.runs[0].ocr_confidence == 0.92


def test_ocr_only_region_is_exposed_to_stage2_identity_parser():
    native = _titleblock_native("S-201")
    # Simulate OCR-only replacement of the value while the label is native.
    native = [s for s in native if s.text != "S-201"]
    ocr = [_obs("S-201", (2040, 1214, 2100, 1226), confidence=0.88)]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    identity = build_identity(
        PAGE,
        "S-201.pdf",
        result.runs,
        get_profile("default"),
        2384,
        1684,
        source_sha256="a" * 64,
        page_index=0,
    )
    assert identity.full_identifier == "S-201"
    assert identity.evidence["text_evidence_origin"] == "fused"
    label_hypotheses = [
        h
        for h in identity.identifier_hypotheses
        if h.get("source") == "titleblock_label"
    ]
    assert label_hypotheses
    assert any(
        h.get("evidence_origin") in ("ocr", "fused")
        and h.get("ocr_confidence") is not None
        for h in label_hypotheses
    )


def test_disagreement_retains_both_observations_and_never_replaces_native():
    native = [_span("A-101", 2040, 1214, 2100, 1226, size=11)]
    ocr = [_obs("A-1O1", (2040, 1214, 2100, 1226), confidence=0.99)]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    texts = {run.text for run in result.runs}
    assert texts == {"A-101", "A-1O1"}
    assert any(link.status == CONFLICT for link in result.links)
    assert any(link.status == "native_only" for link in result.links)
    conflict = result.conflicts[0]
    assert conflict.native_addresses
    assert conflict.ocr_observation_ids


def test_overlapping_tile_duplicates_are_suppressed_but_separate_occurrences_are_kept():
    a = _obs("A-101", (2040, 1214, 2100, 1226), confidence=0.90, region_id="tile-1")
    b = _obs("A-101", (2041, 1215, 2101, 1227), confidence=0.95, region_id="tile-2")
    c = _obs("A-101", (500, 500, 560, 512), confidence=0.90, region_id="note")
    result = fuse_native_and_ocr([], [a, b, c], page_width=2384, page_height=1684)
    assert len(result.duplicates) == 1
    assert result.duplicates[0]["kept_observation_id"] == b.observation_id
    assert sum(1 for run in result.runs if run.text == "A-101") == 2


def test_ocr_projection_preserves_pdf_coordinates_and_quarter_turn_direction():
    # Identity/title-block fusion keeps its established applied-rotation
    # projection. The engineering retention correction must not change it.
    observation = _obs("S-203", (2100, 1450, 2160, 1462), orientation=90)
    span = observation_to_span(observation, 0)
    assert (span.x0, span.y0, span.x1, span.y1) == (2100.0, 1450.0, 2160.0, 1462.0)
    assert orientation_key(span.direction_x, span.direction_y) == 90
    run = group_text_runs([span])[0]
    assert orientation_key(run.direction_x, run.direction_y) == 90
    assert run.evidence_origin == "ocr"


def test_engineering_projection_uses_stored_polygon_not_applied_turn():
    # GENERALIZATION-3R retention defect: the staged OCR plan may read upright
    # stored text after a 90/270 quarter turn. The stored polygon is horizontal,
    # so the engineering span must stay horizontal and its size must use the
    # short edge. Treating the applied turn as reading direction measured the
    # long edge (24.8 pt) and pushed a legitimate advisory value past the 20 pt
    # OCR band.
    observation = _obs("3150", (298.8, 1537.8, 323.6, 1551.1), orientation=90)
    span = observation_to_span(observation, 0, stored_direction=True)
    assert orientation_key(span.direction_x, span.direction_y) == 0
    assert span.size == pytest.approx(13.3)
    assert span.size <= 20.0


def test_engineering_projection_stored_vertical_text_stays_vertical():
    # The inverse case must also follow the stored polygon, not the applied
    # rotation: a tall stored box is vertical even when the OCR turn was 180.
    # The up/down sign follows the stored polygon order; both are vertical and
    # therefore the same engineering orientation.
    observation = _obs("1200", (340.0, 660.0, 353.0, 705.0), orientation=180)
    span = observation_to_span(observation, 0, stored_direction=True)
    assert orientation_key(span.direction_x, span.direction_y) in (90, 270)
    assert span.size == pytest.approx(13.0)


def test_ambiguous_identifier_variants_are_retained_and_matched_only_against_collection():
    hints = CollectionIdentityHints(
        known_identifiers=frozenset({"A-101"}),
        prefixes={"A": 2},
        file_count=2,
    )
    result = fuse_native_and_ocr(
        [],
        [_obs("A-1O1", (2040, 1214, 2100, 1226))],
        page_width=2384,
        page_height=1684,
        collection_hints=hints,
    )
    assert result.ambiguity_hypotheses
    hypothesis = result.ambiguity_hypotheses[0]
    assert "A-101" in hypothesis["variants"]
    assert "A-101" in hypothesis["collection_matches"]
    # The observed text is still exposed as an OCR observation, not promoted.
    assert any(run.text == "A-1O1" for run in result.runs)
    assert all(link.status == OCR_ONLY for link in result.links)


def test_ocr_only_reference_enters_existing_reference_pipeline():
    native = _titleblock_native("S-201")
    ocr = [_obs("Sjá A-101", (500, 600, 620, 612), region_id="body-1", region_key="body")]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    identity = build_identity(
        PAGE, "S-201.pdf", result.runs, get_profile("default"), 2384, 1684
    )
    references, _markers = extract_markers_and_references(
        result.runs, get_profile("default"), identity, 2384, 1684
    )
    target = [ref for ref in references if ref.normalized_identifier == "A-101"]
    assert target
    assert target[0].evidence_origin == "ocr"
    assert target[0].method == "run_regex_ocr"


def test_native_and_ocr_duplicate_references_are_suppressed():
    native_ref = Reference(
        reference_type="note_reference",
        raw_identifier="A-101",
        normalized_identifier="A101",
        x0=500,
        y0=600,
        x1=560,
        y1=612,
        context_text="Sjá A-101",
        method="run_regex",
        confidence=0.7,
        is_self_reference=False,
        marker_index=None,
        evidence_origin="native",
    )
    ocr_ref = Reference(
        reference_type="note_reference",
        raw_identifier="A-101",
        normalized_identifier="A101",
        x0=501,
        y0=601,
        x1=561,
        y1=613,
        context_text="Sjá A-101",
        method="run_regex",
        confidence=0.95,
        is_self_reference=False,
        marker_index=None,
        evidence_origin="ocr",
        ocr_confidence=0.95,
    )
    kept, duplicates = dedupe_references([ocr_ref, native_ref])
    assert len(kept) == 1
    assert kept[0].evidence_origin == "native"
    assert len(duplicates) == 1


def test_ocr_duplicate_identifier_does_not_create_a_second_identity():
    native = _titleblock_native("A-101")
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212), line_index=0),
        _obs("A-101", (2040, 1214, 2100, 1226), line_index=1),
    ]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    identity = build_identity(
        PAGE, "A-101.pdf", result.runs, get_profile("default"), 2384, 1684
    )
    assert identity.full_identifier == "A-101"
    admitted = {
        h["normalized"] for h in identity.identifier_hypotheses if h.get("admitted")
    }
    assert admitted == {"A-101"}
    assert len(result.agreements) == 2


def test_truncated_tile_fragment_is_replaced_by_complete_line():
    fragment = _obs(
        "PRJ-2026-STR-DW",
        (100.0, 200.0, 300.0, 220.0),
        region_id="tile-1",
        region_key="tile-1",
    )
    complete = _obs(
        "PRJ-2026-STR-DWG-1042",
        (100.0, 200.0, 450.0, 220.0),
        region_id="titleblock-prior",
        region_key="titleblock-prior",
    )
    result = fuse_native_and_ocr(
        [], [fragment, complete], page_width=2384, page_height=1684
    )
    assert [run.text for run in result.runs] == ["PRJ-2026-STR-DWG-1042"]
    assert len(result.duplicates) == 1
    assert result.duplicates[0]["reason"].startswith("truncated OCR fragment")
    assert result.duplicates[0]["kept_observation_id"] == complete.observation_id


def test_same_region_truncated_suffix_is_suppressed_when_boxes_overlap():
    # Two OCR passes can be attributed to the same planned region; one drops
    # the leading digit of the drawing stamp. The boxes describe the same
    # visual token, so the complete value supersedes the fragment.
    fragment = _obs(
        "1031-TC-902-20000-1-00-A41",
        (2052.0, 1564.2, 2211.5, 1576.1),
        region_id="ocrr-478C",
        region_key="ocrr-478C",
    )
    complete = _obs(
        "21031-TC-902-20000-1-00-A41",
        (2042.5, 1564.2, 2212.7, 1577.3),
        region_id="ocrr-478C",
        region_key="ocrr-478C",
    )
    kept, duplicates = dedupe_ocr_observations([fragment, complete])
    assert [observation.raw_text for observation in kept] == [
        "21031-TC-902-20000-1-00-A41"
    ]
    assert len(duplicates) == 1


def test_native_labelled_drawing_number_suppresses_ocr_truncated_copy():
    native = [
        _span("Drawing No.", 2040, 1200, 2160, 1212, block=1),
        _span("21031-TC-902-20000-1-00-B41", 2040, 1214, 2250, 1226, block=1, line=1),
    ]
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212), line_index=0),
        _obs("1031-TC-902-20000-1-00-B41", (2040, 1214, 2250, 1226), line_index=1),
    ]
    result = fuse_native_and_ocr(native, ocr, page_width=2384, page_height=1684)
    identity = build_identity(
        PAGE, "scan.pdf", result.runs, get_profile("default"), 2384, 1684
    )
    assert identity.full_identifier == "21031-TC-902-20000-1-00-B41"
    assert identity.evidence["ambiguity"] is None
    admitted = {
        hypothesis["normalized"]
        for hypothesis in identity.identifier_hypotheses
        if hypothesis.get("admitted")
    }
    assert admitted == {"21031-TC-902-20000-1-00-B41"}


def test_same_region_prefix_at_separate_positions_is_preserved():
    # A short prefix elsewhere in the same region can be a real separate value.
    short = _obs(
        "A-101",
        (100.0, 200.0, 160.0, 212.0),
        region_id="ocrr-same",
        region_key="ocrr-same",
    )
    longer = _obs(
        "A-101-A",
        (400.0, 200.0, 480.0, 212.0),
        region_id="ocrr-same",
        region_key="ocrr-same",
    )
    kept, duplicates = dedupe_ocr_observations([short, longer])
    assert {observation.raw_text for observation in kept} == {"A-101", "A-101-A"}
    assert duplicates == ()
