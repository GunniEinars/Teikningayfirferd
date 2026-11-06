"""GENERALIZATION-2 — layout-adaptive drawing identity.

Focused regression tests for the identifier grammars, ambiguous label
disambiguation and prose guard introduced by the identity generalisation.
"""

from __future__ import annotations

from bim_engine.drawing_identity import (
    FieldValue,
    _field_value_contains_prose,
    _secondary_sheet_codes,
)
from bim_engine.profiles import (
    DEFAULT,
    find_identifier_candidates,
    norm_identifier,
)


def _grammars(text: str, *, field: bool = False) -> list[tuple[str, str]]:
    return [
        (candidate.grammar, candidate.normalized)
        for candidate in find_identifier_candidates(
            DEFAULT, text, include_field_grammars=field
        )
    ]


def test_numeric_pair_is_not_admitted_without_field_context():
    # A numeric pair is a dimension/room/range shape in free text.
    assert _grammars("13-06") == []
    assert _grammars("157-85") == []
    assert _grammars("0-51") == []


def test_numeric_pair_is_admitted_in_a_drawing_number_field():
    assert ("numeric_pair", "13-06") in _grammars("TEIKNING NR. 13-06", field=True)
    assert ("numeric_pair", "157-85") in _grammars("157-85", field=True)
    assert ("numeric_pair", "0-51") in _grammars("0-51", field=True)


def test_numeric_dotted_sheet_number_is_field_only():
    assert _grammars("2.00.01") == []
    assert ("numeric_dotted", "2.00.01") in _grammars("2.00.01", field=True)
    assert ("numeric_dotted", "2.00.04") in _grammars("2.00.04", field=True)
    # A scale is not a dotted sheet number.
    assert _grammars("1:50", field=True) == []


def test_bare_numeric_drawing_number_is_field_only():
    assert _grammars("101481") == []
    assert ("numeric_single", "101481") in _grammars("101481", field=True)
    # Four-digit years and eight-digit dates are never a sheet number.
    assert _grammars("2024", field=True) == []
    assert _grammars("20240131", field=True) == []


def test_prefixed_pair_accepts_digit_in_prefix():
    assert ("prefixed_pair", "P1-11") in _grammars("P1 -11", field=True)
    assert ("prefixed_pair", "B1-032") in _grammars("B1-032", field=True)
    assert ("prefixed_pair", "R1-06") in _grammars("R1 -06", field=True)


def test_compact_stamp_accepts_drawn_space_but_not_standard_prefix():
    assert ("compact_sheet", "R6041") in _grammars("R6 041", field=True)
    assert ("compact_sheet", "B1031") in _grammars("B1 031", field=True)
    assert ("compact_sheet", "S001") in _grammars("S001", field=True)
    # Three-letter standard/company prefixes are not sheet numbers.
    assert _grammars("ISO9001", field=True) == []
    assert _grammars("ASTM36", field=True) == []


def test_uuid_still_rejected_even_in_field_context():
    assert _grammars(
        "379d769a-6372-4831-9653-5746490376cf.pdf", field=True
    ) == []


def test_filename_candidates_do_not_use_field_grammars():
    # The same numeric pair must never be inferred from a filename.
    from bim_engine.profiles import filename_candidates

    assert filename_candidates("13-06.pdf", DEFAULT) == []
    assert filename_candidates("101481.pdf", DEFAULT) == []


def _field(*lines: str, key: str = "drawing_number") -> FieldValue:
    return FieldValue(
        key=key,
        value=" ".join(lines),
        lines=list(lines),
        label_text="Teikning",
        x0=10.0,
        y0=10.0,
        x1=40.0,
        y1=40.0,
        method="titleblock_label_slot",
        confidence=0.9,
        evidence={},
    )


def test_prose_guard_rejects_identifier_embedded_in_title_or_path():
    assert _field_value_contains_prose(
        _field("SKJALAHEITI TEIKNINGAR", "LU-23022", "LAGNIR")
    )
    assert _field_value_contains_prose(
        _field("VK-01 | AFNOT OG AFRITUN TEIKNINGAR")
    )
    assert not _field_value_contains_prose(
        _field("PRJ-2026-STR-DWG-1042")
    )
    assert not _field_value_contains_prose(_field("02_2_23_01", "101481 A1"))
    assert not _field_value_contains_prose(_field("R6 041"))
    assert not _field_value_contains_prose(_field("B1 031"))


def test_secondary_sheet_code_is_captured_but_not_the_drawing_number():
    field = _field("02_2_23_01", "101481 A1")
    codes = _secondary_sheet_codes(field, "101481")
    assert [c["normalized"] for c in codes] == ["02_2_23_01"]
    assert codes[0]["authority"] == "secondary_unlabelled_not_identity"
    # The drawing number itself is never reported as a secondary code.
    assert _secondary_sheet_codes(_field("101481"), "101481") == []


def test_identifier_parts_keep_whitespace_boundary_for_convention():
    from bim_engine.rules import _convention_parts, _convention_signature

    assert _convention_parts("R6041", "R6 041") == ("R6", "041")
    assert _convention_signature(("R6", "041")) == ("a", "n")
    assert _convention_parts("P1-11") == ("P1", "11")
    assert norm_identifier("R6 041") == "R6041"
