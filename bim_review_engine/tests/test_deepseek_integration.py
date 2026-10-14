"""DeepSeek V4.1 Flash integration tests (offline, mocked transport)."""

from __future__ import annotations

import base64
import io
import json
import urllib.error

import pytest

from bim_engine import vision
from bim_engine.config import Config
from bim_engine.constants import (
    PROVIDER_DEEPSEEK,
    VIS_PHASE_DISCOVERY,
    VIS_STATUS_BLOCKED,
    VIS_STATUS_COMPLETED,
    VALID_REJECTED,
    VALID_UNVERIFIED_REF,
)
from bim_engine.deepseek import DEEPSEEK_FLASH_PRICING, DEEPSEEK_MODEL_ID
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import (
    DeepSeekVisionProvider,
    ImageInput,
    ProviderCapabilities,
    ScriptedVisionProvider,
    VisionConfig,
    VisionRequest,
    build_provider,
    load_vision_config,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_planning import VisualBudget
from bim_engine.visual_schema import SchemaError, ValidationContext, extract_json, validate_discovery
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run
from tests._deepseek_fakes import (
    DISCOVERY_JSON as _DISCOVERY_JSON,
    FakeResponse as _FakeResponse,
    ok_body as _ok_body,
)

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
FABRICATED = "77031-TC-902-99999-1-10-ZZ9"


def _req(images: int = 1, fingerprint: str = "fp1") -> VisionRequest:
    return VisionRequest(
        task_kind="page_overview",
        request_fingerprint=fingerprint,
        prompt_version="4.0.0",
        response_schema_version="4.0.0",
        system_prompt="sys",
        user_prompt="user",
        images=[
            ImageInput(media_type="image/png", data=b"\x89PNG", label="page",
                       page_uid=f"p{i}")
            for i in range(images)
        ],
        context={},
        max_output_tokens=100,
        timeout_s=5.0,
    )


# ---------------------------------------------------------------------------
# Provider identity / request serialization
# ---------------------------------------------------------------------------


def test_deepseek_defaults_and_model_selection():
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    assert provider.kind == PROVIDER_DEEPSEEK
    assert provider.model == DEEPSEEK_MODEL_ID == "deepseek-flash"
    assert provider.model_version == "DeepSeek-V4.1-Flash"
    assert provider.is_live is True and provider.is_local is False
    assert provider._endpoint() == "https://api.deepseek.com/chat/completions"
    built = build_provider(VisionConfig(provider="deepseek", authorized=True, model="deepseek-flash"))
    assert isinstance(built, DeepSeekVisionProvider)
    assert built.model == "deepseek-flash"


def test_deepseek_body_serializes_multiple_images_and_detail():
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, image_detail="high")
    body = provider._build_body(_req(images=2))
    assert body["model"] == "deepseek-flash"
    assert body["response_format"] == {"type": "json_object"}
    assert "temperature" not in body  # unsupported/ignored in thinking mode
    content = body["messages"][1]["content"]
    images = [c for c in content if c["type"] == "image_url"]
    assert len(images) == 2
    data_url = images[0]["image_url"]["url"]
    assert data_url.startswith("data:image/png;base64,")
    assert base64.b64decode(data_url.split(",", 1)[1]) == b"\x89PNG"
    assert images[0]["image_url"]["detail"] == "high"


def test_deepseek_reasoning_and_json_configuration():
    on = DeepSeekVisionProvider(api_key="k", authorized=True, reasoning_effort="max")
    body = on._build_body(_req())
    assert body["reasoning_effort"] == "max" and body["thinking"] == {"type": "enabled"}

    off = DeepSeekVisionProvider(api_key="k", authorized=True, thinking=False)
    body_off = off._build_body(_req())
    assert body_off["thinking"] == {"type": "disabled"} and "reasoning_effort" not in body_off

    no_json = DeepSeekVisionProvider(api_key="k", authorized=True, json_mode=False)
    assert "response_format" not in no_json._build_body(_req())


def test_deepseek_capabilities_carry_verified_pricing():
    caps = DeepSeekVisionProvider(api_key="k").capabilities()
    assert caps.max_images_per_request == 600
    assert caps.max_image_tokens == 1024
    assert caps.pricing_input_per_1k == pytest.approx(0.0003)
    assert caps.pricing_output_per_1k == pytest.approx(0.0012)
    assert caps.pricing_effective_date == "2026-10-08"
    assert "deepseek.com" in (caps.pricing_source_url or "")


# ---------------------------------------------------------------------------
# Authorization / credentials
# ---------------------------------------------------------------------------


def test_deepseek_refuses_without_authorization(monkeypatch):
    called = {"n": 0}

    def boom(*a, **k):
        called["n"] += 1
        raise AssertionError("network must not be contacted")

    monkeypatch.setattr(vision.urllib.request, "urlopen", boom)
    provider = DeepSeekVisionProvider(api_key="secret", authorized=False)
    resp = provider.analyze(_req())
    assert not resp.ok and resp.transport_status == "refused"
    assert called["n"] == 0


def test_deepseek_refuses_without_api_key():
    provider = DeepSeekVisionProvider(api_key=None, authorized=True)
    resp = provider.analyze(_req())
    assert not resp.ok and resp.transport_status == "refused"


def test_deepseek_api_key_env_resolution(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "s3cret-value")
    cfg = VisionConfig(provider="deepseek")
    assert cfg.effective_api_key_env() == "DEEPSEEK_API_KEY"
    assert cfg.api_key() == "s3cret-value"
    provider = build_provider(cfg)
    assert provider.api_key == "s3cret-value"
    # an explicit override is honoured
    monkeypatch.setenv("MY_KEY", "other")
    cfg2 = VisionConfig(provider="deepseek", api_key_env="MY_KEY")
    assert cfg2.effective_api_key_env() == "MY_KEY" and cfg2.api_key() == "other"


def test_deepseek_provenance_never_leaks_key():
    provider = DeepSeekVisionProvider(api_key="s3cret-value", authorized=True)
    dump = json.dumps(provider.provenance(), default=str)
    assert "s3cret-value" not in dump
    assert provider.pricing_snapshot()["effective_date"] == "2026-10-08"


def test_load_vision_config_deepseek_overrides(monkeypatch):
    cfg = load_vision_config(None, {
        "provider": "deepseek", "reasoning_effort": "low", "thinking": False,
        "image_detail": "original", "max_retries": 1,
    })
    assert cfg.provider == "deepseek" and cfg.reasoning_effort == "low"
    assert cfg.thinking is False and cfg.image_detail == "original" and cfg.max_retries == 1


# ---------------------------------------------------------------------------
# Usage accounting / cost
# ---------------------------------------------------------------------------


def test_deepseek_parses_usage_and_computes_cost(monkeypatch):
    usage = {
        "prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500,
        "prompt_cache_hit_tokens": 200, "prompt_cache_miss_tokens": 800,
        "completion_tokens_details": {"reasoning_tokens": 120},
    }

    def fake_urlopen(req, timeout=None):
        assert req.headers["Authorization"].startswith("Bearer ")
        return _FakeResponse(_ok_body('{"ok": true}', usage))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    resp = provider.analyze(_req(images=2))
    assert resp.ok and resp.usage.input_tokens == 1000
    assert resp.usage.output_tokens == 500 and resp.usage.images == 2
    assert resp.usage.raw["reasoning_tokens"] == 120
    assert resp.usage.raw["prompt_cache_hit_tokens"] == 200
    expected, _ = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_hit=200, input_cache_miss=800, output=500,
        when=provider._last_request_at,
    )
    assert resp.usage.cost_estimate == pytest.approx(expected)
    assert resp.usage.currency == "USD"
    assert resp.attempts == 1


# ---------------------------------------------------------------------------
# Retries, timeouts, rate limits, malformed output
# ---------------------------------------------------------------------------


def test_deepseek_retries_rate_limit_then_succeeds(monkeypatch):
    calls = {"n": 0}
    sleeps = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(
                "https://api.deepseek.com", 429, "rate limited",
                {"Retry-After": "0"}, io.BytesIO(b"slow down"),
            )
        return _FakeResponse(_ok_body('{"ok": true}'))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision.time, "sleep", lambda s: sleeps.__setitem__("n", sleeps["n"] + 1))
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, max_retries=2)
    resp = provider.analyze(_req())
    assert resp.ok and resp.attempts == 2 and calls["n"] == 2
    assert sleeps["n"] == 1


def test_deepseek_retries_timeout_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("timed out")
        return _FakeResponse(_ok_body('{"ok": true}'))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision.time, "sleep", lambda s: None)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, max_retries=1)
    resp = provider.analyze(_req())
    assert resp.ok and resp.attempts == 2


def test_deepseek_retries_exhausted_reports_rate_limited(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 429, "rate limited", {}, io.BytesIO(b"slow")
        )

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision.time, "sleep", lambda s: None)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, max_retries=1)
    resp = provider.analyze(_req())
    assert not resp.ok and resp.transport_status == "rate_limited" and resp.attempts == 2
    assert resp.http_status == 429


def test_deepseek_non_retryable_auth_error(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 401, "unauthorized", {}, io.BytesIO(b"bad key")
        )

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision.time, "sleep", lambda s: None)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, max_retries=3)
    resp = provider.analyze(_req())
    assert not resp.ok and resp.http_status == 401 and calls["n"] == 1


def test_empty_and_invalid_json_raise_schema_error():
    with pytest.raises(SchemaError):
        extract_json("")
    with pytest.raises(SchemaError):
        extract_json("this is not json")
    with pytest.raises(SchemaError):
        extract_json('{"a": ')


def test_truncated_response_records_finish_reason(monkeypatch):
    def fake_urlopen(req, timeout=None):
        return _FakeResponse(_ok_body('{"partial": ', usage=None, finish="length"))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    resp = provider.analyze(_req())
    assert resp.ok
    assert resp.usage.raw["finish_reason"] == "length"
    with pytest.raises(SchemaError):
        extract_json(resp.text)


# ---------------------------------------------------------------------------
# Evidence validation (fabricated references / out-of-bounds coordinates)
# ---------------------------------------------------------------------------


def test_fabricated_identifier_and_out_of_bounds_are_validated():
    obj = {
        "observations": [{
            "observation_type": "cross_reference", "text_seen": "see note",
            "target_identifier": FABRICATED, "image_x": 999999, "image_y": 999999,
            "evidence_text": "text", "confidence": "high",
        }],
    }
    ctx = ValidationContext(page_uid="p", known_identifiers=set(), allowed_identifiers=set())
    out = validate_discovery(obj, ctx)
    obs = out.observations[0]
    assert obs.target_identifier_known is False
    assert obs.validation_status in (VALID_UNVERIFIED_REF, VALID_REJECTED)
    assert obs.pdf_x is None  # out-of-bounds never becomes a page coordinate


# ---------------------------------------------------------------------------
# Controller-level: collection gate, budget, resume, schema errors
# ---------------------------------------------------------------------------


def _setup(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-ds")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id


def _mock_ok(monkeypatch, content=_DISCOVERY_JSON, usage=None):
    body = _ok_body(content, usage or {
        "prompt_tokens": 800, "completion_tokens": 200, "total_tokens": 1000,
        "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 800,
    })
    monkeypatch.setattr(vision.urllib.request, "urlopen", lambda req, timeout=None: _FakeResponse(body))


def test_deepseek_retries_empty_json_output(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return _FakeResponse(_ok_body(""))
        return _FakeResponse(_ok_body('{"observations": []}'))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision.time, "sleep", lambda s: None)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True, max_retries=2)
    resp = provider.analyze(_req())
    assert resp.ok and resp.attempts == 2 and calls["n"] == 2
    assert resp.text == '{"observations": []}'


def test_collection_gate_treats_loopback_as_local(tmp_path):
    from bim_engine.visual_controller import VisualController, _host_is_loopback
    assert _host_is_loopback("http://127.0.0.1:8000/v1")
    assert _host_is_loopback("http://localhost:11434")
    assert not _host_is_loopback("https://api.deepseek.com")
    assert not _host_is_loopback(None)

    db, cfg, run_id = _setup(tmp_path)

    class FakeProvider:
        kind = "openai_compatible"
        model = "m"
        model_version = None
        is_live = True
        is_local = False
        requires_authorization = True
        max_retries = 0

        def __init__(self, base_url):
            self.base_url = base_url

        def capabilities(self):
            return ProviderCapabilities(vision=True)

        def analyze(self, request):  # pragma: no cover
            raise AssertionError("must not be called")

    vcfg = VisionConfig(provider="openai_compatible", model="m", base_url="http://127.0.0.1:8000",
                        authorized=True, collection_authorized=False)
    local = VisualController(db, cfg, vision_config=vcfg, provider=FakeProvider("http://127.0.0.1:8000"))
    assert local._can_transmit_collection() is True
    cloud = VisualController(db, cfg, vision_config=vcfg, provider=FakeProvider("https://api.deepseek.com"))
    assert cloud._can_transmit_collection() is False
    db.close()


def test_controller_blocks_cloud_without_collection_consent(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    monkeypatch.setattr(vision.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")))
    vcfg = VisionConfig(provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
                        authorized=True, collection_authorized=False)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)
    assert outcome.status == VIS_STATUS_BLOCKED
    assert "collection-specific" in (outcome.blocked_reason or "")
    db.close()


def test_controller_runs_deepseek_with_consent_and_records_usage(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    _mock_ok(monkeypatch)
    vcfg = VisionConfig(provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
                        authorized=True, collection_authorized=True)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_tasks=10))
    assert outcome.status == VIS_STATUS_COMPLETED
    assert outcome.tasks_completed == 2
    totals = vc.store.usage_totals(outcome.visual_run_id)
    assert totals["input_tokens"] > 0 and totals["output_tokens"] > 0
    assert totals["cost"] > 0
    # provider/model provenance and attempt count are stored
    resp = db.conn.execute(
        "SELECT usage_json, provider, model FROM visual_model_responses "
        "WHERE visual_run_id = ? LIMIT 1", (outcome.visual_run_id,)
    ).fetchone()
    assert resp["provider"] == "deepseek" and resp["model"] == "deepseek-flash"
    import json as _json
    assert _json.loads(resp["usage_json"])["raw"]["provider_attempts"] == 1
    db.close()


def test_controller_budget_max_cost_skips_live_calls(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        return _FakeResponse(_ok_body(_DISCOVERY_JSON))

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    vcfg = VisionConfig(provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
                        authorized=True, collection_authorized=True)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    from bim_engine.visual_planning import VisualBudget
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_cost=1e-12))
    assert calls["n"] == 0
    assert outcome.tasks_completed == 0 and outcome.tasks_skipped >= 1
    db.close()


def test_controller_records_schema_error_and_resume(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    _mock_ok(monkeypatch, content="not json at all")
    vcfg = VisionConfig(provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
                        authorized=True, collection_authorized=True)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY, budget=VisualBudget(max_tasks=10))
    assert outcome.tasks_failed == 2
    errors = db.conn.execute("SELECT COUNT(*) n FROM visual_task_errors").fetchone()["n"]
    parsed_bad = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_model_responses WHERE parsed_ok = 0"
    ).fetchone()["n"]
    assert errors >= 1 and parsed_bad >= 1
    db.close()


def test_controller_resume_reverts_running_task(tmp_path, monkeypatch):
    db, cfg, run_id = _setup(tmp_path)
    _mock_ok(monkeypatch)
    vcfg = VisionConfig(provider="deepseek", dpi=72.0, max_pixels=20_000_000, adaptive_tiling=False,
                        authorized=True, collection_authorized=True)
    provider = DeepSeekVisionProvider(api_key="k", authorized=True)
    vc = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    vrid, _tasks, _est = vc.plan(run_id, phase=VIS_PHASE_DISCOVERY)
    pending = vc.store.pending_tasks(vrid)
    vc.store.claim_task(int(pending[0]["task_id"]))
    outcome = vc.run(run_id, visual_run_id=vrid, resume=True, budget=VisualBudget(max_tasks=10))
    assert outcome.status == VIS_STATUS_COMPLETED
    assert vc.store.task_counts(vrid).get("completed") == 2
    db.close()
