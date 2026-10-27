"""Offline acceptance for the V2 real cross-drawing comparison path.

These tests exercise the *production* planner -> deterministic executor ->
durable comparison persistence -> review contract chain on disposable data.
They never call a provider and never touch an installed/acceptance database.
"""

from __future__ import annotations

import json

import pytest

from bim_engine import skill_dimension
from bim_engine.constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    SKILL_DIMENSION_CONSISTENCY,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.skill_dimension import V2_DIMENSION_COMPARISON_SKILL_VERSION
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.review_contract import build_review_contract
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.v2_comparison import (
    comparison_records_from_execution,
    persist_dimension_comparisons,
)
from bim_engine.v2_finding_materialization import materialize_candidate_findings
from tests._seed import seed_run, span

W, H = 2384.0, 1684.0


def _level(value: str, x: float = 300.0, y: float = 300.0) -> dict:
    return span(value, x, y, x + 60, y + 14, 9.0, block_no=2, line_no=0, span_no=0)


class _Graph:
    """Minimal relationship graph with the production projection surface."""

    def __init__(self, pairs):
        self._pairs = tuple(sorted(tuple(sorted(p)) for p in pairs))
        self.relationships = tuple(
            type("R", (), {"source_page_uid": a, "target_page_uid": b})()
            for a, b in self._pairs
        )

    def candidate_pairs(self):
        return self._pairs

    def resolved_page_pairs(self):
        return frozenset(frozenset(p) for p in self._pairs)


def _seed_pair(tmp_path, *, a_levels, b_levels, project="21031", b_project=None):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H, "spans": a_levels},
        {"rel_path": "b.pdf", "width": W, "height": H, "spans": b_levels},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-v2-comparison")
    for rel_path, puid in mapping.items():
        project_number = project if rel_path == "a.pdf" else (b_project or project)
        db.conn.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?)",
            (run_id, puid, "project_number", project_number, "test", 0.9,
             f"h-{project_number}"),
        )
    db.conn.commit()
    pair = tuple(mapping.values())
    return db, run_id, mapping, _Graph([pair])


def _execute(db, run_id, graph):
    collection = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(
        db, run_id, collection=collection, graph=graph
    )
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=1,
    )
    return collection, plan, execution


def test_pair_requirement_is_planned_only_for_a_shared_subject(tmp_path):
    # Shared TS.10 level: eligible.
    db, run_id, _, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+41.10_TS.10")],
        b_levels=[_level("+41.10_TS.10", 900.0, 900.0)],
    )
    plan = plan_specialist_work(db, run_id, graph=graph)
    rel = [r for r in plan.requirements if r.scope == "relationship"]
    assert len(rel) == 1
    assert rel[0].skill_id == SKILL_DIMENSION_CONSISTENCY
    db.close()

    # Two sheets with different elements only: the edge is not a comparison.
    other = tmp_path / "other"
    other.mkdir()
    db2, run2, _, graph2 = _seed_pair(
        other,
        a_levels=[_level("+41.10_TS.10")],
        b_levels=[_level("+59.75_TS50", 900.0, 900.0)],
    )
    plan2 = plan_specialist_work(db2, run2, graph=graph2)
    assert not [r for r in plan2.requirements if r.scope == "relationship"]
    db2.close()


def test_equal_and_conflicting_comparisons_are_persisted_and_exposed(tmp_path):
    db, run_id, mapping, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50"), _level("+60.00_TS60", 300.0, 360.0)],
        b_levels=[_level("+59.75_TS50", 900.0, 800.0), _level("+60.10_TS60", 900.0, 860.0)],
    )
    collection, plan, execution = _execute(db, run_id, graph)
    records = comparison_records_from_execution(execution)
    outcomes = {(r["element_identifier"], r["outcome"]) for r in records}
    assert ("TS50", DCMP_EQUAL) in outcomes
    assert ("TS60", DCMP_DIFFERENT) in outcomes

    # The conflict is an advisory candidate with two source anchors.
    assert len(execution.synthesis.candidates) == 1
    candidate = execution.synthesis.candidates[0]
    comparison = candidate.payload["comparison"]
    assert comparison["element_identifier"] == "TS60"
    assert comparison["skill_version"] == V2_DIMENSION_COMPARISON_SKILL_VERSION
    assert comparison["source"]["pdf_x"] is not None
    assert comparison["target"]["pdf_x"] is not None
    assert {comparison["source"]["page_uid"], comparison["target"]["page_uid"]} == {
        mapping["a.pdf"], mapping["b.pdf"]
    }

    persisted = persist_dimension_comparisons(db, run_id, execution)
    assert persisted["inserted"] == len(records)
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_EQUAL] >= 1
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_DIFFERENT] == 1

    # Replay must not duplicate a logical evidence pair.
    replay = persist_dimension_comparisons(db, run_id, execution)
    assert replay["inserted"] == 0
    assert replay["deduplicated"] == len(records)

    # A later materialization can introduce a different container. The logical
    # evidence pair must still be one durable comparison, not two.
    from bim_engine.constants import SCHEMA_VERSION
    from bim_engine.visual_store import VisualStore

    store = VisualStore(db)
    other_vrid = "test-materialized-container"
    store.create_visual_run(
        other_vrid, run_id, "v2_canonical_materialization",
        provider="deterministic", model=None, model_version=None,
        prompt_version="test", response_schema_version="test",
        visual_rule_version="test", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config=None,
        manifest_fingerprint=None, index_digest=None, detection_id=None,
        authorized=True, is_live=False, budget=None, status="running",
    )
    cross = persist_dimension_comparisons(
        db, run_id, execution, visual_run_id=other_vrid
    )
    assert cross["inserted"] == 0
    assert cross["deduplicated"] == len(records)
    assert cross["visual_run_id"] == persisted["visual_run_id"]
    assert cross["visual_run_ids"] == [persisted["visual_run_id"]]
    assert build_review_contract(db, run_id)["counts"]["comparisons"] == len(records)

    # The conflict reaches the shipped visual_findings contract.
    findings = materialize_candidate_findings(
        db, run_id, execution.synthesis.candidates,
        provider="deterministic", model=None,
        prompt_version="test", response_schema_version="test",
    )
    assert findings.inserted == 1

    contract = build_review_contract(db, run_id)
    assert contract["counts"]["comparisons"] == len(records)
    assert contract["counts"]["visual"] == 1
    assert contract["comparisons"]["by_state"][CSTATE_COMPARABLE_EQUAL] >= 1
    assert contract["comparisons"]["by_state"][CSTATE_COMPARABLE_DIFFERENT] == 1
    equal_item = next(
        c for c in contract["comparisons"]["items"]
        if c["comparison_state"] == CSTATE_COMPARABLE_EQUAL
    )
    assert equal_item["source_evidence"]["basis"] == "native_text_level_annotation"
    assert {
        equal_item["source_evidence"]["page_uid"],
        equal_item["target_evidence"]["page_uid"],
    } == {mapping["a.pdf"], mapping["b.pdf"]}
    # The workspace projection carries both raw and normalised values, the unit
    # and the canonical evidence sides (the same objects the drawing panes use).
    assert equal_item["unit"] == "mm"
    assert equal_item["source_value_raw"]
    assert equal_item["source_value_normalized"] is not None
    assert equal_item["source_side"]["location"]["status"] in ("exact", "approximate")
    assert equal_item["source_side"]["location"]["point"] is not None
    assert {
        equal_item["source_side"]["pdf"]["rel_path"],
        equal_item["target_side"]["pdf"]["rel_path"],
    } == {"a.pdf", "b.pdf"}
    assert {equal_item["source_pdf_rel_path"], equal_item["target_pdf_rel_path"]} == {
        "a.pdf", "b.pdf",
    }
    db.close()


def test_v1_comparison_projection_keeps_legacy_provenance_and_honest_location(tmp_path):
    """A V1 comparison must not be mistaken for a V2 point anchor."""
    from types import SimpleNamespace

    from bim_engine.constants import SCHEMA_VERSION
    from bim_engine.visual_store import VisualStore

    db, run_id, mapping, _graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 800.0)],
    )
    store = VisualStore(db)
    vrid = "test-v1-visual-run"
    store.create_visual_run(
        vrid, run_id, "visual_analysis",
        provider="deepseek", model="test", model_version="1",
        prompt_version="test", response_schema_version="test",
        visual_rule_version="4.3.0", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config=None,
        manifest_fingerprint=None, index_digest=None, detection_id=None,
        authorized=True, is_live=False, budget=None, status="completed",
    )
    v1_source = {
        "observed_label": "K12c200 B1",
        "source_identifier": "SHEET-A",
        "pdf_x": 638.8,
        "pdf_y": 935.1,
        "image_evidence": "persisted_observation",
        "evidence_level": "evidence_localized",
        "native_text_corroborated": False,
        "verification_status": "validated_coordinate_approximate",
        "normalized_value": {"value": 200.0, "unit": "mm"},
        "element_identifier": "K12c200 B1",
        "property_name": "dimension",
        "page_uid": mapping["a.pdf"],
        "unit": "mm",
    }
    v1_target = {
        "observed_label": "200",
        "source_identifier": "SHEET-B",
        "pdf_x": 649.4,
        "pdf_y": 332.3,
        "image_evidence": "persisted_observation",
        "evidence_level": "evidence_verified",
        "native_text_corroborated": True,
        "verification_status": "validated",
        "normalized_value": {"value": 200.0, "unit": "mm"},
        "element_identifier": "3K12",
        "property_name": "dimension",
        "page_uid": mapping["b.pdf"],
        "unit": "mm",
    }
    store.record_comparison_once(
        vrid, run_id,
        source_page_uid=mapping["a.pdf"],
        target_page_uid=mapping["b.pdf"],
        relationship_edge_id=None,
        both_sides_examined=True,
        cmp=SimpleNamespace(
            outcome="consistent", confidence="high",
            explanation_is="legacy V1 comparison", source_value="SHEET-A",
            target_value="SHEET-B", limitations_is=None,
        ),
        observation_id=None,
        comparison_kind="cross_drawing",
        comparison_type="incompatible_semantics",
        deterministic_outcome="not_comparable",
        deterministic={
            "outcome": "not_comparable",
            "comparison_type": "incompatible_semantics",
            "reason": "declared observations are not compatible",
            "source": v1_source,
            "target": v1_target,
            "normalized_source": None,
            "normalized_target": None,
        },
        rule_version="4.3.0",
        comparison_state="model_claim_unsupported",
        source_region={},
        target_region={},
    )
    try:
        contract = build_review_contract(db, run_id)
        item = contract["comparisons"]["items"][0]
        assert item["comparison_state"] == "model_claim_unsupported"
        assert item["source_value_raw"] == "K12c200 B1"
        assert item["source_value_normalized"] == 200.0
        assert item["unit"] == "mm"
        assert item["approximate"]["source"] is True
        # No V2 anchor is synthesised from the V1 StructuredObservation.
        assert item["source_side"]["location"]["status"] == "sheet_only"
        assert item["target_side"]["location"]["status"] == "sheet_only"
        assert "model_claim_unsupported" in contract["comparisons"]["by_state"]
        # A legacy V1 model comparison is never described as a deterministic V2
        # comparison container (the new provenance fields are V2-only).
        assert contract["comparison_materialization_run_id"] is None
        assert contract["comparison_materialization_run_ids"] == []
        assert contract["comparison_materialization_deterministic"] is None
        assert contract["comparison_materialization_deterministic_run_ids"] == []
        assert not any(
            "materialized deterministically" in note
            for note in contract["notes"]
        )
        from bim_engine import report_pdf
        pairs = dict(report_pdf._cmp_detail_pairs(item))
        assert "K12c200 B1" in pairs["Eining / þáttur"]
        from bim_engine.review_contract import _anchor_approximate
        assert not _anchor_approximate({
            "native_text_corroborated": True,
            "evidence_level": "evidence_verified",
            "verification_status": "validated_coordinate_approximate",
        })
    finally:
        db.close()


def test_acceptance_copy_to_guard_rejects_installed_roots(tmp_path, monkeypatch):
    """A disposable acceptance copy must never target installed app data."""
    from tools.v2_real_comparison_acceptance import _inside_protected_root

    assert not _inside_protected_root(tmp_path / "disposable.sqlite3")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    installed = tmp_path / "local" / "Teikningayfirferd" / "engine" / "prj" / "bim_review.sqlite3"
    assert _inside_protected_root(installed)
    dev = tmp_path / "local" / "Teikningayfirferd-DEV" / "engine" / "prj" / "bim_review.sqlite3"
    assert _inside_protected_root(dev)


def test_pdf_report_enumerates_comparison_units_and_coordinates(tmp_path):
    """Every included comparison carries unit, value provenance and coordinates."""
    import fitz

    from bim_engine import report_pdf

    db, run_id, mapping, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50"), _level("+60.00_TS60", 300.0, 360.0)],
        b_levels=[_level("+59.75_TS50", 900.0, 800.0), _level("+60.10_TS60", 900.0, 860.0)],
    )
    _collection, _plan, execution = _execute(db, run_id, graph)
    persist_dimension_comparisons(db, run_id, execution)
    out = tmp_path / "report.pdf"
    try:
        result = report_pdf.build_review_report_pdf(
            db,
            run_id,
            options=report_pdf.ReportOptions(scope="all", include_evidence=False),
            output_path=out,
        )
    finally:
        db.close()
    assert out.is_file()
    assert result.page_count > 0
    doc = fitz.open(str(out))
    try:
        text = "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()
    assert "Samanburði lokið" in text
    assert "gildi samsvara" in text
    assert "staðlað" in text
    assert "mm" in text
    assert "pt" in text
    assert "viðmið" in text
    assert "normaliserað" not in text
    assert "Datum" not in text
    # The report states the complete total rather than silently truncating.
    assert "samanburð" in text.lower()


def test_unrelated_pair_is_not_compared_or_admitted(tmp_path):
    db, run_id, mapping, _ = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 900.0)],
    )
    collection = build_collection_model(db, run_id)
    from bim_engine.specialist_planning import build_shared_analysis

    analysis = build_shared_analysis(
        collection, connected_pairs=frozenset()
    )
    assert not analysis.equal_pairs and not analysis.conflicts
    assert analysis.refused_unrelated
    db.close()


def test_different_datum_is_refused_not_compared_as_a_conflict(tmp_path):
    db, run_id, _, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 900.0)],
        project="21031",
        b_project="99999",
    )
    collection, plan, execution = _execute(db, run_id, graph)
    records = comparison_records_from_execution(execution)
    assert records
    assert all(r["outcome"] != DCMP_DIFFERENT for r in records)
    assert all(r["outcome"] == "not_comparable" for r in records)
    assert not execution.synthesis.candidates
    persisted = persist_dimension_comparisons(db, run_id, execution)
    assert persisted["summary"]["by_state"][CSTATE_NOT_COMPARABLE] >= 1
    contract = build_review_contract(db, run_id)
    assert contract["comparisons"]["by_state"][CSTATE_NOT_COMPARABLE] >= 1
    item = contract["comparisons"]["items"][0]
    assert "datum" in str(item["reason"]).lower() or "incompatible" in str(
        item["reason"]
    ).lower()
    db.close()


def test_a_running_partial_materialization_is_never_stamped_completed(tmp_path):
    from bim_engine.constants import SCHEMA_VERSION
    from bim_engine.v2_comparison import ensure_comparison_visual_run
    from bim_engine.v2_evidence_materialization import materialized_visual_run_id
    from bim_engine.visual_store import VisualStore

    db, run_id, _, _ = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 900.0)],
    )
    store = VisualStore(db)
    partial = materialized_visual_run_id(run_id)
    store.create_visual_run(
        partial, run_id, "v2_canonical_materialization",
        provider="deepseek", model="deepseek-flash", model_version=None,
        prompt_version="test", response_schema_version="test",
        visual_rule_version="test", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config=None,
        manifest_fingerprint=None, index_digest=None, detection_id=None,
        authorized=True, is_live=False, budget=None, status="running",
    )
    chosen = ensure_comparison_visual_run(db, run_id)
    assert chosen != partial
    row = store.get_visual_run(partial)
    assert row["status"] == "running"
    assert row["completed_at"] is None
    db.close()


def test_unlocated_or_unbound_ai_reading_never_becomes_comparison_ready(tmp_path):
    from bim_engine.skill_dimension import dimension_admission

    class _Obs:
        observation_type = "dimension"
        text_seen = "9600"
        pdf_x = 100.0
        pdf_y = 100.0
        element_identifier = None
        property_name = "span_length"
        unit = None
        datum = None
        validation_status = "validated_coordinate_approximate"
        comparison = {}
        comparison_group = None
        comparison_role = None

    admission = dimension_admission(
        _Obs(), page_uid="p", source_identifier="x",
        page_source_sha256="sha", default_unit=None,
    )
    assert admission.dimension is None
    assert admission.reason in (
        "no_acquisition_provenance",
        "not_a_localized_crop",
        "element_not_a_grid_span",
        "unit_not_established",
    )


def test_deterministic_comparison_container_is_not_reported_as_ai_visual_run(tmp_path):
    """A deterministic comparison-only run has its own durable identity.

    `v2_visual_run_id` is reserved for an AI/canonical visual materialization.
    The comparison container is exposed separately, so a null visual run can
    never hide the provenance of the persisted comparison rows (and a
    deterministic container is never misreported as provider activity).
    """
    from bim_engine.v2_analysis_mode import record_analysis_mode

    db, run_id, _, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 800.0)],
    )
    record_analysis_mode(db, run_id, "v2_engineering")
    _, _, execution = _execute(db, run_id, graph)
    persisted = persist_dimension_comparisons(db, run_id, execution)
    assert persisted["visual_run_id"]

    contract = build_review_contract(db, run_id)
    assert contract["comparison_materialization_run_id"] == persisted["visual_run_id"]
    assert contract["comparison_materialization_run_ids"] == [
        persisted["visual_run_id"]
    ]
    assert contract["comparison_materialization_deterministic"] is True
    assert contract["comparison_materialization_deterministic_run_ids"] == [
        persisted["visual_run_id"]
    ]
    assert contract["v2_visual_run_id"] is None
    assert contract["analysis_mode"]["v2"]["visual_run_id"] is None
    assert (
        contract["analysis_mode"]["v2"]["comparison_run_id"]
        == persisted["visual_run_id"]
    )
    assert contract["analysis_mode"]["v2"]["comparison_run_ids"] == [
        persisted["visual_run_id"]
    ]
    assert contract["analysis_mode"]["v2"]["provider_live"] is False
    assert contract["analysis_mode"]["v2"]["live_requests"] == 0
    assert any(
        "no external AI visual read" in note for note in contract["notes"]
    )
    db.close()


def test_mixed_comparison_containers_report_the_deterministic_subset(tmp_path):
    """A mixed run must never hide a deterministic container behind an AI one.

    The singular primary container is the one with the most rows, which may be
    the canonical AI container. The contract must still name the deterministic
    subset and state that only that subset implies no provider read.
    """
    from bim_engine.constants import SCHEMA_VERSION
    from bim_engine.visual_store import VisualStore

    db, run_id, _, graph = _seed_pair(
        tmp_path,
        a_levels=[_level("+59.75_TS50")],
        b_levels=[_level("+59.75_TS50", 900.0, 800.0)],
    )
    _, _, execution = _execute(db, run_id, graph)
    persisted = persist_dimension_comparisons(db, run_id, execution)
    deterministic_id = persisted["visual_run_id"]

    canonical = "test-canonical-ai-container"
    VisualStore(db).create_visual_run(
        canonical, run_id, "v2_canonical_materialization",
        provider="deepseek", model="test", model_version="1",
        prompt_version="test", response_schema_version="test",
        visual_rule_version="test", engine_version="test",
        schema_version=SCHEMA_VERSION, visual_config=None,
        manifest_fingerprint=None, index_digest=None, detection_id=None,
        authorized=True, is_live=False, budget=None, status="completed",
    )
    for index in range(2):
        db.conn.execute(
            "INSERT INTO visual_comparisons "
            "(visual_run_id, run_id, comparison_kind, outcome, created_at, "
            "deterministic_json) VALUES (?,?,?,?,?,?)",
            (
                canonical,
                run_id,
                "v2_dimension_consistency",
                "equal_comparable",
                "2026-10-17T00:00:00+00:00",
                json.dumps({"comparison_key": f"mixed-{index}"}),
            ),
        )
    db.conn.commit()

    contract = build_review_contract(db, run_id)
    assert contract["v2_visual_run_id"] == canonical
    assert contract["comparison_materialization_run_id"] == canonical
    assert set(contract["comparison_materialization_run_ids"]) == {
        canonical,
        deterministic_id,
    }
    assert contract["comparison_materialization_deterministic"] is False
    assert contract["comparison_materialization_deterministic_run_ids"] == [
        deterministic_id
    ]
    notes = [
        note for note in contract["notes"]
        if "Deterministic comparison container" in note
    ]
    assert notes
    assert deterministic_id in notes[0]
    assert "no external AI visual read" in notes[0]
    db.close()
