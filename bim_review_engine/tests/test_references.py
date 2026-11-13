"""Tests for marker/reference classification, including negative cases."""

from __future__ import annotations

from bim_engine.constants import (
    MARKER_SECTION,
    MARKER_UNKNOWN,
    REF_BODY,
    REF_CALLOUT,
    REF_NOTE,
    REF_TITLE_BLOCK,
)
from bim_engine.drawing_identity import build_identity
from bim_engine.profiles import TEKLA_IS, norm_identifier
from bim_engine.references import extract_markers_and_references
from bim_engine.textgroups import SpanRef, group_text_runs
from tests._seed import callout_spans, span, title_block_spans

W, H = 2384.0, 1684.0
SELF = "77031-TC-902-20000-1-00-A41"


def _runs(spans):
    refs = [
        SpanRef(block_no=s["block_no"], line_no=s["line_no"], span_no=s["span_no"],
                text=s["text"], x0=s["x0"], y0=s["y0"], x1=s["x1"], y1=s["y1"],
                font=s["font"], size=s["size"], direction_x=1.0, direction_y=0.0)
        for s in spans
    ]
    return group_text_runs(refs, TEKLA_IS)


def _extract(spans):
    runs = _runs(spans)
    ident = build_identity("p" * 64, SELF + ".pdf", runs, TEKLA_IS, W, H)
    return ident, extract_markers_and_references(runs, TEKLA_IS, ident, W, H)


def _tb():
    return title_block_spans(SELF)


def test_callout_positive_detected():
    spans = _tb() + callout_spans("77031-TC-902-20100-3-00-001", "1")
    _ident, (refs, markers) = _extract(spans)
    callouts = [r for r in refs if r.reference_type == REF_CALLOUT]
    assert len(callouts) == 1
    assert callouts[0].normalized_identifier == "77031-TC-902-20100-3-00-001"
    assert callouts[0].marker_index is not None
    assert markers[callouts[0].marker_index].marker_label == "1"


def test_no_callout_when_marker_not_larger():
    # Marker same size as target => not a callout glyph; classified body (no notes region).
    spans = _tb() + callout_spans("77031-TC-902-20100-3-00-001", "1", size_marker=9.4)
    _ident, (refs, markers) = _extract(spans)
    assert not any(r.reference_type == REF_CALLOUT for r in refs)
    assert any(r.reference_type == REF_BODY for r in refs)
    assert all(m.method != "callout_marker_above" for m in markers)


def test_embedded_number_in_prose_is_note():
    spans = _tb() + [
        span("Sjá teikningu 77031-TC-902-20100-3-S1-010.", 100, 300, 400, 312, 9.4, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    notes = [r for r in refs if r.reference_type == REF_NOTE]
    assert len(notes) == 1
    assert notes[0].normalized_identifier == "77031-TC-902-20100-3-S1-010"


def test_title_block_number_is_identity_not_callout():
    spans = _tb()
    _ident, (refs, _m) = _extract(spans)
    tb_refs = [r for r in refs if r.reference_type == REF_TITLE_BLOCK]
    assert len(tb_refs) == 1
    assert tb_refs[0].is_self_reference is True
    assert not any(r.reference_type == REF_CALLOUT for r in refs)


def test_notes_region_standalone_number_is_note():
    spans = _tb() + [
        span("Skýringar:", 1794, 98, 1870, 112, 13.2, block_no=3, line_no=0),
        span("77031-TC-902-20100-3-S1-001", 1794, 300, 1927, 312, 9.4, block_no=3, line_no=1),
    ]
    _ident, (refs, _m) = _extract(spans)
    got = [r for r in refs if r.normalized_identifier == "77031-TC-902-20100-3-S1-001"]
    assert got and got[0].reference_type == REF_NOTE


def test_section_glyph_sets_marker_kind():
    spans = _tb() + callout_spans("77031-TC-902-20100-3-00-001", "4") + [
        span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0),
    ]
    _ident, (refs, markers) = _extract(spans)
    callouts = [r for r in refs if r.reference_type == REF_CALLOUT]
    assert callouts
    assert markers[callouts[0].marker_index].marker_kind == MARKER_SECTION


def test_no_marker_kind_without_glyph():
    spans = _tb() + callout_spans("77031-TC-902-20100-3-00-001", "S2")
    _ident, (refs, markers) = _extract(spans)
    callouts = [r for r in refs if r.reference_type == REF_CALLOUT]
    assert callouts
    assert markers[callouts[0].marker_index].marker_kind == MARKER_UNKNOWN


# ---------------------------------------------------------------------------
# EV-9A: non-drawing field labels and blank target slots
# ---------------------------------------------------------------------------


def test_non_drawing_field_label_is_not_a_drawing_reference():
    token = "24-28777-01A"
    spans = _tb() + [
        span("Review ID:", 60, 300, 130, 310, 8.0, block_no=3, line_no=0, span_no=0),
        span(token, 150, 300, 150 + 7.0 * len(token), 312, 12.0, block_no=3, line_no=0, span_no=1),
    ]
    _ident, (refs, _m) = _extract(spans)
    assert not any(
        r.normalized_identifier == norm_identifier(token) for r in refs
    )


def test_drawing_label_still_admits_the_number():
    token = "24-28777-01A"
    spans = _tb() + [
        span("Teikning nr.:", 60, 300, 130, 310, 8.0, block_no=3, line_no=0, span_no=0),
        span(token, 150, 300, 150 + 7.0 * len(token), 312, 12.0, block_no=3, line_no=0, span_no=1),
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier(token) for r in refs)


def test_blank_target_slot_placeholder_is_not_a_reference():
    spans = _tb() + [
        span("RISER E-1 ON DWG --", 60, 300, 260, 312, 9.0, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    assert not any(r.normalized_identifier == norm_identifier("E-1") for r in refs)


def test_real_target_after_the_cue_is_still_a_reference():
    spans = _tb() + [
        span("RISER E-1 ON DWG E-101", 60, 300, 280, 312, 9.0, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier("E-101") for r in refs)
# ---------------------------------------------------------------------------
# EV-9A-F: word boundaries, cue scope, and a later empty cue
# ---------------------------------------------------------------------------


def test_a_real_reference_after_verkstadur_is_kept():
    token = "77031-TC-902-20100-3-S1-010"
    spans = _tb() + [
        span(f"Verkstaður: {token}", 60, 300, 380, 312, 9.0, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier(token) for r in refs)


def test_a_real_reference_after_starfsleyfi_is_kept():
    token = "77031-TC-902-20100-3-S1-010"
    spans = _tb() + [
        span(f"Starfsleyfi: {token}", 60, 300, 380, 312, 9.0, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier(token) for r in refs)


def test_a_real_reference_after_see_contract_drawing_is_kept():
    token = "77031-TC-902-20100-3-S1-010"
    spans = _tb() + [
        span(f"SEE CONTRACT DRAWING {token}", 60, 300, 380, 312, 9.0, block_no=3, line_no=0)
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier(token) for r in refs)


def test_a_wrapped_reference_keeps_the_token_that_has_its_own_cue():
    # The first line ends with a cue whose target is on the next line. The
    # earlier A-101 has its own cue before it and must stay a reference.
    spans = _tb() + [
        span(
            "sjá teikningu A-101 og teikningu",
            60,
            300,
            300,
            312,
            9.0,
            block_no=3,
            line_no=0,
        ),
        span(
            "A-102",
            60,
            316,
            110,
            328,
            9.0,
            block_no=3,
            line_no=1,
        ),
    ]
    _ident, (refs, _m) = _extract(spans)
    assert any(r.normalized_identifier == norm_identifier("A-101") for r in refs)


def test_an_empty_tail_does_not_invent_the_leading_tag():
    # ``E-1`` has no cue of its own; the later DWG cue has no printed target.
    # It must not become a reference. The real E-101 on the next line, with its
    # own cue, is still a reference.
    spans = _tb() + [
        span("E-1 ON DWG", 60, 300, 160, 312, 9.0, block_no=3, line_no=0),
        span("sjá E-101", 60, 316, 160, 328, 9.0, block_no=3, line_no=1),
    ]
    _ident, (refs, _m) = _extract(spans)
    assert not any(r.normalized_identifier == norm_identifier("E-1") for r in refs)
    assert any(r.normalized_identifier == norm_identifier("E-101") for r in refs)
