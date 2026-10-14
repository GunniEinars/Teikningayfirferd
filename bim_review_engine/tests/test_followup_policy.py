"""Adaptive follow-up eligibility policy (DEMO21 amplification remediation).

These tests pin the corrected policy: a *paid* higher-resolution follow-up crop
is scheduled only for a concretely unresolved target, already-inspected cells are
never re-cropped, a follow-up's own model request is not re-scheduled, each
drawing is capped per round, and the read-only reconciliation classifies pending
follow-up tasks by their real provenance.
"""

from __future__ import annotations

import json

from bim_engine.config import Config
from bim_engine.constants import (
    REGION_REQUIRED,
    VTASK_REGION_DISCOVERY,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import (
    DEFAULT_FOLLOWUP_PER_PAGE_CAP,
    FOLLOWUP_POLICY_VERSION,
    VisualPlanner,
)
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
TILED = dict(dpi=72.0, max_pixels=20_000_000)


def _setup(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf", "spans": title_block_spans(A41)}]
    run_id, _mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-pol")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    vcfg = VisionConfig(
        provider="null", dpi=TILED["dpi"], max_pixels=TILED["max_pixels"],
        adaptive_tiling=True, authorized=True, collection_authorized=True,
    )
    vc = VisualController(db, cfg, vision_config=vcfg, provider=None)
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    page = next(iter(vc._page_meta(run_id).keys()))
    return db, run_id, vc, vrid, page


def _insert_observation(
    db, vrid, run_id, page, *, obs_id, x, y, rfi, status, task_id=None,
):
    db.conn.execute(
        "INSERT INTO visual_observations(observation_id, visual_run_id, run_id, page_uid, "
        "observation_type, text_seen, pdf_x0, pdf_y0, coordinate_approximate, "
        "requires_further_inspection, prompt_version, response_schema_version, "
        "input_fingerprint, validation_status, observation_fingerprint, task_id, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?,?)",
        (
            obs_id, vrid, run_id, page, "visible_text", "x", float(x), float(y),
            1 if rfi else 0, "5b.0", "4.3.0", "fp", status,
            f"obs-fp-{obs_id}", task_id, "2026-01-01T00:00:00+00:00",
        ),
    )
    db.conn.commit()


def _insert_task(
    db, vrid, run_id, page, *, kind, context, region=None, status="pending",
    dedupe=None, task_id=None,
):
    cols = ("visual_run_id, run_id, task_kind, page_uid, region_json, context_json, "
            "priority, status, dedupe_key, created_at")
    if task_id is not None:
        cols = "task_id, " + cols
    db.conn.execute(
        f"INSERT INTO visual_tasks({cols}) VALUES("
        + ",".join("?" for _ in range(len(cols.split(",")))) + ")",
        (
            *((task_id,) if task_id is not None else ()),
            vrid, run_id, kind, page,
            json.dumps(region) if region is not None else None,
            json.dumps(context), 15, status,
            dedupe or f"dk-{kind}-{page}-{len(context)}-{region}",
            "2026-01-01T00:00:00+00:00",
        ),
    )
    db.conn.commit()


# 1. An observation the validator already accepted is NOT re-inspected ---------


def test_validated_rfi_observation_does_not_schedule_crop(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    _insert_observation(
        db, vrid, run_id, page, obs_id=1, x=120, y=140, rfi=1,
        status="validated_coordinate_approximate",
    )
    tasks = vc.planner.plan_followup_inspection(run_id, vrid)
    assert tasks == [], "a validator-accepted read must not trigger a paid re-crop"
    db.close()


# 2. A validator low-trust read IS re-inspected --------------------------------


def test_low_trust_rfi_observation_schedules_crop(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    _insert_observation(
        db, vrid, run_id, page, obs_id=2, x=120, y=140, rfi=1,
        status="overview_only_small_text",
    )
    tasks = vc.planner.plan_followup_inspection(run_id, vrid)
    assert len(tasks) == 1
    assert tasks[0].task_kind == VTASK_REGION_DISCOVERY
    assert tasks[0].context["followup_reason"] == "requires_inspection"
    assert tasks[0].context["followup_policy_version"] == FOLLOWUP_POLICY_VERSION
    db.close()


# 3. A cell a follow-up already saw is never re-cropped (anti-amplification) ---


def test_already_inspected_cell_is_not_rescheduled(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    _insert_observation(
        db, vrid, run_id, page, obs_id=3, x=120, y=140, rfi=1,
        status="quarantined_unverified_identifier",
    )
    # The same cell was already the target of a follow-up crop.
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 120.0, "anchor_y": 140.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection",
                 "source_observation": 3},
        status="completed", task_id=9001,
    )
    tasks = vc.planner.plan_followup_inspection(run_id, vrid)
    assert tasks == [], "a follow-up must not recursively re-crop its own cell"
    db.close()


# 4. A model request produced by a follow-up is not re-scheduled --------------


def test_model_request_from_followup_task_is_excluded(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    # Region requested by the initial pass (task_id=None): eligible.
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="unreadable", pdf_rect=[100.0, 100.0, 130.0, 130.0],
        image_rect=None, status=REGION_REQUIRED,
    )
    # Region requested by a follow-up task: NOT eligible (anti-amplification).
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 500.0, "anchor_y": 500.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection"},
        status="completed", task_id=9002,
    )
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=9002, observation_id=None,
        source="model_requested", reason="deeper", pdf_rect=[480.0, 480.0, 520.0, 520.0],
        image_rect=None, status=REGION_REQUIRED,
    )
    tasks = vc.planner.plan_followup_inspection(run_id, vrid)
    anchors = [(t.region or {}).get("anchor_x") for t in tasks]
    assert len(tasks) == 1
    assert anchors == [115.0], "only the first-pass model request is scheduled"
    db.close()


# 5. Per-page cap bounds the crops (measurable coverage criterion) ------------


def test_per_page_cap_bounds_crops(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    for i in range(40):
        _insert_observation(
            db, vrid, run_id, page, obs_id=100 + i, x=float(i * 80), y=float(i * 40),
            rfi=1, status="overview_only_small_text",
        )
    stats: dict = {}
    tasks = vc.planner.plan_followup_inspection(
        run_id, vrid, per_page_cap=DEFAULT_FOLLOWUP_PER_PAGE_CAP, stats=stats,
    )
    assert len(tasks) == DEFAULT_FOLLOWUP_PER_PAGE_CAP
    assert stats["skipped_by_reason"].get("per_page_cap") == 40 - DEFAULT_FOLLOWUP_PER_PAGE_CAP
    assert stats["policy_version"] == FOLLOWUP_POLICY_VERSION
    db.close()


# 6. Reconciliation keeps real signals and cancels supported ones -------------


def test_reconciliation_classifies_by_provenance(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    # (a) a pending task whose source observation is now validator-accepted
    _insert_observation(
        db, vrid, run_id, page, obs_id=200, x=10, y=10, rfi=1,
        status="validated_coordinate_approximate",
    )
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 10.0, "anchor_y": 10.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection",
                 "source_observation": 200},
        status="pending", task_id=7001, dedupe="dk-7001",
    )
    # (b) a pending task whose source observation is genuinely low-trust
    _insert_observation(
        db, vrid, run_id, page, obs_id=201, x=400, y=400, rfi=1,
        status="quarantined_unverified_identifier",
    )
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 400.0, "anchor_y": 400.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection",
                 "source_observation": 201},
        status="pending", task_id=7002, dedupe="dk-7002",
    )
    # (c) a pending model-requested region from the first pass
    region_id = vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="unreadable", pdf_rect=[700.0, 700.0, 740.0, 740.0],
        image_rect=None, status=REGION_REQUIRED,
    )
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 720.0, "anchor_y": 720.0},
        context={"render_role": "followup", "followup_reason": "unreadable text",
                 "source_observation": region_id},
        status="pending", task_id=7003, dedupe="dk-7003",
    )

    planner = VisualPlanner(db)
    plan = planner.followup_reconciliation(run_id, vrid)
    assert plan["policy_version"] == FOLLOWUP_POLICY_VERSION
    assert plan["pending_total"] == 3
    assert sorted(plan["keep"]) == [7002, 7003]
    assert plan["cancel"] == [7001]
    assert plan["cancelled_by_reason"].get("observation_now_supported") == 1
    assert plan["kept_by_reason"].get("requires_inspection") == 1
    assert plan["kept_by_reason"].get("model_requested_region") == 1
    db.close()


# 7. Applying reconciliation cancels exactly the ineligible pending tasks -----


def test_applying_reconciliation_cancels_only_ineligible(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    _insert_observation(
        db, vrid, run_id, page, obs_id=300, x=10, y=10, rfi=1, status="validated",
    )
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 10.0, "anchor_y": 10.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection",
                 "source_observation": 300},
        status="pending", task_id=8001, dedupe="dk-8001",
    )
    _insert_observation(
        db, vrid, run_id, page, obs_id=301, x=500, y=500, rfi=1,
        status="overview_only_small_text",
    )
    _insert_task(
        db, vrid, run_id, page, kind=VTASK_REGION_DISCOVERY,
        region={"anchor_x": 500.0, "anchor_y": 500.0},
        context={"render_role": "followup", "followup_reason": "requires_inspection",
                 "source_observation": 301},
        status="pending", task_id=8002, dedupe="dk-8002",
    )
    plan = vc.planner.followup_reconciliation(run_id, vrid)
    cancelled = vc.store.cancel_pending_tasks(vrid, plan["cancel"], "policy v2 reconciliation")
    assert cancelled == 1
    statuses = {
        int(r["task_id"]): r["status"]
        for r in db.conn.execute(
            "SELECT task_id, status FROM visual_tasks WHERE visual_run_id = ?", (vrid,)
        )
    }
    assert statuses[8001] == "cancelled"
    assert statuses[8002] == "pending"
    # Idempotent: re-applying changes nothing (the cancelled task is untouched).
    assert vc.store.cancel_pending_tasks(vrid, plan["cancel"], "again") == 0
    db.close()


# 8. The operator-facing estimate reports the proposed round honestly ----------


def test_followup_estimate_reports_proposed_round(tmp_path):
    db, run_id, vc, vrid, page = _setup(tmp_path)
    _insert_observation(
        db, vrid, run_id, page, obs_id=400, x=200, y=200, rfi=1,
        status="overview_only_small_text",
    )
    stats: dict = {}
    tasks = vc.planner.plan_followup_inspection(run_id, vrid, stats=stats)
    est = vc.planner.followup_estimate_for(run_id, vrid, tasks, stats=stats)
    assert est["policy_version"] == FOLLOWUP_POLICY_VERSION
    assert est["proposed_tasks"] == len(tasks) == 1
    assert est["by_kind"] == {VTASK_REGION_DISCOVERY: 1}
    assert est["by_page"] == {page: 1}
    assert est["rounds_remaining"] >= 0
    assert est["already_incurred_cost"] >= 0.0
    assert est["decline_consequence"]
    db.close()
