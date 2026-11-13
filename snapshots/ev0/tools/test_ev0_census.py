"""Unit test for the EV-0A census helper on a PDF generated in code.

The test proves only the counting/classification helper. It makes no claim
about real drawings.
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ev0_census import directory_census, page_census, register_like  # noqa: E402


def _write_pdf(path: Path) -> None:
    doc = fitz.open()
    register = doc.new_page()
    y = 40
    for index in range(1, 16):
        register.insert_text(
            (40, y),
            f"C50.{index:03d}    Wall section type {index}    Rev A",
            fontsize=9,
        )
        y += 14
    notes = doc.new_page()
    y = 40
    for value in (300, 450, 600, 750, 900, 1200, 1500, 1800, 2100, 2400, 2700, 3000):
        notes.insert_text((40, y), str(value), fontsize=9)
        y += 14
    notes.insert_text((40, y + 20), "General notes: see structural schedule.", fontsize=9)
    doc.new_page()  # raster-like: no native text
    doc.save(str(path))
    doc.close()


def test_page_census_and_register_detection(tmp_path: Path) -> None:
    pdf = tmp_path / "fixture.pdf"
    _write_pdf(pdf)

    census = page_census(pdf)
    assert census["pages"] == 3
    assert census["native_pages"] == 2
    assert census["raster_pages"] == 1
    assert census["register_like_pages"] == 1
    assert census["table_like_pages"] == 1

    totals = directory_census(tmp_path)
    assert totals["pdf_count"] == 1
    assert totals["pages"] == 3
    assert totals["register_like_pages"] == 1
    assert totals["table_like_pages"] == 1


def test_bare_numbers_are_not_a_register() -> None:
    text = "\n".join(str(value) for value in range(300, 3000, 150))
    assert register_like(text) is False


def test_prose_page_is_not_a_register() -> None:
    text = "\n".join(
        [
            "General notes for the structural drawings.",
            "All dimensions are in millimetres unless noted otherwise.",
            "Concrete cover is stated in the schedule.",
            "Steel grades follow the project specification.",
            "Do not scale from the drawing.",
            "Refer to the architect's drawings for openings.",
            "Fire rating is shown on the door schedule.",
            "Coordination with services is required.",
            "Any discrepancy must be reported to the engineer.",
            "This sheet is issued for construction.",
            "Revision history is maintained by the document controller.",
            "Contact the project engineer for clarifications.",
        ]
    )
    assert register_like(text) is False
