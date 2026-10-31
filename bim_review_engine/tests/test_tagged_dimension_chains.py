"""Element-bound dimension chains: deterministic geometry and real-source proof.

The family under test is deliberately narrow: an explicit column mark (``S2``)
connected by a dashed leader to a closed dashed footprint, with a symmetric
printed dimension chain (``750 / 500 / 750``) whose extension ticks and drawn
size agree at the sheet scale.

These tests exercise the production extraction/indexing/comparison path. The
real-source test is skipped when the external SLN21 acceptance collection is not
present; the synthetic tests remain the regression gate.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import fitz
import pytest

from bim_engine.constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    VALID_QUARANTINED,
)
from bim_engine import skill_dimension
from bim_engine.controller import ProcessingController
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.reconcile import reconcile
from bim_engine.review_contract import build_review_contract
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.drawing_model import build_collection_model
from bim_engine.extraction import extract_page
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.tagged_dimensions import (
    CHAIN_EVIDENCE_ADMISSION_VERSION,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    detect_tagged_dimension_chains,
    normalize_element_mark,
)
from bim_engine.v2_comparison import persist_dimension_comparisons
from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0

SLN21 = Path(
    r"C:\Users\goe\TeikningayfirferdAcceptance\SLN21-Full-116-20261017\pdfs"
)

_CURRENT_COMPONENT_PROVENANCE = {
    "dimension_value": "native",
    "element_mark": "native",
    "element_class_note": "native",
    "unit_declaration": "native",
    "scale": "native",
    "footprint_geometry": "native",
    "leader": "native",
    "dimension_terminations": "native",
    "comparison_context": "native",
}


def _current_chain_payload(**extra) -> str:
    payload = {
        "evidence_origin": "native",
        "evidence_admission_version": CHAIN_EVIDENCE_ADMISSION_VERSION,
        "comparison_context_origin": "native",
        "component_provenance": dict(_CURRENT_COMPONENT_PROVENANCE),
        **extra,
    }
    return json.dumps(payload)


def _tagged_column_pdf(
    path: Path,
    *,
    number: str,
    size: int = 500,
    depth_size: int | None = None,
) -> Path:
    """A real synthetic sheet carrying one fully bound S2 column chain.

    ``size`` is the printed width value and ``depth_size`` the printed depth
    value. They differ only in the rotation-equivalence tests; the default keeps
    the original single square value.
    """
    depth = size if depth_size is None else depth_size
    half = size / 2.0 / MM_PER_PT_1_50
    half_depth = depth / 2.0 / MM_PER_PT_1_50
    outer = 750.0
    x1 = 400.0
    x2 = x1 + 2.0 * half
    y1 = 300.0
    y2 = y1 + 2.0 * half_depth

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 180.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    page.insert_text(
        (60.0, 194.0),
        "Steyptar súlur S1 til S11 eru sýndar á teikningum "
        "21031-TC-902-20100-3-S1-001 til 006.",
        fontsize=9.0,
    )
    page.insert_text((60.0, 210.0), "Steypuhulur:", fontsize=9.0)
    page.insert_text((60.0, 226.0), "Veggir að innanverðu: 30 mm", fontsize=9.0)
    page.insert_text((900.0, 600.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 614.0), number, fontsize=12.0)
    page.insert_text((1100.0, 634.0), "Mælikvarði@A1:", fontsize=8.0)
    page.insert_text((1100.0, 648.0), "1:50", fontsize=12.0)
    page.insert_text((950.0, 780.0), "5000 mm", fontsize=8.0)
    page.insert_text((360.0, 340.0), "S2", fontsize=7.6)

    for a, b in (
        ((x1, y1), (x2, y1)),
        ((x2, y1), (x2, y2)),
        ((x2, y2), (x1, y2)),
        ((x1, y2), (x1, y1)),
    ):
        page.draw_line(a, b, width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0))
    page.draw_line((380.0, 340.0), (x1, y1), width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0))

    def chain(axis: str, low: float, high: float, middle: float, fixed: float) -> None:
        # Segment boundaries: outer / middle / outer. The printed value is the
        # middle segment; the text is centred on each segment.
        boundaries = [
            low - outer / MM_PER_PT_1_50,
            low,
            high,
            high + outer / MM_PER_PT_1_50,
        ]
        values = (str(int(outer)), str(int(middle)), str(int(outer)))
        for value, lo, hi in zip(values, boundaries[:3], boundaries[1:]):
            mid = (lo + hi) / 2.0
            if axis == "x":
                page.insert_text((mid - 8.0, fixed + 4.0), value, fontsize=7.6)
            else:
                page.insert_text((fixed + 4.0, mid + 6.0), value, fontsize=7.6, rotate=90)
        for boundary in boundaries:
            if axis == "x":
                page.draw_line((boundary - 2.0, fixed + 8.0), (boundary + 2.0, fixed + 4.0), width=0.8)
            else:
                page.draw_line((fixed - 6.0, boundary + 2.0), (fixed - 2.0, boundary - 2.0), width=0.8)

    # Horizontal chain below the footprint; vertical chain to its left.
    chain("x", x1, x2, size, fixed=360.0)
    chain("y", y1, y2, depth, fixed=380.0)

    doc.save(str(path))
    doc.close()
    return path


def _plan_and_execute(db, cfg, run_id):
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    execution = run_from_plan(db, plan, collection=collection, graph=graph, snapshot=snapshot)
    persisted = persist_dimension_comparisons(db, run_id, execution)
    return collection, graph, plan, execution, persisted


def test_mark_normalisation_only_changes_the_separator():
    assert normalize_element_mark(" s1-2 ") == "S1.2"
    assert normalize_element_mark("S2") == "S2"
    assert normalize_element_mark("GRID 1-B") == "GRID 1-B"


def test_tagged_chain_requires_all_geometry_links(tmp_path):
    """A chain without a dashed leader is refused, never inferred from proximity."""
    pdf = _tagged_column_pdf(tmp_path / "a.pdf", number="21031-TC-902-20000-1-00-Z99")
    doc = fitz.open(str(pdf))
    page = doc[0]
    # Remove the leader by covering it with the page background: build a fresh
    # copy without the leader is simpler than editing the content stream.
    doc.close()

    # A standalone tag and nearby numbers, with no footprint/leader/ticks, must
    # produce nothing.
    spans = [
        {
            "text": "S2",
            "x0": 100.0,
            "y0": 100.0,
            "x1": 112.0,
            "y1": 110.0,
            "size": 7.6,
            "direction_x": 1.0,
            "direction_y": 0.0,
        },
        {
            "text": "500",
            "x0": 130.0,
            "y0": 100.0,
            "x1": 145.0,
            "y1": 110.0,
            "size": 7.6,
            "direction_x": 1.0,
            "direction_y": 0.0,
        },
    ]
    chains = detect_tagged_dimension_chains(
        page_uid="p",
        spans=spans,
        geometry=(),
        page_width=W,
        page_height=H,
        scale="1:50",
    )
    assert chains == ()


def test_stale_geometry_or_extractor_version_is_refused(tmp_path):
    db, _cfg, _run, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99"
            )
        },
    )
    page_uid = mapping["a.pdf"]
    assert db.get_page_geometry(page_uid)
    db.conn.execute(
        "UPDATE page_geometry SET geometry_version = '0.9.0' WHERE page_uid = ?",
        (page_uid,),
    )
    db.conn.commit()
    assert db.get_page_geometry(page_uid) == ()


def test_rotated_page_preserves_vector_geometry_in_stored_frame(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 200.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    page.draw_line((60.0, 220.0), (300.0, 220.0), width=0.5, color=(0, 0, 0))
    page.set_rotation(90)
    pdf = tmp_path / "rotated.pdf"
    doc.save(str(pdf))
    doc.close()
    doc = fitz.open(str(pdf))
    pe = extract_page(doc, 0)
    doc.close()
    assert pe.rotation == 90
    assert pe.vector_geometry_frame == "cropbox_unrotated"
    assert any(
        abs(g["x0"] - 60.0) < 0.01
        and abs(g["x1"] - 300.0) < 0.01
        and abs(g["y0"] - 220.0) < 0.01
        and abs(g["y1"] - 220.0) < 0.01
        for g in pe.vector_geometry
    )
    assert any("rotated" in warning for warning in pe.warnings)


def test_rectangle_drawn_dashed_footprint_is_preserved_as_edges(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.draw_rect(
        fitz.Rect(100.0, 100.0, 128.35, 128.35),
        width=0.99,
        dashes="[5.669 5.669] 0",
        color=(0, 0, 0),
    )
    pdf = tmp_path / "rect.pdf"
    doc.save(str(pdf))
    doc.close()
    doc = fitz.open(str(pdf))
    pe = extract_page(doc, 0)
    doc.close()
    dashed = [g for g in pe.vector_geometry if g["k"] == "d"]
    assert len(dashed) == 4


def test_wrong_scale_or_missing_leader_is_refused(tmp_path):
    pdf = _tagged_column_pdf(
        tmp_path / "a.pdf", number="21031-TC-902-20000-1-00-Z99"
    )
    doc = fitz.open(str(pdf))
    pe = extract_page(doc, 0)
    doc.close()

    # A 1:50 chain cannot satisfy the 1:100 scale geometry.
    assert (
        detect_tagged_dimension_chains(
            page_uid="p",
            spans=pe.spans,
            geometry=pe.vector_geometry,
            page_width=pe.width_pt,
            page_height=pe.height_pt,
            scale="1:100",
        )
        == ()
    )

    # Remove the dashed leader (the only dashed segment touching the tag).
    without_leader = [
        g
        for g in pe.vector_geometry
        if not (
            g["k"] == "d"
            and min(
                ((g["x0"] - 380.0) ** 2 + (g["y0"] - 340.0) ** 2) ** 0.5,
                ((g["x1"] - 380.0) ** 2 + (g["y1"] - 340.0) ** 2) ** 0.5,
            )
            < 6.0
        )
    ]
    assert (
        detect_tagged_dimension_chains(
            page_uid="p",
            spans=pe.spans,
            geometry=without_leader,
            page_width=pe.width_pt,
            page_height=pe.height_pt,
            scale="1:50",
        )
        == ()
    )


def test_missing_mm_declaration_quarantines_instead_of_guessing(tmp_path):
    pdf = _tagged_column_pdf(tmp_path / "a.pdf", number="21031-TC-902-20000-1-00-Z99")
    doc = fitz.open(str(pdf))
    pe = extract_page(doc, 0)
    doc.close()
    # Drop the printed mm declaration from the evidence.
    spans = [s for s in pe.spans if s.text.strip() != "5000 mm"]
    chains = detect_tagged_dimension_chains(
        page_uid="p",
        spans=spans,
        geometry=pe.vector_geometry,
        page_width=pe.width_pt,
        page_height=pe.height_pt,
        scale="1:50",
    )
    assert len(chains) == 2
    assert all(c.validation_status != "validated" for c in chains)
    assert all(c.unit_basis == "unverified_unit" for c in chains)


def test_two_sheets_with_the_same_explicit_mark_produce_equal_bound_comparisons(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99"
            ),
            "b.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z98"
            ),
        },
    )
    chains = db.conn.execute(
        "SELECT element_mark, property_name, value, validation_status FROM dimension_chains WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    assert len(chains) == 4
    assert {(r["element_mark"], r["property_name"], r["value"]) for r in chains} == {
        ("S2", "cross_section_width", 500.0),
        ("S2", "cross_section_depth", 500.0),
    }
    assert all(r["validation_status"] == "validated" for r in chains)

    edges = db.conn.execute(
        "SELECT edge_type, basis FROM relationship_edges WHERE run_id = ? AND edge_type = 'shared_element_mark'",
        (run_id,),
    ).fetchall()
    assert len(edges) == 1 and edges[0]["basis"] == "element_mark"

    collection, _graph, plan, _execution, persisted = _plan_and_execute(db, cfg, run_id)
    drawing = next(d for d in collection.drawings if d.identity and d.identity.full_identifier.endswith("Z99"))
    bound = [d for d in drawing.comparable_dimensions() if d.element_identifier == "COLUMN TYPE S2"]
    assert {(d.property_name, d.direction, d.value) for d in bound} == {
        ("cross_section_width", "horizontal", 500.0),
        ("cross_section_depth", "vertical", 500.0),
    }
    # The sheet really does carry the shared general note; without the subject
    # scope it would have produced duplicate cover comparisons on this new edge.
    assert [d for d in drawing.dimensions if d.property_name == "concrete_cover"]
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_EQUAL] >= 2
    relationship_requirements = [r for r in plan.requirements if r.scope == "relationship"]
    assert relationship_requirements
    # The shared-mark relationship authorises only the marked column type, never
    # the unrelated concrete-cover note both sheets also carry.
    assert all(
        r.subject_element_identifiers == ("COLUMNTYPES2",)
        for r in relationship_requirements
    )

    # The comparison identity names the engineering subject, not a pairwise count.
    groups = set()
    for row in db.conn.execute(
        "SELECT completeness_json FROM visual_comparisons WHERE run_id = ?",
        (run_id,),
    ):
        completeness = json.loads(row["completeness_json"] or "{}")
        if completeness.get("comparison_group"):
            groups.add(completeness["comparison_group"])
            assert completeness.get("subject_key")
    assert "COLUMN TYPE S2|cross_section_width" in groups
    assert "COLUMN TYPE S2|cross_section_depth" in groups
    assert not any("concrete_cover" in group for group in groups)

    # The shipped review contract carries the new evidence to the UI, not just
    # the internal comparison row.
    contract = build_review_contract(db, run_id)
    s2_items = [
        item
        for item in contract["comparisons"]["items"]
        if item.get("element_identifier") == "COLUMN TYPE S2"
    ]
    assert s2_items
    for item in s2_items:
        assert item["element_type"] == "column"
        assert item["matching_basis"]
        assert item["source_evidence"]["evidence_text"]
        assert item["target_evidence"]["evidence_text"]
        assert item["comparison_group"] in {
            "COLUMN TYPE S2|cross_section_width",
            "COLUMN TYPE S2|cross_section_depth",
        }


def test_a_real_difference_is_a_possible_difference_not_a_defect(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99", size=500
            ),
            "b.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z98", size=550
            ),
        },
    )
    _collection, _graph, _plan, _execution, persisted = _plan_and_execute(db, cfg, run_id)
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_DIFFERENT] >= 2
    rows = db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    differing = [r for r in rows if r["comparison_state"] == CSTATE_COMPARABLE_DIFFERENT]
    assert differing
    for row in differing:
        detail = json.loads(row["deterministic_json"])
        assert detail["element_identifier"] == "COLUMN TYPE S2"
        assert detail["comparison_state"] == CSTATE_COMPARABLE_DIFFERENT
        assert "error" not in detail["reason"].lower()


def test_a_second_run_over_the_same_pdfs_indexes_chains_again(tmp_path):
    """chain_key is run-scoped: re-analysing the same pages must not collide."""
    db, cfg, run1, _ = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99"
            ),
            "b.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z98"
            ),
        },
    )
    first = db.conn.execute(
        "SELECT COUNT(*) n FROM dimension_chains WHERE run_id = ?", (run1,)
    ).fetchone()["n"]
    assert first == 4
    outcome = ProcessingController(db, cfg).start_run(cfg.source_root)
    result = IndexingController(db, cfg).index_run(outcome.run_id)
    assert result.complete and result.failed == 0
    second = db.conn.execute(
        "SELECT COUNT(*) n FROM dimension_chains WHERE run_id = ?",
        (outcome.run_id,),
    ).fetchone()["n"]
    assert second == 4


def test_two_marks_on_the_same_page_pair_keep_two_relationship_edges(tmp_path):
    """Each explicit mark has its own edge identity; one cannot shadow another."""
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99"
            ),
            "b.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z98"
            ),
        },
    )
    now = "2026-01-01T00:00:00+00:00"
    for rel in ("a.pdf", "b.pdf"):
        page_uid = mapping[rel]
        db.conn.execute(
            """
            INSERT INTO dimension_chains
                (chain_key, run_id, page_uid, element_mark, element_type,
                 property_name, direction, value, unit, unit_basis, scale,
                 footprint_json, chain_json, leader_json, tag_bbox_json,
                 evidence_text, validation_status, validation_note,
                 extractor_version, created_at)
            VALUES (?, ?, ?, 'S3', 'column', 'cross_section_width', 'horizontal',
                    300, 'mm', 'printed_mm_declaration', '1:50', '[]', ?,
                        '[]', '[]', 'S3 width chain', 'validated', '', ?, ?)
            """,
            (
                f"test-s3-{page_uid}",
                run_id,
                page_uid,
                _current_chain_payload(),
                TAGGED_DIMENSION_EXTRACTOR_VERSION,
                now,
            ),
        )
    db.conn.commit()
    result = reconcile(db, IndexStore(db), run_id)
    assert result["shared_element_edges"] == 2
    rows = db.conn.execute(
        "SELECT evidence_json FROM relationship_edges "
        "WHERE run_id = ? AND edge_type = 'shared_element_mark'",
        (run_id,),
    ).fetchall()
    marks = {json.loads(row["evidence_json"])["element_mark"] for row in rows}
    assert marks == {"S2", "S3"}
    assert len(rows) == 2


def test_quarantined_chain_question_uses_the_real_reason(tmp_path):
    db, _cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number="21031-TC-902-20000-1-00-Z99"
            )
        },
    )
    db.conn.execute(
        "UPDATE dimension_chains SET validation_status = ?, validation_note = ?",
        (VALID_QUARANTINED, "no printed mm declaration"),
    )
    db.conn.commit()
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    questions = [
        q for q in plan.questions if q["origin"] == "dimensions_not_comparable"
    ]
    assert questions
    assert any("quarantined" in q["statement"] for q in questions)
    assert any("no printed mm declaration" in q["why_insufficient"] for q in questions)


def test_same_page_disagreement_is_preserved_but_quarantined():
    """Two different S2 widths on one sheet must never be silently compared."""
    base = {
        "footprint_json": json.dumps([400.0, 300.0, 428.35, 328.35]),
        "chain_json": _current_chain_payload(
            boundaries=[357.48, 400.0, 428.35, 470.87],
            dimension_line=366.0,
            orientation="H",
        ),
        "leader_json": json.dumps([380.0, 340.0, 400.0, 300.0]),
        "tag_bbox_json": json.dumps([360.0, 332.0, 376.0, 344.0]),
        "element_mark": "S2",
        "element_type": "column",
        "property_name": "cross_section_width",
        "direction": "horizontal",
        "unit": "mm",
        "unit_basis": "printed_mm_declaration",
        "scale": "1:50",
        "evidence_text": "S2 width chain",
        "validation_status": "validated",
        "validation_note": "",
        "extractor_version": TAGGED_DIMENSION_EXTRACTOR_VERSION,
    }
    rows = [
        {**base, "value": 500.0},
        {**base, "value": 550.0, "footprint_json": json.dumps([400.0, 300.0, 431.2, 328.35])},
        # An older extractor's row must never be reinterpreted by the adapter.
        {**base, "value": 600.0, "extractor_version": "0.9.0"},
    ]

    class _Cur:
        def __init__(self, values):
            self._values = values

        def fetchall(self):
            return self._values

        def fetchone(self):
            return self._values[0] if self._values else None

    class _Conn:
        def execute(self, sql, params=()):
            if "FROM pages" in sql:
                return _Cur([{"width_pt": W, "height_pt": H}])
            if "FROM dimension_chains" in sql:
                return _Cur(rows)
            return _Cur([])

    class _DB:
        conn = _Conn()

    observations = skill_dimension.extract_native_dimensions(
        _DB(), "run", "page", "21031-TC-902-20000-1-00-Z99"
    )
    chains = [o for o in observations if o.basis == DIM_BASIS_NATIVE_TAGGED_CHAIN]
    assert len(chains) == 2
    assert sorted(o.value for o in chains) == [500.0, 550.0]
    assert all(o.validation_status == VALID_QUARANTINED for o in chains)
    assert all("disagree" in (o.validation_note or "") for o in chains)


@pytest.mark.skipif(not SLN21.exists(), reason="external SLN21 acceptance collection not present")
def test_real_sln21_s2_chains_are_bound_on_the_actual_drawings():
    """Authentic source evidence: three framing plans, four S2 500x500 chains."""
    expected = {
        "21031-TC-902-20000-1-00-A41": 2,
        "21031-TC-902-20000-1-00-A43": 1,
        "21031-TC-902-20000-1-00-B41": 1,
    }
    found: dict[str, list] = {}
    for drawing in expected:
        doc = fitz.open(str(SLN21 / f"{drawing}.pdf"))
        pe = extract_page(doc, 0)
        doc.close()
        chains = detect_tagged_dimension_chains(
            page_uid=drawing,
            spans=pe.spans,
            geometry=pe.vector_geometry,
            page_width=pe.width_pt,
            page_height=pe.height_pt,
            scale="1:50",
        )
        found[drawing] = list(chains)
    counts = {drawing: len(chains) // 2 for drawing, chains in found.items()}
    assert counts == expected
    for chains in found.values():
        for chain in chains:
            assert chain.element_mark == "S2"
            assert chain.value == 500.0
            assert chain.validation_status == "validated"
            assert chain.property_name in {
                "cross_section_width",
                "cross_section_depth",
            }


@pytest.mark.skipif(not SLN21.exists(), reason="external SLN21 acceptance collection not present")
def test_real_sln21_full_collection_has_no_other_tagged_chains():
    """The 116-sheet real set yields only the four authentic S2 occurrences."""
    found = []
    for pdf in sorted(SLN21.glob("*.pdf")):
        doc = fitz.open(str(pdf))
        pe = extract_page(doc, 0)
        text = " ".join(s.text for s in pe.spans)
        doc.close()
        scale_match = re.search(r"1\s*:\s*(\d+)", text)
        if not scale_match:
            continue
        for chain in detect_tagged_dimension_chains(
            page_uid=pdf.stem,
            spans=pe.spans,
            geometry=pe.vector_geometry,
            page_width=pe.width_pt,
            page_height=pe.height_pt,
            scale=f"1:{scale_match.group(1)}",
        ):
            found.append((pdf.stem, chain.element_mark, chain.value))
    assert sorted(found) == sorted(
        [
            ("21031-TC-902-20000-1-00-A41", "S2", 500.0),
            ("21031-TC-902-20000-1-00-A41", "S2", 500.0),
            ("21031-TC-902-20000-1-00-A41", "S2", 500.0),
            ("21031-TC-902-20000-1-00-A41", "S2", 500.0),
            ("21031-TC-902-20000-1-00-A43", "S2", 500.0),
            ("21031-TC-902-20000-1-00-A43", "S2", 500.0),
            ("21031-TC-902-20000-1-00-B41", "S2", 500.0),
            ("21031-TC-902-20000-1-00-B41", "S2", 500.0),
        ]
    )
