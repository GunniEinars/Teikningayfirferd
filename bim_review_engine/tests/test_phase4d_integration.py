"""Phase 4D integration regression tests (offline).

These tests exercise the *production* cross-drawing comparison path
(``VisualController._store_comparison`` -> ``_deterministic_comparison``), not a
standalone comparison helper. They prove that model-observed numeric and
elevation values are automatically fed into the deterministic comparison layer,
that comparability (element/property/unit/datum) is required before a difference
is reported, and that missing identity yields ``insufficient_evidence`` rather
than an invented comparison.

No live API call is made and no real drawing is used.
"""

from __future__ import annotations

from bim_engine.config import Config
from bim_engine.constants import (
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_UNSUPPORTED,
    VTASK_CROSS_COMPARE,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database, utcnow
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import PlannedTask
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
A43 = "77031-TC-902-20000-1-10-A43"
A44 = "77031-TC-902-20000-1-10-A44"


def _seed_two_pages(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf", "spans": title_block_spans(A41)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(A43)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def _vcfg():
    return VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=True)


def _insert_reference(db, run_id, page_uid, target):
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, method, rule_version, created_at, "
            "resolution_status, is_self_reference) VALUES(?,?,?,?,?,?,?,?,?,?,0)",
            (run_id, page_uid, "sync-ref-1", "callout_target", target, target,
             "manual", "test", utcnow(), "resolved_unique"),
        )
        return int(cur.lastrowid)


def _store(tmp_path, run_id, obj, *, ref_target=A44):
    """Seed a run/task and push one model comparison through the controller."""
    db, cfg, run_id, mapping = _seed_two_pages(tmp_path, run_id)
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    ref_id = _insert_reference(db, run_id, uid, ref_target)
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    vrun = vc.store.get_visual_run(vrid)
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": A43, "reference_id": ref_id},
    )
    vc._store_comparison(vrun, task, obj, both_sides_available=True,
                         response=None, request=None)
    row = vc.store.list_comparisons(run_id, vrid)[-1]
    links = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_links WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    db.close()
    return row, links


def _numeric(**over):
    base = {
        "outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
        "comparison_type": COMPARISON_TYPE_NUMERIC,
        "source_element_identifier": "beam:B12", "target_element_identifier": "beam:B12",
        "property": "depth",
        "source_value": "300", "target_value": "450",
        "source_unit": "mm", "target_unit": "mm",
        "explanation_is": "x", "limitations_is": "",
    }
    base.update(over)
    return base


def _elevation(**over):
    base = {
        "outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
        "comparison_type": COMPARISON_TYPE_ELEVATION,
        "source_element_identifier": "slab:S1", "target_element_identifier": "slab:S1",
        "property": "top_level",
        "source_value": "+5200", "target_value": "+5200",
        "source_datum": "A", "target_datum": "A",
        "explanation_is": "x", "limitations_is": "",
    }
    base.update(over)
    return base


def test_conflicting_measurements_same_element_is_different_and_flags_model(tmp_path):
    row, links = _store(tmp_path, "run-4d-conflict", _numeric())
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    assert row["disagreement_status"] == DISAGREE_MODEL_VS_EVIDENCE
    # A disputed "consistent" verdict must not become a trusted link.
    assert links == 0


def test_equivalent_measurements_in_different_units_are_equal(tmp_path):
    # Graph reference is deliberately wrong (A44 vs A43); the numeric result must
    # take precedence and correctly judge 2 m == 2000 mm.
    obj = _numeric(source_value="2", source_unit="m", target_value="2000", target_unit="mm")
    row, links = _store(tmp_path, "run-4d-units", obj)
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE
    assert links == 1


def test_measurements_for_different_elements_are_not_comparable(tmp_path):
    obj = _numeric(outcome=CMP_CONTRADICTION,
                   target_element_identifier="beam:B13")
    row, _links = _store(tmp_path, "run-4d-elements", obj)
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    # A contradiction asserted without a comparable pair is an *unsupported*
    # claim (class B), not a proven conflict with verified evidence (class A).
    assert row["disagreement_status"] == DISAGREE_UNSUPPORTED
    assert row["comparison_state"] == "model_claim_unsupported"


def test_incompatible_elevation_datums_are_not_comparable(tmp_path):
    obj = _elevation(outcome=CMP_CONTRADICTION, target_datum="B")
    row, _links = _store(tmp_path, "run-4d-datum", obj)
    assert row["comparison_type"] == COMPARISON_TYPE_ELEVATION
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    assert row["disagreement_status"] == DISAGREE_UNSUPPORTED


def test_same_elevation_same_datum_is_equal(tmp_path):
    row, links = _store(tmp_path, "run-4d-datum-ok", _elevation())
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE
    assert links == 1


def test_missing_element_identity_is_insufficient_not_invented(tmp_path):
    obj = _numeric(source_element_identifier=None, target_element_identifier=None,
                   property=None)
    row, _links = _store(tmp_path, "run-4d-noident", obj)
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_INSUFFICIENT
    # A definite "consistent" verdict with no comparable pair is an unsupported
    # claim (class B), not proof that the model's claim is false.
    assert row["disagreement_status"] == DISAGREE_UNSUPPORTED


def test_elevation_missing_datum_is_insufficient(tmp_path):
    obj = _elevation(source_datum=None, target_datum=None)
    row, _links = _store(tmp_path, "run-4d-nodatum", obj)
    assert row["deterministic_outcome"] == DCMP_INSUFFICIENT


def test_unrecognised_comparison_type_falls_back_to_reference_target(tmp_path):
    obj = _numeric(comparison_type="banana")
    row, _links = _store(tmp_path, "run-4d-badtype", obj, ref_target=A43)
    assert row["comparison_type"] == COMPARISON_TYPE_REFERENCE_TARGET
    assert row["deterministic_outcome"] == DCMP_EQUAL


def test_no_structured_comparison_uses_reference_target(tmp_path):
    obj = {"outcome": CMP_CONSISTENT, "both_sides_examined": True, "confidence": "high",
           "source_value": A43, "target_value": A43, "explanation_is": "x",
           "limitations_is": ""}
    row, _links = _store(tmp_path, "run-4d-fallback", obj, ref_target=A43)
    assert row["comparison_type"] == COMPARISON_TYPE_REFERENCE_TARGET
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE


def test_one_sided_structured_comparison_is_insufficient(tmp_path):
    obj = _numeric(outcome=CMP_INSUFFICIENT, both_sides_examined=False)
    row, _links = _store(tmp_path, "run-4d-onesided", obj)
    assert row["deterministic_outcome"] == DCMP_INSUFFICIENT
