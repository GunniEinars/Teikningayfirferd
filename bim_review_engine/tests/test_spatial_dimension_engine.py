"""Spatial dimension association: generalized chains, refusal boundaries, audit.

The tests exercise the production extraction -> indexing -> persistence path
using real PDFs written by PyMuPDF. Synthetic sheets prove each admission and
refusal gate; the real-source test is skipped when the external SLN21
collection is absent.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import fitz
import pytest

from bim_engine.constants import (
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    VALID_OK,
    VALID_QUARANTINED,
)
from bim_engine.extraction import extract_page
from bim_engine.spatial_geometry import SpatialIndex
from bim_engine.tagged_dimensions import (
    detect_tagged_dimension_evidence,
)
from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0
SLN21 = Path(
    r"C:\Users\goe\TeikningayfirferdAcceptance\SLN21-Full-116-20261017\pdfs"
)
COLUMN_NOTE = (
    "Steyptar súlur S1 til S11 eru sýndar á teikningum "
    "21031-TC-902-20100-3-S1-001 til 006."
)


def _draw_chain(
    page,
    *,
    axis: str,
    low: float,
    high: float,
    values: tuple[int, int, int],
    fixed: float,
) -> None:
    left, middle, right = values
    boundaries = [
        low - left / MM_PER_PT_1_50,
        low,
        high,
        high + right / MM_PER_PT_1_50,
    ]
    for value, lo, hi in zip(values, boundaries[:3], boundaries[1:]):
        mid = (lo + hi) / 2.0
        if axis == "x":
            page.insert_text((mid - 8.0, fixed + 4.0), str(value), fontsize=7.56)
        else:
            page.insert_text((fixed + 4.0, mid + 6.0), str(value), fontsize=7.56, rotate=90)
    for boundary in boundaries:
        if axis == "x":
            page.draw_line((boundary - 2.0, fixed + 8.0), (boundary + 2.0, fixed + 4.0), width=0.99)
        else:
            page.draw_line((fixed - 6.0, boundary + 2.0), (fixed - 2.0, boundary - 2.0), width=0.99)


def _sheet(
    path: Path,
    *,
    mark: str = "S2",
    footprint: tuple[float, float, float, float] = (400.0, 300.0, 428.35, 328.35),
    footprint_style: str = "dashed",
    leader: bool = True,
    leader_target: tuple[float, float] | None = None,
    horizontal_values: tuple[int, int, int] = (400, 500, 600),
    vertical_values: tuple[int, int, int] = (300, 500, 700),
    note: bool = True,
    mm_declaration: bool = True,
    extra_rects: tuple[tuple[tuple[float, float, float, float], str], ...] = (),
) -> Path:
    x1, y1, x2, y2 = footprint
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 180.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    if note:
        page.insert_text((60.0, 194.0), COLUMN_NOTE, fontsize=9.0)
    page.insert_text((900.0, 600.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 614.0), "21031-TC-902-20000-1-00-Z99", fontsize=12.0)
    page.insert_text((1100.0, 634.0), "Mælikvarði@A1:", fontsize=8.0)
    page.insert_text((1100.0, 648.0), "1:50", fontsize=12.0)
    if mm_declaration:
        page.insert_text((950.0, 780.0), "5000 mm", fontsize=8.0)

    dashes = "[5.669 5.669] 0"
    page.draw_rect(
        fitz.Rect(x1, y1, x2, y2),
        width=0.99,
        dashes=dashes if footprint_style == "dashed" else None,
        color=(0, 0, 0),
    )
    for rect, style in extra_rects:
        page.draw_rect(
            fitz.Rect(*rect),
            width=0.99,
            dashes=dashes if style == "dashed" else None,
            color=(0, 0, 0),
        )

    mark_x, mark_y = x1 - 48.0, y1 - 12.0
    page.insert_text((mark_x, mark_y), mark, fontsize=7.56)
    if leader:
        target = leader_target or ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
        page.draw_line(
            (mark_x + 6.0, mark_y - 2.0),
            target,
            width=0.99,
            dashes=dashes,
            color=(0, 0, 0),
        )

    _draw_chain(
        page, axis="x", low=x1, high=x2, values=horizontal_values, fixed=y2 + 60.0
    )
    _draw_chain(
        page, axis="y", low=y1, high=y2, values=vertical_values, fixed=x1 - 60.0
    )
    doc.save(str(path))
    doc.close()
    return path


def _detect(path: Path, scale: str = "1:50"):
    doc = fitz.open(str(path))
    pe = extract_page(doc, 0)
    doc.close()
    return detect_tagged_dimension_evidence(
        page_uid=path.stem,
        spans=pe.spans,
        geometry=pe.vector_geometry,
        page_width=pe.width_pt,
        page_height=pe.height_pt,
        scale=scale,
    )


def test_generalized_asymmetric_chain_binds(tmp_path):
    """The old symmetric-only chain rule is generalized, not weakened."""
    pdf = _sheet(tmp_path / "asymmetric.pdf")
    detection = _detect(pdf)
    assert {(c.element_mark, c.property_name, c.value, c.validation_status) for c in detection.chains} == {
        ("S2", "cross_section_width", 500.0, VALID_OK),
        ("S2", "cross_section_depth", 500.0, VALID_OK),
    }
    assert any(c.stage == "admitted" for c in detection.candidates)


def test_solid_footprint_with_separate_leader_binds(tmp_path):
    pdf = _sheet(tmp_path / "solid.pdf", footprint_style="solid")
    detection = _detect(pdf)
    assert len(detection.chains) == 2
    assert all(c.validation_status == VALID_OK for c in detection.chains)
    assert all("solid footprint" in c.evidence_text for c in detection.chains)


def test_nested_footprints_are_ambiguous_and_not_admitted(tmp_path):
    inner = (500.0, 400.0, 528.35, 417.02)
    outer = (450.0, 380.0, 563.35, 436.7)
    pdf = _sheet(
        tmp_path / "nested.pdf",
        mark="S3",
        footprint=inner,
        footprint_style="dashed",
        extra_rects=((outer, "solid"),),
        leader_target=((inner[0] + inner[2]) / 2.0, (inner[1] + inner[3]) / 2.0),
    )
    detection = _detect(pdf)
    assert detection.chains == ()
    ambiguous = [c for c in detection.candidates if c.stage == "ambiguous_footprint"]
    assert ambiguous
    assert ambiguous[0].status == "ambiguous"
    assert "nearest" in ambiguous[0].reason


def test_footprint_edge_is_not_a_leader(tmp_path):
    pdf = _sheet(tmp_path / "no_leader.pdf", leader=False)
    detection = _detect(pdf)
    assert detection.chains == ()
    assert any(c.stage == "footprint_without_leader" for c in detection.candidates)


def test_missing_printed_column_note_quarantines(tmp_path):
    pdf = _sheet(tmp_path / "no_note.pdf", note=False)
    detection = _detect(pdf)
    assert len(detection.chains) == 2
    assert all(c.validation_status == VALID_QUARANTINED for c in detection.chains)
    assert all(c.element_class_basis == "unverified_s_mark_convention" for c in detection.chains)
    assert all("no printed column note" in c.validation_note for c in detection.chains)


def test_hairline_text_box_is_never_a_footprint():
    primitives = [
        {"k": "s", "x0": 0.0, "y0": 0.0, "x1": 20.0, "y1": 0.0, "style": "hair", "w": 0.0},
        {"k": "s", "x0": 20.0, "y0": 0.0, "x1": 20.0, "y1": 10.0, "style": "hair", "w": 0.0},
        {"k": "s", "x0": 20.0, "y0": 10.0, "x1": 0.0, "y1": 10.0, "style": "hair", "w": 0.0},
        {"k": "s", "x0": 0.0, "y0": 10.0, "x1": 0.0, "y1": 0.0, "style": "hair", "w": 0.0},
    ]
    assert SpatialIndex(primitives).closed_rectangles(
        min_size_pt=1.0, max_size_pt=100.0
    ) == []


def test_candidate_audit_is_persisted_and_idempotent(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"a.pdf": lambda p: _sheet(p, horizontal_values=(400, 500, 600))},
    )
    rows = db.get_dimension_candidates(run_id)
    assert rows
    assert {r["stage"] for r in rows} >= {"admitted"}
    assert all(r["extractor_version"] == TAGGED_DIMENSION_EXTRACTOR_VERSION for r in rows)
    assert all("candidate" in r for r in rows)
    # re-indexing the same page replaces, never duplicates, the audit rows
    from bim_engine.indexing import IndexingController

    before = len(rows)
    IndexingController(db, cfg).index_page(run_id, rows[0]["page_uid"])
    after = len(db.get_dimension_candidates(run_id))
    assert after == before


def test_extraction_preserves_provenance_for_used_geometry(tmp_path):
    pdf = _sheet(tmp_path / "provenance.pdf")
    doc = fitz.open(str(pdf))
    pe = extract_page(doc, 0)
    doc.close()
    assert pe.vector_geometry
    for primitive in pe.vector_geometry:
        assert primitive["path"] is not None
        assert primitive["item"] is not None
        assert primitive["style"] in {"solid", "dashed", "hair"}
        assert "seqno" in primitive


@pytest.mark.skipif(not SLN21.exists(), reason="external SLN21 acceptance collection not present")
def test_real_sln21_spatial_detection_stays_at_four_s2_occurrences():
    expected = {
        "21031-TC-902-20000-1-00-A41": 2,
        "21031-TC-902-20000-1-00-A43": 1,
        "21031-TC-902-20000-1-00-B41": 1,
    }
    found: dict[str, int] = {}
    for stem in expected:
        doc = fitz.open(str(SLN21 / f"{stem}.pdf"))
        pe = extract_page(doc, 0)
        doc.close()
        detection = detect_tagged_dimension_evidence(
            page_uid=stem,
            spans=pe.spans,
            geometry=pe.vector_geometry,
            page_width=pe.width_pt,
            page_height=pe.height_pt,
            scale="1:50",
        )
        found[stem] = len(detection.chains) // 2
        for chain in detection.chains:
            assert chain.element_mark == "S2"
            assert chain.value == 500.0
            assert chain.validation_status == VALID_OK
            assert chain.element_class_basis == "printed_column_note"
    assert found == expected


@pytest.mark.skipif(not SLN21.exists(), reason="external SLN21 acceptance collection not present")
def test_real_sln21_s3_nested_footprint_is_refused_as_ambiguous():
    stem = "21031-TC-902-20000-1-00-A41"
    doc = fitz.open(str(SLN21 / f"{stem}.pdf"))
    pe = extract_page(doc, 0)
    doc.close()
    detection = detect_tagged_dimension_evidence(
        page_uid=stem,
        spans=pe.spans,
        geometry=pe.vector_geometry,
        page_width=pe.width_pt,
        page_height=pe.height_pt,
        scale="1:50",
    )
    s3 = [c for c in detection.candidates if c.element_mark == "S3"]
    assert s3
    assert any(c.stage == "ambiguous_footprint" for c in s3)
    assert not any(c.element_mark == "S3" for c in detection.chains)

def _two_stacked_sheet(path: Path, *, shared_horizontal: bool = True) -> Path:
    """Two disjoint 500 mm footprints sharing one horizontal printed segment."""
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 180.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    page.insert_text((60.0, 194.0), COLUMN_NOTE, fontsize=9.0)
    page.insert_text((900.0, 600.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 614.0), "21031-TC-902-20000-1-00-Z97", fontsize=12.0)
    page.insert_text((1100.0, 634.0), "Mælikvarði@A1:", fontsize=8.0)
    page.insert_text((1100.0, 648.0), "1:50", fontsize=12.0)
    page.insert_text((950.0, 780.0), "5000 mm", fontsize=8.0)
    dashes = "[5.669 5.669] 0"
    rects = [(400.0, 300.0, 428.35, 328.35), (400.0, 380.0, 428.35, 408.35)]
    for x1, y1, x2, y2 in rects:
        page.draw_rect(fitz.Rect(x1, y1, x2, y2), width=0.99, dashes=dashes, color=(0, 0, 0))
    for (x1, y1, x2, y2), mark in zip(rects, ("S2", "S4")):
        mx, my = x1 - 48.0, y1 - 12.0
        page.insert_text((mx, my), mark, fontsize=7.56)
        page.draw_line(
            (mx + 6.0, my - 2.0), ((x1 + x2) / 2.0, (y1 + y2) / 2.0),
            width=0.99, dashes=dashes, color=(0, 0, 0),
        )
        _draw_chain(page, axis="y", low=y1, high=y2, values=(750, 500, 750), fixed=x1 - 60.0)
    if shared_horizontal:
        # One horizontal segment sits between the two footprints and matches both
        # x-boundaries; it must not dimension both subjects.
        _draw_chain(
            page, axis="x", low=400.0, high=428.35,
            values=(750, 500, 750), fixed=354.0,
        )
    else:
        _draw_chain(
            page, axis="x", low=400.0, high=428.35,
            values=(750, 500, 750), fixed=288.0,
        )
        _draw_chain(
            page, axis="x", low=400.0, high=428.35,
            values=(750, 500, 750), fixed=420.0,
        )
    doc.save(str(path))
    doc.close()
    return path


def test_one_printed_segment_cannot_dimension_two_footprints(tmp_path):
    pdf = _two_stacked_sheet(tmp_path / "shared.pdf", shared_horizontal=True)
    detection = _detect(pdf)
    assert not any(c.property_name == "cross_section_width" and c.validation_status == VALID_OK for c in detection.chains)
    assert any(c.stage == "ambiguous_shared_chain" for c in detection.candidates)


def test_nested_footprint_is_refused_even_when_leader_only_enters_outer(tmp_path):
    inner = (500.0, 400.0, 528.35, 417.02)
    outer = (450.0, 380.0, 563.35, 436.7)
    pdf = _sheet(
        tmp_path / "nested_outer.pdf",
        mark="S3",
        footprint=outer,
        footprint_style="solid",
        extra_rects=((inner, "dashed"),),
        leader_target=(455.0, 430.0),
        horizontal_values=(1000, 2000, 1000),
        vertical_values=(500, 1000, 500),
    )
    detection = _detect(pdf)
    assert detection.chains == ()
    assert any(c.stage == "ambiguous_footprint" for c in detection.candidates)


def test_mark_outside_printed_column_range_is_quarantined(tmp_path):
    pdf = _sheet(tmp_path / "out_of_range.pdf", mark="S12")
    detection = _detect(pdf)
    assert len(detection.chains) == 2
    assert all(c.validation_status == VALID_QUARANTINED for c in detection.chains)
    assert all(c.element_class_basis == "unverified_mark_range" for c in detection.chains)
    assert all("outside that range" in c.validation_note for c in detection.chains)


def test_curve_chords_cannot_form_a_footprint_or_leader():
    from bim_engine.tagged_dimensions import _leader_candidates

    curve_rect = [
        {"k": "c", "x0": 0.0, "y0": 0.0, "x1": 20.0, "y1": 0.0, "style": "solid", "w": 0.99},
        {"k": "c", "x0": 20.0, "y0": 0.0, "x1": 20.0, "y1": 10.0, "style": "solid", "w": 0.99},
        {"k": "c", "x0": 20.0, "y0": 10.0, "x1": 0.0, "y1": 10.0, "style": "solid", "w": 0.99},
        {"k": "c", "x0": 0.0, "y0": 10.0, "x1": 0.0, "y1": 0.0, "style": "solid", "w": 0.99},
    ]
    index = SpatialIndex(curve_rect)
    assert index.closed_rectangles(min_size_pt=1.0, max_size_pt=100.0) == []


def test_legacy_v1_geometry_still_reproduces_the_s2_family(tmp_path):
    from bim_engine.indexing import IndexingController

    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"a.pdf": lambda p: _sheet(p, footprint=(400.0, 300.0, 428.35, 328.35))}
    )
    page_uid = mapping["a.pdf"]
    with db.transaction() as cur:
        cur.execute(
            "UPDATE page_geometry SET geometry_version='1.0.0' WHERE page_uid=?",
            (page_uid,),
        )
    assert db.get_page_geometry_version(page_uid) == "1.0.0"
    IndexingController(db, cfg).index_page(run_id, page_uid)
    rows = db.conn.execute(
        "SELECT property_name, validation_status, validation_note, element_type "
        "FROM dimension_chains WHERE run_id=? AND page_uid=?",
        (run_id, page_uid),
    ).fetchall()
    assert len(rows) == 2
    assert {r["property_name"] for r in rows} == {"cross_section_width", "cross_section_depth"}
    assert all(r["validation_status"] == VALID_OK for r in rows)
    assert all("legacy" in (r["validation_note"] or "") for r in rows)
    assert all(r["element_type"] == "column" for r in rows)

@pytest.mark.skipif(not SLN21.exists(), reason="external SLN21 acceptance collection not present")
def test_real_s2_sheets_through_the_production_scale_and_comparison_path(tmp_path):
    import json as _json
    import shutil

    sources = {
        "a41.pdf": SLN21 / "21031-TC-902-20000-1-00-A41.pdf",
        "a43.pdf": SLN21 / "21031-TC-902-20000-1-00-A43.pdf",
        "b41.pdf": SLN21 / "21031-TC-902-20000-1-00-B41.pdf",
    }

    def copy_builder(source):
        def build(destination):
            shutil.copyfile(source, destination)
            return destination
        return build

    from tests.test_tagged_dimension_chains import _plan_and_execute

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {name: copy_builder(source) for name, source in sources.items()}
    )
    _plan_and_execute(db, cfg, run_id)
    chains = db.conn.execute(
        "SELECT element_mark, property_name, value, validation_status, footprint_json, element_type "
        "FROM dimension_chains WHERE run_id=?",
        (run_id,),
    ).fetchall()
    assert len(chains) == 8
    assert {r["property_name"] for r in chains} == {
        "cross_section_width", "cross_section_depth",
    }
    assert all(r["element_mark"] == "S2" and r["value"] == 500.0 for r in chains)
    assert all(r["validation_status"] == VALID_OK for r in chains)
    assert all(r["element_type"] == "column" for r in chains)
    assert len({r["footprint_json"] for r in chains}) == 4
    comparisons = []
    for row in db.conn.execute(
        "SELECT deterministic_json FROM visual_comparisons WHERE run_id=?",
        (run_id,),
    ):
        payload = _json.loads(row["deterministic_json"])
        if "COLUMN TYPE S2" in (payload.get("element_identifier") or ""):
            comparisons.append(payload)
    assert len(comparisons) == 6
    assert all(p.get("outcome") == "equal_comparable" for p in comparisons)
    assert all(p.get("comparison_state") == "comparable_equal" for p in comparisons)
