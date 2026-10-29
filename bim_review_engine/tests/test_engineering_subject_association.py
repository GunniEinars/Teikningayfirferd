"""Focused proofs for the finished engineering subject association.

These tests do not re-run the whole comparison. They pin the three rules that
made the reference production drawings behave correctly:

* a 0.283 pt dimension chain (the production stroke width) is retained instead
  of being discarded by the former 0.3 pt cut-off;
* a printed type mark is bound only when it lies inside the same closed
  footprint the dimension measures, never merely because it is near a long grid
  line;
* a section/detail title is a subject only for its own overall dimension, and
  two plan parts that call out the same section sheet are a bounded sibling
  context rather than an arbitrary graph hop.
"""

from __future__ import annotations

import hashlib
from types import SimpleNamespace

import fitz

from bim_engine.constants import (
    INDEX_RULE_VERSION,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
)
from bim_engine.controller import ProcessingController
from bim_engine.dimension_annotations import (
    _LineCandidate,
    _TextSpan,
    _mark_association,
    _mark_context,
    _view_heading_contexts,
    _view_heading_mark,
)
from bim_engine.discovery import DiscoveredFile
from bim_engine.extraction import extract_page, read_document_info
from bim_engine.index_store import IndexStore
from bim_engine.native_dimension_comparison import (
    _PageContext,
    _shared_section_context_pairs,
)
from tests._pdf_fixture import run_pdf_run


def test_0283_pt_dimension_chain_is_preserved(tmp_path):
    """The reference drawings print dimension chains at exactly 0.283 pt."""
    path = tmp_path / "thin.pdf"
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)
    page.draw_line((100.0, 300.0), (300.0, 300.0), width=0.283)
    doc.save(str(path))
    pe = extract_page(doc, 0)
    doc.close()
    assert any(
        primitive["k"] == "s" and abs(float(primitive["w"]) - 0.283) < 0.01
        for primitive in pe.vector_geometry
    )


def _candidate() -> _LineCandidate:
    return _LineCandidate(
        orientation="H",
        line=300.0,
        boundary0=200.0,
        boundary1=300.0,
        reconstruction="line_segment",
        score=0.0,
        span_pt=100.0,
        scale_error=0.001,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=4.0,
    )


def _span(text: str, x0: float, y0: float, x1: float, y1: float) -> _TextSpan:
    return _TextSpan(
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        size=10.0,
        direction_x=1.0,
        direction_y=0.0,
    )


def test_mark_must_be_inside_the_measured_footprint():
    span = _span("2000", 240.0, 288.0, 260.0, 298.0)
    inside = _span("U1", 245.0, 265.0, 257.0, 275.0)
    outside = _span("U2", 345.0, 265.0, 357.0, 275.0)
    payload = _mark_association(
        _candidate(),
        span,
        [inside, outside],
        footprint=(200.0, 255.0, 300.0, 292.0),
    )
    assert payload is not None
    assert payload["mark"] == "U1"
    assert payload["status"] == "associated"


def test_mark_without_a_footprint_is_never_associated():
    """A long grid line has no closed footprint; every nearby mark is rejected."""
    span = _span("6980", 240.0, 288.0, 260.0, 298.0)
    label = _span("U2", 245.0, 265.0, 257.0, 275.0)
    assert _mark_association(_candidate(), span, [label], footprint=None) is None


def test_view_heading_requires_a_real_element_mark():
    assert _view_heading_mark("U1 SNIÐ") == "U1"
    assert _view_heading_mark("SNIÐ U2") == "U2"
    assert _view_heading_mark("1 SNIÐ") is None
    assert _view_heading_mark("HEB260 SNIÐ") is None
    assert _view_heading_mark("C50.101") is None
    assert _view_heading_mark("V1") is None


def _fake_view(heading: str, scope: str = "detail") -> SimpleNamespace:
    return SimpleNamespace(
        heading=heading,
        scope_kind=scope,
        heading_bbox=(0.0, 0.0, 100.0, 20.0),
        view_key="v",
        applicable_scales=(50,),
        references=(),
    )


def test_view_heading_contexts_reject_numbers_and_generic_view_labels():
    assert _view_heading_contexts([_fake_view("C50.101")]) == {}
    assert _view_heading_contexts([_fake_view("V2")]) == {}
    assert _view_heading_contexts([_fake_view("U1")]) == {}
    context = _view_heading_contexts([_fake_view("U1 SNIÐ")])
    assert context["v"]["mark"] == "U1"


def test_callout_mark_is_not_a_plan_element_label():
    mark = _span("U1", 520.0, 1312.0, 532.0, 1325.0)
    target = _span("C50.141", 520.0, 1327.0, 558.0, 1341.0)
    assert _mark_context(mark, [mark, target]) == "reference_callout"
    plan_mark = _span("U1", 474.0, 1395.0, 486.0, 1408.0)
    assert _mark_context(plan_mark, [plan_mark]) == "element"


def _ctx(
    page_uid: str,
    title: str,
    identifier: str,
    *,
    revision: str = "G",
    project: str = "17184",
) -> _PageContext:
    return _PageContext(
        page_uid=page_uid,
        page_index=0,
        rel_path=f"{identifier}.pdf",
        source_identifier=identifier,
        normalized_identifier=identifier,
        titleblock_identifier=identifier,
        titleblock_normalized_identifier=identifier,
        filename_identifier=identifier,
        identifier_source="titleblock",
        identity_agreement="agree",
        identity_ambiguity=None,
        titleblock_evidence_origin="native",
        ocr_only_titleblock_identity=False,
        revision_evidence_origins=("native",),
        project_evidence_origins=("native",),
        drawing_type=None,
        drawing_category=None,
        discipline="BURÐARVIRKI",
        drawing_title=title,
        scale="1:50",
        revision=revision,
        revision_ambiguous=False,
        revision_problem=None,
        project=project,
        project_ambiguous=False,
        project_problem=None,
        source_ok=True,
        identity_ok=True,
    )


class _Relationship:
    def __init__(self, src: str, tgt: str):
        self.edge_type = "drawing_references_drawing"
        self.is_resolved = True
        self.source_page_uid = src
        self.target_page_uid = tgt


class _Graph:
    def __init__(self, relationships):
        self.relationships = tuple(relationships)


def test_shared_section_context_pairs_sibling_plan_parts():
    contexts = {
        "p1": _ctx("p1", "Undirstöður og botnplata Grunnmynd 1/4", "C50.131"),
        "p2": _ctx("p2", "Undirstöður og botnplata Grunnmynd 2/4", "C50.132"),
        "s": _ctx("s", "Undirstöður og botnplata Snið", "C50.141", revision="C"),
    }
    graph = _Graph([_Relationship("p1", "s"), _Relationship("p2", "s")])
    pairs, evidence = _shared_section_context_pairs(graph, contexts)
    assert frozenset(("p1", "p2")) in pairs
    payload = evidence[frozenset(("p1", "p2"))]
    assert payload["edge_basis"] == "shared_section_reference_context"
    assert payload["shared_target_identifiers"] == ["C50.141"]


def test_shared_section_context_rejects_other_disciplines():
    contexts = {
        "p1": _ctx("p1", "Undirstöður og botnplata Grunnmynd 1/4", "C50.131"),
        "p2": _ctx("p2", "Undirstöður og botnplata Grunnmynd 2/4", "C50.132"),
        "s": _ctx("s", "Undirstöður og botnplata Snið", "C50.141", revision="C"),
    }
    from dataclasses import replace

    contexts["p2"] = replace(contexts["p2"], discipline="RAFVIRKI")
    graph = _Graph([_Relationship("p1", "s"), _Relationship("p2", "s")])
    pairs, _ = _shared_section_context_pairs(graph, contexts)
    assert frozenset(("p1", "p2")) not in pairs


def test_old_index_rule_version_is_requeued(tmp_path):
    """Bumping INDEX_RULE_VERSION re-queues a previously indexed run."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: _simple_pdf(path, "C50.131"),
            "b.pdf": lambda path: _simple_pdf(path, "C50.132"),
        },
    )
    page_uid = next(iter(mapping.values()))
    with db.transaction() as cur:
        cur.execute(
            "UPDATE index_states SET status = 'indexed', rule_version = ? "
            "WHERE run_id = ? AND page_uid = ?",
            ("2.6.0", run_id, page_uid),
        )
    pending = IndexStore(db).pending_pages(run_id, INDEX_RULE_VERSION)
    assert page_uid in {row["page_uid"] for row in pending}


def test_stale_geometry_is_not_reported_as_reused(tmp_path):
    """Fresh, current, stale and same-run recovery reuse accounting."""
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"a.pdf": lambda path: _simple_pdf(path, "C50.131")},
    )
    page_uid = mapping["a.pdf"]
    source = tmp_path / "src" / "a.pdf"
    data = source.read_bytes()
    info = read_document_info(str(source))
    controller = ProcessingController(db, cfg)

    def entry(rel_path: str, sha: str) -> DiscoveredFile:
        return DiscoveredFile(
            rel_path=rel_path,
            abs_path=str(source),
            size_bytes=len(data),
            mtime=source.stat().st_mtime,
            sha256=sha,
        )

    def input_page(input_id: str):
        return db.conn.execute(
            "SELECT disposition, reused, reason FROM run_input_pages "
            "WHERE input_id = ? AND page_index = 0",
            (input_id,),
        ).fetchone()

    sha = hashlib.sha256(data).hexdigest()
    with db.transaction() as cur:
        cur.execute(
            "UPDATE pages SET extraction_status = 'extracted' WHERE page_uid = ?",
            (page_uid,),
        )
        cur.execute(
            "INSERT OR REPLACE INTO page_geometry "
            "(page_uid, geometry_version, primitive_count, geometry_blob, created_at) "
            "VALUES (?, '2.0.0', 0, '', datetime('now'))",
            (page_uid,),
        )

    # Same-run recovery with stale geometry: scheduled, not reused.
    controller._register_valid_file(
        run_id, entry("a-recovery.pdf", sha), info, "stale-input", 90
    )
    stale = input_page("stale-input")
    assert (stale["disposition"], stale["reused"], stale["reason"]) == (
        "pending",
        0,
        None,
    )

    # Same-run recovery with current geometry: shared evidence.
    with db.transaction() as cur:
        cur.execute(
            "UPDATE page_geometry SET geometry_version = ? WHERE page_uid = ?",
            (TAGGED_DIMENSION_EXTRACTOR_VERSION, page_uid),
        )
    controller._register_valid_file(
        run_id, entry("a-current.pdf", sha), info, "current-input", 91
    )
    current = input_page("current-input")
    assert (
        current["disposition"],
        current["reused"],
        current["reason"],
    ) == ("shared_evidence", 1, "shared identical-content evidence")

    # Fresh content: no extracted page exists yet, so it is pending.
    controller._register_valid_file(
        run_id, entry("fresh.pdf", "a" * 64), info, "fresh-input", 92
    )
    fresh = input_page("fresh-input")
    assert (fresh["disposition"], fresh["reused"], fresh["reason"]) == (
        "pending",
        0,
        None,
    )


def test_existing_run_reextracts_stale_geometry_on_process(tmp_path):
    """A Full Review of an unchanged project must re-extract old geometry."""
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"a.pdf": lambda path: _geometry_pdf(path, "C50.131")}
    )
    page_uid = mapping["a.pdf"]
    with db.transaction() as cur:
        cur.execute(
            "INSERT OR REPLACE INTO page_geometry "
            "(page_uid, geometry_version, primitive_count, geometry_blob, created_at) "
            "VALUES (?, '2.0.0', 0, '', datetime('now'))",
            (page_uid,),
        )
    assert db.get_page_geometry_version(page_uid) == "2.0.0"

    outcome = ProcessingController(db, cfg).process(run_id)

    assert outcome.extracted_now >= 1
    assert db.get_page_geometry_version(page_uid) == TAGGED_DIMENSION_EXTRACTOR_VERSION
    # The derived index pass must also be re-queued: annotations/chains were
    # computed from the old geometry.
    pending = IndexStore(db).pending_pages(run_id, INDEX_RULE_VERSION)
    assert page_uid in {row["page_uid"] for row in pending}


def test_page_without_vector_geometry_is_not_reextracted_every_pass(tmp_path):
    """An image-only/text-only page has no stored geometry to invalidate."""
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"a.pdf": lambda path: _simple_pdf(path, "C50.131")}
    )
    page_uid = mapping["a.pdf"]
    assert db.get_page_geometry_version(page_uid) is None

    outcome = ProcessingController(db, cfg).process(run_id)

    assert outcome.extracted_now == 0


def _geometry_pdf(path, number: str):
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)
    page.draw_line((100.0, 300.0), (300.0, 300.0), width=0.283)
    page.insert_text((900.0, 600.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 614.0), number, fontsize=12.0)
    doc.save(str(path))
    doc.close()
    return path


def _simple_pdf(path, number: str):
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)
    page.insert_text((60.0, 60.0), "Allar viddir i mm", fontsize=9.0)
    page.insert_text((900.0, 600.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 614.0), number, fontsize=12.0)
    doc.save(str(path))
    doc.close()
    return path
