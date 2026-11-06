"""GENERALIZATION-3 adaptive title-block identity tests.

These are deterministic unit/integration tests over the production parsers. They
prove field-slot geometry, OCR label tolerance, OCR authority qualification and
cross-rotation identity consensus. Real PDF/OCR evidence is exercised by the
separate corpus qualification record.
"""

from __future__ import annotations

from bim_engine.drawing_identity import (
    IDENTITY_AUTHORITY_AMBIGUOUS,
    IDENTITY_AUTHORITY_OCR,
    build_identity,
)
from bim_engine.ocr_engine import OcrLine, OcrResult
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_policy import (
    RegionRole,
    RegionSignals,
    UncertaintyClass,
    region_need,
)
from bim_engine.ocr_fusion import fuse_native_and_ocr
from bim_engine.ocr_integration import (
    IDENTITY_CONSENSUS_ROTATIONS,
    _is_strong_content,
    _select_identity_consensus,
    _staged_rotation_plan,
)
from bim_engine.profiles import (
    find_identifier_candidates,
    get_profile,
    titleblock_label_lookup,
)
from bim_engine.textgroups import (
    SpanRef,
    group_text_runs,
    native_text_reliability,
    text_reliability,
)
from bim_engine.titleblock import label_key

PAGE = "p" * 64
PROFILE = get_profile("default")


def _span(text, x0, y0, x1, y1, *, size=10.0, block=1, line=0, dx=1.0, dy=0.0):
    return SpanRef(
        block_no=block,
        line_no=line,
        span_no=0,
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


def _obs(text, bbox, *, confidence=0.95, orientation=0, line_index=0):
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    return OcrObservation(
        observation_id=f"ocr-{text}-{bbox[0]}-{bbox[1]}",
        source_file_sha256="a" * 64,
        page_uid=PAGE,
        page_index=0,
        region_id="region-1",
        region_key="titleblock",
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


def _ocr_result(text, *, rotation=0, confidence=0.99, bbox=(100.0, 100.0, 200.0, 112.0)):
    line = OcrLine(
        raw_text=text,
        normalized_text=" ".join(text.split()),
        polygon=(
            (bbox[0], bbox[1]),
            (bbox[2], bbox[1]),
            (bbox[2], bbox[3]),
            (bbox[0], bbox[3]),
        ),
        bbox=tuple(float(v) for v in bbox),
        pixel_polygon=(),
        confidence=float(confidence),
        line_index=0,
        orientation=int(rotation),
        region_id="region-1",
    )
    return OcrResult(
        region_id="region-1",
        page_uid=PAGE,
        source_file_sha256="a" * 64,
        render_id="render-1",
        lines=(line,),
        engine="fake",
        engine_version="1.0",
        manifest_id="fake",
        model_sha256="0" * 64,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        elapsed_ms=0.1,
        image_width=200,
        image_height=200,
        rotation=int(rotation),
        model_id="fake",
    )


def _two_line_result(rows):
    lines = tuple(
        OcrLine(
            raw_text=text,
            normalized_text=" ".join(text.split()),
            polygon=(
                (100.0, 100.0 + index * 20),
                (200.0, 100.0 + index * 20),
                (200.0, 112.0 + index * 20),
                (100.0, 112.0 + index * 20),
            ),
            bbox=(100.0, 100.0 + index * 20, 200.0, 112.0 + index * 20),
            pixel_polygon=(),
            confidence=float(confidence),
            line_index=index,
            orientation=0,
            region_id="region-1",
        )
        for index, (text, confidence) in enumerate(rows)
    )
    return OcrResult(
        region_id="region-1",
        page_uid=PAGE,
        source_file_sha256="a" * 64,
        render_id="render-1",
        lines=lines,
        engine="fake",
        engine_version="1.0",
        manifest_id="fake",
        model_sha256="0" * 64,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        elapsed_ms=0.1,
        image_width=200,
        image_height=200,
        rotation=0,
        model_id="fake",
    )


# ---------------------------------------------------------------------------
# Field grammar
# ---------------------------------------------------------------------------


def test_field_composite_grammars_preserve_printed_separators():
    values = {
        "85.01-101": "numeric_composite",
        "85.01 1.02": "numeric_composite",
        "85,01-1,03": "numeric_composite",
        "85.01-1.05": "numeric_composite",
        "85.01": "numeric_dotted_pair",
        "(A+V)34-01": "alnum_field_id",
    }
    for text, grammar in values.items():
        candidates = find_identifier_candidates(
            PROFILE, text, include_field_grammars=True
        )
        assert candidates, text
        assert candidates[0].grammar == grammar, (text, candidates[0].grammar)


def test_field_grammars_stay_field_only_and_reject_dates_scales_dimensions():
    for text in ("85.01-101", "85.01 1.02", "(A+V)34-01"):
        assert find_identifier_candidates(PROFILE, text) == []
    for text in ("06.07", "06.07.2005", "2026-10-22", "1:20", "300-300", "HEB160"):
        # ``300-300`` is admitted only as the pre-existing numeric_pair field
        # grammar; it must not become a composite/dimension source.
        candidates = find_identifier_candidates(
            PROFILE, text, include_field_grammars=True
        )
        assert not any(c.grammar == "numeric_composite" for c in candidates), text
        if text in ("06.07", "06.07.2005", "2026-10-22", "1:20", "HEB160"):
            assert candidates == [], (text, candidates)


def test_prefixed_pair_still_wins_over_broader_alnum_grammar():
    candidates = find_identifier_candidates(
        PROFILE, "B1-032", include_field_grammars=True
    )
    assert candidates and candidates[0].grammar == "prefixed_pair"


# ---------------------------------------------------------------------------
# OCR-damaged labels
# ---------------------------------------------------------------------------


def test_damaged_ocr_label_is_matched_by_length_preserving_wildcard():
    lookup = titleblock_label_lookup(PROFILE)
    assert label_key("N\ufffdMER TEIKNINGAR", lookup) == "drawing_number"
    assert label_key("\ufffdTG\ufffdFA", lookup) == "issue"
    assert label_key("Drawing No.", lookup) == "drawing_number"
    assert label_key("unrelated words", lookup) is None


# ---------------------------------------------------------------------------
# Native-text reliability
# ---------------------------------------------------------------------------


def test_corrupt_native_text_is_explicitly_unreliable():
    report = text_reliability("TE(AW)34-02 \x03J \ufffd")
    assert report["reliable"] is False
    assert report["bad_chars"] >= 1
    clean = text_reliability("Drawing No. 85.01-101")
    assert clean["reliable"] is True


def test_corrupt_native_title_block_region_requires_local_ocr():
    need = region_need(
        RegionSignals(
            region_id="title-block",
            role=RegionRole.TITLE_BLOCK,
            bbox=(0.0, 0.0, 100.0, 50.0),
            native_char_count=80,
            native_span_count=5,
            native_text_reliable=False,
            native_text_quality=0.35,
            image_coverage_ratio=0.0,
            rotation=0.0,
            native_direction=(1.0, 0.0),
        )
    )
    assert need.required is True
    assert UncertaintyClass.NATIVE_TEXT_UNRELIABLE in need.uncertainties
    assert any("corrupt" in reason for reason in need.reasons)


def test_native_text_reliability_ignores_ocr_members():
    native = [_span("N\ufffdMER TEIKNINGAR", 100, 100, 200, 112, dx=1.0)]
    ocr_span = _obs("NÚMER TEIKNINGAR", (100, 100, 200, 112))
    result = fuse_native_and_ocr(
        native, [ocr_span], page_width=1000, page_height=700
    )
    report = native_text_reliability(result.runs)
    assert report["bad_chars"] >= 1
    assert report["reliable"] is False


# ---------------------------------------------------------------------------
# Field association above the label
# ---------------------------------------------------------------------------


def test_value_above_the_label_is_recovered_in_the_same_reading_frame():
    spans = [
        _span("85.01-101", 2040, 1170, 2100, 1182, size=11, block=1, line=0),
        _span("Drawing No.", 2040, 1200, 2160, 1212, size=8, block=1, line=1),
        _span("Revision", 2040, 1240, 2130, 1252, size=8, block=1, line=2),
        _span("C", 2040, 1254, 2060, 1266, size=11, block=1, line=3),
    ]
    identity = build_identity(
        PAGE,
        "scan.pdf",
        group_text_runs(spans, PROFILE),
        PROFILE,
        2384,
        1684,
    )
    assert identity.full_identifier == "85.01-101"
    assert identity.identifier_authority == "native_printed"


def test_upside_down_title_block_uses_the_page_frame_row():
    # Reading orientation 180 reverses the text-frame row axis; the value is an
    # ordinary next page row and must still be associated.
    spans = [
        _span("Drawing No.", 2040, 1200, 2160, 1212, size=8, block=1, line=0, dx=-1.0, dy=0.0),
        _span("(A+V)34-01", 2050, 1214, 2100, 1226, size=11, block=1, line=1, dx=-1.0, dy=0.0),
    ]
    identity = build_identity(
        PAGE,
        "scan.pdf",
        group_text_runs(spans, PROFILE),
        PROFILE,
        2384,
        1684,
    )
    assert identity.full_identifier == "(A+V)34-01"


def test_rotated_vertical_value_is_recovered_above_the_label():
    # Reading downward (orientation 270): the next row is to the left.
    spans = [
        _span("85.01-101", 1980, 1200, 2030, 1240, size=11, block=1, line=0, dx=0.0, dy=1.0),
        _span("Drawing No.", 2040, 1200, 2088, 1260, size=8, block=1, line=1, dx=0.0, dy=1.0),
    ]
    identity = build_identity(
        PAGE,
        "scan.pdf",
        group_text_runs(spans, PROFILE),
        PROFILE,
        2384,
        1684,
    )
    assert identity.full_identifier == "85.01-101"


# ---------------------------------------------------------------------------
# OCR authority
# ---------------------------------------------------------------------------


def _native_titleblock(label="Drawing No.", value="A-101", *, label_y=1200, value_y=1214):
    return [
        _span(label, 2040, label_y, 2160, label_y + 12, size=8, block=1, line=0),
        _span(value, 2040, value_y, 2100, value_y + 12, size=11, block=1, line=1),
        _span("Revision", 2040, 1240, 2130, 1252, size=8, block=1, line=2),
        _span("C", 2040, 1254, 2060, 1266, size=11, block=1, line=3),
    ]


def test_labelled_high_confidence_ocr_identity_is_ocr_supported():
    native = [s for s in _native_titleblock() if s.text != "A-101"]
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212)),
        _obs("S-201", (2040, 1214, 2100, 1226), confidence=0.93, line_index=1),
    ]
    result = fuse_native_and_ocr(
        native, ocr, page_width=2384, page_height=1684
    )
    identity = build_identity(
        PAGE, "scan.pdf", result.runs, PROFILE, 2384, 1684
    )
    assert identity.full_identifier == "S-201"
    assert identity.identifier_authority == IDENTITY_AUTHORITY_OCR
    assert identity.confidence < 0.85
    assert identity.evidence["ocr_identity_qualification"]["status"] == "qualified"


def test_low_confidence_ocr_identity_fails_closed_as_ambiguous():
    native = [s for s in _native_titleblock() if s.text != "A-101"]
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212)),
        _obs("S-201", (2040, 1214, 2100, 1226), confidence=0.55, line_index=1),
    ]
    result = fuse_native_and_ocr(
        native, ocr, page_width=2384, page_height=1684
    )
    identity = build_identity(
        PAGE, "scan.pdf", result.runs, PROFILE, 2384, 1684
    )
    assert identity.full_identifier is None
    assert identity.identifier_source == "none"
    assert identity.identifier_authority == IDENTITY_AUTHORITY_AMBIGUOUS
    assert identity.evidence["titleblock_identifier"] == "S-201"


def test_corrupt_native_label_is_demoted_in_favour_of_clean_ocr_label():
    native = _native_titleblock(
        label="Drawing N\ufffd.", value="TE(AW)34-02"
    )
    ocr = [
        _obs("Drawing No.", (2040, 1200, 2160, 1212)),
        _obs("(A+V)34-01", (2040, 1214, 2100, 1226), confidence=0.97, line_index=1),
    ]
    result = fuse_native_and_ocr(
        native, ocr, page_width=2384, page_height=1684
    )
    identity = build_identity(
        PAGE, "scan.pdf", result.runs, PROFILE, 2384, 1684
    )
    assert identity.full_identifier == "(A+V)34-01"
    assert identity.identifier_authority == IDENTITY_AUTHORITY_OCR
    assert identity.evidence["native_text_reliability"]["reliable"] is False
    assert not any(
        h.get("value") == "TE(AW)34-02" and h.get("admitted")
        for h in identity.identifier_hypotheses
    )


# ---------------------------------------------------------------------------
# Cross-rotation identity consensus
# ---------------------------------------------------------------------------


def test_consensus_prefers_the_rotation_that_reads_the_printed_digits():
    results = [
        (0, 0.0, _ocr_result("85.01-101", rotation=0, confidence=1.0)),
        (90, 0.0, _ocr_result("85.01-1.01", rotation=90, confidence=0.97)),
        (180, 0.0, _ocr_result("85.01-101", rotation=180, confidence=1.0)),
        (270, 0.0, _ocr_result("85.01-1.01", rotation=270, confidence=0.96)),
    ]
    selected = _select_identity_consensus(results, profile=PROFILE, lookup=None)
    assert selected is not None
    rotation, _deskew, _result, evidence = selected
    assert evidence["consensus_key"] == "85.01-101"
    assert rotation == 0
    assert set(evidence["rotations"]) == {0, 180}


def test_consensus_normalises_lost_whitespace_and_decimal_comma():
    results = [
        (0, 0.0, _ocr_result("85.01-1.0 5", rotation=0, confidence=0.98)),
        (90, 0.0, _ocr_result("85,01-1,05", rotation=90, confidence=0.98)),
        (180, 0.0, _ocr_result("85.01-1.05", rotation=180, confidence=0.99)),
        (270, 0.0, _ocr_result("85.01-106", rotation=270, confidence=0.97)),
    ]
    selected = _select_identity_consensus(results, profile=PROFILE, lookup=None)
    assert selected is not None
    _rotation, _deskew, result, evidence = selected
    assert evidence["consensus_key"] == "85.01-1.05"
    assert evidence["support"] == 3
    assert result.lines[0].raw_text in {"85.01-1.0 5", "85,01-1,05", "85.01-1.05"}


def test_identity_consensus_rotation_set_is_explicit():
    assert IDENTITY_CONSENSUS_ROTATIONS == (0, 90, 180, 270)


# ---------------------------------------------------------------------------
# Cost-aware quarter-turn plan (GENERALIZATION-3F)
# ---------------------------------------------------------------------------


def test_staged_rotation_plan_starts_with_page_orientation_pair():
    assert _staged_rotation_plan((0, 90, 180, 270), 90) == (
        (90, 270, 0, 180),
        2,
    )
    assert _staged_rotation_plan((0, 90, 180, 270), 0) == (
        (0, 180, 90, 270),
        2,
    )
    assert _staged_rotation_plan((0, 90, 180, 270), 270) == (
        (270, 90, 0, 180),
        2,
    )


def test_staged_rotation_plan_keeps_native_bounded_sets_unchanged():
    assert _staged_rotation_plan((0,), 90) == ((0,), 1)
    assert _staged_rotation_plan((90, 270), 0) == ((90, 270), 2)


def test_strong_content_accepts_a_confident_text_rich_read():
    result = _two_line_result(
        [("Teikn.nr.", 0.99), ("85.01-1.02", 0.98)]
    )
    assert _is_strong_content(result) is True


def test_strong_content_rejects_a_weak_or_single_line_read():
    assert _is_strong_content(_ocr_result("85.01-1.02", confidence=0.99)) is False
    weak = _two_line_result([("Teikn.nr.", 0.55), ("85.01-1.02", 0.51)])
    assert _is_strong_content(weak) is False
