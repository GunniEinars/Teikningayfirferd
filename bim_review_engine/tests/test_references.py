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
from bim_engine.profiles import TEKLA_IS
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
