"""Regression proof for the report text-measurement fast path.

The detailed PDF report wraps text tens of thousands of times. ``Font.text_length``
is the authoritative measurement but costs hundreds of microseconds per call, so
the layout uses a cached per-code-point glyph advance instead. These tests prove
that the fast path is numerically identical to the authoritative one (so line
breaking, page layout, markers and evidence placement cannot change) and that the
cache actually avoids repeated expensive measurement.
"""

from __future__ import annotations

import pytest

from bim_engine.report_pdf import Fonts, _Writer


# A representative corpus: Icelandic, typographic glyphs, numbers, punctuation
# and the kind of mixed evidence/caption text found in the report.
_SAMPLES = [
    "",
    "Heimild: C50.900 · blaðsíða 1 · áætluð staðsetning · skrá alpha-source.pdf",
    "Samanburður milli sjónarhorna á sömu teikningu (gerðarstig)",
    "Samanburði lokið — gildi samsvara",
    "Ítarleg greinargerð — þær ð þ æ ö ú á í ó ú ý þ ð",
    "AV To Wa fi fl ffi 1234567890 .,;:-()/#%",
    "“citation” – en dash – … bullet • arrow → ≤ ≥",
    "A" * 300,
    "word " * 80,
]


def _authoritative_width(fonts: Fonts, text: str, size: float, bold: bool) -> float:
    """The exact measurement the report used before the cached fast path."""
    font = fonts.bold if bold else fonts.reg
    measured = text if fonts._needs_unicode_text(text, bold) else fonts.sanitize(text)
    return float(font.text_length(measured, fontsize=size))


@pytest.mark.parametrize("bold", [False, True])
@pytest.mark.parametrize("size", [7.2, 8.4, 9.2, 10.0, 13.0])
def test_cached_width_is_exactly_the_authoritative_measurement(bold, size):
    fonts = Fonts()
    for text in _SAMPLES:
        assert fonts.width(text, size, bold) == _authoritative_width(
            fonts, text, size, bold
        )


def test_cached_width_matches_for_every_reachable_typo_and_icelandic_code_point():
    fonts = Fonts()
    chars = list(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,;:-()/#%"
    )
    chars += list(
        "áéíóúýþðæöüÁÉÍÓÚÝÞÐÆÖÜ"
        "\u2014\u2013\u201c\u201d\u201e\u201a\u2018\u2019\u2026"
        "\u00a0\u2022\u00b7\u2192\u2264\u2265"
    )
    for ch in chars:
        assert fonts.width(ch, 9.2) == _authoritative_width(fonts, ch, 9.2, False)


def test_cache_avoids_repeated_slow_measurement(monkeypatch):
    fonts = Fonts()

    class CountingFont:
        def __init__(self, wrapped):
            self._wrapped = wrapped
            self.advances = 0
            self.text_lengths = 0

        def glyph_advance(self, code):
            self.advances += 1
            return self._wrapped.glyph_advance(code)

        def text_length(self, text, fontsize=1):
            self.text_lengths += 1
            return self._wrapped.text_length(text, fontsize=fontsize)

        def has_glyph(self, code):
            return self._wrapped.has_glyph(code)

    counter = CountingFont(fonts.reg)
    fonts.reg = counter
    text = "Samanburður milli sjónarhorna á sömu teikningu"

    first = fonts.width(text, 9.2)
    advances_after_first = counter.advances
    text_lengths_after_first = counter.text_lengths
    second = fonts.width(text, 9.2)

    assert first == second
    assert advances_after_first > 0
    assert text_lengths_after_first == 0
    # Re-measuring the same text must not query the font again.
    assert counter.advances == advances_after_first
    assert counter.text_lengths == text_lengths_after_first


def test_wrap_produces_stable_lines_with_the_fast_path():
    fonts = Fonts()
    writer = _Writer(fonts)
    text = (
        "Samanburður milli sjónarhorna á sömu teikningu (gerðarstig) og "
        "staðsetning 256.7, 560.0 pt — engin breyting á línubrotum."
    )
    lines = writer.wrap(text, 300.0, 9.2)
    assert lines == writer.wrap(text, 300.0, 9.2)
    assert " ".join(lines).replace(" ", "") == text.replace(" ", "")
