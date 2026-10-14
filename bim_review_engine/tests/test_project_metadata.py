"""Tests for the local, evidence-backed project-metadata extractor.

These use synthetic PDFs generated in a temp folder; no real collection is
required and no model/network call is made.
"""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from bim_engine.project_metadata import (
    ProjectMetadataError,
    build_project_draft,
    discover_pdfs,
    sample_pdfs,
)
from _pdfgen import make_pdf


def _make_sheet(
    path: Path, *, project: str, number: str, discipline: str, drawing_number: str
) -> None:
    """A minimal title block the extractor can read (labels above their values)."""
    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    y = 60.0
    for label, value in (
        ("Verkefni:", project),
        ("Verknúmer:", number),
        ("Fagsvið/AD:", discipline),
        ("Nr. teikningar:", drawing_number),
    ):
        page.insert_text((40, y), label, fontsize=12)
        page.insert_text((40, y + 26), value, fontsize=12)
        y += 90.0
    doc.save(str(path))
    doc.close()


def test_draft_extracts_source_grounded_fields(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A41.pdf",
        project="DEMO21",
        number="77031",
        discipline="Burðarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A42.pdf",
        project="DEMO21",
        number="77031",
        discipline="Burðarvirki",
        drawing_number="77031-TC-902-20000-1-10-A42",
    )
    draft = build_project_draft(src, limit=8)
    fields = draft.field_map()
    assert fields["project"] == "DEMO21"
    assert fields["project_number"] == "77031"
    assert fields["discipline"] == "Burðarvirki"
    assert draft.pdf_count == 2
    for f in draft.fields:
        if f.value:
            assert f.sources, f"field {f.key} has no source"
            assert f.sources[0].rel_path.endswith(".pdf")


def test_draft_reports_conflicts(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A41.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burðarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A42.pdf",
        project="PROJECT_B",
        number="77031",
        discipline="Burðarvirki",
        drawing_number="77031-TC-902-20000-1-10-A42",
    )
    draft = build_project_draft(src, limit=8)
    project_field = next(f for f in draft.fields if f.key == "project")
    assert project_field.value in {"PROJECT_A", "PROJECT_B"}
    assert project_field.conflicts
    assert project_field.complete is False


def test_empty_folder_raises(tmp_path):
    src = tmp_path / "empty"
    src.mkdir()
    with pytest.raises(ProjectMetadataError):
        build_project_draft(src)


def test_sampling_is_even(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for i in range(10):
        make_pdf(src / f"sheet-{i}.pdf", [{"text": f"SHEET {i}"}])
    found = discover_pdfs(src)
    assert len(found) == 10
    picked = sample_pdfs(found, 4)
    assert len(picked) == 4
    assert picked[0] == found[0]
    assert picked[-1] == found[-1]
