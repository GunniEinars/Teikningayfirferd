"""Phase 4 persistence-layer tests (schema v4)."""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.storage import Database
from bim_engine.visual_schema import ValidatedObservation
from bim_engine.visual_store import VisualStore


def _db(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    db.create_run("run-x", "C:/src", "test", 20)
    return db


def _create_run(store, vrid="vis-1", phase="discovery"):
    store.create_visual_run(
        vrid, "run-x", phase, provider="scripted_fixture", model="m",
        model_version="v1", prompt_version="4.0.0", response_schema_version="4.0.0",
        visual_rule_version="4.0.0", engine_version="test", schema_version=4,
        visual_config={"provider": "scripted_fixture"}, manifest_fingerprint="fp",
        index_digest="dg", detection_id=None, authorized=True, is_live=False,
        budget={"max_tasks": 10}, status="planned",
    )


def _obs(text, page="p1", typ="visible_text"):
    o = ValidatedObservation(observation_type=typ, text_seen=text, evidence_text="e")
    o.compute_fingerprint(page)
    return o


def test_tasks_enqueue_is_idempotent_by_dedupe_key(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    tasks = [SimpleNamespace(task_kind="page_overview", page_uid="p1", target_page_uid=None,
                             finding_id=None, relationship_edge_id=None, region=None,
                             context={}, priority=10, dedupe_key="k1"),
             SimpleNamespace(task_kind="page_overview", page_uid="p1", target_page_uid=None,
                             finding_id=None, relationship_edge_id=None, region=None,
                             context={}, priority=10, dedupe_key="k1")]
    assert store.enqueue_tasks("vis-1", "run-x", tasks) == 1
    assert store.enqueue_tasks("vis-1", "run-x", tasks) == 0
    assert store.task_counts("vis-1") == {"pending": 1}
    row = store.pending_tasks("vis-1")[0]
    store.claim_task(int(row["task_id"]))
    assert store.task_counts("vis-1") == {"running": 1}
    assert store.reset_running_tasks("vis-1") == 1
    store.complete_task(int(row["task_id"]))
    assert store.task_counts("vis-1") == {"completed": 1}
    db.close()


def test_task_fail_and_skip_and_errors(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    t = SimpleNamespace(task_kind="page_overview", page_uid="p1", target_page_uid=None,
                        finding_id=None, relationship_edge_id=None, region=None,
                        context={}, priority=1, dedupe_key="k")
    store.enqueue_tasks("vis-1", "run-x", [t])
    row = store.pending_tasks("vis-1")[0]
    store.fail_task(int(row["task_id"]), "boom")
    store.record_task_error("vis-1", int(row["task_id"]), 1, "ValueError", "boom")
    assert store.task_counts("vis-1") == {"failed": 1}
    n = db.conn.execute("SELECT COUNT(*) n FROM visual_task_errors").fetchone()["n"]
    assert n == 1
    db.close()


def test_observation_fingerprint_dedupes(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    o = _obs("SNIÐ 1")
    for _ in range(2):
        store.record_observation(
            "vis-1", "run-x", task_id=None, render_id=None, page_uid="p1",
            source_identifier="A41", obs=o, provider="m", model="m",
            prompt_version="4.0.0", response_schema_version="4.0.0", input_fingerprint="f",
        )
    assert len(store.list_observations("vis-1")) == 1
    db.close()


def test_usage_totals_and_model_responses(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    store.record_model_response(
        "vis-1", None, 1, "req1", "openai_compatible", "m", 200, True, "ok",
        "{}", True, None, {"input_tokens": 10}, 123,
    )
    store.record_usage("vis-1", None, "openai_compatible", "m",
                       {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15, "images": 1},
                       0.0025, "USD")
    store.record_usage("vis-1", None, "openai_compatible", "m",
                       {"input_tokens": 20, "output_tokens": 10, "total_tokens": 30, "images": 1},
                       0.005, "USD")
    u = store.usage_totals("vis-1")
    assert u["input_tokens"] == 30 and u["output_tokens"] == 15
    assert u["images"] == 2 and u["cost"] == 0.0075 and u["currency"] == "USD"
    db.close()


def test_assessment_scoped_per_visual_run(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store, "vis-1")
    _create_run(store, "vis-2")
    a1 = SimpleNamespace(assessment="plausible_discrepancy_needs_review", confidence="high",
                         both_sides_examined=False, explanation_is="x", limitations_is="y")
    store.upsert_assessment("vis-1", "run-x", 7, "ff", a1, observation_id=None,
                            provider="m", model="m", prompt_version="4.0.0",
                            source_evidence={}, target_evidence={})
    a2 = SimpleNamespace(assessment="insufficient_visual_evidence", confidence="low",
                         both_sides_examined=False, explanation_is="z", limitations_is="y")
    store.upsert_assessment("vis-2", "run-x", 7, "ff", a2, observation_id=None,
                            provider="m", model="m", prompt_version="4.0.0",
                            source_evidence={}, target_evidence={})
    assert len(store.list_assessments("run-x")) == 2
    assert store.assessment_counts("vis-1") == {"plausible_discrepancy_needs_review": 1}
    assert store.assessment_counts("vis-2") == {"insufficient_visual_evidence": 1}
    db.close()


def test_visual_finding_review_status_preserved_across_passes(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store, "vis-1")
    _create_run(store, "vis-2")
    kwargs = dict(fingerprint="fpA", category="missing_or_unresolved_target",
                  confidence="possible_inconsistency", severity="inquiry",
                  title_is="t", summary_is="s", detail_is="d", reviewer_action_is="a",
                  uncertainty_is="u", source_identifier="A41", source_page_uid="p1",
                  target_identifiers=["X"], target_page_uids=[], comparison={},
                  observation_id=None, provider="m", model="m", prompt_version="4.0.0",
                  response_schema_version="4.0.0", duplicate_of_finding_id=None,
                  duplicate_group_key="g")
    vid, created = store.upsert_visual_finding("vis-1", "run-x", **kwargs)
    assert created
    store.set_visual_finding_review(vid, "accepted", note="ok")
    # re-run in a NEW pass; review status must survive
    vid2, created2 = store.upsert_visual_finding("vis-2", "run-x", **kwargs)
    assert vid2 == vid and not created2
    row = store.get_visual_finding(vid)
    assert row["review_status"] == "accepted"
    db.close()


def test_two_runs_with_different_prompt_versions_coexist(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store, "vis-a")
    store.create_visual_run(
        "vis-b", "run-x", "discovery", provider="scripted_fixture", model="m2",
        model_version="v2", prompt_version="4.1.0", response_schema_version="4.1.0",
        visual_rule_version="4.0.0", engine_version="test", schema_version=4,
        visual_config={}, manifest_fingerprint="fp", index_digest=None, detection_id=None,
        authorized=True, is_live=False, budget={}, status="planned",
    )
    runs = store.list_visual_runs("run-x")
    assert {r["visual_run_id"] for r in runs} == {"vis-a", "vis-b"}
    assert {r["prompt_version"] for r in runs} == {"4.0.0", "4.1.0"}
    db.close()


def test_coverage_upsert(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    store.set_coverage("vis-1", "run-x", "page", "p1", "partial", {"n": 1})
    store.set_coverage("vis-1", "run-x", "page", "p1", "covered", {"n": 2})
    store.set_coverage("vis-1", "run-x", "page", "p2", "not_covered")
    assert store.coverage_counts("vis-1") == {"covered": 1, "not_covered": 1}
    db.close()

def _cmp(outcome="equal_comparable"):
    return SimpleNamespace(
        outcome=outcome,
        confidence="high",
        explanation_is="test",
        source_value=190.0,
        target_value=190.0,
        limitations_is="",
    )


def test_v1_native_comparison_is_generation_scoped_but_replay_dedupes(tmp_path):
    """A re-index supersedes the old comparison run; the re-admitted V1 claim
    must be current under the new run, while a replay inside one run stays one
    row and V2/provider cross-run dedupe is unchanged."""
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store, vrid="vis-old", phase="v1_native_dimension_comparison")
    _create_run(store, vrid="vis-new", phase="v1_native_dimension_comparison")
    deterministic = {"comparison_key": "claim-1", "scope": "cross_page_grid_system"}

    first_id, inserted, run = store.record_comparison_once(
        "vis-old", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="v1_native_dimension_consistency",
        deterministic=deterministic,
    )
    assert inserted is True and run == "vis-old"

    replay_id, replay_inserted, replay_run = store.record_comparison_once(
        "vis-old", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="v1_native_dimension_consistency",
        deterministic=deterministic,
    )
    assert replay_inserted is False and replay_id == first_id and replay_run == "vis-old"

    new_id, new_inserted, new_run = store.record_comparison_once(
        "vis-new", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="v1_native_dimension_consistency",
        deterministic=deterministic,
    )
    assert new_inserted is True and new_run == "vis-new" and new_id != first_id
    rows = db.conn.execute(
        "SELECT visual_run_id FROM visual_comparisons "
        "WHERE run_id = 'run-x' AND comparison_kind = 'v1_native_dimension_consistency' "
        "ORDER BY comparison_id"
    ).fetchall()
    assert [str(r[0]) for r in rows] == ["vis-old", "vis-new"]

    # A replay in the NEW run must dedupe against the newest row, not insert
    # again because the oldest identical claim lives in the old run.
    same_id, same_inserted, same_run = store.record_comparison_once(
        "vis-new", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="v1_native_dimension_consistency",
        deterministic=deterministic,
    )
    assert same_inserted is False and same_id == new_id and same_run == "vis-new"

    # V2/provider rows keep cross-run dedupe: a replay under another run does
    # not append a second row.
    v2_det = {"comparison_key": "v2-claim"}
    v2_first, v2_inserted, _ = store.record_comparison_once(
        "vis-old", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="cross_drawing", deterministic=v2_det,
    )
    assert v2_inserted is True
    v2_again, v2_again_inserted, v2_again_run = store.record_comparison_once(
        "vis-new", "run-x",
        source_page_uid="p1", target_page_uid="p2", relationship_edge_id=None,
        both_sides_examined=True, cmp=_cmp(), observation_id=None,
        comparison_kind="cross_drawing", deterministic=v2_det,
    )
    assert v2_again_inserted is False and v2_again == v2_first and v2_again_run == "vis-old"
    db.close()
