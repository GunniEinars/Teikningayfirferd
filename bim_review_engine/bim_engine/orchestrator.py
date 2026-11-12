"""V2 Phase 4 — the authoritative deterministic engineering orchestrator.

This module turns the separately verified Phase 1–3 V2 capabilities into one
coordinated engineering-analysis workflow. It is the *runtime* of component #4
(Deterministic Orchestrator) and the synthesis/coverage parts of component #8 of
``ARCHITECTURE_V2.md`` §E.1, built **inside** the existing engine/controller
architecture:

* one :class:`~bim_engine.specialist_planning.SpecialistPlan` (the Phase 3
  decision record) is the input;
* one immutable, versioned :class:`EvidenceSnapshot` pins the canonical evidence
  every specialist reads, so no specialist can make a decision from inconsistent
  data and a mid-flight source revision fails closed;
* a **bounded** executor runs genuinely independent specialists concurrently and
  dependent specialists in the correct order, aggregating results
  deterministically regardless of completion order, isolating and surfacing worker
  failures, and never spawning unbounded or recursive work;
* a deterministic :func:`synthesize` stage combines compatible observations,
  preserves independent provenance, detects contradictory specialist conclusions,
  distinguishes extracted / interpreted / verified information, de-duplicates
  candidate findings, keeps every unresolved engineering question visible, tracks
  which requirements were fulfilled, names the evidence gaps, and produces
  human-reviewable *candidates* — never a confirmed defect;
* :func:`plan_follow_ups_v3` implements the evidence-driven follow-up policy V3
  (question identity, source/target references, existing evidence, explicit
  missing information, a defensible reason, prior-investigation evidence, a
  testable resolution condition, and the coverage effect) and prevents the DEMO21
  amplification classes;
* :func:`planning_circuit_breaker` is a deterministic planning circuit breaker for
  abnormal non-progressing expansion: it flags/suspends suspected runaway
  planning and preserves the coverage gap — it never declares the review complete.

Design boundaries (kept explicit, from ``ARCHITECTURE_V2.md`` §F/§I/§J):

* **Off by default.** :data:`V2_ORCHESTRATOR_ENABLED` is ``False`` and no
  production path (CLI / bridge / scheduler / controller) imports this module.
* **No second pipeline, queue, scheduler, provider gate or worker pool.** The
  bounded executor runs *in-process* deterministic code over the already-built
  canonical evidence; it never re-extracts a page, never queues a visual task and
  never calls a model. :func:`orchestrate` dispatches **zero** provider requests.
* **No writes.** Nothing here persists; the whole workflow is a pure read-only
  decision record. The single scheduler/DB/consent gate/human-review path is
  untouched.
* **Determinism.** For the same database the workflow yields a byte-identical
  content fingerprint at 1, 2 or 4 workers.
* **Human-only conclusions.** Synthesis ranks, links, merges and raises questions;
  it never deletes or rewrites a persisted candidate and never raises an evidence
  level (the frozen confirmation matrix in ``evidence_envelope`` still governs).
"""

from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping, Sequence

from .constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_VERIFIED_FACT,
)
from .cross_drawing import build_cross_drawing_graph
from .drawing_model import CollectionModel, build_collection_model
from .evidence_envelope import (
    COVERAGE_COMPLETE,
    PRODUCER_MODEL,
    QUESTION_OPEN,
    QUESTION_RESOLVED,
    EvidenceEnvelope,
)
from .index_store import stable_hash
from .native_evidence import extraction_completeness
from .orchestration import (
    AnalysisRequirement,
    CoverageStatus,
    EvidenceAvailability,
    FollowUpDecision,
    OrchestrationPlan,
    SpecialistResult,
    assemble_plan,
    resolve_requirements,
    shared_evidence_use,
)
from .specialist_planning import (
    EVIDENCE_GAP_ORIGIN,
    STATUS_BLOCKED,
    STATUS_COMPLETED,
    STATUS_INSUFFICIENT,
    STATUS_SKIPPED,
    SpecialistPlan,
    build_shared_analysis,
    comparison_connected_pairs,
    _evidence_refs as _avail_refs,
    coverage_report,
    execute_single_requirement,
    plan_specialist_work,
    propose_follow_up,
)
from .storage import Database
from .v2_engineering_policy import (
    ADDITIONAL_EVIDENCE_ORIGIN,
    additional_evidence_question,
    classify_candidate_evidence,
)
from .v2_question_coverage import (
    QuestionCoverageLedger,
    build_question_coverage_ledger,
)

# A behavioural change to the orchestrator workflow is a new version.
ORCHESTRATOR_VERSION = "1.0.0"
SYNTHESIS_VERSION = "1.0.0"
EVIDENCE_SNAPSHOT_VERSION = "1.0.0"
# The evidence-driven follow-up necessity *policy* version (ARCHITECTURE_V2 §I.2).
FOLLOWUP_POLICY_V3 = "3.0.0"

# The Phase 4 workflow is off by default: it is imported only by the offline
# tests/benchmark and never by the live execution path.
V2_ORCHESTRATOR_ENABLED = False

# The bounded executor's status vocabulary (a superset of the Phase 3 statuses).
STATUS_ERROR = "error"
STATUS_CANCELLED = "cancelled"

# A truncated canonical projection is a genuine coverage gap that the Phase 3
# planner does not yet emit; the orchestrator resolves the coarse page-level
# readability limitation at its boundary by recording it (never by requesting a
# paid perception). It is a native/projection gap, not an evidence-gap read.
PROJECTION_TRUNCATED_ORIGIN = "native_projection_truncated"
# A page whose derived question set was truncated at the per-page bound: the
# surplus unresolved questions are not represented, so coverage must stay partial.
QUESTION_TRUNCATED_ORIGIN = "questions_truncated"
# A question the circuit breaker preserved as still-unresolved when planning was
# suspended; it must reach the coverage ledger so a suspended run is never complete.
PLANNING_SUSPENDED_ORIGIN = "planning_suspended"

__all__ = [
    "ORCHESTRATOR_VERSION",
    "SYNTHESIS_VERSION",
    "EVIDENCE_SNAPSHOT_VERSION",
    "FOLLOWUP_POLICY_V3",
    "V2_ORCHESTRATOR_ENABLED",
    "STATUS_ERROR",
    "STATUS_CANCELLED",
    "PROJECTION_TRUNCATED_ORIGIN",
    "SnapshotStaleError",
    "EvidenceSnapshot",
    "Wave",
    "SynthesizedCandidate",
    "SynthesisReport",
    "FollowUpProposalV3",
    "PlanRound",
    "CircuitBreakerVerdict",
    "OrchestratorExecution",
    "build_evidence_snapshot",
    "assert_snapshot_current",
    "dependency_waves",
    "execute_specialists",
    "synthesize",
    "plan_follow_ups_v3",
    "planning_circuit_breaker",
    "projection_truncation_questions",
    "question_truncation_questions",
    "round_from_plan",
    "run_from_plan",
    "orchestrate",
    "page_completeness_map",
    "benchmark_execution",
]


# ---------------------------------------------------------------------------
# Immutable, versioned evidence snapshot
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EvidenceSnapshot:
    """A frozen, versioned view of the canonical evidence a run's specialists read.

    It pins the evidence identity/generation keys, each page's source-content
    fingerprint and the resolved relationship pairs, so a specialist cannot decide
    from partially-updated state. A source-revision change is detected by
    :func:`assert_snapshot_current` (fail closed) rather than silently mixed.
    """

    run_id: str
    snapshot_version: str
    collection_digest: str
    envelopes: tuple[EvidenceEnvelope, ...]
    page_source_fingerprints: tuple[tuple[str, str], ...]
    resolved_pairs: tuple[tuple[str, str], ...]
    candidate_pairs: tuple[tuple[str, str], ...]
    question_ids: tuple[str, ...]

    def index(self) -> dict[str, EvidenceEnvelope]:
        """The ``identity_key -> envelope`` mapping (deterministic, de-duplicated)."""
        best: dict[str, EvidenceEnvelope] = {}
        rank = {
            EVID_VERIFIED_FACT: 3, EVID_AI_SUPPORTED_CANDIDATE: 2,
            "uncertain_observation": 1, "unsupported_claim": 0,
        }
        for env in self.envelopes:
            current = best.get(env.identity_key)
            if current is None:
                best[env.identity_key] = env
                continue
            new_key = (-rank.get(env.evidence_level, -1), env.producer.kind, env.generation_key)
            cur_key = (
                -rank.get(current.evidence_level, -1), current.producer.kind,
                current.generation_key,
            )
            if new_key < cur_key:
                best[env.identity_key] = env
        return best

    def model_evidence_keys(self) -> frozenset[str]:
        return frozenset(
            e.identity_key for e in self.envelopes if e.producer.kind == PRODUCER_MODEL
        )

    def fingerprint(self) -> str:
        return stable_hash(
            "evidence-snapshot", EVIDENCE_SNAPSHOT_VERSION, self.run_id,
            self.collection_digest,
            *(e.identity_key for e in self.envelopes),
            *(f"{p}={sha}" for p, sha in self.page_source_fingerprints),
            *(f"{a}~{b}" for a, b in self.resolved_pairs),
        )

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "snapshot_version": self.snapshot_version,
            "snapshot_id": self.fingerprint(),
            "collection_digest": self.collection_digest,
            "envelope_count": len(self.envelopes),
            "evidence_keys": sorted(e.identity_key for e in self.envelopes),
            "model_evidence_keys": sorted(self.model_evidence_keys()),
            "page_source_fingerprints": [
                list(p) for p in self.page_source_fingerprints
            ],
            "resolved_pairs": [list(p) for p in self.resolved_pairs],
            "candidate_pairs": [list(p) for p in self.candidate_pairs],
            "question_ids": list(self.question_ids),
        }


class SnapshotStaleError(RuntimeError):
    """Raised when the live evidence no longer matches the pinned snapshot."""


def build_evidence_snapshot(
    db: Database,
    run_id: str,
    *,
    collection: CollectionModel | None = None,
    graph: Any = None,
) -> EvidenceSnapshot:
    """Build the immutable evidence snapshot for a run (pure, read-only)."""
    collection = collection or build_collection_model(db, run_id)
    graph = graph or build_cross_drawing_graph(db, run_id)
    envelopes = collection.envelope_list()
    page_fps = tuple(
        sorted((d.page_uid, d.source_file_sha256) for d in collection.drawings)
    )
    resolved = tuple(sorted(tuple(sorted(p)) for p in graph.resolved_page_pairs()))
    candidates = tuple(tuple(sorted(p)) for p in graph.candidate_pairs())
    question_ids = tuple(
        sorted({q.question_id for d in collection.drawings for q in d.questions})
    )
    return EvidenceSnapshot(
        run_id=run_id,
        snapshot_version=EVIDENCE_SNAPSHOT_VERSION,
        collection_digest=collection.fingerprint(),
        envelopes=envelopes,
        page_source_fingerprints=page_fps,
        resolved_pairs=resolved,
        candidate_pairs=candidates,
        question_ids=question_ids,
    )


def assert_snapshot_current(
    snapshot: EvidenceSnapshot, collection: CollectionModel, *, graph: Any = None
) -> None:
    """Fail closed if the live canonical evidence changed since the snapshot.

    The collection fingerprint embeds every page's source-content hash, identity,
    markers, references, dimensions and observations, so a changed source
    revision (or a mutated projection) is detected before any specialist runs.
    When a live ``graph`` is supplied, the resolved/candidate relationship pairs
    are also compared, so a relationship-edge change after the snapshot fails
    closed too (the fingerprint does not cover the graph).
    """
    current = collection.fingerprint()
    if current != snapshot.collection_digest:
        raise SnapshotStaleError(
            "the canonical evidence changed after the snapshot was taken "
            f"(snapshot={snapshot.collection_digest[:12]} live={current[:12]}); "
            "refusing to analyse inconsistent evidence"
        )
    if graph is not None:
        live_resolved = tuple(
            sorted(tuple(sorted(p)) for p in graph.resolved_page_pairs())
        )
        if live_resolved != snapshot.resolved_pairs:
            raise SnapshotStaleError(
                "the resolved relationship graph changed after the snapshot was "
                "taken; refusing to analyse inconsistent evidence"
            )


# ---------------------------------------------------------------------------
# Bounded, dependency-ordered execution
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Wave:
    """One dependency level: every requirement in it has no unmet prerequisite."""

    index: int
    requirement_keys: tuple[str, ...]


def dependency_waves(
    requirements: Sequence[AnalysisRequirement],
    dependencies: Sequence[Any],
) -> tuple[Wave, ...]:
    """Group requirements into deterministic dependency levels.

    A requirement's level is ``0`` when it has no dependency and
    ``1 + max(dependency level)`` otherwise. Requirements in the same wave are
    genuinely independent, so they may run concurrently; a dependent requirement
    is always in a strictly later wave. Repeated requirement keys are collapsed
    (a requirement runs once). A dependency cycle (a contract bug) is broken into
    a deterministic ordering rather than looping; the affected dependents are
    then released fail-closed (``blocked``) by the executor, so no work is
    silently dropped.
    """
    deps_by = {d.task_dedupe_key: tuple(sorted(d.depends_on)) for d in dependencies}
    keys = sorted({r.dedupe_key() for r in requirements})
    key_set = set(keys)
    level: dict[str, int] = {}

    def compute(key: str, stack: set[str]) -> int:
        if key in level:
            return level[key]
        if key in stack:
            return 0  # cycle: break deterministically
        stack.add(key)
        value = 0
        for dep in deps_by.get(key, ()):
            if dep in key_set:
                value = max(value, compute(dep, stack) + 1)
        stack.discard(key)
        level[key] = value
        return value

    for key in keys:
        compute(key, set())
    by_level: dict[int, list[str]] = {}
    for key in keys:
        by_level.setdefault(level[key], []).append(key)
    return tuple(
        Wave(index=idx, requirement_keys=tuple(sorted(by_level[idx])))
        for idx in sorted(by_level)
    )


def _cancel_requested(cancel_event: Any) -> bool:
    """Thread-safe cancellation check for a possibly cooperative control.

    ``VisualController``'s ``AnalysisControl`` adapter is Event-shaped for the
    main thread, but its ``is_set`` may consult the run's durable SQLite ledger.
    A worker thread must use the adapter's explicit ``cancel_requested`` method
    (an underlying ``threading.Event`` only) so no SQLite connection is ever
    touched from a foreign thread. A plain Event has no such method and is
    itself thread-safe.
    """
    if cancel_event is None:
        return False
    check = getattr(cancel_event, "cancel_requested", None)
    if callable(check):
        return bool(check())
    return bool(cancel_event.is_set())


def _worker_db_path(db: Database) -> Path | None:
    """The file path a worker may safely open its own connection against.

    An in-memory database has no shareable file identity, so the concurrent
    path falls back to the caller's connection (only used by tests); production
    always runs against the canonical SQLite file.
    """
    path = getattr(db, "db_path", None)
    if path is None:
        return None
    text = str(path)
    if text == ":memory:" or text.startswith("file::memory:"):
        return None
    return Path(path)


def _run_one(
    key: str,
    *,
    db: Database,
    run_id: str,
    collection: CollectionModel,
    graph: Any,
    analysis: Any,
    by_key: Mapping[str, AnalysisRequirement],
    avail_by_req: Mapping[str, EvidenceAvailability],
    prior_contradictions: Sequence[Mapping[str, Any]],
    cancel_event: Any,
    default_unit: str | None = None,
):
    req = by_key[key]
    availability = avail_by_req[req.requirement_id]
    if _cancel_requested(cancel_event):
        return key, SpecialistResult(
            skill_id=req.skill_id or "",
            skill_version=req.skill_version or "",
            status=STATUS_CANCELLED,
            evidence_refs=_avail_refs(availability),
            error="cancelled before execution",
        ), ()
    try:
        outcome = execute_single_requirement(
            db,
            run_id=run_id,
            collection=collection,
            graph=graph,
            requirement=req,
            availability=availability,
            analysis=analysis,
            prior_contradictions=prior_contradictions,
            default_unit=default_unit,
        )
        return key, outcome.result, outcome.contradictions
    except Exception as exc:  # noqa: BLE001 - a worker failure is isolated, not fatal
        return key, SpecialistResult(
            skill_id=req.skill_id or "",
            skill_version=req.skill_version or "",
            status=STATUS_ERROR,
            evidence_refs=_avail_refs(availability),
            error=f"{type(exc).__name__}: {exc}",
        ), ()


def _run_one_worker(key: str, db_path: Path, **kwargs) -> tuple:
    """Execute one requirement with a connection owned by *this* thread.

    A SQLite connection is thread-affine. The concurrent orchestrator therefore
    opens a short-lived worker connection on the worker thread (the same
    ``Database.open_worker`` helper the V2 provider and visual workers use) and
    closes it there. The main-thread connection is never handed to a worker.
    """
    by_key = kwargs["by_key"]
    avail_by_req = kwargs["avail_by_req"]
    req = by_key[key]
    availability = avail_by_req[req.requirement_id]
    try:
        worker_db = Database.open_worker(db_path)
    except Exception as exc:  # noqa: BLE001 - isolate a connection failure per task
        return key, SpecialistResult(
            skill_id=req.skill_id or "",
            skill_version=req.skill_version or "",
            status=STATUS_ERROR,
            evidence_refs=_avail_refs(availability),
            error=f"worker connection failed: {type(exc).__name__}: {exc}",
        ), ()
    try:
        return _run_one(key, db=worker_db, **kwargs)
    finally:
        worker_db.close()


def _candidate_sort_key(candidate: Mapping[str, Any]) -> tuple:
    return (
        str(candidate.get("canonical_category") or candidate.get("category") or ""),
        str(candidate.get("source_page_uid") or ""),
        tuple(sorted(str(t) for t in (candidate.get("target_page_uids") or ()))),
        str(candidate.get("fingerprint") or ""),
        str(candidate.get("summary_is") or ""),
    )


def _contradiction_sort_key(contradiction: Mapping[str, Any]) -> tuple:
    return (
        str(contradiction.get("kind") or ""),
        str(contradiction.get("element_identifier") or ""),
        str(contradiction.get("direction") or ""),
        str((contradiction.get("source") or {}).get("page_uid") or ""),
        str((contradiction.get("target") or {}).get("page_uid") or ""),
        str(contradiction.get("candidate_id") or ""),
    )


def _availability_with_execution(
    plan: SpecialistPlan,
    availability: Sequence[EvidenceAvailability],
    result_by_key: Mapping[str, SpecialistResult],
) -> tuple[EvidenceAvailability, ...]:
    """Fold the execution outcome into requirement availability (fail closed).

    A requirement whose evidence was present but whose analysis did not run
    (error/blocked/cancelled, or a ``skipped`` *analysis* requirement) is reported
    unsatisfied, so a coverage scope can never claim to be complete when its work
    did not actually run. A satisfied evidence-gap requirement (no analysis skill)
    legitimately has no deterministic executor and stays satisfied.
    """
    by_id = {r.requirement_id: r for r in plan.requirements}
    out: list[EvidenceAvailability] = []
    for a in availability:
        req = by_id.get(a.requirement_id)
        if req is None or not a.satisfied:
            out.append(a)
            continue
        result = result_by_key.get(req.dedupe_key())
        # A ``skipped`` result for a requirement with **no** analysis skill means
        # the satisfied requirement needs no deterministic executor (e.g. an
        # evidence-gap requirement closed by a conclusive visual read); that is
        # NOT a failure. A genuine failure (error/blocked/cancelled) always
        # demotes a satisfied requirement; a ``skipped`` result for a requirement
        # that *does* carry an analysis skill means no deterministic executor ran
        # the analysis, so the requirement is NOT satisfied (Phase 6 review: a
        # missing mandatory analysis must never be reported as covered).
        did_not_run = result is not None and (
            result.status in (STATUS_ERROR, STATUS_CANCELLED, STATUS_BLOCKED)
            or (result.status == STATUS_SKIPPED and bool(req.skill_id))
        )
        if did_not_run:
            detail = f": {result.error}" if result.error else ""
            out.append(
                replace(
                    a,
                    satisfied=False,
                    new_work_required=True,
                    reason=(
                        "evidence was present but the analysis did not complete "
                        f"(status {result.status}){detail}"
                    ),
                )
            )
        else:
            out.append(a)
    return tuple(out)


def execute_specialists(
    db: Database,
    plan: SpecialistPlan,
    *,
    collection: CollectionModel | None = None,
    graph: Any = None,
    analysis: Any = None,
    availability: Sequence[EvidenceAvailability] | None = None,
    max_workers: int = 1,
    cancel_event: threading.Event | None = None,
    reuse: Mapping[str, tuple[SpecialistResult, Sequence[Mapping[str, Any]]]] | None = None,
) -> tuple[
    tuple[SpecialistResult, ...],
    tuple[Mapping[str, Any], ...],
    tuple[Wave, ...],
    dict[str, SpecialistResult],
    tuple[str, ...],
    dict[str, tuple[Mapping[str, Any], ...]],
]:
    """Execute the plan's specialists in deterministic dependency waves.

    Independent requirements in a wave run concurrently through a bounded
    thread pool; a dependent requirement is released only after its own
    prerequisites completed (a non-completed prerequisite releases the dependent
    ``blocked``, fail closed). Results are aggregated by requirement key and
    sorted, so the aggregation is identical regardless of completion order.

    ``reuse`` (Stage 4C-1) maps a requirement's dedupe key to an already committed
    :class:`SpecialistResult` plus its contradictions. A *completed* reused result
    is not executed again — a resume therefore does not repeat deterministic work
    that was already durably committed under the same plan/evidence identity. The
    caller is responsible for only passing results whose plan fingerprint matches
    the live plan; this function never infers that identity.

    Returns ``(results, contradictions, waves, result_by_key, reused_keys)``.
    """
    collection = collection or build_collection_model(db, plan.run_id)
    graph = graph or build_cross_drawing_graph(db, plan.run_id)
    from .skill_dimension import detect_default_unit

    # Resolve the drawing set's default unit once on the main thread: workers must
    # never touch the (thread-affine) SQLite connection.
    default_unit = detect_default_unit(db, plan.run_id)
    analysis = analysis or build_shared_analysis(
        collection,
        connected_pairs=comparison_connected_pairs(
            db, plan.run_id, collection, graph=graph
        ),
        default_unit=default_unit,
    )
    by_key = {r.dedupe_key(): r for r in plan.requirements}
    avail_seq = availability if availability is not None else plan.availability
    avail_by_req = {a.requirement_id: a for a in avail_seq}
    deps_by_key = {d.task_dedupe_key: d for d in plan.dependencies}
    waves = dependency_waves(plan.requirements, plan.dependencies)
    reuse = reuse or {}

    status_by_key: dict[str, str] = {}
    result_by_key: dict[str, SpecialistResult] = {}
    reused_keys: list[str] = []
    contradictions_by_key: dict[str, tuple[Mapping[str, Any], ...]] = {}
    contradictions: list[Mapping[str, Any]] = []
    bound = max(1, int(max_workers))
    worker_db_path = _worker_db_path(db)

    for wave in waves:
        # A Pause/Stop is observed here, on the thread that owns the caller's
        # SQLite connection, at a dependency-wave boundary. Worker threads never
        # call the cooperative adapter's ``is_set`` (which reads the ledger).
        if cancel_event is not None and cancel_event.is_set():
            # Release every not-yet-executed requirement (not merely the current
            # wave) as cancelled so the result count still matches the plan; the
            # caller's materialisation then sees an honest, complete cancelled
            # result set rather than missing rows.
            for key in [r.dedupe_key() for r in plan.requirements]:
                if key in status_by_key:
                    continue
                req = by_key[key]
                # Committed deterministic work is still reused at a pause/stop
                # boundary: the pause cancels *new* work, never durable success.
                reused = reuse.get(key)
                if reused is not None and _result_reusable(reused[0], req):
                    status_by_key[key] = reused[0].status
                    result_by_key[key] = reused[0]
                    contradictions_by_key[key] = tuple(reused[1])
                    contradictions.extend(reused[1])
                    reused_keys.append(key)
                    continue
                availability_row = avail_by_req[req.requirement_id]
                status_by_key[key] = STATUS_CANCELLED
                result_by_key[key] = SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_CANCELLED,
                    evidence_refs=_avail_refs(availability_row),
                    error="cancelled before execution",
                )
            break

        pending: list[str] = []
        outcomes: dict[str, tuple[SpecialistResult, tuple[Mapping[str, Any], ...]]] = {}
        for key in wave.requirement_keys:
            req = by_key[key]
            availability_row = avail_by_req[req.requirement_id]
            refs = _avail_refs(availability_row)
            dependency = deps_by_key.get(key)
            unmet = sorted(
                dep for dep in (dependency.depends_on if dependency else ())
                if status_by_key.get(dep) != STATUS_COMPLETED
            )
            if unmet:
                status_by_key[key] = STATUS_BLOCKED
                result_by_key[key] = SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_BLOCKED,
                    evidence_refs=refs,
                    error=(
                        "an execution dependency did not complete; released "
                        "fail-closed: " + ", ".join(unmet)
                    ),
                    detail={"unmet_dependencies": unmet},
                )
                continue
            if not availability_row.satisfied:
                status_by_key[key] = STATUS_INSUFFICIENT
                result_by_key[key] = SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_INSUFFICIENT,
                    evidence_refs=refs,
                    error=availability_row.reason,
                    questions=(
                        {
                            "kind": "missing_evidence",
                            "requirement_id": req.requirement_id,
                            "missing_kinds": list(availability_row.missing_kinds),
                            "reason": availability_row.reason,
                        },
                    ),
                    detail={"missing_kinds": list(availability_row.missing_kinds)},
                )
                continue
            reused = reuse.get(key)
            if reused is not None and _result_reusable(reused[0], req):
                outcomes[key] = (reused[0], tuple(reused[1]))
                reused_keys.append(key)
                continue
            pending.append(key)

        prior = tuple(contradictions)

        def _execute(key: str) -> tuple:
            kwargs = dict(
                run_id=plan.run_id, collection=collection, graph=graph,
                analysis=analysis, by_key=by_key, avail_by_req=avail_by_req,
                prior_contradictions=prior, cancel_event=cancel_event,
                default_unit=default_unit,
            )
            if bound > 1 and worker_db_path is not None:
                return _run_one_worker(key, worker_db_path, **kwargs)
            return _run_one(key, db=db, **kwargs)

        if bound == 1 or len(pending) <= 1:
            for key in pending:
                _k, result, contras = _execute(key)
                outcomes[_k] = (result, contras)
        else:
            with ThreadPoolExecutor(max_workers=min(bound, len(pending))) as pool:
                futures = [pool.submit(_execute, key) for key in pending]
                for future in futures:
                    _k, result, contras = future.result()
                    outcomes[_k] = (result, contras)
        # Aggregate in deterministic wave/key order (never completion order), so a
        # mix of reused and freshly executed requirements is order-independent.
        for key in wave.requirement_keys:
            outcome = outcomes.get(key)
            if outcome is None:
                continue
            result, contras = outcome
            status_by_key[key] = result.status
            result_by_key[key] = result
            contradictions_by_key[key] = tuple(contras)
            contradictions.extend(contras)

    results = tuple(result_by_key[k] for k in sorted(result_by_key))
    return (
        results, tuple(contradictions), waves, result_by_key,
        tuple(sorted(reused_keys)), contradictions_by_key,
    )


def _result_reusable(result: SpecialistResult, req: AnalysisRequirement) -> bool:
    """Whether a committed result may replace re-executing this requirement.

    Only genuine success is reusable: ``completed`` or a ``skipped`` result for a
    requirement with no analysis executor (a satisfied evidence gap). A failure,
    cancellation or insufficient result is re-executed so a changed execution
    environment can still make progress.
    """
    if result.status == STATUS_COMPLETED:
        return True
    return result.status == STATUS_SKIPPED and not req.skill_id


# ---------------------------------------------------------------------------
# Deterministic synthesis
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SynthesizedCandidate:
    """One de-duplicated, human-reviewable engineering candidate (advisory)."""

    candidate_id: str
    category: str
    canonical_category: str | None
    severity: str
    evidence_class: str  # "verified" | "extracted" | "interpreted" | "unvalidated"
    supporting_skill_ids: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    source_page_uid: str | None
    payload: Mapping[str, Any]

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id,
            "category": self.category,
            "canonical_category": self.canonical_category,
            "severity": self.severity,
            "evidence_class": self.evidence_class,
            "supporting_skill_ids": list(self.supporting_skill_ids),
            "evidence_refs": list(self.evidence_refs),
            "source_page_uid": self.source_page_uid,
            "payload": dict(self.payload),
        }


@dataclass(frozen=True)
class SynthesisReport:
    """The deterministic synthesis of structured specialist results."""

    run_id: str
    synthesis_version: str
    candidates: tuple[SynthesizedCandidate, ...]
    compatible_observations: tuple[Mapping[str, Any], ...]
    contradictions: tuple[Mapping[str, Any], ...]
    unresolved_questions: tuple[Mapping[str, Any], ...]
    fulfilled_requirement_ids: tuple[str, ...]
    unsatisfied_requirement_ids: tuple[str, ...]
    evidence_gaps: tuple[Mapping[str, Any], ...]
    input_candidate_count: int
    duplicate_candidates_removed: int

    def fingerprint(self) -> str:
        return stable_hash(
            "synthesis", SYNTHESIS_VERSION,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")),
        )

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "synthesis_version": self.synthesis_version,
            "candidates": [c.to_dict() for c in self.candidates],
            "compatible_observations": [dict(o) for o in self.compatible_observations],
            "contradictions": [dict(c) for c in self.contradictions],
            "unresolved_questions": [dict(q) for q in self.unresolved_questions],
            "fulfilled_requirement_ids": list(self.fulfilled_requirement_ids),
            "unsatisfied_requirement_ids": list(self.unsatisfied_requirement_ids),
            "evidence_gaps": [dict(g) for g in self.evidence_gaps],
            "input_candidate_count": self.input_candidate_count,
            "duplicate_candidates_removed": self.duplicate_candidates_removed,
        }


def _candidate_identity_key(candidate: Mapping[str, Any]) -> str:
    comparison = candidate.get("comparison") or {}
    source = comparison.get("source") or {}
    target = comparison.get("target") or {}
    # The producer fingerprint is combined with the candidate's own page/subject
    # binding, so two candidates that merely share a fingerprint string but
    # concern different pages/subjects are never false-merged.
    return stable_hash(
        "synth-candidate",
        str(candidate.get("fingerprint") or ""),
        str(candidate.get("canonical_category") or candidate.get("category") or ""),
        str(candidate.get("source_page_uid") or source.get("page_uid") or ""),
        tuple(sorted(str(t) for t in (candidate.get("target_page_uids") or ()))),
        str(target.get("page_uid") or ""),
        str(comparison.get("element_identifier") or ""),
        str(comparison.get("property_name") or ""),
        str(comparison.get("direction") or ""),
    )


def _candidate_subject(candidate: Mapping[str, Any]) -> tuple[str, ...]:
    """A candidate's subject identity.

    ``(source page, element, property, direction, target page)`` — the full
    conflict identity, not a bare element label (which recurs across sheets) and
    not just the source. That ensures an identical label on another drawing, or a
    second candidate on the same source, cannot interfere with this candidate's
    admission or contradiction status.
    """
    comparison = candidate.get("comparison") or {}
    source = comparison.get("source") or {}
    target = comparison.get("target") or {}
    return (
        str(candidate.get("source_page_uid") or source.get("page_uid") or ""),
        str(comparison.get("element_identifier") or ""),
        str(comparison.get("property_name") or ""),
        str(comparison.get("direction") or ""),
        str(target.get("page_uid") or ""),
    )


def _assessment_subject(assessment: Mapping[str, Any]) -> tuple[str, ...]:
    """The subject an evidence assessment is about (same shape as a candidate's)."""
    return (
        str(assessment.get("candidate_page_uid") or ""),
        str(assessment.get("candidate_element") or ""),
        str(assessment.get("candidate_property_name") or ""),
        str(assessment.get("candidate_direction") or ""),
        str(assessment.get("candidate_target_page_uid") or ""),
    )


def _evidence_class(
    candidate: Mapping[str, Any],
    refs: Sequence[str],
    *,
    admitted_by_subject: Mapping[tuple[str, ...], bool],
    model_keys: frozenset[str],
) -> str:
    """Classify the evidence a candidate rests on (never a conclusion).

    A candidate is ``verified`` only when *every* deterministic assessment of its
    own subject (source page + element + property + direction) admitted it, so a
    candidate is never simultaneously reported ``verified`` and flagged as a
    contradiction, and an identical element label on another drawing has no
    effect. A candidate its own validation did **not** admit is ``unvalidated``
    (never silently ``extracted``): the fact is preserved and explicit, per the
    Phase 6 evidence policy. See :mod:`bim_engine.v2_engineering_policy`.

    The candidate's **own** declaration that a compared reading is model-localized
    (``comparison.model_localized_sides``) is honoured too: a model-supported
    candidate is ``interpreted`` even when a native envelope also satisfied the
    page's prerequisite, so the *reported* authority never depends on which
    envelope happened to be matched. It is never ``verified``/``extracted``.
    """
    comparison = candidate.get("comparison") or {}
    model_involved = bool(comparison.get("model_localized_sides"))
    return classify_candidate_evidence(
        refs=refs,
        model_keys=model_keys,
        subject=_candidate_subject(candidate),
        admitted_by_subject=admitted_by_subject,
        model_involved=model_involved,
    )


def synthesize(
    run_id: str,
    *,
    plan: SpecialistPlan,
    results: Sequence[SpecialistResult],
    analysis: Any,
    availability: Sequence[EvidenceAvailability] | None = None,
    questions: Sequence[Mapping[str, Any]] | None = None,
    evidence_index: Mapping[str, EvidenceEnvelope] | None = None,
    model_keys: frozenset[str] | None = None,
    contradictions: Sequence[Mapping[str, Any]] = (),
) -> SynthesisReport:
    """Combine structured specialist results into one deterministic synthesis.

    It never raises an evidence level, never deletes/merges a persisted candidate
    and never confirms a defect. Contradictory specialist conclusions are surfaced
    (not resolved by vote or confidence); duplicate candidates are merged with
    their provenance unioned; unresolved questions and evidence gaps stay visible.
    """
    availability = availability if availability is not None else plan.availability
    questions = questions if questions is not None else plan.questions
    index = dict(evidence_index or {})
    model_keys = (
        model_keys
        if model_keys is not None
        else frozenset(
            e.identity_key for e in index.values() if e.producer.kind == PRODUCER_MODEL
        )
    )

    # Which conflict subjects a deterministic validation admitted. Admission is
    # keyed on the subject (element) with an AND across every assessment, so a
    # subject with any non-admitting assessment is not "verified".
    assessments: list[Mapping[str, Any]] = []
    for result in results:
        for obs in result.observations:
            if obs.get("kind") != "evidence_assessment":
                continue
            assessments.append(obs)
    admitted_by_subject: dict[tuple[str, ...], bool] = {}
    for obs in assessments:
        # Admission is keyed on the *full* candidate subject (page + element +
        # property + direction + target), so an assessment with no element label
        # still records a non-admission rather than being silently skipped.
        subject = _assessment_subject(obs)
        admitted_by_subject[subject] = (
            admitted_by_subject.get(subject, True) and bool(obs.get("materialize"))
        )

    # De-duplicate candidates by their stable identity, unioning provenance.
    merged: dict[str, dict[str, Any]] = {}
    skill_ids: dict[str, set[str]] = {}
    refs_by_key: dict[str, set[str]] = {}
    input_count = 0
    for result in results:
        for candidate in result.candidates:
            input_count += 1
            key = _candidate_identity_key(candidate)
            if key not in merged:
                merged[key] = dict(candidate)
            skill_ids.setdefault(key, set()).add(result.skill_id)
            refs_by_key.setdefault(key, set()).update(result.evidence_refs)

    synthesized: list[SynthesizedCandidate] = []
    for key in sorted(merged):
        candidate = merged[key]
        refs = tuple(sorted(refs_by_key.get(key, set())))
        synthesized.append(
            SynthesizedCandidate(
                candidate_id=key,
                category=str(candidate.get("category") or ""),
                canonical_category=candidate.get("canonical_category"),
                severity=str(candidate.get("severity") or ""),
                evidence_class=_evidence_class(
                    candidate, refs, admitted_by_subject=admitted_by_subject,
                    model_keys=model_keys,
                ),
                supporting_skill_ids=tuple(sorted(skill_ids.get(key, set()))),
                evidence_refs=refs,
                source_page_uid=candidate.get("source_page_uid"),
                payload=candidate,
            )
        )

    # Compatible observations: measurements the deterministic comparison found
    # equal across a relationship edge are one concordant group, not N conflicts.
    compatible: dict[tuple, dict[str, Any]] = {}
    for a, b in getattr(analysis, "equal_pairs", ()):
        subject = (
            str(a.element_identifier or ""), str(a.property_name or ""),
            str(a.direction or ""),
        )
        entry = compatible.setdefault(
            subject,
            {
                "kind": "concordant_measurement",
                "element_identifier": a.element_identifier,
                "property_name": a.property_name,
                "direction": a.direction,
                "unit": a.unit,
                "value": float(a.value),
                "page_uids": set(),
                "observations": [],
            },
        )
        for obs in (a, b):
            entry["page_uids"].add(obs.page_uid)
            entry["observations"].append(
                {
                    "page_uid": obs.page_uid,
                    "source_identifier": obs.source_identifier,
                    "raw_value": obs.raw_value,
                    "value": float(obs.value),
                    "unit": obs.unit,
                }
            )
    for entry in compatible.values():
        entry["page_uids"] = sorted(entry["page_uids"])
        entry["observations"] = sorted(
            entry["observations"], key=lambda o: (o["page_uid"], o["raw_value"])
        )
    compatible_observations = tuple(compatible[k] for k in sorted(compatible))

    # Contradictions: the specialist-produced contradictions plus detected
    # specialist disagreements (a candidate its own evidence validation admitted).
    contradiction_list: list[Mapping[str, Any]] = [
        dict(c) for c in contradictions
    ]
    for candidate in synthesized:
        subject = _candidate_subject(candidate.payload)
        if not subject[1]:
            continue
        if admitted_by_subject.get(subject) is False:
            contradiction_list.append(
                {
                    "kind": "unadmitted_candidate",
                    "candidate_id": candidate.candidate_id,
                    "element_identifier": subject[1],
                    "reason": (
                        "the producing specialist asserted a candidate that its own "
                        "evidence validation did not admit; the disagreement is "
                        "surfaced, not resolved by confidence"
                    ),
                }
            )
    contradictions_sorted = tuple(
        sorted((dict(c) for c in contradiction_list), key=_contradiction_sort_key)
    )

    unresolved = tuple(
        dict(q) for q in sorted(
            (
                *questions,
                # Policy: a candidate its own validation did not admit is *not*
                # silently dropped; its explicit additional-evidence requirement
                # is surfaced as an open question alongside the contradiction.
                *(
                    additional_evidence_question(
                        run_id=run_id,
                        candidate_id=c.candidate_id,
                        element=_candidate_subject(c.payload)[1] or None,
                        source_page_uid=c.source_page_uid,
                        existing_evidence=c.evidence_refs,
                    )
                    for c in synthesized
                    # A candidate its own validation did not admit requires
                    # additional evidence, whatever its evidence source
                    # (extracted or model-interpreted) — never silently dropped.
                    if admitted_by_subject.get(_candidate_subject(c.payload)) is False
                ),
            ),
            key=lambda q: str(q.get("question_id")),
        )
        if q.get("status") != QUESTION_RESOLVED
    )
    fulfilled = tuple(sorted(a.requirement_id for a in availability if a.satisfied))
    by_id = {r.requirement_id: r for r in plan.requirements}
    gaps = tuple(
        sorted(
            (
                {
                    "requirement_id": a.requirement_id,
                    "page_uid": by_id[a.requirement_id].page_uid
                    if a.requirement_id in by_id else None,
                    "target_page_uid": by_id[a.requirement_id].target_page_uid
                    if a.requirement_id in by_id else None,
                    "skill_id": by_id[a.requirement_id].skill_id
                    if a.requirement_id in by_id else None,
                    "missing_kinds": list(a.missing_kinds),
                    "reason": a.reason,
                }
                for a in availability if not a.satisfied
            ),
            key=lambda g: g["requirement_id"],
        )
    )
    return SynthesisReport(
        run_id=run_id,
        synthesis_version=SYNTHESIS_VERSION,
        candidates=tuple(synthesized),
        compatible_observations=compatible_observations,
        contradictions=contradictions_sorted,
        unresolved_questions=unresolved,
        fulfilled_requirement_ids=fulfilled,
        unsatisfied_requirement_ids=tuple(
            sorted(a.requirement_id for a in availability if not a.satisfied)
        ),
        evidence_gaps=gaps,
        input_candidate_count=input_count,
        duplicate_candidates_removed=input_count - len(synthesized),
    )


# ---------------------------------------------------------------------------
# Follow-up policy V3
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FollowUpProposalV3:
    """The evidence-driven follow-up proposal (policy V3).

    Every field ``ARCHITECTURE_V2.md`` §I.1/§I.2 requires *before any spend* is
    present, plus the explicit testable resolution condition and the region
    identity that lets equivalent requests (including a crop of itself) be
    suppressed deterministically.
    """

    question_id: str
    engineering_question: str
    origin: str
    policy_version: str
    source_ref: str | None
    target_ref: str | None
    region_key: str
    existing_evidence: tuple[str, ...] = ()
    conflicting_evidence: tuple[str, ...] = ()
    missing_information: str = ""
    why_inspection_could_resolve: str = ""
    expected_information_gain: str = ""
    resolution_condition: str = ""
    prior_investigation: tuple[str, ...] = ()
    equivalent_evidence_exists: bool = False
    already_investigated: bool = False
    effect_on_coverage: str = ""
    necessary: bool = False
    reason: str = ""
    duplicate_of: str | None = None

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "engineering_question": self.engineering_question,
            "origin": self.origin,
            "policy_version": self.policy_version,
            "source_ref": self.source_ref,
            "target_ref": self.target_ref,
            "region_key": self.region_key,
            "existing_evidence": list(self.existing_evidence),
            "conflicting_evidence": list(self.conflicting_evidence),
            "missing_information": self.missing_information,
            "why_inspection_could_resolve": self.why_inspection_could_resolve,
            "expected_information_gain": self.expected_information_gain,
            "resolution_condition": self.resolution_condition,
            "prior_investigation": list(self.prior_investigation),
            "equivalent_evidence_exists": self.equivalent_evidence_exists,
            "already_investigated": self.already_investigated,
            "effect_on_coverage": self.effect_on_coverage,
            "necessary": self.necessary,
            "reason": self.reason,
            "duplicate_of": self.duplicate_of,
        }


def _evidence_delta(
    index: Mapping[str, Any], prior_evidence_keys: Sequence[str] | None
) -> int:
    """New *trusted* canonical evidence keys observed since the prior round.

    ``None`` means no prior round is known (a first round), so no evidence is
    counted as *new*. A cumulative count must never be used here: the breaker's
    progress signal must be a genuine per-round delta, otherwise a non-progressing
    amplifying plan would look like continuous progress.

    Model-produced observations (``PRODUCER_MODEL``) are deliberately **not**
    counted: a crop's own model readings create new evidence identities, so
    counting them would let a self-amplifying plan manufacture "progress" from its
    own output and disable suspension (Phase 6 final review D1).
    """
    if prior_evidence_keys is None:
        return 0
    prior = set(prior_evidence_keys)
    return sum(
        1
        for key, env in index.items()
        if key not in prior
        and getattr(getattr(env, "producer", None), "kind", None) != PRODUCER_MODEL
    )


def _region_key(question: Mapping[str, Any]) -> str:
    """A stable identity for the *region/subject* a question asks about.

    Two questions with the same normalized subject on the same page are the same
    region, regardless of which specialist asked or how the grid cell is named,
    so an equivalent request is never scheduled twice and a crop can never request
    a crop of itself.
    """
    return stable_hash(
        "followup-region",
        str(question.get("page_uid") or "").strip().casefold(),
        str(question.get("subject_key") or "").strip().casefold(),
    )


def plan_follow_ups_v3(
    db: Database,
    collection: CollectionModel,
    questions: Sequence[Mapping[str, Any]],
    *,
    page_completeness: Mapping[str, Any] | None = None,
    prior_region_keys: Sequence[str] = (),
    localized_escalation: bool = False,
) -> tuple[FollowUpProposalV3, ...]:
    """Plan the evidence-driven follow-ups for the open questions (policy V3).

    Reuses the Phase 3 :func:`~bim_engine.specialist_planning.propose_follow_up`
    necessity predicate and adds the V3 ledger fields and semantic (region)
    de-duplication. A resolved question yields no proposal; a duplicate region
    yields a proposal recorded as ``necessary=False`` with ``duplicate_of`` set,
    so the uncertainty stays visible without a second paid read.
    """
    prior = set(prior_region_keys)
    # ``envelope_list()`` rebuilds every page's evidence envelopes (including all
    # stable hashes). Building it once and slicing per page is numerically
    # identical to the previous per-question projection, but avoids re-deriving
    # the whole collection for every open question.
    grouped_envelopes: dict[str, list] = {
        drawing.page_uid: [] for drawing in collection.drawings
    }
    for envelope in collection.envelope_list():
        grouped_envelopes.setdefault(envelope.page_uid, []).append(envelope)
    page_envelopes = {
        page_uid: tuple(items) for page_uid, items in grouped_envelopes.items()
    }
    bases: list[tuple[Mapping[str, Any], Any, str]] = []
    for question in sorted(questions, key=lambda q: str(q.get("question_id"))):
        if question.get("status") != QUESTION_OPEN:
            continue
        base = propose_follow_up(
            db, collection, question, page_completeness=page_completeness,
            localized_escalation=localized_escalation,
            page_envelopes=page_envelopes,
        )
        bases.append((question, base, _region_key(question)))

    # A region is necessary when *any* of its questions is: a single read of the
    # region answers all of them. The authoritative proposal for a necessary
    # region is the first question (in deterministic order) whose own base
    # justified the read, so a non-necessary member (e.g. a native-only
    # projection-truncation question) can never suppress a necessary inspection.
    group_necessary: dict[str, bool] = {}
    for _question, base, region in bases:
        member = bool(base.decision.necessary) if base.decision else False
        group_necessary[region] = group_necessary.get(region, False) or member
    authoritative_index: dict[str, int] = {}
    for index, (_question, base, region) in enumerate(bases):
        if base.decision and base.decision.necessary:
            authoritative_index.setdefault(region, index)
    for index, (_question, base, region) in enumerate(bases):
        authoritative_index.setdefault(region, index)

    out: list[FollowUpProposalV3] = []
    for index, (question, base, region) in enumerate(bases):
        decision = base.decision
        already_investigated = bool(decision.already_investigated) if decision else False
        duplicate_of: str | None = None
        necessary = False
        reason = decision.reason if decision else ""
        if region in prior:
            duplicate_of = "prior_round"
            reason = (
                "an equivalent inspection for the same question/region was already "
                "planned in an earlier round; scheduling it again would be redundant"
            )
        elif index != authoritative_index[region]:
            duplicate_of = bases[authoritative_index[region]][1].question_id
            reason = (
                "an equivalent inspection for the same question/region is already "
                f"planned ({duplicate_of}); scheduling it again would be redundant"
            )
        else:
            necessary = group_necessary.get(region, False)
        gain = (
            "a higher-resolution read of the flagged region could resolve the "
            "question and would change this scope's coverage from partial to complete"
            if necessary
            else f"none: {reason or 'no evidence gap was established'}"
        )
        out.append(
            FollowUpProposalV3(
                question_id=base.question_id,
                engineering_question=base.engineering_question,
                origin=base.origin,
                policy_version=FOLLOWUP_POLICY_V3,
                source_ref=(
                    f"page:{question.get('page_uid')}"
                    if question.get("page_uid") else None
                ),
                target_ref=(
                    str(question.get("subject_key"))
                    if question.get("subject_key") else None
                ),
                region_key=region,
                existing_evidence=tuple(base.existing_evidence),
                conflicting_evidence=tuple(base.conflicting_evidence),
                missing_information=str(base.missing_information),
                why_inspection_could_resolve=str(base.why_inspection_could_resolve),
                expected_information_gain=gain,
                resolution_condition=str(question.get("resolution_requirement") or ""),
                prior_investigation=tuple(base.existing_evidence),
                equivalent_evidence_exists=bool(base.equivalent_evidence_exists),
                already_investigated=already_investigated,
                effect_on_coverage=str(base.effect_on_coverage),
                necessary=necessary,
                reason=reason,
                duplicate_of=duplicate_of,
            )
        )
    return tuple(out)


# ---------------------------------------------------------------------------
# Deterministic planning circuit breaker
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlanRound:
    """One planning round's observable facts (what grows, what resolves)."""

    round_index: int
    planned_requirement_ids: tuple[str, ...] = ()
    necessary_question_ids: tuple[str, ...] = ()
    investigated_question_ids: tuple[str, ...] = ()
    resolved_question_ids: tuple[str, ...] = ()
    evidence_new: int = 0

    def to_dict(self) -> dict:
        return {
            "round_index": self.round_index,
            "planned_requirement_ids": list(self.planned_requirement_ids),
            "necessary_question_ids": list(self.necessary_question_ids),
            "investigated_question_ids": list(self.investigated_question_ids),
            "resolved_question_ids": list(self.resolved_question_ids),
            "evidence_new": self.evidence_new,
        }


@dataclass(frozen=True)
class CircuitBreakerVerdict:
    """The circuit-breaker verdict for a planning history.

    When triggered, planning is *suspended* (not completed) and the unresolved
    questions are preserved verbatim; it never reduces coverage silently.
    """

    triggered: bool
    reason: str
    policy_version: str
    observed: Mapping[str, Any]
    preserved_question_ids: tuple[str, ...]
    coverage_effect: str

    def to_dict(self) -> dict:
        return {
            "triggered": self.triggered,
            "reason": self.reason,
            "policy_version": self.policy_version,
            "observed": dict(self.observed),
            "preserved_question_ids": list(self.preserved_question_ids),
            "coverage_effect": self.coverage_effect,
        }


def planning_circuit_breaker(
    rounds: Sequence[PlanRound],
    *,
    policy_version: str = FOLLOWUP_POLICY_V3,
    growth_ratio: float = 2.0,
    min_new: int = 3,
) -> CircuitBreakerVerdict:
    """Detect abnormal *non-progressing* planning expansion (deterministic).

    Three independent, deterministic signals — no monetary ceiling and no fixed
    per-drawing limit:

    1. **Duplicate request** — the same question id is requested more than once in
       one round.
    2. **Re-inspection** — a round requests an inspection for a question that was
       already requested or already investigated in an earlier round (an
       identical uncertainty generating new tasks, or re-inspecting a question
       that was already investigated).
    3. **Accelerating expansion without progress** — a round proposes at least
       ``min_new`` new inspections, at least ``growth_ratio`` times the previous
       round, while resolving no new question and adding no new trusted evidence
       (self-amplifying planning).
    4. **Sustained small non-progressing expansion** — three or more consecutive
       rounds each add new inspections without progress (covers a constant 1-2 per
       round, which the accelerating signal misses).

    "Progress" is a **per-round** signal: this round resolved a question that was not
    already resolved, or produced new *trusted* (non-model) evidence. A resolved id
    that merely lingers in the cumulative population does not count, and a
    model-produced evidence key does not count (a crop's own readings must not
    manufacture progress). New trusted evidence is still progress, as before.

    A genuine complex drawing that makes per-round progress does not trip the
    breaker. On a trigger, the still-unresolved questions are preserved and
    planning is suspended.
    """
    resolved_everywhere: set[str] = set()
    for rnd in rounds:
        resolved_everywhere |= set(rnd.resolved_question_ids)
    all_questions: set[str] = set()
    for rnd in rounds:
        all_questions |= set(rnd.necessary_question_ids)
        all_questions |= set(rnd.investigated_question_ids)

    def verdict(reason: str, observed: dict) -> CircuitBreakerVerdict:
        preserved = tuple(
            sorted(q for q in all_questions if q not in resolved_everywhere)
        )
        return CircuitBreakerVerdict(
            triggered=True,
            reason=reason,
            policy_version=policy_version,
            observed=observed,
            preserved_question_ids=preserved,
            coverage_effect=(
                "planning is suspended and the unresolved questions remain open; "
                "coverage stays partial and is never reported complete"
            ),
        )

    prior_requested: set[str] = set()
    prior_investigated: set[str] = set()
    prior_resolved: set[str] = set()
    previous_new = 0
    steady_expanding = 0
    # The opening round has no predecessor; it is not "progress" relative to
    # anything (there is nothing it could have resolved yet).
    previous_progressed = False
    for rnd in rounds:
        necessary = tuple(rnd.necessary_question_ids)
        if len(necessary) != len(set(necessary)):
            return verdict(
                "the same question was requested more than once within one round",
                {"round": rnd.round_index, "necessary": len(necessary)},
            )
        reinvestigated = sorted(
            (set(necessary) & prior_requested) | (set(necessary) & prior_investigated)
        )
        if reinvestigated:
            return verdict(
                "a round requested an inspection already requested or investigated "
                "in an earlier round",
                {"round": rnd.round_index, "questions": reinvestigated},
            )
        prior_requested |= set(necessary)
        prior_investigated |= set(rnd.investigated_question_ids)
        # Progress is a **per-round** signal: this round resolved a question that was
        # not already resolved, or produced genuinely new (non-model) evidence. A
        # resolved id that merely lingers in the cumulative population can no longer
        # keep marking every later round as progress (Phase 6 final review D4).
        new_resolved = set(rnd.resolved_question_ids) - prior_resolved
        prior_resolved |= set(rnd.resolved_question_ids)
        progressed = bool(new_resolved) or rnd.evidence_new > 0
        if (
            not progressed
            and not previous_progressed
            and rnd.round_index > 0
            and len(necessary) >= max(min_new, 1)
            and len(necessary) > previous_new
            and len(necessary) >= growth_ratio * max(previous_new, 1)
        ):
            return verdict(
                "planning expanded across consecutive rounds without resolving any "
                "question or producing new evidence; suspected non-progressing/"
                "self-amplifying expansion",
                {
                    "round": rnd.round_index,
                    "necessary": len(necessary),
                    "previous_necessary": previous_new,
                    "resolved": len(new_resolved),
                },
            )
        if progressed:
            steady_expanding = 0
        elif necessary:
            # Any round that adds new inspections without progress counts toward
            # sustained non-progress (no ``min_new`` blind spot: a constant 1-2 per
            # round expansion is still non-progressing).
            steady_expanding += 1
        else:
            steady_expanding = 0
        if steady_expanding >= 3:
            return verdict(
                "planning added new inspections across three or more consecutive "
                "rounds without resolving any question or producing new evidence; "
                "suspected non-progressing/self-amplifying expansion",
                {"round": rnd.round_index, "necessary": len(necessary)},
            )
        previous_new = len(necessary)
        previous_progressed = progressed
    return CircuitBreakerVerdict(
        triggered=False,
        reason="planning is progressing normally: no duplicate, re-inspection or "
               "non-progressing expansion was detected",
        policy_version=policy_version,
        observed={"rounds": len(rounds)},
        preserved_question_ids=(),
        coverage_effect="coverage is computed from the resolved evidence as usual",
    )


# ---------------------------------------------------------------------------
# Orchestrator runtime
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OrchestratorExecution:
    """The complete Phase 4 orchestration artifact (a durable decision record).

    **Two independent signals — never conflate them (Phase 6 contract).**

    ``status`` is the *execution* outcome: ``completed`` means every planned
    requirement reached a terminal success (or the dry ``skipped`` state), i.e.
    the work ran to the end. It says nothing about how much of the drawing
    content was actually reviewed.

    ``coverage`` is the *engineering completeness* signal: a scope is ``complete``
    only when every requirement for it is satisfied **and** no engineering
    question remains unresolved (open/deferred/needs-human/unknown). A run can be
    ``status == "completed"`` while a mandatory engineering question is still
    open, in which case ``coverage`` is ``partial`` (or ``not_covered``).

    A run with unresolved mandatory engineering questions must therefore **never**
    be presented as a fully completed engineering review. Consumers that answer
    "is the engineering review complete?" must use :meth:`engineering_complete`
    (or the coverage ledger) — never ``status``. The distinction is intentional
    (``PHASE6_V2_REPORT.md`` §K.1) and is enforced by
    ``tests/test_v2_phase6_status_vs_coverage.py``.
    """

    run_id: str
    orchestrator_version: str
    snapshot_id: str
    plan_digest: str
    mode: str
    max_workers: int
    wave_count: int
    duration_ms: float
    status: str
    results: tuple[SpecialistResult, ...]
    candidates: tuple[Mapping[str, Any], ...]
    contradictions: tuple[Mapping[str, Any], ...]
    coverage: tuple[CoverageStatus, ...]
    questions: tuple[Mapping[str, Any], ...]
    follow_up: tuple[FollowUpProposalV3, ...]
    synthesis: SynthesisReport
    circuit_breaker: CircuitBreakerVerdict
    orchestration: OrchestrationPlan
    plan_round: PlanRound
    suspended: bool
    provider_requests: int = 0
    #: Phase 9 (per-question coverage): the explicit, fail-closed projection of
    #: every engineering question onto the canonical evidence that genuinely
    #: addresses it. It is derived from the pinned evidence, never from ``status``,
    #: and it is not part of ``content_fingerprint`` (it is a read-only audit of the
    #: same content). ``engineering_complete`` consults it.
    question_coverage: QuestionCoverageLedger | None = None
    #: Stage 4C-1: requirement keys whose committed result was reused instead of
    #: re-executed on a resume. Telemetry only — never part of the content identity
    #: (reuse cannot change the analysis result).
    reused_results: tuple[str, ...] = ()
    #: Stage 4C-1: the contradictions each requirement produced, keyed by its
    #: dedupe key. Persisted with the committed per-requirement result so a resume
    #: that reuses that result reproduces the same synthesis content.
    contradictions_by_key: Mapping[str, tuple[Mapping[str, Any], ...]] = field(
        default_factory=dict
    )

    def content_dict(self) -> dict:
        """The mode/timing-independent content (identical at 1, 2 and 4 workers)."""
        return {
            "run_id": self.run_id,
            "orchestrator_version": self.orchestrator_version,
            "snapshot_id": self.snapshot_id,
            "plan_digest": self.plan_digest,
            "status": self.status,
            "results": [r.to_dict() for r in self.results],
            "candidates": [dict(c) for c in self.candidates],
            "contradictions": [dict(c) for c in self.contradictions],
            "coverage": [c.to_dict() for c in self.coverage],
            "questions": [dict(q) for q in self.questions],
            "follow_up": [f.to_dict() for f in self.follow_up],
            "synthesis_fingerprint": self.synthesis.fingerprint(),
            "synthesis": self.synthesis.to_dict(),
            "circuit_breaker": self.circuit_breaker.to_dict(),
            "plan_round": self.plan_round.to_dict(),
            "suspended": self.suspended,
            "provider_requests": self.provider_requests,
        }

    def content_fingerprint(self) -> str:
        return stable_hash(
            "orchestrator-execution", self.orchestrator_version,
            json.dumps(self.content_dict(), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")),
        )

    def engineering_complete(self) -> bool:
        """Whether the *engineering review* is complete — derived from coverage.

        This is the authoritative completeness signal and is deliberately
        independent of :attr:`status`. It is ``True`` only when the execution
        produced a coverage ledger and every scope in it is ``complete`` (no
        unsatisfied requirement and no unresolved question anywhere). A run may
        be ``status == "completed"`` while this is ``False``; that difference is
        the whole point of the contract (see the class docstring).

        It never consults ``status``, so a status label can never be mistaken
        for engineering completeness.

        Phase 9 (per-question coverage): it additionally requires the explicit
        per-question ledger to be complete — every mandatory engineering question
        genuinely addressed by canonical evidence. A question that canonical
        evidence *does* address while still marked open, or a mandatory question no
        evidence addresses, fails closed (``False``); when no ledger was built the
        coverage ledger alone governs (backwards compatible).
        """
        if not (
            bool(self.coverage)
            and all(c.completeness == COVERAGE_COMPLETE for c in self.coverage)
        ):
            return False
        if self.question_coverage is not None:
            return bool(self.question_coverage.complete)
        return True

    def to_dict(self) -> dict:
        """The deterministic durable artifact (mode and timing are telemetry)."""
        return {
            **self.content_dict(),
            "wave_count": self.wave_count,
            "question_coverage": (
                self.question_coverage.to_dict() if self.question_coverage else None
            ),
        }

    def telemetry(self) -> dict:
        """Non-deterministic execution telemetry (never part of the artifact)."""
        return {
            "mode": self.mode,
            "max_workers": self.max_workers,
            "wave_count": self.wave_count,
            "duration_ms": self.duration_ms,
            "provider_requests": self.provider_requests,
            "reused_results": len(self.reused_results),
        }


def projection_truncation_questions(
    collection: CollectionModel,
) -> tuple[Mapping[str, Any], ...]:
    """Open questions for pages whose canonical projection was truncated.

    This resolves the coarse page-level readability limitation at the orchestrator
    boundary: a page with more native spans than were projected has *not* been
    fully read, so coverage for it must stay partial. It is a native/projection
    gap — the resolution is a complete projection, never a paid perception — so it
    is recorded as an unresolved question and never as a follow-up crop.
    """
    out: list[Mapping[str, Any]] = []
    for drawing in collection.drawings:
        if not getattr(drawing, "native_text_truncated", False):
            continue
        out.append(
            {
                "question_id": stable_hash(
                    "v2-q", drawing.run_id, drawing.page_uid,
                    PROJECTION_TRUNCATED_ORIGIN,
                ),
                "statement": (
                    f"has the full native content of page {drawing.page_uid} been "
                    "read? its canonical projection was truncated"
                ),
                "origin": PROJECTION_TRUNCATED_ORIGIN,
                "status": QUESTION_OPEN,
                "existing_evidence": [f"page:{drawing.page_uid}"],
                "why_insufficient": (
                    "the page has more native text spans than were projected, so an "
                    "unknown amount of native evidence is not represented"
                ),
                "resolution_requirement": (
                    "a complete canonical projection of the page's native spans "
                    "(raise the projection bound); no perception is required"
                ),
                "missing_kind": "insufficient_evidence",
                "page_uid": drawing.page_uid,
                "subject_key": None,
            }
        )
    return tuple(out)


def question_truncation_questions(
    collection: CollectionModel,
) -> tuple[Mapping[str, Any], ...]:
    """Open questions for pages whose derived question set was truncated.

    The canonical model retains at most a bounded number of derived questions per
    page. When that bound is hit the surplus questions are not represented, so the
    page has NOT been fully accounted for and coverage for it must stay partial
    instead of the unresolved questions silently disappearing. Like a truncated
    projection this is a native/accounting gap: the resolution is a complete
    projection, never a paid perception.
    """
    out: list[Mapping[str, Any]] = []
    for drawing in collection.drawings:
        if not getattr(drawing, "questions_truncated", False):
            continue
        out.append(
            {
                "question_id": stable_hash(
                    "v2-q", drawing.run_id, drawing.page_uid,
                    QUESTION_TRUNCATED_ORIGIN,
                ),
                "statement": (
                    f"are all derived questions for page {drawing.page_uid} "
                    "represented? the question set was truncated at the per-page "
                    "bound, so the surplus questions are not accounted for"
                ),
                "origin": QUESTION_TRUNCATED_ORIGIN,
                "status": QUESTION_OPEN,
                "existing_evidence": [f"page:{drawing.page_uid}"],
                "why_insufficient": (
                    "the canonical model retains a bounded number of derived "
                    "questions per page; the surplus unresolved questions are not "
                    "represented"
                ),
                "resolution_requirement": (
                    "raise the per-page question bound and re-project the page"
                ),
                "missing_kind": "insufficient_evidence",
                "page_uid": drawing.page_uid,
                "subject_key": None,
            }
        )
    return tuple(out)


def _with_suspended_questions(
    questions: Sequence[Mapping[str, Any]],
    breaker: CircuitBreakerVerdict,
    *,
    run_id: str,
) -> tuple[Mapping[str, Any], ...]:
    """Fold a circuit breaker's preserved unresolved questions into the ledger.

    When planning is suspended, the questions the breaker preserved as still
    unresolved must reach the same question population the coverage ledger is
    recomputed from; otherwise coverage could report a scope ``complete`` while
    planning was suspended and unresolved work remained.

    A *triggered* suspension must **always** leave at least one open question: the
    duplicate-request and re-inspection signals can trigger on a question that is
    already resolved, leaving an empty preserved set, so a suspension marker is
    added unconditionally. This makes "suspended ⇒ coverage partial" structural
    rather than dependent on the breaker's preserved set being non-empty.
    """
    if not breaker.triggered:
        return tuple(questions)
    existing = {str(q.get("question_id")) for q in questions}
    marker_id = stable_hash("v2-q", run_id, PLANNING_SUSPENDED_ORIGIN)
    ids = list(breaker.preserved_question_ids)
    if marker_id not in ids:
        ids.append(marker_id)
    added = tuple(
        {
            "question_id": qid,
            "statement": (
                "was this question resolved before planning was suspended as "
                "suspected non-progressing expansion?"
            ),
            "origin": PLANNING_SUSPENDED_ORIGIN,
            "status": QUESTION_OPEN,
            "existing_evidence": [],
            "why_insufficient": (
                "planning was suspended by the circuit breaker; this question was "
                "not resolved"
            ),
            "resolution_requirement": (
                "resolve this question, or confirm the planning suspension"
            ),
            "missing_kind": "insufficient_evidence",
            "page_uid": None,
            "subject_key": None,
        }
        for qid in ids
        if qid not in existing
    )
    return tuple(sorted((*questions, *added), key=lambda q: str(q.get("question_id"))))


def round_from_plan(
    plan: SpecialistPlan,
    follow_up: Sequence[FollowUpProposalV3],
    *,
    questions: Sequence[Mapping[str, Any]] | None = None,
    round_index: int,
    evidence_new: int = 0,
) -> PlanRound:
    """Project a plan + its follow-ups into one observable planning round.

    ``questions`` defaults to the plan's own questions; the orchestrator passes
    its augmented set so the ``necessary`` and ``resolved`` sets are drawn from
    the same question population.
    """
    questions = plan.questions if questions is None else questions
    necessary = tuple(sorted(f.question_id for f in follow_up if f.necessary))
    investigated = tuple(
        sorted(f.question_id for f in follow_up if f.already_investigated)
    )
    resolved = tuple(
        sorted(
            str(q.get("question_id")) for q in questions
            if q.get("status") == QUESTION_RESOLVED
        )
    )
    return PlanRound(
        round_index=round_index,
        planned_requirement_ids=tuple(
            sorted(r.requirement_id for r in plan.requirements)
        ),
        necessary_question_ids=necessary,
        investigated_question_ids=investigated,
        resolved_question_ids=resolved,
        evidence_new=evidence_new,
    )


def page_completeness_map(db: Database, collection: CollectionModel) -> dict[str, Any]:
    """Native-extraction completeness per page (computed once, run-invariant)."""
    return {
        d.page_uid: extraction_completeness(db, d.page_uid) for d in collection.drawings
    }


def run_from_plan(
    db: Database,
    plan: SpecialistPlan,
    *,
    collection: CollectionModel | None = None,
    graph: Any = None,
    snapshot: EvidenceSnapshot | None = None,
    max_workers: int = 1,
    cancel_event: threading.Event | None = None,
    prior_rounds: Sequence[PlanRound] = (),
    prior_region_keys: Sequence[str] = (),
    prior_evidence_keys: Sequence[str] | None = None,
    localized_escalation: bool = False,
    reuse: Mapping[str, tuple[SpecialistResult, Sequence[Mapping[str, Any]]]] | None = None,
    connected_pairs: frozenset[frozenset[str]] | None = None,
) -> OrchestratorExecution:
    """Run the full Phase 4 workflow for an already-built plan.

    Coverage, requirement availability and shared-evidence reuse are **recomputed**
    from the pinned evidence snapshot (a caller-supplied status is never trusted);
    the snapshot is verified against the live evidence before any specialist runs.
    ``prior_evidence_keys`` (the previous round's canonical evidence keys, or
    ``None`` for a first round) drives the circuit breaker's per-round progress.
    """
    started = time.perf_counter()
    collection = collection or build_collection_model(db, plan.run_id)
    graph = graph or build_cross_drawing_graph(db, plan.run_id)
    snapshot = snapshot or build_evidence_snapshot(
        db, plan.run_id, collection=collection, graph=graph
    )
    assert_snapshot_current(snapshot, collection, graph=graph)
    index = snapshot.index()

    # Recompute availability against the immutable snapshot (never trust the
    # caller's plan status), then execute in dependency waves.
    availability = resolve_requirements(plan.requirements, index)
    from .skill_dimension import detect_default_unit

    analysis = build_shared_analysis(
        collection,
        connected_pairs=(
            connected_pairs
            if connected_pairs is not None
            else comparison_connected_pairs(
                db, plan.run_id, collection, graph=graph
            )
        ),
        default_unit=detect_default_unit(db, plan.run_id),
    )
    results, contradictions, waves, result_by_key, reused_keys, contradictions_by_key = execute_specialists(
        db, plan, collection=collection, graph=graph, analysis=analysis,
        availability=availability, max_workers=max_workers, cancel_event=cancel_event,
        reuse=reuse,
    )
    # The execution outcome feeds coverage: a requirement whose analysis did not
    # complete (error/blocked/cancelled/skipped) is NOT resolved, so a scope can
    # never report complete while its work did not actually run.
    effective = _availability_with_execution(plan, availability, result_by_key)
    shared = shared_evidence_use(plan.requirements, effective)

    # The orchestrator owns the coverage/questions boundary: it adds the
    # projection-truncation question the Phase 3 planner does not yet emit.
    questions = tuple(
        sorted(
            (
                *plan.questions,
                *projection_truncation_questions(collection),
                *question_truncation_questions(collection),
            ),
            key=lambda q: str(q.get("question_id")),
        )
    )
    complete = page_completeness_map(db, collection)
    follow_up = plan_follow_ups_v3(
        db, collection, questions, page_completeness=complete,
        prior_region_keys=prior_region_keys,
        localized_escalation=localized_escalation,
    )
    synthesis = synthesize(
        plan.run_id, plan=plan, results=results, analysis=analysis,
        availability=effective, questions=questions, evidence_index=index,
        model_keys=snapshot.model_evidence_keys(), contradictions=contradictions,
    )
    # A non-admitted candidate produces an explicit `additional_evidence_required`
    # question *inside* synthesis. It MUST enter the same question population the
    # coverage ledger and the plan round are recomputed from, otherwise coverage
    # could report `complete` while that question is open (Phase 6 review D1).
    additional_questions = tuple(
        q for q in synthesis.unresolved_questions
        if q.get("origin") == ADDITIONAL_EVIDENCE_ORIGIN
    )
    all_questions = tuple(
        sorted(
            (*questions, *additional_questions),
            key=lambda q: str(q.get("question_id")),
        )
    )
    current_round = round_from_plan(
        plan, follow_up, questions=all_questions, round_index=len(prior_rounds),
        evidence_new=_evidence_delta(index, prior_evidence_keys),
    )
    breaker = planning_circuit_breaker((*prior_rounds, current_round))
    # A suspended run must never be presented as complete: a question the breaker
    # preserved as unresolved enters the coverage question population, so coverage
    # stays ``partial`` while planning is suspended.
    all_questions = _with_suspended_questions(all_questions, breaker, run_id=plan.run_id)
    coverage = coverage_report(collection, plan.requirements, effective, all_questions)
    # Phase 9 (per-question coverage): the explicit, fail-closed projection of every
    # engineering question onto the canonical evidence that genuinely addresses it.
    # Derived from the pinned snapshot index (never from a caller status), so the
    # accounting is identical across a restart/replay and cannot be inflated by a
    # weak, quarantined or source-mismatched reading.
    question_ledger = build_question_coverage_ledger(
        collection, all_questions, index=index
    )

    # ``status`` is the *execution* outcome ONLY: it is a pure function of the
    # specialist results and never of the engineering question set. Engineering
    # completeness is carried exclusively by ``coverage`` (see
    # ``OrchestratorExecution.engineering_complete``). Keeping the two signals
    # orthogonal is what prevents an execution outcome from being reported as a
    # finished engineering review: a run may be ``completed`` (all planned work
    # ran) while coverage is still ``partial`` because a mandatory question is
    # open. Phase 6 review D D2 flagged the previous no-results branch, which
    # mixed the question set into ``status``; it is now a pure execution signal.
    statuses = [r.status for r in results]
    if not results:
        # No requirement executed: the run did no analyzable work, so it cannot
        # attest execution completion and is ``insufficient`` regardless of the
        # question set. (Engineering completeness is reported separately by
        # ``coverage``.)
        status = STATUS_INSUFFICIENT
    elif all(
        r.status == STATUS_COMPLETED
        or (r.status == STATUS_SKIPPED and not r.skill_id)
        for r in results
    ):
        # A skipped result for a requirement with no analysis skill is a
        # satisfied requirement with no deterministic executor (an evidence gap
        # closed by a conclusive read); nothing failed, so the planned work
        # completed. A skipped *analysis* requirement means its skill had no
        # executor, so the work did NOT complete and cannot be ``completed``.
        status = STATUS_COMPLETED
    elif any(s == STATUS_ERROR for s in statuses):
        status = STATUS_ERROR
    elif any(s == STATUS_CANCELLED for s in statuses):
        status = STATUS_CANCELLED
    else:
        status = STATUS_INSUFFICIENT

    orchestration = assemble_plan(
        plan.run_id,
        requirements=plan.requirements,
        evidence_index=index,
        questions=all_questions,
        follow_up_decisions=tuple(
            FollowUpDecision(
                question_id=f.question_id, necessary=f.necessary, reason=f.reason,
                policy_version=f.policy_version,
                already_investigated=f.already_investigated,
            )
            for f in follow_up
        ),
        specialist_results=results,
        input_digest=snapshot.collection_digest,
        availability=effective,
        shared_evidence=shared,
    )
    duration_ms = (time.perf_counter() - started) * 1000.0
    return OrchestratorExecution(
        run_id=plan.run_id,
        orchestrator_version=ORCHESTRATOR_VERSION,
        snapshot_id=snapshot.fingerprint(),
        plan_digest=plan.fingerprint(),
        mode="concurrent" if max_workers > 1 else "sequential",
        max_workers=max(1, int(max_workers)),
        wave_count=len(waves),
        duration_ms=duration_ms,
        status=status,
        results=results,
        candidates=tuple(
            sorted(
                (dict(c) for r in results for c in r.candidates),
                key=_candidate_sort_key,
            )
        ),
        contradictions=contradictions,
        coverage=coverage,
        questions=all_questions,
        follow_up=follow_up,
        synthesis=synthesis,
        circuit_breaker=breaker,
        orchestration=orchestration,
        plan_round=current_round,
        suspended=breaker.triggered,
        question_coverage=question_ledger,
        reused_results=reused_keys,
        contradictions_by_key=contradictions_by_key,
    )


def orchestrate(
    db: Database,
    run_id: str,
    *,
    collection: CollectionModel | None = None,
    graph: Any = None,
    registry: Any = None,
    plan: SpecialistPlan | None = None,
    max_workers: int = 1,
    cancel_event: threading.Event | None = None,
    prior_rounds: Sequence[PlanRound] = (),
    prior_region_keys: Sequence[str] = (),
    prior_evidence_keys: Sequence[str] | None = None,
    localized_escalation: bool = False,
) -> OrchestratorExecution:
    """The authoritative orchestrator entry point.

    Lifecycle: plan → immutable evidence snapshot → bounded dependency-ordered
    execution → deterministic synthesis → recomputed coverage → follow-up policy
    V3 → planning circuit breaker.

    It owns the decision process; the bounded workers only execute one assigned
    deterministic task each. It creates no queue, no provider request and no DB
    write (``provider_requests`` is always ``0``).
    """
    collection = collection or build_collection_model(db, run_id)
    graph = graph or build_cross_drawing_graph(db, run_id)
    if plan is None:
        plan = plan_specialist_work(
            db, run_id, collection=collection, registry=registry, graph=graph
        )
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    return run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=max_workers, cancel_event=cancel_event,
        prior_rounds=prior_rounds, prior_region_keys=prior_region_keys,
        prior_evidence_keys=prior_evidence_keys,
        localized_escalation=localized_escalation,
    )


def benchmark_execution(
    db: Database,
    run_id: str,
    *,
    worker_counts: Sequence[int] = (1, 2, 4),
    repeats: int = 3,
    collection: CollectionModel | None = None,
) -> dict[str, Any]:
    """Measure wall-clock time per worker count for the *same* work (honest).

    Returns the observed durations and the content fingerprint per worker count so
    a caller can verify the aggregation is order-independent and can report
    honestly when the deterministic tasks are too lightweight for concurrency to
    help. No provider call is made.
    """
    collection = collection or build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    out: dict[str, Any] = {}
    for workers in worker_counts:
        durations: list[float] = []
        last = None
        for _ in range(max(1, repeats)):
            started = time.perf_counter()
            last = run_from_plan(
                db, plan, collection=collection, graph=graph, max_workers=workers
            )
            durations.append((time.perf_counter() - started) * 1000.0)
        out[str(workers)] = {
            "workers": workers,
            "repeats": len(durations),
            "min_ms": min(durations),
            "max_ms": max(durations),
            "mean_ms": sum(durations) / len(durations),
            "content_fingerprint": last.content_fingerprint() if last else "",
            "wave_count": last.wave_count if last else 0,
            "telemetry": last.telemetry() if last else {},
            "provider_requests": last.provider_requests if last else 0,
        }
    return out
