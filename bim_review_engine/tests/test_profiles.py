"""Tests for the data-driven extraction profiles."""

from __future__ import annotations

from bim_engine.profiles import (
    DEFAULT,
    TEKLA_IS,
    detect_profile,
    find_identifiers,
    identifier_parts,
    norm_identifier,
    validate_identifier,
)


def test_norm_identifier_is_safe():
    assert norm_identifier("77031-tc-902") == "77031-TC-902"
    assert norm_identifier(" 1-00 ") == "1-00"
    # no digits/separators are invented or dropped
    assert norm_identifier("1-00") != norm_identifier("1-50")
    assert norm_identifier(None) == ""


def test_identifier_parts():
    assert identifier_parts("77031-TC-902-20000-1-00-A41") == (
        "77031", "TC", "902", "20000", "1", "00", "A41",
    )
    assert identifier_parts("") == ()


def test_find_identifiers_full_and_truncated():
    text = "Sjá 77031-TC-902-20000-1-00-A41 og 77031-TC-902-20100-3-001."
    found = [v for _s, _e, v in find_identifiers(TEKLA_IS, text)]
    assert found == ["77031-TC-902-20000-1-00-A41", "77031-TC-902-20100-3-001"]


def test_find_identifiers_offsets_map_to_text():
    text = "abc 77031-TC-902-20000-1-00-A41 xyz"
    (s, e, v) = find_identifiers(TEKLA_IS, text)[0]
    assert text[s:e] == v == "77031-TC-902-20000-1-00-A41"


def test_no_match_on_partial_prefix():
    assert find_identifiers(TEKLA_IS, "77031-TC-902") == []
    # embedded in a longer alphanumeric token -> not a separate identifier
    assert find_identifiers(TEKLA_IS, "X77031-TC-902-20000-1-00-A41Y") == []


def test_default_profile_requires_long_digit_group():
    assert validate_identifier(DEFAULT, "AB-CD-EF-GH") is False
    assert validate_identifier(DEFAULT, "12-34567-AB-CD") is True
    assert validate_identifier(TEKLA_IS, "77031-TC-902-20000-1-00-A41") is True


def test_detect_profile_from_labels():
    labels = ["Nr. teikningar:", "Tegund teikningar:", "Verknúmer:"]
    assert detect_profile(labels) == "tekla_is"
    assert detect_profile(["Drawing No", "Scale"]) == "default"
    assert detect_profile([]) == "default"


def test_detect_profile_from_unspaced_ocr_titleblock_row():
    # Low-resolution OCR can remove every separator in the Verkis number row.
    assert detect_profile(["VERKFANG17184TEIKNING"]) == "verkis_is"
    assert detect_profile(["VERKFANG 03076 TEIKNING"]) == "verkis_is"
    # Prose that happens to mention a label word must not select a producer.
    assert detect_profile(["Sjá teikningu C50.101"]) == "default"
