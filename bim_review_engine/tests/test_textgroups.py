"""Tests for deterministic spatial text grouping and split-span reconstruction."""

from __future__ import annotations

from bim_engine.profiles import TEKLA_IS, find_identifiers
from bim_engine.textgroups import SpanRef, group_text_runs


def _s(text, x0, y0, x1, y1, *, block=0, line=0, span=0, size=9.4):
    return SpanRef(block_no=block, line_no=line, span_no=span, text=text,
                   x0=x0, y0=y0, x1=x1, y1=y1, font="Arial", size=size,
                   direction_x=1.0, direction_y=0.0)


def test_split_identifier_is_reconstructed():
    # A drawing number split across three spans on one line.
    spans = [
        _s("77031-TC-902-", 100, 500, 160, 512, span=0),
        _s("20000-1-", 160, 500, 200, 512, span=1),
        _s("00-A41", 200, 500, 230, 512, span=2),
    ]
    runs = group_text_runs(spans, TEKLA_IS)
    assert len(runs) == 1
    assert runs[0].text == "77031-TC-902-20000-1-00-A41"
    found = find_identifiers(TEKLA_IS, runs[0].text)
    assert found == [(0, 27, "77031-TC-902-20000-1-00-A41")]
    # evidence: all three member spans retained
    members = runs[0].spans_for_range(0, 27)
    assert [m.text for m in members] == ["77031-TC-902-", "20000-1-", "00-A41"]


def test_split_across_blocks_on_same_baseline():
    spans = [
        _s("77031-TC-902-20000-1-00-", 100, 500, 200, 512, block=0, line=0, span=0),
        _s("A41", 200, 500, 222, 512, block=5, line=0, span=0),
    ]
    runs = group_text_runs(spans, TEKLA_IS)
    assert any(r.text == "77031-TC-902-20000-1-00-A41" for r in runs)


def test_unrelated_nearby_text_is_not_merged():
    # A real word gap (5pt) exceeds the merge threshold, so two words stay apart.
    spans = [
        _s("Grunnmynd", 100, 100, 160, 112, span=0),
        _s("TC00", 165, 100, 190, 112, span=1),
    ]
    runs = group_text_runs(spans, TEKLA_IS)
    assert len(runs) == 2


def test_different_font_size_not_merged():
    spans = [
        _s("77031-TC-902-", 100, 500, 160, 512, span=0, size=9.4),
        _s("20000-1-00-A41", 160, 500, 230, 522, span=1, size=13.2),
    ]
    runs = group_text_runs(spans, TEKLA_IS)
    # different size -> separate runs, so no false full identifier
    assert len(runs) == 2
    assert not any(find_identifiers(TEKLA_IS, r.text) for r in runs)


def test_grouping_is_order_independent():
    spans = [
        _s("77031-TC-902-20000-1-00-", 100, 500, 200, 512, block=1, line=1, span=0),
        _s("A41", 200, 500, 222, 512, block=0, line=0, span=0),
    ]
    a = [r.text for r in group_text_runs(spans, TEKLA_IS)]
    b = [r.text for r in group_text_runs(list(reversed(spans)), TEKLA_IS)]
    assert a == b
