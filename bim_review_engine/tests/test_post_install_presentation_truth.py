"""Focused regressions for the post-install legacy-state presentation fixes.

These tests protect two user-visible truths:
* a legacy run whose pass-scoped read coverage was never recorded must not be
  presented as "0 of N pages evaluated";
* the opening-property check title must be rendered from correct Icelandic
  Unicode rather than double-decoded mojibake.
"""

from __future__ import annotations

from bim_engine.adaptive_analysis import CHECK_BY_ID, OPENING_PROPERTY_RULE_ID
from bim_engine.review_assistant import _coverage_pages_phrase


def test_legacy_unrecorded_coverage_is_not_reported_as_zero_of_n() -> None:
    phrase = _coverage_pages_phrase("not_evaluated", 0, 116)

    assert "0 af 116" not in phrase
    assert "116 síður skráðar" in phrase
    assert "ekki metin" in phrase


def test_recorded_coverage_phrase_is_unchanged() -> None:
    assert _coverage_pages_phrase("fully_analyzed", 116, 116) == (
        "116 af 116 síðum metnar"
    )
    assert _coverage_pages_phrase("not_evaluated", 0, 0) == "0 af 0 síðum metnar"


def test_opening_property_title_is_correct_icelandic() -> None:
    title = CHECK_BY_ID[OPENING_PROPERTY_RULE_ID]["title_is"]

    assert title == (
        "Hurða- eða gluggategund ber ekki sama eiginleika í tveimur sýnum"
    )
    assert "\u00c3" not in title
    assert "\ufffd" not in title
