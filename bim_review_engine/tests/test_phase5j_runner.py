"""Phase 5J — offline adversarial verification of the synthetic qualification runner.

No network call is made. Every provider is a controlled test double; the one
"live" provider object created (to prove its settings and retry behaviour) has
its transport monkeypatched. This suite proves:

* exactly the 23 frozen synthetic cases are selected, and nothing else;
* the runner is structurally unable to open a project database or select a
  persisted drawing (no DB, no run id, no ``live_extraction_cases``);
* the effective settings reach the provider and zero retries means one attempt;
* the actual-HTTP-attempt ceiling cannot be exceeded;
* both error-related stop conditions work, and the spending ceiling halts;
* a provider error is never scored as a successful abstention;
* retained raw responses are credential-free and the evaluation replays offline;
* the frozen Phase 5F/5G/5H/5I artifacts are unchanged.
"""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import urllib.error
from pathlib import Path

import pytest

from bim_engine import phase5j_runner as r
from bim_engine import vision as vision_mod
from bim_engine.benchmark import BENCH_COMPARE, BenchmarkResult, answer_leak_terms, run_case
from bim_engine.constants import CMP_INSUFFICIENT, VRESP_ERROR, VRESP_INCOMPLETE, VRESP_OK
from bim_engine.vision import (
    ProviderCapabilities,
    VisionConfig,
    VisionResponse,
    VisionUsage,
    VisualModelProvider,
    build_provider,
)
from bim_engine.vision_qualification_holdout import vision_qualification_cases_holdout
from bim_engine.vision_qualification_v2 import vision_qualification_cases_v2

REPO = Path(__file__).resolve().parents[2]
PHASE5I_INTEGRITY = REPO / "snapshots" / "phase5i" / "phase5i-integrity.json"
PHASE5H_BASELINE = REPO / "snapshots" / "phase5h" / "phase5h-baseline-manifest.json"
PHASE5J_MANIFEST = REPO / "snapshots" / "phase5j" / "phase5j-fixture-manifest.json"

_VALID = "{}"
_ABSTAIN = '{"outcome": "insufficient_evidence", "both_sides_examined": true}'


class SimulatedProvider(VisualModelProvider):
    """Deterministic controlled provider with per-case scripted behaviours."""

    kind = "simulated"
    name = "simulated"
    model = "simulated-v1"
    model_version = "sim"
    is_live = False

    def __init__(
        self,
        behavior,
        *,
        cost_per_case: float = 0.0,
        attempts: int = 1,
        max_retries: int = 0,
        error_text: str | None = None,
    ):
        super().__init__(authorized=True)
        self.max_retries = max_retries
        self._behavior = behavior
        self._cost = cost_per_case
        self._attempts = attempts
        self._error_text = error_text
        self.calls: list[str | None] = []
        self.seen_requests: list = []

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(vision=True, supports_multiple_images=True)

    def _spec(self, request, index: int) -> str:
        cid = (request.context or {}).get("case_id")
        if callable(self._behavior):
            return self._behavior(cid, index)
        if isinstance(self._behavior, dict):
            return self._behavior.get(cid, "valid")
        return self._behavior[index] if index < len(self._behavior) else "valid"

    def analyze(self, request):
        index = len(self.calls)
        self.calls.append((request.context or {}).get("case_id"))
        self.seen_requests.append(request)
        usage = VisionUsage(
            images=len(request.images), cost_estimate=self._cost, currency="USD"
        )
        spec = self._spec(request, index)
        if spec == "transport_error":
            return VisionResponse(
                ok=False, transport_status=VRESP_ERROR, provider=self.kind,
                model=self.model, error=self._error_text or "simulated transport failure",
                attempts=self._attempts, usage=usage,
            )
        if spec == "truncated":
            return VisionResponse(
                ok=True, transport_status=VRESP_INCOMPLETE, text='{"observations": [',
                provider=self.kind, model=self.model, finish_reason="length",
                attempts=self._attempts, usage=usage,
            )
        if spec == "abstain":
            return VisionResponse(
                ok=True, transport_status=VRESP_OK, text=_ABSTAIN, provider=self.kind,
                model=self.model, attempts=self._attempts, usage=usage,
            )
        if spec == "schema_invalid":
            return VisionResponse(
                ok=True, transport_status=VRESP_OK, text="not json at all",
                provider=self.kind, model=self.model, attempts=self._attempts, usage=usage,
            )
        return VisionResponse(
            ok=True, transport_status=VRESP_OK, text=_VALID, provider=self.kind,
            model=self.model, attempts=self._attempts, usage=usage,
        )


# ---------------------------------------------------------------------------
# Frozen input selection
# ---------------------------------------------------------------------------


def test_loads_exactly_23_frozen_synthetic_cases():
    cases = r.load_frozen_cases()
    assert len(cases) == 23 == r.EXPECTED_CASE_COUNT
    assert len({c.case_id for c in cases}) == 23

    v2 = [c.case_id for c in vision_qualification_cases_v2()]
    holdout = [c.case_id for c in vision_qualification_cases_holdout()]
    assert len(v2) == r.EXPECTED_V2_COUNT == 14
    assert len(holdout) == r.EXPECTED_HOLDOUT_COUNT == 9
    assert {c.case_id for c in cases} == set(v2) | set(holdout)

    assert all(c.provenance.get("source") == "synthetic" for c in cases)
    assert not any(c.provenance.get("confidential") for c in cases)


def test_fixture_manifest_is_23_and_identity_matches():
    manifest = json.loads(PHASE5J_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["case_count"] == 23
    assert manifest["confidential"] is False
    assert manifest["datasets"] == r.frozen_dataset_identity()
    # Recompute every image hash from the live fixtures and compare.
    cases = r.load_frozen_cases()
    by_id = {c.case_id: c for c in cases}
    for record in manifest["cases"]:
        case = by_id[record["case_id"]]
        assert record["expected"] == case.expected
        assert len(record["images"]) == len(case.images)
        for stored, img in zip(record["images"], case.images):
            assert stored["label"] == img.label
            assert stored["sha256"] == hashlib.sha256(img.data).hexdigest()
            assert stored["bytes"] == len(img.data)


# ---------------------------------------------------------------------------
# No production database / no project drawings
# ---------------------------------------------------------------------------


def test_runner_is_structurally_synthetic_only():
    import inspect

    func_sources = "".join(
        inspect.getsource(f)
        for f in (r.run_qualification, r.load_frozen_cases, r.build_synthetic_provider)
    )
    for forbidden in ("live_extraction_cases", "Database", "run_id", "sqlite"):
        assert forbidden not in func_sources
    assert not hasattr(r, "Database")
    assert not hasattr(r, "live_extraction_cases")
    sig = inspect.signature(r.run_qualification)
    assert "run_id" not in sig.parameters
    assert "db" not in sig.parameters


def test_no_database_is_opened(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the synthetic runner must not open a database")

    monkeypatch.setattr(sqlite3, "connect", boom)
    cases = r.load_frozen_cases()
    result = r.run_qualification(cases, provider=SimulatedProvider("valid"))
    assert result["report"].requests == 23


# ---------------------------------------------------------------------------
# Settings actually reach the provider; zero retries == one attempt
# ---------------------------------------------------------------------------


def test_direct_provider_settings_reach_the_http_provider():
    provider = r.build_synthetic_provider("sk-test")
    settings = r.effective_provider_settings(provider)
    assert provider.max_retries == r.MAX_RETRIES == 0
    assert settings["model"] == "deepseek-flash"
    assert settings["max_retries"] == 0
    assert settings["max_tokens"] == 2048
    assert settings["json_mode"] is True
    assert settings["thinking"] == "disabled"
    assert settings["image_detail"] == "high"

    cfg = r.qualification_vision_config(authorized=True)
    assert cfg.thinking is False
    assert cfg.reasoning_effort == "none"
    assert cfg.json_mode is True
    assert cfg.max_retries == 0
    assert cfg.max_output_tokens == 2048


def test_build_provider_honours_explicit_zero_retries():
    # The regression: an explicit 0 must not become 2.
    built = build_provider(
        VisionConfig(provider="deepseek", model="deepseek-flash", authorized=True, max_retries=0)
    )
    assert built.max_retries == 0
    # The documented provider default is preserved when retries are unset.
    default = build_provider(
        VisionConfig(provider="deepseek", model="deepseek-flash", authorized=True)
    )
    assert default.max_retries == r.DEEPSEEK_DEFAULT_MAX_RETRIES == 2


def test_zero_retries_yields_one_http_attempt(monkeypatch):
    provider = r.build_synthetic_provider("sk-test")
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        # A *retryable* 429: with retries this would be retried.
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 429, "rate limited",
            {"Retry-After": "0"}, io.BytesIO(b"slow down"),
        )

    monkeypatch.setattr(vision_mod.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(vision_mod.time, "sleep", lambda s: None)

    case = r.load_frozen_cases()[0]
    response = provider.analyze(case.to_request())
    assert calls["n"] == 1
    assert response.attempts == 1
    assert response.ok is False


# ---------------------------------------------------------------------------
# HTTP-attempt ceiling
# ---------------------------------------------------------------------------


def test_actual_http_attempt_ceiling_is_structural():
    controller = r.QualificationStopController(max_http_attempts=24)
    # A plan whose worst case exceeds the ceiling is refused outright.
    with pytest.raises(r.QualificationInputError):
        controller.assert_capacity(23, 3)
    # One attempt per case is accepted.
    controller.assert_capacity(23, 1)

    cases = r.load_frozen_cases()
    result = r.run_qualification(cases, provider=SimulatedProvider("valid"))
    assert result["stop"]["http_attempts"] == 23
    assert result["stop"]["http_attempts"] <= 24
    assert result["stop"]["within_http_ceiling"] is True


def test_attempt_counting_includes_retries_and_failures():
    controller = r.QualificationStopController(max_http_attempts=4)

    def result(ok, attempts):
        return BenchmarkResult(
            case_id="x", task_kind="marker_extraction", objective="", ok=ok,
            transport_status="ok" if ok else "error", latency_ms=0, attempts=attempts,
            input_tokens=None, output_tokens=None, cost=None, currency=None,
            schema_valid=ok, correct=False, false_positive=False, false_negative=False,
            uncertain=False, observed={}, expected={}, notes=[], provenance={},
        )

    controller.observe(result(True, 2))
    controller.observe(result(True, 2))
    assert controller.http_attempts == 4
    assert controller.preflight_reason(2) == "http_attempt_ceiling"
    assert controller.http_attempts == 4  # never exceeded


# ---------------------------------------------------------------------------
# Error-related stop conditions
# ---------------------------------------------------------------------------


def test_two_consecutive_transport_errors_stop():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider(["transport_error", "transport_error"] + ["valid"] * 30)
    result = r.run_qualification(cases, provider=provider)
    assert result["stop"]["stop_reason"] == "consecutive_transport_errors"
    assert result["report"].requests == 2
    assert result["stop"]["transport_errors"] == 2
    assert len(provider.calls) == 2


def test_consecutive_transport_error_counter_resets_on_success():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider(
        ["transport_error", "valid", "transport_error", "transport_error"] + ["valid"] * 30
    )
    result = r.run_qualification(cases, provider=provider)
    assert result["stop"]["stop_reason"] == "consecutive_transport_errors"
    assert result["report"].requests == 4


def test_schema_invalid_ratio_stops_after_more_than_half():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider(
        ["valid", "schema_invalid", "schema_invalid"] + ["valid"] * 30
    )
    result = r.run_qualification(cases, provider=provider)
    assert result["stop"]["stop_reason"] == "schema_invalid_ratio"
    assert result["report"].requests == 3
    assert result["stop"]["completed"] == 3
    assert result["stop"]["schema_invalid"] == 2


def test_schema_invalid_exactly_half_does_not_stop():
    cases = r.load_frozen_cases()[:4]
    provider = SimulatedProvider(["valid", "valid", "schema_invalid", "schema_invalid"])
    result = r.run_qualification(cases, provider=provider)
    assert result["report"].requests == 4
    assert result["stop"]["stop_reason"] is None
    assert result["stop"]["schema_invalid"] == 2
    assert result["stop"]["completed"] == 4


def test_truncated_response_counts_as_schema_invalid():
    cases = r.load_frozen_cases()[:3]
    provider = SimulatedProvider(["truncated", "truncated", "truncated"])
    result = r.run_qualification(cases, provider=provider)
    # A single truncated response is already more than half of one completed case.
    assert result["stop"]["stop_reason"] == "schema_invalid_ratio"
    assert result["report"].requests == 1
    assert result["stop"]["schema_invalid"] == 1
    assert result["stop"]["completed"] == 1


# ---------------------------------------------------------------------------
# Spending ceiling
# ---------------------------------------------------------------------------


def test_spending_ceiling_halts_execution():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider("valid", cost_per_case=0.25)
    result = r.run_qualification(cases, provider=provider, max_cost_usd=0.50)
    assert result["stop"]["stop_reason"] == "spending_ceiling"
    assert result["report"].requests == 2
    assert result["stop"]["spent_usd"] == pytest.approx(0.50)
    assert result["stop"]["within_cost_ceiling"] is True


# ---------------------------------------------------------------------------
# Provider error is not an abstention
# ---------------------------------------------------------------------------


def test_provider_error_is_not_counted_as_abstention():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider(lambda cid, i: "transport_error" if i == 0 else "valid")
    result = r.run_qualification(cases, provider=provider)
    first = result["report"].results[0]
    assert first.ok is False
    assert first.uncertain is False
    assert first.correct is False
    assert first.false_negative is False
    assert result["stop"]["transport_errors"] == 1

    # Contrast: a genuine model abstention on a non-abstention comparison case
    # IS recorded as uncertain.
    compare = next(
        c
        for c in cases
        if c.task_kind == BENCH_COMPARE
        and c.expected.get("outcome") != CMP_INSUFFICIENT
    )
    abstaining = SimulatedProvider({compare.case_id: "abstain"})
    scored = run_case(compare, abstaining)
    assert scored.ok is True
    assert scored.uncertain is True


# ---------------------------------------------------------------------------
# Credential-free retention + offline replay
# ---------------------------------------------------------------------------


def test_retention_is_credential_free_and_replayable(tmp_path, monkeypatch):
    secret = "sk-live-SUPERSECRET0123456789"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)
    cases = r.load_frozen_cases()

    def behavior(case_id, index):
        if index == 5:
            return "transport_error"
        if index == 10:
            return "schema_invalid"
        return "valid"

    provider = SimulatedProvider(
        behavior, error_text=f"Bearer {secret} {secret}",
    )
    recorder = r.make_recorder(recorded_at="2026-10-09T00:00:00+00:00")
    result = r.run_qualification(cases, provider=provider, recorder=recorder)

    document = recorder.to_document()
    encoded = json.dumps(document)
    assert secret not in encoded
    assert "sk-live" not in encoded
    assert "Bearer sk-" not in encoded
    assert "[REDACTED]" in encoded  # redaction actually occurred
    assert document["record_count"] == result["report"].requests

    out = tmp_path / "retention.json"
    recorder.save(out)
    from_disk = r.load_evaluation_document(out)

    replayed = r.replay_evaluation(from_disk, cases)
    assert replayed.metrics()["totals"] == result["report"].metrics()["totals"]
    assert replayed.requests == result["report"].requests


# ---------------------------------------------------------------------------
# Frozen artifacts unchanged
# ---------------------------------------------------------------------------


def test_frozen_evaluation_artifacts_are_unchanged():
    integrity = json.loads(PHASE5I_INTEGRITY.read_text(encoding="utf-8"))
    for rel, expected in integrity["frozen_artifact_hashes"].items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == expected, rel

    baseline = json.loads(PHASE5H_BASELINE.read_text(encoding="utf-8"))
    for rel, expected in baseline["frozen_artifact_hashes"].items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == expected, rel


# ---------------------------------------------------------------------------
# Review corrections
# ---------------------------------------------------------------------------


def test_spending_overshoot_preserves_partial_report(tmp_path):
    cases = r.load_frozen_cases()
    provider = SimulatedProvider("valid", cost_per_case=0.30)
    out = tmp_path / "overshoot.json"
    result = r.run_qualification(
        cases, provider=provider, max_cost_usd=0.50, export_path=out
    )
    # Case 1 spends 0.30 (< ceiling); case 2 crosses to 0.60 (> ceiling); no
    # further request is made and the already-paid partial report is preserved.
    assert result["report"].requests == 2
    assert len(result["report"].results) == 2
    assert result["stop"]["stop_reason"] == "spending_ceiling"
    assert result["stop"]["spent_usd"] == pytest.approx(0.60)
    assert result["stop"]["cost_ceiling_exceeded"] is True
    assert result["stop"]["within_cost_ceiling"] is False
    assert out.exists(), "a partial report must be exported, not discarded"
    exported = json.loads(out.read_text(encoding="utf-8"))
    assert exported["requests"] == 2
    assert len(exported["results"]) == 2


def test_returned_execution_data_cannot_leak_ground_truth():
    cases = r.load_frozen_cases()
    provider = SimulatedProvider("valid")
    recorder = r.make_recorder(recorded_at="2026-10-09T00:00:00+00:00")
    result = r.run_qualification(cases, provider=provider, recorder=recorder)

    # Raw ground-truth-bearing BenchmarkCase objects are no longer returned.
    assert "cases" not in result

    leak_terms = [t for c in cases for t in answer_leak_terms(c)]
    assert leak_terms, "the ground-truth guard must not be vacuous"
    execution_blob = json.dumps(result["stop"])
    for term in leak_terms:
        assert term not in execution_blob
    # Model-facing payloads (what was actually sent) carry no expected answers.
    for request in provider.seen_requests:
        haystack = "\n".join(
            [request.system_prompt, request.user_prompt]
            + [img.label for img in request.images]
        )
        for term in leak_terms:
            assert term not in haystack
    # The retained replayable response text carries no answers either.
    for record in recorder.to_document()["records"]:
        for term in leak_terms:
            assert term not in (record["raw_response_text"] or "")


def test_effective_retry_provenance_is_recorded():
    # Unset retries resolve to the effective provider default, never null.
    assert r.qualification_vision_config().provenance()["max_retries"] == 0
    assert VisionConfig(
        provider="deepseek", model="deepseek-flash"
    ).provenance()["max_retries"] == 2
    assert VisionConfig(
        provider="openai_compatible", model="m", base_url="https://example.invalid"
    ).provenance()["max_retries"] == 0
    assert VisionConfig(
        provider="deepseek", model="deepseek-flash", max_retries=5
    ).provenance()["max_retries"] == 5
