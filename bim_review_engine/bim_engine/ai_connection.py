"""Bounded, non-confidential connection test for a visual (vision) provider.

The Stillingar "Prófa tengingu" action must verify more than the presence of a
key: it must prove that (a) authentication works, (b) the configured model is
reachable, (c) image input is accepted, and (d) a small visual task completes and
parses. This module performs exactly one synthetic request against a
non-confidential fixture -- never a project drawing -- and classifies the
outcome so the UI can distinguish an invalid key, a network failure, a provider
error, an unavailable model and a malformed response.

Nothing here reads, formats or returns a credential. The provider receives its
key the same way a normal run does (from the environment), and every failure
detail is redacted before it leaves this function.
"""

from __future__ import annotations

import json
import struct
import time
import zlib
from dataclasses import dataclass, field

from .redaction import redact_text
from .vision import ImageInput, VisionRequest, VisualModelProvider

CONNECTION_TASK_KIND = "connection_check"
CONNECTION_PROMPT_VERSION = "ai-connection-prompt-v1"
CONNECTION_SCHEMA_VERSION = "connection-check-v1"

# Machine status codes returned to the UI.
ST_OK = "ok"
ST_NOT_CONFIGURED = "not_configured"
ST_NOT_AUTHORIZED = "not_authorized"
ST_INVALID_CREDENTIALS = "invalid_credentials"
ST_MODEL_UNAVAILABLE = "model_unavailable"
ST_IMAGE_REJECTED = "image_rejected"
ST_RATE_LIMITED = "rate_limited"
ST_NETWORK_TIMEOUT = "network_timeout"
ST_NETWORK_ERROR = "network_error"
ST_PROVIDER_ERROR = "provider_error"
ST_MALFORMED_RESPONSE = "malformed_response"
ST_UNSUPPORTED = "unsupported_vision"

# Icelandic, user-facing text for each status. These are shown verbatim, so keep
# them free of raw provider/English error text.
_STATUS_IS = {
    ST_OK: "Tenging virk: auðkenning, módel og myndinntak staðfest.",
    ST_NOT_CONFIGURED: "Enginn API-lykill er stilltur. Vistaðu lykil fyrst.",
    ST_NOT_AUTHORIZED: "Tengingu var hafnað: heimild vantar.",
    ST_INVALID_CREDENTIALS: "API-lykillinn er ekki gildur eða hefur ekki aðgang (401/403).",
    ST_MODEL_UNAVAILABLE: "Tilgreint AI-módel fannst ekki hjá þjónustunni.",
    ST_IMAGE_REJECTED: "Módelið hafnaði myndinntaki. Myndgreining er ekki studd fyrir þetta módel.",
    ST_RATE_LIMITED: "Of margar beiðnir (429). Reyndu aftur eftir smá stund.",
    ST_NETWORK_TIMEOUT: "Tenging rann út á tíma. Athugaðu netaðgang.",
    ST_NETWORK_ERROR: "Nettenging mistókst. Athugaðu netaðgang.",
    ST_PROVIDER_ERROR: "Þjónustan skilaði villu.",
    ST_MALFORMED_RESPONSE: "Svar frá þjónustunni var ekki lesanlegt eða ógilt.",
    ST_UNSUPPORTED: "Módelið virðist ekki styðja myndgreiningu.",
}

CONNECTION_SYSTEM_PROMPT = (
    "You are verifying an image-analysis pipeline. You will receive one "
    "synthetic test image. Respond ONLY with compact JSON of the form "
    '{"color": "<one lowercase word>", "shape": "<one lowercase word>"}.'
)

CONNECTION_USER_PROMPT = (
    "This is a synthetic verification image containing a single solid colored "
    "square on a plain background. Identify the color of the square and the "
    'shape. Reply as JSON: {"color": "<word>", "shape": "<word>"}.'
)


@dataclass
class CheckItem:
    key: str
    ok: bool
    detail_is: str

    def to_dict(self) -> dict:
        return {"key": self.key, "ok": self.ok, "detail_is": self.detail_is}


@dataclass
class ConnectionResult:
    ok: bool
    status: str
    status_is: str
    provider: str
    model_requested: str
    model_reported: str | None = None
    latency_ms: int = 0
    http_status: int | None = None
    checks: list[CheckItem] = field(default_factory=list)
    detail: str | None = None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "status": self.status,
            "status_is": self.status_is,
            "provider": self.provider,
            "model_requested": self.model_requested,
            "model_reported": self.model_reported,
            "latency_ms": self.latency_ms,
            "http_status": self.http_status,
            "checks": [c.to_dict() for c in self.checks],
            "detail": self.detail,
        }


def _png_rgb(width: int, height: int, pixel_fn) -> bytes:
    """Encode a raw RGB PNG without any third-party dependency."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0
        for x in range(width):
            r, g, b = pixel_fn(x, y)
            raw += bytes((r, g, b))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", idat)
        + chunk(b"IEND", b"")
    )


def synthetic_marker_png(
    width: int = 96, height: int = 96, color: tuple[int, int, int] = (210, 30, 30)
) -> bytes:
    """A deterministic, non-confidential verification image: a solid colored
    square centered on a light background. Deliberately not a 1x1 pixel, which
    some providers reject as degenerate."""
    margin = width // 4

    def pixel(x: int, y: int) -> tuple[int, int, int]:
        if margin <= x < width - margin and margin <= y < height - margin:
            return color
        return (250, 250, 250)

    return _png_rgb(width, height, pixel)


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        obj = json.loads(text[start : end + 1])
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def _classify_failure(response) -> str:
    status = getattr(response, "transport_status", "") or ""
    http = getattr(response, "http_status", None)
    if status == "refused":
        return ST_NOT_AUTHORIZED
    if http in (401, 403):
        return ST_INVALID_CREDENTIALS
    if http == 404:
        return ST_MODEL_UNAVAILABLE
    if http == 429:
        return ST_RATE_LIMITED
    if http == 400:
        # A 400 whose body mentions the image means the model rejected the
        # image input (i.e. vision is unavailable / unsupported).
        err = (getattr(response, "error", "") or "").lower()
        if "image" in err or "vision" in err or "content" in err:
            return ST_IMAGE_REJECTED
        return ST_PROVIDER_ERROR
    if status == "timeout":
        return ST_NETWORK_TIMEOUT
    if status == "error" and http is None:
        return ST_NETWORK_ERROR
    return ST_PROVIDER_ERROR


def not_configured_result(*, model_requested: str, provider: str = "deepseek") -> ConnectionResult:
    """Result shape used when no credential is configured at all."""
    return ConnectionResult(
        ok=False,
        status=ST_NOT_CONFIGURED,
        status_is=_STATUS_IS[ST_NOT_CONFIGURED],
        provider=provider,
        model_requested=model_requested,
    )


def run_connection_test(
    provider: VisualModelProvider,
    *,
    model_requested: str,
    timeout_s: float = 60.0,
) -> ConnectionResult:
    """Perform one bounded synthetic visual request and classify the outcome.

    Performs exactly one provider call (no retries beyond the provider's own
    configured bound) and never transmits project data.
    """
    if not provider.is_live:
        # A non-live provider cannot prove anything about the real service.
        return ConnectionResult(
            ok=False,
            status=ST_NOT_CONFIGURED,
            status_is=_STATUS_IS[ST_NOT_CONFIGURED],
            provider=getattr(provider, "name", "null"),
            model_requested=model_requested,
            detail="valinn þjónustuaðili er ekki lifandi",
        )

    image = ImageInput(
        media_type="image/png",
        data=synthetic_marker_png(),
        label="connection-check",
        page_uid="synthetic-check-1",
        detail=None,
    )
    request = VisionRequest(
        task_kind=CONNECTION_TASK_KIND,
        request_fingerprint="connection-check-synthetic-v1",
        prompt_version=CONNECTION_PROMPT_VERSION,
        response_schema_version=CONNECTION_SCHEMA_VERSION,
        system_prompt=CONNECTION_SYSTEM_PROMPT,
        user_prompt=CONNECTION_USER_PROMPT,
        images=[image],
        context={"synthetic": True},
        max_output_tokens=256,
        timeout_s=timeout_s,
    )

    t0 = time.perf_counter()
    try:
        response = provider.analyze(request)
    except Exception as exc:  # noqa: BLE001 - provider must never crash the test
        latency = int((time.perf_counter() - t0) * 1000)
        return ConnectionResult(
            ok=False,
            status=ST_PROVIDER_ERROR,
            status_is=_STATUS_IS[ST_PROVIDER_ERROR],
            provider=getattr(provider, "name", "unknown"),
            model_requested=model_requested,
            latency_ms=latency,
            detail=redact_text(f"{type(exc).__name__}: {exc}"),
        )
    latency = response.latency_ms or int((time.perf_counter() - t0) * 1000)

    model_reported = None
    usage = getattr(response, "usage", None)
    if usage is not None and isinstance(getattr(usage, "raw", None), dict):
        model_reported = usage.raw.get("response_model")

    checks: list[CheckItem] = []

    if not response.ok:
        status = _classify_failure(response)
        return ConnectionResult(
            ok=False,
            status=status,
            status_is=_STATUS_IS.get(status, _STATUS_IS[ST_PROVIDER_ERROR]),
            provider=response.provider or getattr(provider, "name", "unknown"),
            model_requested=model_requested,
            model_reported=model_reported,
            latency_ms=latency,
            http_status=response.http_status,
            checks=checks,
            detail=redact_text(response.error),
        )

    checks.append(CheckItem("auth", True, "Auðkenning tókst."))
    checks.append(CheckItem("reachable", True, "Módelið svaraði."))

    parsed = _extract_json(response.text or "")
    if parsed is None:
        checks.append(CheckItem("schema", False, "Svar var ekki gilt JSON."))
        return ConnectionResult(
            ok=False,
            status=ST_MALFORMED_RESPONSE,
            status_is=_STATUS_IS[ST_MALFORMED_RESPONSE],
            provider=response.provider or getattr(provider, "name", "unknown"),
            model_requested=model_requested,
            model_reported=model_reported,
            latency_ms=latency,
            http_status=response.http_status,
            checks=checks,
            detail=redact_text((response.text or "")[:300]),
        )

    color = str(parsed.get("color", "")).strip().lower()
    shape = str(parsed.get("shape", "")).strip().lower()
    checks.append(CheckItem("schema", True, "Svar er gilt JSON."))
    color_ok = color in {"red", "rauður", "rautt"}
    checks.append(
        CheckItem("image_read", color_ok, "Liturinn á myndinni var lesinn." if color_ok else "Rangur litur.")
    )
    shape_ok = shape in {"square", "kassi", "ferningur"}
    checks.append(
        CheckItem("shape", shape_ok, "Lögun var lesin." if shape_ok else "Röng lögun.")
    )

    ok = color_ok and shape_ok
    status = ST_OK if ok else ST_MALFORMED_RESPONSE
    return ConnectionResult(
        ok=ok,
        status=status,
        status_is=_STATUS_IS[status],
        provider=response.provider or getattr(provider, "name", "unknown"),
        model_requested=model_requested,
        model_reported=model_reported,
        latency_ms=latency,
        http_status=response.http_status,
        checks=checks,
        detail=None,
    )


__all__ = [
    "ConnectionResult",
    "CheckItem",
    "run_connection_test",
    "not_configured_result",
    "synthetic_marker_png",
    "ST_OK",
    "ST_INVALID_CREDENTIALS",
    "ST_MODEL_UNAVAILABLE",
    "ST_IMAGE_REJECTED",
    "ST_NETWORK_TIMEOUT",
    "ST_NETWORK_ERROR",
    "ST_PROVIDER_ERROR",
    "ST_MALFORMED_RESPONSE",
    "ST_NOT_CONFIGURED",
]
