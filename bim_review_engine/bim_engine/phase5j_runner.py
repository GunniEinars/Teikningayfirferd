"""Phase 5J — dedicated synthetic qualification runner (OFFLINE until authorized).

This module is the *dedicated* runner the Phase 5J preflight required. It exists
because the existing ``deepseek-benchmark --live`` path is **not** usable for a
synthetic qualification:

* that path builds its cases from ``live_extraction_cases`` — i.e. **real
  persisted drawing pages** rendered from a project database run — not from the
  frozen 14 Phase 5H + 9 Phase 5I synthetic fixtures;
* building a DeepSeek provider through ``build_provider`` used to coerce an
  explicit ``max_retries=0`` into ``2`` (a discovered production issue, now
  corrected and covered by a regression test).

Design guarantees (structural, not merely asserted in prose):

* **synthetic-only inputs.** :func:`load_frozen_cases` loads *only*
  ``vision_qualification_cases_v2()`` + ``vision_qualification_cases_holdout()``
  and fails closed if any case is not marked ``source="synthetic"`` /
  ``confidential=False``. The module never imports ``Database``,
  ``live_extraction_cases`` or any run-id path.
* **no production database, no run id.** The runner takes no ``run_id`` and opens
  no database; it is impossible for it to select a confidential drawing.
* **settings actually reach the provider.** :func:`build_synthetic_provider`
  constructs :class:`DeepSeekVisionProvider` *directly* with the frozen settings
  and asserts the resulting ``max_retries`` is exactly zero.
* **frozen inputs / prompts / scoring.** The runner reuses the production
  :func:`bim_engine.benchmark.run_case` (schema validation, identifier
  classification, relationship grounding and scoring) unchanged.

The runner enforces four stop conditions and counts every actual HTTP attempt:

1. a hard HTTP-attempt ceiling (default :data:`MAX_HTTP_ATTEMPTS` = 24);
2. an internal spending ceiling (default :data:`INTERNAL_MAX_COST_USD` = $0.50,
   inside the externally proposed $1.00);
3. two consecutive transport errors;
4. schema-invalid responses on strictly more than half of completed cases.

Stop-condition semantics (denominators fixed **before** execution):

* **actual HTTP attempts** = sum of ``VisionResponse.attempts`` over every case
  (each ``analyze`` call reports how many ``_send_once`` calls it made; with
  ``max_retries=0`` this is exactly one per case). A transport failure still
  counts. A structural pre-check refuses any plan whose worst case
  (``cases x (max_retries + 1)``) exceeds the ceiling, so the ceiling can never
  be exceeded.
* **completed case** = a case whose transport succeeded (``response.ok``): a
  schema verdict is only meaningful once a response body was returned. Transport
  errors are excluded from this denominator and handled by stop condition 3.
* **schema-invalid** = a completed case that could not be used: truncated output
  or a body that is not a JSON object. The run stops before the next request when
  ``schema_invalid > 0.5 x completed`` (strictly greater than half).

A provider transport error is recorded as ``ok=False`` and is **never** scored as
a successful model abstention (``run_case`` leaves ``correct``/``uncertain``
``False``); the runner reports it explicitly as a transport error.

This module performs **no** network call by itself. Live execution requires
:func:`build_synthetic_provider` with an operator-supplied credential and explicit
authorization. Offline verification uses controlled providers.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from .benchmark import (
    BenchmarkCase,
    BenchmarkReport,
    BenchmarkResult,
    audit_case_no_leak,
    export_report,
    run_case,
)
from .constants import VRESP_ERROR, VRESP_OK
from .raw_response_store import RawResponseStore, load_document
from .vision import (
    DeepSeekVisionProvider,
    ProviderCapabilities,
    VisionConfig,
    VisionRequest,
    VisionResponse,
    VisionUsage,
    VisualModelProvider,
    effective_model_settings,
)
from .vision_qualification_holdout import (
    HOLDOUT_ID,
    HOLDOUT_VERSION,
    vision_qualification_cases_holdout,
)
from .vision_qualification_v2 import (
    VISION_QUALIFICATION_ID_V2,
    VISION_QUALIFICATION_VERSION_V2,
    vision_qualification_cases_v2,
)

# ---------------------------------------------------------------------------
# Frozen configuration (one place; never expanded automatically)
# ---------------------------------------------------------------------------

MODEL_ID = "deepseek-flash"
MODEL_NAME = "DeepSeek V4.1 Flash"
THINKING = False
REASONING_EFFORT = "none"
IMAGE_DETAIL = "high"
JSON_MODE = True
MAX_OUTPUT_TOKENS = 2048
MAX_RETRIES = 0

EXPECTED_V2_COUNT = 14
EXPECTED_HOLDOUT_COUNT = 9
EXPECTED_CASE_COUNT = EXPECTED_V2_COUNT + EXPECTED_HOLDOUT_COUNT  # 23
INTENDED_REQUESTS_PER_CASE = 1

MAX_HTTP_ATTEMPTS = 24
EXTERNAL_MAX_COST_USD = 1.00
INTERNAL_MAX_COST_USD = 0.50

CONSECUTIVE_TRANSPORT_ERROR_LIMIT = 2
SCHEMA_INVALID_RATIO_THRESHOLD = 0.5  # strictly greater than half

QUALIFICATION_ID = "phase5j-synthetic-qualification"
QUALIFICATION_VERSION = "1.0.0"
SYNTHETIC_RUN_LABEL = "phase5j-synthetic"

# The provider default that ``build_provider`` preserves when retries are unset.
DEEPSEEK_DEFAULT_MAX_RETRIES = 2


class QualificationInputError(Exception):
    """Raised when the qualification inputs are not the frozen synthetic set."""


# ---------------------------------------------------------------------------
# Frozen synthetic inputs
# ---------------------------------------------------------------------------


def load_frozen_cases() -> list[BenchmarkCase]:
    """Load exactly the 23 frozen synthetic cases (14 v2 + 9 holdout).

    Fails closed unless every case is synthetic, non-confidential and its prompt
    passes the production answer-leak audit. There is no parameter that can point
    this loader at a project database or run id.
    """
    v2 = vision_qualification_cases_v2()
    holdout = vision_qualification_cases_holdout()
    if len(v2) != EXPECTED_V2_COUNT:
        raise QualificationInputError(
            f"v2 dataset has {len(v2)} cases, expected {EXPECTED_V2_COUNT}"
        )
    if len(holdout) != EXPECTED_HOLDOUT_COUNT:
        raise QualificationInputError(
            f"holdout dataset has {len(holdout)} cases, expected {EXPECTED_HOLDOUT_COUNT}"
        )
    cases = list(v2) + list(holdout)
    if len(cases) != EXPECTED_CASE_COUNT:
        raise QualificationInputError(
            f"frozen set has {len(cases)} cases, expected {EXPECTED_CASE_COUNT}"
        )
    ids = [c.case_id for c in cases]
    if len(set(ids)) != len(ids):
        raise QualificationInputError("duplicate case_id in the frozen synthetic set")
    for case in cases:
        prov = case.provenance or {}
        if prov.get("source") != "synthetic":
            raise QualificationInputError(
                f"case {case.case_id} is not synthetic (source={prov.get('source')!r})"
            )
        if prov.get("confidential"):
            raise QualificationInputError(
                f"case {case.case_id} is marked confidential; refusing to run"
            )
        audit_case_no_leak(case)
    return cases


def frozen_dataset_identity() -> dict:
    """A compact, reproducible identity of the frozen input set."""
    v2 = vision_qualification_cases_v2()
    holdout = vision_qualification_cases_holdout()
    return {
        "phase5h_v2": {
            "qualification_id": VISION_QUALIFICATION_ID_V2,
            "version": VISION_QUALIFICATION_VERSION_V2,
            "fixtures": len(v2),
            "case_ids": [c.case_id for c in v2],
        },
        "phase5i_holdout": {
            "qualification_id": HOLDOUT_ID,
            "version": HOLDOUT_VERSION,
            "fixtures": len(holdout),
            "case_ids": [c.case_id for c in holdout],
        },
        "total": len(v2) + len(holdout),
    }


# ---------------------------------------------------------------------------
# Provider construction (settings must actually reach the HTTP provider)
# ---------------------------------------------------------------------------


def qualification_vision_config(*, authorized: bool = False) -> VisionConfig:
    """The exact effective configuration for the qualification (no secrets)."""
    return VisionConfig(
        provider="deepseek",
        model=MODEL_ID,
        authorized=authorized,
        thinking=THINKING,
        reasoning_effort=REASONING_EFFORT,
        image_detail=IMAGE_DETAIL,
        json_mode=JSON_MODE,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        max_retries=MAX_RETRIES,
    )


def build_synthetic_provider(
    api_key: str | None,
    *,
    authorized: bool = True,
) -> DeepSeekVisionProvider:
    """Construct the DeepSeek provider directly with the frozen settings.

    This deliberately bypasses :func:`bim_engine.vision.build_provider` so an
    explicit zero retry budget can never be coerced. The resulting
    ``max_retries`` is asserted to be exactly zero.
    """
    provider = DeepSeekVisionProvider(
        model=MODEL_ID,
        api_key=api_key,
        authorized=authorized,
        thinking=THINKING,
        reasoning_effort=REASONING_EFFORT,
        image_detail=IMAGE_DETAIL,
        json_mode=JSON_MODE,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        max_retries=MAX_RETRIES,
    )
    if provider.max_retries != MAX_RETRIES:
        raise QualificationInputError(
            f"provider max_retries={provider.max_retries} != {MAX_RETRIES}; refusing"
        )
    if provider.model != MODEL_ID:
        raise QualificationInputError(f"provider model={provider.model!r} != {MODEL_ID!r}")
    return provider


def effective_provider_settings(provider: VisualModelProvider) -> dict:
    """The settings that will actually be serialized onto the request body.

    Phase 5J.1: delegates to :func:`bim_engine.vision.effective_model_settings`,
    which reads the values from the provider's own ``_build_body`` with an
    unset per-request budget — i.e. exactly the path used by
    :meth:`BenchmarkCase.to_request`. Comparing its ``max_tokens`` against
    ``provider_max_output_tokens`` is what exposes an output-budget drift.
    """
    return effective_model_settings(provider)


def make_recorder(*, recorded_at: str | None = None) -> RawResponseStore:
    """A credential-free raw-response recorder configured for this run."""
    return RawResponseStore(
        vision_config=qualification_vision_config(authorized=True),
        recorded_at=recorded_at,
    )


# ---------------------------------------------------------------------------
# Stop-condition controller
# ---------------------------------------------------------------------------


class QualificationStopController:
    """Deterministic stop-condition accounting for one qualification run.

    Counts *actual* HTTP attempts (not just cases) and enforces the four stop
    conditions. The denominator for the schema-invalid ratio is the number of
    *completed* (transport-ok) cases; see the module docstring.
    """

    def __init__(
        self,
        *,
        max_http_attempts: int = MAX_HTTP_ATTEMPTS,
        max_cost_usd: float = INTERNAL_MAX_COST_USD,
        consecutive_transport_error_limit: int = CONSECUTIVE_TRANSPORT_ERROR_LIMIT,
        schema_invalid_ratio_threshold: float = SCHEMA_INVALID_RATIO_THRESHOLD,
    ):
        self.max_http_attempts = int(max_http_attempts)
        self.max_cost_usd = float(max_cost_usd)
        self.consecutive_transport_error_limit = int(consecutive_transport_error_limit)
        self.schema_invalid_ratio_threshold = float(schema_invalid_ratio_threshold)
        self.http_attempts = 0
        self.spent_usd = 0.0
        self.completed = 0
        self.schema_invalid = 0
        self.transport_errors = 0
        self.consecutive_transport_errors = 0
        self.stop_reason: str | None = None

    # -- capacity guard -----------------------------------------------------
    def assert_capacity(self, case_count: int, max_attempts_per_case: int) -> None:
        worst_case = case_count * max(1, max_attempts_per_case)
        if worst_case > self.max_http_attempts:
            raise QualificationInputError(
                f"worst case {worst_case} HTTP attempts exceeds the ceiling "
                f"{self.max_http_attempts}; refusing to start"
            )

    # -- checks -------------------------------------------------------------
    def preflight_reason(self, max_attempts_per_case: int) -> str | None:
        if self.stop_reason:
            return self.stop_reason
        if self.http_attempts + max(1, max_attempts_per_case) > self.max_http_attempts:
            self.stop_reason = "http_attempt_ceiling"
        elif self.spent_usd >= self.max_cost_usd:
            self.stop_reason = "spending_ceiling"
        elif self.consecutive_transport_errors >= self.consecutive_transport_error_limit:
            self.stop_reason = "consecutive_transport_errors"
        elif self.completed > 0 and (
            self.schema_invalid > self.schema_invalid_ratio_threshold * self.completed
        ):
            self.stop_reason = "schema_invalid_ratio"
        return self.stop_reason

    def observe(self, result: BenchmarkResult) -> None:
        attempts = int(result.attempts or 0)
        self.http_attempts += attempts if attempts > 0 else 1
        self.spent_usd += float(result.cost or 0.0)
        if result.ok:
            self.completed += 1
            self.consecutive_transport_errors = 0
            if not result.schema_valid:
                self.schema_invalid += 1
        else:
            self.transport_errors += 1
            self.consecutive_transport_errors += 1

    def snapshot(self) -> dict:
        return {
            "max_http_attempts": self.max_http_attempts,
            "max_cost_usd": self.max_cost_usd,
            "consecutive_transport_error_limit": self.consecutive_transport_error_limit,
            "schema_invalid_ratio_threshold": self.schema_invalid_ratio_threshold,
            "http_attempts": self.http_attempts,
            "spent_usd": round(self.spent_usd, 9),
            "completed": self.completed,
            "schema_invalid": self.schema_invalid,
            "transport_errors": self.transport_errors,
            "consecutive_transport_errors": self.consecutive_transport_errors,
            "schema_invalid_ratio": (
                round(self.schema_invalid / self.completed, 4) if self.completed else None
            ),
            "stop_reason": self.stop_reason,
            "within_http_ceiling": self.http_attempts <= self.max_http_attempts,
            "within_cost_ceiling": self.spent_usd <= self.max_cost_usd,
            "cost_ceiling_exceeded": self.spent_usd > self.max_cost_usd,
        }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_qualification(
    cases: list[BenchmarkCase] | None = None,
    *,
    provider: VisualModelProvider,
    recorder: RawResponseStore | None = None,
    run_label: str = SYNTHETIC_RUN_LABEL,
    max_http_attempts: int = MAX_HTTP_ATTEMPTS,
    max_cost_usd: float = INTERNAL_MAX_COST_USD,
    mode: str = "live",
    export_path=None,
) -> dict:
    """Run the bounded synthetic qualification and return report + stop state.

    Reuses the production :func:`bim_engine.benchmark.run_case` for validation and
    scoring; only the outer loop and its stop conditions are Phase 5J specific.
    Never expands either ceiling and never retries beyond the provider budget.
    """
    cases = load_frozen_cases() if cases is None else list(cases)
    controller = QualificationStopController(
        max_http_attempts=max_http_attempts, max_cost_usd=max_cost_usd
    )
    per_case_attempts = int(provider.max_retries or 0) + 1
    controller.assert_capacity(len(cases), per_case_attempts)

    started = time.perf_counter()
    report = BenchmarkReport(
        mode=mode,
        provider=provider.kind,
        model=provider.model or "",
        model_version=provider.model_version,
        reasoning_effort=REASONING_EFFORT,
        image_detail=IMAGE_DETAIL,
        started_at=datetime.now(timezone.utc).isoformat(),
        duration_s=0.0,
        budget={
            "max_requests": max_http_attempts,
            "max_cost": max_cost_usd,
            "currency": "USD",
            "run_label": run_label,
        },
        max_requests=max_http_attempts,
        requests=0,
    )
    # Phase 5J.1: record the model settings that will actually be sent, read back
    # from the provider (never from constants), so an output-budget drift is
    # visible in the run provenance.
    report.effective_settings = effective_model_settings(provider)

    for case in cases:
        reason = controller.preflight_reason(per_case_attempts)
        if reason:
            break
        result = run_case(
            case, provider, raw_recorder=(recorder.record if recorder is not None else None)
        )
        report.results.append(result)
        report.requests += 1
        controller.observe(result)

    report.duration_s = round(time.perf_counter() - started, 3)
    stop = controller.snapshot()
    report.notes.append(
        f"phase5j stop_state: {stop['stop_reason'] or 'completed'}; "
        f"http_attempts={stop['http_attempts']}/{max_http_attempts}; "
        f"spend={stop['spent_usd']} USD"
    )
    if stop["http_attempts"] > max_http_attempts:
        raise QualificationInputError(
            f"actual HTTP attempts {stop['http_attempts']} exceeded the ceiling {max_http_attempts}"
        )
    # A single completed request can cross the spending ceiling (cost is known
    # only after the response). Never discard the already-paid results for that:
    # no further request is made (the pre-request guard stops), the overshoot is
    # flagged explicitly, and the partial report is still exported and returned.
    if export_path is not None:
        export_report(report, export_path)
    return {"report": report, "stop": stop}


# ---------------------------------------------------------------------------
# Offline replay of a retained evaluation
# ---------------------------------------------------------------------------


def _usage_from_record(usage: dict) -> VisionUsage:
    return VisionUsage(
        input_tokens=usage.get("input_tokens"),
        output_tokens=usage.get("output_tokens"),
        total_tokens=usage.get("total_tokens"),
        images=usage.get("images"),
        cost_estimate=usage.get("cost_estimate"),
        currency=usage.get("currency"),
        reasoning_tokens=usage.get("reasoning_tokens"),
    )


class RecordedResponseProvider(VisualModelProvider):
    """Network-free provider that replays retained raw responses by fingerprint."""

    kind = "recorded_replay"
    name = "recorded_replay"
    is_live = False

    def __init__(self, records: list[dict]):
        super().__init__(authorized=True)
        self.model = "recorded-replay"
        self.model_version = "replay"
        self._by_fingerprint = {
            r.get("request_fingerprint"): r for r in records if r.get("request_fingerprint")
        }

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(vision=True, supports_multiple_images=True)

    def analyze(self, request: VisionRequest) -> VisionResponse:
        rec = self._by_fingerprint.get(request.request_fingerprint)
        if rec is None:
            return VisionResponse(
                ok=False, transport_status=VRESP_ERROR,
                provider=self.kind, model=self.model,
                error="no retained response for request fingerprint",
            )
        outcome = rec.get("outcome") or {}
        return VisionResponse(
            ok=bool(outcome.get("ok")),
            transport_status=outcome.get("transport_status", VRESP_OK),
            text=rec.get("raw_response_text", "") or "",
            provider=rec.get("provider") or self.kind,
            model=rec.get("model") or self.model,
            latency_ms=int(outcome.get("latency_ms") or 0),
            http_status=outcome.get("http_status"),
            error=outcome.get("error"),
            finish_reason=outcome.get("finish_reason"),
            attempts=int(outcome.get("attempts") or 1),
            usage=_usage_from_record(rec.get("usage") or {}),
        )


def replay_evaluation(
    document: dict,
    cases: list[BenchmarkCase] | None = None,
    *,
    max_http_attempts: int = MAX_HTTP_ATTEMPTS,
    max_cost_usd: float = INTERNAL_MAX_COST_USD,
) -> BenchmarkReport:
    """Replay a retained evaluation document offline and reproduce the report.

    Deterministic and network-free: rebuilds every provider response from the
    retained (redacted) text and re-runs the production scoring, so the metrics
    of the original run can be reproduced without any model call.
    """
    records = document.get("records") or []
    provider = RecordedResponseProvider(records)
    result = run_qualification(
        cases,
        provider=provider,
        recorder=None,
        mode="replay",
        max_http_attempts=max_http_attempts,
        max_cost_usd=max_cost_usd,
    )
    return result["report"]


def load_evaluation_document(path) -> dict:
    return load_document(path)


__all__ = [
    "MODEL_ID",
    "MODEL_NAME",
    "THINKING",
    "REASONING_EFFORT",
    "IMAGE_DETAIL",
    "JSON_MODE",
    "MAX_OUTPUT_TOKENS",
    "MAX_RETRIES",
    "EXPECTED_CASE_COUNT",
    "MAX_HTTP_ATTEMPTS",
    "EXTERNAL_MAX_COST_USD",
    "INTERNAL_MAX_COST_USD",
    "CONSECUTIVE_TRANSPORT_ERROR_LIMIT",
    "SCHEMA_INVALID_RATIO_THRESHOLD",
    "QUALIFICATION_ID",
    "QUALIFICATION_VERSION",
    "SYNTHETIC_RUN_LABEL",
    "DEEPSEEK_DEFAULT_MAX_RETRIES",
    "QualificationInputError",
    "load_frozen_cases",
    "frozen_dataset_identity",
    "qualification_vision_config",
    "build_synthetic_provider",
    "effective_provider_settings",
    "make_recorder",
    "QualificationStopController",
    "run_qualification",
    "RecordedResponseProvider",
    "replay_evaluation",
    "load_evaluation_document",
]
