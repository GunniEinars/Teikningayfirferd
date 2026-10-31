"""WP2A: native vector geometry and orientation for /Rotate pages.

The extractor stores text and vector primitives in the unrotated CropBox frame.
These tests prove that a page with the same *displayed* engineering drawing but
different ``/Rotate`` metadata produces the same width/depth readings, that the
persisted evidence still resolves to the correct displayed location, and that a
rotated page with no vector work remains current instead of being re-extracted
forever.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    VALID_OK,
)
from bim_engine.controller import ProcessingController
from bim_engine.dimension_annotations import detect_dimension_annotations
from bim_engine.extraction import (
    COORD_FRAME_CROPBOX_UNROTATED,
    PageCoordinateFrame,
    extract_page,
    try_page_frame,
)
from bim_engine.indexing import IndexingController
from bim_engine.skill_dimension import _tagged_chain_dimensions
from bim_engine.storage import Database
from bim_engine.tagged_dimensions import detect_tagged_dimension_chains
from tests._pdf_fixture import run_pdf_run
from tests.test_rotated_overlay import PageViewport, rect_to_user
from tests.test_tagged_dimension_chains import _tagged_column_pdf

# The real collection is opt-in and never referenced by a repository path. Set
# BIM_REAL_17184_ROOT to a local copy to run the real-collection test.
_REAL_17184_ROOT = (os.environ.get("BIM_REAL_17184_ROOT") or "").strip()
REAL_17184 = Path(_REAL_17184_ROOT) if _REAL_17184_ROOT else None
REAL_ROTATED = ("C50.001.pdf", "C50.101.pdf", "C50.102.pdf", "C50.103.pdf")
W, H = 1191.0, 842.0


def _crop_size(page) -> tuple[float, float]:
    return (
        float(page.cropbox[2] - page.cropbox[0]),
        float(page.cropbox[3] - page.cropbox[1]),
    )


def _rotation_matrix_box(page, box: tuple[float, float, float, float]):
    p0 = fitz.Point(box[0], box[1]) * page.rotation_matrix
    p1 = fitz.Point(box[2], box[3]) * page.rotation_matrix
    return (
        min(p0.x, p1.x),
        min(p0.y, p1.y),
        max(p0.x, p1.x),
        max(p0.y, p1.y),
    )


def _assert_box_close(actual, expected, tolerance=0.05):
    assert actual == pytest.approx(expected, abs=tolerance)


def _embed_rotated(source: Path, target: Path, rotation: int) -> Path:
    src = fitz.open(str(source))
    doc = fitz.open()
    source_rect = src[0].rect
    if rotation in (90, 270):
        page = doc.new_page(width=source_rect.height, height=source_rect.width)
    else:
        page = doc.new_page(width=source_rect.width, height=source_rect.height)
    page.show_pdf_page(page.rect, src, 0, rotate=rotation)
    page.set_rotation(rotation)
    doc.save(str(target))
    doc.close()
    src.close()
    return target


def _drawing_page(rotation: int = 0, cropbox=None):
    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    page.insert_text((60.0, 200.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    page.insert_text((60.0, 80.0), "BODY 500", fontsize=12.0)
    page.draw_line((60.0, 220.0), (300.0, 220.0), width=0.283, color=(0, 0, 0))
    page.draw_line((250.0, 240.0), (256.0, 236.0), width=0.8, color=(0, 0, 0))
    page.draw_rect(
        fitz.Rect(300.0, 60.0, 340.0, 100.0),
        width=0.99,
        dashes="[5.669 5.669] 0",
        color=(0, 0, 0),
    )
    if cropbox is not None:
        page.set_cropbox(fitz.Rect(*cropbox))
    if rotation:
        page.set_rotation(rotation)
    return doc, page


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_vector_geometry_is_preserved_for_every_rotation(tmp_path, rotation):
    doc, _page = _drawing_page(rotation=rotation)
    path = tmp_path / f"rot{rotation}.pdf"
    doc.save(str(path))
    doc.close()

    doc = fitz.open(str(path))
    pe = extract_page(doc, 0)
    doc.close()

    assert pe.rotation == rotation
    assert pe.vector_geometry_frame == COORD_FRAME_CROPBOX_UNROTATED
    assert pe.vector_geometry
    # Coordinates are verbatim stored-frame points, not display coordinates: the
    # same line exists at the same stored coordinates under every /Rotate value.
    assert any(
        g["k"] == "s"
        and abs(g["x0"] - 60.0) < 0.01
        and abs(g["y0"] - 220.0) < 0.01
        and abs(g["x1"] - 300.0) < 0.01
        and abs(g["y1"] - 220.0) < 0.01
        for g in pe.vector_geometry
    )


def test_vector_geometry_uses_cropbox_local_frame_and_resolves_to_display(tmp_path):
    doc, _page = _drawing_page(cropbox=(40, 40, 360, 260), rotation=270)
    path = tmp_path / "rot270_crop.pdf"
    doc.save(str(path))
    doc.close()

    doc = fitz.open(str(path))
    page = doc[0]
    pe = extract_page(doc, 0)

    # The CropBox origin is subtracted exactly as it is for text spans.
    line = next(
        g
        for g in pe.vector_geometry
        if g["k"] == "s" and abs(g["y0"] - 180.0) < 0.01 and abs(g["y1"] - 180.0) < 0.01
    )
    assert (line["x0"], line["x1"]) == pytest.approx((20.0, 260.0), abs=0.01)

    width, height = _crop_size(page)
    frame = PageCoordinateFrame(width, height, pe.rotation)
    stored_box = (line["x0"], line["y0"], line["x1"], line["y1"])
    _assert_box_close(frame.to_display_box(stored_box), _rotation_matrix_box(page, stored_box))
    doc.close()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_page_coordinate_frame_round_trip_and_orientation(rotation):
    frame = PageCoordinateFrame(1191.0, 842.0, rotation)
    point = (137.25, 511.75)
    assert frame.to_stored_point(*frame.to_display_point(*point)) == pytest.approx(point)
    box = (10.0, 20.0, 300.0, 400.0)
    assert frame.to_stored_box(frame.to_display_box(box)) == pytest.approx(box)
    direction = (0.0, 1.0)
    assert frame.to_stored_direction(
        *frame.to_display_direction(*direction)
    ) == pytest.approx(direction)
    if rotation in (90, 270):
        assert frame.display_width == 842.0
        assert frame.display_height == 1191.0
        assert frame.display_orientation("H") == "V"
        assert frame.display_orientation("V") == "H"
    else:
        assert frame.display_width == 1191.0
        assert frame.display_height == 842.0
        assert frame.display_orientation("H") == "H"


def test_malformed_rotation_fails_closed():
    assert try_page_frame(100.0, 100.0, 45) is None
    assert try_page_frame(0.0, 100.0, 0) is None
    # A detector never treats an unknown rotation as upright.
    doc, _page = _drawing_page(rotation=90)
    doc.close()
    assert (
        detect_tagged_dimension_chains(
            page_uid="p",
            spans=(),
            geometry=(),
            page_width=100.0,
            page_height=100.0,
            scale="1:50",
            rotation=45,
        )
        == ()
    )
    assert (
        detect_dimension_annotations(
            page_uid="p",
            spans=(),
            geometry=(),
            page_width=100.0,
            page_height=100.0,
            rotation=45,
        ).annotations
        == ()
    )


def test_mixed_raster_and_vector_rotated_page_keeps_vector_geometry(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 12, 12), 0)
    pix.clear_with(200)
    page.insert_image(fitz.Rect(10.0, 10.0, 90.0, 90.0), pixmap=pix)
    page.draw_line((100.0, 200.0), (300.0, 200.0), width=0.283, color=(0, 0, 0))
    page.insert_text((60.0, 250.0), "Mixed page 500 mm", fontsize=9.0)
    page.set_rotation(90)
    path = tmp_path / "mixed_rot90.pdf"
    doc.save(str(path))
    doc.close()

    doc = fitz.open(str(path))
    pe = extract_page(doc, 0)
    doc.close()
    assert pe.image_block_count >= 1
    assert any(
        g["k"] == "s" and abs(g["y0"] - 200.0) < 0.01 for g in pe.vector_geometry
    )


def _tagged_chains(path: Path, rotation: int):
    doc = fitz.open(str(path))
    page = doc[0]
    pe = extract_page(doc, 0)
    width, height = _crop_size(page)
    chains = detect_tagged_dimension_chains(
        page_uid="p",
        spans=pe.spans,
        geometry=pe.vector_geometry,
        page_width=width,
        page_height=height,
        scale="1:50",
        rotation=rotation,
    )
    annotations = detect_dimension_annotations(
        page_uid="p",
        spans=pe.spans,
        geometry=pe.vector_geometry,
        page_width=width,
        page_height=height,
        scale="1:50",
        rotation=rotation,
    ).annotations
    doc.close()
    return pe, chains, annotations


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_rotated_equivalent_drawing_preserves_width_depth_and_evidence(
    tmp_path, rotation
):
    base = _tagged_column_pdf(
        tmp_path / "base.pdf",
        number="21031-TC-902-20000-1-00-Z99",
        size=500,
        depth_size=300,
    )
    rotated = _embed_rotated(base, tmp_path / f"rot{rotation}.pdf", rotation)

    base_pe, base_chains, _ = _tagged_chains(base, 0)
    pe, chains, _ = _tagged_chains(rotated, rotation)

    assert base_pe.rotation == 0
    assert pe.rotation == rotation
    assert pe.vector_geometry
    assert {(c.property_name, c.value) for c in base_chains} == {
        ("cross_section_width", 500.0),
        ("cross_section_depth", 300.0),
    }
    assert {(c.property_name, c.value) for c in chains} == {
        ("cross_section_width", 500.0),
        ("cross_section_depth", 300.0),
    }
    assert all(c.validation_status == VALID_OK for c in chains)
    by_property = {c.property_name: c for c in chains}
    assert by_property["cross_section_width"].direction == "horizontal"
    assert by_property["cross_section_depth"].direction == "vertical"
    # The stored coordinates are still stored-frame coordinates. For a
    # displayed-horizontal width chain on a 90/270 page, the stored axis is V.
    if rotation in (90, 270):
        assert by_property["cross_section_width"].chain["orientation"] == "H"
        assert by_property["cross_section_width"].chain["stored_orientation"] == "V"
        assert by_property["cross_section_depth"].chain["stored_orientation"] == "H"
    # Evidence under the stored frame must resolve to the displayed print.
    doc = fitz.open(str(rotated))
    page = doc[0]
    frame = PageCoordinateFrame(*_crop_size(page), pe.rotation)
    for chain in chains:
        _assert_box_close(
            frame.to_display_box(chain.footprint),
            _rotation_matrix_box(page, chain.footprint),
        )
    doc.close()


def test_rotated_chain_observation_anchor_uses_stored_axis(tmp_path):
    base = _tagged_column_pdf(
        tmp_path / "base.pdf",
        number="21031-TC-902-20000-1-00-Z99",
        size=500,
        depth_size=300,
    )
    rotated = _embed_rotated(base, tmp_path / "rot270.pdf", 270)
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"rot270.pdf": lambda target: shutil.copyfile(rotated, target)},
    )
    page_uid = mapping["rot270.pdf"]
    rows = {
        row["property_name"]: json.loads(row["chain_json"])
        for row in db.conn.execute(
            "SELECT property_name, chain_json FROM dimension_chains WHERE run_id = ?",
            (run_id,),
        )
    }
    assert set(rows) == {"cross_section_width", "cross_section_depth"}
    observations = {
        observation.property_name: observation
        for observation in _tagged_chain_dimensions(db, run_id, page_uid)
    }
    assert observations["cross_section_width"].direction == "horizontal"
    assert observations["cross_section_depth"].direction == "vertical"
    width_chain = rows["cross_section_width"]
    assert width_chain["stored_orientation"] == "V"
    width_mid = sum(width_chain["boundaries"]) / 2.0
    assert observations["cross_section_width"].pdf_x == pytest.approx(
        width_chain["dimension_line"], abs=0.01
    )
    assert observations["cross_section_width"].pdf_y == pytest.approx(
        width_mid, abs=0.01
    )
    depth_chain = rows["cross_section_depth"]
    assert depth_chain["stored_orientation"] == "H"
    depth_mid = sum(depth_chain["boundaries"]) / 2.0
    assert observations["cross_section_depth"].pdf_x == pytest.approx(
        depth_mid, abs=0.01
    )
    assert observations["cross_section_depth"].pdf_y == pytest.approx(
        depth_chain["dimension_line"], abs=0.01
    )


def test_rotated_titleblock_numeric_is_excluded_like_upright(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((950.0, 780.0), "17184", fontsize=10.0)
    page.insert_text((200.0, 300.0), "500", fontsize=10.0)
    path = tmp_path / "upright_titleblock.pdf"
    doc.save(str(path))
    doc.close()
    rotated = _embed_rotated(path, tmp_path / "rot270_titleblock.pdf", 270)

    for candidate, rotation in ((path, 0), (rotated, 270)):
        doc = fitz.open(str(candidate))
        pe = extract_page(doc, 0)
        width, height = _crop_size(doc[0])
        doc.close()
        values = {
            annotation.printed_text
            for annotation in detect_dimension_annotations(
                page_uid="p",
                spans=pe.spans,
                geometry=pe.vector_geometry,
                page_width=width,
                page_height=height,
                rotation=rotation,
            ).annotations
        }
        assert "17184" not in values
        assert "500" in values


def test_rotated_annotation_evidence_matches_viewer_transform(tmp_path):
    base = _tagged_column_pdf(
        tmp_path / "base.pdf", number="21031-TC-902-20000-1-00-Z99"
    )
    rotated = _embed_rotated(base, tmp_path / "rot270.pdf", 270)

    doc = fitz.open(str(rotated))
    page = doc[0]
    pe = extract_page(doc, 0)
    width, height = _crop_size(page)
    annotations = detect_dimension_annotations(
        page_uid="p",
        spans=pe.spans,
        geometry=pe.vector_geometry,
        page_width=width,
        page_height=height,
        scale="1:50",
        rotation=270,
    ).annotations
    assert annotations
    frame_payload = {
        "page_rect": list(pe.rect),
        "cropbox": list(pe.cropbox),
        "mediabox": list(pe.mediabox),
        "rotation": pe.rotation,
    }
    viewport = PageViewport(view_box=tuple(pe.cropbox), scale=1.0, rotation=pe.rotation)
    checked = 0
    for annotation in annotations:
        box = annotation.text_bbox
        ux0, uy0, ux1, uy1 = rect_to_user(
            {"x0": box[0], "y0": box[1], "x1": box[2], "y1": box[3]},
            frame_payload,
        )
        p0 = viewport.convert_to_viewport_point(ux0, uy0)
        p1 = viewport.convert_to_viewport_point(ux1, uy1)
        expected = _rotation_matrix_box(page, box)
        _assert_box_close(
            (min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])),
            expected,
            tolerance=0.6,
        )
        checked += 1
    doc.close()
    assert checked >= 3


def test_legacy_rotated_page_without_geometry_is_reextracted(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    doc, _page = _drawing_page(rotation=270)
    doc.save(str(src / "rotated.pdf"))
    doc.close()

    cfg = Config(
        data_dir=tmp_path / "data", source_root=src, min_native_text_chars=20
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    first = ProcessingController(db, cfg).start_run(src)
    IndexingController(db, cfg).index_run(first.run_id)
    page_uid = db.conn.execute(
        "SELECT page_uid FROM run_pages WHERE run_id = ?", (first.run_id,)
    ).fetchone()["page_uid"]
    assert db.get_page_geometry_version(page_uid) == TAGGED_DIMENSION_EXTRACTOR_VERSION

    # Simulate a page extracted by 2.1.0, which wrote no geometry row at all for
    # a rotated page.
    db.conn.execute("DELETE FROM page_geometry WHERE page_uid = ?", (page_uid,))
    db.conn.commit()
    assert db.get_page_geometry_version(page_uid) is None

    second = ProcessingController(db, cfg).start_run(src)
    assert second.run_id != first.run_id
    queued = db.conn.execute(
        "SELECT status, reused FROM run_pages WHERE run_id = ?", (second.run_id,)
    ).fetchone()
    assert queued["status"] == "extracted"
    # The stale rotated page was re-extracted, not reused.
    assert int(queued["reused"] or 0) == 0
    assert db.get_page_geometry_version(page_uid) == TAGGED_DIMENSION_EXTRACTOR_VERSION
    assert db.get_page_geometry(page_uid)


def test_same_run_review_requeues_legacy_rotated_page_without_geometry(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    doc, _page = _drawing_page(rotation=270)
    doc.save(str(src / "rotated.pdf"))
    doc.close()

    cfg = Config(
        data_dir=tmp_path / "data", source_root=src, min_native_text_chars=20
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    controller = ProcessingController(db, cfg)
    first = controller.start_run(src)
    page_uid = db.conn.execute(
        "SELECT page_uid FROM run_pages WHERE run_id = ?", (first.run_id,)
    ).fetchone()["page_uid"]
    db.conn.execute("DELETE FROM page_geometry WHERE page_uid = ?", (page_uid,))
    db.conn.commit()

    assert controller._requeue_stale_geometry(first.run_id) == 1
    status = db.conn.execute(
        "SELECT status FROM run_pages WHERE run_id = ?", (first.run_id,)
    ).fetchone()["status"]
    assert status == "pending"

    controller.process(first.run_id)
    assert db.get_page_geometry_version(page_uid) == TAGGED_DIMENSION_EXTRACTOR_VERSION
    assert db.get_page_geometry(page_uid)


def test_rotated_page_without_vectors_records_current_empty_geometry(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    page.insert_text((60.0, 80.0), "No vector work on this page, only text.", fontsize=9.0)
    page.set_rotation(90)
    path = tmp_path / "rot90_text_only.pdf"
    doc.save(str(path))
    doc.close()

    db, _cfg, _run_id, mapping = run_pdf_run(
        tmp_path, {"text_only.pdf": lambda target: shutil.copyfile(path, target)}
    )
    page_uid = mapping["text_only.pdf"]
    assert db.get_page_geometry_version(page_uid) == TAGGED_DIMENSION_EXTRACTOR_VERSION
    assert db.get_page_geometry(page_uid) == ()


@pytest.mark.skipif(
    REAL_17184 is None or not REAL_17184.is_dir(),
    reason="BIM_REAL_17184_ROOT is not set to a real drawing collection",
)
def test_real_17184_rotated_pages_recover_geometry_without_comparisons(tmp_path):
    pdfs = {}
    for name in REAL_ROTATED:
        source = REAL_17184 / name
        if not source.exists():
            pytest.skip(f"missing real fixture: {name}")
        pdfs[name] = (
            lambda target, source=source: shutil.copyfile(source, target)
        )

    db, _cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    assert len(mapping) == len(REAL_ROTATED)
    geometry = db.conn.execute(
        "SELECT page_uid, geometry_version, primitive_count FROM page_geometry"
    ).fetchall()
    assert len(geometry) == len(REAL_ROTATED)
    assert all(
        row["geometry_version"] == TAGGED_DIMENSION_EXTRACTOR_VERSION
        and int(row["primitive_count"]) > 0
        for row in geometry
    )
    rotations = {
        int(row["rotation"])
        for row in db.conn.execute("SELECT rotation FROM pages").fetchall()
    }
    assert rotations == {270}
    # These four sheets contain no admitted S-mark chain; recovering geometry
    # must not manufacture a comparison.
    assert db.conn.execute(
        "SELECT COUNT(*) AS n FROM dimension_chains WHERE run_id = ?", (run_id,)
    ).fetchone()["n"] == 0
    assert db.conn.execute(
        "SELECT COUNT(*) AS n FROM visual_comparisons WHERE run_id = ?", (run_id,)
    ).fetchone()["n"] == 0
    annotations = db.conn.execute(
        "SELECT status, evidence_json FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    assert len(annotations) > 400
    assert any(row["status"] == "supported" for row in annotations)
    associated = 0
    for row in annotations:
        evidence = json.loads(row["evidence_json"] or "{}")
        if (evidence.get("mark_association") or {}).get("status") == "associated":
            associated += 1
    assert associated == 0
