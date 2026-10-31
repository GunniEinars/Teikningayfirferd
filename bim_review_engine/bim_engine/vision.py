"""Provider-neutral visual-model interface for Phase 4.

The engine talks to a visual model only through :class:`VisualModelProvider`.
No provider is active by default (:class:`NullVisionProvider` refuses every
call), and every *live* provider requires an explicit authorization flag before
a single byte leaves the process. Secrets are read from environment variables
and are never written to the database, reports or logs.

Provider scope
--------------
* ``null``               – default; refuses everything (proves no silent calls).
* ``scripted_fixture``   – deterministic responses for tests/offline runs.
* ``openai_compatible``  – generic ``/chat/completions`` vision endpoint.
* ``ollama``             – local-only vision backend.

The interface carries request/response, usage and capability metadata so the
orchestrator can plan within context/output/cost budgets without knowing which
provider is behind it.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

from .constants import (
    AUTH_AUTHORIZED,
    AUTH_NOT_AUTHORIZED,
    DEFAULT_MAX_OUTPUT_TOKENS,
    OUTPUT_TOKENS_BY_TASK,
    PROVIDER_DEEPSEEK,
    PROVIDER_NULL,
    PROVIDER_OLLAMA,
    PROVIDER_OPENAI_COMPATIBLE,
    PROVIDER_SCRIPTED,
    REASONING_OUTPUT_HEADROOM_BY_EFFORT,
    VRESP_ERROR,
    VRESP_INCOMPLETE,
    VRESP_OK,
    VRESP_REFUSED,
    VRESP_RATE_LIMITED,
    VRESP_TIMEOUT,
)
from .redaction import (
    REDACTED,
    key_present,
    redact_text,
    secret_values,
)
from .deepseek import (
    DEEPSEEK_API_KEY_ENV,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_DEFAULT_REASONING_EFFORT,
    DEEPSEEK_DETAIL_LEVELS,
    DEEPSEEK_MAX_IMAGE_TOKENS,
    DEEPSEEK_MAX_IMAGES_PER_REQUEST,
    DEEPSEEK_MAX_OUTPUT_TOKENS,
    DEEPSEEK_MAX_IMAGE_SIDE_PX,
    DEEPSEEK_CONTEXT_TOKENS,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
    DEEPSEEK_REASONING_EFFORTS,
    DEEPSEEK_RESPONSE_FORMAT_JSON,
    DEEPSEEK_RETRYABLE_HTTP,
    DeepSeekPricing,
    pricing_for,
)

# -- provider kinds ---------------------------------------------------------
# WP4A: the bundled llama.cpp loopback runtime. It has no configurable remote
# endpoint, no API key and no authorization prompt, so it is declared here rather
# than in the frozen constants module (which is a Phase 5H integrity artifact).
PROVIDER_LLAMA_CPP_LOCAL = "llama_cpp_local"

# Environment variables that may carry configuration / secrets. None of these
# values are ever persisted.
ENV_PROVIDER = "BIM_VISUAL_PROVIDER"
ENV_MODEL = "BIM_VISUAL_MODEL"
ENV_BASE_URL = "BIM_VISUAL_BASE_URL"
ENV_API_KEY = "BIM_VISUAL_API_KEY"
ENV_AUTHORIZED = "BIM_VISUAL_AUTHORIZED"
ENV_REASONING_EFFORT = "BIM_VISUAL_REASONING_EFFORT"
# Collection-specific cloud-transmission consent. A configured API key does NOT
# authorize uploading confidential drawings; this flag (or --authorize-collection)
# is required before any non-local provider may receive rendered drawing data.
ENV_COLLECTION_AUTHORIZED = "BIM_CLOUD_DRAWINGS_AUTHORIZED"
DEFAULT_API_KEY_ENV = "BIM_VISUAL_API_KEY"

_TRUTHY = {"1", "true", "yes", "on"}


def reasoning_output_headroom(
    *,
    thinking: bool | None = None,
    reasoning_effort: str | None = None,
) -> int:
    """Extra output tokens to reserve for reasoning when thinking is enabled.

    DeepSeek counts reasoning tokens *inside* ``max_tokens``, so a task's
    structured answer shares its budget with the reasoning trace. Without this
    headroom a low explicit budget (e.g. a legacy 1024) is consumed by reasoning
    and the JSON answer truncates with ``finish_reason=length``.

    An explicit ``thinking=False`` disables thinking and reserves nothing. When
    thinking is enabled without a named effort the provider default effort is
    assumed. ``reasoning_effort='none'`` reserves nothing.
    """
    if thinking is False:
        return 0
    effort = reasoning_effort.strip().lower() if isinstance(reasoning_effort, str) else None
    if not effort:
        effort = DEEPSEEK_DEFAULT_REASONING_EFFORT if thinking else None
    if not effort or effort == "none":
        return 0
    return int(REASONING_OUTPUT_HEADROOM_BY_EFFORT.get(effort, 0))


def resolve_max_output_tokens(
    task_kind: str | None,
    configured: int | None = None,
    *,
    thinking: bool | None = None,
    reasoning_effort: str | None = None,
) -> int:
    """Choose a reasoning-aware output-token budget for a task.

    Complex visual reasoning (whole-sheet discovery, dense tiles) needs more
    headroom than simple extraction/verification, especially with thinking mode
    enabled. An explicit ``configured`` value (operator/config) is the *answer*
    budget; when thinking is enabled a reasoning headroom is added on top so the
    answer is not truncated. The result is capped at the provider's maximum.
    """
    if configured is not None and configured > 0:
        base = int(configured)
    elif task_kind and task_kind in OUTPUT_TOKENS_BY_TASK:
        base = int(OUTPUT_TOKENS_BY_TASK[task_kind])
    else:
        base = int(DEFAULT_MAX_OUTPUT_TOKENS)
    headroom = reasoning_output_headroom(
        thinking=thinking, reasoning_effort=reasoning_effort
    )
    return min(base + headroom, int(DEEPSEEK_MAX_OUTPUT_TOKENS))



class VisionConfigError(Exception):
    pass


class ProviderNotAuthorizedError(Exception):
    pass


# ---------------------------------------------------------------------------
# Data carried across the interface
# ---------------------------------------------------------------------------


@dataclass
class ImageInput:
    media_type: str
    data: bytes
    label: str
    page_uid: str
    render_id: int | None = None
    approximate: bool = False
    detail: str | None = None

    def size_bytes(self) -> int:
        return len(self.data)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "media_type": self.media_type,
            "page_uid": self.page_uid,
            "render_id": self.render_id,
            "bytes": self.size_bytes(),
            "approximate": self.approximate,
            "detail": self.detail,
        }


@dataclass
class VisionRequest:
    task_kind: str
    request_fingerprint: str
    prompt_version: str
    response_schema_version: str
    system_prompt: str
    user_prompt: str
    images: list[ImageInput]
    context: dict = field(default_factory=dict)
    max_output_tokens: int | None = None
    timeout_s: float = 120.0

    def to_metadata(self) -> dict:
        return {
            "task_kind": self.task_kind,
            "request_fingerprint": self.request_fingerprint,
            "prompt_version": self.prompt_version,
            "response_schema_version": self.response_schema_version,
            "image_count": len(self.images),
            "images": [i.to_dict() for i in self.images],
            "context_keys": sorted(self.context.keys()),
        }


@dataclass
class VisionUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    images: int | None = None
    cost_estimate: float | None = None
    currency: str | None = None
    raw: dict | None = None
    # Provider-reported reasoning tokens. Per OpenAI/DeepSeek accounting these
    # are a *subset* of ``output_tokens`` and must never be added to it again.
    reasoning_tokens: int | None = None

    def to_dict(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "images": self.images,
            "cost_estimate": self.cost_estimate,
            "currency": self.currency,
            "raw": self.raw,
            "reasoning_tokens": self.reasoning_tokens,
            "reasoning_included_in_output": self.reasoning_tokens is not None,
        }


@dataclass
class VisionResponse:
    ok: bool
    transport_status: str
    text: str = ""
    provider: str = ""
    model: str = ""
    latency_ms: int = 0
    http_status: int | None = None
    error: str | None = None
    usage: VisionUsage = field(default_factory=VisionUsage)
    attempts: int = 1
    retry_after_s: float | None = None
    # Provider stop reason. ``length`` means the model was cut off by the output
    # token budget and the payload must NOT be treated as a complete analysis.
    finish_reason: str | None = None

    @property
    def truncated(self) -> bool:
        return self.finish_reason == "length"

    @classmethod
    def refused(cls, provider: str, error: str) -> "VisionResponse":
        return cls(ok=False, transport_status=VRESP_REFUSED, provider=provider, error=error)

    @classmethod
    def transport_error(
        cls, provider: str, model: str, status: str, error: str,
        latency_ms: int = 0, http_status: int | None = None,
    ) -> "VisionResponse":
        return cls(
            ok=False, transport_status=status, provider=provider, model=model,
            error=error, latency_ms=latency_ms, http_status=http_status,
        )


@dataclass
class ProviderCapabilities:
    vision: bool = False
    supports_multiple_images: bool = False
    supports_json_schema: bool = False
    max_context_tokens: int | None = None
    max_output_tokens: int | None = None
    max_images_per_request: int | None = None
    max_image_pixels: int | None = None
    pricing_input_per_1k: float | None = None
    pricing_output_per_1k: float | None = None
    currency: str | None = None
    # Upper bound on tokens charged per image. When set, planning clamps the
    # generic (pixel-proportional) image estimate to this value, which keeps a
    # paid-run cost estimate grounded in the provider's documented behaviour.
    max_image_tokens: int | None = None
    # Detailed pricing provenance (cache tiers, time-of-day, source).
    pricing_input_cache_hit_per_1k: float | None = None
    pricing_input_cache_miss_per_1k: float | None = None
    pricing_offpeak_multiplier: float | None = None
    pricing_effective_date: str | None = None
    pricing_source_url: str | None = None

    def to_dict(self) -> dict:
        return {
            "vision": self.vision,
            "supports_multiple_images": self.supports_multiple_images,
            "supports_json_schema": self.supports_json_schema,
            "max_context_tokens": self.max_context_tokens,
            "max_output_tokens": self.max_output_tokens,
            "max_images_per_request": self.max_images_per_request,
            "max_image_pixels": self.max_image_pixels,
            "pricing_input_per_1k": self.pricing_input_per_1k,
            "pricing_output_per_1k": self.pricing_output_per_1k,
            "currency": self.currency,
            "max_image_tokens": self.max_image_tokens,
            "pricing_input_cache_hit_per_1k": self.pricing_input_cache_hit_per_1k,
            "pricing_input_cache_miss_per_1k": self.pricing_input_cache_miss_per_1k,
            "pricing_offpeak_multiplier": self.pricing_offpeak_multiplier,
            "pricing_effective_date": self.pricing_effective_date,
            "pricing_source_url": self.pricing_source_url,
        }


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class VisionConfig:
    provider: str = PROVIDER_NULL
    model: str | None = None
    base_url: str | None = None
    api_key_env: str = DEFAULT_API_KEY_ENV
    timeout_s: float = 120.0
    # ``None`` means "auto": a task-dependent budget is chosen per request (see
    # :func:`resolve_max_output_tokens`). An explicit value overrides it.
    max_output_tokens: int | None = None
    max_images_per_request: int = 4
    dpi: float = 144.0
    max_pixels: int = 8_000_000
    context_pt: float = 260.0
    authorized: bool = False
    collection_authorized: bool = False
    reasoning_effort: str | None = None
    thinking: bool | None = None
    image_detail: str | None = None
    json_mode: bool = True
    # ``None`` means "use the provider's documented default" (DeepSeek: 2). An
    # explicit ``0`` means exactly zero retries and must never be coerced to a
    # non-zero value (Phase 5J correction).
    max_retries: int | None = None
    is_local: bool | None = None
    # Readability-driven tiling: plan an overview plus overlapping tiles when the
    # overview cannot sustain a legible small-label height. On by default; the
    # only reason to disable it is a provider that genuinely reads full sheets.
    adaptive_tiling: bool = True
    params: dict = field(default_factory=dict)

    # -- secrets are resolved transiently, never stored ---------------------
    def effective_api_key_env(self) -> str:
        """Environment variable that actually carries the key.

        A DeepSeek config uses ``DEEPSEEK_API_KEY`` unless the operator
        explicitly overrode the variable name, so the official credential name
        is honoured without ever storing the secret.
        """
        if (
            self.provider == PROVIDER_DEEPSEEK
            and self.api_key_env == DEFAULT_API_KEY_ENV
        ):
            return DEEPSEEK_API_KEY_ENV
        return self.api_key_env

    def api_key(self) -> str | None:
        return os.environ.get(self.effective_api_key_env())

    def api_key_present(self) -> bool:
        """Presence-only credential check (never exposes the value or a prefix)."""
        return key_present(self.effective_api_key_env())

    def effective_max_retries(self) -> int:
        """The retry budget the provider will actually use.

        ``None`` (unset) resolves to the provider's documented default — DeepSeek
        uses 2, every other provider uses 0 — so stored provenance never records a
        misleading ``null``. An explicit value (including ``0``) is returned as-is.
        """
        if self.max_retries is not None:
            return int(self.max_retries)
        return 2 if self.provider == PROVIDER_DEEPSEEK else 0

    @property
    def is_configured(self) -> bool:
        return self.provider != PROVIDER_NULL

    @property
    def is_cloud(self) -> bool:
        """True when the provider transmits data off the local machine.

        Locality is decided by the *effective endpoint*, never by the provider
        kind alone: an ``ollama`` (or any) provider can be pointed at an
        arbitrary ``base_url``, so a non-loopback destination must count as
        cloud even when the provider is nominally "local".
        """
        return not destination_is_local(self.provider, self.base_url)

    @property
    def requires_authorization(self) -> bool:
        # Any non-null provider requires an explicit opt-in; a local provider
        # still does so, so nothing starts talking to a backend by accident.
        return self.provider != PROVIDER_NULL

    @property
    def can_call(self) -> bool:
        if self.provider == PROVIDER_NULL:
            return False
        if self.requires_authorization and not self.authorized:
            return False
        return True

    @property
    def can_transmit_collection(self) -> bool:
        """Cloud transmission requires *collection-specific* consent."""
        if not self.is_cloud:
            return True
        return bool(self.collection_authorized)

    def provenance(self) -> dict:
        """Safe-for-storage configuration snapshot. Never includes secrets."""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "endpoint_host": _host_of(self.base_url),
            "api_key_env": self.effective_api_key_env(),
            "timeout_s": self.timeout_s,
            "max_output_tokens": self.max_output_tokens,
            "max_images_per_request": self.max_images_per_request,
            "dpi": self.dpi,
            "max_pixels": self.max_pixels,
            "context_pt": self.context_pt,
            "authorized": bool(self.authorized),
            "authorization": AUTH_AUTHORIZED if self.authorized else AUTH_NOT_AUTHORIZED,
            "collection_authorized": bool(self.collection_authorized),
            "collection_authorization": (
                AUTH_AUTHORIZED if self.collection_authorized else AUTH_NOT_AUTHORIZED
            ),
            "is_cloud": self.is_cloud,
            "reasoning_effort": self.reasoning_effort,
            "thinking": self.thinking,
            "image_detail": self.image_detail,
            "json_mode": bool(self.json_mode),
            "adaptive_tiling": bool(self.adaptive_tiling),
            "max_retries": self.effective_max_retries(),
            "params": {k: v for k, v in self.params.items() if k not in _SECRET_KEYS},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "VisionConfig":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        unknown = set(data) - known
        if unknown:
            raise VisionConfigError(f"unknown vision config keys: {sorted(unknown)}")
        payload = {k: v for k, v in data.items() if k in known}
        # Coerce benign scalar types that arrive as strings from JSON/env.
        for key in ("timeout_s", "dpi", "context_pt"):
            if key in payload and payload[key] is not None:
                payload[key] = float(payload[key])
        for key in ("max_output_tokens", "max_images_per_request", "max_pixels", "max_retries"):
            if key in payload and payload[key] is not None:
                payload[key] = int(payload[key])
        for key in ("authorized", "collection_authorized", "json_mode", "adaptive_tiling"):
            if key in payload and payload[key] is not None:
                payload[key] = _as_bool(payload[key])
        if payload.get("thinking") is not None:
            payload["thinking"] = _as_bool(payload["thinking"])
        effort = payload.get("reasoning_effort")
        if effort is not None:
            effort = str(effort).strip().lower()
            if effort not in DEEPSEEK_REASONING_EFFORTS:
                raise VisionConfigError(
                    f"reasoning_effort must be one of {DEEPSEEK_REASONING_EFFORTS}"
                )
            payload["reasoning_effort"] = effort
        detail = payload.get("image_detail")
        if detail is not None:
            detail = str(detail).strip().lower()
            if detail not in DEEPSEEK_DETAIL_LEVELS:
                raise VisionConfigError(
                    f"image_detail must be one of {DEEPSEEK_DETAIL_LEVELS}"
                )
            payload["image_detail"] = detail
        return cls(**payload)

    @classmethod
    def from_env(cls, base: "VisionConfig | None" = None) -> "VisionConfig":
        cfg = base or cls()
        provider = os.environ.get(ENV_PROVIDER)
        if provider:
            cfg.provider = provider
        model = os.environ.get(ENV_MODEL)
        if model:
            cfg.model = model
        base_url = os.environ.get(ENV_BASE_URL)
        if base_url:
            cfg.base_url = base_url
        if _as_bool(os.environ.get(ENV_AUTHORIZED)):
            cfg.authorized = True
        if _as_bool(os.environ.get(ENV_COLLECTION_AUTHORIZED)):
            cfg.collection_authorized = True
        effort = os.environ.get(ENV_REASONING_EFFORT)
        if effort and effort.strip().lower() in DEEPSEEK_REASONING_EFFORTS:
            cfg.reasoning_effort = effort.strip().lower()
        return cfg


_SECRET_KEYS = {"api_key", "apikey", "authorization", "token", "secret", "password"}


def _host_of(url: str | None) -> str | None:
    if not url:
        return None
    try:
        from urllib.parse import urlparse

        return urlparse(url).hostname
    except Exception:  # pragma: no cover
        return None


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in _TRUTHY


def host_is_loopback(url: str | None) -> bool:
    """True only when ``url``'s host is a loopback/local address.

    Host-only and network-free. Anything not provably loopback is treated as a
    remote destination (fail closed): an unrecognized host never counts as
    local, so it cannot silently bypass collection-specific cloud consent.
    """
    if not url:
        return False
    try:
        after = url.split("://", 1)[1] if "://" in url else url
        hostport = after.split("/", 1)[0]
        if hostport.startswith("["):  # bracketed IPv6, e.g. [::1]:8000
            host = hostport[1:hostport.index("]")]
        else:
            host = hostport.split(":", 1)[0]
        host = host.lower()
    except (IndexError, ValueError):  # pragma: no cover - defensive
        return False
    return host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.endswith(".localhost")


def destination_is_local(provider: str, base_url: str | None) -> bool:
    """True only when the effective provider endpoint stays on this machine.

    A provider *kind* is not proof of locality: ``ollama`` may be pointed at an
    arbitrary ``base_url``. Only an offline provider (no network I/O) or a
    loopback endpoint is genuinely local, so a non-loopback destination can
    never claim to be local and bypass collection-specific cloud authorization.
    """
    if provider in (PROVIDER_NULL, PROVIDER_SCRIPTED):
        return True
    if provider == PROVIDER_LLAMA_CPP_LOCAL:
        # The bundled adapter talks only to its own loopback llama-server; it has
        # no configurable remote endpoint and no network egress.
        return True
    if provider == PROVIDER_OLLAMA and not base_url:
        # Ollama with no explicit URL uses its documented loopback default.
        return True
    return host_is_loopback(base_url)


def load_vision_config(
    path: str | None = None, overrides: dict | None = None
) -> VisionConfig:
    """Build a config from a JSON file, then environment variables.

    Order: defaults < file < env < explicit overrides. Secrets are never read
    from the file (only an env-var *name* may be configured there).
    """
    cfg = VisionConfig()
    if path:
        raw = json.loads(open(path, "r", encoding="utf-8").read())
        cfg = VisionConfig.from_dict(raw)
    cfg = VisionConfig.from_env(cfg)
    if overrides:
        clean = {k: v for k, v in overrides.items() if v is not None}
        merged = cfg.provenance()  # not enough; rebuild from current values
        current = {
            "provider": cfg.provider,
            "model": cfg.model,
            "base_url": cfg.base_url,
            "api_key_env": cfg.api_key_env,
            "timeout_s": cfg.timeout_s,
            "max_output_tokens": cfg.max_output_tokens,
            "max_images_per_request": cfg.max_images_per_request,
            "dpi": cfg.dpi,
            "max_pixels": cfg.max_pixels,
            "context_pt": cfg.context_pt,
            "authorized": cfg.authorized,
            "collection_authorized": cfg.collection_authorized,
            "reasoning_effort": cfg.reasoning_effort,
            "thinking": cfg.thinking,
            "image_detail": cfg.image_detail,
            "json_mode": cfg.json_mode,
            "adaptive_tiling": cfg.adaptive_tiling,
            "max_retries": cfg.max_retries,
            "is_local": cfg.is_local,
            "params": cfg.params,
        }
        current.update(clean)
        cfg = VisionConfig.from_dict(current)
        del merged
    return cfg


# ---------------------------------------------------------------------------
# Provider base + implementations
# ---------------------------------------------------------------------------


class VisualModelProvider:
    kind: str = PROVIDER_NULL
    name: str = "null"
    model: str | None = None
    model_version: str | None = None
    is_live: bool = False
    is_local: bool = False
    requires_authorization: bool = False
    max_retries: int = 0
    retry_empty_responses: bool = False

    def __init__(self, *, authorized: bool = False):
        self.authorized = bool(authorized)
        self._request_ref: VisionRequest | None = None
        self._last_request_at = None

    def capabilities(self) -> ProviderCapabilities:  # pragma: no cover - abstract
        raise NotImplementedError

    def provenance(self) -> dict:
        return {
            "provider": self.kind,
            "name": self.name,
            "model": self.model,
            "model_version": self.model_version,
            "is_live": self.is_live,
            "is_local": self.is_local,
            "requires_authorization": self.requires_authorization,
            "max_retries": self.max_retries,
            "authorization": AUTH_AUTHORIZED
            if (self.authorized or not self.requires_authorization)
            else AUTH_NOT_AUTHORIZED,
        }

    def pricing_snapshot(self, when=None) -> dict | None:
        """Optional pricing provenance for storage. Never contains secrets."""
        return None

    def analyze(self, request: VisionRequest) -> VisionResponse:  # pragma: no cover
        raise NotImplementedError


class NullVisionProvider(VisualModelProvider):
    """Default provider: refuses every request. Guarantees no silent calls."""

    kind = PROVIDER_NULL
    name = "null"
    is_live = False

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(vision=False)

    def analyze(self, request: VisionRequest) -> VisionResponse:
        return VisionResponse.refused(
            self.kind, "No visual model provider is configured (null provider)."
        )


class ScriptedVisionProvider(VisualModelProvider):
    """Deterministic responses for offline tests and dry runs.

    Not a real model. ``is_live`` is False so the pipeline never reports live
    validation from it. Responses are looked up by request fingerprint first,
    then by ``(task_kind, page_uid)``.
    """

    kind = PROVIDER_SCRIPTED
    name = "scripted_fixture"
    is_live = False

    def __init__(
        self,
        responses: dict | None = None,
        *,
        model: str = "scripted-fixture-v1",
        responder: Callable[[VisionRequest], str] | None = None,
        authorized: bool = True,
    ):
        super().__init__(authorized=authorized)
        self.responses = responses or {}
        self.model = model
        self.model_version = "fixture"
        self._responder = responder

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            vision=True,
            supports_multiple_images=True,
            supports_json_schema=True,
            max_context_tokens=128000,
            max_output_tokens=4096,
            max_images_per_request=8,
            max_image_pixels=12_000_000,
        )

    def _lookup(self, request: VisionRequest) -> str | None:
        if self._responder is not None:
            return self._responder(request)
        resp = self.responses.get(request.request_fingerprint)
        if resp is not None:
            return resp if isinstance(resp, str) else json.dumps(resp)
        for img in request.images:
            key = f"{request.task_kind}:{img.page_uid}"
            if key in self.responses:
                r = self.responses[key]
                return r if isinstance(r, str) else json.dumps(r)
        if request.task_kind in self.responses:
            r = self.responses[request.task_kind]
            return r if isinstance(r, str) else json.dumps(r)
        return None

    def analyze(self, request: VisionRequest) -> VisionResponse:
        text = self._lookup(request)
        if text is None:
            return VisionResponse(
                ok=False,
                transport_status=VRESP_ERROR,
                provider=self.kind,
                model=self.model,
                error="no scripted response for request",
            )
        return VisionResponse(
            ok=True,
            transport_status=VRESP_OK,
            text=text,
            provider=self.kind,
            model=self.model,
            latency_ms=0,
            usage=VisionUsage(images=len(request.images)),
        )


class OpenAICompatibleVisionProvider(VisualModelProvider):
    """Generic OpenAI-compatible vision chat endpoint.

    Network is never contacted unless ``authorized`` is True. The API key is
    read at call time from the configured environment variable and is used only
    in the request header.
    """

    kind = PROVIDER_OPENAI_COMPATIBLE
    name = "openai_compatible"
    is_live = True
    requires_authorization = True

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        api_key: str | None,
        timeout_s: float = 120.0,
        max_output_tokens: int | None = 4096,
        authorized: bool = False,
        params: dict | None = None,
        model_version: str | None = None,
        capabilities: ProviderCapabilities | None = None,
        max_retries: int = 0,
        image_detail: str | None = None,
    ):
        super().__init__(authorized=authorized)
        if not base_url:
            raise VisionConfigError("openai_compatible provider requires base_url")
        if not model:
            raise VisionConfigError("openai_compatible provider requires model")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.model_version = model_version
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.max_output_tokens = max_output_tokens
        self.params = params or {}
        self._capabilities = capabilities
        self.max_retries = int(max_retries or 0)
        self.image_detail = image_detail
        self._last_request_at = None

    def capabilities(self) -> ProviderCapabilities:
        if self._capabilities is not None:
            return self._capabilities
        return ProviderCapabilities(
            vision=True,
            supports_multiple_images=True,
            supports_json_schema=True,
            max_context_tokens=None,
            max_output_tokens=self.max_output_tokens,
            max_images_per_request=None,
            max_image_pixels=None,
        )

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"

    # -- overridable request/response hooks ---------------------------------
    def _image_content(self, img: ImageInput) -> dict:
        b64 = base64.b64encode(img.data).decode("ascii")
        image_url: dict = {"url": f"data:{img.media_type};base64,{b64}"}
        detail = img.detail or self.image_detail
        if detail:
            image_url["detail"] = detail
        return {"type": "image_url", "image_url": image_url}

    def _build_body(self, request: VisionRequest) -> dict:
        content: list[dict] = [{"type": "text", "text": request.user_prompt}]
        for img in request.images:
            content.append(self._image_content(img))
        body: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": content},
            ],
            "temperature": 0,
        }
        if request.max_output_tokens or self.max_output_tokens:
            body["max_tokens"] = request.max_output_tokens or self.max_output_tokens
        body.update(self.params)
        return body

    def _parse_usage(
        self, parsed: dict, request: VisionRequest, request_at=None
    ) -> VisionUsage:
        return _usage_from_openai(parsed, self.capabilities(), self.model)

    def _parse_response(
        self, parsed: dict, request: VisionRequest, request_at=None
    ) -> VisionResponse:
        text = parsed["choices"][0]["message"]["content"]
        if text is None:
            text = ""
        try:
            finish = parsed["choices"][0].get("finish_reason")
        except Exception:  # pragma: no cover
            finish = None
        usage = self._parse_usage(parsed, request, request_at)
        raw = dict(parsed.get("model") and {"response_model": parsed.get("model")} or {})
        if finish is not None:
            raw["finish_reason"] = finish
        if raw:
            merged = dict(usage.raw or {})
            merged.update(raw)
            usage.raw = merged
        truncated = finish == "length"
        return VisionResponse(
            ok=True,
            transport_status=VRESP_INCOMPLETE if truncated else VRESP_OK,
            text=text if isinstance(text, str) else json.dumps(text),
            provider=self.kind, model=self.model, latency_ms=0,
            usage=usage, finish_reason=finish,
        )

    # -- transport ----------------------------------------------------------
    def _send_once(
        self, body: dict, timeout_s: float, request: VisionRequest | None = None,
        request_at=None,
    ) -> VisionResponse:
        # ``request``/``request_at`` are passed explicitly (not read from shared
        # instance state) so a single provider instance can be used from several
        # concurrent worker threads: one thread's request can never be parsed
        # against another thread's, and the pricing timestamp is per-call. The
        # ``self._request_ref`` fallback keeps direct single-threaded calls working.
        if request is None:
            request = self._request_ref
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self._endpoint(),
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                http_status = resp.getcode()
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            latency = int((time.perf_counter() - t0) * 1000)
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:  # pragma: no cover
                pass
            # A provider error body can echo request headers/credentials back;
            # scrub any known secret before it reaches a diagnostic or the DB.
            # Include this provider's own configured key value so a custom
            # api_key_env / opaque key format is covered too.
            secrets = secret_values()
            if self.api_key:
                secrets = secrets + [self.api_key]
            detail = redact_text(detail, secrets=secrets) or ""
            status = VRESP_RATE_LIMITED if exc.code == 429 else VRESP_ERROR
            resp_obj = VisionResponse.transport_error(
                self.kind, self.model, status,
                f"HTTP {exc.code}: {detail}", latency, http_status=exc.code,
            )
            retry_after = None
            try:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
            except Exception:  # pragma: no cover
                retry_after = None
            resp_obj.retry_after_s = _parse_retry_after(retry_after)
            return resp_obj
        except TimeoutError:
            latency = int((time.perf_counter() - t0) * 1000)
            return VisionResponse.transport_error(
                self.kind, self.model, VRESP_TIMEOUT, "request timed out", latency
            )
        except urllib.error.URLError as exc:
            latency = int((time.perf_counter() - t0) * 1000)
            reason = getattr(exc, "reason", exc)
            status = VRESP_TIMEOUT if "timed out" in str(reason).lower() else VRESP_ERROR
            return VisionResponse.transport_error(
                self.kind, self.model, status, f"connection error: {reason}", latency
            )
        latency = int((time.perf_counter() - t0) * 1000)
        try:
            parsed = json.loads(raw)
            response = self._parse_response(parsed, request, request_at)
        except Exception as exc:
            return VisionResponse.transport_error(
                self.kind, self.model, VRESP_ERROR,
                f"unparseable provider response: {exc.__class__.__name__}: {exc}",
                latency, http_status=http_status,
            )
        response.latency_ms = latency
        response.http_status = http_status
        return response

    @staticmethod
    def _retryable(response: VisionResponse) -> bool:
        if response.ok:
            return False
        if response.http_status in DEEPSEEK_RETRYABLE_HTTP:
            return True
        # A socket-level timeout or connection error is retryable; an
        # unparseable 2xx body or an auth/parameter error is not.
        return response.transport_status == VRESP_TIMEOUT or (
            response.transport_status == VRESP_ERROR and response.http_status is None
        )

    @staticmethod
    def _backoff_seconds(attempt: int, response: VisionResponse) -> float:
        if getattr(response, "retry_after_s", None):
            return min(60.0, max(0.0, float(response.retry_after_s)))
        return min(30.0, float(2 ** (attempt - 1)))

    def analyze(self, request: VisionRequest) -> VisionResponse:
        if not self.authorized:
            return VisionResponse.refused(
                self.kind,
                "External provider call not authorized (explicit opt-in required).",
            )
        if not self.api_key:
            return VisionResponse.refused(
                self.kind, "No API key available for the configured provider."
            )
        self._request_ref = request
        body = self._build_body(request)
        attempts = 0
        response = VisionResponse.refused(self.kind, "no attempt made")
        while True:
            attempts += 1
            request_at = _utcnow()
            self._last_request_at = request_at
            response = self._send_once(body, request.timeout_s, request, request_at)
            response.attempts = attempts
            # JSON Output can occasionally return empty content; retry it within
            # the same bounded retry budget rather than failing the task.
            empty_ok = bool(self.retry_empty_responses) and response.ok and not (
                response.text or ""
            ).strip()
            if (response.ok and not empty_ok) or attempts > self.max_retries:
                break
            if not response.ok and not self._retryable(response):
                break
            delay = self._backoff_seconds(attempts, response)
            if delay > 0:
                time.sleep(delay)
        if response.usage is not None and response.usage.images is None:
            response.usage.images = len(request.images)
        return response


class DeepSeekVisionProvider(OpenAICompatibleVisionProvider):
    """Direct official DeepSeek ``deepseek-flash`` (V4.1 Flash) vision provider.

    Reuses the OpenAI-compatible transport, retry and validation plumbing while
    adding the parameters DeepSeek actually documents: mixed text/image content
    with a per-image ``detail`` level, JSON Output (``response_format``),
    thinking mode (``thinking`` / ``reasoning_effort``) and its own usage
    accounting (cache-hit/miss split, reasoning tokens, peak/off-peak pricing).

    The API key is read by the caller from ``DEEPSEEK_API_KEY`` and passed in;
    it is only ever placed in the ``Authorization`` header.
    """

    kind = PROVIDER_DEEPSEEK
    name = "deepseek"
    is_live = True
    is_local = False
    requires_authorization = True
    retry_empty_responses = True  # DeepSeek JSON Output may return empty content

    def __init__(
        self,
        *,
        base_url: str = DEEPSEEK_BASE_URL,
        model: str = DEEPSEEK_MODEL_ID,
        api_key: str | None = None,
        timeout_s: float = 120.0,
        max_output_tokens: int | None = 8192,
        authorized: bool = False,
        reasoning_effort: str | None = None,
        thinking: bool | None = None,
        image_detail: str | None = "high",
        json_mode: bool = True,
        max_retries: int = 2,
        params: dict | None = None,
    ):
        pricing = pricing_for(model)
        price_caps: dict = dict(pricing.conservative_prices_per_1k()) if pricing else {}
        if pricing:
            price_caps.update({
                "pricing_offpeak_multiplier": pricing.offpeak_multiplier,
                "pricing_effective_date": pricing.effective_date,
                "pricing_source_url": pricing.source_url,
            })
        caps = ProviderCapabilities(
            vision=True,
            supports_multiple_images=True,
            supports_json_schema=True,
            max_context_tokens=DEEPSEEK_CONTEXT_TOKENS,
            max_output_tokens=DEEPSEEK_MAX_OUTPUT_TOKENS,
            max_images_per_request=DEEPSEEK_MAX_IMAGES_PER_REQUEST,
            max_image_pixels=DEEPSEEK_MAX_IMAGE_SIDE_PX * DEEPSEEK_MAX_IMAGE_SIDE_PX,
            max_image_tokens=DEEPSEEK_MAX_IMAGE_TOKENS,
            **price_caps,
        )
        super().__init__(
            base_url=base_url, model=model, api_key=api_key, timeout_s=timeout_s,
            max_output_tokens=max_output_tokens or 8192, authorized=authorized,
            params=params, model_version=_deepseek_model_version(model),
            capabilities=caps, max_retries=max_retries, image_detail=image_detail,
        )
        self.pricing: DeepSeekPricing | None = pricing
        self.reasoning_effort = reasoning_effort
        self.thinking = thinking
        self.json_mode = bool(json_mode)

    def _build_body(self, request: VisionRequest) -> dict:
        content: list[dict] = [{"type": "text", "text": request.user_prompt}]
        for img in request.images:
            content.append(self._image_content(img))
        body: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": content},
            ],
            "stream": False,
        }
        max_out = request.max_output_tokens or self.max_output_tokens
        if max_out:
            body["max_tokens"] = max_out
        if self.json_mode:
            body["response_format"] = dict(DEEPSEEK_RESPONSE_FORMAT_JSON)
        # Thinking-mode controls: never contradict ourselves. An explicit
        # thinking=false disables it; otherwise a non-"none" effort enables it.
        if self.thinking is False:
            body["thinking"] = {"type": "disabled"}
        elif self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
            body["thinking"] = {
                "type": "enabled" if self.reasoning_effort != "none" else "disabled"
            }
        elif self.thinking is True:
            body["thinking"] = {"type": "enabled"}
        # Only forward explicitly safe extras (never temperature, which DeepSeek
        # ignores in thinking mode, and never our internal config keys).
        for key in ("user_id", "top_p", "stop"):
            if key in self.params and self.params[key] is not None:
                body[key] = self.params[key]
        return body

    def _parse_usage(
        self, parsed: dict, request: VisionRequest, request_at=None
    ) -> VisionUsage:
        return _usage_from_deepseek(
            parsed, self.capabilities(), self.model, self.pricing,
            request_at if request_at is not None else self._last_request_at,
            len(request.images) if request is not None else None,
        )

    def pricing_snapshot(self, when=None) -> dict | None:
        if self.pricing is None:
            return None
        when = when or self._last_request_at
        return self.pricing.snapshot(when)

    def provenance(self) -> dict:
        prov = super().provenance()
        prov.update({
            "reasoning_effort": self.reasoning_effort,
            "thinking": self.thinking,
            "image_detail": self.image_detail,
            "json_mode": self.json_mode,
            "pricing": self.pricing_snapshot(),
        })
        return prov


class OllamaVisionProvider(VisualModelProvider):
    """Local-only Ollama vision backend. No data leaves the machine."""

    kind = PROVIDER_OLLAMA
    name = "ollama"
    is_live = True
    is_local = True
    requires_authorization = True

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "",
        *,
        timeout_s: float = 180.0,
        authorized: bool = False,
        model_version: str | None = None,
    ):
        super().__init__(authorized=authorized)
        if not model:
            raise VisionConfigError("ollama provider requires model")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.model_version = model_version
        self.timeout_s = timeout_s

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            vision=True,
            supports_multiple_images=True,
            supports_json_schema=False,
            max_context_tokens=None,
            max_output_tokens=None,
            max_images_per_request=None,
            max_image_pixels=None,
        )

    def analyze(self, request: VisionRequest) -> VisionResponse:
        if not self.authorized:
            return VisionResponse.refused(
                self.kind, "Local provider call not authorized (explicit opt-in required)."
            )
        images = [base64.b64encode(i.data).decode("ascii") for i in request.images]
        body = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt, "images": images},
            ],
            "options": {"temperature": 0},
        }
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/chat",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=request.timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            latency = int((time.perf_counter() - t0) * 1000)
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:  # pragma: no cover
                pass
            return VisionResponse.transport_error(
                self.kind, self.model, VRESP_ERROR,
                f"HTTP {exc.code}: {detail}", latency, http_status=exc.code,
            )
        except (TimeoutError, urllib.error.URLError) as exc:
            latency = int((time.perf_counter() - t0) * 1000)
            status = VRESP_TIMEOUT if "timed out" in str(exc).lower() else VRESP_ERROR
            return VisionResponse.transport_error(
                self.kind, self.model, status, f"connection error: {exc}", latency
            )
        latency = int((time.perf_counter() - t0) * 1000)
        try:
            parsed = json.loads(raw)
            text = parsed.get("message", {}).get("content", "")
            usage = VisionUsage(
                input_tokens=parsed.get("prompt_eval_count"),
                output_tokens=parsed.get("eval_count"),
                images=len(images),
                raw={k: parsed.get(k) for k in (
                    "prompt_eval_count", "eval_count", "total_duration",
                    "load_duration", "prompt_eval_duration", "eval_duration",
                ) if k in parsed},
            )
        except Exception as exc:
            return VisionResponse.transport_error(
                self.kind, self.model, VRESP_ERROR,
                f"unparseable provider response: {exc.__class__.__name__}: {exc}", latency,
            )
        return VisionResponse(
            ok=True, transport_status=VRESP_OK, text=text,
            provider=self.kind, model=self.model, latency_ms=latency, usage=usage,
        )


def _usage_from_openai(parsed: dict, caps: ProviderCapabilities, model: str) -> VisionUsage:
    u = parsed.get("usage") or {}
    input_tokens = u.get("prompt_tokens")
    output_tokens = u.get("completion_tokens")
    total = u.get("total_tokens")
    reasoning = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
    cost = None
    currency = caps.currency
    if input_tokens is not None and output_tokens is not None and caps.pricing_input_per_1k is not None:
        cost = round(
            input_tokens / 1000.0 * (caps.pricing_input_per_1k or 0.0)
            + output_tokens / 1000.0 * (caps.pricing_output_per_1k or 0.0),
            6,
        )
    return VisionUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        images=None,
        cost_estimate=cost,
        currency=currency,
        raw=u or None,
        reasoning_tokens=int(reasoning) if reasoning is not None else None,
    )


def _deepseek_model_version(model: str | None) -> str | None:
    if model in (DEEPSEEK_MODEL_ID, DEEPSEEK_MODEL_VERSION, "deepseek-v4-flash",
                 "deepseek-v4-flash-vision-exp"):
        return DEEPSEEK_MODEL_VERSION
    return None


def _usage_from_deepseek(
    parsed: dict,
    caps: ProviderCapabilities,
    model: str,
    pricing: DeepSeekPricing | None,
    request_at,
    image_count: int,
) -> VisionUsage:
    u = parsed.get("usage") or {}
    input_tokens = u.get("prompt_tokens")
    output_tokens = u.get("completion_tokens")
    total = u.get("total_tokens")
    hit = u.get("prompt_cache_hit_tokens")
    miss = u.get("prompt_cache_miss_tokens")
    if hit is None:
        hit = (u.get("prompt_tokens_details") or {}).get("cached_tokens")
    if miss is None and input_tokens is not None and hit is not None:
        miss = max(0, int(input_tokens) - int(hit))
    reasoning = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")

    cost: float | None = None
    breakdown: dict | None = None
    if pricing is not None:
        cost, breakdown = pricing.cost(
            input_cache_hit=int(hit or 0),
            input_cache_miss=int(miss or 0),
            output=int(output_tokens or 0),
            when=request_at,
        )
    elif input_tokens is not None and output_tokens is not None and caps.pricing_input_per_1k is not None:
        cost = round(
            input_tokens / 1000.0 * (caps.pricing_input_per_1k or 0.0)
            + output_tokens / 1000.0 * (caps.pricing_output_per_1k or 0.0),
            6,
        )

    raw: dict = {}
    for key in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens",
                "prompt_tokens_details", "completion_tokens_details"):
        if key in u:
            raw[key] = u[key]
    raw["reasoning_tokens"] = reasoning
    raw["reasoning_included_in_output"] = reasoning is not None
    if breakdown is not None:
        raw["cost_breakdown"] = breakdown
    return VisionUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        images=image_count,
        cost_estimate=cost,
        currency="USD",
        raw=raw or None,
        reasoning_tokens=int(reasoning) if reasoning is not None else None,
    )


def _utcnow():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def _parse_retry_after(value) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(str(value).strip())
        return seconds if seconds >= 0 else None
    except (TypeError, ValueError):
        return None


def effective_model_settings(provider: "VisualModelProvider") -> dict:
    """The model settings a provider resolves for a request with no per-request override.

    Phase 5J.1. This reads the values from the provider's own ``_build_body`` on
    a probe request whose ``max_output_tokens`` is ``None`` — i.e. the request
    resolution used by :meth:`BenchmarkCase.to_request` — rather than from
    constants. It is therefore the *default-resolution* view, not a read of an
    arbitrary caller-supplied request: a caller that passes an explicit
    per-request ``max_output_tokens`` to ``to_request`` will send that value,
    which this probe does not see. Its purpose is to make a configuration drift
    visible: if a benchmark default silently overrode the provider's configured
    output budget, ``max_tokens`` would differ from
    ``provider_max_output_tokens`` and this dict would show both.

    Providers without a ``_build_body`` (null/scripted/ollama) report their
    configured attributes instead, which may not equal what ``analyze`` finally
    sends. Returns a safe-for-storage dict; it never contains credentials.
    """
    settings: dict = {
        "provider": getattr(provider, "kind", None),
        "model": getattr(provider, "model", None),
        "model_version": getattr(provider, "model_version", None),
        "max_retries": getattr(provider, "max_retries", None),
        "provider_max_output_tokens": getattr(provider, "max_output_tokens", None),
        # Optimistic default: the provider's own configured budget. Overwritten
        # below by the value the request body actually carries.
        "max_tokens": getattr(provider, "max_output_tokens", None),
        "thinking": getattr(provider, "thinking", None),
        "reasoning_effort": getattr(provider, "reasoning_effort", None),
        "image_detail": getattr(provider, "image_detail", None),
        "json_mode": getattr(provider, "json_mode", None),
    }
    build_body = getattr(provider, "_build_body", None)
    if not callable(build_body):
        return settings
    probe = VisionRequest(
        task_kind="settings_probe",
        request_fingerprint="effective-model-settings-probe",
        prompt_version="probe",
        response_schema_version="probe",
        system_prompt="probe",
        user_prompt="probe",
        images=[],
        max_output_tokens=None,
    )
    try:
        body = build_body(probe)
    except Exception:  # pragma: no cover - defensive; a provider may need images
        return settings
    if not isinstance(body, dict):
        return settings
    if body.get("model") is not None:
        settings["model"] = body["model"]
    if body.get("max_tokens") is not None:
        settings["max_tokens"] = body["max_tokens"]
    settings["json_mode"] = "response_format" in body
    if isinstance(body.get("thinking"), dict):
        settings["thinking"] = body["thinking"].get("type")
    if body.get("reasoning_effort") is not None:
        settings["reasoning_effort_sent"] = body["reasoning_effort"]
    detail = None
    content = (body.get("messages") or [{}])[-1].get("content", [])
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "image_url":
                detail = part.get("image_url", {}).get("detail")
                break
    if detail is not None:
        settings["image_detail"] = detail
    return settings


def build_provider(config: VisionConfig) -> VisualModelProvider:
    """Construct a provider from a config without performing any network call."""
    if config.provider == PROVIDER_NULL:
        return NullVisionProvider()
    if config.provider == PROVIDER_SCRIPTED:
        return ScriptedVisionProvider(
            responses=config.params.get("responses") or {},
            authorized=True,
        )
    if config.provider == PROVIDER_OPENAI_COMPATIBLE:
        if not config.base_url or not config.model:
            raise VisionConfigError(
                "openai_compatible provider requires base_url and model"
            )
        caps = None
        if config.params.get("pricing_input_per_1k") is not None:
            caps = ProviderCapabilities(
                vision=True,
                supports_multiple_images=True,
                supports_json_schema=True,
                max_context_tokens=config.params.get("max_context_tokens"),
                max_output_tokens=config.max_output_tokens,
                max_images_per_request=config.max_images_per_request,
                max_image_pixels=config.max_pixels,
                pricing_input_per_1k=config.params.get("pricing_input_per_1k"),
                pricing_output_per_1k=config.params.get("pricing_output_per_1k"),
                currency=config.params.get("currency", "USD"),
            )
        return OpenAICompatibleVisionProvider(
            base_url=config.base_url,
            model=config.model,
            api_key=config.api_key(),
            timeout_s=config.timeout_s,
            max_output_tokens=config.max_output_tokens,
            authorized=config.authorized,
            params={k: v for k, v in config.params.items()
                    if k not in _SECRET_KEYS and k not in {
                        "pricing_input_per_1k", "pricing_output_per_1k", "currency",
                        "max_context_tokens", "responses",
                    }},
            model_version=config.params.get("model_version"),
            capabilities=caps,
            max_retries=config.max_retries,
            image_detail=config.image_detail,
        )
    if config.provider == PROVIDER_DEEPSEEK:
        return DeepSeekVisionProvider(
            base_url=config.base_url or DEEPSEEK_BASE_URL,
            model=config.model or DEEPSEEK_MODEL_ID,
            api_key=config.api_key(),
            timeout_s=config.timeout_s,
            max_output_tokens=config.max_output_tokens,
            authorized=config.authorized,
            reasoning_effort=config.reasoning_effort,
            thinking=config.thinking,
            image_detail=config.image_detail,
            json_mode=config.json_mode,
            # An explicit 0 must be honoured (Phase 5J correction); only an
            # unset (None) config falls back to the provider default of 2.
            max_retries=config.max_retries if config.max_retries is not None else 2,
            params={k: v for k, v in config.params.items()
                    if k not in _SECRET_KEYS and k not in {
                        "responses", "model_version",
                    }},
        )
    if config.provider == PROVIDER_OLLAMA:
        if not config.model:
            raise VisionConfigError("ollama provider requires model")
        return OllamaVisionProvider(
            base_url=config.base_url or "http://127.0.0.1:11434",
            model=config.model,
            timeout_s=config.timeout_s,
            authorized=config.authorized,
            model_version=config.params.get("model_version"),
        )
    if config.provider == PROVIDER_LLAMA_CPP_LOCAL:
        from .local_vlm import (
            LocalLlamaCppProvider,
            LocalLlamaServer,
            load_local_vlm_assets,
        )

        manifest = config.params.get("manifest")
        if not manifest:
            raise VisionConfigError(
                "llama_cpp_local provider requires a model manifest (params.manifest)"
            )
        assets = load_local_vlm_assets(manifest, verify_hashes=True)
        server = LocalLlamaServer(
            assets,
            ctx_size=int(config.params.get("ctx_size", 8192) or 8192),
            threads=int(config.params.get("threads", 8) or 8),
            gpu_layers=int(config.params.get("gpu_layers", 0) or 0),
            image_max_tokens=int(config.params.get("image_max_tokens", 1024) or 1024),
            load_timeout_s=float(config.timeout_s or 180.0),
        )
        return LocalLlamaCppProvider(
            server,
            model=config.model or assets.model_id or None,
            max_output_tokens=config.max_output_tokens or 512,
            request_timeout_s=float(config.timeout_s or 180.0),
        )
    raise VisionConfigError(f"unknown provider: {config.provider}")


__all__ = [
    "ENV_PROVIDER",
    "ENV_MODEL",
    "ENV_BASE_URL",
    "ENV_API_KEY",
    "ENV_AUTHORIZED",
    "ENV_COLLECTION_AUTHORIZED",
    "ENV_REASONING_EFFORT",
    "VisionConfigError",
    "ProviderNotAuthorizedError",
    "PROVIDER_LLAMA_CPP_LOCAL",
    "ImageInput",
    "VisionRequest",
    "VisionUsage",
    "VisionResponse",
    "ProviderCapabilities",
    "VisionConfig",
    "resolve_max_output_tokens",
    "VisualModelProvider",
    "NullVisionProvider",
    "ScriptedVisionProvider",
    "OpenAICompatibleVisionProvider",
    "DeepSeekVisionProvider",
    "OllamaVisionProvider",
    "effective_model_settings",    "build_provider",
    "load_vision_config",
]
