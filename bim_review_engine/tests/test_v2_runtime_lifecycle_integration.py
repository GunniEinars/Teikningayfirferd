"""Integration: a real V2 pass finalizes lifecycle and persists all questions."""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_comparison import ensure_comparison_visual_run
from bim_engine.v2_durable import V2DurableRun
from tests._seed import seed_run
from tests._v2_binding_support import run_two_passes


def test_v2_pass_finalizes_lifecycle_and_review_contract_reads_full_questions(tmp_path):
    project, reports = run_two_passes(tmp_path)
    final = reports[-1]
    durable = V2DurableRun(project.db, project.run_id)
    status = durable._run_status()
    assert status in ("completed", "insufficient", "error", "cancelled")
    assert final.questions_total == len(durable.questions())
    assert final.questions_total > 0

    contract = build_review_contract(project.db, project.run_id)
    assert contract["questions"]["available"] is True
    assert contract["questions"]["total"] == final.questions_total
    assert contract["counts"]["declared_questions"] == final.questions_total
    # A technically completed pass with unresolved mandatory work is not reported
    # as a completed engineering review.
    if not final.engineering_complete:
        assert status == "insufficient"


def test_planned_pair_without_a_record_is_unexamined_not_not_eligible(tmp_path):
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(
        db,
        [
            {"rel_path": "a.pdf", "spans": []},
            {"rel_path": "b.pdf", "spans": []},
        ],
        run_id="run-planned-pair",
    )
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest="digest-pair",
        snapshot_id="snapshot-pair",
        orchestrator_version="test",
        requirements=[
            (0, SimpleNamespace(
                requirement_id="req-pair-1",
                skill_id="dimension_consistency",
                skill_version="1.2.0",
                scope="relationship",
                page_uid=mapping["a.pdf"],
                target_page_uid=mapping["b.pdf"],
            ))
        ],
    )
    ensure_comparison_visual_run(db, run_id)
    contract = build_review_contract(db, run_id)
    pc = contract["comparisons"]["pair_coverage"]
    assert pc["planned_pair_requirements"] == 1
    assert pc["planned_pairs"] == 1
    assert pc["pairs_compared"] == 0
    assert pc["pairs_unexamined"] == 1
    assert pc["pairs_not_eligible"] == 0
    db.close()


def test_planned_pair_coverage_is_visible_without_any_visual_run(tmp_path):
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(
        db,
        [
            {"rel_path": "a.pdf", "spans": []},
            {"rel_path": "b.pdf", "spans": []},
        ],
        run_id="run-no-visual-run",
    )
    V2DurableRun(db, run_id).plan(
        plan_digest="digest-no-visual",
        snapshot_id="snapshot-no-visual",
        orchestrator_version="test",
        requirements=[
            (0, SimpleNamespace(
                requirement_id="req-pair-3",
                skill_id="dimension_consistency",
                skill_version="1.2.0",
                scope="relationship",
                page_uid=mapping["a.pdf"],
                target_page_uid=mapping["b.pdf"],
            ))
        ],
    )
    pc = build_review_contract(db, run_id)["comparisons"]["pair_coverage"]
    assert pc["planned_pair_requirements"] == 1
    assert pc["planned_pairs"] == 1
    assert pc["pairs_unexamined"] == 1
    assert pc["pairs_not_eligible"] == 0
    db.close()


def test_contract_counts_an_explicitly_unattempted_pair_as_unexamined(tmp_path):
    from bim_engine.visual_store import VisualStore

    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(
        db,
        [
            {"rel_path": "a.pdf", "spans": []},
            {"rel_path": "b.pdf", "spans": []},
        ],
        run_id="run-unattempted-pair",
    )
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest="digest-unattempted",
        snapshot_id="snapshot-unattempted",
        orchestrator_version="test",
        requirements=[
            (0, SimpleNamespace(
                requirement_id="req-pair-2",
                skill_id="dimension_consistency",
                skill_version="1.2.0",
                scope="relationship",
                page_uid=mapping["a.pdf"],
                target_page_uid=mapping["b.pdf"],
            ))
        ],
    )
    vrid = ensure_comparison_visual_run(db, run_id)
    cmp = SimpleNamespace(
        outcome="not_comparable",
        confidence="low",
        explanation_is="no comparable reading on one or both endpoints",
        source_value=None,
        target_value=None,
        limitations_is="not a finding",
    )
    VisualStore(db).record_comparison_once(
        vrid, run_id,
        source_page_uid=mapping["a.pdf"], target_page_uid=mapping["b.pdf"],
        relationship_edge_id=None, both_sides_examined=False, cmp=cmp,
        observation_id=None, comparison_kind="v2_dimension_consistency",
        deterministic_outcome="not_comparable",
        deterministic={"comparison_key": "explicit-unattempted"},
        comparison_state="not_comparable",
        completeness={"attempted": False},
    )
    pc = build_review_contract(db, run_id)["comparisons"]["pair_coverage"]
    assert pc["pairs_compared"] == 0
    assert pc["pairs_refused"] == 0
    assert pc["pairs_unexamined"] == 1
    db.close()
