"""Phase 4 planning, estimation and budget-control tests."""

from __future__ import annotations

import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    VTASK_CANDIDATE_VERIFY,
    VTASK_CROSS_COMPARE,
    VTASK_PAGE_OVERVIEW,
    VTASK_TILE,
)
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.visual_planning import (
    PlannedTask,
    VisualBudget,
    VisualPlanner,
    budget_exceeded,
    estimate_plan,
)
from tests._seed import callout_spans, seed_run, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
MISSING = "77031-TC-902-20200-3-10-001"


def _index(tmp_path, pages, run_id="run-plan"):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def test_budget_roundtrip_and_exceeded():
    b = VisualBudget.from_dict({"max_tasks": 5, "max_cost": 1.0, "currency": "USD"})
    assert b.max_tasks == 5 and b.max_cost == 1.0
    est = estimate_plan([PlannedTask(task_kind=VTASK_PAGE_OVERVIEW, page_uid="p")] * 6,
                        price_in=0.01, price_out=0.03, currency="USD")
    reasons = budget_exceeded(est, {}, b)
    assert any("max_tasks" in r for r in reasons)
    assert any("max_cost" in r for r in reasons)


def test_estimate_plan_counts_and_cost():
    tasks = [
        PlannedTask(task_kind=VTASK_PAGE_OVERVIEW, page_uid="a"),
        PlannedTask(task_kind=VTASK_PAGE_OVERVIEW, page_uid="b"),
        PlannedTask(task_kind=VTASK_CROSS_COMPARE, page_uid="a", target_page_uid="b", n_images=2),
    ]
    est = estimate_plan(tasks, dpi=144, price_in=0.005, price_out=0.015, currency="USD")
    assert est.tasks == 3
    assert est.comparisons == 1
    assert est.images == 4
    assert est.est_input_tokens > 0 and est.est_output_tokens > 0
    assert est.est_cost and est.currency == "USD"


def test_plan_discovery_single_and_tiled(tmp_path):
    db, cfg, run_id, mapping = _index(tmp_path, [
        {"rel_path": "a.pdf", "width": 595, "height": 842,
         "spans": title_block_spans(A41)},
    ])
    planner = VisualPlanner(db)
    small = planner.plan_discovery(run_id, dpi=144, max_pixels=4_000_000)
    assert all(t.task_kind == VTASK_PAGE_OVERVIEW for t in small)

    many = planner.plan_discovery(run_id, dpi=300, max_pixels=100_000)
    assert any(t.task_kind == VTASK_TILE for t in many)
    assert all(t.region and "pdf_rect" in t.region for t in many if t.task_kind == VTASK_TILE)
    # every task has a stable dedupe key
    assert all(t.dedupe_key for t in many)
    db.close()


def test_plan_discovery_limit_pages(tmp_path):
    db, cfg, run_id, mapping = _index(tmp_path, [
        {"rel_path": "a.pdf", "spans": title_block_spans(A41)},
        {"rel_path": "b.pdf", "spans": title_block_spans(ZZ1)},
    ])
    planner = VisualPlanner(db)
    tasks = planner.plan_discovery(run_id, limit_pages=1)
    assert len({t.page_uid for t in tasks}) == 1
    db.close()


def test_plan_candidate_verification_targets_phase3_findings(tmp_path):
    db, cfg, run_id, mapping = _index(tmp_path, [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
    ])
    outcome = DetectionController(db, cfg).detect(run_id)
    assert outcome.findings_total >= 1
    tasks = VisualPlanner(db).plan_candidate_verification(run_id)
    assert tasks
    verify = [t for t in tasks if t.task_kind == VTASK_CANDIDATE_VERIFY]
    assert verify
    t = verify[0]
    assert t.finding_id is not None
    assert t.page_uid == mapping["plan.pdf"]
    assert t.context["rule_id"].startswith("R-")
    db.close()


def test_plan_cross_comparisons_from_resolved_edges(tmp_path):
    db, cfg, run_id, mapping = _index(tmp_path, [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41) + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ])
    tasks = VisualPlanner(db).plan_cross_comparisons(run_id)
    assert tasks
    assert all(t.task_kind == VTASK_CROSS_COMPARE for t in tasks)
    assert any({t.page_uid, t.target_page_uid} == {mapping["plan.pdf"], mapping["elev.pdf"]}
               for t in tasks)
    db.close()
