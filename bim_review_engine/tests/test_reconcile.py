"""Tests for cross-drawing reference resolution and graph construction."""

from __future__ import annotations

from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.reconcile import graph_signature
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
D001 = "77031-TC-902-20100-3-00-001"


def _page(rel_path, number, extra=None):
    return {"rel_path": rel_path, "spans": title_block_spans(number) + (extra or [])}


def _index_all(make_config, db, run_id):
    ctrl = IndexingController(db, make_config())
    ctrl.index_run(run_id)
    return ctrl


def _index_one(ctrl, store, run_id, puid):
    store.claim_page(run_id, puid)
    ctrl.index_page(run_id, puid)
    store.mark_indexed(run_id, puid, INDEX_RULE_VERSION, {})


def _statuses(store, run_id):
    return {r["normalized_identifier"]: r["resolution_status"] for r in store.iter_references(run_id) if r["reference_type"] != "title_block_identity"}


def test_unique_and_self_and_absent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1") + callout_spans(A41, "9", marker_x=400, marker_y=700)),
            _page("target.pdf", D001),
        ])
        ctrl = _index_all(make_config, db, run_id)
        store = IndexStore(db)
        st = _statuses(store, run_id)
        assert st[D001] == "resolved_unique"
        assert st[A41] == "resolved_self"
        # a reference to a drawing not in the collection
        run2, m2 = seed_run(db, [
            _page("z.pdf", A41, callout_spans("77031-TC-902-20200-3-20-001", "3")),
        ], run_id="run-absent", source_root="C:/z")
        ctrl.index_run(run2)
        st2 = _statuses(store, run2)
        assert st2["77031-TC-902-20200-3-20-001"] == "target_absent"


def test_ambiguous_when_two_pages_share_identifier(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("copy-a.pdf", D001),
            _page("copy-b.pdf", D001),
        ])
        ctrl = _index_all(make_config, db, run_id)
        store = IndexStore(db)
        ref = [r for r in store.iter_references(run_id)
               if r["normalized_identifier"] == D001 and r["reference_type"] == "callout_target"][0]
        assert ref["resolution_status"] == "ambiguous"
        assert ref["candidate_count"] == 2
        cands = store.iter_candidates(run_id, ref["reference_id"])
        assert len(cands) == 2


def test_cross_batch_reference_resolved_after_target_indexed(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("target.pdf", D001),
        ])
        ctrl = IndexingController(db, make_config())
        store = IndexStore(db)
        store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        # batch 1: only the source page (reference encountered before its target)
        _index_one(ctrl, store, run_id, mapping["source.pdf"])
        ctrl.reconcile(run_id)
        st = _statuses(store, run_id)
        assert st[D001] == "target_absent"
        # batch 2: the target page becomes available
        _index_one(ctrl, store, run_id, mapping["target.pdf"])
        ctrl.reconcile(run_id)
        st = _statuses(store, run_id)
        assert st[D001] == "resolved_unique"


def test_processing_order_independence(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, [
            _page("a.pdf", A41, callout_spans(D001, "1")),
            _page("b.pdf", D001, callout_spans("77031-TC-902-20000-3-ZZ-020", "2", marker_x=300, marker_y=800)),
            _page("c.pdf", "77031-TC-902-20000-3-ZZ-020"),
        ], run_id="run-order", source_root="C:/order")
        ctrl = IndexingController(db, make_config())
        store = IndexStore(db)

        def signature_for(order):
            store.ensure_index_states(run_id, INDEX_RULE_VERSION)
            store.reset_all(run_id)
            for rel in order:
                _index_one(ctrl, store, run_id, mapping[rel])
            ctrl.reconcile(run_id)
            return graph_signature(store, run_id)

        sig_forward = signature_for(["a.pdf", "b.pdf", "c.pdf"])
        sig_reverse = signature_for(["c.pdf", "b.pdf", "a.pdf"])
        sig_shuffled = signature_for(["b.pdf", "a.pdf", "c.pdf"])
        assert sig_forward == sig_reverse == sig_shuffled


def test_reconcile_is_repeatable_and_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("target.pdf", D001),
        ])
        ctrl = _index_all(make_config, db, run_id)
        store = IndexStore(db)
        sig1 = graph_signature(store, run_id)
        counts1 = store.count_derived(run_id)
        ctrl.reconcile(run_id)
        ctrl.reconcile(run_id)
        assert graph_signature(store, run_id) == sig1
        assert store.count_derived(run_id) == counts1


def test_basis_not_confirmed_from_number_match_alone(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, [
            # reference embedded in a note (not a callout) to an existing sheet
            {"rel_path": "src.pdf", "spans": title_block_spans(A41) + [
                {"text": "Sjá 77031-TC-902-20000-1-00-A42.", "x0": 100, "y0": 300, "x1": 300, "y1": 312,
                 "size": 9.4, "font": "Arial", "block_no": 3, "line_no": 0, "span_no": 0}]},
            _page("t.pdf", "77031-TC-902-20000-1-00-A42"),
        ])
        ctrl = _index_all(make_config, db, run_id)
        store = IndexStore(db)
        edges = [e for e in store.iter_edges(run_id) if e["edge_type"] == "drawing_mentions_drawing"]
        assert edges
        assert all(e["basis"] in ("direct", "inferred") for e in edges)
        assert not any(e["basis"] == "confirmed" for e in edges)


def test_run_isolation_of_reconciliation(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, _ = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
            _page("target.pdf", D001),
        ], run_id="run-x", source_root="C:/X")
        run_b, _ = seed_run(db, [
            _page("source.pdf", A41, callout_spans(D001, "1")),
        ], run_id="run-y", source_root="C:/Y")
        ctrl = IndexingController(db, make_config())
        ctrl.index_run(run_a)
        ctrl.index_run(run_b)
        store = IndexStore(db)
        assert _statuses(store, run_a)[D001] == "resolved_unique"
        # same identifier, different run: must NOT resolve across runs
        assert _statuses(store, run_b)[D001] == "target_absent"
