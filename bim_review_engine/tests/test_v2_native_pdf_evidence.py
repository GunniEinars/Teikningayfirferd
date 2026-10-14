"""V2 Phase 2 — native PDF evidence reaches the canonical model.

These tests generate *real* synthetic drawing PDFs and drive them through the
production extraction and indexing paths; the manual database-seeding helpers are
**not** used (except in the explicit parity test that proves the two agree).
"""

from __future__ import annotations

import inspect

from bim_engine import extraction
from bim_engine.constants import SCHEMA_VERSION
from bim_engine.drawing_model import build_collection_model, build_drawing_model
from bim_engine.evidence_envelope import (
    EVK_DRAWING_MARKER,
    EVK_DRAWING_REFERENCE,
    EVK_NATIVE_DIMENSION,
)
from bim_engine.native_evidence import (
    build_native_evidence_bundle,
    page_frame_from_extraction,
    text_evidence_from_extraction,
)
from bim_engine.storage import Database
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run
from tests._seed import seed_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"


def _two_sheets(tmp_path, *, dims_a=((297.0, "7200"), (537.0, "5400")),
                dims_b=((297.0, "7500"), (537.0, "5400"))):
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=dims_a,
            callouts=({"target": ID_B, "marker_label": "A12", "glyph": "SECT"},),
        ),
        "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=dims_b),
    }
    return run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))


def test_real_pdf_native_text_and_coordinates_reach_canonical_model(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    model = build_drawing_model(db, run_id, mapping["a.pdf"])
    assert model.source_file_sha256
    assert model.native_text, "native text must be projected from the real PDF"
    # every span carries a real, located bounding box.
    for t in model.native_text:
        assert t.text is not None
        assert t.x1 >= t.x0 and t.y1 >= t.y0
    joined = " ".join(t.text for t in model.native_text)
    assert ID_A in joined
    assert "7200" in joined
    # the page frame carries the real coordinate system, not a guess.
    assert model.frame is not None
    assert model.frame.coord_unit == "pt"
    assert round(model.frame.width_pt) == 1191


def test_real_pdf_identity_dimensions_markers_references_relationships(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    model = build_collection_model(db, run_id).drawing(mapping["a.pdf"])

    assert model.identity is not None
    assert model.identity.full_identifier == ID_A

    dims = {d.raw_value: d for d in model.dimensions}
    assert set(dims) == {"7200", "5400"}
    assert dims["7200"].value == 7200.0
    assert dims["7200"].unit == "mm"
    assert dims["7200"].element_identifier == "GRID A-B"
    assert dims["7200"].direction == "horizontal"
    assert dims["7200"].unit_basis == "declared_default"

    assert model.markers
    assert any(m.marker_kind == "section" for m in model.markers)

    ref_types = {r.reference_type for r in model.references}
    assert "callout_target" in ref_types or "body_standalone" in ref_types

    # The explicitly established drawing-to-drawing relationship is projected.
    assert any(
        r.target_page_uid == mapping["b.pdf"]
        and r.edge_type == "drawing_mentions_drawing"
        for r in model.relationships
    )

    kinds = {e.evidence_kind for e in build_collection_model(db, run_id).envelope_list()}
    assert {EVK_NATIVE_DIMENSION, EVK_DRAWING_REFERENCE, EVK_DRAWING_MARKER} <= kinds


def test_live_extraction_adapter_matches_database_projection(tmp_path):
    """A freshly extracted PDF and the persisted projection derive identical
    canonical text evidence (same anchors, text, bbox, font and size)."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    page_uid = mapping["a.pdf"]
    model = build_drawing_model(db, run_id, page_uid)

    abs_pdf = tmp_path / "src" / "a.pdf"
    doc = extraction.open_document(str(abs_pdf))
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()

    adapted, truncated = text_evidence_from_extraction(page_uid, pe)
    assert truncated is False
    assert adapted == model.native_text

    frame = page_frame_from_extraction(page_uid, model.source_file_sha256, pe)
    assert frame.to_dict() == model.frame.to_dict()


def test_manual_seed_and_real_pdf_agree_on_the_same_reading(tmp_path):
    """The hand-seeded path and the real-PDF path produce the same deterministic
    dimension reading for the same logical drawing (no divergence)."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    real = build_drawing_model(db, run_id, mapping["a.pdf"])
    real_dims = {
        (d.raw_value, d.value, d.unit, d.element_identifier, d.direction, d.property_name)
        for d in real.dimensions
    }

    # The same logical sheet, seeded directly as database rows.
    db2 = Database(tmp_path / "seeded" / "b.sqlite3")
    db2.init_schema()
    from tests._seed import span as _span

    def axes():
        out = []
        for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
            out.append(_span(label, x, 84.0, x + 8.0, 99.0, 11.0))
        for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
            out.append(_span(label, 58.0, y, 64.0, y + 15.0, 11.0))
        return out

    def dim(value, cx):
        w = max(20.0, len(value) * 4.5)
        return _span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0,
                     block_no=3, line_no=0, span_no=0)

    seeded_run, seeded_map = seed_run(
        db2,
        [{"rel_path": "a.pdf", "width": 1191.0, "height": 842.0,
          "spans": axes() + [dim("7200", 297.0), dim("5400", 537.0)]}],
        run_id="run-parity", source_root=str(tmp_path / "seeded"),
    )
    seeded = build_drawing_model(db2, seeded_run, seeded_map["a.pdf"])
    seeded_dims = {
        (d.raw_value, d.value, d.unit, d.element_identifier, d.direction, d.property_name)
        for d in seeded.dimensions
    }
    assert real_dims == seeded_dims


def test_incomplete_extraction_is_explicit_not_fabricated(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    bundle = build_native_evidence_bundle(db, run_id, mapping["blank.pdf"])
    assert bundle.is_fully_extracted is False
    assert bundle.completeness.requires_alternative is True
    assert bundle.completeness.uncertainty
    # Nothing is fabricated for a page the engine could not read.
    assert bundle.model.identity is None or bundle.model.identity.full_identifier is None
    assert bundle.model.dimensions == ()
    assert bundle.model.markers == ()
    assert bundle.source_regions == ()
    assert all(
        e.evidence_level != "verified_fact" for e in bundle.native_envelopes()
    )


def test_source_regions_carry_role_text_and_provenance(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    bundle = build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    roles = {r.role for r in bundle.source_regions}
    assert "dimension" in roles
    assert "reference" in roles
    assert "marker" in roles
    for r in bundle.source_regions:
        assert r.source_file_sha256 == bundle.source_file_sha256
        assert r.x1 >= r.x0 and r.y1 >= r.y0
        assert r.anchor_key
        ref = r.to_source_ref("test")
        assert ref.page_uid == r.page_uid and ref.digest()


def test_bundle_is_deterministic_across_rebuilds(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    a = build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    b = build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    assert a.to_dict() == b.to_dict()


def test_bundle_uses_declared_default_unit(tmp_path):
    """The single-page bundle applies the drawing set's declared default unit,
    matching the collection projection (rather than dropping it)."""
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    bundle = build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    dims = {d.raw_value: d for d in bundle.model.dimensions}
    assert dims["7200"].unit == "mm"
    assert dims["7200"].unit_basis == "declared_default"


def test_projection_truncation_is_reported_and_not_fully_extracted(tmp_path):
    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    bundle = build_native_evidence_bundle(db, run_id, mapping["a.pdf"], max_native_spans=1)
    assert bundle.completeness.projection_truncated is True
    assert bundle.is_fully_extracted is False
    assert any("truncated" in reason for reason in bundle.uncertainty())


def test_adapters_are_read_only_and_network_free(tmp_path):
    import bim_engine.native_evidence as ne
    import bim_engine.semantic_corroboration as sc

    for module in (ne, sc):
        low = inspect.getsource(module).lower()
        for forbidden in ("insert into", "update ", "delete from", "drop table",
                          "create table", "executescript", ".commit("):
            assert forbidden not in low, f"{module.__name__} contains {forbidden!r}"
        for net in ("import requests", "import httpx", "import urllib", "import socket"):
            assert net not in low

    db, _cfg, run_id, mapping = _two_sheets(tmp_path)
    before = db.get_meta("schema_version")
    build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    assert db.get_meta("schema_version") == before == str(SCHEMA_VERSION)

    # The bundle's page model is identical to the collection projection.
    bundle = build_native_evidence_bundle(db, run_id, mapping["a.pdf"])
    assert bundle.model.to_dict() == build_collection_model(db, run_id).drawing(
        mapping["a.pdf"]
    ).to_dict()
