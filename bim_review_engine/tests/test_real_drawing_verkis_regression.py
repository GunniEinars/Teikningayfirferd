"""Regression tests for the Verkis/17184 real-drawing failure class.

These tests are synthetic: they reproduce the *characteristics* that failed on
the real set (dot-separated sheet numbers, a Verkis title block whose labels sit
below/next to their values, an unlabeled project block, a rotated page whose
text coordinates use the unrotated frame, a body reference, a concrete grade)
without copying any client drawing.

No network, no provider and no OCR inference is used here.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from bim_engine.drawing_identity import build_identity, filename_identifier
from bim_engine.extraction import extract_page, page_frame_size
from bim_engine.profiles import detect_profile, get_profile
from bim_engine.project_metadata import build_project_draft
from bim_engine.references import extract_markers_and_references
from bim_engine.rules import _parts
from bim_engine.textgroups import SpanRef, group_text_runs

FRAME_W, FRAME_H = 2384.0, 1684.0


def _draw_verkis_sheet(
    path: Path,
    *,
    drawing_number: str = "C50.030",
    project_number: str = "17184",
    issue: str = "A",
    date: str = "2024-05-10",
    project_line: str = "AÐALGATA 64, REYKJANESBÆR",
    building_line: str = "VERSLUNAR- OG SKRIFSTOFUBYGGING",
    discipline: str = "BURÐARVIRKI",
    title_line: str = "Almennar skýringar",
    rotation: int = 0,
    extra: list[tuple[float, float, str, float]] | None = None,
    frame_w: float = FRAME_W,
    frame_h: float = FRAME_H,
) -> Path:
    doc = fitz.open()
    page = doc.new_page(width=frame_w, height=frame_h)
    # Embed a Latin-1/Unicode TrueType font so Icelandic label text extracts
    # with the same code points as the real drawings (base-14 Helvetica does
    # not round-trip these letters).
    font = "helv"
    try:
        page.insert_font(fontname="arial", fontfile=r"C:\Windows\Fonts\arial.ttf")
        font = "arial"
    except Exception:
        pass

    def put(x: float, y: float, text: str, size: float) -> None:
        page.insert_text((x, y), text, fontsize=size, fontname=font)

    right = frame_w
    number_y = frame_h - 76.0
    label_y = frame_h - 202.0
    value_y = frame_h - 229.0
    # Number row: VERKFANG <project> TEIKNING <drawing> <issue>
    put(right - 330.0, number_y, "VERKFANG", 8)
    put(right - 280.0, number_y, project_number, 10)
    put(right - 235.0, number_y, "TEIKNING", 8)
    put(right - 138.0, number_y, drawing_number, 14)
    put(right - 45.0, number_y, issue, 14)
    # Revision table labels with values above them.
    put(right - 334.0, label_y, "ÚTG", 8)
    put(right - 296.0, label_y, "DAGS", 8)
    put(right - 201.0, label_y, "SKÝRINGAR", 8)
    put(right - 98.0, label_y, "HANNAÐ", 8)
    put(right - 333.0, value_y, issue, 8)
    put(right - 313.0, value_y, date, 8)
    put(right - 253.0, value_y, "VERKTEIKNING", 8)
    put(right - 98.0, value_y, "SaTJ", 8)
    # Unlabeled project/discipline/title block above the number row.
    put(right - 331.0, frame_h - 181.0, project_line, 12)
    put(right - 331.0, frame_h - 158.0, building_line, 12)
    put(right - 331.0, frame_h - 140.0, discipline, 12)
    put(right - 331.0, frame_h - 123.0, title_line, 12)
    # A body heading that also matches a title-block label word. It must not
    # balloon the title-block region.
    put(40.0, 80.0, "SKÝRINGAR", 10)
    for x, y, text, size in extra or []:
        put(x, y, text, size)
    if rotation:
        page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()
    return path


def frame_w(pe) -> float:
    return float(pe.cropbox[2] - pe.cropbox[0])


def frame_h(pe) -> float:
    return float(pe.cropbox[3] - pe.cropbox[1])


def _runs_from_page(doc) -> tuple[list, object, float, float]:
    pe = extract_page(doc, 0)
    spans = [
        SpanRef(
            block_no=s.block_no,
            line_no=s.line_no,
            span_no=s.span_no,
            text=s.text,
            x0=s.x0,
            y0=s.y0,
            x1=s.x1,
            y1=s.y1,
            font=s.font,
            size=s.size,
            direction_x=s.direction_x,
            direction_y=s.direction_y,
        )
        for s in pe.spans
    ]
    profile = get_profile(detect_profile([s.text for s in spans]))
    runs = group_text_runs(spans, profile)
    return runs, profile, frame_w(pe), frame_h(pe)


def _spaces(value: str | None) -> str | None:
    if not value:
        return value
    return (
        value.replace("\xa0", " ")
        .replace("\u00ad", "-")
        .replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\u2013", "-")
    )


def test_dotted_filename_identifier_is_shared_grammar():
    assert filename_identifier("C50.030.pdf", get_profile("auto")) == "C50.030"
    assert filename_identifier("C10.031.PDF", get_profile("auto")) == "C10.031"
    # Scales, dates and part codes are not sheet numbers.
    assert filename_identifier("1.5.pdf", get_profile("auto")) is None
    assert filename_identifier("2024.05.10.pdf", get_profile("auto")) is None
    assert filename_identifier("M16.5.pdf", get_profile("auto")) is None


def test_verkis_titleblock_fields_and_agreement(tmp_path):
    path = _draw_verkis_sheet(tmp_path / "C50.030.pdf")
    doc = fitz.open(path)
    runs, profile, fw, fh = _runs_from_page(doc)
    assert profile.name == "verkis_is"
    identity = build_identity("p" * 64, path.name, runs, profile, fw, fh)
    assert identity.agreement == "agree"
    assert identity.full_identifier == "C50.030"
    assert identity.project_number == "17184"
    assert identity.revision_issue == "A"
    assert _spaces(identity.discipline) == "BURÐARVIRKI"
    assert _spaces(identity.drawing_title) == "Almennar skýringar"
    assert identity.evidence["ambiguity"] is None
    fields = identity.titleblock.fields
    assert fields["date"].value == "2024-05-10"
    assert fields["designer"].value == "SaTJ"
    assert _spaces(fields["project"].value) == (
        "AÐALGATA 64, REYKJANESBÆR — VERSLUNAR- OG SKRIFSTOFUBYGGING"
    )
    doc.close()


def test_rotated_page_uses_unrotated_text_frame(tmp_path):
    path = _draw_verkis_sheet(
        tmp_path / "C50.101.pdf",
        rotation=90,
        project_number="03076",
        project_line="FUNAFOLD 44, REYKJAVÍK",
        building_line="SKÓGARBYGGING - LEIKSKÓLI",
        discipline="Burðarvirki",
        title_line="Undirstöður og botnplata",
        drawing_number="C50.101",
    )
    doc = fitz.open(path)
    pe = extract_page(doc, 0)
    # Display frame is swapped, stored text coordinates are not.
    assert (round(pe.width_pt), round(pe.height_pt)) == (FRAME_H, FRAME_W)
    assert (round(frame_w(pe)), round(frame_h(pe))) == (FRAME_W, FRAME_H)
    runs, profile, fw, fh = _runs_from_page(doc)
    identity = build_identity("p" * 64, path.name, runs, profile, fw, fh)
    region = identity.titleblock.region
    assert region[0] <= region[2] and region[1] <= region[3]
    assert 0 <= region[0] and region[2] <= fw + 1
    assert 0 <= region[1] and region[3] <= fh + 1
    assert identity.full_identifier == "C50.101"
    assert identity.agreement == "agree"
    assert identity.project_number == "03076"
    doc.close()


def test_embedded_reference_and_concrete_grade_do_not_compete(tmp_path):
    # Both sit below the number row but inside the labelled title-block region.
    extra = [
        (FRAME_W - 340.0, FRAME_H - 40.0, "sjá teikningu C50.101", 9),
        (FRAME_W - 340.0, FRAME_H - 24.0, "C30/37-25-XC3", 9),
    ]
    path = _draw_verkis_sheet(tmp_path / "C50.030.pdf", extra=extra)
    doc = fitz.open(path)
    runs, profile, fw, fh = _runs_from_page(doc)
    identity = build_identity("p" * 64, path.name, runs, profile, fw, fh)
    assert identity.full_identifier == "C50.030"
    assert identity.titleblock_identifier == "C50.030"
    admitted = {
        hypothesis["normalized"]
        for hypothesis in identity.evidence["identifier_hypotheses"]
        if hypothesis.get("admitted")
    }
    assert admitted == {"C50.030"}
    doc.close()


def test_dotted_reference_is_extracted_and_concrete_grade_is_not(tmp_path):
    extra = [
        (100.0, 300.0, "sjá teikningu C50.101", 10),
        (100.0, 330.0, "steypa C30/37-25-XC3", 10),
    ]
    path = _draw_verkis_sheet(tmp_path / "C50.030.pdf", extra=extra)
    doc = fitz.open(path)
    runs, profile, fw, fh = _runs_from_page(doc)
    identity = build_identity("p" * 64, path.name, runs, profile, fw, fh)
    references, _markers = extract_markers_and_references(
        runs, profile, identity, fw, fh
    )
    values = {reference.normalized_identifier for reference in references}
    assert "C50.101" in values
    assert not any("XC3" in value for value in values)
    doc.close()


def test_project_draft_extracts_verkis_metadata(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _draw_verkis_sheet(src / "C50.030.pdf", drawing_number="C50.030")
    _draw_verkis_sheet(
        src / "C50.031.pdf",
        drawing_number="C50.031",
        title_line="Grunnmynd",
    )
    draft = build_project_draft(src, limit=8)
    fields = draft.field_map()
    assert _spaces(fields["project"]) == (
        "AÐALGATA 64, REYKJANESBÆR — VERSLUNAR- OG SKRIFSTOFUBYGGING"
    )
    assert fields["project_number"] == "17184"
    assert _spaces(fields["discipline"]) == "BURÐARVIRKI"
    assert fields["designer"] == "SaTJ"
    assert {item["identifier"] for item in draft.drawing_numbers} == {
        "C50.030",
        "C50.031",
    }
    for field in draft.fields:
        if field.value:
            assert field.sources


def test_dotted_identifiers_are_structured_for_convention_rules():
    assert _parts("C50.030") == ("C50", "030")
    assert _parts("C10.031") == ("C10", "031")
    assert _parts("77031-TC-902-20000-1-00-A41")[:3] == ("77031", "TC", "902")
    assert _parts("C50-030") == ("C50", "030")


def test_page_frame_size_falls_back_without_cropbox():
    row = {"width_pt": 100.0, "height_pt": 50.0}
    assert page_frame_size(row) == (100.0, 50.0)
    row = {
        "width_pt": 100.0,
        "height_pt": 50.0,
        "crop_x0": 0.0,
        "crop_y0": 0.0,
        "crop_x1": 50.0,
        "crop_y1": 100.0,
    }
    assert page_frame_size(row) == (50.0, 100.0)

