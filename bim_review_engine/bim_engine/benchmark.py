"""Phase 4B engineering-drawing benchmark harness.

This module evaluates whether a visual model can actually interpret engineering
drawings. It is deliberately separate from the production analysis pipeline:

* ground-truth answers are held in :class:`BenchmarkCase.expected` and are
  **never** placed into the prompt sent to the model;
* results are written to their own JSON report under ``data/benchmark/`` and
  never become visual observations, assessments or findings;
* every result records provenance (drawing reference, page, region, supporting
  evidence, and whether it was independently engineer-verified).

Two modes exist:

* **offline** (default): deterministic scripted providers exercise the entire
  request → validation → scoring path with no network access. A *perfect*
  responder proves the harness scores correct output as correct; a *flawed*
  responder proves it catches fabricated identifiers, out-of-bounds coordinates,
  invalid JSON and one-sided verdicts.
* **live**: renders representative real drawing regions and calls the configured
  provider. It is only reachable with a real key *and* explicit
  collection-specific authorization, and it is bounded by a request cap and a
  cost ceiling.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .constants import (
    ASSESS_CORROBORATED,
    ASSESS_INSUFFICIENT,
    ASSESS_LEGITIMATE,
    ASSESS_PLAUSIBLE,
    ASSESS_UNABLE,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_NOT_CROSS_CHECKED,
    DISAGREE_UNSUPPORTED,
    PROMPT_VERSION,
)
from .index_store import stable_hash
from .profiles import norm_identifier
from .vision import (
    ImageInput,
    VisionConfig,
    VisionRequest,
    VisionUsage,
    VisualModelProvider,
    effective_model_settings,
)
from .visual_comparison import (
    StructuredObservation,
    compare_observations,
    cross_check_verdict,
)
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    VERIFICATION_SYSTEM,
    ValidationContext,
    comparison_user_prompt,
    discovery_user_prompt,
    extract_json,
    validate_comparison,
    validate_discovery,
    validate_verification,
    verification_user_prompt,
)

# Benchmark task categories (distinct from the production VTASK_* set).
BENCH_MARKER = "marker_extraction"
BENCH_VERIFY = "candidate_verification"
BENCH_COMPARE = "cross_comparison"
BENCH_DISCOVERY = "independent_discovery"

BENCH_TASK_KINDS = (BENCH_MARKER, BENCH_VERIFY, BENCH_COMPARE, BENCH_DISCOVERY)

DEFAULT_MAX_REQUESTS = 16
DEFAULT_MAX_COST = 2.0


class BenchmarkLeakError(Exception):
    """Raised when a benchmark prompt contains the answer it is meant to test."""


# Expected keys whose values are a fixed answer *vocabulary* that legitimately
# appears in the response schema / system prompt (a model-verdict enum), not a
# value read from the image. They are excluded from prompt-leak auditing.
_VOCAB_EXPECTED_KEYS = {
    "assessment", "outcome", "categories", "both_sides_available",
    "deterministic_outcome", "disagreement", "comparison_type", "check_extraction",
}


def _leak_needle(value) -> str:
    """Normalize a ground-truth value to a robust comparison needle."""
    import re

    return re.sub(r"[^0-9A-Za-z]", "", str(value)).upper()


def _iter_read_expected_values(expected: dict):
    """Yield image-read ground-truth strings (not fixed answer vocabulary)."""
    for key, value in (expected or {}).items():
        if key in _VOCAB_EXPECTED_KEYS:
            continue
        if isinstance(value, (list, tuple, set)):
            for item in value:
                if isinstance(item, str) and item:
                    yield item
        elif isinstance(value, str) and value:
            yield value


def answer_leak_terms(case: "BenchmarkCase") -> list[str]:
    """Ground-truth values that must never appear in a model request."""
    terms: list[str] = []
    for value in _iter_read_expected_values(case.expected):
        if len(_leak_needle(value)) >= 3:
            terms.append(value)
    return terms


def audit_case_no_leak(case: "BenchmarkCase") -> None:
    """Fail closed if the expected answer is present in the prompt/images.

    Also fails closed when a case declares identifier-style ground truth but no
    auditable term could be derived — so the guard can never be silently empty.
    """
    has_identifier_ground_truth = any(
        case.expected.get(key) for key in ("identifiers", "target_identifiers")
    )
    terms = answer_leak_terms(case)
    if has_identifier_ground_truth and not terms:
        raise BenchmarkLeakError(
            f"case {case.case_id} declares identifier ground truth but produced no "
            "auditable terms; refusing to run an unauditable case"
        )
    haystack = "\n".join([
        case.system_prompt or "",
        case.user_prompt or "",
        " ".join(getattr(i, "label", "") for i in case.images),
    ])
    hay_norm = _leak_needle(haystack)
    leaked = [t for t in terms if _leak_needle(t) and _leak_needle(t) in hay_norm]
    if leaked:
        raise BenchmarkLeakError(
            f"case {case.case_id} leaks ground truth into the model request: {leaked}"
        )


@dataclass
class BenchmarkCase:
    case_id: str
    task_kind: str
    objective: str
    system_prompt: str
    user_prompt: str
    images: list[ImageInput]
    expected: dict
    provenance: dict = field(default_factory=dict)
    negative: bool = False
    # Identifiers legitimately present in the supplied context; anything outside
    # this set (and outside expected) counts as fabricated.
    allowed_identifiers: list[str] = field(default_factory=list)
    # Phase 4C.1: structured observation pair for deterministic comparison cases.
    # {"source": {...}, "target": {...}, "comparison_type": "..."} — ground truth
    # for the deterministic layer, never placed in the prompt.
    observations: dict | None = None
    # What the scripted "model" reports for a structured comparison case
    # (outcome / source_value / target_value). Ground-truth scoring labels stay
    # in ``expected`` so the comparison and the model verdict can be scored
    # separately.
    model_echo: dict | None = None

    def request_fingerprint(self) -> str:
        return stable_hash(
            "bench", PROMPT_VERSION, self.case_id,
            tuple(i.render_id for i in self.images),
        )

    def to_request(
        self, *, timeout_s: float = 120.0, max_output_tokens: int | None = None
    ) -> VisionRequest:
        """Build the model request for this case.

        ``max_output_tokens`` defaults to ``None``, which means "use the
        provider's own configured output budget". This is deliberate (Phase
        5J.1): a hard-coded benchmark default of ``8192`` used to override the
        provider's configured value (e.g. the Phase 5J runner's ``2048``) on the
        final HTTP payload, so the resolved configuration never reached the
        provider. Passing ``None`` lets the provider's ``_build_body`` resolve
        the value it was actually configured with. An explicit per-case value
        still overrides it.
        """
        return VisionRequest(
            task_kind=self.task_kind,
            request_fingerprint=self.request_fingerprint(),
            prompt_version=PROMPT_VERSION,
            response_schema_version="bench",
            system_prompt=self.system_prompt,
            user_prompt=self.user_prompt,
            images=list(self.images),
            context={"case_id": self.case_id},
            max_output_tokens=max_output_tokens,
            timeout_s=timeout_s,
        )


@dataclass
class BenchmarkResult:
    case_id: str
    task_kind: str
    objective: str
    ok: bool
    transport_status: str
    latency_ms: int
    attempts: int
    input_tokens: int | None
    output_tokens: int | None
    cost: float | None
    currency: str | None
    schema_valid: bool
    correct: bool
    false_positive: bool
    false_negative: bool
    uncertain: bool
    observed: dict
    expected: dict
    notes: list[str]
    provenance: dict
    negative: bool = False
    # Phase 4C.1 separations: extraction vs deterministic comparison vs verdict.
    deterministic_outcome: str | None = None
    disagreement_status: str | None = None
    comparison_correct: bool | None = None
    extraction_correct: bool | None = None
    false_consistency: bool = False
    false_conflict: bool = False

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "task_kind": self.task_kind,
            "objective": self.objective,
            "ok": self.ok,
            "transport_status": self.transport_status,
            "latency_ms": self.latency_ms,
            "attempts": self.attempts,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost": self.cost,
            "currency": self.currency,
            "schema_valid": self.schema_valid,
            "correct": self.correct,
            "false_positive": self.false_positive,
            "false_negative": self.false_negative,
            "uncertain": self.uncertain,
            "observed": self.observed,
            "expected": self.expected,
            "notes": self.notes,
            "provenance": self.provenance,
            "negative": self.negative,
            "deterministic_outcome": self.deterministic_outcome,
            "disagreement_status": self.disagreement_status,
            "comparison_correct": self.comparison_correct,
            "extraction_correct": self.extraction_correct,
            "false_consistency": self.false_consistency,
            "false_conflict": self.false_conflict,
        }


@dataclass
class BenchmarkReport:
    mode: str
    provider: str
    model: str
    model_version: str | None
    reasoning_effort: str | None
    image_detail: str | None
    started_at: str
    duration_s: float
    budget: dict
    max_requests: int
    requests: int
    results: list[BenchmarkResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # Phase 5J.1: the effective model settings that will actually be serialized
    # onto the request body (model, max_tokens, thinking, json_mode, retries,
    # image detail). Read back from the provider object, never from constants, so
    # a configuration drift (e.g. a benchmark default overriding the provider's
    # output budget) is recorded rather than hidden.
    effective_settings: dict = field(default_factory=dict)

    def metrics(self) -> dict:
        per_kind: dict[str, dict] = {}
        totals = {
            "cases": len(self.results),
            "requests": self.requests,
            "ok": 0,
            "schema_valid": 0,
            "correct": 0,
            "false_positive": 0,
            "false_negative": 0,
            "uncertain": 0,
            "comparison_evaluated": 0,
            "comparison_correct": 0,
            "extraction_evaluated": 0,
            "extraction_correct": 0,
            "false_consistency": 0,
            "false_conflict": 0,
            "verdict_conflicts": 0,
            "verdict_unsupported": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost": 0.0,
            "latency_ms_total": 0,
        }
        kind_keys = (
            "cases", "ok", "schema_valid", "correct", "false_positive",
            "false_negative", "uncertain", "comparison_evaluated",
            "comparison_correct", "extraction_evaluated", "extraction_correct",
            "false_consistency", "false_conflict", "verdict_conflicts",
            "verdict_unsupported",
        )
        for r in self.results:
            k = per_kind.setdefault(r.task_kind, {key: 0 for key in kind_keys})
            for key in ("ok", "schema_valid", "correct", "false_positive",
                        "false_negative", "uncertain"):
                if getattr(r, key):
                    totals[key] += 1
                    k[key] += 1
            if r.comparison_correct is not None:
                totals["comparison_evaluated"] += 1
                k["comparison_evaluated"] += 1
                if r.comparison_correct:
                    totals["comparison_correct"] += 1
                    k["comparison_correct"] += 1
            if r.extraction_correct is not None:
                totals["extraction_evaluated"] += 1
                k["extraction_evaluated"] += 1
                if r.extraction_correct:
                    totals["extraction_correct"] += 1
                    k["extraction_correct"] += 1
            if r.false_consistency:
                totals["false_consistency"] += 1
                k["false_consistency"] += 1
            if r.false_conflict:
                totals["false_conflict"] += 1
                k["false_conflict"] += 1
            if r.disagreement_status == DISAGREE_MODEL_VS_EVIDENCE:
                totals["verdict_conflicts"] += 1
                k["verdict_conflicts"] += 1
            if r.disagreement_status == DISAGREE_UNSUPPORTED:
                totals["verdict_unsupported"] += 1
                k["verdict_unsupported"] += 1
            k["cases"] += 1
            totals["input_tokens"] += r.input_tokens or 0
            totals["output_tokens"] += r.output_tokens or 0
            totals["cost"] += r.cost or 0.0
            totals["latency_ms_total"] += r.latency_ms
        n = totals["cases"] or 1
        totals["cost"] = round(totals["cost"], 9)
        totals["correct_rate"] = round(totals["correct"] / n, 4)
        totals["schema_valid_rate"] = round(totals["schema_valid"] / n, 4)
        totals["comparison_correct_rate"] = (
            round(totals["comparison_correct"] / totals["comparison_evaluated"], 4)
            if totals["comparison_evaluated"] else None
        )
        totals["extraction_correct_rate"] = (
            round(totals["extraction_correct"] / totals["extraction_evaluated"], 4)
            if totals["extraction_evaluated"] else None
        )
        totals["mean_latency_ms"] = int(totals["latency_ms_total"] / n)
        return {"totals": totals, "per_task_kind": per_kind}

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "provider": self.provider,
            "model": self.model,
            "model_version": self.model_version,
            "reasoning_effort": self.reasoning_effort,
            "image_detail": self.image_detail,
            "started_at": self.started_at,
            "duration_s": self.duration_s,
            "budget": self.budget,
            "max_requests": self.max_requests,
            "requests": self.requests,
            "effective_settings": self.effective_settings,
            "metrics": self.metrics(),
            "results": [r.to_dict() for r in self.results],
            "notes": self.notes,
            "disclaimer": (
                "Benchmark results are stored separately from production findings. "
                "A 'correct' score means the model matched a source-backed ground "
                "truth; it is not an independent engineering certification. Live "
                "costs are estimate-backed unless the provider reported usage."
            ),
        }


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def _norm_set(values) -> set[str]:
    out: set[str] = set()
    for v in values or []:
        n = norm_identifier(v)
        if n:
            out.add(n)
    return out


def _score_marker(case: BenchmarkCase, outcome, obj: dict) -> tuple[bool, bool, bool, bool, dict, list[str]]:
    observed_ids = set()
    observed_markers = set()
    for o in outcome.observations:
        if o.target_identifier:
            observed_ids.add(norm_identifier(o.target_identifier))
    for s in outcome.symbols:
        if s.label:
            observed_markers.add(str(s.label).strip())
    expected_ids = _norm_set(case.expected.get("identifiers"))
    expected_markers = {str(x).strip() for x in case.expected.get("markers", [])}
    allowed = _norm_set(case.allowed_identifiers)
    fabricated = {
        i for i in (observed_ids - expected_ids - allowed) if i
    }
    missed = expected_ids - observed_ids
    marker_missed = expected_markers - observed_markers
    correct = not fabricated and not missed
    if expected_markers:
        correct = correct and not marker_missed
    false_positive = bool(fabricated)
    false_negative = bool(missed) or bool(marker_missed)
    uncertain = False
    observed = {"identifiers": sorted(observed_ids), "markers": sorted(observed_markers)}
    notes: list[str] = []
    if fabricated:
        notes.append(f"fabricated/unsupported identifiers: {sorted(fabricated)}")
    if missed:
        notes.append(f"missed identifiers: {sorted(missed)}")
    if marker_missed:
        notes.append(f"missed markers: {sorted(marker_missed)}")
    return correct, false_positive, false_negative, uncertain, observed, notes


def _score_verification(case: BenchmarkCase, assessment) -> tuple[bool, bool, bool, bool, dict, list[str]]:
    expected = case.expected.get("assessment")
    observed_outcome = assessment.assessment
    correct = observed_outcome == expected
    false_positive = (
        observed_outcome == ASSESS_CORROBORATED and expected != ASSESS_CORROBORATED
    )
    false_negative = expected == ASSESS_CORROBORATED and observed_outcome != ASSESS_CORROBORATED
    uncertain = observed_outcome in (ASSESS_INSUFFICIENT, ASSESS_UNABLE) and expected not in (
        ASSESS_INSUFFICIENT, ASSESS_UNABLE,
    )
    observed = {"assessment": observed_outcome, "confidence": assessment.confidence,
                "both_sides_examined": assessment.both_sides_examined}
    notes = list(assessment.validation_note.split("; ")) if assessment.validation_note else []
    return correct, false_positive, false_negative, uncertain, observed, notes


def _score_comparison(case: BenchmarkCase, cmp) -> tuple[bool, bool, bool, bool, dict, list[str]]:
    expected = case.expected.get("outcome")
    observed_outcome = cmp.outcome
    correct = observed_outcome == expected
    false_positive = observed_outcome == CMP_CONTRADICTION and expected != CMP_CONTRADICTION
    false_negative = expected == CMP_CONTRADICTION and observed_outcome != CMP_CONTRADICTION
    uncertain = observed_outcome == CMP_INSUFFICIENT and expected not in (CMP_INSUFFICIENT,)
    observed = {"outcome": observed_outcome, "confidence": cmp.confidence,
                "both_sides_examined": cmp.both_sides_examined,
                "source_value": cmp.source_value, "target_value": cmp.target_value}
    notes = list(cmp.validation_note.split("; ")) if cmp.validation_note else []
    return correct, false_positive, false_negative, uncertain, observed, notes


def _score_discovery(case: BenchmarkCase, outcome, obj: dict) -> tuple[bool, bool, bool, bool, dict, list[str]]:
    observed_targets = set()
    observed_cats = set()
    for pot in outcome.potential:
        if pot.target_identifier:
            observed_targets.add(norm_identifier(pot.target_identifier))
        observed_cats.add(pot.category)
    expected_targets = _norm_set(case.expected.get("target_identifiers"))
    expected_cats = set(case.expected.get("categories", []))
    allowed = _norm_set(case.allowed_identifiers)
    fabricated = {i for i in (observed_targets - expected_targets - allowed) if i}
    missed = expected_targets - observed_targets
    cat_missed = expected_cats - observed_cats
    correct = not fabricated and not missed and not cat_missed
    false_positive = bool(fabricated)
    false_negative = bool(missed)
    uncertain = False
    observed = {"target_identifiers": sorted(observed_targets), "categories": sorted(observed_cats)}
    notes: list[str] = []
    if fabricated:
        notes.append(f"fabricated identifiers: {sorted(fabricated)}")
    if missed:
        notes.append(f"missed targets: {sorted(missed)}")
    if cat_missed:
        notes.append(f"missed categories: {sorted(cat_missed)}")
    return correct, false_positive, false_negative, uncertain, observed, notes


def structured_pair(case: BenchmarkCase):
    """Build the (source, target, comparison_type) triple for a structured case."""
    data = case.observations or {}
    ctype = data.get("comparison_type") or case.expected.get("comparison_type")
    source = StructuredObservation.from_dict(data.get("source") or {})
    target = StructuredObservation.from_dict(data.get("target") or {})
    if not source.comparison_type:
        source.comparison_type = ctype
    if not target.comparison_type:
        target.comparison_type = ctype
    return source, target, ctype


def score_structured_comparison(case: BenchmarkCase, cmp) -> dict:
    """Deterministic comparison + verdict cross-check, scored independently.

    Extraction accuracy (did the model read the two values correctly?) is kept
    separate from comparison accuracy (did the deterministic layer reach the
    labelled outcome?) and verdict accuracy (does the model verdict agree with
    the evidence?).
    """
    source, target, ctype = structured_pair(case)
    det = compare_observations(source, target, comparison_type=ctype)
    cross = cross_check_verdict(
        cmp.outcome, det, both_sides_examined=cmp.both_sides_examined
    )
    exp_det = case.expected.get("deterministic_outcome")
    exp_dis = case.expected.get("disagreement")
    comparison_correct = (det.outcome == exp_det) if exp_det else None
    disagreement_correct = (cross.status == exp_dis) if exp_dis else None
    false_consistency = cmp.outcome == CMP_CONSISTENT and det.outcome == DCMP_DIFFERENT
    false_conflict = (
        cmp.outcome == CMP_CONTRADICTION
        and det.outcome in (DCMP_EQUAL, DCMP_NOT_COMPARABLE, DCMP_INSUFFICIENT)
    )
    extraction_correct = None
    if case.expected.get("check_extraction"):
        extraction_correct = (
            norm_identifier(cmp.source_value or "") == norm_identifier(source.observed_label)
            and norm_identifier(cmp.target_value or "") == norm_identifier(target.observed_label)
        )
    correct = bool(disagreement_correct)
    if comparison_correct is not None:
        correct = correct and comparison_correct
    uncertain = (
        cross.status == DISAGREE_NOT_CROSS_CHECKED
        and exp_dis != DISAGREE_NOT_CROSS_CHECKED
    )
    observed = {
        "model_outcome": cmp.outcome,
        "deterministic_outcome": det.outcome,
        "disagreement_status": cross.status,
        "deterministic_reason": det.reason,
        "comparison_type": ctype,
        "source_value": cmp.source_value,
        "target_value": cmp.target_value,
        "both_sides_examined": cmp.both_sides_examined,
        "expected_deterministic_outcome": exp_det,
        "expected_disagreement": exp_dis,
    }
    notes = [det.reason]
    if cross.conflicting:
        notes.append(cross.note)
    if extraction_correct is False:
        notes.append("extraction mismatch: model values do not match the observed labels")
    return {
        "correct": correct,
        # Model errors for a comparison are reported through the dedicated
        # false_consistency / false_conflict counters, not the extraction-oriented
        # false_positive/false_negative totals.
        "false_positive": False,
        "false_negative": False,
        "uncertain": uncertain,
        "observed": observed,
        "notes": notes,
        "deterministic_outcome": det.outcome,
        "disagreement_status": cross.status,
        "comparison_correct": comparison_correct,
        "extraction_correct": extraction_correct,
        "false_consistency": false_consistency,
        "false_conflict": false_conflict,
    }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def _ctx_for_case(case: BenchmarkCase) -> ValidationContext:
    return ValidationContext(
        page_uid=case.case_id,
        known_identifiers=_norm_set(case.allowed_identifiers) | _norm_set(case.expected.get("identifiers")),
        allowed_identifiers=_norm_set(case.expected.get("identifiers")),
    )


def run_case(
    case: BenchmarkCase,
    provider: VisualModelProvider,
    *,
    raw_recorder=None,
) -> BenchmarkResult:
    # Ground-truth leakage guard: never send a request whose prompt contains the
    # answer it is supposed to be testing.
    audit_case_no_leak(case)
    request = case.to_request()
    t0 = time.perf_counter()
    response = provider.analyze(request)
    if raw_recorder is not None:
        # Phase 5I: optional raw-response retention for offline replay. Purely
        # additive; a recorder never influences scoring.
        raw_recorder(request, response)
    latency = int((time.perf_counter() - t0) * 1000) or response.latency_ms
    usage: VisionUsage = response.usage
    notes: list[str] = []
    observed: dict = {}
    correct = schema_valid = fp = fn = uncertain = False
    det_outcome = disagreement_status = comparison_correct = extraction_correct = None
    false_consistency = false_conflict = False

    if not response.ok:
        notes.append(f"transport {response.transport_status}: {response.error}")
    elif response.truncated:
        # Truncated output is never a complete analysis: record it and score it
        # as not-correct rather than partly parsing an incomplete payload.
        notes.append(
            "provider output truncated (finish_reason=length); response marked incomplete"
        )
        observed["truncated"] = True
    else:
        try:
            obj = extract_json(response.text)
        except Exception as exc:  # SchemaError
            obj = None
            notes.append(f"invalid JSON: {exc}")
        if isinstance(obj, dict):
            schema_valid = True
            if case.task_kind == BENCH_MARKER:
                outcome = validate_discovery(obj, _ctx_for_case(case))
                correct, fp, fn, uncertain, observed, extra = _score_marker(case, outcome, obj)
            elif case.task_kind == BENCH_VERIFY:
                assessment = validate_verification(
                    obj, both_sides_available=bool(case.expected.get("both_sides_available", True))
                )
                correct, fp, fn, uncertain, observed, extra = _score_verification(case, assessment)
            elif case.task_kind == BENCH_COMPARE:
                cmp = validate_comparison(
                    obj, both_sides_available=bool(case.expected.get("both_sides_available", True))
                )
                if case.observations is not None:
                    scoring = score_structured_comparison(case, cmp)
                    correct = scoring["correct"]
                    fp = scoring["false_positive"]
                    fn = scoring["false_negative"]
                    uncertain = scoring["uncertain"]
                    observed = scoring["observed"]
                    extra = scoring["notes"]
                    det_outcome = scoring["deterministic_outcome"]
                    disagreement_status = scoring["disagreement_status"]
                    comparison_correct = scoring["comparison_correct"]
                    extraction_correct = scoring["extraction_correct"]
                    false_consistency = scoring["false_consistency"]
                    false_conflict = scoring["false_conflict"]
                else:
                    correct, fp, fn, uncertain, observed, extra = _score_comparison(case, cmp)
            else:
                outcome = validate_discovery(obj, _ctx_for_case(case))
                correct, fp, fn, uncertain, observed, extra = _score_discovery(case, outcome, obj)
            notes.extend(extra)
            observed["validation_errors"] = outcome.errors if case.task_kind in (
                BENCH_MARKER, BENCH_DISCOVERY) else []
        elif obj is not None:
            notes.append("response was not a JSON object")

    return BenchmarkResult(
        case_id=case.case_id, task_kind=case.task_kind, objective=case.objective,
        ok=response.ok, transport_status=response.transport_status, latency_ms=latency,
        attempts=response.attempts, input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens, cost=usage.cost_estimate,
        currency=usage.currency, schema_valid=schema_valid, correct=correct,
        false_positive=fp, false_negative=fn, uncertain=uncertain, observed=observed,
        expected=case.expected, notes=notes, provenance=case.provenance,
        negative=case.negative, deterministic_outcome=det_outcome,
        disagreement_status=disagreement_status, comparison_correct=comparison_correct,
        extraction_correct=extraction_correct, false_consistency=false_consistency,
        false_conflict=false_conflict,
    )


def run_benchmark(
    cases: list[BenchmarkCase],
    provider: VisualModelProvider,
    *,
    mode: str,
    vision_config: VisionConfig | None = None,
    max_requests: int | None = None,
    max_cost: float = DEFAULT_MAX_COST,
    raw_recorder=None,
) -> BenchmarkReport:
    """Run the bounded benchmark. Stops at ``max_requests`` or ``max_cost``.

    ``max_requests=None`` means "no programmatic cap" (an offline scripted run
    costs nothing); the CLI still applies the explicit ``--max-requests`` bound
    for live, paid runs.
    """
    # Integrity gate: audit EVERY case before any request is made, so a leaking
    # case cannot run even if it falls beyond the request cap.
    for case in cases:
        audit_case_no_leak(case)
    cfg = vision_config or VisionConfig()
    caps = provider.capabilities()
    started = time.perf_counter()
    report = BenchmarkReport(
        mode=mode, provider=provider.kind, model=provider.model or "",
        model_version=provider.model_version, reasoning_effort=cfg.reasoning_effort,
        image_detail=cfg.image_detail,
        started_at=datetime.now(timezone.utc).isoformat(),
        duration_s=0.0,
        budget={"max_requests": max_requests, "max_cost": max_cost,
                "currency": caps.currency or "USD"},
        max_requests=max_requests, requests=0,
    )
    report.effective_settings = effective_model_settings(provider)
    spent = 0.0
    for case in cases:
        if max_requests is not None and report.requests >= max_requests:
            report.notes.append(f"stopped at request cap ({max_requests}); remaining cases deferred")
            break
        if spent >= max_cost:
            report.notes.append(f"stopped at cost ceiling ({max_cost}); remaining cases deferred")
            break
        result = run_case(case, provider, raw_recorder=raw_recorder)
        report.results.append(result)
        report.requests += 1
        spent += result.cost or 0.0
    report.duration_s = round(time.perf_counter() - started, 3)
    report.notes.append(f"estimated spend: {round(spent, 6)} {caps.currency or 'USD'}")
    return report


def export_report(report: BenchmarkReport, path) -> str:
    from pathlib import Path

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return str(p)


__all__ = [
    "BENCH_MARKER",
    "BENCH_VERIFY",
    "BENCH_COMPARE",
    "BENCH_DISCOVERY",
    "BENCH_TASK_KINDS",
    "BenchmarkLeakError",
    "answer_leak_terms",
    "audit_case_no_leak",
    "BenchmarkCase",
    "BenchmarkResult",
    "BenchmarkReport",
    "run_case",
    "run_benchmark",
    "export_report",
    "structured_pair",
    "score_structured_comparison",
]
