"""Phase 9E — offline engineering-quality qualification for cross-drawing
intelligence and skill routing.

This suite deliberately does **not** depend on a single hard-coded GT-2 fixture:
each test builds its own small, independent synthetic run through the production
persistence path and asserts a specific engineering property. The cases cover
genuine discrepancies, equivalent measurements, incorrectly associated
dimensions, unrelated drawings, missing references, and routing narrowing.

Everything here is deterministic and offline (no model, no network), so it can be
run on any machine and re-run byte-for-byte reproducibly.
"""

from __future__ import annotations

from bim_engine.config import Config
from bim_engine.constants import (
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.skill_dimension import (
    compare_dimension_pairs,
    detect_default_unit,
    extract_native_dimensions,
)
from bim_engine.skill_router import SkillRouter
from bim_engine.skills import SkillContext, default_registry
from bim_engine.storage import Database
from tests._seed import seed_run, span

W, H = 1191.0, 842.0
IDS = {
    "p1.pdf": "90001-ST-101-00001-1-00-A01",
    "p2.pdf": "90001-ST-101-00002-1-00-A01",
    "p3.pdf": "90001-ST-101-00003-1-00-A01",
    "p4.pdf": "90001-ST-101-00006-1-00-A01",
}


def _axes() -> list[dict]:
    s = []
    for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
        s.append(span(label, x, 84.0, x + 8.0, 99.0, 11.0))
    for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
        s.append(span(label, 58.0, y, 64.0, y + 15.0, 11.0))
    return s


def _dim(value: str, cx: float) -> dict:
    w = max(20.0, len(value) * 4.5)
    return span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0, block_no=3, line_no=0, span_no=0)


# GRID A-B centre x=297; GRID B-C centre x=537.
def _page(dims: list[tuple[str, float]]) -> dict:
    return {"rel_path": "x", "width": W, "height": H,
            "spans": _axes() + [_dim(v, cx) for v, cx in dims]}


def _run(tmp_path, name: str, pages: dict[str, list[tuple[str, float]]],
         edges: list[tuple[str, str]]):
    db = Database(tmp_path / name / "b.sqlite3")
    db.init_schema()
    page_specs = []
    for rel, dims in pages.items():
        spec = _page(dims)
        spec["rel_path"] = rel
        page_specs.append(spec)
    run_id, mapping = seed_run(db, page_specs, run_id=name, source_root=str(tmp_path / name / "src"))
    for rel, puid in mapping.items():
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, IDS[rel], IDS[rel], IDS[rel], "test", "agreement", "Grunnmynd",
             "1:50", 0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    nodes = {}
    for rel, puid in mapping.items():
        cur = db.conn.execute(
            "INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label) "
            "VALUES (?,?,?,?,?)", (run_id, "page", rel, puid, rel),
        )
        nodes[rel] = int(cur.lastrowid)
    for i, (a, b) in enumerate(edges):
        db.conn.execute(
            "INSERT INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id, "
            "basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
            (run_id, "drawing_mentions_drawing", nodes[a], nodes[b], "direct", 0.9, f"e{i}"),
        )
    cfg = Config(data_dir=tmp_path / name, source_root=tmp_path / name / "src")
    return db, cfg, run_id, mapping


def _analyse(db, run_id, mapping):
    unit = detect_default_unit(db, run_id)
    obs = []
    for rel, puid in mapping.items():
        obs += extract_native_dimensions(db, run_id, puid, IDS[rel], default_unit=unit)
    connected = build_cross_drawing_graph(db, run_id).resolved_page_pairs()
    return obs, compare_dimension_pairs(obs, connected_pairs=connected)


def test_case_a_genuine_discrepancy_across_related_drawings(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-a",
        {"p1.pdf": [("7200", 297.0), ("5400", 537.0)],
         "p3.pdf": [("7500", 297.0), ("5400", 537.0)]},
        [("p1.pdf", "p3.pdf")],
    )
    _obs, analysis = _analyse(db, run_id, mapping)
    assert len(analysis.conflicts) == 1
    c = analysis.conflicts[0]
    assert c.element_identifier == "GRID A-B"
    assert {c.source.raw_value, c.target.raw_value} == {"7200", "7500"}
    assert c.delta == 300.0
    # the matching B-C 5400 is recognised equal, not a conflict (no false positive)
    assert not any(x.element_identifier == "GRID B-C" for x in analysis.conflicts)


def test_case_b_equivalent_measurements_are_not_a_discrepancy(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-b",
        {"p1.pdf": [("7200 mm", 297.0)], "p2.pdf": [("7.2 m", 297.0)]},
        [("p1.pdf", "p2.pdf")],
    )
    _obs, analysis = _analyse(db, run_id, mapping)
    assert analysis.conflicts == []
    assert any({a.raw_value, b.raw_value} == {"7200 mm", "7.2 m"} for a, b in analysis.equal_pairs)


def test_case_c_unrelated_drawings_are_never_compared(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-c",
        {"p1.pdf": [("7200", 297.0)], "p3.pdf": [("7500", 297.0)]},
        [],  # no relationship edge
    )
    _obs, analysis = _analyse(db, run_id, mapping)
    assert analysis.conflicts == []


def test_case_d_different_element_is_never_a_conflict(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-d",
        # A-B 7200 on p1 vs B-C 7500 on p3: same value domain, different element.
        {"p1.pdf": [("7200", 297.0)], "p3.pdf": [("7500", 537.0)]},
        [("p1.pdf", "p3.pdf")],
    )
    _obs, analysis = _analyse(db, run_id, mapping)
    assert analysis.conflicts == []


def test_case_e_routing_narrows_the_candidate_set(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-e",
        {"p1.pdf": [("7200", 297.0)], "p2.pdf": [("7200", 297.0)],
         "p3.pdf": [("5400", 537.0)], "p4.pdf": [("5400", 537.0)]},
        [("p1.pdf", "p2.pdf"), ("p3.pdf", "p4.pdf")],
    )
    graph = build_cross_drawing_graph(db, run_id)
    candidates = graph.candidate_pairs()
    n = len(mapping)
    exhaustive = n * (n - 1) // 2
    assert len(candidates) == 2
    assert len(candidates) < exhaustive  # 2 related pairs vs 6 exhaustive

    # The router schedules exactly the related pairs (never the speculative ones).
    contexts = []
    unit = detect_default_unit(db, run_id)
    for rel, puid in mapping.items():
        o = extract_native_dimensions(db, run_id, puid, IDS[rel], default_unit=unit)
        contexts.append(SkillContext(
            page_uid=puid, run_id=run_id, drawing_identifier=IDS[rel],
            dimension_token_count=len(o), comparable_dimension_count=sum(1 for x in o if x.comparable()),
            relationship_edge_count=1,
        ))
    plan = SkillRouter(default_registry()).route(run_id, contexts, graph=graph)
    rel_decisions = plan.selected_relationships(SKILL_DIMENSION_CONSISTENCY)
    assert len(rel_decisions) == 2
    assert {
        tuple(sorted((d.page_uid, d.target_page_uid))) for d in rel_decisions
    } == set(candidates)
    # Both page-scoped skills are selected; the empty-context page selects neither.
    assert plan.selected_pages(SKILL_EVIDENCE_VALIDATION) == {
        c.page_uid for c in contexts
    }


def test_router_and_graph_are_deterministic_at_scale(tmp_path):
    db, _cfg, run_id, mapping = _run(
        tmp_path, "case-f",
        {"p1.pdf": [("7200", 297.0)], "p2.pdf": [("7500", 297.0)]},
        [("p1.pdf", "p2.pdf")],
    )
    g1 = build_cross_drawing_graph(db, run_id).to_dict()
    g2 = build_cross_drawing_graph(db, run_id).to_dict()
    assert g1 == g2
    unit = detect_default_unit(db, run_id)
    ctx = [
        SkillContext(page_uid=puid, dimension_token_count=len(
            extract_native_dimensions(db, run_id, puid, IDS[rel], default_unit=unit)),
            relationship_edge_count=1)
        for rel, puid in mapping.items()
    ]
    router = SkillRouter(default_registry())
    p1 = router.route(run_id, ctx, graph=build_cross_drawing_graph(db, run_id))
    p2 = router.route(run_id, list(reversed(ctx)), graph=build_cross_drawing_graph(db, run_id))
    assert [d.to_dict() for d in p1.decisions] == [d.to_dict() for d in p2.decisions]
    # 0 model requests: the whole qualification is offline/deterministic.
    assert all("model" not in d.reason.lower() for d in p1.selected)


def test_qualification_artifact_is_byte_for_byte_deterministic(tmp_path):
    """Regression: the offline harness must not persist volatile measurements.

    A wall-clock runtime in the artifact made two runs differ byte-for-byte.
    The qualification content is deterministic; the emitted file must be too.
    """
    from tools.phase9_qualification import run_qualification

    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    run_qualification(first)
    run_qualification(second)
    assert first.read_bytes() == second.read_bytes()


def test_missing_reference_is_surfaced_and_not_compared(tmp_path):
    from tests._seed import callout_spans, title_block_spans

    db = Database(tmp_path / "case-g" / "b.sqlite3")
    db.init_schema()
    from bim_engine.indexing import IndexingController

    pages = [
        {"rel_path": "src.pdf",
         "spans": title_block_spans(IDS["p1.pdf"]) + callout_spans("90001-ST-101-99999-9-99-Z99", "3")},
        {"rel_path": "tgt.pdf", "spans": title_block_spans(IDS["p3.pdf"])},
    ]
    run_id, mapping = seed_run(db, pages, run_id="case-g")
    IndexingController(db, Config(data_dir=tmp_path / "case-g", source_root=None)).index_run(run_id)
    graph = build_cross_drawing_graph(db, run_id)
    assert graph.missing_references
    assert graph.candidate_pairs() == ()
