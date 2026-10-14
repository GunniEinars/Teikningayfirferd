"""Phase 4 provider-interface, authorization and usage tests."""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from bim_engine import vision
from bim_engine.constants import (
    AUTH_NOT_AUTHORIZED,
    PROVIDER_NULL,
    PROVIDER_OLLAMA,
    PROVIDER_OPENAI_COMPATIBLE,
    PROVIDER_SCRIPTED,
    VRESP_OK,
    VRESP_REFUSED,
    VRESP_TIMEOUT,
)
from bim_engine.vision import (
    ImageInput,
    NullVisionProvider,
    OllamaVisionProvider,
    OpenAICompatibleVisionProvider,
    ProviderCapabilities,
    ScriptedVisionProvider,
    VisionConfig,
    VisionConfigError,
    VisionRequest,
    build_provider,
    load_vision_config,
)

_REQ = VisionRequest(
    task_kind="page_overview",
    request_fingerprint="fp1",
    prompt_version="4.0.0",
    response_schema_version="4.0.0",
    system_prompt="sys",
    user_prompt="user",
    images=[ImageInput(media_type="image/png", data=b"\x89PNG", label="page", page_uid="p1")],
    context={},
    max_output_tokens=100,
    timeout_s=5.0,
)


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self._status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body

    def getcode(self):
        return self._status


def test_null_provider_is_default_and_refuses():
    cfg = VisionConfig()
    assert cfg.provider == PROVIDER_NULL
    provider = build_provider(cfg)
    assert isinstance(provider, NullVisionProvider)
    resp = provider.analyze(_REQ)
    assert not resp.ok
    assert resp.transport_status == VRESP_REFUSED


def test_scripted_provider_deterministic_lookup():
    provider = ScriptedVisionProvider(
        responses={"page_overview:p1": '{"observations": []}'}
    )
    r1 = provider.analyze(_REQ)
    r2 = provider.analyze(_REQ)
    assert r1.ok and r2.ok and r1.text == r2.text
    assert not provider.is_live  # never counts as live validation


def test_openai_provider_refuses_without_authorization(monkeypatch):
    called = {"n": 0}

    def boom(*a, **k):
        called["n"] += 1
        raise AssertionError("network must not be contacted")

    monkeypatch.setattr(vision.urllib.request, "urlopen", boom)
    provider = OpenAICompatibleVisionProvider(
        base_url="https://example.invalid", model="m", api_key="secret", authorized=False
    )
    resp = provider.analyze(_REQ)
    assert not resp.ok
    assert resp.transport_status == VRESP_REFUSED
    assert called["n"] == 0


def test_openai_provider_refuses_without_api_key(monkeypatch):
    provider = OpenAICompatibleVisionProvider(
        base_url="https://example.invalid", model="m", api_key=None, authorized=True
    )
    resp = provider.analyze(_REQ)
    assert not resp.ok and resp.transport_status == VRESP_REFUSED


def test_openai_provider_parses_response_and_usage(monkeypatch):
    body = json.dumps({
        "choices": [{"message": {"content": '{"observations": []}'}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
    }).encode()

    def fake_urlopen(req, timeout=None):
        assert "Authorization" in req.headers
        return _FakeResponse(body)

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    caps = ProviderCapabilities(
        vision=True, pricing_input_per_1k=0.01, pricing_output_per_1k=0.03, currency="USD"
    )
    provider = OpenAICompatibleVisionProvider(
        base_url="https://example.invalid", model="m", api_key="secret",
        authorized=True, capabilities=caps,
    )
    resp = provider.analyze(_REQ)
    assert resp.ok and resp.transport_status == VRESP_OK
    assert resp.usage.input_tokens == 100
    assert resp.usage.output_tokens == 50
    assert resp.usage.cost_estimate == pytest.approx(0.0025)
    assert resp.usage.currency == "USD"


def test_openai_provider_handles_rate_limit(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            "https://example.invalid", 429, "rate limited", {}, io.BytesIO(b"slow down")
        )

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    provider = OpenAICompatibleVisionProvider(
        base_url="https://example.invalid", model="m", api_key="k", authorized=True
    )
    resp = provider.analyze(_REQ)
    assert not resp.ok
    assert resp.transport_status == "rate_limited"
    assert resp.http_status == 429


def test_openai_provider_handles_timeout(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise TimeoutError("timed out")

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    provider = OpenAICompatibleVisionProvider(
        base_url="https://example.invalid", model="m", api_key="k", authorized=True
    )
    resp = provider.analyze(_REQ)
    assert not resp.ok and resp.transport_status == VRESP_TIMEOUT


def test_vision_config_provenance_never_leaks_secrets(monkeypatch):
    monkeypatch.setenv("BIM_VISUAL_API_KEY", "super-secret-value")
    cfg = VisionConfig(provider=PROVIDER_OPENAI_COMPATIBLE, model="m", api_key_env="BIM_VISUAL_API_KEY")
    prov = cfg.provenance()
    assert "super-secret-value" not in json.dumps(prov)
    assert "api_key" not in prov
    assert prov["authorization"] == AUTH_NOT_AUTHORIZED
    assert cfg.api_key() == "super-secret-value"


def test_vision_config_from_dict_rejects_unknown_and_coerces():
    with pytest.raises(VisionConfigError):
        VisionConfig.from_dict({"provider": "x", "nonsense": 1})
    cfg = VisionConfig.from_dict({"provider": "ollama", "authorized": "true", "dpi": "150"})
    assert cfg.authorized is True and cfg.dpi == 150.0


def test_load_vision_config_env_and_overrides(monkeypatch):
    monkeypatch.setenv("BIM_VISUAL_PROVIDER", PROVIDER_OPENAI_COMPATIBLE)
    monkeypatch.setenv("BIM_VISUAL_MODEL", "env-model")
    monkeypatch.setenv("BIM_VISUAL_AUTHORIZED", "1")
    cfg = load_vision_config(None, {"model": "override-model"})
    assert cfg.provider == PROVIDER_OPENAI_COMPATIBLE
    assert cfg.model == "override-model"
    assert cfg.authorized is True


def test_build_provider_requires_configuration():
    with pytest.raises(VisionConfigError):
        build_provider(VisionConfig(provider=PROVIDER_OPENAI_COMPATIBLE, model=None, base_url=None))
    with pytest.raises(VisionConfigError):
        build_provider(VisionConfig(provider=PROVIDER_OLLAMA, model=None))
    with pytest.raises(VisionConfigError):
        build_provider(VisionConfig(provider="does-not-exist"))


def test_ollama_provider_refuses_without_authorization():
    provider = OllamaVisionProvider(model="llava", authorized=False)
    assert provider.is_local
    resp = provider.analyze(_REQ)
    assert not resp.ok and resp.transport_status == VRESP_REFUSED
