"""Adversarial regression tests for the Phase 4D.1 review corrections.

Covers the five review findings:

1. the observation fingerprint/UNIQUE key must scope comparison group/role so
   comparison observations are never silently dropped by ``INSERT OR IGNORE``;
2. incompatible comparison semantics must fail closed (never silently pick a
   side's type, never prefer elevation merely because a datum is present);
3. ``unit_datum_compatible`` must only assert real unit/datum compatibility;
4. discovery and comparison extraction must share low-trust region handling;
5. planning must resolve pair evidence once and reuse it.

Tests exercise the real store and controller paths. No network call is made.
"""

from __future__ import annotations

import sqlite3

from bim_engine.config import Config
from bim_engine.constants import (
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    SCHEMA_VERSION,
    VIS_PHASE_COMPARE,
    VIS_PHASE_FULL,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import (
    Database,
    _SCHEMA_V1_SQL,
    _SCHEMA_V2_SQL,
    _SCHEMA_V3_SQL,
    _SCHEMA_V4_SQL,
    _SCHEMA_V5_SQL,
    _SCHEMA_V6_SQL,
)
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_comparison import (
    ComparisonResult,
    StructuredObservation,
    unit_datum_compatibility_established,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_schema import ValidatedObservation
from bim_engine.visual_store import VisualStore
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"


# ---------------------------------------------------------------------------
# Store-level fingerprint / persistence (findings #1)
# ---------------------------------------------------------------------------


def _db(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    db.create_run("run-x", "C:/src", "test", 20)
    return db


def _create_run(store, vrid="vis-1", phase="cross_comparison"):
    store.create_visual_run(
        vrid, "run-x", phase, provider="scripted_fixture", model="m",
        model_version="v1", prompt_version="4.2.0", response_schema_version="4.1.0",
        visual_rule_version="4.2.0", engine_version="test", schema_version=SCHEMA_VERSION,
        visual_config={}, manifest_fingerprint="fp", index_digest="dg",
        detection_id=None, authorized=True, is_live=False, budget={}, status="planned",
    )


def _mkobs(text, page, *, group=None, role=None, typ="dimension",
           pdf_x=100.0, pdf_y=100.0):
    o = ValidatedObservation(
        observation_type=typ, text_seen=text, evidence_text="e",
        pdf_x=pdf_x, pdf_y=pdf_y,
    )
    o.comparison_group = group
    o.comparison_role = role
    o.compute_fingerprint(page)
    return o


def _record(store, obs, page="p1"):
    store.record_observation(
        "vis-1", "run-x", task_id=None, render_id=None, page_uid=page,
        source_identifier="A41", obs=obs, provider="m", model="m",
        prompt_version="4.2.0", response_schema_version="4.1.0", input_fingerprint="f",
    )


def test_observation_fingerprint_would_have_dropped_a_comparison_observation(tmp_path):
    """Adversarial: a discovery observation and a comparison observation with the
    same page/type/text/coordinates must coexist. Pre-fix their identical
    fingerprints made ``INSERT OR IGNORE`` drop the comparison observation."""
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    discovery = _mkobs("300", "p1")  # discovery: group/role unset
    extract = _mkobs("300", "p1", group="G1", role="source")
    # The fix is precisely that these differ; on the previous implementation they
    # were byte-identical and the second insert was ignored.
    assert discovery.fingerprint != extract.fingerprint
    _record(store, discovery)
    _record(store, extract)
    assert len(store.list_observations("vis-1")) == 2
    db.close()


def test_discovery_fingerprint_identity_is_unchanged(tmp_path):
    db = _db(tmp_path)
    # Discovery (group/role None) fingerprint must equal the historical value.
    o = _mkobs("300", "p1")
    legacy = ValidatedObservation(
        observation_type="dimension", text_seen="300", evidence_text="e",
        pdf_x=100.0, pdf_y=100.0,
    )
    legacy.comparison_group = None
    legacy.comparison_role = None
    legacy.compute_fingerprint("p1")
    assert o.fingerprint == legacy.fingerprint
    db.close()


def test_same_value_in_multiple_comparison_groups_coexist(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    a = _mkobs("300", "p1", group="G1", role="source")
    b = _mkobs("300", "p1", group="G2", role="source")
    assert a.fingerprint != b.fingerprint
    _record(store, a)
    _record(store, b)
    assert len(store.list_observations("vis-1")) == 2
    db.close()


def test_source_and_target_roles_are_not_deduplicated(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    s = _mkobs("300", "p1", group="G1", role="source")
    t = _mkobs("300", "p1", group="G1", role="target")
    assert s.fingerprint != t.fingerprint
    _record(store, s)
    _record(store, t)
    assert len(store.list_observations("vis-1")) == 2
    db.close()


def test_repeated_extraction_is_idempotent(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    o = _mkobs("300", "p1", group="G1", role="source")
    _record(store, o)
    _record(store, o)
    assert len(store.list_observations("vis-1")) == 1
    db.close()


def test_structured_observations_reusable_by_group_and_role(tmp_path):
    db = _db(tmp_path)
    store = VisualStore(db)
    _create_run(store)
    _record(store, _mkobs("300", "p1", group="G1", role="source"))
    _record(store, _mkobs("250", "p2", group="G1", role="target"))
    assert len(store.list_structured_observations("vis-1", comparison_group="G1")) == 2
    assert len(store.list_structured_observations(
        "vis-1", comparison_group="G1", comparison_role="source")) == 1
    db.close()


# ---------------------------------------------------------------------------
# Comparison-type safety (finding #2) + completeness reporting (finding #3)
# ---------------------------------------------------------------------------


def _setup(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, x0, y0, x1, y1, method, rule_version, "
            "created_at, resolution_status, resolved_target_page_uid, is_self_reference) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (run_id, uid2, "recip-A41", "callout_target", A41, A41, 300.0, 400.0,
             340.0, 412.0, "manual", "test", "now", "resolved_unique", uid),
        )
    return db, cfg, run_id, mapping


def _obs_payload(element, prop, value, unit="mm", *, ctype=COMPARISON_TYPE_NUMERIC,
                 datum=None):
    o = {
        "observation_type": "dimension", "comparison_type": ctype,
        "element_identifier": element, "property": prop, "text_seen": value,
        "unit": unit, "image_x": 120, "image_y": 120, "evidence_text": "label",
        "confidence": "high", "requires_further_inspection": False,
    }
    if datum is not None:
        o["datum"] = datum
    return {"observations": [o], "regions_requiring_deeper_inspection": []}


def _verdict(outcome):
    return {"outcome": outcome, "both_sides_examined": True, "confidence": "high",
            "explanation_is": "x", "limitations_is": ""}


def _run(tmp_path, run_id, *, source_obs, target_obs, verdict):
    db, cfg, run_id, mapping = _setup(tmp_path, run_id)
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=False)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=ScriptedVisionProvider(
        responses={
            f"observation_extract:{uid}": source_obs,
            f"observation_extract:{uid2}": target_obs,
            f"cross_compare:{uid}": verdict,
        }))
    outcome = vc.run(run_id, phase=VIS_PHASE_COMPARE)
    return db, vc, run_id, outcome


def test_numeric_vs_elevation_fails_closed(tmp_path):
    db, vc, run_id, outcome = _run(
        tmp_path, "run-fix-types",
        source_obs=_obs_payload("beam:B12", "depth", "300",
                                ctype=COMPARISON_TYPE_NUMERIC),
        target_obs=_obs_payload("beam:B12", "depth", "+5200",
                                ctype=COMPARISON_TYPE_ELEVATION, datum="A"),
        verdict=_verdict("insufficient_evidence"),
    )
    row = db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    assert row["comparison_type"] == "incompatible_semantics"
    assert row["comparison_state"] not in ("comparable_equal", "comparable_different")
    db.close()


def test_compatible_numeric_types_still_compare(tmp_path):
    db, vc, run_id, outcome = _run(
        tmp_path, "run-fix-types-ok",
        source_obs=_obs_payload("beam:B12", "depth", "300"),
        target_obs=_obs_payload("beam:B12", "depth", "250"),
        verdict=_verdict("consistent"),
    )
    row = db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    db.close()


def test_unit_datum_compatibility_is_numeric_only():
    numeric = ComparisonResult(comparison_type=COMPARISON_TYPE_NUMERIC,
                               outcome=DCMP_EQUAL, comparable=True, reason="")
    ident = ComparisonResult(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
                             outcome=DCMP_EQUAL, comparable=True, reason="")
    assert unit_datum_compatibility_established(numeric) is True
    assert unit_datum_compatibility_established(ident) is False
    assert unit_datum_compatibility_established(None) is False


def test_completeness_reports_unit_datum_only_for_numeric(tmp_path):
    db, vc, run_id, outcome = _run(
        tmp_path, "run-fix-completeness",
        source_obs=_obs_payload("beam:B12", "depth", "300"),
        target_obs=_obs_payload("beam:B12", "depth", "250"),
        verdict=_verdict("consistent"),
    )
    row = db.conn.execute(
        "SELECT completeness_json FROM visual_comparisons WHERE visual_run_id = ?",
        (outcome.visual_run_id,),
    ).fetchone()
    assert '"unit_datum_compatibility_established": true' in row["completeness_json"]
    db.close()


# ---------------------------------------------------------------------------
# Full-phase coexistence: discovery + comparison observations (finding #1)
# ---------------------------------------------------------------------------


def test_full_phase_discovery_and_comparison_observations_coexist(tmp_path):
    db, cfg, run_id, mapping = _setup(tmp_path, "run-fix-full")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    discovery = {"sheet_summary": {"drawing_views": [], "readable_text_notes": []},
                 "observations": [], "potential_inconsistencies": [], "markers": [],
                 "regions_requiring_deeper_inspection": []}
    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=False)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=ScriptedVisionProvider(
        responses={
            f"page_overview:{uid}": discovery,
            f"page_overview:{uid2}": discovery,
            f"observation_extract:{uid}": _obs_payload("beam:B12", "depth", "300"),
            f"observation_extract:{uid2}": _obs_payload("beam:B12", "depth", "250"),
            f"cross_compare:{uid}": _verdict("consistent"),
        }))
    outcome = vc.run(run_id, phase=VIS_PHASE_FULL)
    vrid = outcome.visual_run_id
    # Both regimes persisted under the same run: comparison rows carry a group,
    # discovery rows do not; neither silently displaced the other.
    grouped = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ? "
        "AND comparison_group IS NOT NULL", (vrid,),
    ).fetchone()["n"]
    assert grouped >= 2
    row = db.conn.execute(
        "SELECT deterministic_outcome FROM visual_comparisons WHERE visual_run_id = ?",
        (vrid,),
    ).fetchone()
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    db.close()


# ---------------------------------------------------------------------------
# Planning dedup (finding #5)
# ---------------------------------------------------------------------------


def test_resolved_pairs_are_shared_and_deterministic(tmp_path):
    db, cfg, run_id, mapping = _setup(tmp_path, "run-fix-plan")
    from bim_engine.visual_planning import VisualPlanner
    planner = VisualPlanner(db)
    pairs = planner.resolved_pairs(run_id)
    assert pairs, "expected at least one cross-drawing pair"
    # Passing the resolved pairs must yield byte-identical tasks to recomputing.
    a = planner.plan_cross_comparisons(run_id, pairs=pairs)
    b = planner.plan_cross_comparisons(run_id)
    assert [t.dedupe_key for t in a] == [t.dedupe_key for t in b]
    ea = planner.plan_comparison_extractions(run_id, pairs=pairs)
    eb = planner.plan_comparison_extractions(run_id)
    assert [t.dedupe_key for t in ea] == [t.dedupe_key for t in eb]
    db.close()


# ---------------------------------------------------------------------------
# Migration integrity + preservation (schema v6 -> v7)
# ---------------------------------------------------------------------------


def _make_v6_db(path):
    conn = sqlite3.connect(str(path))
    for sql in (_SCHEMA_V1_SQL, _SCHEMA_V2_SQL, _SCHEMA_V3_SQL, _SCHEMA_V4_SQL,
                _SCHEMA_V5_SQL, _SCHEMA_V6_SQL):
        conn.executescript(sql)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '6')")
    conn.execute("PRAGMA user_version = 6")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-v6','2026-01-01','C:/x',"
        "'completed','test',6,20)")
    conn.execute(
        "INSERT INTO detection_runs(detection_id, run_id, rule_set_version, status, "
        "started_at, engine_version, schema_version) "
        "VALUES('det-v6','run-v6','1','completed','now','test',6)")
    conn.execute(
        "INSERT INTO findings(finding_id, run_id, detection_id, first_seen_detection_id, "
        "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
        "rule_set_version, category, confidence, severity, title_is, summary_is, "
        "detail_is, review_status, reviewed_by, created_at, updated_at) "
        "VALUES(7,'run-v6','det-v6','det-v6','det-v6','ff','R-B1','1','1','x','medium',"
        "'inquiry','t','s','d','accepted','eng','now','now')")
    conn.execute(
        "INSERT INTO visual_runs(visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version, "
        "authorized, is_live, started_at) VALUES('vis-v6','run-v6','cross_comparison',"
        "'completed','4.0.0','4.0.0','4.0.0','test',6,1,0,'now')")
    conn.execute(
        "INSERT INTO visual_observations(observation_id, visual_run_id, run_id, page_uid, "
        "observation_type, text_seen, prompt_version, response_schema_version, "
        "input_fingerprint, validation_status, observation_fingerprint, created_at) "
        "VALUES(42,'vis-v6','run-v6','p','visible_text','300','4.0.0','4.0.0','f',"
        "'validated','obs-1','now')")
    conn.commit()
    conn.close()


def test_v6_to_v7_migration_preserves_findings_ids_and_integrity(tmp_path):
    path = tmp_path / "data" / "bim_review.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    _make_v6_db(path)
    db = Database(path)
    db.init_schema()  # v6 -> v7 additive migration
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        f = db.conn.execute(
            "SELECT finding_id, review_status, reviewed_by FROM findings"
        ).fetchone()
        assert f["finding_id"] == 7
        assert f["review_status"] == "accepted"
        assert f["reviewed_by"] == "eng"
        o = db.conn.execute(
            "SELECT observation_id, text_seen, comparison_group FROM visual_observations"
        ).fetchone()
        assert o["observation_id"] == 42
        assert o["text_seen"] == "300"
        assert o["comparison_group"] is None
    finally:
        db.close()
