"""V2 Phase 5 — lifecycle integration boundary (off by default).

This module defines **the interface** between the in-process V2 orchestrator and
the established durable task lifecycle. It deliberately adds **no queue, no
second scheduler and no durable V2 state**: the authoritative durable state
remains the existing run/task database (discovery → extraction → indexing and the
visual task lifecycle), which V2 neither replaces nor writes to.

Consequently:

* **Pause/resume** is re-derivation. A :class:`V2Checkpoint` is a versioned,
  serialisable artifact. Resuming re-derives the plan and the evidence snapshot
  from the authoritative canonical evidence and *fails closed*
  (:class:`V2LifecycleError`) if the source manifest (snapshot id) or the plan
  inputs (plan digest) changed — a run is never silently resumed against changed
  input or an incompatible analysis version.
* **Stop** is cooperative cancellation (the orchestrator's ``cancel_event``).
* **Crash recovery** of *ingestion* remains the existing controller's job
  (``ProcessingController.process`` reverts in-flight pages); V2 adds nothing to
  it and re-derives from whatever the DB authoritatively holds.
* **Idempotence** is a property of the deterministic orchestrator: the same DB
  state yields the same ``content_fingerprint`` (verified by :meth:`resume`).
* **Partial failure** is surfaced, never hidden: a failed requirement makes the
  run ``error``, its dependents are ``blocked`` and coverage can never report a
  scope complete while its specialist failed.
* **Provider concurrency / evidence snapshot consistency / human-review
  boundary** are unchanged: this boundary makes no provider request and produces
  only human-reviewable candidates.

The Phase 4 note explicitly deferred *durable* V2 execution across a process
restart. That deferral stands: this is the tested interface boundary, not a new
runtime.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any

from .orchestrator import (
    EvidenceSnapshot,
    OrchestratorExecution,
    build_evidence_snapshot,
    run_from_plan,
)
from .specialist_planning import SpecialistPlan, plan_specialist_work
from .storage import Database

V2_LIFECYCLE_VERSION = "1.0.0"
#: The boundary never activates a durable V2 runtime; a caller must opt in.
V2_LIFECYCLE_ENABLED = False


class V2LifecycleError(RuntimeError):
    """Raised when a checkpoint cannot be safely resumed (fail closed)."""


@dataclass(frozen=True)
class V2Checkpoint:
    """A versioned, serialisable snapshot of an orchestration's observable state.

    It is *not* durable V2 state: it can always be re-derived from the run's
    canonical evidence. It exists so a caller can pause, report progress and
    later resume/verify without a second persistent store.
    """

    run_id: str
    lifecycle_version: str
    checkpoint_version: int
    snapshot_id: str
    plan_digest: str
    status: str
    suspended: bool
    wave_count: int
    provider_requests: int
    content_fingerprint: str
    open_question_ids: tuple[str, ...]
    unsatisfied_requirement_ids: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "lifecycle_version": self.lifecycle_version,
            "checkpoint_version": self.checkpoint_version,
            "snapshot_id": self.snapshot_id,
            "plan_digest": self.plan_digest,
            "status": self.status,
            "suspended": self.suspended,
            "wave_count": self.wave_count,
            "provider_requests": self.provider_requests,
            "content_fingerprint": self.content_fingerprint,
            "open_question_ids": list(self.open_question_ids),
            "unsatisfied_requirement_ids": list(self.unsatisfied_requirement_ids),
        }


def _checkpoint_from_execution(execution: OrchestratorExecution) -> V2Checkpoint:
    open_ids = tuple(
        sorted(
            str(q.get("question_id"))
            for q in execution.questions
            if q.get("status") == "open"
        )
    )
    unsatisfied = tuple(
        sorted(
            a.requirement_id
            for a in execution.orchestration.availability
            if not a.satisfied
        )
    )
    return V2Checkpoint(
        run_id=execution.run_id,
        lifecycle_version=V2_LIFECYCLE_VERSION,
        checkpoint_version=1,
        snapshot_id=execution.snapshot_id,
        plan_digest=execution.plan_digest,
        status=execution.status,
        suspended=execution.suspended,
        wave_count=execution.wave_count,
        provider_requests=execution.provider_requests,
        content_fingerprint=execution.content_fingerprint(),
        open_question_ids=open_ids,
        unsatisfied_requirement_ids=unsatisfied,
    )


class V2RunBoundary:
    """The lifecycle boundary for one run (in-process; no durable V2 state)."""

    def __init__(self, db: Database, run_id: str):
        self.db = db
        self.run_id = run_id
        self._cancel = threading.Event()
        self._frozen: tuple[SpecialistPlan, EvidenceSnapshot] | None = None

    # -- plan / snapshot -------------------------------------------------
    def freeze(self) -> tuple[SpecialistPlan, EvidenceSnapshot]:
        """Build (and pin) the plan and the immutable evidence snapshot."""
        plan = plan_specialist_work(self.db, self.run_id)
        snapshot = build_evidence_snapshot(self.db, self.run_id)
        self._frozen = (plan, snapshot)
        return self._frozen

    # -- execute ---------------------------------------------------------
    def execute(
        self,
        *,
        max_workers: int = 1,
        cancel_event: threading.Event | None = None,
    ) -> OrchestratorExecution:
        plan, snapshot = self._frozen or self.freeze()
        return run_from_plan(
            self.db, plan, snapshot=snapshot, max_workers=max_workers,
            cancel_event=cancel_event if cancel_event is not None else self._cancel,
        )

    def stop(self) -> None:
        """Request cooperative cancellation (a stop before the next task runs)."""
        self._cancel.set()

    # -- checkpoint / resume --------------------------------------------
    def checkpoint(self, execution: OrchestratorExecution) -> V2Checkpoint:
        return _checkpoint_from_execution(execution)

    def resume(
        self, checkpoint: V2Checkpoint, *, max_workers: int = 1
    ) -> OrchestratorExecution:
        """Re-derive and re-run, failing closed on changed input or version.

        The V2 runtime writes nothing, so resume is re-derivation from the
        authoritative canonical evidence. It refuses to proceed when:

        * the stored checkpoint was produced by another lifecycle version;
        * the source/fingerprint changed (the pinned snapshot id no longer
          matches the live evidence); or
        * the plan inputs changed (a different plan digest — e.g. a changed
          analysis version or a changed evidence prerequisite).

        On success the re-derived execution's ``content_fingerprint`` must equal
        the checkpoint's (idempotence) — a differing fingerprint is a
        deterministic-replay violation and is surfaced rather than accepted.
        """
        if checkpoint.lifecycle_version != V2_LIFECYCLE_VERSION:
            raise V2LifecycleError(
                f"checkpoint lifecycle {checkpoint.lifecycle_version!r} != "
                f"{V2_LIFECYCLE_VERSION!r}"
            )
        if checkpoint.run_id != self.run_id:
            raise V2LifecycleError(
                f"checkpoint run {checkpoint.run_id!r} != {self.run_id!r}"
            )
        plan = plan_specialist_work(self.db, self.run_id)
        snapshot = build_evidence_snapshot(self.db, self.run_id)
        if snapshot.fingerprint() != checkpoint.snapshot_id:
            raise V2LifecycleError(
                "source evidence changed since the checkpoint; refusing to resume "
                "(start a new analysis instead)"
            )
        if plan.fingerprint() != checkpoint.plan_digest:
            raise V2LifecycleError(
                "the analysis plan changed since the checkpoint (incompatible "
                "analysis version or evidence prerequisites); refusing to resume"
            )
        self._frozen = (plan, snapshot)
        # A resume is a fresh re-derivation; a prior ``stop()`` must not turn it
        # into a cancelled (non-reproducible) run, so it gets its own event and
        # the reproducibility guarantee is always enforced below.
        execution = run_from_plan(
            self.db, plan, snapshot=snapshot, max_workers=max_workers,
            cancel_event=threading.Event(),
        )
        if execution.content_fingerprint() != checkpoint.content_fingerprint:
            raise V2LifecycleError(
                "resumed execution is not byte-reproducible against the checkpoint"
            )
        return execution

    # -- aggregate status ------------------------------------------------
    def status(self, execution: OrchestratorExecution) -> dict[str, Any]:
        """A progress/status view (no provider request, nothing persisted)."""
        checkpoint = self.checkpoint(execution)
        return {
            **checkpoint.to_dict(),
            "coverage": {c.scope_key: c.completeness for c in execution.coverage},
            "candidate_count": len(execution.synthesis.candidates),
            # An in-process orchestration returns only once it has finished; any
            # terminal status (including ``insufficient`` — finished with open
            # questions) means it is not running.
            "running": execution.status
            not in ("completed", "insufficient", "error", "cancelled"),
        }
