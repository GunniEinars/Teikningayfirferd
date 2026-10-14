"""Phase 6D — unblock the full GUI visual analysis (unbounded after consent).

Root cause: a full ("heild") analysis from the GUI sends no ``--max-tasks`` /
``--max-cost``; the visual spend gate then refuses any live run that has no
budget limit unless the caller records an explicit unbounded decision. The
bridge's ``pipeline`` parser had no ``--allow-unbounded`` at all, so the app
could never express that decision end-to-end.

These tests prove:
* the bridge parser accepts ``--allow-unbounded`` and forwards it into
  ``VisualController.run``;
* a live run with no ceiling and ``allow_unbounded=True`` executes (not blocked);
* a live run with no ceiling and no unbounded decision is still refused (the
  technical spend gate is preserved, not deleted);
* the collection/confidentiality gate is untouched.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim_engine import vision
from bim_engine.config import Config
from bim_engine.constants import (
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_BLOCKED,
    VIS_STATUS_COMPLETED,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import DeepSeekVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import VisualBudget
from tests._deepseek_fakes import (
    DISCOVERY_JSON as _DISCOVERY_JSON,
    FakeResponse as _FakeResponse,
    ok_body as _ok_body,
)
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"


def _setup(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, _mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-6d")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id


def _live_controller(db, cfg):
    vcfg = VisionConfig(
        provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
        authorized=True, collection_authorized=True,
    )
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    return VisualController(db, cfg, vision_config=vcfg, provider=provider)


def _load_bridge_module():
    bridge_path = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("bim_bridge_phase6d", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    saved_stdout = sys.stdout
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.stdout = saved_stdout
    return mod


# ---------------------------------------------------------------------------
# Bridge argument surface + forwarding
# ---------------------------------------------------------------------------


def test_bridge_parser_accepts_allow_unbounded():
    mod = _load_bridge_module()
    parser = mod.build_parser()
    ns = parser.parse_args(
        ["pipeline", "--data-dir", "d", "--run-id", "r", "--step", "visual",
         "--allow-unbounded"]
    )
    assert ns.allow_unbounded is True
    fresh = parser.parse_args(
        ["pipeline", "--data-dir", "d", "--run-id", "r", "--step", "visual"]
    )
    assert fresh.allow_unbounded is False, "unbounded must be opt-in, not default"


def test_bridge_run_visual_forwards_allow_unbounded(monkeypatch, tmp_path):
    mod = _load_bridge_module()
    captured: dict = {}

    def fake_run(self, run_id, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            status="completed", visual_run_id=None,
            to_dict=lambda: {"status": "completed"},
        )

    monkeypatch.setattr(
        "bim_engine.visual_controller.VisualController.run", fake_run
    )
    data_dir = tmp_path / "data"
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    cfg = Config(data_dir=data_dir)
    args = argparse.Namespace(
        data_dir=str(data_dir), run_id="r", provider="null", phase="full",
        allow_unbounded=True,
    )
    out = mod._run_visual(cfg, db, "r", args)
    db.close()
    assert out["step"] == "visual"
    assert captured.get("allow_unbounded") is True, captured
    # No fabricated ceiling is injected in its place.
    assert isinstance(captured.get("budget"), VisualBudget)
    assert captured["budget"].max_cost is None
    assert captured["budget"].max_tasks is None


def test_bridge_run_visual_defaults_to_bounded(monkeypatch, tmp_path):
    mod = _load_bridge_module()
    captured: dict = {}

    def fake_run(self, run_id, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(to_dict=lambda: {"status": "completed"})
    monkeypatch.setattr(
        "bim_engine.visual_controller.VisualController.run", fake_run
    )
    data_dir = tmp_path / "data"
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    cfg = Config(data_dir=data_dir)
    args = argparse.Namespace(data_dir=str(data_dir), run_id="r", provider="null")
    mod._run_visual(cfg, db, "r", args)
    db.close()
    assert captured.get("allow_unbounded") is False


# ---------------------------------------------------------------------------
# Controller spend gate: preserved for the unbounded-absent case, bypassed only
# by an explicit decision.
# ---------------------------------------------------------------------------


def test_live_run_without_budget_is_blocked(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")),
    )
    vc = _live_controller(db, cfg)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == VIS_STATUS_BLOCKED
    assert "budget limit" in (outcome.blocked_reason or "")
    db.close()


def test_unbounded_live_run_executes_to_completion(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        return _FakeResponse(_ok_body(_DISCOVERY_JSON))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    vc = _live_controller(db, cfg)
    outcome = vc.run(
        run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(),
        allow_unbounded=True,
    )
    assert outcome.status == VIS_STATUS_COMPLETED, outcome.to_dict()
    assert outcome.tasks_completed == 2
    assert calls["n"] == 2, "both planned tasks must have been executed"
    db.close()


def test_unbounded_does_not_bypass_collection_consent(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")),
    )
    vcfg = VisionConfig(
        provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
        authorized=True, collection_authorized=False,
    )
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, allow_unbounded=True)
    assert outcome.status == VIS_STATUS_BLOCKED
    assert "collection-specific" in (outcome.blocked_reason or "")
    db.close()


@pytest.mark.parametrize("phase", [VIS_PHASE_DISCOVERY])
def test_unbounded_run_is_finite(tmp_path, monkeypatch, phase):
    """A no-ceiling run still terminates: the persisted task plan is finite."""
    db, cfg, run_id = _setup(tmp_path)
    monkeypatch.setattr(
        vision.urllib.request, "urlopen",
        lambda req, timeout=None: _FakeResponse(_ok_body(_DISCOVERY_JSON)),
    )
    vc = _live_controller(db, cfg)
    outcome = vc.run(run_id, phase=phase, budget=VisualBudget(), allow_unbounded=True)
    assert outcome.complete is True
    assert outcome.tasks_pending == 0
    assert outcome.tasks_total == outcome.tasks_run
    db.close()


def test_followup_rounds_are_finite(tmp_path):
    """Targeted follow-up crops are queued once and the frontier then exhausts."""
    mod = _load_bridge_module()
    from bim_engine.vision import build_provider

    db, cfg, run_id = _setup(tmp_path)
    vcfg = VisionConfig(
        provider="null", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False
    )
    provider = build_provider(vcfg)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    page_uid = next(iter(vc._page_meta(run_id).keys()))
    vc.store.record_region(
        vrid, run_id, page_uid=page_uid, task_id=None, observation_id=None,
        source="model_requested", reason="unreadable marker",
        pdf_rect=[10.0, 10.0, 20.0, 20.0], image_rect=None, status="required",
    )
    outcome = vc.run(run_id, visual_run_id=vrid, allow_unbounded=True)
    args = SimpleNamespace(phase=VIS_PHASE_DISCOVERY, max_followup_rounds=2)

    first = mod._run_visual_followups(vc, db, run_id, outcome, args)
    assert first["enabled"] is True
    assert first["rounds"] >= 1
    assert first["enqueued"] >= 1
    # The follow-up ran within the round cap and did not loop forever.
    assert first["rounds"] <= 2
    assert first["outcome"].complete is True

    # A second attempt finds every region already inspected: nothing new queued.
    second = mod._run_visual_followups(vc, db, run_id, first["outcome"], args)
    assert second["enqueued"] == 0
    assert second["rounds"] == 0
    db.close()
