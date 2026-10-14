"""Phase 9C/9D — deterministic Skill Router contract and controller integration."""

from __future__ import annotations

import json

from bim_engine.config import Config
from bim_engine.constants import (
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.skill_router import (
    ROUTE_SCOPE_PAGE,
    ROUTE_SCOPE_RELATIONSHIP,
    SKIP_INSUFFICIENT_CONTEXT,
    SKIP_NOT_APPLICABLE,
    SKIP_PREREQUISITE_UNMET,
    SkillRouter,
)
from bim_engine.skills import SkillContext, default_registry
from bim_engine.storage import Database
from bim_engine.visual_controller import VisualController
from tests._seed import seed_run, span

W, H = 1191.0, 842.0


class _FakeGraph:
    """A minimal candidate-pair provider for router unit tests."""

    def __init__(self, pairs):
        self._pairs = tuple(sorted(tuple(sorted(p)) for p in pairs))

    def candidate_pairs(self):
        return self._pairs


def _dim_ctx(page_uid: str, *, tokens: int = 2) -> SkillContext:
    return SkillContext(
        page_uid=page_uid, dimension_token_count=tokens,
        comparable_dimension_count=tokens, relationship_edge_count=1,
    )


def test_router_selects_applicable_skills_with_reasons():
    router = SkillRouter(default_registry())
    plan = router.route("r1", [_dim_ctx("p1")])
    selected = {d.skill_id for d in plan.selected if d.scope == ROUTE_SCOPE_PAGE}
    assert selected == {SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION}
    for d in plan.selected:
        assert d.reason and d.dedupe_key and d.context_digest
        assert d.skipped_reason is None


def test_router_records_inapplicable_skills_for_audit():
    router = SkillRouter(default_registry())
    plan = router.route("r1", [SkillContext(page_uid="empty")])
    assert plan.selected == ()
    skipped = {d.skill_id: d for d in plan.skipped}
    assert set(skipped) == {SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION}
    assert all(d.skipped_reason == SKIP_NOT_APPLICABLE for d in plan.skipped)


def test_router_is_deterministic_and_dedupe_keys_are_stable():
    router = SkillRouter(default_registry())
    a = router.route("r1", [_dim_ctx("p2"), _dim_ctx("p1")])
    b = router.route("r1", [_dim_ctx("p1"), _dim_ctx("p2")])
    assert [d.to_dict() for d in a.decisions] == [d.to_dict() for d in b.decisions]
    keys = [d.dedupe_key for d in a.decisions]
    assert len(keys) == len(set(keys))


def test_router_handles_insufficient_context_honestly():
    router = SkillRouter(default_registry())
    plan = router.route("r1", [SkillContext(page_uid="")])
    assert plan.selected == ()
    assert all(d.skipped_reason == SKIP_INSUFFICIENT_CONTEXT for d in plan.skipped)
    assert all("page_uid" in d.missing_context for d in plan.skipped)


def test_router_reports_unmet_prerequisite():
    router = SkillRouter(
        default_registry(),
        prerequisites={SKILL_DIMENSION_CONSISTENCY: ("does_not_exist",)},
    )
    plan = router.route("r1", [_dim_ctx("p1")])
    dim = next(
        d for d in plan.decisions
        if d.skill_id == SKILL_DIMENSION_CONSISTENCY and d.scope == ROUTE_SCOPE_PAGE
    )
    assert not dim.selected
    assert dim.skipped_reason == SKIP_PREREQUISITE_UNMET
    assert "does_not_exist" in dim.missing_context
    # the evidence skill itself has no prerequisite and remains selected
    ev = next(
        d for d in plan.decisions
        if d.skill_id == SKILL_EVIDENCE_VALIDATION and d.scope == ROUTE_SCOPE_PAGE
    )
    assert ev.selected


def test_router_dedupes_duplicate_page_contexts_and_is_order_independent():
    """Regression: duplicate page contexts must not duplicate or reorder decisions."""
    router = SkillRouter(default_registry())
    rich = SkillContext(
        page_uid="p1", dimension_token_count=2, comparable_dimension_count=2,
        relationship_edge_count=1,
    )
    poor = SkillContext(page_uid="p1", dimension_token_count=0)
    forward = router.route("r1", [rich, poor])
    reverse = router.route("r1", [poor, rich])
    assert [d.to_dict() for d in forward.decisions] == [d.to_dict() for d in reverse.decisions]
    keys = [d.dedupe_key for d in forward.decisions]
    assert len(keys) == len(set(keys))
    # exactly one page decision per skill for the single page (2 shipped skills)
    assert len([d for d in forward.decisions if d.scope == ROUTE_SCOPE_PAGE]) == 2


def test_relationship_scope_respects_prerequisites():
    """Regression: a relationship decision must not bypass prerequisite gating."""
    router = SkillRouter(
        default_registry(),
        prerequisites={SKILL_DIMENSION_CONSISTENCY: ("does_not_exist",)},
    )
    graph = _FakeGraph([("p1", "p2")])
    plan = router.route("r1", [_dim_ctx("p1"), _dim_ctx("p2")], graph=graph)
    assert plan.selected_relationships(SKILL_DIMENSION_CONSISTENCY) == ()
    dim = [
        d for d in plan.decisions
        if d.skill_id == SKILL_DIMENSION_CONSISTENCY and d.scope == ROUTE_SCOPE_PAGE
    ]
    assert dim and all(d.skipped_reason == SKIP_PREREQUISITE_UNMET for d in dim)


def test_record_skill_run_once_is_idempotent_per_version(tmp_path):
    """Regression: audit rows are idempotent per (skill_id, skill_version)."""
    db, cfg, run_id, mapping = _seed(tmp_path)
    controller = VisualController(db, cfg)
    vrid, _tasks, _est = controller.plan(run_id, phase="discovery", skills_enabled=True)
    for version in ("2.0.0", "1.0.0", "2.0.0"):
        controller._record_skill_run_once(
            vrid, run_id, skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version=version
        )
    rows = db.conn.execute(
        "SELECT skill_version FROM visual_skill_runs WHERE visual_run_id = ? AND skill_id = ?",
        (vrid, SKILL_DIMENSION_CONSISTENCY),
    ).fetchall()
    assert sorted(r["skill_version"] for r in rows) == ["1.0.0", "2.0.0"]


def test_router_schedules_relationship_scope_for_related_pairs():
    router = SkillRouter(default_registry())
    graph = _FakeGraph([("p1", "p2"), ("p1", "p9")])  # p9 has no context -> dropped
    plan = router.route(
        "r1", [_dim_ctx("p1"), _dim_ctx("p2")], graph=graph
    )
    rels = plan.selected_relationships(SKILL_DIMENSION_CONSISTENCY)
    assert len(rels) == 1
    assert {rels[0].page_uid, rels[0].target_page_uid} == {"p1", "p2"}
    assert rels[0].scope == ROUTE_SCOPE_RELATIONSHIP
    assert rels[0].reason


def test_router_does_not_silently_truncate_candidate_pairs():
    """Regression: every evidence-bounded pair is scheduled, with no implicit cap.

    450 fully-connected drawings yield 101_025 candidate pairs, above the
    historical implicit 100_000 cap. A reintroduced silent cap must fail here.
    """
    pages = [f"p{i}" for i in range(450)]
    pairs = [(a, b) for i, a in enumerate(pages) for b in pages[i + 1:]]
    assert len(pairs) > 100_000
    graph = _FakeGraph(pairs)
    plan = SkillRouter(default_registry()).route(
        "r1", [_dim_ctx(p) for p in pages], graph=graph
    )
    rels = plan.selected_relationships(SKILL_DIMENSION_CONSISTENCY)
    assert len(rels) == len(pairs)
    # A deliberate, explicit cap is still honoured when a caller asks for one.
    capped = SkillRouter(default_registry())._relationship_decisions(
        "r1", {p: _dim_ctx(p) for p in pages}, graph, max_pairs=3
    )
    assert len(capped) == 3


# ---------------------------------------------------------------------------
# Controller integration (Phase 9D): the plan is scheduled and audited
# ---------------------------------------------------------------------------


def _axes_spans() -> list[dict]:
    s = []
    for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
        s.append(span(label, x, 84.0, x + 8.0, 99.0, 11.0))
    for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
        s.append(span(label, 58.0, y, 64.0, y + 15.0, 11.0))
    return s


def _dim_span(value: str, cx: float) -> dict:
    w = max(20.0, len(value) * 4.5)
    return span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0, block_no=3, line_no=0, span_no=0)


def _seed(tmp_path):
    db = Database(tmp_path / "data" / "b.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7200", 297.0), _dim_span("5400", 537.0)]},
        {"rel_path": "b.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7500", 297.0), _dim_span("5400", 537.0)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-router", source_root=str(tmp_path / "src"))
    for rel, puid in mapping.items():
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, rel, rel, rel, "test", "agreement", "Grunnmynd", "1:50",
             0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    nodes = {}
    for rel, puid in mapping.items():
        cur = db.conn.execute(
            "INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label) "
            "VALUES (?,?,?,?,?)", (run_id, "page", rel, puid, rel),
        )
        nodes[rel] = int(cur.lastrowid)
    db.conn.execute(
        "INSERT INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id, "
        "basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
        (run_id, "drawing_mentions_drawing", nodes["a.pdf"], nodes["b.pdf"], "direct", 0.9, "e-ab"),
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=tmp_path / "src")
    return db, cfg, run_id, mapping


def test_controller_records_routing_audit(tmp_path):
    db, cfg, run_id, mapping = _seed(tmp_path)
    controller = VisualController(db, cfg)
    vrid, _tasks, _est = controller.plan(run_id, phase="discovery", skills_enabled=True)
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)

    row = db.conn.execute(
        "SELECT detail_json FROM visual_skill_runs WHERE visual_run_id = ? AND skill_id = ?",
        (vrid, SKILL_DIMENSION_CONSISTENCY),
    ).fetchone()
    assert row is not None
    detail = json.loads(row["detail_json"])
    assert "routing" in detail
    routing = detail["routing"]
    assert routing["by_skill"][SKILL_DIMENSION_CONSISTENCY]["selected"] >= 1
    # both related pages carry comparable native dimensions, so exactly one
    # targeted relationship comparison is scheduled
    assert detail["relationship_targets"] == 1
    # the qualified GT-2 conflict is unaffected by routing
    conflicts = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()["n"]
    assert conflicts == 1


def test_controller_compared_pairs_match_resolved_graph_pairs(tmp_path):
    """Guard: the controller's comparison set equals the graph's resolved pairs.

    The controller derives its comparison set from raw relationship edges while
    the audit and the offline qualification use
    ``CrossDrawingGraph.resolved_page_pairs()``. On a reconciled database these
    must coincide; this test fails if a future change makes an *unresolved* edge
    point at a real page and silently widen the compared set.
    """
    from bim_engine.cross_drawing import build_cross_drawing_graph
    from bim_engine.indexing import IndexingController
    from tests._seed import callout_spans, title_block_spans

    a_id = "77031-TC-902-20000-1-00-A41"
    d_id = "77031-TC-902-20100-3-00-001"
    absent = "77031-TC-902-20200-3-20-001"
    db = Database(tmp_path / "guard" / "b.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "spans": title_block_spans(a_id) + callout_spans(d_id, "1")},
        {"rel_path": "b.pdf", "spans": title_block_spans(d_id)},
        {"rel_path": "c.pdf",
         "spans": title_block_spans("77031-TC-902-20000-1-00-B42") + callout_spans(absent, "3")},
    ]
    run_id, _mapping = seed_run(db, pages, run_id="guard")
    cfg = Config(data_dir=tmp_path / "guard", source_root=None)
    IndexingController(db, cfg).index_run(run_id)
    graph = build_cross_drawing_graph(db, run_id)
    controller = VisualController(db, cfg)
    assert graph.missing_references  # the absent callout is surfaced honestly
    assert controller._connected_page_pairs(run_id) == graph.resolved_page_pairs()
