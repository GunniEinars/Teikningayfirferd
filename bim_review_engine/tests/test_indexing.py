"""Tests for the Phase 2 indexing controller (resume, idempotency, isolation)."""

from __future__ import annotations

from bim_engine.constants import INDEX_FAILED, INDEX_INDEXED, INDEX_PENDING, INDEX_RULE_VERSION
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, span, title_block_spans

SELF = "77031-TC-902-20000-1-00-A41"


def _page(rel_path, number, extra=None):
    spans = title_block_spans(number)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


def _ctrl(make_config, db):
    return IndexingController(db, make_config())


def test_index_run_indexes_every_page(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, mapping = seed_run(db, [
            _page("A.pdf", SELF, callout_spans("77031-TC-902-20100-3-00-001", "1")),
            _page("B.pdf", "77031-TC-902-20000-1-00-A42"),
        ])
        outcome = _ctrl(make_config, db).index_run(run_id)
        assert outcome.complete is True
        assert outcome.indexed == 2
        assert outcome.failed == 0
        assert outcome.identities == 2
        counts = IndexStore(db).count_derived(run_id)
        assert counts["references"] >= 3  # two title-block + one callout


def test_resume_with_limit(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, _ = seed_run(db, [
            _page("A.pdf", SELF),
            _page("B.pdf", "77031-TC-902-20000-1-00-A42"),
            _page("C.pdf", "77031-TC-902-20000-1-00-A43"),
        ])
        ctrl = _ctrl(make_config, db)
        first = ctrl.index_run(run_id, limit=1)
        assert first.status == "running"
        assert first.indexed == 1
        second = ctrl.index_run(run_id)
        assert second.status == "completed"
        assert second.indexed == 3


def test_reindex_is_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, _ = seed_run(db, [_page("A.pdf", SELF, callout_spans("77031-TC-902-20100-3-00-001", "1"))])
        ctrl = _ctrl(make_config, db)
        ctrl.index_run(run_id)
        before = IndexStore(db).count_derived(run_id)
        outcome = ctrl.reindex(run_id)
        after = IndexStore(db).count_derived(run_id)
        assert outcome.complete
        assert before == after
        # no duplicate references
        n = db.conn.execute('SELECT COUNT(*) FROM "references" WHERE run_id=?', (run_id,)).fetchone()[0]
        assert n == after["references"]


def test_rule_version_change_marks_pages_stale(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, _ = seed_run(db, [_page("A.pdf", SELF)])
        store = IndexStore(db)
        ctrl = _ctrl(make_config, db)
        ctrl.index_run(run_id)
        # simulate an older rule version on disk
        with db.transaction() as cur:
            cur.execute("UPDATE index_states SET rule_version='0.0.0' WHERE run_id=?", (run_id,))
        stale = store.pending_pages(run_id, INDEX_RULE_VERSION)
        assert len(stale) == 1
        outcome = ctrl.index_run(run_id)
        assert outcome.indexed_now == 1


def test_evidence_anchors_preserve_exact_bbox(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, mapping = seed_run(db, [_page("A.pdf", SELF, callout_spans("77031-TC-902-20100-3-00-001", "1"))])
        _ctrl(make_config, db).index_run(run_id)
        store = IndexStore(db)
        refs = [r for r in store.iter_references(run_id) if r["reference_type"] == "callout_target"]
        assert refs
        anchors = store.get_anchors(run_id, "reference", refs[0]["reference_key"])
        assert anchors
        target = [a for a in anchors if a["role"] == "target"]
        assert target and target[0]["anchor_text"] == "77031-TC-902-20100-3-00-001"
        assert target[0]["x0"] < target[0]["x1"] and target[0]["y0"] < target[0]["y1"]


def test_failed_page_recorded_and_not_counted_indexed(make_config, monkeypatch):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, mapping = seed_run(db, [
            _page("A.pdf", SELF),
            _page("B.pdf", "77031-TC-902-20000-1-00-A42"),
        ])
        ctrl = _ctrl(make_config, db)
        bad = mapping["B.pdf"]
        original = ctrl.index_page

        def flaky(rid, puid):
            if puid == bad:
                raise RuntimeError("synthetic failure")
            return original(rid, puid)

        monkeypatch.setattr(ctrl, "index_page", flaky)
        outcome = ctrl.index_run(run_id)
        assert outcome.failed == 1
        assert outcome.indexed == 1
        states = IndexStore(db).count_index_states(run_id)
        assert states.get(INDEX_FAILED, 0) == 1
        assert states.get(INDEX_INDEXED, 0) == 1


def test_indexing_does_not_touch_phase1_spans(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_id, mapping = seed_run(db, [_page("A.pdf", SELF)])
        before = db.count_run_spans(run_id)
        spans_before = [(r["text"], r["x0"], r["y0"]) for r in db.get_spans(mapping["A.pdf"])]
        _ctrl(make_config, db).index_run(run_id)
        assert db.count_run_spans(run_id) == before
        assert [(r["text"], r["x0"], r["y0"]) for r in db.get_spans(mapping["A.pdf"])] == spans_before


def test_run_isolation_of_index(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        from tests._seed import seed_run

        run_a, _ = seed_run(db, [_page("A.pdf", SELF)], run_id="run-a", source_root="C:/A")
        run_b, _ = seed_run(db, [_page("A.pdf", SELF)], run_id="run-b", source_root="C:/B")
        ctrl = _ctrl(make_config, db)
        ctrl.index_run(run_a)
        assert IndexStore(db).count_derived(run_b)["references"] == 0
        ctrl.index_run(run_b)
        refs_a = {r["reference_id"] for r in IndexStore(db).iter_references(run_a)}
        refs_b = {r["reference_id"] for r in IndexStore(db).iter_references(run_b)}
        assert refs_a.isdisjoint(refs_b)
