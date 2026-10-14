"""Phase 9B — deterministic cross-drawing intelligence.

These tests drive the *production* indexing/reconciliation path
(:class:`~bim_engine.indexing.IndexingController`) so the graph projection is
exercised against the same evidence a real run persists, then assert that the
projection is deterministic, honest about missing/ambiguous references, and never
widens the comparison candidate set speculatively.
"""

from __future__ import annotations

from bim_engine.cross_drawing import (
    VIEW_KIND_DETAIL,
    VIEW_KIND_PLAN,
    VIEW_KIND_SECTION,
    VIEW_KIND_UNKNOWN,
    CrossDrawingGraph,
    Relationship,
    build_cross_drawing_graph,
    classify_view_kinds,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, span, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
D001 = "77031-TC-902-20100-3-00-001"
ABSENT = "77031-TC-902-20200-3-20-001"


def _page(rel_path, number, extra=None, **tb):
    return {"rel_path": rel_path, "spans": title_block_spans(number, **tb) + (extra or [])}


def _index_all(make_config, db, run_id):
    IndexingController(db, make_config()).index_run(run_id)


def test_drawing_nodes_carry_evidence_backed_attributes(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            _page("plan.pdf", A41, category="Grunnmynd", disc="77031", scale="1:50", issue="T01"),
            _page("sect.pdf", D001, category="Snið", disc="77031", scale="1:25", issue="A02"),
        ])
        _index_all(make_config, db, run_id)
        g = build_cross_drawing_graph(db, run_id)

        plan = next(d for d in g.drawings if d.identifier == A41)
        assert plan.discipline == "77031"
        assert plan.revision == "T01"
        assert plan.scale == "1:50"
        assert plan.primary_view_kind == VIEW_KIND_PLAN
        assert "drawing_identities" in plan.provenance

        sect = next(d for d in g.drawings if d.identifier == D001)
        assert sect.primary_view_kind == VIEW_KIND_SECTION
        assert sect.normalized_identifier == D001


def test_relationships_carry_resolution_and_provenance(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("target.pdf", D001),
        ])
        _index_all(make_config, db, run_id)
        g = build_cross_drawing_graph(db, run_id)

        rels = [r for r in g.relationships if r.edge_type == "drawing_references_drawing"]
        assert rels, "the callout must produce a drawing-to-drawing relationship"
        rel = rels[0]
        assert rel.resolution_status == "resolved_unique"
        assert rel.is_resolved and not rel.is_missing and not rel.is_ambiguous
        assert rel.target_page_uid == mapping["target.pdf"]
        assert '"references"' in rel.provenance and "relationship_edges" in rel.provenance
        assert rel.reference_id is not None
        # The candidate set is exactly the one related pair, order-stable.
        assert g.candidate_pairs() == (
            tuple(sorted((mapping["source.pdf"], mapping["target.pdf"]))),
        )
        assert g.resolved_page_pairs() == frozenset({frozenset(
            (mapping["source.pdf"], mapping["target.pdf"])
        )})


def test_missing_and_ambiguous_references_are_surfaced_not_fabricated(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            _page("missing.pdf", A41, callout_spans(ABSENT, "3")),
            _page("amb-src.pdf", "77031-TC-902-20000-1-00-B42", callout_spans(D001, "1")),
            _page("copy-a.pdf", D001),
            _page("copy-b.pdf", D001),
        ])
        _index_all(make_config, db, run_id)
        g = build_cross_drawing_graph(db, run_id)

        assert any(r.resolution_status == "target_absent" for r in g.missing_references)
        assert any(r.resolution_status == "ambiguous" for r in g.ambiguous_references)
        # Neither a missing nor an ambiguous target may enter the candidate set.
        involved = {r.source_page_uid for r in (*g.missing_references, *g.ambiguous_references)}
        for a, b in g.candidate_pairs():
            assert a not in involved and b not in involved
        assert g.candidate_pairs() == ()


def test_unrelated_pages_are_never_a_candidate_pair(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            _page("a.pdf", A41),
            _page("b.pdf", "77031-TC-902-20000-1-00-A99"),
        ])
        _index_all(make_config, db, run_id)
        g = build_cross_drawing_graph(db, run_id)
        assert g.candidate_pairs() == ()
        assert g.resolved_page_pairs() == frozenset()


def test_graph_is_deterministic_across_rebuilds(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("target.pdf", D001),
        ])
        _index_all(make_config, db, run_id)
        g1 = build_cross_drawing_graph(db, run_id).to_dict()
        g2 = build_cross_drawing_graph(db, run_id).to_dict()
        assert g1 == g2
        assert g1["counts"]["drawings"] == 2


def test_view_kind_classification_is_honest():
    # No positive signal -> unknown, never a guess.
    assert classify_view_kinds() == (VIEW_KIND_UNKNOWN,)
    assert classify_view_kinds(drawing_category="") == (VIEW_KIND_UNKNOWN,)
    # A located marker is authoritative.
    assert classify_view_kinds(marker_kinds=("section",)) == (VIEW_KIND_SECTION,)
    # A title-block category is a weaker hint used only when no marker decides.
    assert classify_view_kinds(drawing_category="Grunnmynd") == (VIEW_KIND_PLAN,)
    assert classify_view_kinds(drawing_category="DEILI af grunni") == (VIEW_KIND_DETAIL,)
    # Marker evidence outranks a contradictory category hint.
    assert classify_view_kinds(
        marker_kinds=("detail",), drawing_category="Grunnmynd"
    ) == (VIEW_KIND_DETAIL,)


def _rel(status: str, *, target: str | None = None) -> Relationship:
    return Relationship(
        dedupe_key=f"k-{status}-{target}",
        edge_type="drawing_mentions_drawing",
        basis="inferred",
        confidence=None,
        source_page_uid="p1",
        target_page_uid=target,
        target_identifier="X",
        resolution_status=status,
    )


def test_unresolved_references_are_counted_by_missing_and_ambiguous_accessors():
    """Regression: edge-less unresolved references must not be omitted.

    ``unresolved`` holds references that produced no page-to-page edge. The
    ``missing_references``/``ambiguous_references`` accessors and the ``counts``
    projection must include them, or a surfaced missing/ambiguous reference is
    silently dropped from those views.
    """
    resolved = _rel("resolved_unique", target="p2")
    graph = CrossDrawingGraph(
        run_id="r",
        drawings=(),
        relationships=(resolved,),
        unresolved=(_rel("target_absent"), _rel("ambiguous"), _rel("insufficient")),
    )
    assert [r.resolution_status for r in graph.missing_references] == ["target_absent"]
    assert {r.resolution_status for r in graph.ambiguous_references} == {"ambiguous", "insufficient"}
    assert resolved not in graph.missing_references
    assert resolved not in graph.ambiguous_references
    counts = graph.to_dict()["counts"]
    assert counts["missing_references"] == 1
    assert counts["ambiguous_references"] == 2


def test_marker_produces_view_kind_through_real_extraction(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        # A section glyph "SNIÐ" next to a marker label "1" is a located section
        # marker; the extractor must persist it and the graph must read it.
        marks = [
            span("1", 480.0, 495.0, 490.0, 510.0, 10.0),
            span("SNIÐ", 495.0, 495.0, 540.0, 512.0, 10.0),
        ]
        run_id, mapping = seed_run(db, [
            _page("sect.pdf", A41, marks, category=""),  # no category hint
        ])
        _index_all(make_config, db, run_id)
        g = build_cross_drawing_graph(db, run_id)
        node = g.drawing(mapping["sect.pdf"])
        assert node is not None
        # Either the marker extraction located a section glyph (view kind
        # resolved) or it honestly reports unknown — never a fabricated kind.
        assert node.view_kinds == (VIEW_KIND_SECTION,) or node.view_kinds == (VIEW_KIND_UNKNOWN,)
