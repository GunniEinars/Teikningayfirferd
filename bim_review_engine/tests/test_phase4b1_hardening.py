"""Phase 4B.1 hardening regression tests (offline, synthetic only).

Covers: adaptive readability-driven tiling, overlap/coordinate transforms,
coverage tracking, identifier evidence verification, benchmark leakage,
truncated output handling, reasoning-token accounting, budget scaling with tile
counts, secret redaction, and run isolation. No live API call is made.
"""

from __future__ import annotations

import json

import fitz
import pytest

from bim_engine.benchmark import (
    BENCH_MARKER,
    BenchmarkCase,
    BenchmarkLeakError,
    answer_leak_terms,
    audit_case_no_leak,
    run_benchmark,
    run_case,
)
from bim_engine.benchmark_fixtures import (
    synthetic_cases,
)
from bim_engine.config import Config
from bim_engine.constants import (
    COVERAGE_FULL,
    MIN_EFFECTIVE_LABEL_PX,
    REGION_UNREADABLE,
    VIS_STATUS_BLOCKED,
    VTASK_PAGE_OVERVIEW,
    VTASK_REGION_DISCOVERY,
    VTASK_TILE,
)
from bim_engine.indexing import IndexingController
from bim_engine.redaction import (
    key_present,
    redact_mapping,
    redact_text,
)
from bim_engine.storage import Database
from bim_engine.vision import (
    ProviderCapabilities,
    ScriptedVisionProvider,
    VisionConfig,
    VisionResponse,
    VisionUsage,
    VisualModelProvider,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import (
    PlannedTask,
    VisualBudget,
    VisualPlanner,
    budget_exceeded,
    estimate_plan,
)
from bim_engine.visual_rendering import (
    effective_label_height_px,
    merge_region_observations,
    plan_render_regions,
    render_region,
    tiles_cover_frame,
)
from bim_engine.visual_schema import (
    ValidationContext,
    extract_json,
    looks_like_drawing_number,
    validate_discovery,
    verify_identifier_evidence,
)
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A1 = (0.0, 0.0, 2384.0, 1684.0)
A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
FABRICATED_ANOMALOUS = "2200-05-233-0232-1-04"   # the live-pilot fabrication
FABRICATED_CANONICAL = "77031-TC-902-99999-1-10-ZZ9"


# ---------------------------------------------------------------------------
# Adaptive tiling + effective readability
# ---------------------------------------------------------------------------


def test_effective_label_height_accounts_for_provider_resize():
    # A small region is not downscaled: effective ~= label_pt * zoom.
    small = effective_label_height_px(10.0, 200.0, 200.0, 144.0)
    assert small == pytest.approx(10.0 * 2.0)
    # A full A1 at the same dpi IS downscaled and loses legibility.
    full = effective_label_height_px(10.0, A1[2], A1[3], 144.0)
    assert full < small
    assert full < 10.0


def test_planner_tiles_only_when_overview_is_illegible():
    small_page = (0.0, 0.0, 400.0, 300.0)
    plan = plan_render_regions(small_page, label_height_pt=10.0, dpi=144.0, max_pixels=8_000_000)
    assert plan.overview_readable
    assert not plan.needs_tiling
    assert plan.tiles[0].effective_label_px >= MIN_EFFECTIVE_LABEL_PX


def test_planner_is_adaptive_not_a_fixed_3x3():
    # 6 pt labels (the synthetic fixture) require a denser grid than 9.45 pt
    # (the real in-drawing numbers): the grid depends on the label height.
    fine = plan_render_regions(A1, label_height_pt=6.0, dpi=300.0, max_pixels=20_000_000)
    coarse = plan_render_regions(A1, label_height_pt=9.45, dpi=300.0, max_pixels=20_000_000)
    assert fine.needs_tiling and coarse.needs_tiling
    assert len(fine.tiles) > len(coarse.tiles)
    # Not the legacy hard-coded 2x2/3x3-only shapes.
    assert min(t.effective_label_px for t in fine.tiles) >= MIN_EFFECTIVE_LABEL_PX
    assert min(t.effective_label_px for t in coarse.tiles) >= MIN_EFFECTIVE_LABEL_PX


def test_planner_tiles_overlap_and_cover_the_whole_page():
    plan = plan_render_regions(A1, label_height_pt=9.45, dpi=300.0, max_pixels=20_000_000)
    rects = [t.rect for t in plan.tiles]
    assert tiles_cover_frame(rects, A1)
    # An interior boundary point lies in more than one tile (overlap bleed).
    interior = (A1[2] / 2.0, A1[3] / 2.0)
    containing = [r for r in rects if r[0] <= interior[0] <= r[2] and r[1] <= interior[1] <= r[3]]
    assert len(containing) >= 2


def test_missing_tile_is_detected():
    plan = plan_render_regions(A1, label_height_pt=9.45, dpi=300.0, max_pixels=20_000_000)
    rects = [t.rect for t in plan.tiles]
    assert tiles_cover_frame(rects, A1)
    assert not tiles_cover_frame(rects[1:], A1)


def test_overlapping_tile_coordinate_transform_roundtrip(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=A1[2], height=A1[3])
    page.draw_rect(fitz.Rect(1180, 830, 1210, 860), color=(1, 0, 0), fill=(1, 0, 0))
    plan = plan_render_regions(A1, label_height_pt=9.45, dpi=144.0, max_pixels=20_000_000)
    target = (1200.0, 850.0)
    seen = 0
    for tile in plan.tiles:
        img = render_region(doc, 0, "p", tile.rect, dpi=144.0, max_pixels=20_000_000)
        if not img.contains_pdf(*target):
            continue
        seen += 1
        px, py = img.pdf_to_pixel(*target)
        bx, by = img.pixel_to_pdf(px, py)
        assert bx == pytest.approx(target[0], abs=0.05)
        assert by == pytest.approx(target[1], abs=0.05)
    doc.close()
    assert seen >= 2  # the boundary point is present in overlapping tiles


def test_merge_region_observations_suppresses_duplicates_but_keeps_distinct():
    recs = [
        {"observation_type": "cross_reference", "text_seen": "SNIÐ 1", "pdf_x": 100.0, "pdf_y": 200.0},
        {"observation_type": "cross_reference", "text_seen": "SNIÐ 1", "pdf_x": 105.0, "pdf_y": 203.0},
        {"observation_type": "cross_reference", "text_seen": "SNIÐ 2", "pdf_x": 900.0, "pdf_y": 900.0},
    ]
    kept, merged = merge_region_observations(recs)
    assert merged == 1
    assert len(kept) == 2
    assert any(r["text_seen"] == "SNIÐ 2" for r in kept)


# ---------------------------------------------------------------------------
# Identifier evidence verification
# ---------------------------------------------------------------------------


def test_fabricated_anomalous_identifier_is_quarantined_when_claimed_read():
    obj = {
        "observations": [{
            "observation_type": "cross_reference",
            "text_seen": FABRICATED_ANOMALOUS,
            "target_identifier": FABRICATED_ANOMALOUS,
            "evidence_text": "read from title block",
            "confidence": "high",
        }],
    }
    ctx = ValidationContext(page_uid="p", source_text="GRUNNMYND 1:50")
    out = validate_discovery(obj, ctx)
    obs = out.observations[0]
    assert looks_like_drawing_number(FABRICATED_ANOMALOUS)
    assert obs.validation_status == "quarantined_unverified_identifier"
    assert obs.requires_further_inspection is True


def test_legitimate_external_identifier_is_retained_as_unverified_reference():
    # A shape-valid identifier absent from the manifest, presented as a reference
    # (not claimed as read verbatim) must remain possible, not be rejected.
    external = "77031-TC-902-20200-3-10-001"
    obj = {
        "observations": [{
            "observation_type": "cross_reference",
            "text_seen": "see note",
            "target_identifier": external,
            "evidence_text": "note points elsewhere",
            "confidence": "medium",
        }],
    }
    ctx = ValidationContext(page_uid="p", source_text="some unrelated body text")
    out = validate_discovery(obj, ctx)
    obs = out.observations[0]
    assert obs.validation_status == "unverified_target_reference"


def test_identifier_found_in_source_text_is_corroborated():
    ctx = ValidationContext(
        page_uid="p",
        source_text=f"TILVÍSUN {A41} SNIÐ 1:50",
    )
    status, note, inspect = verify_identifier_evidence(
        A41, text_seen="", evidence_text="", ctx=ctx
    )
    assert status is None  # corroborated -> no override / no warning
    assert ctx.identifier_supported_by_source(A41)


def test_unreadable_source_requests_higher_resolution():
    obj = {
        "observations": [{
            "observation_type": "cross_reference", "text_seen": "",
            "target_identifier": FABRICATED_CANONICAL, "evidence_text": "marker area",
            "confidence": "low",
        }],
    }
    ctx = ValidationContext(page_uid="p", source_text="")  # no extraction at all
    out = validate_discovery(obj, ctx)
    obs = out.observations[0]
    assert obs.validation_status == "unverified_target_reference"
    assert obs.requires_further_inspection is True


# ---------------------------------------------------------------------------
# Benchmark answer-leakage
# ---------------------------------------------------------------------------


def _leaky_case() -> BenchmarkCase:
    from bim_engine.visual_schema import DISCOVERY_SYSTEM, discovery_user_prompt

    return BenchmarkCase(
        case_id="leaky",
        task_kind=BENCH_MARKER,
        objective="read the number",
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"drawing_identifier": ZZ1}),
        images=[],
        expected={"identifiers": [ZZ1], "markers": []},
        allowed_identifiers=[ZZ1],
    )


def test_answer_leak_audit_rejects_leaked_prompt():
    with pytest.raises(BenchmarkLeakError):
        audit_case_no_leak(_leaky_case())


def test_synthetic_benchmark_cases_do_not_leak_answers():
    cases, _, _ = synthetic_cases()
    for case in cases:
        audit_case_no_leak(case)  # must not raise


def test_benchmark_run_refuses_leaky_cases():
    class _Never:
        kind = "x"
        model = "m"
        model_version = None
        is_live = False
        is_local = True

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):  # pragma: no cover
            raise AssertionError("must not be called")

    from bim_engine.benchmark import run_benchmark as _rb

    with pytest.raises(BenchmarkLeakError):
        _rb([_leaky_case()], _Never(), mode="offline")


def test_model_cannot_recover_answer_from_evaluation_metadata():
    """The expected answer must not be present in, or recoverable from, requests.

    A capturing provider returns a schema-valid but empty payload (a "pure
    context echo" with no genuine visual interpretation). It must score zero and
    no expected identifier may appear in any transmitted request.
    """
    import json as _json

    cases, _perfect, _flawed = synthetic_cases()

    class _Capturing:
        kind = "capture"
        model = "m"
        model_version = None
        is_live = False
        is_local = True

        def __init__(self):
            self.requests = []

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):
            self.requests.append(request)
            payload = {
                "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
                "observations": [], "potential_inconsistencies": [], "markers": [],
                "regions_requiring_deeper_inspection": [],
            }
            return VisionResponse(
                ok=True, transport_status="ok", text=_json.dumps(payload),
            )

    provider = _Capturing()
    report = run_benchmark(cases, provider, mode="offline")
    # A value-free echo cannot read the identifiers/markers it was never given.
    assert report.metrics()["totals"]["correct"] < len(cases)
    assert len(provider.requests) == len(cases)
    from bim_engine.benchmark import _leak_needle

    for case, request in zip(cases, provider.requests):
        hay = _leak_needle(
            (request.system_prompt or "") + "\n" + (request.user_prompt or "") + "\n"
            + " ".join(getattr(i, "label", "") for i in request.images)
        )
        for term in answer_leak_terms(case):
            assert _leak_needle(term) not in hay, (
                f"ground truth {term!r} leaked into request for {case.case_id}"
            )


# ---------------------------------------------------------------------------
# Truncated output + reasoning-token accounting
# ---------------------------------------------------------------------------


def test_vision_response_truncated_property():
    r = VisionResponse(ok=True, transport_status="incomplete", text="{", finish_reason="length")
    assert r.truncated is True
    assert not VisionResponse(ok=True, transport_status="ok", finish_reason="stop").truncated


def test_deepseek_usage_reasoning_tokens_not_double_counted():
    from datetime import datetime, timezone

    from bim_engine.deepseek import DEEPSEEK_FLASH_PRICING
    from bim_engine.vision import _usage_from_deepseek

    when = datetime(2026, 10, 7, 0, 30, tzinfo=timezone.utc)
    parsed = {"usage": {
        "prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500,
        "prompt_cache_hit_tokens": 100, "prompt_cache_miss_tokens": 900,
        "completion_tokens_details": {"reasoning_tokens": 400},
    }}
    caps = ProviderCapabilities(pricing_input_per_1k=0.0, pricing_output_per_1k=0.0)
    u = _usage_from_deepseek(parsed, caps, "deepseek-flash", DEEPSEEK_FLASH_PRICING, when, 1)
    assert u.output_tokens == 500
    assert u.reasoning_tokens == 400
    assert u.total_tokens == 1500  # provider-reported total, never rebuilt
    # Cost must be billed on output_tokens (500) only; reasoning is a subset.
    cost_500, _ = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_hit=100, input_cache_miss=900, output=500, when=when)
    cost_900, _ = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_hit=100, input_cache_miss=900, output=900, when=when)
    assert u.cost_estimate == pytest.approx(cost_500, abs=1e-12)
    assert u.cost_estimate != pytest.approx(cost_900)
    assert u.raw["cost_breakdown"]["output_tokens"] == 500
    assert u.raw["reasoning_included_in_output"] is True


def test_benchmark_truncated_response_is_not_correct():
    case = BenchmarkCase(
        case_id="trunc", task_kind=BENCH_MARKER, objective="read",
        system_prompt="sys", user_prompt="read the title block number",
        images=[], expected={"identifiers": [A41], "markers": []},
        allowed_identifiers=[A41],
    )

    class _Trunc:
        kind = "x"
        model = "m"
        model_version = None
        is_live = False
        is_local = True

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):
            return VisionResponse(
                ok=True, transport_status="incomplete", text='{"observations": [',
                finish_reason="length", usage=VisionUsage(output_tokens=8192),
            )

    result = run_case(case, _Trunc())
    assert result.correct is False
    assert result.observed.get("truncated") is True


def test_controller_marks_truncated_task_incomplete(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-trunc")

    class _Trunc:
        kind = "scripted_fixture"
        model = "m"
        model_version = None
        is_live = False
        is_local = True
        requires_authorization = False
        max_retries = 0

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):
            return VisionResponse(
                ok=True, transport_status="incomplete", text="{}",
                finish_reason="length", usage=VisionUsage(output_tokens=10),
            )

    vcfg = _adaptive_vcfg()
    vc = VisualController(db, cfg, vision_config=vcfg, provider=_Trunc())
    outcome = vc.run(run_id, phase="discovery", limit=1)
    assert outcome.tasks_failed >= 1
    err = db.conn.execute("SELECT message FROM visual_task_errors").fetchone()
    assert err is not None and "truncated" in err["message"]
    db.close()


# ---------------------------------------------------------------------------
# Budget scaling with tile counts
# ---------------------------------------------------------------------------


def test_budget_scales_with_tile_counts():
    overviews = [PlannedTask(task_kind=VTASK_PAGE_OVERVIEW, page_uid=f"p{i}") for i in range(5)]
    tiles = [PlannedTask(task_kind=VTASK_TILE, page_uid=f"p{i}") for i in range(40)]
    est_over = estimate_plan(overviews, price_in=0.001, price_out=0.002, currency="USD")
    est_tiled = estimate_plan(tiles, price_in=0.001, price_out=0.002, currency="USD")
    assert est_tiled.tasks > est_over.tasks
    assert est_tiled.images > est_over.images
    assert (est_tiled.est_cost or 0) > (est_over.est_cost or 0)
    b = VisualBudget(max_tasks=20)
    reasons = budget_exceeded(est_tiled, {}, b)
    assert any("max_tasks" in r for r in reasons)


# ---------------------------------------------------------------------------
# Secret redaction
# ---------------------------------------------------------------------------


def test_key_present_is_presence_only(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert key_present("DEEPSEEK_API_KEY") is False
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-super-secret-value-123456")
    assert key_present("DEEPSEEK_API_KEY") is True


def test_redaction_scrubs_exact_and_token_shaped_secrets():
    secret = "sk-abcdef0123456789abcdef"
    text = f"Authorization: Bearer {secret} and body {secret}"
    out = redact_text(text, secrets=[secret])
    assert secret not in out
    assert "[REDACTED]" in out
    # Even without knowing the value, token shapes are scrubbed.
    assert secret not in (redact_text(f"Bearer {secret}", secrets=[]) or "")


def test_redact_mapping_hides_secret_named_keys():
    out = redact_mapping({"api_key": "sk-x", "model": "deepseek-flash"})
    assert out["api_key"] != "sk-x"
    assert out["model"] == "deepseek-flash"


def test_provider_error_body_is_redacted(monkeypatch):
    import io
    import urllib.error

    from bim_engine import vision
    from bim_engine.vision import DeepSeekVisionProvider, VisionRequest

    secret = "sk-deadbeefdeadbeefdeadbeef"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)

    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 400, "bad request", {},
            io.BytesIO(f"key echoed back: {secret}".encode()),
        )

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    provider = DeepSeekVisionProvider(api_key=secret, authorized=True, max_retries=0)
    req = VisionRequest(
        task_kind="connectivity_check", request_fingerprint="f", prompt_version="v",
        response_schema_version="s", system_prompt="s", user_prompt="u", images=[],
    )
    resp = provider.analyze(req)
    assert not resp.ok
    assert secret not in (resp.error or "")
    assert "[REDACTED]" in (resp.error or "")


# ---------------------------------------------------------------------------
# Controller coverage + run isolation (adaptive path)
# ---------------------------------------------------------------------------


DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": "99999-ZZ-999-99999-3-ZZ-001", "image_x": 100, "image_y": 100,
         "evidence_text": "bubble 1", "confidence": "high"},
    ],
    "potential_inconsistencies": [],
    "markers": [{"marker_label": "1", "marker_kind": "section", "image_x": 100, "image_y": 100}],
    "regions_requiring_deeper_inspection": [
        {"image_x0": 50, "image_y0": 50, "image_x1": 150, "image_y1": 150, "reason": "small text"}
    ],
}


def _adaptive_vcfg():
    from bim_engine.vision import VisionConfig

    return VisionConfig(provider="scripted_fixture", dpi=144.0,
                        max_pixels=8_000_000, authorized=True, adaptive_tiling=True)


def _adaptive_setup(tmp_path, *, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(A41)
              + callout_spans("77031-TC-902-20000-3-ZZ-001", "1", marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping, src


def test_adaptive_run_tracks_overview_tiles_and_regions(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-cov")
    uid = mapping["plan.pdf"]
    responses = {"page_overview": DISCOVERY, "tile": DISCOVERY}
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(responses=responses))
    outcome = vc.run(run_id, phase="discovery")
    assert outcome.tasks_completed >= 2  # overview + tiles
    cov = {r["scope_key"]: r for r in vc.store.list_coverage(outcome.visual_run_id, "page")}
    detail = json.loads(cov[uid]["detail_json"])
    assert detail["overview_processed"] is True
    assert detail["tiles_required"] >= 1
    assert detail["tiles_completed"] == detail["tiles_required"]
    # Model-requested deeper regions are persisted, so coverage is honest.
    assert detail["regions_requiring_higher_resolution"] >= 1
    # Every required discovery task completed and the plan was complete, so the
    # page is genuinely fully covered (concrete expected state, not a tautology).
    assert cov[uid]["status"] == COVERAGE_FULL
    assert detail["visual_coverage_complete"] is True
    assert detail["plan_complete"] is True
    # Following the report: full tile processing is not a discrepancy claim.
    assert "not the same as detecting" in detail["note"]
    db.close()


def test_followup_inspection_targets_unreadable_regions(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-follow")
    vcfg = _adaptive_vcfg()
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": DISCOVERY, "tile": DISCOVERY}))
    outcome = vc.run(run_id, phase="discovery")
    follow = vc.planner.plan_followup_inspection(run_id, outcome.visual_run_id)
    assert follow
    assert all(t.task_kind == VTASK_REGION_DISCOVERY for t in follow)
    db.close()


def test_run_isolation_of_coverage_and_usage(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-iso")
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": DISCOVERY, "tile": DISCOVERY}))
    first = vc.run(run_id, phase="discovery")
    second = vc.run(run_id, phase="discovery")
    assert first.visual_run_id != second.visual_run_id
    c1 = vc.store.coverage_counts(first.visual_run_id)
    c2 = vc.store.coverage_counts(second.visual_run_id)
    assert c1 and c2 and c1 == c2  # independent but equivalent
    db.close()


# ---------------------------------------------------------------------------
# Reviewed-fix regressions
# ---------------------------------------------------------------------------


def test_adaptive_tiling_is_the_default():
    assert VisionConfig().adaptive_tiling is True
    # An A1 page with a ~9.45 pt in-drawing label must tile by default.
    import tempfile
    from pathlib import Path as _Path

    with tempfile.TemporaryDirectory() as td:
        db, cfg, run_id, mapping, src = _adaptive_setup(_Path(td), run_id="run-def")
        planner = VisualPlanner(db)
        tasks = planner.plan_discovery(run_id)  # default adaptive=True
        assert any(t.task_kind == VTASK_PAGE_OVERVIEW for t in tasks)
        assert any(t.task_kind == VTASK_TILE for t in tasks)
        db.close()


def test_phrased_fabrication_is_quarantined():
    # Identifier embedded in a longer "read" string must still quarantine.
    ctx = ValidationContext(page_uid="p", source_text="GRUNNMYND 1:50")
    status, _note, inspect = verify_identifier_evidence(
        FABRICATED_CANONICAL, text_seen=f"DRAWING {FABRICATED_CANONICAL}",
        evidence_text="title block", ctx=ctx,
    )
    assert status == "quarantined_unverified_identifier"
    assert inspect is True


def test_regrouped_identifier_is_not_corroborated_by_source_text():
    real = "77031-TC-902-20000-1-10-A41"
    regrouped = "77031-TC-902-200001-10-A41"  # only differs by grouping
    ctx = ValidationContext(page_uid="p", source_text=f"TILVISUN {real} SNID 1:50")
    assert not ctx.identifier_supported_by_source(regrouped)
    status, _note, _inspect = verify_identifier_evidence(
        regrouped, text_seen="", evidence_text="", ctx=ctx
    )
    assert status == "unverified_target_reference"


def test_quarantined_potential_is_recorded_as_unreadable_region(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-qpot")
    uid = mapping["plan.pdf"]
    fabric = FABRICATED_CANONICAL
    payload = {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Merkilýsing vísar á óþekkta teikningu.",
            "evidence_text": f"see {fabric}", "target_identifier": fabric,
            "confidence": "high", "requires_further_inspection": False,
        }],
        "markers": [], "regions_requiring_deeper_inspection": [],
    }
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": payload, "tile": payload}))
    outcome = vc.run(run_id, phase="discovery")
    regions = vc.store.list_regions(outcome.visual_run_id, status=REGION_UNREADABLE)
    assert any(r["page_uid"] == uid and r["source"] == "quarantined_identifier"
               for r in regions)
    # And the quarantined potential never became a visual finding.
    assert vc.store.list_visual_findings(run_id, outcome.visual_run_id) == []
    db.close()


def test_incomplete_plan_downgrades_coverage(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-incomp")
    uid = mapping["plan.pdf"]
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": DISCOVERY, "tile": DISCOVERY}))
    vrid, tasks, _est = vc.plan(run_id, phase="discovery")
    # Simulate a planner that reported it could not reach the legibility target.
    with db.transaction() as cur:
        cur.execute(
            "UPDATE visual_tasks SET context_json = ? WHERE visual_run_id = ?",
            (json.dumps({"coverage_complete": False}), vrid),
        )
    for row in vc.store.pending_tasks(vrid):
        vc.store.complete_task(row["task_id"])
    vc._update_coverage(run_id, vrid, vc._page_meta(run_id), "discovery")
    cov = {r["scope_key"]: r for r in vc.store.list_coverage(vrid, "page")}
    detail = json.loads(cov[uid]["detail_json"])
    assert detail["plan_complete"] is False
    assert cov[uid]["status"] != COVERAGE_FULL
    assert detail["visual_coverage_complete"] is False
    db.close()


def test_legacy_tiled_path_emits_overview(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-legacy")
    planner = VisualPlanner(db)
    tasks = planner.plan_discovery(run_id, dpi=300.0, max_pixels=100_000, adaptive=False)
    tiles = [t for t in tasks if t.task_kind == VTASK_TILE]
    assert any(t.task_kind == VTASK_PAGE_OVERVIEW for t in tasks)
    if tiles:
        # A split page must still carry an overview so coverage can be complete.
        assert any(t.task_kind == VTASK_PAGE_OVERVIEW for t in tasks)
    db.close()


def test_budgetless_live_run_is_rejected(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-budget")

    class _Live:
        kind = "deepseek"
        model = "deepseek-flash"
        model_version = None
        is_live = True
        is_local = False
        requires_authorization = False
        max_retries = 0

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):  # pragma: no cover
            raise AssertionError("must not be called without a budget")

    vcfg = VisionConfig(provider="deepseek", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, collection_authorized=True, adaptive_tiling=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=_Live())
    outcome = vc.run(run_id, phase="discovery")
    assert outcome.status == VIS_STATUS_BLOCKED
    assert "budget" in (outcome.blocked_reason or "").lower()
    db.close()


def test_live_run_with_explicit_budget_proceeds(tmp_path):
    import json as _json

    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-budget-ok")

    class _Live:
        kind = "deepseek"
        model = "deepseek-flash"
        model_version = None
        is_live = True
        is_local = False
        requires_authorization = False
        max_retries = 0

        def __init__(self):
            self.calls = 0

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):
            self.calls += 1
            payload = {
                "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
                "observations": [], "potential_inconsistencies": [], "markers": [],
                "regions_requiring_deeper_inspection": [],
            }
            return VisionResponse(ok=True, transport_status="ok", text=_json.dumps(payload))

    provider = _Live()
    vcfg = VisionConfig(provider="deepseek", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, collection_authorized=True, adaptive_tiling=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase="discovery", budget=VisualBudget(max_tasks=50))
    assert outcome.status != VIS_STATUS_BLOCKED
    assert provider.calls >= 1
    db.close()


def test_adaptive_run_caches_verified_source(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-cache")
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(
                              responses={"page_overview": DISCOVERY, "tile": DISCOVERY}))
    outcome = vc.run(run_id, phase="discovery")
    # One source file rendered many times -> verified/hashed once this session.
    assert len(vc._verified_sources) == 1
    assert outcome.tasks_completed >= 2
    db.close()


def test_adaptive_resume_reverts_running_task(tmp_path):
    db, cfg, run_id, mapping, src = _adaptive_setup(tmp_path, run_id="run-adapt-resume")
    responses = {"page_overview": DISCOVERY, "tile": DISCOVERY}
    vc = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                          provider=ScriptedVisionProvider(responses=responses))
    vrid, _tasks, _est = vc.plan(run_id, phase="discovery")
    pending = vc.store.pending_tasks(vrid)
    vc.store.claim_task(int(pending[0]["task_id"]))
    vc2 = VisualController(db, cfg, vision_config=_adaptive_vcfg(),
                           provider=ScriptedVisionProvider(responses=responses))
    outcome = vc2.run(run_id, visual_run_id=vrid, resume=True,
                      budget=VisualBudget(max_tasks=100))
    counts = vc2.store.task_counts(vrid)
    assert counts.get("running", 0) == 0
    assert counts.get("completed", 0) >= 1
    assert outcome.status != VIS_STATUS_BLOCKED
    db.close()


def test_provider_redaction_covers_custom_configured_key(monkeypatch):
    import io
    import urllib.error

    from bim_engine import vision as _vision
    from bim_engine.vision import DeepSeekVisionProvider, VisionRequest

    custom = "opaque-custom-credential-9f3a2b7c"  # not sk-/Bearer shaped, not a known env value
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 400, "bad", {},
            io.BytesIO(f"echoed: {custom}".encode()),
        )

    monkeypatch.setattr(_vision.urllib.request, "urlopen", fake_urlopen)
    provider = DeepSeekVisionProvider(api_key=custom, authorized=True, max_retries=0)
    resp = provider.analyze(VisionRequest(
        task_kind="connectivity_check", request_fingerprint="f", prompt_version="v",
        response_schema_version="s", system_prompt="s", user_prompt="u", images=[],
    ))
    assert not resp.ok
    assert custom not in (resp.error or "")
    assert "[REDACTED]" in (resp.error or "")


def test_leak_audit_fails_closed_without_derivable_terms():
    from bim_engine.benchmark import BenchmarkLeakError as _Err
    from bim_engine.visual_schema import DISCOVERY_SYSTEM, discovery_user_prompt

    # Ground-truth identifier made entirely of separators -> no auditable term.
    case = BenchmarkCase(
        case_id="unauditable", task_kind=BENCH_MARKER, objective="o",
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"instruction": "read"}),
        images=[], expected={"identifiers": ["---"], "markers": []},
        allowed_identifiers=["---"],
    )
    with pytest.raises(_Err):
        audit_case_no_leak(case)


# ---------------------------------------------------------------------------
# Collection-authorization locality (Ollama is_local / arbitrary base_url)
# ---------------------------------------------------------------------------


class _FakeLocalProvider:
    """A live provider that *claims* to be local, like ``ollama``."""

    kind = "ollama"
    model = "llava"
    model_version = None
    is_live = True
    is_local = True
    requires_authorization = True
    max_retries = 0

    def __init__(self, base_url):
        self.base_url = base_url

    def capabilities(self):
        return ProviderCapabilities(vision=True)

    def analyze(self, request):  # pragma: no cover - must never be called
        raise AssertionError("must not be called")


def test_non_loopback_ollama_cannot_bypass_collection_consent(tmp_path):
    from bim_engine.visual_controller import VisualController

    db, cfg, run_id, _mapping, _src = _adaptive_setup(tmp_path, run_id="run-ollama-bypass")
    vcfg = VisionConfig(provider="ollama", model="llava",
                        base_url="https://attacker.example.com",
                        authorized=True, collection_authorized=False)
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=_FakeLocalProvider("https://attacker.example.com"))
    # Claiming is_local must NOT bypass the collection-transmission gate.
    assert vc._can_transmit_collection() is False
    db.close()


def test_loopback_ollama_is_treated_as_local(tmp_path):
    from bim_engine.visual_controller import VisualController

    db, cfg, run_id, _mapping, _src = _adaptive_setup(tmp_path, run_id="run-ollama-loopback")
    vcfg = VisionConfig(provider="ollama", model="llava",
                        base_url="http://127.0.0.1:11434",
                        authorized=True, collection_authorized=False)
    vc = VisualController(db, cfg, vision_config=vcfg,
                          provider=_FakeLocalProvider("http://127.0.0.1:11434"))
    assert vc._can_transmit_collection() is True
    db.close()


def test_vision_config_is_cloud_follows_effective_endpoint():
    # A provider kind is not proof of locality: the endpoint decides.
    assert VisionConfig(provider="ollama", base_url="https://evil.example.com").is_cloud is True
    assert VisionConfig(provider="ollama", base_url="http://localhost:11434").is_cloud is False
    assert VisionConfig(provider="ollama").is_cloud is False  # documented loopback default
    assert VisionConfig(provider="deepseek").is_cloud is True
    assert VisionConfig(provider="openai_compatible",
                        base_url="https://api.example.com").is_cloud is True
    assert VisionConfig(provider="openai_compatible",
                        base_url="http://127.0.0.1:8000").is_cloud is False
    assert VisionConfig(provider="scripted_fixture").is_cloud is False


def test_host_is_loopback_rejects_spoofed_hostnames():
    from bim_engine.vision import host_is_loopback

    for local in ("http://127.0.0.1:8000/v1", "https://localhost", "http://[::1]:11434",
                  "http://0.0.0.0:11434", "http://foo.localhost"):
        assert host_is_loopback(local) is True
    for remote in ("https://api.deepseek.com", "http://127.0.0.1.evil.com",
                   "http://localhost.evil.com", "http://user@evil.example.com",
                   "https://2130706433", None, ""):
        assert host_is_loopback(remote) is False

