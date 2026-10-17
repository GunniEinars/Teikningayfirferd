"""Native tagged-level extraction and cross-drawing comparison (real-evidence gap).

The two real SLN21 elevation sheets print the same named levels
(``+59.75_TS50`` …); the plan prints only bare levels (``+40.610``). This module
proves the deterministic rule:

* a **tagged** level is element-bound by its printed tag and compared only across
  related sheets that declare the same project datum;
* a **bare** level, a section-marker glyph, a drawing-frame tick or an unrelated
  numeric annotation is never admitted as a level comparison;
* equal values are reported as compared (not as a finding);
* an unknown/mismatched datum refuses the comparison instead of guessing.
"""

from __future__ import annotations

from bim_engine import skill_dimension
from bim_engine.constants import (
    COMPARISON_TYPE_ELEVATION,
    DIM_BASIS_NATIVE_LEVEL,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestration import SCOPE_PAGE, AnalysisRequirement
from bim_engine.skill_evidence import EVID_VERIFIED_FACT
from bim_engine.specialist_planning import (
    _ExecContext,
    _execute_dimension_consistency,
    _execute_evidence_validation,
    build_shared_analysis,
)
from bim_engine.storage import Database
from bim_engine.v2_engineering_policy import native_corroboration_for_basis
from tests._seed import seed_run, span

W, H = 2384.0, 1684.0


def _level(value: str, x: float = 300.0, y: float = 300.0) -> dict:
    return span(value, x, y, x + 60, y + 14, 9.0, block_no=2, line_no=0, span_no=0)


def _seed(tmp_path, *, project_number: str = "21031", relation: bool = True):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "21031-TC-902-20000-3-ZZ-001.pdf",
            "width": W,
            "height": H,
            "spans": [
                # Real in-drawing axes: they would bracket an ordinary token, so
                # the untagged-level negative below is not vacuous.
                span("A", 300.0, 100.0, 308.0, 114.0, 9.0, block_no=0, line_no=0, span_no=0),
                span("B", 900.0, 100.0, 908.0, 114.0, 9.0, block_no=0, line_no=1, span_no=0),
                span("1", 100.0, 400.0, 108.0, 414.0, 9.0, block_no=0, line_no=2, span_no=0),
                span("2", 100.0, 900.0, 108.0, 914.0, 9.0, block_no=0, line_no=3, span_no=0),
                _level("+59.75_TS50", 300.0, 300.0),
                _level("+41.10_TS.10", 300.0, 360.0),
                # An untagged level: same printed number, but no level identity.
                _level("+40.610", 600.0, 500.0),
                # A section-marker-like glyph and a frame tick: never levels.
                span("TS.10", 500.0, 500.0, 525.0, 514.0, 9.0, block_no=2, line_no=1, span_no=0),
                span("A", 20.0, 20.0, 28.0, 34.0, 9.0, block_no=0, line_no=4, span_no=0),
            ],
        },
        {
            "rel_path": "21031-TC-902-20000-3-ZZ-002.pdf",
            "width": W,
            "height": H,
            "spans": [
                _level("+59.75_TS50", 900.0, 800.0),
                _level("+41.10_TS.10", 900.0, 860.0),
                _level("+40.610", 900.0, 920.0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-level")
    for puid in mapping.values():
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", project_number, "test", 0.9, f"h-{project_number}"),
        )
    db.conn.commit()
    pairs = frozenset()
    if relation:
        pairs = frozenset({frozenset(mapping.values())})
    return db, run_id, mapping, pairs


def _extract_all(db, run_id, mapping):
    out = []
    for rel, puid in mapping.items():
        out.extend(
            skill_dimension.extract_native_dimensions(
                db, run_id, puid, rel.rsplit(".pdf", 1)[0]
            )
        )
    return out


def test_tagged_level_is_element_bound_with_project_datum(tmp_path):
    db, run_id, mapping, _ = _seed(tmp_path)
    obs = _extract_all(db, run_id, mapping)
    levels = [o for o in obs if o.family == "level"]
    # Four tagged readings (two per sheet) plus two preserved untagged levels.
    assert len(levels) == 6
    assert len([o for o in levels if o.element_identifier]) == 4
    ts50 = [o for o in levels if o.element_identifier == "TS50"]
    assert len(ts50) == 2
    assert all(o.value == 59750.0 and o.unit == "mm" for o in ts50)
    assert all(o.direction == "level" for o in ts50)
    assert all(o.datum == "project:21031" for o in ts50)
    assert all(o.basis == "native_text_level_annotation" for o in ts50)
    assert all(o.comparable() for o in ts50)
    # Provenance is the located native span, not a page-level inference.
    assert all(o.source_identifier for o in ts50)
    assert all(o.pdf_x is not None and o.pdf_y is not None for o in ts50)
    assert all("pt" in o.evidence_text and "datum project:21031" in o.evidence_text for o in ts50)
    ts10 = [o for o in levels if o.element_identifier == "TS.10"]
    assert len(ts10) == 2 and all(o.value == 41100.0 for o in ts10)


def test_bare_level_and_marker_glyphs_are_not_admitted_as_levels(tmp_path):
    db, run_id, mapping, _ = _seed(tmp_path)
    obs = _extract_all(db, run_id, mapping)
    bare = [o for o in obs if o.raw_value == "+40.610"]
    assert bare and all(o.family == "level" for o in bare)
    assert all(o.element_identifier is None and o.comparable() is False for o in bare)
    assert all(o.basis == DIM_BASIS_NATIVE_LEVEL for o in bare)
    # The first bare level sits between real in-drawing axes A-B/1-2; it must
    # never be rebound as a grid span (which would make it comparable).
    assert all(o.element_identifier is None for o in bare)
    assert all(o.raw_value not in ("TS.10", "A") for o in obs)


def test_signed_numeric_forms_never_become_grid_spans(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    axes = [
        span("A", 300.0, 100.0, 308.0, 114.0, 9.0, block_no=0, line_no=0, span_no=0),
        span("B", 900.0, 100.0, 908.0, 114.0, 9.0, block_no=0, line_no=1, span_no=0),
        span("1", 100.0, 400.0, 108.0, 414.0, 9.0, block_no=0, line_no=2, span_no=0),
        span("2", 100.0, 900.0, 108.0, 914.0, 9.0, block_no=0, line_no=3, span_no=0),
    ]
    tokens = ("+40", "+40.6100", "+40.610 m", "-12.5")
    pages = [
        {
            "rel_path": "a.pdf",
            "width": W,
            "height": H,
            "spans": axes
            + [_level(t, 500.0, 500.0 + i * 30) for i, t in enumerate(tokens)]
            # Positive control: an ordinary unsigned dimension in the same axes
            # must still bind, proving the axis fixture is live.
            + [span("7200", 500.0, 700.0, 540.0, 714.0, 9.0, block_no=3, line_no=0, span_no=0)],
        },
        {
            "rel_path": "b.pdf",
            "width": W,
            "height": H,
            "spans": axes
            + [_level(t, 700.0, 500.0 + i * 30) for i, t in enumerate(tokens)]
            + [span("7200", 700.0, 700.0, 740.0, 714.0, 9.0, block_no=3, line_no=0, span_no=0)],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-signed")
    for puid in mapping.values():
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", "21031", "test", 0.9, "h-signed"),
        )
    db.conn.commit()
    obs = _extract_all(db, run_id, mapping)
    bare = [o for o in obs if o.raw_value in tokens]
    assert len(bare) == len(tokens) * 2
    assert all(o.family == "level" for o in bare)
    assert all(o.element_identifier is None and o.comparable() is False for o in bare)
    ordinary = [o for o in obs if o.raw_value == "7200"]
    assert len(ordinary) == 2
    assert all(o.element_identifier == "GRID A-B" and o.comparable() for o in ordinary)
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset({frozenset(mapping.values())})
    )
    assert not analysis.conflicts
    assert len(analysis.equal_pairs) == 1  # the ordinary 7200 pair only


def test_same_tagged_level_on_related_sheets_compares_equal(tmp_path):
    db, run_id, mapping, pairs = _seed(tmp_path)
    obs = _extract_all(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=pairs)
    assert not analysis.conflicts
    equal_ts50 = [
        (a, b)
        for a, b in analysis.equal_pairs
        if a.element_identifier == "TS50" and b.element_identifier == "TS50"
    ]
    assert len(equal_ts50) == 1
    a, b = equal_ts50[0]
    assert a.value == b.value == 59750.0
    assert a.page_uid != b.page_uid
    assert a.datum == b.datum == "project:21031"
    # The untagged levels are preserved as refused observations, not compared.
    assert any(o.raw_value == "+40.610" for o in analysis.incomparable)


def test_unrelated_sheets_are_never_compared(tmp_path):
    db, run_id, mapping, _ = _seed(tmp_path, relation=False)
    obs = _extract_all(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=frozenset())
    assert not analysis.equal_pairs and not analysis.conflicts
    assert analysis.comparable_observations  # but no relationship edge admits a pair
    # Coverage: the attempt is recorded as refused, not silently dropped.
    refused_tags = {a.element_identifier for a, _ in analysis.refused_unrelated}
    assert {"TS50", "TS.10"} <= refused_tags


def test_different_project_datum_refuses_the_comparison(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 300, 300)]},
        {"rel_path": "b.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 900, 900)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-datum")
    for puid, number in zip(mapping.values(), ("21031", "99999")):
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", number, "test", 0.9, f"h-{number}"),
        )
    db.conn.commit()
    obs = _extract_all(db, run_id, mapping)
    levels = [o for o in obs if o.family == "level"]
    assert len(levels) == 2 and all(o.comparable() for o in levels)
    assert {o.datum for o in levels} == {"project:21031", "project:99999"}
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset({frozenset(mapping.values())})
    )
    assert not analysis.equal_pairs and not analysis.conflicts
    # The refusal is recorded as an incompatible related pair, not silently lost.
    assert len(analysis.incompatible_pairs) == 1
    assert analysis.incompatible_pairs[0][0].element_identifier == "TS50"


def test_level_inside_title_block_is_not_read(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{
        "rel_path": "tb.pdf", "width": W, "height": H,
        "spans": [_level("+99.99_TS99", 0.8 * W, 0.8 * H)],
    }]
    run_id, mapping = seed_run(db, pages, run_id="run-tb")
    obs = skill_dimension.extract_native_dimensions(db, run_id, mapping["tb.pdf"], "tb")
    assert not [o for o in obs if o.element_identifier == "TS99"]


def test_tagged_level_conflict_is_native_corroborated_elevation(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 300, 300)]},
        {"rel_path": "b.pdf", "width": W, "height": H, "spans": [_level("+59.85_TS50", 900, 900)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-conflict")
    for puid in mapping.values():
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", "21031", "test", 0.9, "h-conflict"),
        )
    db.conn.commit()
    obs = _extract_all(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset({frozenset(mapping.values())})
    )
    assert len(analysis.conflicts) == 1
    conflict = analysis.conflicts[0]
    assert conflict.element_identifier == "TS50"
    assert conflict.delta == 100.0
    assert conflict.comparison.comparison_type == COMPARISON_TYPE_ELEVATION
    assert conflict.source.datum == conflict.target.datum == "project:21031"
    # Both sides are native text, so the V2 policy must not classify the
    # candidate as an unsupported self-restatement.
    assert native_corroboration_for_basis(conflict.source.basis) is True
    assert native_corroboration_for_basis(conflict.target.basis) is True


def test_level_conflict_passes_the_v2_evidence_materialisation_gate(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 300, 300)]},
        {"rel_path": "b.pdf", "width": W, "height": H, "spans": [_level("+59.85_TS50", 900, 900)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-level-gate")
    for puid in mapping.values():
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", "21031", "test", 0.9, "h-gate"),
        )
    db.conn.commit()
    obs = _extract_all(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset({frozenset(mapping.values())})
    )
    conflict = {**analysis.conflicts[0].to_dict(), "kind": "conflicting_dimension"}
    requirement = AnalysisRequirement(
        requirement_id="req-level-evidence",
        question="validate the level candidate",
        scope=SCOPE_PAGE,
        skill_id=SKILL_EVIDENCE_VALIDATION,
        skill_version="1.0.0",
        page_uid=conflict["source"]["page_uid"],
    )
    ctx = _ExecContext(
        db=None,
        run_id=run_id,
        collection=None,
        graph=None,
        requirement=requirement,
        availability=None,
        analysis=analysis,
        prior_contradictions=(conflict,),
    )
    outcome = _execute_evidence_validation(ctx)
    assert len(outcome.observations) == 1
    assessment = outcome.observations[0]
    assert assessment["materialize"] is True
    assert assessment["classification"] == EVID_VERIFIED_FACT


def test_refused_and_unpaired_are_disjoint(tmp_path):
    db, run_id, mapping, _ = _seed(tmp_path, relation=False)
    obs = _extract_all(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=frozenset())
    refused_ids = {id(o) for pair in analysis.refused_unrelated for o in pair}
    unpaired_ids = {id(o) for o in analysis.unpaired}
    assert refused_ids
    assert refused_ids.isdisjoint(unpaired_ids)


def test_comparable_level_without_counterpart_is_reported_unpaired(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS99", 300, 300)]}]
    run_id, mapping = seed_run(db, pages, run_id="run-unpaired")
    db.conn.execute(
        "INSERT INTO titleblock_fields "
        "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
        "VALUES (?,?,?,?,?,?,?)",
        (run_id, mapping["a.pdf"], "project_number", "21031", "test", 0.9, "h-unpaired"),
    )
    db.conn.commit()
    obs = skill_dimension.extract_native_dimensions(db, run_id, mapping["a.pdf"], "a")
    analysis = skill_dimension.compare_dimension_pairs(obs, connected_pairs=frozenset())
    assert [o.element_identifier for o in analysis.unpaired] == ["TS99"]
    assert not analysis.refused_unrelated


def test_canonical_collection_and_planner_paths_preserve_level_datum(tmp_path):
    """The production projection (not just the raw extractor) keeps the datum."""
    db, run_id, mapping, pairs = _seed(tmp_path)
    collection = build_collection_model(db, run_id)
    levels = [
        d
        for drawing in collection.drawings
        for d in drawing.dimensions
        if d.family == "level"
    ]
    assert levels and all(d.datum == "project:21031" for d in levels)
    assert all(d.comparable for d in levels if d.element_identifier)
    assert all(not d.comparable for d in levels if not d.element_identifier)
    analysis = build_shared_analysis(collection, connected_pairs=pairs)
    assert {(a.element_identifier, b.element_identifier) for a, b in analysis.equal_pairs} == {
        ("TS50", "TS50"),
        ("TS.10", "TS.10"),
    }


def test_non_string_project_number_fails_closed(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 300, 300)]}]
    run_id, mapping = seed_run(db, pages, run_id="run-baddatum")
    db.conn.execute(
        "INSERT INTO titleblock_fields "
        "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
        "VALUES (?,?,?,?,?,?,?)",
        # SQLite binds bytes as BLOB (a non-text legacy value).
        (run_id, mapping["a.pdf"], "project_number", b"21031", "test", 0.9, "h-baddatum"),
    )
    db.conn.commit()
    obs = skill_dimension.extract_native_dimensions(db, run_id, mapping["a.pdf"], "a")
    level = [o for o in obs if o.family == "level"]
    assert len(level) == 1
    assert level[0].datum is None
    assert level[0].comparable() is False


def test_page_scope_level_reading_exposes_datum_and_location(tmp_path):
    db, run_id, mapping, pairs = _seed(tmp_path)
    collection = build_collection_model(db, run_id)
    analysis = build_shared_analysis(collection, connected_pairs=pairs)
    page_uid = mapping["21031-TC-902-20000-3-ZZ-001.pdf"]
    requirement = AnalysisRequirement(
        requirement_id="req-level-page",
        question="read the page's native dimensions",
        scope=SCOPE_PAGE,
        skill_id=SKILL_DIMENSION_CONSISTENCY,
        skill_version="1.1.0",
        page_uid=page_uid,
    )
    ctx = _ExecContext(
        db=None,
        run_id=run_id,
        collection=collection,
        graph=None,
        requirement=requirement,
        availability=None,
        analysis=analysis,
        prior_contradictions=(),
    )
    outcome = _execute_dimension_consistency(ctx)
    level = next(
        o for o in outcome.observations
        if o.get("family") == "level" and o.get("element_identifier") == "TS50"
    )
    assert level["datum"] == "project:21031"
    assert level["basis"] == DIM_BASIS_NATIVE_LEVEL
    assert level["unit_basis"] == "level_notation_metres"
    assert "source_identifier" in level
    assert level["pdf_x"] is not None and level["pdf_y"] is not None
    assert level["comparable"] is True


def test_missing_project_number_keeps_level_incomparable(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "a.pdf", "width": W, "height": H, "spans": [_level("+59.75_TS50", 300, 300)]}]
    run_id, mapping = seed_run(db, pages, run_id="run-nodatum")
    obs = skill_dimension.extract_native_dimensions(db, run_id, mapping["a.pdf"], "a")
    level = [o for o in obs if o.family == "level"]
    assert len(level) == 1
    assert level[0].datum is None
    assert level[0].comparable() is False
