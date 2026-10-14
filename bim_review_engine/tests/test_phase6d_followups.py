"""Phase 6D follow-up correctness: genuinely new evidence, finite, resumable.

Covers the review-driven decision process: an unanchored page follow-up is only
kept when the existing tiling infrastructure can produce genuinely different,
higher-detail regions; an anchored task renders a targeted crop; identical work
is de-duplicated; the loop is finite; a resume never repeats completed requests;
follow-up observations are persisted; and progress/completion state stays honest.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

from bim_engine import vision
from bim_engine.config import Config
from bim_engine.constants import (
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_COMPLETED,
    VTASK_REGION_DISCOVERY,
    VTASK_TILE,
    REGION_REQUIRED,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import DeepSeekVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_rendering import MAX_PAGE_TILES
from tests._deepseek_fakes import FakeResponse, ok_body
from tests._seed import callout_spans, span, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"

# dpi/max_pixels that make a single overview unreadable (=> tiling is useful).
TILED = dict(dpi=72.0, max_pixels=20_000_000)
# dpi/max_pixels that make the overview readable (=> no new image is possible).
READABLE = dict(dpi=300.0, max_pixels=200_000_000)

_OBSERVATION_JSON = (
    '{"sheet_summary": {"drawing_views": [], "readable_text_notes": []}, '
    '"observations": [{"observation_type": "dimension", "text_seen": "4500 mm", '
    '"image_x": 100, "image_y": 120, "evidence_text": "DIM 4500 mm", '
    '"confidence": "medium", "requires_further_inspection": false}], '
    '"potential_inconsistencies": [], "markers": [], '
    '"regions_requiring_deeper_inspection": []}'
)


def _load_bridge_module():
    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_phase6d_followups", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    saved = sys.stdout
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.stdout = saved
    return mod


def _setup(tmp_path, *, live=False, big_label=False, page_size=None):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    if big_label:
        # A page whose smallest identifier is large enough to stay legible after
        # the provider's whole-page downscale: a single overview already covers
        # it, so tiling cannot produce a genuinely new image.
        pages = [
            {"rel_path": "plan.pdf",
             "spans": [span(A41, 40, 40, 260, 90, size=40.0, block_no=1, line_no=0)]},
        ]
    else:
        pages = [
            {"rel_path": "plan.pdf",
             "spans": title_block_spans(A41)
             + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
            {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
        ]
    if page_size is not None:
        for p in pages:
            p["width"], p["height"] = page_size
    run_id, _mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-fu")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    vcfg = VisionConfig(
        provider="deepseek" if live else "null",
        dpi=TILED["dpi"], max_pixels=TILED["max_pixels"], adaptive_tiling=True,
        authorized=True, collection_authorized=True,
    )
    provider = DeepSeekVisionProvider(api_key="k", authorized=True) if live else None
    controller = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    vrid, _tasks, _est = controller.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    page_uid = next(iter(controller._page_meta(run_id).keys()))
    return db, cfg, run_id, controller, vrid, page_uid


def _delete_tiles(db, vrid):
    db.conn.execute(
        "DELETE FROM visual_tasks WHERE visual_run_id = ? AND task_kind = ?",
        (vrid, VTASK_TILE),
    )
    db.conn.commit()


# 1. Unanchored duplicate whole-page request is dropped ----------------------


def test_unanchored_unresolved_page_with_no_new_region_is_dropped(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path, big_label=True)
    vc.store.set_coverage(vrid, run_id, "page", page, "partial")
    # The overview is readable here, so a whole-page re-render is byte-identical.
    tasks = vc.planner.plan_effective_followups(run_id, vrid, **TILED)
    assert tasks == [], "must not re-send an unchanged full-page image"
    # Coverage stays honestly partial; nothing was silently marked complete.
    assert vc.store.coverage_counts(vrid).get("partial", 0) >= 1
    db.close()


# 2. Anchored region still receives a higher-resolution crop -----------------


def test_anchored_region_keeps_targeted_crop(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path)
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="unreadable marker",
        pdf_rect=[10.0, 10.0, 20.0, 20.0], image_rect=None, status=REGION_REQUIRED,
    )
    tasks = vc.planner.plan_effective_followups(
        run_id, vrid, context_pt=260.0, **READABLE
    )
    assert len(tasks) == 1
    t = tasks[0]
    assert t.task_kind == VTASK_REGION_DISCOVERY
    assert (t.region or {}).get("anchor_x") is not None
    db.close()


# 2b. An anchor whose crop clamps to the whole small sheet is not kept as a
#     "higher-resolution crop": when no genuinely different image is possible the
#     follow-up is dropped and the unresolved region stays honestly pending.


def test_degenerate_anchor_crop_is_dropped_not_re_sent(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path, page_size=(420.0, 297.0))
    # Anchor at the centre of a small sheet: the 520pt context window clamps to
    # the entire page, so a "crop" would be byte-identical to the overview. The
    # page is already legible per render (tiling cannot raise its effective
    # label px), so there is no genuinely new image to request.
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="central region",
        pdf_rect=[200.0, 140.0, 220.0, 160.0], image_rect=None, status=REGION_REQUIRED,
    )
    tasks = vc.planner.plan_effective_followups(
        run_id, vrid, context_pt=260.0, **TILED
    )
    assert tasks == [], "must not re-send an unchanged full-page image"
    # The required region is preserved, not silently resolved.
    assert vc.store.region_counts(vrid).get(REGION_REQUIRED, 0) >= 1
    db.close()


# 2c. On a rotated sheet the stored page rect is rotation-applied while the
#     renderer neutralises rotation. A "crop" that clamps to the whole render
#     frame is dropped, so no byte-identical image is re-sent.


def test_rotated_sheet_degenerate_anchor_is_not_re_sent(tmp_path):
    from bim_engine.visual_rendering import open_document, render_around_anchor, render_page

    db, cfg, run_id, vc, vrid, page = _setup(tmp_path, page_size=(420.0, 297.0))
    meta = vc._page_meta(run_id)[page]
    rel_path = meta["rel_path"]
    # Simulate real extraction for /Rotate 90: width/height are the rotated rect.
    db.conn.execute(
        "UPDATE pages SET rotation = 90, width_pt = 297.0, height_pt = 420.0 "
        "WHERE page_uid = ?",
        (page,),
    )
    db.conn.commit()
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="central", pdf_rect=[205.0, 55.0, 215.0, 65.0],
        image_rect=None, status=REGION_REQUIRED,
    )
    tasks = vc.planner.plan_effective_followups(run_id, vrid, context_pt=260.0, **TILED)
    # Prove an anchored crop here would be byte-identical to the overview...
    doc = open_document(cfg.source_root / rel_path)
    try:
        overview = render_page(doc, 0, page, dpi=72.0, max_pixels=20_000_000)
        crop = render_around_anchor(
            doc, 0, page, 210.0, 60.0, context_pt=260.0, dpi=72.0, max_pixels=20_000_000
        )
    finally:
        doc.close()
    assert crop.image_sha256 == overview.image_sha256
    # ...therefore nothing is enqueued to re-send it.
    assert tasks == []
    db.close()


# 3. Legitimate unanchored page tiling when genuinely available --------------


def test_unanchored_page_is_tiled_when_new_detail_is_available(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path)
    # Simulate a plan that did not tile this page (e.g. a non-adaptive or
    # partial plan): the page is unresolved but has no tile tasks yet.
    _delete_tiles(db, vrid)
    vc.store.set_coverage(vrid, run_id, "page", page, "partial")
    tasks = vc.planner.plan_effective_followups(run_id, vrid, **TILED)
    assert tasks, "a tileable unresolved page must yield higher-detail tiles"
    assert all(t.task_kind == VTASK_TILE for t in tasks)
    assert all((t.region or {}).get("pdf_rect") for t in tasks)
    assert 1 < len(tasks) <= MAX_PAGE_TILES, "tile set is finite and bounded"
    inserted = vc.store.enqueue_tasks(vrid, run_id, tasks)
    assert inserted == len(tasks)
    db.close()


# 3b. In the default adaptive path the page was already tiled at discovery, so
#     the generated tiles de-duplicate and no redundant work is enqueued.


def test_default_adaptive_follow_up_makes_no_redundant_work(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path)
    vc.store.set_coverage(vrid, run_id, "page", page, "partial")
    tasks = vc.planner.plan_effective_followups(run_id, vrid, **TILED)
    assert tasks, "candidate tiles are produced"
    # Discovery already planned the identical tiles: none are re-enqueued.
    assert vc.store.enqueue_tasks(vrid, run_id, tasks) == 0
    db.close()


# 5. Follow-up task de-duplication -------------------------------------------


def test_follow_up_tasks_are_deduplicated(tmp_path):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path)
    _delete_tiles(db, vrid)
    vc.store.set_coverage(vrid, run_id, "page", page, "partial")
    tasks = vc.planner.plan_effective_followups(run_id, vrid, **TILED)
    first = vc.store.enqueue_tasks(vrid, run_id, tasks)
    second = vc.store.enqueue_tasks(vrid, run_id, tasks)
    assert first == len(tasks) and second == 0, "identical work must not be re-queued"
    db.close()


# 6. Finite scheduling: a persistent unresolved region cannot loop -----------


def test_follow_up_loop_is_finite_despite_a_persistent_region(tmp_path):
    mod = _load_bridge_module()
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path)
    # A required region that never resolves: the planner would return it forever.
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="persistent", pdf_rect=[10.0, 10.0, 20.0, 20.0],
        image_rect=None, status=REGION_REQUIRED,
    )
    outcome = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    args = SimpleNamespace(phase=VIS_PHASE_DISCOVERY, max_followup_rounds=5)
    summary = mod._run_visual_followups(vc, db, run_id, outcome, args)
    # Round 1 enqueues; later rounds find the same task already persisted and stop.
    assert summary["rounds"] == 1
    assert summary["rounds"] <= 5, "the number of rounds is bounded by dedupe, not the cap"
    assert summary["outcome"].complete is True
    db.close()


# 7. Resume never repeats completed requests ---------------------------------


def test_resume_does_not_repeat_completed_requests(tmp_path, monkeypatch):
    db, _cfg, run_id, vc, vrid, _page = _setup(tmp_path, live=True)
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        return FakeResponse(ok_body(_OBSERVATION_JSON))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    first = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    assert first.status == VIS_STATUS_COMPLETED
    n_first = calls["n"]
    assert n_first > 0
    # A resume of the same persisted run must make no further calls.
    second = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    assert calls["n"] == n_first, "completed requests must not be repeated on resume"
    assert second.tasks_pending == 0
    db.close()


def test_recover_interrupted_leaves_completed_tasks_untouched(tmp_path, monkeypatch):
    db, _cfg, run_id, vc, vrid, _page = _setup(tmp_path, live=True)
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda req, timeout=None: FakeResponse(ok_body(_OBSERVATION_JSON)),
    )
    vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    completed = vc.store.task_counts(vrid).get("completed", 0)
    vc.store.claim_task(int(vc.store.pending_tasks(vrid)[0]["task_id"])) if vc.store.pending_tasks(vrid) else None
    vc.recover_interrupted(run_id, vrid)
    assert vc.store.task_counts(vrid).get("completed", 0) == completed
    db.close()


# 8. Follow-up observations enter the existing validation/persistence pipeline


def test_follow_up_observations_are_persisted(tmp_path, monkeypatch):
    mod = _load_bridge_module()
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path, live=True)
    _delete_tiles(db, vrid)  # isolate: only the follow-up task kind remains
    vc.store.record_region(
        vrid, run_id, page_uid=page, task_id=None, observation_id=None,
        source="model_requested", reason="needs higher resolution",
        pdf_rect=[10.0, 10.0, 20.0, 20.0], image_rect=None, status=REGION_REQUIRED,
    )
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda req, timeout=None: FakeResponse(ok_body(_OBSERVATION_JSON)),
    )
    outcome = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    args = SimpleNamespace(phase=VIS_PHASE_DISCOVERY, max_followup_rounds=2)
    summary = mod._run_visual_followups(vc, db, run_id, outcome, args)
    assert summary["enqueued"] >= 1
    # The persisted follow-up task itself produced validated observations.
    row = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations o JOIN visual_tasks t "
        "ON o.task_id = t.task_id WHERE o.visual_run_id = ? "
        "AND t.task_kind IN (?, ?)",
        (vrid, VTASK_REGION_DISCOVERY, VTASK_TILE),
    ).fetchone()
    assert row["n"] >= 1
    db.close()


# 9. Honest progress and completion state ------------------------------------


def test_completion_state_is_honest(tmp_path, monkeypatch):
    db, _cfg, run_id, vc, vrid, page = _setup(tmp_path, live=True)
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda req, timeout=None: FakeResponse(ok_body(_OBSERVATION_JSON)),
    )
    outcome = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    assert outcome.tasks_pending == 0
    assert outcome.complete is True
    # Every planned task is accounted for (no invented progress).
    assert outcome.tasks_total == outcome.tasks_run
    db.close()
