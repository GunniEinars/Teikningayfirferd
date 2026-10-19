"""The structural note specialization must stay outside the common geometry layer."""

from __future__ import annotations

from bim_engine.structural_notes import (
    DISCIPLINE,
    SPECIALIZATION,
    parse_size_note,
)


def test_structural_cast_column_note():
    note = parse_size_note("Steypt súla 1000x300mm")
    assert note is not None
    assert (note.width_mm, note.height_mm) == (1000, 300)
    assert note.element_type == "column"
    assert note.discipline == DISCIPLINE == "structural"
    assert note.specialization == SPECIALIZATION


def test_structural_cast_wall_column_note():
    note = parse_size_note("Steypt veggsúla 300x230mm")
    assert note is not None
    assert note.element_type == "wall_column"


def test_historical_sýla_spelling_is_still_structural():
    note = parse_size_note("Steypt sýla 500x500mm")
    assert note is not None
    assert (note.width_mm, note.height_mm) == (500, 500)


def test_bare_component_size_is_not_promoted_to_structural_member():
    assert parse_size_note("1000x300mm") is None
    assert parse_size_note("Rás 1000x300mm") is None
    assert parse_size_note("Steypt plata 1000x300mm") is None
