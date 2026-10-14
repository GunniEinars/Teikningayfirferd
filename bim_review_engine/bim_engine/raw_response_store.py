"""Phase 5I — raw provider-response retention for deterministic offline replay.

The Phase 5G live trial scored the model but did **not** retain the raw provider
response bytes (documented in the Phase 5H report as limitation L-1), so its
failures could only be *reconstructed*. This module fixes that gap for future
controlled evaluations, without touching any historical artifact.

What is retained (for synthetic fixtures only)
----------------------------------------------
* the raw structured response text (redacted, so it is safe to store);
* the actual model identity (provider, model, model version);
* the prompt/config version (prompt version, response-schema version, and the
  reasoning/thinking/image-detail settings in effect);
* hashes of the system prompt, user prompt and every image (not the bytes);
* the provider finish reason, HTTP status, transport status and error text;
* whether the response was truncated;
* a safe usage subset (input/output/reasoning tokens and cost estimate);
* request/failure metadata (attempts, latency, request fingerprint).

What is **never** retained
--------------------------
* API keys or any ``Authorization`` header (the ``VisionResponse`` never carries
  them, and all stored free text is scrubbed through
  :func:`bim_engine.redaction.redact_text` before it is written).

A record is a plain JSON object so an evaluation can be replayed **offline** with
:func:`replay_validation` — no network call is ever made here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .redaction import redact_text
from .vision import VisionConfig, VisionRequest, VisionResponse

RECORD_TYPE = "bim_review_engine.raw_provider_response"
STORE_VERSION = "1.0.0"


def _sha256_bytes(data: bytes | None) -> str:
    if not data:
        return ""
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str | None) -> str:
    if not text:
        return ""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe_usage(usage) -> dict:
    """A credential-free subset of the provider usage accounting.

    ``usage.raw`` is deliberately **excluded**: it is provider-controlled and
    copied verbatim from the response body, so it cannot be guaranteed
    credential-free. Only the numeric/currency fields the replay needs are kept.
    """
    if usage is None:
        return {}
    return {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.total_tokens,
        "reasoning_tokens": usage.reasoning_tokens,
        "images": usage.images,
        "cost_estimate": usage.cost_estimate,
        "currency": usage.currency,
    }


@dataclass
class RawResponseRecord:
    """One raw provider response plus the metadata needed to replay it offline."""

    # request identity / configuration
    case_id: str | None
    task_kind: str
    request_fingerprint: str
    prompt_version: str
    response_schema_version: str
    provider: str
    model: str
    model_version: str | None = None
    reasoning_effort: str | None = None
    thinking: bool | None = None
    image_detail: str | None = None
    json_mode: bool | None = None
    # response shape / outcome
    ok: bool = False
    transport_status: str = ""
    http_status: int | None = None
    finish_reason: str | None = None
    truncated: bool = False
    error: str | None = None
    attempts: int = 1
    latency_ms: int = 0
    usage: dict = field(default_factory=dict)
    # integrity anchors (never the raw bytes)
    system_prompt_sha256: str = ""
    user_prompt_sha256: str = ""
    images: list[dict] = field(default_factory=list)
    # the replayable payload (redacted)
    raw_response_text: str = ""
    recorded_at: str = ""

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "task_kind": self.task_kind,
            "request_fingerprint": self.request_fingerprint,
            "prompt_version": self.prompt_version,
            "response_schema_version": self.response_schema_version,
            "provider": self.provider,
            "model": self.model,
            "model_version": self.model_version,
            "config": {
                "reasoning_effort": self.reasoning_effort,
                "thinking": self.thinking,
                "image_detail": self.image_detail,
                "json_mode": self.json_mode,
            },
            "outcome": {
                "ok": self.ok,
                "transport_status": self.transport_status,
                "http_status": self.http_status,
                "finish_reason": self.finish_reason,
                "truncated": self.truncated,
                "error": self.error,
                "attempts": self.attempts,
                "latency_ms": self.latency_ms,
            },
            "usage": self.usage,
            "integrity": {
                "system_prompt_sha256": self.system_prompt_sha256,
                "user_prompt_sha256": self.user_prompt_sha256,
                "images": self.images,
            },
            "raw_response_text": self.raw_response_text,
            "recorded_at": self.recorded_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RawResponseRecord":
        cfg = data.get("config") or {}
        out = data.get("outcome") or {}
        integ = data.get("integrity") or {}
        return cls(
            case_id=data.get("case_id"),
            task_kind=data.get("task_kind", ""),
            request_fingerprint=data.get("request_fingerprint", ""),
            prompt_version=data.get("prompt_version", ""),
            response_schema_version=data.get("response_schema_version", ""),
            provider=data.get("provider", ""),
            model=data.get("model", ""),
            model_version=data.get("model_version"),
            reasoning_effort=cfg.get("reasoning_effort"),
            thinking=cfg.get("thinking"),
            image_detail=cfg.get("image_detail"),
            json_mode=cfg.get("json_mode"),
            ok=bool(out.get("ok")),
            transport_status=out.get("transport_status", ""),
            http_status=out.get("http_status"),
            finish_reason=out.get("finish_reason"),
            truncated=bool(out.get("truncated")),
            error=out.get("error"),
            attempts=out.get("attempts", 1),
            latency_ms=out.get("latency_ms", 0),
            usage=data.get("usage") or {},
            system_prompt_sha256=integ.get("system_prompt_sha256", ""),
            user_prompt_sha256=integ.get("user_prompt_sha256", ""),
            images=integ.get("images") or [],
            raw_response_text=data.get("raw_response_text", ""),
            recorded_at=data.get("recorded_at", ""),
        )


def build_record(
    request: VisionRequest,
    response: VisionResponse,
    *,
    vision_config: VisionConfig | None = None,
    case_id: str | None = None,
    recorded_at: str | None = None,
) -> RawResponseRecord:
    """Build a credential-free, replayable record for one provider response.

    The raw response text and error text are scrubbed through
    :func:`bim_engine.redaction.redact_text`; images are stored only as hashes.
    """
    cid = case_id if case_id is not None else (request.context or {}).get("case_id")
    cfg = vision_config
    images = [
        {
            "label": img.label,
            "media_type": img.media_type,
            "sha256": _sha256_bytes(img.data),
            "bytes": len(img.data),
        }
        for img in request.images
    ]
    return RawResponseRecord(
        case_id=cid,
        task_kind=request.task_kind,
        request_fingerprint=request.request_fingerprint,
        prompt_version=request.prompt_version,
        response_schema_version=request.response_schema_version,
        provider=response.provider,
        model=response.model,
        # VisionResponse carries the model id but not a separate version string;
        # the caller may supply one out-of-band when it has it.
        model_version=None,
        reasoning_effort=getattr(cfg, "reasoning_effort", None),
        thinking=getattr(cfg, "thinking", None),
        image_detail=getattr(cfg, "image_detail", None),
        json_mode=getattr(cfg, "json_mode", None),
        ok=bool(response.ok),
        transport_status=response.transport_status,
        http_status=response.http_status,
        finish_reason=redact_text(response.finish_reason),
        truncated=bool(response.truncated),
        error=redact_text(response.error),
        attempts=response.attempts,
        latency_ms=response.latency_ms,
        usage=_safe_usage(response.usage),
        system_prompt_sha256=_sha256_text(request.system_prompt),
        user_prompt_sha256=_sha256_text(request.user_prompt),
        images=images,
        raw_response_text=redact_text(response.text) or "",
        recorded_at=recorded_at or datetime.now(timezone.utc).isoformat(),
    )


class RawResponseStore:
    """An in-memory recorder that can write a JSON evidence document.

    Attaching one to ``benchmark.run_benchmark(..., raw_recorder=store.record)``
    captures every request/response pair for later offline replay.
    """

    def __init__(self, *, vision_config: VisionConfig | None = None,
                 recorded_at: str | None = None):
        self.vision_config = vision_config
        # A fixed override makes the generated evidence document reproducible; when
        # omitted the wall clock is used (a real capture).
        self.recorded_at = recorded_at
        self.records: list[RawResponseRecord] = []

    def record(self, request: VisionRequest, response: VisionResponse) -> RawResponseRecord:
        rec = build_record(
            request, response, vision_config=self.vision_config,
            recorded_at=self.recorded_at,
        )
        self.records.append(rec)
        return rec

    def to_document(self) -> dict:
        return {
            "type": RECORD_TYPE,
            "version": STORE_VERSION,
            "recorded_at": self.recorded_at or datetime.now(timezone.utc).isoformat(),
            "live_calls": None,
            "note": (
                "Raw provider responses retained for deterministic offline replay. "
                "Credentials and Authorization headers are never stored; free text is "
                "redacted. The provider-controlled usage.raw object is not retained."
            ),
            "record_count": len(self.records),
            "records": [r.to_dict() for r in self.records],
        }

    def save(self, path) -> str:
        from pathlib import Path

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(self.to_document(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return str(p)


def load_records(path) -> list[RawResponseRecord]:
    from pathlib import Path

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [RawResponseRecord.from_dict(r) for r in data.get("records", [])]


def load_document(path) -> dict:
    from pathlib import Path

    return json.loads(Path(path).read_text(encoding="utf-8"))


def replay_validation(
    record: RawResponseRecord,
    ctx,
    *,
    grounded_targets=None,
    corroborated_targets=None,
) -> dict[str, Any]:
    """Replay stages 2–4 (schema → evidence → relationship) from a stored record.

    Deterministic and network-free: parses the stored raw response, runs the
    production validators, and reports each claim's validation status, reference
    kind and whether it would qualify as a finding. This is the mechanism that
    makes a future live trial reproducible offline.

    ``grounded_targets`` / ``corroborated_targets`` carry the Phase 5H grounding
    inputs (the run's known/printed reference identifiers and the native-text
    corroborated identifiers). They are supplied by the caller because they are
    run state, not response data; without them a genuine *short* target that is
    grounded only by the reference graph or native text would replay as not
    materialised. Accept either an iterable of identifiers or a callable taking
    the raw target string and returning a bool.
    """
    from .profiles import norm_identifier
    from .visual_discovery import qualify_potential
    from .visual_schema import (
        SchemaError,
        classify_reference_identifier,
        extract_json,
        validate_discovery,
    )

    def _lookup(source, value) -> bool:
        if source is None or not value:
            return False
        if callable(source):
            return bool(source(value))
        return norm_identifier(value) in {norm_identifier(v) for v in source}

    result: dict[str, Any] = {
        "case_id": record.case_id,
        "schema_valid": False,
        "observations": [],
        "potentials": [],
        "materialized_findings": [],
    }
    try:
        obj = extract_json(record.raw_response_text)
    except SchemaError:
        return result
    if not isinstance(obj, dict):
        return result
    result["schema_valid"] = True
    outcome = validate_discovery(obj, ctx)
    for o in outcome.observations:
        result["observations"].append({
            "target_identifier": o.target_identifier,
            "validation_status": o.validation_status,
            "reference_kind": classify_reference_identifier(o.target_identifier, ctx),
        })
    for pot in outcome.potential:
        target = pot.target_identifier
        q = qualify_potential(
            pot,
            validation_status=pot.validation_status,
            has_coordinates=pot.pdf_x is not None or pot.pdf_y is not None,
            target_known=_lookup(grounded_targets, target),
            source_corroborated=_lookup(corroborated_targets, target),
        )
        entry = {
            "category": pot.category,
            "target_identifier": target,
            "validation_status": pot.validation_status,
            "reference_kind": classify_reference_identifier(target, ctx),
            "target_known": _lookup(grounded_targets, target),
            "source_corroborated": _lookup(corroborated_targets, target),
            "materialize": q.materialize,
            "reason": q.reason,
        }
        result["potentials"].append(entry)
        if q.materialize:
            result["materialized_findings"].append({
                "category": pot.category,
                "target_identifier": target,
                "severity": q.severity,
                "confidence": q.confidence,
                "human_review_required": True,
            })
    return result


__all__ = [
    "RECORD_TYPE",
    "STORE_VERSION",
    "RawResponseRecord",
    "RawResponseStore",
    "build_record",
    "load_records",
    "load_document",
    "replay_validation",
]
