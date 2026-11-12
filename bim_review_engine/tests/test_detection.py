"""Tests for the Phase 3 detection controller (determinism, resume, isolation)."""

from __future__ import annotations

import pytest

from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.detection import (
    DetectionController,
    DetectionRunNotFoundError,
    NotIndexedError,
    finding_signature,
)
from bim_engine.findings_store import FindingsStore
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, span, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
A42 = "77031-TC-902-20000-1-00-A42"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
ZZ2 = "77031-TC-902-20000-3-ZZ-002"
D1 = "77031-TC-902-20100-3-00-001"


def _page(rel, number, extra=None):
    return {"rel_path": rel, "spans": title_block_spans(number) + (extra or [])}


def _pages():
    return [
        _page("a.pdf", A41, callout_spans(ZZ1, "1") + callout_spans(ZZ2, "1", marker_x=300, marker_y=800, block_no=3)),
        _page("z1.pdf", ZZ1),
        _page("z2.pdf", ZZ2),
        _page("d1.pdf", D1, callout_spans("77031-TC-902-20200-3-10-001", "4")),
    ]


def _index_all(cfg, db, run_id):
    IndexingController(db, cfg).index_run(run_id)


def _index_one(ctrl, store, run_id, puid):
    store.claim_page(run_id, puid)
    ctrl.index_page(run_id, puid)
    store.mark_indexed(run_id, puid, INDEX_RULE_VERSION, {})


def test_detect_is_repeatable_and_stable(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-det", source_root="C:/det")
        _index_all(cfg, db, run_id)
        ctrl = DetectionController(db, cfg)
        out1 = ctrl.detect(run_id)
        assert out1.complete
        store = FindingsStore(db)
        sig1 = finding_signature(store, run_id)
        out2 = ctrl.detect(run_id)  # new detection pass, same run
        sig2 = finding_signature(store, run_id)
        assert sig1 == sig2
        assert out1.findings_total == out2.findings_total
        assert len(store.list_findings(run_id)) == out2.findings_total


def test_detection_order_independence(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, _pages(), run_id="run-order", source_root="C:/order")
        ctrl = IndexingController(db, cfg)
        store = IndexStore(db)
        det = DetectionController(db, cfg)

        def sig_for(order):
            store.ensure_index_states(run_id, INDEX_RULE_VERSION)
            store.reset_all(run_id)
            for rel in order:
                _index_one(ctrl, store, run_id, mapping[rel])
            ctrl.reconcile(run_id)
            det.detect(run_id, force=True)
            return finding_signature(FindingsStore(db), run_id)

        forward = sig_for(["a.pdf", "z1.pdf", "z2.pdf", "d1.pdf"])
        reverse = sig_for(["d1.pdf", "z2.pdf", "z1.pdf", "a.pdf"])
        shuffled = sig_for(["z1.pdf", "a.pdf", "d1.pdf", "z2.pdf"])
        assert forward == reverse == shuffled


def test_detect_resume_and_limit(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-resume", source_root="C:/resume")
        _index_all(cfg, db, run_id)
        ctrl = DetectionController(db, cfg)
        first = ctrl.detect(run_id, limit=2)
        assert first.status == "running"
        assert first.rules_run == 2
        resumed = ctrl.detect(run_id, resume=True)
        assert resumed.complete
        assert resumed.detection_id == first.detection_id
        # same detection pass completed
        assert resumed.rules_completed == resumed.rules_total


def test_force_reevaluates(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-force", source_root="C:/force")
        _index_all(cfg, db, run_id)
        ctrl = DetectionController(db, cfg)
        out = ctrl.detect(run_id)
        sig1 = finding_signature(FindingsStore(db), run_id)
        out2 = ctrl.detect(run_id, force=True)
        sig2 = finding_signature(FindingsStore(db), run_id)
        assert out2.rules_run == out2.rules_total
        assert sig1 == sig2


def test_single_rule_run(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-single", source_root="C:/single")
        _index_all(cfg, db, run_id)
        out = DetectionController(db, cfg).detect(run_id, rule_ids=["R-B1"])
        assert out.rules_total == 1
        assert all(f["rule_id"] == "R-B1" for f in FindingsStore(db).list_findings(run_id))


def test_detect_requires_index(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-noidx", source_root="C:/noidx")
        with pytest.raises(NotIndexedError):
            DetectionController(db, cfg).detect(run_id)


def test_unknown_run_raises(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        with pytest.raises(DetectionRunNotFoundError):
            DetectionController(db, cfg).detect("run-missing")


# ---------------------------------------------------------------------------
# Cross-batch / recovery / integrity
# ---------------------------------------------------------------------------


def test_cross_batch_final_state_matches_single_batch(make_config):
    """Source and target indexed in different batches must converge."""
    D2 = "77031-TC-902-20100-3-00-002"
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            {"rel_path": "a.pdf", "spans": title_block_spans(A41)
             + callout_spans(D1, "1") + callout_spans(D2, "1", marker_x=300, marker_y=800, block_no=3)
             + [
                 span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0),
                 span("SNIÐ", 330, 800, 360, 815, 13.2, block_no=4, line_no=1),
             ]},
            {"rel_path": "d1.pdf", "spans": title_block_spans(D1)},
            {"rel_path": "d2.pdf", "spans": title_block_spans(D2)},
        ]
        # Batch 1: source + D1
        run_id, mapping = seed_run(db, pages, run_id="run-batch", source_root="C:/batch")
        ctrl = IndexingController(db, cfg)
        store = IndexStore(db)
        store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        _index_one(ctrl, store, run_id, mapping["a.pdf"])
        _index_one(ctrl, store, run_id, mapping["d1.pdf"])
        ctrl.reconcile(run_id)
        det = DetectionController(db, cfg)
        det.detect(run_id)
        assert any(f["rule_id"] == "R-D1" for f in FindingsStore(db).list_findings(run_id))
        # Batch 2: D2 becomes available
        _index_one(ctrl, store, run_id, mapping["d2.pdf"])
        ctrl.reconcile(run_id)
        det.detect(run_id, force=True)
        cross_batch_sig = finding_signature(FindingsStore(db), run_id)
        assert cross_batch_sig, "an R-B1 conflict is expected to remain active"

        # Single-batch reference on an identical run
        run_id2, _ = seed_run(db, pages, run_id="run-single2", source_root="C:/batch")
        IndexingController(db, cfg).index_run(run_id2)
        DetectionController(db, cfg).detect(run_id2)
        single_sig = finding_signature(FindingsStore(db), run_id2)
        # Normalise the run-specific page_uid out by comparing the finding shape
        shape = lambda sig: sorted((r, cat, c, s) for (r, _fp, cat, c, s, _src, _t) in sig)
        assert shape(cross_batch_sig) == shape(single_sig)


def test_reindex_does_not_change_findings(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-reindex", source_root="C:/reindex")
        ctrl = IndexingController(db, cfg)
        ctrl.index_run(run_id)
        DetectionController(db, cfg).detect(run_id)
        sig1 = finding_signature(FindingsStore(db), run_id)
        ctrl.reindex(run_id)
        DetectionController(db, cfg).detect(run_id, force=True)
        sig2 = finding_signature(FindingsStore(db), run_id)
        assert sig1 == sig2


def test_run_isolation_of_findings(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_a, _ = seed_run(db, _pages(), run_id="run-iso-a", source_root="C:/A")
        run_b, _ = seed_run(db, _pages(), run_id="run-iso-b", source_root="C:/B")
        ctrl = IndexingController(db, cfg)
        ctrl.index_run(run_a)
        ctrl.index_run(run_b)
        det = DetectionController(db, cfg)
        det.detect(run_a)
        det.detect(run_b)
        store = FindingsStore(db)
        fa = {f["finding_id"] for f in store.list_findings(run_a)}
        fb = {f["finding_id"] for f in store.list_findings(run_b)}
        assert fa and fb and fa.isdisjoint(fb)


def test_missing_evidence_anchors_fall_back_to_bbox(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-noanchor", source_root="C:/na")
        IndexingController(db, cfg).index_run(run_id)
        # Simulate a run whose anchor rows were lost; detection must still locate evidence.
        with db.transaction() as cur:
            cur.execute("DELETE FROM evidence_anchors WHERE run_id = ?", (run_id,))
        DetectionController(db, cfg).detect(run_id)
        store = FindingsStore(db)
        findings = store.list_findings(run_id)
        assert findings
        for f in findings:
            ev = store.get_evidence(f["finding_id"])
            assert ev, f"finding {f['finding_id']} has no evidence"
            assert all(e["anchor_text"] for e in ev)
            assert all(e["x0"] is not None and e["y0"] is not None for e in ev)


def test_interrupted_rule_is_recovered(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-int", source_root="C:/int")
        IndexingController(db, cfg).index_run(run_id)
        ctrl = DetectionController(db, cfg)
        out = ctrl.detect(run_id, limit=2)
        # simulate a crash: one pending rule was claimed but never completed
        with db.transaction() as cur:
            cur.execute(
                "UPDATE detection_states SET status = 'running' WHERE detection_id = ? "
                "AND rule_id = 'R-D1'",
                (out.detection_id,),
            )
        resumed = ctrl.detect(run_id, resume=True)
        assert resumed.complete
        states = {s["rule_id"]: s["status"] for s in FindingsStore(db).rule_states(resumed.detection_id)}
        assert all(s == "completed" for s in states.values())


def test_detection_does_not_touch_phase1_spans(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(db, _pages(), run_id="run-spans", source_root="C:/spans")
        IndexingController(db, cfg).index_run(run_id)
        before = [(r["text"], r["x0"], r["y0"]) for r in db.get_spans(mapping["a.pdf"])]
        DetectionController(db, cfg).detect(run_id)
        after = [(r["text"], r["x0"], r["y0"]) for r in db.get_spans(mapping["a.pdf"])]
        assert before == after


def test_package_has_no_network_or_ai_imports():
    """The deterministic engine must never call a network/AI service.

    Phase 4 adds a single, explicitly authorization-gated provider adapter
    (``vision.py``). Every other engine module must remain network-free; the
    provider adapter is only reachable through an explicit opt-in, and importing
    it performs no network activity. This test therefore keeps the strict
    guarantee for all deterministic modules and confines the network imports to
    the gated adapter file.
    """
    import ast
    from pathlib import Path

    forbidden = {
        "requests", "urllib", "urllib3", "http", "httplib", "socket", "ftplib",
        "openai", "anthropic", "google", "cohere", "huggingface_hub", "transformers",
    }
    # The only modules permitted to import a network transport: the provider
    # adapters. ``vision.py`` is the cloud/loopback provider contract;
    # ``local_vlm.py`` adds the bundled llama.cpp adapter, which can only call a
    # loopback endpoint it started itself (it refuses a non-loopback URL) and is
    # never reachable without an explicit local-VLM opt-in.
    network_adapter = {"vision.py", "local_vlm.py"}
    pkg = Path(__file__).resolve().parent.parent / "bim_engine"
    offenders = []
    for path in pkg.glob("*.py"):
        if path.name in network_adapter:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                top = name.split(".")[0]
                if top in forbidden:
                    offenders.append(f"{path.name}: {name}")
    assert offenders == [], f"forbidden imports found: {offenders}"



def test_single_rule_run_reports_partial_engineering_coverage(make_config):
    from bim_engine.rules import ALL_RULES

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = seed_run(db, _pages(), run_id="run-subset", source_root="C:/subset")
        _index_all(cfg, db, run_id)
        outcome = DetectionController(db, cfg).detect(
            run_id, rule_ids=[ALL_RULES[0].rule_id]
        )
        assert outcome.complete is True
        assert outcome.analysis_coverage is not None
        assert outcome.analysis_coverage["engineering_rules"] == "partial"
        assert outcome.coverage_status != "analyzed_with_no_reportable_findings"
