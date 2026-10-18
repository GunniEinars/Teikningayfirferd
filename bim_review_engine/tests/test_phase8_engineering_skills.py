"""Phase 8 Engineering Skills: contract, dimension consistency, evidence validation.

These tests are fully offline and deterministic. The dimension fixture mirrors the
SYNTH-ACCEPT-061 ground truth: a plan prints ``7200`` for grid A-B, an elevation
prints the equivalent ``7.2 m``, and a section prints the conflicting ``7500``.
"""

from __future__ import annotations

import json
import sqlite3

from bim_engine import skill_dimension, skill_evidence
from bim_engine.config import Config
from bim_engine.constants import (
    DIM_DIRECTION_HORIZONTAL,
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    SKILL_EVIDENCE_VALIDATION,
    VALID_OK,
    VALID_QUARANTINED,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.skills import SkillContext, default_registry
from bim_engine.storage import (
    Database,
    _SCHEMA_V1_SQL,
    _SCHEMA_V2_SQL,
    _SCHEMA_V3_SQL,
    _SCHEMA_V4_SQL,
    _SCHEMA_V5_SQL,
    _SCHEMA_V6_SQL,
    _SCHEMA_V7_SQL,
    _SCHEMA_V8_SQL,
)
from bim_engine.visual_controller import VisualController
from tests._seed import seed_run, span

W, H = 1191.0, 842.0


# ---------------------------------------------------------------------------
# Fixture: a 4-page drawing set (plan / elevation / section / notes)
# ---------------------------------------------------------------------------


def _axes_spans() -> list[dict]:
    s = []
    for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
        s.append(span(label, x, 84.0, x + 8.0, 99.0, 11.0, block_no=0, line_no=0, span_no=0))
    for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
        s.append(span(label, 58.0, y, 64.0, y + 15.0, 11.0, block_no=0, line_no=0, span_no=0))
    return s


def _dim_span(value: str, cx: float) -> dict:
    w = max(20.0, len(value) * 4.5)
    return span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0, block_no=3, line_no=0, span_no=0)


def _pages() -> list[dict]:
    plan = _axes_spans() + [_dim_span("7200", 297.0), _dim_span("5400", 537.0)]
    elev = _axes_spans() + [_dim_span("7.2 m", 295.0), _dim_span("5400", 537.0)]
    sect = _axes_spans() + [_dim_span("7500", 297.0), _dim_span("5400", 537.0)]
    notes = [span("Allar viddir i mm nema annad se tekid fram.", 40.0, 130.0, 300.0, 145.0, 9.5,
                  block_no=0, line_no=0, span_no=0)]
    return [
        {"rel_path": "90001-ST-101-00001-1-00-A01.pdf", "width": W, "height": H, "spans": plan},
        {"rel_path": "90001-ST-101-00002-1-00-A01.pdf", "width": W, "height": H, "spans": elev},
        {"rel_path": "90001-ST-101-00003-1-00-A01.pdf", "width": W, "height": H, "spans": sect},
        {"rel_path": "90001-ST-101-00006-1-00-A01.pdf", "width": W, "height": H, "spans": notes},
    ]


_IDS = {
    "90001-ST-101-00001-1-00-A01.pdf": "90001-ST-101-00001-1-00-A01",
    "90001-ST-101-00002-1-00-A01.pdf": "90001-ST-101-00002-1-00-A01",
    "90001-ST-101-00003-1-00-A01.pdf": "90001-ST-101-00003-1-00-A01",
    "90001-ST-101-00006-1-00-A01.pdf": "90001-ST-101-00006-1-00-A01",
}


def _seed_dimension_run(tmp_path) -> tuple[Database, Config, str, dict]:
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(db, _pages(), run_id="run-dim",
                               source_root=str(tmp_path / "src"))
    # Phase-2 drawing identities (as the indexer would persist them).
    for rel, puid in mapping.items():
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, _IDS[rel], _IDS[rel], _IDS[rel], "test", "agreement", "Grunnmynd",
             "1:50", 0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    # Relationship graph: plan <-> section, plan <-> elevation.
    nodes: dict[str, int] = {}
    for i, rel in enumerate(_IDS):
        puid = mapping[rel]
        cur = db.conn.execute(
            "INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label) "
            "VALUES (?,?,?,?,?)",
            (run_id, "page", rel, puid, rel),
        )
        nodes[rel] = int(cur.lastrowid)
    plan = mapping["90001-ST-101-00001-1-00-A01.pdf"]
    for other in ("90001-ST-101-00003-1-00-A01.pdf", "90001-ST-101-00002-1-00-A01.pdf"):
        db.conn.execute(
            "INSERT INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id, "
            "basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
            (run_id, "drawing_mentions_drawing", nodes["90001-ST-101-00001-1-00-A01.pdf"],
             nodes[other], "direct", 0.9, f"e-{other}"),
        )
    cfg = Config(data_dir=tmp_path / "data", source_root=tmp_path / "src")
    return db, cfg, run_id, mapping


# ---------------------------------------------------------------------------
# Skill contract / registry / routing
# ---------------------------------------------------------------------------


def test_registry_contract_has_both_skills():
    reg = default_registry()
    ids = {s.skill_id for s in reg.skills()}
    assert ids == {SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION}
    for s in reg.skills():
        assert s.skill_version and s.title_is and s.description


def test_routing_only_selects_applicable_skills():
    reg = default_registry()
    empty = SkillContext(page_uid="p0")
    assert reg.route(empty) == []
    rich = SkillContext(page_uid="p1", dimension_token_count=4,
                        comparable_dimension_count=2, relationship_edge_count=1)
    routed = {r.skill_id for r in reg.route(rich)}
    assert SKILL_DIMENSION_CONSISTENCY in routed
    # a page with dimensions but no relations still routes the dimension skill
    # (it has comparable native dimensions), but a page with neither is silent
    assert reg.route(SkillContext(page_uid="p2", relationship_edge_count=2)) != []


# ---------------------------------------------------------------------------
# Dimension consistency (deterministic)
# ---------------------------------------------------------------------------


def test_native_dimension_extraction_and_conflict(tmp_path):
    db, _cfg, run_id, mapping = _seed_dimension_run(tmp_path)
    default_unit = skill_dimension.detect_default_unit(db, run_id)
    assert default_unit == "mm"

    per_page = {}
    for rel, puid in mapping.items():
        per_page[puid] = skill_dimension.extract_native_dimensions(
            db, run_id, puid, _IDS[rel], default_unit=default_unit
        )
    plan_obs = per_page[mapping["90001-ST-101-00001-1-00-A01.pdf"]]
    ab = [o for o in plan_obs if o.element_identifier == "GRID A-B"]
    assert len(ab) == 1 and ab[0].value == 7200.0
    assert ab[0].direction == DIM_DIRECTION_HORIZONTAL

    # elevation "7.2 m" normalises to 7200 mm
    elev = per_page[mapping["90001-ST-101-00002-1-00-A01.pdf"]]
    elev_ab = [o for o in elev if o.element_identifier == "GRID A-B"][0]
    assert elev_ab.value == 7200.0 and elev_ab.unit == "mm"

    all_obs = [o for v in per_page.values() for o in v]
    connected = _connected_pairs(db, run_id)
    analysis = skill_dimension.compare_dimension_pairs(all_obs, connected_pairs=connected)
    assert len(analysis.conflicts) == 1
    conflict = analysis.conflicts[0]
    assert conflict.element_identifier == "GRID A-B"
    assert {conflict.source.raw_value, conflict.target.raw_value} == {"7200", "7500"}
    assert conflict.delta == 300.0
    # GT-3: the equivalent-unit measurement is EQUAL, never a conflict.
    assert any(
        a.raw_value in ("7200", "7.2 m") and b.raw_value in ("7200", "7.2 m")
        for a, b in analysis.equal_pairs
    )


def test_combined_dimension_strings_and_prose_are_not_dimensions(tmp_path):
    """A prose note or a combined string is never read as a single dimension."""
    db = Database(tmp_path / "d" / "b.sqlite3")
    db.init_schema()
    pages = [{
        "rel_path": "n.pdf", "width": W, "height": H,
        "spans": [
            span("2. Malsetning milli asa A-B: 7200.", 40, 300, 300, 316, 9.5),
            span("7200 / 5400", 260, 681, 340, 697, 12.0),
        ],
    }]
    run_id, mapping = seed_run(db, pages, run_id="run-prose")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["n.pdf"], "n", default_unit="mm"
    )
    assert obs == []


def test_single_digit_axis_labels_are_not_dimensions(tmp_path):
    db, _cfg, run_id, mapping = _seed_dimension_run(tmp_path)
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["90001-ST-101-00001-1-00-A01.pdf"],
        "90001-ST-101-00001-1-00-A01", default_unit="mm",
    )
    assert all(o.raw_value not in ("1", "2", "3", "A", "B", "C") for o in obs)


# ---------------------------------------------------------------------------
# Evidence & finding validation
# ---------------------------------------------------------------------------


def test_repetition_is_not_evidence():
    a = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="Skalarinn er rangur",
        evidence_text="Skalarinn er rangur",
        observed_value=None,
    )
    assert a.classification == EVID_UNSUPPORTED and a.materialize is False


def test_native_verified_fact_and_candidate_classification():
    fact = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=10.0, pdf_y=20.0,
        observed_value="7200", evidence_text="7200 between axes A-B",
        explanation_is="value read",
        native_text_corroborated=True,
    )
    assert fact.classification == EVID_VERIFIED_FACT and fact.materialize
    candidate = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=10.0, pdf_y=20.0,
        observed_value="7500", evidence_text="printed 7500",
        explanation_is="conflicts with the plan",
        related_drawings=["PLAN"],
    )
    assert candidate.classification == EVID_AI_SUPPORTED_CANDIDATE


def test_untrusted_status_is_never_materialised():
    a = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        observed_value="x", evidence_text="something here",
        explanation_is="claim", validation_status=VALID_QUARANTINED,
    )
    assert a.classification == EVID_UNSUPPORTED


# ---------------------------------------------------------------------------
# Integration: the skill stage materialises the GT-2 candidate, not GT-3
# ---------------------------------------------------------------------------


def _run_skill_stage(tmp_path, *, skills_enabled: bool):
    db, cfg, run_id, mapping = _seed_dimension_run(tmp_path)
    controller = VisualController(db, cfg)
    vrid, _tasks, _est = controller.plan(
        run_id, phase="discovery", skills_enabled=skills_enabled
    )
    # limit=0 runs no provider tasks but still finalises + runs the skill stage.
    outcome = controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True,
                             skills_enabled=skills_enabled)
    return db, controller, run_id, vrid, mapping, outcome


def test_skill_stage_surfaces_dimension_conflict(tmp_path):
    db, controller, run_id, vrid, mapping, outcome = _run_skill_stage(
        tmp_path, skills_enabled=True
    )
    findings = db.conn.execute(
        "SELECT * FROM visual_findings WHERE visual_run_id = ?", (vrid,)
    ).fetchall()
    dim = [f for f in findings if f["category"] == VCAT_DIMENSION_CONFLICT]
    assert len(dim) == 1
    f = dim[0]
    assert f["skill_id"] == SKILL_DIMENSION_CONSISTENCY
    assert f["skill_version"] == SKILL_DIMENSION_CONSISTENCY_VERSION
    assert f["severity"] == "inquiry"
    comparison = json.loads(f["comparison_json"])
    assert comparison["element_identifier"] == "GRID A-B"
    assert comparison["skill_id"] == SKILL_DIMENSION_CONSISTENCY
    assert comparison["evidence_classification"] == EVID_VERIFIED_FACT

    # GT-3 must NOT appear as a discrepancy: no finding mentions the equivalent
    # 7.2 m / 7200 pair.
    for other in findings:
        assert "7.2 m" not in (other["summary_is"] or "") + (other["detail_is"] or "")

    # Provenance: skill runs recorded; native dimensions persisted with skill id.
    skill_runs = db.conn.execute(
        "SELECT * FROM visual_skill_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchall()
    assert {r["skill_id"] for r in skill_runs} >= {
        SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION
    }
    dim_obs = db.conn.execute(
        "SELECT * FROM visual_observations WHERE visual_run_id = ? AND skill_id = ?",
        (vrid, SKILL_DIMENSION_CONSISTENCY),
    ).fetchall()
    assert len(dim_obs) >= 4
    assert all(o["comparison_type"] == "numeric_measurement" for o in dim_obs)


def test_skill_stage_is_idempotent_across_reruns(tmp_path):
    db, controller, run_id, vrid, mapping, _ = _run_skill_stage(tmp_path, skills_enabled=True)
    before = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()["n"]
    # A second run() over the same visual run must not duplicate findings/obs.
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)
    after = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()["n"]
    obs = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ? AND skill_id = ?",
        (vrid, SKILL_DIMENSION_CONSISTENCY),
    ).fetchone()["n"]
    skill_runs = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_skill_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert before == after == 1
    assert obs == 6  # plan(2) + elevation(2) + section(2); unchanged by the rerun
    assert skill_runs == 2


def test_historical_run_without_skills_is_not_reprocessed(tmp_path):
    """A run created without skills must not gain skill findings on a later run()."""
    db, cfg, run_id, mapping = _seed_dimension_run(tmp_path)
    controller = VisualController(db, cfg)
    vrid, _t, _e = controller.plan(run_id, phase="discovery", skills_enabled=False)
    # Even asking for skills at run time must not retroactively enable them.
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)
    n = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    runs = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_skill_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert n == 0
    assert runs == 0


# ---------------------------------------------------------------------------
# Schema migration (v8 -> v9) preserves historical data
# ---------------------------------------------------------------------------
#
# This test is deliberately self-contained: it builds a disposable, genuine
# schema-v8 database *inside the test's own temporary directory* from the frozen
# v1..v8 schema scripts, then proves that opening it writable applies the
# additive v9 migration without touching any historical row. It never reads or
# writes the shared installed fixture database (which has since been upgraded to
# v9 by live qualification), so it is reproducible on any machine and cannot
# mutate accepted data. See tests/test_migration.py for the same pattern applied
# to the earlier version boundaries.


def _make_v8_db(path) -> None:
    """A genuine, disposable schema-v8 database seeded with historical rows."""
    conn = sqlite3.connect(str(path))
    conn.executescript(
        _SCHEMA_V1_SQL + _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL
        + _SCHEMA_V5_SQL + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL
    )
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '8')")
    conn.execute("PRAGMA user_version = 8")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-v8','2026-01-01','C:/x',"
        "'completed','test',8,20)"
    )
    conn.execute(
        "INSERT INTO visual_runs(visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version, "
        "authorized, is_live, started_at) VALUES('vis-v8','run-v8','cross_comparison',"
        "'completed','4.0.0','4.0.0','4.0.0','test',8,1,0,'now')"
    )
    conn.execute(
        "INSERT INTO visual_observations(visual_run_id, run_id, page_uid, observation_type, "
        "text_seen, prompt_version, response_schema_version, input_fingerprint, "
        "validation_status, observation_fingerprint, created_at) "
        "VALUES('vis-v8','run-v8','p','visible_text','7200','4.0.0','4.0.0','f','validated',"
        "'obs-1','now')"
    )
    conn.execute(
        "INSERT INTO visual_findings(visual_run_id, run_id, fingerprint, category, title_is, "
        "summary_is, created_at, updated_at) "
        "VALUES('vis-v8','run-v8','fp-1','x','t','s','now','now')"
    )
    conn.commit()
    conn.close()


def test_migration_v8_to_current_preserves_rows(tmp_path):
    db_path = tmp_path / "v8.sqlite3"
    _make_v8_db(db_path)

    before = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    before.row_factory = sqlite3.Row
    n_find = before.execute("SELECT COUNT(*) n FROM visual_findings").fetchone()["n"]
    n_obs = before.execute("SELECT COUNT(*) n FROM visual_observations").fetchone()["n"]
    assert before.execute("PRAGMA user_version").fetchone()[0] == 8
    before.close()

    db = Database(db_path)  # writable open -> additive migration
    db.init_schema()
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert SCHEMA_VERSION >= 10
    assert db.conn.execute("SELECT COUNT(*) n FROM visual_findings").fetchone()["n"] == n_find
    assert db.conn.execute("SELECT COUNT(*) n FROM visual_observations").fetchone()["n"] == n_obs
    # historical rows keep skills disabled
    assert db.conn.execute(
        "SELECT COALESCE(SUM(skills_enabled),0) s FROM visual_runs"
    ).fetchone()["s"] == 0
    # the additive v9 provenance is present and left NULL for historical rows
    assert "skill_id" in {r[1] for r in db.conn.execute("PRAGMA table_info(visual_findings)")}
    assert "skill_version" in {r[1] for r in db.conn.execute("PRAGMA table_info(visual_observations)")}
    assert db.conn.execute(
        "SELECT skill_id, skill_version FROM visual_observations"
    ).fetchone()["skill_id"] is None
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM visual_skill_runs"
    ).fetchone()["n"] == 0
    # the additive v10 geometry/chained-dimension tables and the v11 candidate
    # audit table exist and are empty on a fresh installation
    tables = {
        r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"page_geometry", "dimension_chains", "dimension_candidates"} <= tables
    assert db.conn.execute("SELECT COUNT(*) n FROM page_geometry").fetchone()["n"] == 0
    assert db.conn.execute("SELECT COUNT(*) n FROM dimension_chains").fetchone()["n"] == 0
    assert db.conn.execute("SELECT COUNT(*) n FROM dimension_candidates").fetchone()["n"] == 0
    assert db.integrity_check() == "ok"
    db.close()


def _connected_pairs(db, run_id):
    node = {n["node_id"]: n for n in db.conn.execute(
        "SELECT * FROM relationship_nodes WHERE run_id = ?", (run_id,))}
    pairs = set()
    for e in db.conn.execute("SELECT * FROM relationship_edges WHERE run_id = ?", (run_id,)):
        if e["edge_type"] != "drawing_mentions_drawing":
            continue
        s, d = node.get(e["src_node_id"]), node.get(e["dst_node_id"])
        if s and d and s["page_uid"] != d["page_uid"]:
            pairs.add(frozenset((s["page_uid"], d["page_uid"])))
    return frozenset(pairs)


# ---------------------------------------------------------------------------
# Regression guards added after adversarial review
# ---------------------------------------------------------------------------


def _seed_text_run(tmp_path, texts: list[str], run_id: str):
    db = Database(tmp_path / "d" / f"{run_id}.sqlite3")
    db.init_schema()
    pages = [{
        "rel_path": "p.pdf", "width": W, "height": H,
        "spans": [span(t, 40, 100 + 20 * i, 300, 116 + 20 * i, 9.5)
                  for i, t in enumerate(texts)],
    }]
    rid, mapping = seed_run(db, pages, run_id=run_id)
    return db, rid, mapping["p.pdf"]


def test_default_unit_not_triggered_by_unrelated_mm_note(tmp_path):
    for i, note in enumerate(("Allar lagnir eru 110 mm ad thekju.",
                              "Nota skal 12 mm krossvið.", "mm")):
        db, rid, _ = _seed_text_run(tmp_path, [note], f"run-plumb-{i}")
        assert skill_dimension.detect_default_unit(db, rid) is None
    for i, note in enumerate(("Allar viddir i mm nema annad se tekid fram.",
                              "Víddir í mm", "All dimensions in mm")):
        db, rid, _ = _seed_text_run(tmp_path, [note], f"run-decl-{i}")
        assert skill_dimension.detect_default_unit(db, rid) == "mm"


def test_pages_without_relationship_edges_are_not_compared(tmp_path):
    # Two pages reuse the label "GRID A-B" but have no relationship edge.
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7200", 297.0)]},
        {"rel_path": "b.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7500", 297.0)]},
    ]
    db = Database(tmp_path / "x" / "b.sqlite3")
    db.init_schema()
    rid, mapping = seed_run(db, pages, run_id="run-noedge")
    obs = []
    for puid in mapping.values():
        obs += skill_dimension.extract_native_dimensions(db, rid, puid, "x", default_unit="mm")
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=frozenset())
    assert analysis.conflicts == []  # fail closed: no relatedness -> no comparison


def test_combined_comma_string_is_not_a_dimension(tmp_path):
    db, rid, puid = _seed_text_run(tmp_path, ["7200,5400"], "run-comma")
    assert skill_dimension.extract_native_dimensions(db, rid, puid, "x", default_unit="mm") == []


def test_null_coordinates_do_not_crash_extraction():
    class _Cur:
        def __init__(self, rows):
            self._rows = rows

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def fetchall(self):
            return self._rows

    class _Conn:
        def execute(self, sql, params=()):
            if "FROM pages" in sql:
                return _Cur([{"width_pt": W, "height_pt": H}])
            return _Cur([
                {"text": "A", "x0": None, "y0": None, "x1": None, "y1": None, "size": 10.0},
                {"text": "7200", "x0": None, "y0": None, "x1": None, "y1": None, "size": 10.0},
            ])

    class _FakeDB:
        def __init__(self):
            self.conn = _Conn()

    assert skill_dimension.extract_native_dimensions(
        _FakeDB(), "r", "p", "id", default_unit="mm"
    ) == []


def test_dimension_observation_coordinate_status_is_consistent():
    with_coords = skill_dimension.validate_dimension_observations(
        {"observations": [{"observation_type": "dimension", "text_seen": "7200",
                           "comparison_type": "numeric_measurement",
                           "element_identifier": "GRID A-B", "property": "span_length",
                           "unit": "mm", "direction": "horizontal",
                           "pdf_x": 10, "pdf_y": 20}]},
        page_uid="p", source_identifier="d", comparison_group="g", comparison_role="source",
    )[0]
    assert with_coords.coordinate_approximate is False
    assert with_coords.validation_status == VALID_OK
    no_coords = skill_dimension.validate_dimension_observations(
        {"observations": [{"observation_type": "dimension", "text_seen": "7200",
                           "comparison_type": "numeric_measurement",
                           "element_identifier": "GRID A-B", "property": "span_length"}]},
        page_uid="p", source_identifier="d", comparison_group="g", comparison_role="source",
    )[0]
    assert no_coords.coordinate_approximate is True
    assert no_coords.validation_status != VALID_OK


def test_repetition_with_observed_value_is_still_unsupported():
    a = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="The span is wrong here",
        evidence_text="The span is wrong here",
        observed_value="The span is wrong here",
    )
    assert a.classification == EVID_UNSUPPORTED and a.materialize is False


# ---------------------------------------------------------------------------
# Regression: adversarial-review findings (combined strings, units, evidence)
# ---------------------------------------------------------------------------


def test_classify_dimension_text_shared_rules():
    c = skill_dimension.classify_dimension_text
    for good in ("7,2 m", "7.2 m", "7200", "7500 mm", "0,5 m"):
        assert c(good).kind == "single", good
    for combined in ("7200,5400 mm", "7200 / 5400", "7200/5400", "7200,5400",
                     "7200 og 5400"):
        assert c(combined).kind == "combined", combined
    assert c("malasetning milli asa").kind == "invalid"


def test_combined_annotation_with_unit_is_quarantined(tmp_path):
    db, rid, puid = _seed_text_run(tmp_path, ["7200,5400 mm", "7200 / 5400 mm"], "run-comb")
    obs = skill_dimension.extract_native_dimensions(db, rid, puid, "x", default_unit="mm")
    # Neither is normalised into a single number.
    assert all(o.value != 7200.54 for o in obs)
    # Both are preserved (quarantined), never compared.
    assert len(obs) == 2
    assert all(not o.comparable() for o in obs)
    assert all(o.validation_status == VALID_QUARANTINED for o in obs)


def test_decimal_comma_and_dot_normalise_equally(tmp_path):
    db, rid, puid = _seed_text_run(tmp_path, ["7,2 m", "7.2 m"], "run-dec")
    obs = skill_dimension.extract_native_dimensions(db, rid, puid, "x", default_unit=None)
    assert len(obs) == 2
    assert all(o.value == 7200.0 and o.unit == "mm" for o in obs)


def test_model_unitless_observation_uses_declared_default():
    vo = skill_dimension.validate_dimension_observations(
        {"observations": [{"observation_type": "dimension", "text_seen": "7200",
                           "comparison_type": "numeric_measurement",
                           "element_identifier": "GRID A-B", "property": "span_length"}]},
        page_uid="p", source_identifier="d", comparison_group="g",
        comparison_role="source", default_unit="mm",
    )[0]
    assert vo.unit == "mm"
    assert vo.comparison["structured"]["unit_basis"] == "declared_default"
    # Without a declared default the unit stays unknown (never silently assumed).
    vo2 = skill_dimension.validate_dimension_observations(
        {"observations": [{"observation_type": "dimension", "text_seen": "7200",
                           "element_identifier": "GRID A-B"}]},
        page_uid="p", source_identifier="d", comparison_group="g",
        comparison_role="source", default_unit=None,
    )[0]
    assert vo2.unit is None


def test_model_combined_observation_is_quarantined():
    vo = skill_dimension.validate_dimension_observations(
        {"observations": [{"text_seen": "7200,5400 mm", "element_identifier": "GRID A-B",
                           "property": "span_length", "pdf_x": 10, "pdf_y": 20}]},
        page_uid="p", source_identifier="d", comparison_group="g",
        comparison_role="source", default_unit="mm",
    )[0]
    assert vo.validation_status == VALID_QUARANTINED
    assert vo.unit is None
    assert vo.comparison["structured"]["quarantined"] is True


def test_restatement_only_suppresses_non_independent_evidence():
    # Pure repetition is unsupported.
    same = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="The span is wrong here", evidence_text="The span is wrong here",
    )
    assert same.classification == EVID_UNSUPPORTED
    # Numbers added to a restatement are NOT independent verification, but the
    # observation is preserved (uncertain), not discarded.
    numeric = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="grid A-B is inconsistent",
        evidence_text="grid A-B is inconsistent: 7200 mm vs 7500 mm",
        related_drawings=["SHEET"],
    )
    assert numeric.classification == EVID_UNCERTAIN_OBSERVATION
    assert numeric.materialize is False
    # Genuinely independent (source/reference) evidence is retained.
    independent = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="grid A-B is inconsistent",
        evidence_text="grid A-B is inconsistent; measured against sheet 00003",
        observed_value="7200",
        related_drawings=["SHEET00003"],
    )
    assert independent.classification != EVID_UNSUPPORTED


def test_gt2_gt3_unaffected_by_hardening(tmp_path):
    """The qualified GT-2/GT-3 behaviour must survive the review fixes."""
    db, _cfg, run_id, mapping = _seed_dimension_run(tmp_path)
    default_unit = skill_dimension.detect_default_unit(db, run_id)
    obs = []
    for rel, puid in mapping.items():
        obs += skill_dimension.extract_native_dimensions(
            db, run_id, puid, _IDS[rel], default_unit=default_unit
        )
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=_connected_pairs(db, run_id))
    assert len(analysis.conflicts) == 1
    assert analysis.conflicts[0].element_identifier == "GRID A-B"
    assert {analysis.conflicts[0].source.raw_value, analysis.conflicts[0].target.raw_value} == {"7200", "7500"}
    assert any({a.raw_value, b.raw_value} == {"7200", "7.2 m"} for a, b in analysis.equal_pairs)


# ---------------------------------------------------------------------------
# Regression: second adversarial review (D1-D4)
# ---------------------------------------------------------------------------


def test_model_printed_unit_wins_and_mismatch_is_quarantined():
    from bim_engine.constants import DIM_DIRECTION_HORIZONTAL, VALID_QUARANTINED

    # The verbatim unit in text_seen wins over a separate declared field.
    vo = skill_dimension.validate_dimension_observations(
        {"observations": [{"text_seen": "7.2 m", "element_identifier": "GRID A-B"}]},
        page_uid="p", source_identifier="d", comparison_group="g", comparison_role="source",
    )[0]
    assert vo.unit == "m"
    assert vo.comparison["structured"]["normalized_value"] == 7200.0
    # A disagreement is quarantined, never silently resolved.
    bad = skill_dimension.validate_dimension_observations(
        {"observations": [{"text_seen": "7.2 m", "unit": "mm", "element_identifier": "GRID A-B"}]},
        page_uid="p", source_identifier="d", comparison_group="g", comparison_role="source",
    )[0]
    assert bad.validation_status == VALID_QUARANTINED


def test_numeric_observed_value_does_not_promote_a_restatement():
    a = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="grid A-B is inconsistent",
        evidence_text="grid A-B is inconsistent: 7200 mm vs 7500 mm",
        observed_value="7500", related_drawings=["SHEET"],
    )
    assert a.classification == EVID_UNCERTAIN_OBSERVATION and a.materialize is False
    filler = skill_evidence.assess_evidence(
        source_page_uid="p1", pdf_x=1.0, pdf_y=2.0,
        explanation_is="grid A-B is inconsistent",
        evidence_text="grid A-B is inconsistent here",
    )
    assert filler.classification == EVID_UNSUPPORTED


def test_native_quarantine_and_unit_basis_surface_on_persistence(tmp_path):
    import json as _json

    from bim_engine.constants import DIM_DIRECTION_HORIZONTAL, VALID_QUARANTINED
    from bim_engine.skill_dimension import DimensionObservation

    db, controller, run_id, vrid, mapping, _ = _run_skill_stage(tmp_path, skills_enabled=True)
    rows = db.conn.execute(
        "SELECT text_seen, comparison_json FROM visual_observations "
        "WHERE visual_run_id = ? AND skill_id = 'dimension_consistency' AND text_seen = '7200'",
        (vrid,),
    ).fetchall()
    assert rows
    structured = _json.loads(rows[0]["comparison_json"])["structured"]
    assert structured["unit_basis"] == "declared_default"

    qobs = DimensionObservation(
        page_uid=mapping["90001-ST-101-00001-1-00-A01.pdf"], source_identifier="X",
        raw_value="7200,5400 mm", value=0.0, unit="", family="ambiguous",
        direction=DIM_DIRECTION_HORIZONTAL, element_identifier="GRID A-B",
        property_name="measurement", pdf_x=1.0, pdf_y=2.0, evidence_text="q",
        validation_status=VALID_QUARANTINED,
    )
    vo = controller._dimension_validated_observation(qobs, page_uid=qobs.page_uid)
    assert vo.validation_status == VALID_QUARANTINED
    assert vo.comparison["structured"]["quarantined"] is True
