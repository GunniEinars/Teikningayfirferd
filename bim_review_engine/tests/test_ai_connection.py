"""Phase 5B.1 — bounded AI connection test: classification and safety.

These tests never touch the network. They exercise the production
:func:`bim_engine.ai_connection.run_connection_test` with deterministic stub
providers and assert that failures are classified distinctly, that a
non-live provider can never be reported as a successful live connection, and
that a credential value can never survive into the returned detail.
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import ai_connection as ac
from bim_engine import vision


class _StubProvider(vision.VisualModelProvider):
    """A live-looking provider that returns a fixed response (no network)."""

    kind = "stub"
    name = "stub"
    is_live = True
    requires_authorization = True

    def __init__(self, response):
        super().__init__(authorized=True)
        self._response = response
        self.calls = 0

    def capabilities(self):
        return vision.ProviderCapabilities(vision=True)

    def analyze(self, request):
        self.calls += 1
        return self._response


def _ok_text(payload: dict) -> vision.VisionResponse:
    return vision.VisionResponse(
        ok=True,
        transport_status="ok",
        text=json.dumps(payload),
        provider="stub",
        model="stub-model",
        latency_ms=12,
        usage=vision.VisionUsage(input_tokens=10, output_tokens=5, raw={"response_model": "deepseek-flash"}),
    )


def test_synthetic_marker_is_a_valid_non_degenerate_png():
    png = ac.synthetic_marker_png()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    # Parse the IHDR to prove the dimensions are non-trivial (some providers
    # reject a 1x1 image as degenerate).
    width, height = struct.unpack(">II", png[16:24])
    assert width >= 32 and height >= 32
    assert len(png) > 100


def test_valid_synthetic_answer_is_reported_ok():
    stub = _StubProvider(_ok_text({"color": "red", "shape": "square"}))
    result = ac.run_connection_test(stub, model_requested="deepseek-flash")
    assert result.ok is True
    assert result.status == ac.ST_OK
    assert result.model_reported == "deepseek-flash"
    assert any(c.key == "image_read" and c.ok for c in result.checks)
    assert stub.calls == 1


def test_wrong_color_is_not_reported_as_success():
    stub = _StubProvider(_ok_text({"color": "blue", "shape": "square"}))
    result = ac.run_connection_test(stub, model_requested="deepseek-flash")
    assert result.ok is False
    assert result.status == ac.ST_MALFORMED_RESPONSE


def test_non_json_answer_is_malformed():
    stub = _StubProvider(
        vision.VisionResponse(ok=True, transport_status="ok", text="I cannot help", provider="stub", model="m")
    )
    result = ac.run_connection_test(stub, model_requested="deepseek-flash")
    assert result.status == ac.ST_MALFORMED_RESPONSE


@pytest.mark.parametrize(
    "http,status,expected",
    [
        (401, "error", ac.ST_INVALID_CREDENTIALS),
        (403, "error", ac.ST_INVALID_CREDENTIALS),
        (404, "error", ac.ST_MODEL_UNAVAILABLE),
        (429, "rate_limited", ac.ST_RATE_LIMITED),
        (None, "timeout", ac.ST_NETWORK_TIMEOUT),
        (None, "error", ac.ST_NETWORK_ERROR),
        (500, "error", ac.ST_PROVIDER_ERROR),
    ],
)
def test_provider_failures_are_classified_distinctly(http, status, expected):
    resp = vision.VisionResponse(
        ok=False, transport_status=status, provider="stub", model="m",
        error="something", http_status=http,
    )
    stub = _StubProvider(resp)
    result = ac.run_connection_test(stub, model_requested="deepseek-flash")
    assert result.status == expected
    assert result.ok is False


def test_image_rejection_is_detected_from_a_400_body():
    resp = vision.VisionResponse(
        ok=False, transport_status="error", provider="stub", model="m",
        error="unsupported image format", http_status=400,
    )
    result = ac.run_connection_test(_StubProvider(resp), model_requested="deepseek-flash")
    assert result.status == ac.ST_IMAGE_REJECTED


def test_non_live_provider_can_never_report_a_live_success():
    # A scripted/offline provider proves nothing about the real service and must
    # never be reported as a verified live connection.
    scripted = vision.ScriptedVisionProvider(
        {"connection_check": json.dumps({"color": "red", "shape": "square"})}
    )
    result = ac.run_connection_test(scripted, model_requested="deepseek-flash")
    assert result.ok is False
    assert result.status == ac.ST_NOT_CONFIGURED


def test_credential_value_never_appears_in_detail(monkeypatch):
    secret = "sk-super-secret-value-1234567890"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)

    class _Exploding(vision.VisualModelProvider):
        kind = "stub"
        name = "stub"
        is_live = True
        requires_authorization = True

        def capabilities(self):
            return vision.ProviderCapabilities(vision=True)

        def analyze(self, request):
            raise RuntimeError(f"request failed with Authorization: Bearer {secret}")

    result = ac.run_connection_test(_Exploding(), model_requested="deepseek-flash")
    assert result.ok is False
    text = json.dumps(result.to_dict(), ensure_ascii=False)
    assert secret not in text
    assert "REDACTED" in text


def test_not_configured_result_shape():
    r = ac.not_configured_result(model_requested="deepseek-flash")
    assert r.status == ac.ST_NOT_CONFIGURED
    assert r.ok is False


# ---------------------------------------------------------------------------
# Bridge integration (no network): the real subprocess contract.
# ---------------------------------------------------------------------------

_BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def test_bridge_ai_connection_reports_not_configured_without_a_key(tmp_path):
    if not _BRIDGE.is_file():
        pytest.skip("bridge script not present")
    env = dict(os.environ)
    env.pop("DEEPSEEK_API_KEY", None)
    env["BIM_VISUAL_API_KEY"] = ""
    proc = subprocess.run(
        [sys.executable, str(_BRIDGE), "ai-connection-test", "--model", "deepseek-flash"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    payload = json.loads((proc.stdout or "").strip().splitlines()[-1])
    assert payload["ok"] is True
    assert payload["data"]["status"] == "not_configured"
    assert payload["data"]["ok"] is False
