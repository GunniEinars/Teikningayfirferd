"""V2 Phase 6 — intelligent workload-planning validations.

Complements the Phase 5 amplification suite with the Phase 6 integration
properties: no arbitrary per-drawing ceiling, no equivalent provider work across
specialists, no recursive self-reproduction, and provider telemetry that is
observable but does **not** determine engineering coverage.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from bim_engine.orchestrator import (
    PlanRound,
    orchestrate,
    plan_follow_ups_v3,
    planning_circuit_breaker,
)
from bim_engine.v2_durable import V2DurableRun
from bim_engine.v2_provider_boundary import plan_provider_dispatch
from bim_engine.v2_provider_integration import dispatch_provider_requests
from bim_engine.vision import ImageInput, ScriptedVisionProvider
from bim_engine.visual_schema import ValidationContext

from tests._pdf_fixture import blank_pdf, run_pdf_run


@dataclass
class _FU:
    question_id: str
    region_key: str
    origin: str
    necessary: bool


class _FakeExecution:
    snapshot_id = "snap"
    questions = (
        {"question_id": "q-a", "status": "open", "page_uid": "page-1"},
        {"question_id": "q-b", "status": "open", "page_uid": "page-1"},
    )
    follow_up = (
        _FU("q-a", "page-1|subject", "native_evidence_incomplete", True),
        _FU("q-b", "page-1|subject", "dimension_unresolved", True),
    )


def test_two_specialists_cannot_authorize_equivalent_provider_work():
    report = plan_provider_dispatch(_FakeExecution(), _NullConfig())
    # Two necessary questions about the same region yield exactly one intent.
    assert len(report.plans) == 1
    assert report.plans[0].region_key == "page-1|subject"


class _NullConfig:
    authorized = False
    max_output_tokens = None
    thinking = None
    reasoning_effort = None

    def provenance(self):
        return {"provider": "scripted", "model": "mock"}


def test_dense_unreadability_is_not_suppressed_by_any_ceiling(tmp_path, ):
    """Twelve genuinely unreadable sheets => twelve necessary reads (no cap)."""
    root = tmp_path / "dense_unreadable"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {f"scan-{i}.pdf": (lambda p: blank_pdf(p)) for i in range(12)}
    db, _cfg, run_id, _mapping = run_pdf_run(root, pdfs)
    execution = orchestrate(db, run_id)
    necessary = [f for f in execution.follow_up if f.necessary]
    assert len(necessary) == 12
    assert execution.suspended is False


def test_satisfied_questions_are_not_reopened_or_invented(tmp_path):
    """A repeat run invents no question and changes no question status."""
    root = tmp_path / "closed"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {"scan.pdf": (lambda p: blank_pdf(p))}
    db, _cfg, run_id, _mapping = run_pdf_run(root, pdfs)
    first = orchestrate(db, run_id)
    second = orchestrate(db, run_id)
    assert first.content_fingerprint() == second.content_fingerprint()
    first_state = {q["question_id"]: q["status"] for q in first.questions}
    second_state = {q["question_id"]: q["status"] for q in second.questions}
    assert first_state == second_state
    # No question is invented on the repeat run.
    assert set(first_state) == set(second_state)
    # A second dispatch of an already-satisfied question is never authorized.
    necessary = [f for f in second.follow_up if f.necessary]
    assert necessary == [f for f in first.follow_up if f.necessary]


def test_provider_telemetry_is_observable_but_does_not_determine_coverage(tmp_path):
    root = tmp_path / "telemetry"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {"scan.pdf": (lambda p: blank_pdf(p))}
    db, _cfg, run_id, _mapping = run_pdf_run(root, pdfs)
    execution = orchestrate(db, run_id)

    provider = ScriptedVisionProvider(
        responses={
            "native_evidence_incomplete": json.dumps(
                {"observations": [{
                    "observation_type": "visible_text",
                    "text_seen": "7500",
                    "evidence_text": "7500 mm malikvardi",
                }]}
            )
        },
        authorized=True,
    )
    durable = V2DurableRun(db, run_id)
    durable.plan(
        plan_digest=execution.plan_digest, snapshot_id=execution.snapshot_id,
        orchestrator_version=execution.orchestrator_version, requirements=[],
    )
    necessary = [f for f in execution.follow_up if f.necessary]
    question_page = {
        str(q.get("question_id")): q.get("page_uid") for q in execution.questions
    }
    page_by_region = {f.region_key: question_page.get(f.question_id) for f in necessary}
    report = dispatch_provider_requests(
        execution, provider, provider=provider, durable=durable,
        contexts={p or "": ValidationContext(page_uid=p or "") for p in page_by_region.values()},
        images={f.region_key: [ImageInput(
            media_type="image/png", data=b"x", label=f.region_key,
            page_uid=page_by_region[f.region_key] or f.region_key,
        )] for f in necessary},
        page_by_region=page_by_region,
    )
    # The telemetry is exact and observable...
    assert report.dispatched == 1
    assert report.provider_requests == 1
    assert report.live is False
    # ...and it is recorded durably as a satisfied provider requirement.
    coverage = durable.coverage()
    assert any(c["status"] == "completed" and c["satisfied"] for c in coverage)
    # ...but the orchestrator's engineering analysis is a pure function of the
    # canonical evidence, unaffected by the provider telemetry.
    again = orchestrate(db, run_id)
    assert again.content_fingerprint() == execution.content_fingerprint()


def test_region_deduplication_prevents_recursive_self_reproduction(tmp_path):
    """A region already investigated in a prior round is not re-authorized."""
    root = tmp_path / "recurse"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {"scan.pdf": (lambda p: blank_pdf(p))}
    db, _cfg, run_id, _mapping = run_pdf_run(root, pdfs)
    execution = orchestrate(db, run_id)
    from bim_engine.drawing_model import build_collection_model

    collection = build_collection_model(db, run_id)
    first = plan_follow_ups_v3(db, collection, execution.questions)
    regions = tuple(f.region_key for f in first if f.necessary)
    assert regions
    second = plan_follow_ups_v3(
        db, collection, execution.questions, prior_region_keys=regions
    )
    assert all(not f.necessary for f in second if f.region_key in regions)


# ---------------------------------------------------------------------------
# Regression (final acceptance review): non-progressing expansion cannot be
# masked as "progress" by model-produced evidence, a stale resolved id or a
# constant small expansion.
# ---------------------------------------------------------------------------


def test_model_produced_evidence_does_not_count_as_progress():
    """A crop's own model observations must not manufacture progress: only
    new *trusted* (non-model) evidence counts (Phase 6 final review D1)."""
    from bim_engine.evidence_envelope import PRODUCER_MODEL
    from bim_engine.orchestrator import _evidence_delta

    class _P:
        def __init__(self, kind):
            self.kind = kind

    class _E:
        def __init__(self, kind):
            self.producer = _P(kind)

    index = {
        "native-1": _E("deterministic"),
        "native-2": _E("deterministic"),
        "model-1": _E(PRODUCER_MODEL),
    }
    assert _evidence_delta(index, None) == 0    # first round: no prior
    assert _evidence_delta(index, []) == 2      # only the two native keys
    assert _evidence_delta(index, ["native-1"]) == 1
    assert _evidence_delta(index, ["native-1", "native-2"]) == 0
    # A new model-only key alone adds nothing.
    assert _evidence_delta({"model-only": _E(PRODUCER_MODEL)}, []) == 0


def test_trusted_new_evidence_still_counts_as_progress():
    """The established policy is preserved: genuinely new trusted evidence is
    still treated as progress (only model-produced keys are excluded)."""
    verdict = planning_circuit_breaker(
        [
            PlanRound(0, necessary_question_ids=("a", "b")),
            PlanRound(1, necessary_question_ids=("c", "d", "e", "f"), evidence_new=5),
        ]
    )
    assert verdict.triggered is False


def test_constant_small_non_progressing_expansion_is_detected():
    """A constant 1-2 new inspections per round with no net progress is still
    non-progressing (no ``min_new`` blind spot)."""
    verdict = planning_circuit_breaker(
        [PlanRound(i, necessary_question_ids=(f"q{i}a", f"q{i}b")) for i in range(5)]
    )
    assert verdict.triggered is True


def test_a_stale_resolved_id_does_not_disable_non_progress_detection():
    """A resolved id that lingers in the cumulative population must not keep
    marking every round as progress."""
    verdict = planning_circuit_breaker(
        [
            PlanRound(0, necessary_question_ids=("a1",), resolved_question_ids=("stale",)),
            PlanRound(1, necessary_question_ids=("b1", "b2"), resolved_question_ids=("stale",)),
            PlanRound(2, necessary_question_ids=("c1", "c2", "c3", "c4"),
                      resolved_question_ids=("stale",)),
        ]
    )
    assert verdict.triggered is True


def test_genuine_net_progress_still_does_not_trip_the_breaker():
    """The tightening must not suppress a collection that genuinely shrinks its
    unresolved set each round."""
    verdict = planning_circuit_breaker(
        [
            PlanRound(0, necessary_question_ids=("q1", "q2")),
            PlanRound(1, necessary_question_ids=("q3",),
                      resolved_question_ids=("q1", "q2")),
            PlanRound(2, necessary_question_ids=("q4",),
                      resolved_question_ids=("q3",)),
        ]
    )
    assert verdict.triggered is False
