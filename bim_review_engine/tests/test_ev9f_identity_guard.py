"""EV-9F: the file-level sheet-number guard in the production index.

Synthetic pages only. The tests drive the production indexing controller, the
reference reconciliation, the detection context, the duplicate-identity rule
and the coverage projection. A wrong per-file constant is modelled the way it
occurs in practice: the extractor's persisted sheet number is the same value on
every page of one file while each page's labelled number cell prints its own.
"""

from __future__ import annotations

import json

from bim_engine import identity_guard
from bim_engine.analysis_coverage import COVERAGE_VERSION, build_coverage_summary
from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.detection import DetectionController
from bim_engine.grid_correspondence import _load_page_meta
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.native_dimension_comparison import _contexts
from bim_engine.storage import Database
from bim_engine.profiles import norm_identifier
from bim_engine.view_references import build_view_reference_graph
from tests._seed import seed_run, title_block_spans

JOB = "9900417"
FILE_SHA = "f" * 64


def _page(rel_path, number, page_index=0, sha=None):
    entry = {"rel_path": rel_path, "spans": title_block_spans(number)}
    if sha is not None:
        entry["sha"] = sha
        entry["page_index"] = page_index
    return entry


def _set_engine_number(db, run_id, page_uids, value):
    """Model the extractor having read ``value`` as the sheet number."""
    with db.conn:
        for uid in page_uids:
            db.conn.execute(
                "UPDATE drawing_identities SET full_identifier = ?, "
                "normalized_identifier = ?, titleblock_identifier = ? "
                "WHERE run_id = ? AND page_uid = ?",
                (value, norm_identifier(value), value, run_id, uid),
            )


def _identity_rows(db, run_id):
    return {
        row["page_uid"]: dict(row)
        for row in db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
        )
    }


def _constant_file(make_config, run_id, pages_in_file=4, extra=()):
    """Index one multi-page file, then make its engine numbers one constant."""
    cfg = make_config()
    db = Database(cfg.db_path)
    db.init_schema()
    pages = [
        _page("set.pdf", f"Q-91{index:02d}", page_index=index, sha=FILE_SHA)
        for index in range(pages_in_file)
    ] + list(extra)
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev9f")
    controller = IndexingController(db, cfg)
    controller.index_run(run_id)
    file_uids = [uid for key, uid in mapping.items() if key.startswith("set.pdf")]
    _set_engine_number(db, run_id, file_uids, JOB)
    return cfg, db, controller, run_id, mapping, file_uids


def test_versions():
    assert identity_guard.IDENTITY_GUARD_VERSION == "1.0.0"
    assert INDEX_RULE_VERSION == "2.9.23"
    assert COVERAGE_VERSION == "1.30.0"


def test_clean_set_is_not_touched(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page("set.pdf", f"Q-92{index:02d}", page_index=index, sha=FILE_SHA)
            for index in range(5)
        ]
        run_id, _mapping = seed_run(db, pages, run_id="run-ev9f-clean")
        IndexingController(db, cfg).index_run(run_id)
        rows = _identity_rows(db, run_id)
        assert len(rows) == 5
        assert all(row["full_identifier"] for row in rows.values())
        assert identity_guard.compute_rejections(db.conn, run_id) == {}
        assert all(
            identity_guard.EVIDENCE_KEY not in json.loads(row["evidence_json"])
            for row in rows.values()
        )
        store = IndexStore(db)
        effective = store.iter_effective_identities(run_id)
        assert [dict(row) for row in effective] == [
            dict(row) for row in store.iter_identities(run_id)
        ]


def test_per_file_constant_is_marked_and_columns_stay_unchanged(make_config):
    cfg, db, _controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-const"
    )
    with db:
        before = _identity_rows(db, run_id)
        fields_before = db.conn.execute(
            "SELECT * FROM titleblock_fields WHERE run_id = ? ORDER BY field_id",
            (run_id,),
        ).fetchall()
        store = IndexStore(db)
        assert store.annotate_identity_guard(run_id) == 4
        after = _identity_rows(db, run_id)
        for uid in file_uids:
            changed = {
                key for key in after[uid] if after[uid][key] != before[uid][key]
            }
            # Evidence only: the printed number, title, revision, project and
            # every other column are exactly what the extractor persisted.
            assert changed == {"evidence_json"}
            entry = json.loads(after[uid]["evidence_json"])[identity_guard.EVIDENCE_KEY]
            assert entry["rejected"] is True
            assert entry["reason"] == identity_guard.REASON_FILE_CONSTANT
            assert entry["version"] == identity_guard.IDENTITY_GUARD_VERSION
            assert after[uid]["full_identifier"] == JOB
        fields_after = db.conn.execute(
            "SELECT * FROM titleblock_fields WHERE run_id = ? ORDER BY field_id",
            (run_id,),
        ).fetchall()
        # The reader's project/title readings are never persisted.
        assert [tuple(row) for row in fields_after] == [tuple(row) for row in fields_before]

        # Idempotent: a repeat run writes nothing.
        snapshot = _identity_rows(db, run_id)
        total_changes = db.conn.total_changes
        assert store.annotate_identity_guard(run_id) == 4
        assert db.conn.total_changes == total_changes
        assert _identity_rows(db, run_id) == snapshot


def test_effective_view_blanks_exactly_the_number_columns(make_config):
    cfg, db, _controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-view"
    )
    with db:
        store = IndexStore(db)
        store.annotate_identity_guard(run_id)
        raw = {row["page_uid"]: row for row in store.iter_identities(run_id)}
        effective = {
            row["page_uid"]: row for row in store.iter_effective_identities(run_id)
        }
        for uid in file_uids:
            row = effective[uid]
            assert row["full_identifier"] is None
            assert row["normalized_identifier"] is None
            assert row["titleblock_identifier"] is None
            assert row["identifier_source"] == "none"
            assert row["agreement"] == "none"
            assert row["drawing_title"] == raw[uid]["drawing_title"]
            assert row["revision_issue"] == raw[uid]["revision_issue"]
            assert row["evidence_json"] == raw[uid]["evidence_json"]
            assert identity_guard.guard_reason(raw[uid]) == "per_file_constant"


def test_annotation_is_removed_when_the_numbers_stop_repeating(make_config):
    cfg, db, _controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-undo"
    )
    with db:
        store = IndexStore(db)
        assert store.annotate_identity_guard(run_id) == 4
        for index, uid in enumerate(file_uids):
            _set_engine_number(db, run_id, [uid], f"Q-91{index:02d}")
        assert store.annotate_identity_guard(run_id) == 0
        assert all(
            identity_guard.EVIDENCE_KEY not in json.loads(row["evidence_json"])
            for row in _identity_rows(db, run_id).values()
        )


def test_label_confirmed_repeat_is_kept_by_the_real_pipeline(make_config):
    # A four-page drawing that prints one number in its labelled cell on every
    # page: the extractor reads it, it repeats, and it stays the sheet number.
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page("multi.pdf", "Q-9300", page_index=index, sha=FILE_SHA)
            for index in range(4)
        ]
        run_id, _mapping = seed_run(db, pages, run_id="run-ev9f-label")
        IndexingController(db, cfg).index_run(run_id)
        rows = _identity_rows(db, run_id)
        assert {row["full_identifier"] for row in rows.values()} == {"Q-9300"}
        assert identity_guard.compute_rejections(db.conn, run_id) == {}


def test_one_pdf_per_sheet_delivery_is_not_guarded(make_config):
    # The tested rule is per source file. Separate single-page files that all
    # carry one engine number are left alone (a documented limit).
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [_page(f"sheet{index}.pdf", f"Q-94{index:02d}") for index in range(4)]
        run_id, mapping = seed_run(db, pages, run_id="run-ev9f-single")
        IndexingController(db, cfg).index_run(run_id)
        _set_engine_number(db, run_id, list(mapping.values()), JOB)
        assert identity_guard.compute_rejections(db.conn, run_id) == {}


def test_index_run_applies_the_guard_and_records_an_event(make_config):
    cfg, db, controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-hook"
    )
    with db:
        # A later index pass over the complete set reaches the whole-set hook.
        controller.index_run(run_id)
        rows = _identity_rows(db, run_id)
        assert all(
            identity_guard.guard_reason(rows[uid]) == "per_file_constant"
            for uid in file_uids
        )
        events = [
            row["kind"]
            for row in db.conn.execute(
                "SELECT kind FROM run_events WHERE run_id = ?", (run_id,)
            )
        ]
        assert "identity_guard" in events


def test_duplicate_rule_reference_targets_and_coverage_see_no_number(make_config):
    extra = [_page(f"other{index}.pdf", f"Q-95{index:02d}") for index in range(2)]
    cfg, db, controller, run_id, mapping, file_uids = _constant_file(
        make_config, "run-ev9f-rules", extra=extra
    )
    with db:
        # Without the guard the four pages collide on one identifier.
        detection = DetectionController(db, cfg)
        context = detection._build_context(run_id, "det-before")
        assert sum(1 for i in context.identities if i["normalized_identifier"]) == 6

        controller.index_run(run_id)
        context = detection._build_context(run_id, "det-after")
        numbered = [i for i in context.identities if i["normalized_identifier"]]
        assert sorted(i["page_uid"] for i in numbered) == sorted(
            mapping[f"other{index}.pdf"] for index in range(2)
        )

        def duplicate_findings():
            outcome = detection.detect(run_id)
            return db.conn.execute(
                "SELECT COUNT(*) FROM findings WHERE run_id = ? AND rule_id = 'R-E1' "
                "AND last_seen_detection_id = ?",
                (run_id, outcome.detection_id),
            ).fetchone()[0]

        assert duplicate_findings() == 0

        # Control: with the evidence removed the same data raises the false
        # duplicate-sheet finding the guard exists to prevent.
        with db.conn:
            for row in db.conn.execute(
                "SELECT identity_id, evidence_json FROM drawing_identities "
                "WHERE run_id = ?", (run_id,)
            ).fetchall():
                evidence = json.loads(row["evidence_json"])
                evidence.pop(identity_guard.EVIDENCE_KEY, None)
                db.conn.execute(
                    "UPDATE drawing_identities SET evidence_json = ? WHERE identity_id = ?",
                    (json.dumps(evidence), row["identity_id"]),
                )
        assert duplicate_findings() == 1
        controller.index_run(run_id)
        assert duplicate_findings() == 0

        # No relationship node or resolution is labelled with the rejected value.
        labels = {
            row[0]
            for row in db.conn.execute(
                "SELECT label FROM relationship_nodes WHERE run_id = ?", (run_id,)
            )
        }
        assert JOB not in labels

        summary = build_coverage_summary(db, run_id, task_complete=True)
        block = summary.identity_coverage
        assert block["drawing_pages"] == 6
        assert block["guard_rejected_pages"] == 4
        assert block["drawing_pages_with_identifier"] == 2
        assert block["state"] == "identity_low"
        assert "þar af 4 þar sem lesið númer" in block["limitation"]


def test_project_number_rule_applies_to_a_single_page_file(make_config):
    # The project-number rule is per page: the synthetic title block prints
    # project number 77031, so a persisted sheet number 770310 has other digits
    # and is kept, while one whose digits equal a six-digit project is rejected.
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = seed_run(
            db, [_page("one.pdf", "Q-9600"), _page("two.pdf", "Q-9601")],
            run_id="run-ev9f-role",
        )
        IndexingController(db, cfg).index_run(run_id)
        with db.conn:
            db.conn.execute(
                "UPDATE titleblock_fields SET field_value = '990041' "
                "WHERE run_id = ? AND field_key = 'project_number'",
                (run_id,),
            )
        _set_engine_number(db, run_id, [mapping["one.pdf"]], "990041")
        _set_engine_number(db, run_id, [mapping["two.pdf"]], "990041-2")
        assert identity_guard.compute_rejections(db.conn, run_id) == {
            mapping["one.pdf"]: identity_guard.REASON_PROJECT_ROLE
        }


def test_only_a_native_title_block_number_can_be_rejected(make_config):
    cfg, db, _controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-scope"
    )
    with db:
        assert len(identity_guard.compute_rejections(db.conn, run_id)) == 4
        # A filename-derived number is outside the tested scope.
        with db.conn:
            db.conn.execute(
                "UPDATE drawing_identities SET identifier_source = 'filename' "
                "WHERE run_id = ? AND page_uid = ?",
                (run_id, file_uids[0]),
            )
        rejected = identity_guard.compute_rejections(db.conn, run_id)
        assert file_uids[0] not in rejected and len(rejected) == 3
        # So is an OCR-supported title-block number.
        row = db.conn.execute(
            "SELECT identity_id, evidence_json FROM drawing_identities "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, file_uids[1]),
        ).fetchone()
        evidence = json.loads(row["evidence_json"])
        evidence["titleblock_evidence_origin"] = "ocr"
        with db.conn:
            db.conn.execute(
                "UPDATE drawing_identities SET evidence_json = ? WHERE identity_id = ?",
                (json.dumps(evidence), row["identity_id"]),
            )
        rejected = identity_guard.compute_rejections(db.conn, run_id)
        assert sorted(rejected) == sorted(file_uids[2:])


def test_unchanged_identities_skip_the_recomputation(make_config, monkeypatch):
    cfg, db, controller, run_id, _mapping, _file_uids = _constant_file(
        make_config, "run-ev9f-skip"
    )
    with db:
        store = IndexStore(db)
        assert store.annotate_identity_guard(run_id) == 4
        calls = []
        monkeypatch.setattr(
            identity_guard, "compute_rejections",
            lambda *args, **kwargs: calls.append(1) or {},
        )
        assert store.annotate_identity_guard(run_id) == 4
        controller.index_run(run_id)
        assert calls == []


def test_rejected_number_is_not_used_for_pairing(make_config, monkeypatch):
    cfg, db, controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-pairing"
    )
    with db:
        # Control: before the annotation the extraneous constant is a normal
        # identity and the pairers see it.
        contexts = _contexts(db, run_id)
        meta = _load_page_meta(db, run_id)
        for uid in file_uids:
            assert contexts[uid].titleblock_normalized_identifier == norm_identifier(JOB)
            assert contexts[uid].source_identifier == JOB
            assert meta[uid].identity_ok is True
            assert meta[uid].identifier == JOB

        # A complete index pass records the guard decision.
        controller.index_run(run_id)

        contexts = _contexts(db, run_id)
        meta = _load_page_meta(db, run_id)
        for uid in file_uids:
            # Revision pairing sees no printed base, exactly like a page with no
            # sheet number; the stored columns are unchanged (asserted above in
            # the annotation test).
            assert contexts[uid].titleblock_normalized_identifier == ""
            assert contexts[uid].normalized_identifier == ""
            assert contexts[uid].source_identifier is None
            assert contexts[uid].identity_ok is False
            # Cross-page grid correspondence likewise has no printed identity.
            assert meta[uid].identifier is None
            assert meta[uid].identity_agreement == "none"
            assert meta[uid].identity_ok is False

        # The view-reference projection must not read the raw identity rows.
        store = IndexStore(db)

        def _raw_is_forbidden(*_args, **_kwargs):
            raise AssertionError("view references read the raw identity")

        monkeypatch.setattr(store, "iter_identities", _raw_is_forbidden)
        monkeypatch.setattr(
            store, "iter_effective_identities", lambda _run_id: []
        )
        projection = build_view_reference_graph(
            db, store, run_id, include_native_subjects=False
        )
        assert projection.run_id == run_id


def test_partial_index_withdraws_a_stale_guard_decision(make_config):
    cfg, db, controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-partial"
    )
    with db:
        controller.index_run(run_id)
        store = IndexStore(db)
        assert all(
            identity_guard.guard_reason(row)
            for row in db.conn.execute(
                "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
            )
        )

        # One page is pending again; a pass that leaves it pending cannot keep
        # the decision computed on the earlier complete set.
        store.mark_pending(run_id, file_uids[0], "source changed")
        controller.index_run(run_id, limit=0)
        assert all(
            identity_guard.guard_reason(row) is None
            for row in db.conn.execute(
                "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
            )
        )
        events = [
            row["kind"]
            for row in db.conn.execute(
                "SELECT kind FROM run_events WHERE run_id = ?", (run_id,)
            )
        ]
        assert "identity_guard_withdrawn" in events

        # The complete set restores it; assert the stored evidence itself, not
        # just the returned count (a cached digest could return 4 without
        # writing anything).
        store.mark_indexed(run_id, file_uids[0], INDEX_RULE_VERSION, {})
        assert store.annotate_identity_guard(run_id) == 4
        assert all(
            identity_guard.guard_reason(row) == "per_file_constant"
            for row in db.conn.execute(
                "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
            )
        )


def test_failed_page_also_withdraws_a_stale_guard_decision(make_config, monkeypatch):
    cfg, db, controller, run_id, _mapping, file_uids = _constant_file(
        make_config, "run-ev9f-failed"
    )
    with db:
        controller.index_run(run_id)
        store = IndexStore(db)
        assert all(
            identity_guard.guard_reason(row)
            for row in db.conn.execute(
                "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
            )
        )

        # The set is incomplete when a page fails, even though nothing is left
        # pending; the guard must not annotate from (or keep) a partial set.
        store.mark_pending(run_id, file_uids[0], "source changed")

        def _fail(*_args, **_kwargs):
            raise RuntimeError("synthetic page failure")

        monkeypatch.setattr(controller, "index_page", _fail)
        controller.index_run(run_id)
        assert all(
            identity_guard.guard_reason(row) is None
            for row in db.conn.execute(
                "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
            )
        )
        events = [
            row["kind"]
            for row in db.conn.execute(
                "SELECT kind FROM run_events WHERE run_id = ?", (run_id,)
            )
        ]
        assert "identity_guard_withdrawn" in events


def test_low_coverage_sentence_is_truthful_about_rejected_numbers(make_config):
    cfg, db, controller, run_id, _mapping, _file_uids = _constant_file(
        make_config, "run-ev9f-text",
        extra=[_page("other.pdf", "Q-9700")],
    )
    with db:
        controller.index_run(run_id)
        summary = build_coverage_summary(db, run_id, task_complete=True)
        limitation = summary.identity_coverage["limitation"]
        assert "Á 4 af 5 blöðum er ekkert nothæft teikninganúmer" in limitation
        assert "þar af 4 þar sem lesið númer" in limitation
        assert sum("teikninganúmer" in text for text in summary.limitations) == 1
