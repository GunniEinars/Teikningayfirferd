"""V2 Phase 6 — durable task and evidence lifecycle (off by default).

This is the **smallest reliable path** that connects the V2 orchestrator to the
*existing* durable execution infrastructure. It deliberately:

* adds **no scheduler** — the caller (an existing controller loop or a test)
  drives the work one step at a time through :meth:`V2DurableRun.next_pending`,
  :meth:`claim` and :meth:`commit`;
* adds **no second database** — every write goes through the *same*
  :class:`~bim_engine.storage.Database` connection and the *same*
  ``BEGIN IMMEDIATE`` transaction boundary the rest of the engine uses;
* adds **no migration** — the two additive tables are created lazily by
  :func:`ensure_v2_durable_schema`, which only runs when a caller explicitly
  enables the durable runtime. An installed production database is untouched
  unless V2 durability is explicitly activated.

The lifecycle guarantees implemented and tested here:

* **Stable identity.** A requirement is persisted under
  ``(run_id, requirement_id, plan_digest)``; a model/provider result under its
  ``request_fingerprint``. Every read/write is scoped to the run, so two runs can
  never contaminate one another. Re-planning the same run with a **different**
  plan digest or evidence snapshot **fails closed** (start a new ``run_id``) — it
  can never silently orphan committed work and re-execute it.
* **Persisted evidence + version compatibility.** The checkpoint pins the
  lifecycle version, plan digest and evidence-snapshot id; a resume against a
  changed snapshot or an incompatible version **fails closed**.
* **Exactly-once durable commitment.** A result is committed once; a repeated
  commit is idempotent (the stored fingerprint is returned unchanged), a
  ``cancelled`` task can never be committed, and a terminal-state marker can never
  demote a committed row. A resume or retry can never duplicate completed work
  (including model work).
* **Idempotent retry / crash-safe recovery.** A ``running`` row surviving a crash
  is reset to ``pending`` by :meth:`recover` and re-executed; ``completed`` rows
  are never reverted.
* **Explicit states.** ``pending`` / ``running`` / ``completed`` / ``failed`` /
  ``blocked`` / ``deferred`` / ``cancelled``, plus ``uncertain`` for an external
  request that may have been dispatched and billed without a durably committed
  response (Stage 4C-1).
* **Correct pause / stop / resume.** ``pause`` records a cooperative operator
  request (``pausing`` while a pass is live, then ``paused`` when it settles);
  ``stop`` is non-destructive (it resets in-flight work so nothing is stranded and
  ``resume`` continues); ``cancel`` is the terminal abandon; resume re-derives
  unfinished work and re-runs only what is still pending.
* **No automatic replay of an uncertain paid request.** A ``running`` provider
  intent that survives a crash is recovered as ``uncertain``; it is never
  re-dispatched automatically. Only an explicit :meth:`V2DurableRun.release_uncertain`
  (an operator decision) turns it back into retryable work.
* **Deterministic coverage reconstruction.** Coverage/status are recomputed from
  the committed rows in stable ``requirement_id`` order, never trusted from a
  caller.
* **Human-review provenance preserved.** Every committed result keeps its
  evidence refs, skill id/version and producer provenance.

This module is **off by default** (:data:`V2_DURABLE_ENABLED`) and imported by no
production path.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .constants import PROVIDER_NULL, PROVIDER_SCRIPTED
from .index_store import stable_hash
from .storage import Database, utcnow

#: ``1.1.0`` (Stage 4C-1R): the durable attempt contract distinguishes a
#: definitively-not-dispatched failure from a possibly-transmitted (``uncertain``)
#: one, and uncertain release is request-scoped. A pre-remediation reader (1.0.0)
#: must not interpret these states, and this reader refuses a 1.0.0 run.
V2_DURABLE_VERSION = "1.1.0"
#: The additive JSON attempt-history/provenance format persisted on provider rows.
#: ``1.1.0`` (Stage 4C-1R2): a definitively unsent attempt is recorded but does
#: not consume the external request/retry counters, and the accounting projection
#: derives cumulative categories from the append-only history rather than from the
#: final logical-request row. A ``1.0.0`` history is still readable; a row without
#: usable attempt evidence is reported with a documented limited classification.
V2_PROVIDER_ATTEMPT_FORMAT_VERSION = "1.1.0"
#: The derived accounting-envelope contract. It is not persisted per row; it names
#: the projection semantics so a consumer can distinguish cumulative historical
#: accounting from the current logical-request status. ``1.1.1`` (Stage
#: 4C-1R2-F1) corrects only the derived projection: a synthetic
#: ``reclassified_legacy_unknown`` marker is *incomplete* historical evidence, so
#: the durable attempt counter is reconciled instead of replacing it. The persisted
#: attempt-history format is unchanged (still ``1.1.0``).
V2_PROVIDER_ACCOUNTING_VERSION = "1.1.1"
#: The durable runtime activates only when a caller opts in explicitly.
V2_DURABLE_ENABLED = False

# Lifecycle states (a superset of the in-process orchestrator statuses).
STATE_PENDING = "pending"
STATE_RUNNING = "running"
STATE_COMPLETED = "completed"
STATE_FAILED = "failed"
STATE_BLOCKED = "blocked"
STATE_DEFERRED = "deferred"
STATE_CANCELLED = "cancelled"
#: An *external* request may have been transmitted (and billed) but no durable
#: response was committed. It is deliberately not retryable automatically.
STATE_UNCERTAIN = "uncertain"
V2_TASK_STATES = (
    STATE_PENDING, STATE_RUNNING, STATE_COMPLETED, STATE_FAILED,
    STATE_BLOCKED, STATE_DEFERRED, STATE_CANCELLED, STATE_UNCERTAIN,
)
#: A task in one of these states is terminal: it may not be re-opened or
#: committed.
V2_TERMINAL_STATES = (STATE_COMPLETED, STATE_CANCELLED)

# ---------------------------------------------------------------------------
# Persisted provider-attempt classification (Stage 4C-1R)
# ---------------------------------------------------------------------------
#
# A provider row's JSON payload carries an append-only ``attempt_history`` and a
# current ``attempt_class``. The class answers one question: *is a retry provably
# free of a possible second billing?* It is persisted with the attempt, because a
# later reader must never have to guess from a transient exception type.
#: The request was never transmitted (a pre-send pause, a local refusal, or an
#: abandoned reservation). Safe to retry.
ATTEMPT_NOT_DISPATCHED = "not_dispatched"
#: A response was received (even if malformed/unusable/truncated). The transport
#: is known, so this is a retryable failure, not transport uncertainty.
ATTEMPT_RESPONSE_RECEIVED = "response_received"
#: The request may have been transmitted (timeout, ambiguous connection failure,
#: crash/exception after the dispatch intent). Never retried automatically.
ATTEMPT_TRANSMISSION_UNKNOWN = "transmission_unknown"
#: The intent was persisted but the provider call has not returned yet.
ATTEMPT_IN_FLIGHT = "in_flight"
#: An operator explicitly released a prior ``uncertain`` attempt for one retry.
ATTEMPT_RELEASED = "released_for_retry"
#: Classes for which ``begin_provider_attempt`` may start a new attempt. A
#: missing/unrecognised class (a pre-remediation row) is deliberately *not* here.
SAFE_RETRY_ATTEMPT_CLASSES = (
    ATTEMPT_NOT_DISPATCHED, ATTEMPT_RESPONSE_RECEIVED, ATTEMPT_RELEASED,
)

#: Run-level statuses.
RUN_PLANNED = "planned"
RUN_RUNNING = "running"
#: A cooperative pause request has been accepted and the live pass is settling
#: in-flight work at its next safe checkpoint. It never means "finished".
RUN_PAUSING = "pausing"
RUN_PAUSED = "paused"
RUN_STOPPED = "stopped"
#: A terminal abandon (distinct from a resumable ``RUN_STOPPED``): a cancelled
#: run can never be resumed or committed.
RUN_CANCELLED = "cancelled"
RUN_COMPLETED = "completed"
RUN_INSUFFICIENT = "insufficient"
#: A pass raised or could not produce a truthful result. Distinct from
#: ``insufficient`` (the work ran but engineering coverage is incomplete).
RUN_ERROR = "error"

#: Statuses that represent a finished engineering outcome. A pause request must
#: never overwrite one of these (it would misrepresent a finished run as paused).
RUN_ENGINEERING_TERMINAL = (RUN_COMPLETED, RUN_INSUFFICIENT, RUN_ERROR, RUN_CANCELLED)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS v2_orchestration_runs (
    run_id             TEXT PRIMARY KEY,
    lifecycle_version  TEXT NOT NULL,
    orchestrator_version TEXT NOT NULL,
    plan_digest        TEXT NOT NULL,
    snapshot_id        TEXT NOT NULL,
    status             TEXT NOT NULL,
    paused             INTEGER NOT NULL DEFAULT 0,
    stopped            INTEGER NOT NULL DEFAULT 0,
    suspended          INTEGER NOT NULL DEFAULT 0,
    last_error         TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS v2_requirement_results (
    run_id             TEXT NOT NULL,
    requirement_id     TEXT NOT NULL,
    plan_digest        TEXT NOT NULL,
    wave               INTEGER NOT NULL DEFAULT 0,
    priority           INTEGER NOT NULL DEFAULT 100,
    skill_id           TEXT,
    skill_version      TEXT,
    scope              TEXT,
    page_uid           TEXT,
    target_page_uid    TEXT,
    status             TEXT NOT NULL,
    attempts           INTEGER NOT NULL DEFAULT 0,
    result_fingerprint TEXT,
    result_json        TEXT,
    error              TEXT,
    claimed_at         TEXT,
    completed_at       TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    PRIMARY KEY (run_id, requirement_id, plan_digest)
);
CREATE INDEX IF NOT EXISTS idx_v2_results_pending
    ON v2_requirement_results(run_id, plan_digest, status, priority, requirement_id);
CREATE TABLE IF NOT EXISTS v2_questions (
    run_id             TEXT NOT NULL,
    plan_digest        TEXT NOT NULL,
    question_id        TEXT NOT NULL,
    origin             TEXT,
    status             TEXT NOT NULL,
    page_uid           TEXT,
    subject_key        TEXT,
    advisory           INTEGER NOT NULL DEFAULT 0,
    statement          TEXT,
    payload_json       TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    PRIMARY KEY (run_id, plan_digest, question_id)
);
CREATE INDEX IF NOT EXISTS idx_v2_questions_run
    ON v2_questions(run_id, plan_digest, status, advisory, question_id);
"""


class V2DurableError(RuntimeError):
    """Raised when a durable lifecycle operation cannot be safely performed."""


def ensure_v2_durable_schema(db: Database) -> None:
    """Create the additive V2 lifecycle tables if they do not exist.

    Additive and idempotent: it never alters an existing table or row. A caller
    must opt in (``V2_DURABLE_ENABLED`` or an explicit call) before any installed
    database can be changed.
    """
    for statement in (s.strip() for s in _SCHEMA.split(";")):
        if statement:
            db.conn.execute(statement)
    # Additive columns for databases created before the plan projection carried
    # scope/page identity. Existing rows keep NULL (unknown) rather than being
    # guessed; only newly planned requirements gain the explicit projection.
    run_columns = {
        str(row["name"])
        for row in db.conn.execute("PRAGMA table_info(v2_orchestration_runs)")
    }
    if "last_error" not in run_columns:
        db.conn.execute(
            "ALTER TABLE v2_orchestration_runs ADD COLUMN last_error TEXT"
        )
    existing = {
        str(row["name"])
        for row in db.conn.execute("PRAGMA table_info(v2_requirement_results)")
    }
    for column in ("scope", "page_uid", "target_page_uid"):
        if column not in existing:
            db.conn.execute(
                f"ALTER TABLE v2_requirement_results ADD COLUMN {column} TEXT"
            )
    db.conn.commit()


def _load_attempt_payload(raw: Any) -> dict[str, Any]:
    """Parse a provider row's additive JSON payload (never fail on legacy bytes)."""
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return dict(value) if isinstance(value, Mapping) else {}


def _append_attempt_history(
    payload: Mapping[str, Any], entry: Mapping[str, Any]
) -> dict[str, Any]:
    """Return ``payload`` with one append-only attempt-history entry.

    The history is bounded so a pathological retry loop cannot grow a row without
    limit. It is additive JSON: no schema/migration is required, and a legacy row
    (which has no history) remains readable.
    """
    merged = dict(payload)
    history = merged.get("attempt_history")
    history = list(history) if isinstance(history, list) else []
    history.append(dict(entry))
    merged["attempt_history"] = history[-100:]
    merged["attempt_format_version"] = V2_PROVIDER_ATTEMPT_FORMAT_VERSION
    return merged


@dataclass
class _AttemptHistorySummary:
    """Cumulative attempt categories derived from one row's append-only history.

    The physical attempt is the unit. An ``in_flight`` reservation is paired with
    the next terminal outcome; an unmatched reservation is a currently unresolved
    possible transmission (a live in-flight call or a crash that has not yet been
    reclassified). A ``not_dispatched`` outcome is recorded but is *not* an
    external attempt and never consumes a request/retry allowance.
    """

    external_attempts: int = 0
    confirmed_response_attempts: int = 0
    failed_attempts: int = 0
    uncertain_attempts: int = 0
    not_dispatched_attempts: int = 0
    released_attempts: int = 0
    unclassified_attempts: int = 0
    unresolved_possible_attempts: int = 0
    physical_entries: int = 0
    #: Synthetic ``reclassified_legacy_unknown`` entries. They stand in for an
    #: unknown number of earlier attempts that are *not* individually recorded, so
    #: a history containing them is never complete historical evidence.
    legacy_marker_entries: int = 0
    history_truncated: bool = False
    has_usage: bool = False
    priced_external_attempts: int = 0
    measured_outcomes: int = 0
    measured_cost: float = 0.0
    measured_cost_seen: bool = False
    uncertain_cost: float = 0.0
    uncertain_cost_seen: bool = False
    usage_totals: dict[str, int] = field(
        default_factory=lambda: {
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "images": 0,
        }
    )


def _add_history_usage(
    summary: _AttemptHistorySummary,
    usage: Any,
    *,
    measured: bool,
    live: bool,
) -> None:
    """Accumulate one attempt's usage/cost evidence into ``summary``.

    Only a live row can contribute real spend. A measured (known-response) attempt
    contributes measured tokens/cost; a possibly-transmitted (uncertain) attempt
    contributes only *tentative* cost, never confirmed spend. A not-dispatched
    attempt contributes nothing.
    """
    if not live or not isinstance(usage, Mapping) or not usage:
        return
    summary.has_usage = True
    for key in summary.usage_totals:
        try:
            summary.usage_totals[key] += int(usage.get(key) or 0)
        except (TypeError, ValueError):
            continue
    cost = usage.get("cost_estimate")
    if cost is None:
        return
    try:
        amount = float(cost)
    except (TypeError, ValueError):
        return
    summary.priced_external_attempts += 1
    if measured:
        summary.measured_cost += amount
        summary.measured_cost_seen = True
        summary.measured_outcomes += 1
    else:
        summary.uncertain_cost += amount
        summary.uncertain_cost_seen = True


def _summarize_attempt_history(
    payload: Mapping[str, Any], *, live: bool
) -> _AttemptHistorySummary:
    """Classify one provider row's physical attempts from its durable history.

    Returns an empty summary (``physical_entries == 0``) when the row has no
    usable attempt evidence; the caller then applies the documented legacy
    fallback. The classification never uses the final row state as a substitute
    for what happened during earlier attempts.
    """
    summary = _AttemptHistorySummary()
    history = payload.get("attempt_history")
    if not isinstance(history, list) or not history:
        return summary
    summary.history_truncated = len(history) >= 100
    pending = 0
    for entry in history:
        if not isinstance(entry, Mapping):
            continue
        outcome = str(entry.get("outcome") or "")
        attempt_class = str(entry.get("attempt_class") or "")
        usage = entry.get("usage")
        if outcome == "in_flight" or (
            not outcome and attempt_class == ATTEMPT_IN_FLIGHT
        ):
            # A reservation, not yet a terminal outcome. It becomes external /
            # possibly external only when paired with a terminal entry (or left
            # unmatched because it is still in flight).
            pending += 1
            summary.physical_entries += 1
            continue
        if outcome == "committed":
            pending = max(0, pending - 1)
            summary.physical_entries += 1
            summary.external_attempts += 1
            summary.confirmed_response_attempts += 1
            _add_history_usage(summary, usage, measured=True, live=live)
        elif outcome in ("failed", "not_dispatched"):
            pending = max(0, pending - 1)
            summary.physical_entries += 1
            if attempt_class == ATTEMPT_NOT_DISPATCHED:
                # A local pre-transmission refusal: recorded, never billed.
                summary.not_dispatched_attempts += 1
            elif attempt_class == ATTEMPT_TRANSMISSION_UNKNOWN:
                summary.external_attempts += 1
                summary.uncertain_attempts += 1
                _add_history_usage(summary, usage, measured=False, live=live)
            else:
                # A known response (malformed/unusable/HTTP error): the transport
                # is confirmed even though the content was unusable.
                summary.external_attempts += 1
                summary.confirmed_response_attempts += 1
                summary.failed_attempts += 1
                _add_history_usage(summary, usage, measured=True, live=live)
        elif outcome == "uncertain":
            pending = max(0, pending - 1)
            summary.physical_entries += 1
            summary.external_attempts += 1
            summary.uncertain_attempts += 1
            _add_history_usage(summary, usage, measured=False, live=live)
        elif outcome == "abandoned_before_send":
            pending = max(0, pending - 1)
            summary.physical_entries += 1
            summary.not_dispatched_attempts += 1
        elif outcome == "released":
            # An operator authorization for a future retry. It is not an attempt
            # and cannot change the outcome of the original transmission.
            summary.released_attempts += 1
        elif outcome == "reclassified_legacy_unknown":
            # A legacy row conservatively reclassified as possibly transmitted.
            # That earlier physical attempt is not present in the history, so it is
            # counted once here as a historically uncertain/limited attempt. The
            # marker is *not* proof that the row's older attempts were recorded;
            # the caller reconciles the durable counter for the unrepresented gap.
            summary.physical_entries += 1
            summary.external_attempts += 1
            summary.uncertain_attempts += 1
            summary.unclassified_attempts += 1
            summary.legacy_marker_entries += 1
        else:
            # An unrecognised terminal marker is treated conservatively as a
            # possible external attempt rather than silently dropped.
            pending = max(0, pending - 1)
            summary.physical_entries += 1
            summary.external_attempts += 1
            summary.unclassified_attempts += 1
    # A surviving reservation (a live in-flight call or a crash not yet
    # reclassified by recovery) is a possible external transmission.
    summary.unresolved_possible_attempts = pending
    summary.external_attempts += pending
    return summary


def _insert_release_audit(
    cur: Any,
    *,
    run_id: str,
    request_fingerprint: str,
    requirement_id: str,
    attempts: int,
    reason: str,
    authorized_by: str,
    released_at: str,
) -> None:
    """Write the release decision into the existing ``run_events`` audit trail.

    Deliberately called *inside* the caller's write transaction so the state
    transition and its audit record commit atomically: there is no successful
    release without its corresponding operator-decision event.
    """
    cur.execute(
        "INSERT INTO run_events(run_id, ts, kind, detail) VALUES (?, ?, ?, ?)",
        (
            run_id,
            released_at,
            "v2_uncertain_released",
            json.dumps(
                {
                    "decision": "release_uncertain_for_retry",
                    "authorized_by": authorized_by,
                    "request_fingerprint": request_fingerprint,
                    "requirement_id": requirement_id,
                    "attempts_at_release": int(attempts),
                    "reason": reason,
                    "released_at": released_at,
                },
                sort_keys=True,
                ensure_ascii=False,
            ),
        ),
    )


@dataclass(frozen=True)
class V2DurableCheckpoint:
    """A versioned, persisted checkpoint of one durable orchestration."""

    run_id: str
    lifecycle_version: str
    orchestrator_version: str
    plan_digest: str
    snapshot_id: str
    status: str
    paused: bool
    stopped: bool
    suspended: bool

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "lifecycle_version": self.lifecycle_version,
            "orchestrator_version": self.orchestrator_version,
            "plan_digest": self.plan_digest,
            "snapshot_id": self.snapshot_id,
            "status": self.status,
            "paused": self.paused,
            "stopped": self.stopped,
            "suspended": self.suspended,
        }


@dataclass(frozen=True)
class V2Task:
    """One durable, claimable analysis requirement."""

    requirement_id: str
    run_id: str
    plan_digest: str
    wave: int
    priority: int
    skill_id: str | None
    skill_version: str | None
    status: str
    attempts: int

    @classmethod
    def from_row(cls, row: Any) -> "V2Task":
        return cls(
            requirement_id=str(row["requirement_id"]),
            run_id=str(row["run_id"]),
            plan_digest=str(row["plan_digest"]),
            wave=int(row["wave"]),
            priority=int(row["priority"]),
            skill_id=row["skill_id"],
            skill_version=row["skill_version"],
            status=str(row["status"]),
            attempts=int(row["attempts"]),
        )


class V2DurableRun:
    """The durable lifecycle boundary for one run (no scheduler of its own)."""

    def __init__(
        self,
        db: Database,
        run_id: str,
        *,
        lifecycle_version: str = V2_DURABLE_VERSION,
        ensure_schema: bool = True,
    ):
        self.db = db
        self.run_id = run_id
        self.lifecycle_version = lifecycle_version
        # Read-only status/progress paths must never create tables (they may hold
        # a read-only connection). Every write path keeps the default (additive,
        # idempotent) schema creation.
        if ensure_schema:
            ensure_v2_durable_schema(db)

    # -- planning --------------------------------------------------------
    def plan(
        self,
        *,
        plan_digest: str,
        snapshot_id: str,
        orchestrator_version: str,
        requirements: Sequence[tuple[int, Any]],
    ) -> int:
        """Persist the plan's requirements as durable pending tasks.

        ``requirements`` is a sequence of ``(wave, requirement)`` pairs; the wave
        (dependency level) becomes the claim priority, so a claim always returns
        the open, dependency-safe wave first. Idempotent: re-planning the same
        ``(run_id, requirement_id, plan_digest)`` inserts nothing.

        **Fail closed on a changed plan or evidence snapshot.** Once a run exists,
        re-planning it with a different ``plan_digest`` or ``snapshot_id`` would
        orphan committed results and re-execute completed work, so it raises
        :class:`V2DurableError`; an intentional replan must use a new ``run_id``.
        """
        now = utcnow()
        inserted = 0
        with self.db.transaction() as cur:
            # The fail-closed guard is read *inside* the write transaction
            # (``BEGIN IMMEDIATE``), so two concurrent planners for the same
            # ``run_id`` cannot race the check and silently replace each other's
            # plan digest/snapshot (which would strand any committed work).
            existing = cur.execute(
                "SELECT lifecycle_version, plan_digest, snapshot_id, status "
                "FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if existing is not None:
                if str(existing["status"]) == RUN_CANCELLED:
                    raise V2DurableError(
                        "refusing to replan a terminally cancelled run; start a new "
                        "run_id"
                    )
                if str(existing["lifecycle_version"]) != self.lifecycle_version:
                    raise V2DurableError(
                        "refusing to replan an existing run with a different lifecycle "
                        "version; start a new run_id"
                    )
                if str(existing["plan_digest"]) != plan_digest:
                    raise V2DurableError(
                        "refusing to replan an existing run with a different plan digest; "
                        "start a new run_id (this prevents orphaning committed work)"
                    )
                if str(existing["snapshot_id"]) != snapshot_id:
                    raise V2DurableError(
                        "refusing to replan an existing run whose source evidence changed; "
                        "start a new run_id"
                    )
            cur.execute(
                """
                INSERT INTO v2_orchestration_runs (run_id, lifecycle_version,
                    orchestrator_version, plan_digest, snapshot_id, status, paused,
                    stopped, suspended, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    lifecycle_version = excluded.lifecycle_version,
                    orchestrator_version = excluded.orchestrator_version,
                    plan_digest = excluded.plan_digest,
                    snapshot_id = excluded.snapshot_id,
                    updated_at = excluded.updated_at
                """,
                (self.run_id, self.lifecycle_version, orchestrator_version,
                 plan_digest, snapshot_id, RUN_PLANNED, now, now),
            )
            for wave, req in requirements:
                wave = int(wave)
                cur.execute(
                    """
                    INSERT OR IGNORE INTO v2_requirement_results (run_id,
                        requirement_id, plan_digest, wave, priority, skill_id,
                        skill_version, scope, page_uid, target_page_uid, status,
                        attempts, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        self.run_id, str(req.requirement_id), plan_digest, wave,
                        wave, getattr(req, "skill_id", None),
                        getattr(req, "skill_version", None),
                        getattr(req, "scope", None),
                        getattr(req, "page_uid", None),
                        getattr(req, "target_page_uid", None),
                        STATE_PENDING, now, now,
                    ),
                )
                inserted += cur.rowcount
        return inserted

    # -- run lifecycle ----------------------------------------------------
    def begin_execution(self) -> None:
        """Transition the run row to ``running`` before any analysis work.

        A cancelled run is terminal and refuses the transition. A later pass over
        the same run (e.g. the localized escalation pass) legitimately moves a
        completed/insufficient row back to ``running``; the final pass then writes
        the truthful terminal state.
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            now = utcnow()
            cur.execute(
                "UPDATE v2_orchestration_runs SET status = ?, paused = 0, stopped = 0, "
                "last_error = NULL, updated_at = ? WHERE run_id = ?",
                (RUN_RUNNING, now, self.run_id),
            )

    def finish_execution(
        self, *, execution_status: str, engineering_complete: bool
    ) -> str:
        """Write the truthful terminal run-level status.

        A technically completed execution with open mandatory engineering work is
        ``insufficient``, never ``completed``. Execution errors and cancellation
        are preserved as their own terminal states.
        """
        status = str(execution_status or "")
        if status == "paused":
            terminal = RUN_PAUSED
        elif status == STATE_CANCELLED:
            # A cooperative Stop is resumable (V1 parity). The terminal abandon is
            # the explicit ``cancel()``, which writes RUN_CANCELLED itself.
            terminal = RUN_STOPPED
        elif status == "error":
            terminal = RUN_ERROR
        elif status in (STATE_COMPLETED, RUN_INSUFFICIENT) and engineering_complete:
            terminal = RUN_COMPLETED
        elif status in (STATE_COMPLETED, RUN_INSUFFICIENT):
            terminal = RUN_INSUFFICIENT
        else:
            terminal = RUN_INSUFFICIENT
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            current = cur.execute(
                "SELECT status, paused, stopped FROM v2_orchestration_runs "
                "WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if current is not None and int(current["stopped"] or 0):
                terminal = RUN_STOPPED
            elif current is not None and int(current["paused"] or 0):
                # A pause requested while the pass was running is an operator
                # decision, not an engineering result; it must not be overwritten.
                terminal = RUN_PAUSED
            elif self._uncertain_count() > 0 and terminal == RUN_COMPLETED:
                # An external request may have been transmitted without a durable
                # response: the run can never be reported as a completed review.
                terminal = RUN_INSUFFICIENT
            cur.execute(
                "UPDATE v2_orchestration_runs SET status = ?, "
                "stopped = CASE WHEN ? = ? THEN 1 ELSE stopped END, updated_at = ? "
                "WHERE run_id = ?",
                (terminal, terminal, RUN_STOPPED, utcnow(), self.run_id),
            )
        return terminal

    def mark_run_failed(self, reason: str) -> None:
        """Record a pass-level failure without pretending the work completed."""
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                "UPDATE v2_orchestration_runs SET status = ?, last_error = ?, "
                "updated_at = ? WHERE run_id = ?",
                (RUN_ERROR, str(reason)[:2000], utcnow(), self.run_id),
            )

    # -- question ledger --------------------------------------------------
    def persist_questions(
        self, questions: Sequence[Mapping[str, Any]], *, plan_digest: str | None = None
    ) -> int:
        """Persist the *complete* question set for this run.

        The run event may carry only a bounded preview; the canonical list lives
        here, keyed by run + plan + question id. A replay replaces the current
        set atomically; question ids and their open/resolved state are preserved.
        """
        from .orchestration import ADVISORY_QUESTION_ORIGINS

        digest = plan_digest or self._plan_digest()
        now = utcnow()
        rows = 0
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                "DELETE FROM v2_questions WHERE run_id = ? AND plan_digest = ?",
                (self.run_id, digest),
            )
            for q in questions:
                qid = str(q.get("question_id") or "")
                if not qid:
                    continue
                advisory = str(q.get("origin") or "") in ADVISORY_QUESTION_ORIGINS
                cur.execute(
                    """
                    INSERT INTO v2_questions (run_id, plan_digest, question_id,
                        origin, status, page_uid, subject_key, advisory, statement,
                        payload_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        self.run_id, digest, qid, q.get("origin"),
                        str(q.get("status") or "open"), q.get("page_uid"),
                        q.get("subject_key"), int(advisory),
                        str(q.get("statement") or ""),
                        json.dumps(dict(q), sort_keys=True, ensure_ascii=False,
                                   default=str),
                        now, now,
                    ),
                )
                rows += 1
        return rows

    def questions(self) -> tuple[dict[str, Any], ...]:
        """Every durably persisted question, in deterministic id order."""
        digest = self._plan_digest()
        return tuple(
            json.loads(row["payload_json"] or "{}")
            for row in self.db.conn.execute(
                "SELECT payload_json FROM v2_questions "
                "WHERE run_id = ? AND plan_digest = ? ORDER BY question_id",
                (self.run_id, digest),
            )
        )

    def question_counts(self) -> dict[str, int]:
        """Mandatory/advisory and open/resolved counts from the durable ledger."""
        digest = self._plan_digest()
        out = {"total": 0, "open": 0, "resolved": 0, "advisory": 0, "mandatory": 0}
        for row in self.db.conn.execute(
            "SELECT advisory, status, COUNT(*) n FROM v2_questions "
            "WHERE run_id = ? AND plan_digest = ? GROUP BY advisory, status",
            (self.run_id, digest),
        ):
            n = int(row["n"])
            out["total"] += n
            out["advisory" if int(row["advisory"]) else "mandatory"] += n
            if str(row["status"]) == "open":
                out["open"] += n
            elif str(row["status"]) == "resolved":
                out["resolved"] += n
        return out

    # -- claims / execution ----------------------------------------------
    def next_pending(self, *, include_failed: bool = False) -> V2Task | None:
        plan_digest = self._plan_digest()  # enforces existence + lifecycle version
        if self._run_status() == RUN_CANCELLED:
            # A terminally cancelled run offers no work: nothing may be claimed and
            # no new row may be committed into it (fail closed).
            return None
        statuses = [STATE_PENDING] + ([STATE_FAILED] if include_failed else [])
        ph = ",".join("?" for _ in statuses)
        row = self.db.conn.execute(
            f"SELECT * FROM v2_requirement_results WHERE run_id = ? AND plan_digest = ? "
            f"AND status IN ({ph}) ORDER BY priority, requirement_id LIMIT 1",
            (self.run_id, plan_digest, *statuses),
        ).fetchone()
        return V2Task.from_row(row) if row is not None else None

    def claim(self, requirement_id: str) -> V2Task | None:
        """Atomically claim one pending (or failed, for retry) task, or ``None``.

        ``BEGIN IMMEDIATE`` plus the status guard means two callers can never
        claim the same task at once. A ``failed`` task may also be claimed, so a
        transient failure surfaced by ``next_pending(include_failed=True)`` can
        actually be retried through the documented claim -> execute -> commit
        loop (attempts are incremented on each claim).
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, attempts = attempts + 1, "
                "claimed_at = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
                "AND status IN (?, ?)",
                (STATE_RUNNING, utcnow(), utcnow(), self.run_id,
                 self._plan_digest(), requirement_id, STATE_PENDING, STATE_FAILED),
            )
            if cur.rowcount != 1:
                return None
            row = cur.execute(
                "SELECT * FROM v2_requirement_results WHERE run_id = ? "
                "AND plan_digest = ? AND requirement_id = ?",
                (self.run_id, self._plan_digest(), requirement_id),
            ).fetchone()
        return V2Task.from_row(row)

    def commit(self, requirement_id: str, result: Mapping[str, Any]) -> str:
        """Commit one task's result exactly once; return its stable fingerprint.

        A repeated commit for the same task is idempotent: the original
        fingerprint is returned and the stored result is unchanged. A ``cancelled``
        task can never be committed, so a cancelled run cannot be silently
        resurrected. A terminally cancelled *run* refuses every commit (fail
        closed), so no new result — including a provider result — can enter it.
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            return self._commit_in_tx(cur, requirement_id, result)

    def _result_fingerprint(self, requirement_id: str, result: Mapping[str, Any]) -> str:
        return stable_hash(
            "v2-requirement-result", self.lifecycle_version, self._plan_digest(),
            requirement_id, json.dumps(dict(result), sort_keys=True, ensure_ascii=False,
                                       separators=(",", ":"), default=str),
        )

    def _commit_in_tx(self, cur: Any, requirement_id: str, result: Mapping[str, Any]) -> str:
        """The commit body, executed inside the caller's write transaction."""
        fingerprint = self._result_fingerprint(requirement_id, result)
        existing = cur.execute(
            "SELECT status, result_fingerprint, skill_id, result_json "
            "FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
            (self.run_id, self._plan_digest(), requirement_id),
        ).fetchone()
        if existing is None:
            raise V2DurableError(
                f"cannot commit unknown requirement {requirement_id!r} "
                f"for run {self.run_id!r} plan {self._plan_digest()!r}"
            )
        if existing["status"] == STATE_COMPLETED:
            # Already committed: never overwrite (exactly-once).
            return str(existing["result_fingerprint"])
        if existing["status"] == STATE_CANCELLED:
            raise V2DurableError(
                f"refusing to commit cancelled requirement {requirement_id!r}"
            )
        now = utcnow()
        # A provider row's ``attempts`` counts every external attempt that did not
        # produce the committed result. The intent was already counted before
        # dispatch, so a successful commit releases exactly one attempt:
        # ``SUM(attempts) + COUNT(completed)`` then counts every call exactly once
        # (prior failed/uncertain attempts are preserved, never reset).
        is_provider = str(existing["skill_id"] or "") == "provider_visual_read"
        attempts_expr = (
            "CASE WHEN attempts > 0 THEN attempts - 1 ELSE 0 END"
            if is_provider
            else "attempts"
        )
        stored = dict(result)
        if is_provider:
            # Preserve every prior uncertain/failed attempt (and the explicit
            # release decision) across a successful retry. The committed result is
            # one more append-only history entry, so cumulative accounting can see
            # both the earlier unknown attempt and the final measured response.
            prior = _load_attempt_payload(existing["result_json"])
            stored = _append_attempt_history(
                {**prior, **stored},
                {
                    "outcome": "committed",
                    "attempt_class": ATTEMPT_RESPONSE_RECEIVED,
                    "status": str(result.get("status") or ""),
                    "usage": dict(result.get("usage") or {}),
                    "at": now,
                },
            )
            stored["attempt_class"] = ATTEMPT_RESPONSE_RECEIVED
        cur.execute(
            f"UPDATE v2_requirement_results SET status = ?, result_fingerprint = ?, "
            f"result_json = ?, error = NULL, attempts = {attempts_expr}, "
            f"completed_at = ?, updated_at = ? "
            f"WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
            f"AND status NOT IN (?, ?)",
            (STATE_COMPLETED, fingerprint,
             json.dumps(stored, sort_keys=True, ensure_ascii=False, default=str),
             now, now, self.run_id, self._plan_digest(), requirement_id,
             STATE_COMPLETED, STATE_CANCELLED),
        )
        return fingerprint

    def mark_failed(self, requirement_id: str, error: str) -> None:
        self._set_state(requirement_id, STATE_FAILED, error=error[:1000])

    def mark_blocked(self, requirement_id: str, reason: str) -> None:
        self._set_state(requirement_id, STATE_BLOCKED, error=reason[:1000])

    def defer(self, requirement_id: str, reason: str) -> None:
        """Record a requirement that genuinely needs more evidence (not a failure)."""
        self._set_state(requirement_id, STATE_DEFERRED, error=reason[:1000])

    def _set_state(self, requirement_id: str, state: str, *, error: str | None = None) -> None:
        if state in V2_TERMINAL_STATES:
            raise V2DurableError(
                f"refusing to mark a task {state!r} directly; use commit() or cancel()"
            )
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, error = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
                "AND status NOT IN (?, ?)",
                (state, error, utcnow(), self.run_id, self._plan_digest(),
                 requirement_id, STATE_COMPLETED, STATE_CANCELLED),
            )
            if cur.rowcount != 1:
                raise V2DurableError(
                    f"cannot mark unknown or terminal requirement {requirement_id!r} "
                    f"as {state!r}"
                )

    def reopen_deferred(self, requirement_ids: Sequence[str]) -> int:
        """Re-queue requirements previously deferred for missing evidence.

        Materializing new canonical evidence can satisfy a requirement that was
        earlier deferred ("needs more evidence"). A durable ``deferred`` row is
        *not* terminal, so re-queuing it to ``pending`` is the honest transition
        that lets its now-valid result be committed instead of leaving a stale
        "needs more evidence" row behind. Only ``deferred`` rows are touched:
        ``completed`` and ``cancelled`` are terminal and are never re-opened, and a
        terminally cancelled *run* refuses the operation entirely (fail closed).
        Returns the number of rows re-queued; re-running is idempotent.
        """
        ids = [str(r) for r in requirement_ids]
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                f"UPDATE v2_requirement_results SET status = ?, updated_at = ? "
                f"WHERE run_id = ? AND plan_digest = ? AND status = ? "
                f"AND requirement_id IN ({placeholders})",
                (STATE_PENDING, utcnow(), self.run_id, self._plan_digest(),
                 STATE_DEFERRED, *ids),
            )
            return cur.rowcount

    # -- recovery / resume -----------------------------------------------
    def recover(self) -> int:
        """Crash-safe recovery after unexpected termination.

        A ``running`` *deterministic* row can only survive a crash (a normal pass
        always commits, fails, stops or defers it), so it is re-queued ``pending``
        and may be executed again (deterministic work is idempotent).

        A ``running`` **provider** row is different: an external request may have
        been transmitted and billed even though no response was persisted. It is
        recovered as ``uncertain`` — never silently re-dispatched, and never
        counted as completed (Stage 4C-1). The run itself becomes ``stopped``
        (resumable) so a crash is distinguishable from an operator Pause.

        ``completed``/``cancelled`` rows are never touched, so recovery cannot
        duplicate or resurrect terminal work. Returns the number of deterministic
        tasks re-queued (use :meth:`provider_uncertain_count` for the uncertain
        external requests).
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            digest = self._plan_digest()
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND COALESCE(skill_id, '') != ?",
                (STATE_PENDING, utcnow(), self.run_id, digest, STATE_RUNNING,
                 "provider_visual_read"),
            )
            requeued = cur.rowcount
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, error = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND skill_id = ?",
                (
                    STATE_UNCERTAIN,
                    "external request may have been dispatched and billed without a "
                    "durably committed response; not retried automatically",
                    utcnow(), self.run_id, digest, STATE_RUNNING,
                    "provider_visual_read",
                ),
            )
            cur.execute(
                "UPDATE v2_orchestration_runs SET status = ?, stopped = 1, paused = 0, "
                "updated_at = ? WHERE run_id = ? AND status IN (?, ?, ?)",
                (RUN_STOPPED, utcnow(), self.run_id, RUN_RUNNING, RUN_PAUSING,
                 RUN_PLANNED),
            )
        return requeued

    def pause(self) -> None:
        """Accept an operator pause request for this run (idempotent).

        While a pass is live the persisted status becomes ``pausing``: the request
        is durable, but in-flight work is still settling. The live pass writes
        ``paused`` at its next safe checkpoint (:meth:`mark_paused`). A finished
        engineering result is never relabelled as paused.
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if row is None:
                raise V2DurableError(f"no durable run for {self.run_id!r}")
            current = str(row["status"])
            if current in RUN_ENGINEERING_TERMINAL:
                raise V2DurableError(
                    f"run {self.run_id!r} is {current!r}; a finished or cancelled "
                    "run cannot be paused"
                )
            status = RUN_PAUSING if current == RUN_RUNNING else RUN_PAUSED
            cur.execute(
                "UPDATE v2_orchestration_runs SET paused = 1, stopped = 0, "
                "status = ?, updated_at = ? WHERE run_id = ?",
                (status, utcnow(), self.run_id),
            )

    def mark_pausing(self) -> bool:
        """Persist ``pausing`` when the live pass observes a pause request.

        Returns ``True`` when the run was in a pausable state. A terminal
        engineering result is left untouched (a late request must not mislabel a
        finished run as paused).
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if row is None or str(row["status"]) in RUN_ENGINEERING_TERMINAL:
                return False
            cur.execute(
                "UPDATE v2_orchestration_runs SET paused = 1, stopped = 0, "
                "status = ?, updated_at = ? WHERE run_id = ?",
                (RUN_PAUSING, utcnow(), self.run_id),
            )
            return True

    def mark_paused(self) -> bool:
        """Persist the settled ``paused`` state after in-flight work is safe."""
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if row is None or str(row["status"]) in RUN_ENGINEERING_TERMINAL:
                return False
            cur.execute(
                "UPDATE v2_orchestration_runs SET paused = 1, stopped = 0, "
                "status = ?, updated_at = ? WHERE run_id = ?",
                (RUN_PAUSED, utcnow(), self.run_id),
            )
            return True

    def release_uncertain(
        self,
        *,
        request_fingerprint: str,
        reason: str,
        authorized_by: str = "local-operator",
    ) -> dict[str, Any]:
        """Explicitly release **one** ``uncertain`` request for an operator retry.

        This is the *only* way an uncertain external request becomes retryable.
        It is deliberately request-scoped: an operator decision about one possible
        transmission can never silently release unrelated uncertain work.

        Atomicity: the state transition (``uncertain`` -> ``failed`` with a
        ``released_for_retry`` attempt class) and the ``run_events`` audit record
        are written in **one** ``BEGIN IMMEDIATE`` transaction. A failed audit
        write therefore rolls the release back; there is no successful release
        without its corresponding operator-decision event.

        Release itself never sends a request. The retry still passes through the
        normal dispatch path, which re-validates the run/source binding, the live
        authorization and the remaining request ceiling.
        """
        decision_reason = str(reason or "").strip()
        if not decision_reason:
            raise V2DurableError(
                "refusing to release an uncertain request without a non-empty "
                "operator reason"
            )
        fingerprint = str(request_fingerprint or "").strip()
        if not fingerprint:
            raise V2DurableError(
                "refusing to release uncertain work without an explicit request "
                "fingerprint"
            )
        rid = _provider_requirement_id(fingerprint)
        decision_by = str(authorized_by or "").strip() or "local-operator"
        now = utcnow()
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status, attempts, result_json FROM v2_requirement_results "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
                (self.run_id, self._plan_digest(), rid),
            ).fetchone()
            if row is None:
                raise V2DurableError(
                    f"unknown external request {fingerprint!r} for run "
                    f"{self.run_id!r}; nothing was released"
                )
            status = str(row["status"])
            if status != STATE_UNCERTAIN:
                raise V2DurableError(
                    f"external request {fingerprint!r} is {status!r}, not "
                    "'uncertain'; refusing to release it"
                )
            attempts = int(row["attempts"] or 0)
            prior = _load_attempt_payload(row["result_json"])
            stored = _append_attempt_history(
                prior,
                {
                    "outcome": "released",
                    "attempt_class": ATTEMPT_RELEASED,
                    "reason": decision_reason,
                    "authorized_by": decision_by,
                    "at": now,
                },
            )
            stored["attempt_class"] = ATTEMPT_RELEASED
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, error = ?, "
                "result_json = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
                "AND status = ?",
                (
                    STATE_FAILED, decision_reason[:1000],
                    json.dumps(stored, sort_keys=True, ensure_ascii=False, default=str),
                    now, self.run_id, self._plan_digest(), rid, STATE_UNCERTAIN,
                ),
            )
            if cur.rowcount != 1:
                raise V2DurableError(
                    f"external request {fingerprint!r} changed state during release; "
                    "nothing was released"
                )
            _insert_release_audit(
                cur,
                run_id=self.run_id,
                request_fingerprint=fingerprint,
                requirement_id=rid,
                attempts=attempts,
                reason=decision_reason,
                authorized_by=decision_by,
                released_at=now,
            )
        return {
            "released": 1,
            "request_fingerprint": fingerprint,
            "requirement_id": rid,
            "attempts_at_release": attempts,
            "authorized_by": decision_by,
        }

    def stop(self) -> None:
        """Cooperative stop: request a halt without stranding or destroying work.

        In-flight (``running``) rows are reset to ``pending`` so ``resume`` can
        continue them; nothing is cancelled, so a stop is always resumable. Use
        :meth:`cancel` for a terminal abandon.
        """
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if row is None:
                raise V2DurableError(f"no durable run for {self.run_id!r}")
            if str(row["status"]) in RUN_ENGINEERING_TERMINAL:
                raise V2DurableError(
                    f"run {self.run_id!r} is {row['status']!r}; a finished or "
                    "cancelled run cannot be stopped"
                )
            cur.execute(
                "UPDATE v2_orchestration_runs SET stopped = 1, paused = 0, "
                "status = ?, updated_at = ? WHERE run_id = ?",
                (RUN_STOPPED, utcnow(), self.run_id),
            )
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND COALESCE(skill_id, '') != ?",
                (STATE_PENDING, utcnow(), self.run_id, self._plan_digest(),
                 STATE_RUNNING, "provider_visual_read"),
            )
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, error = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND skill_id = ?",
                (
                    STATE_UNCERTAIN,
                    "a stop interrupted an external request that may have been "
                    "transmitted without a durable response; not retried automatically",
                    utcnow(), self.run_id, self._plan_digest(), STATE_RUNNING,
                    "provider_visual_read",
                ),
            )

    def cancel(self) -> int:
        """Terminal abandon: mark *all* unfinished work ``cancelled``.

        Committed work is preserved. Every non-terminal task (pending, running,
        failed, blocked, deferred or uncertain) is cancelled, and a cancelled task
        can never be committed afterwards (fail closed), so a cancelled run cannot
        be silently completed. The run itself is marked terminal
        (``RUN_CANCELLED``) so it can never be resumed either.
        """
        with self.db.transaction() as cur:
            row = cur.execute(
                "SELECT status FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if row is None:
                raise V2DurableError(f"no durable run for {self.run_id!r}")
            current = str(row["status"])
            if current == RUN_CANCELLED:
                # Idempotent: the run is already terminally abandoned, and its
                # committed results/history must not be rewritten.
                return 0
            if current in RUN_ENGINEERING_TERMINAL:
                raise V2DurableError(
                    f"run {self.run_id!r} is {current!r}; a finished engineering "
                    "result cannot be retroactively cancelled"
                )
            now = utcnow()
            cur.execute(
                "UPDATE v2_orchestration_runs SET stopped = 1, status = ?, updated_at = ? "
                "WHERE run_id = ? AND status NOT IN (?, ?, ?, ?)",
                (RUN_CANCELLED, now, self.run_id, RUN_COMPLETED, RUN_INSUFFICIENT,
                 RUN_ERROR, RUN_CANCELLED),
            )
            if cur.rowcount != 1:
                raise V2DurableError(
                    f"run {self.run_id!r} changed terminal state during cancel; "
                    "nothing was cancelled"
                )
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status IN (?, ?, ?, ?, ?, ?)",
                (STATE_CANCELLED, now, self.run_id, self._plan_digest(),
                 STATE_PENDING, STATE_RUNNING, STATE_FAILED, STATE_BLOCKED,
                 STATE_DEFERRED, STATE_UNCERTAIN),
            )
            return cur.rowcount

    def resume(self, checkpoint: V2DurableCheckpoint) -> dict[str, Any]:
        """Re-derive unfinished work, failing closed on changed input or version.

        Completed tasks are *not* re-executed. A changed evidence snapshot, a
        changed plan digest, a different lifecycle version or a different run
        refuses to resume. In-flight work left by a crash/stop is re-queued.

        The guard, every state check and the writes happen inside **one**
        ``BEGIN IMMEDIATE`` transaction, so a concurrent ``cancel()`` can never slip
        into the read→write window and resurrect a cancelled run.
        """
        if checkpoint.lifecycle_version != self.lifecycle_version:
            raise V2DurableError(
                f"checkpoint lifecycle {checkpoint.lifecycle_version!r} != "
                f"{self.lifecycle_version!r}"
            )
        if checkpoint.run_id != self.run_id:
            raise V2DurableError(
                f"checkpoint run {checkpoint.run_id!r} != {self.run_id!r}"
            )
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            live = cur.execute(
                "SELECT lifecycle_version, plan_digest, snapshot_id "
                "FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            if live is None:
                raise V2DurableError("no durable run exists for this run_id")
            if str(live["lifecycle_version"]) != self.lifecycle_version:
                raise V2DurableError(
                    f"lifecycle version mismatch for run {self.run_id!r}: stored "
                    f"{live['lifecycle_version']!r} != runtime {self.lifecycle_version!r}"
                )
            if str(live["plan_digest"]) != checkpoint.plan_digest:
                raise V2DurableError(
                    "the plan changed since the checkpoint; refusing to resume"
                )
            if str(live["snapshot_id"]) != checkpoint.snapshot_id:
                raise V2DurableError(
                    "the source evidence changed since the checkpoint; refusing to resume"
                )
            cur.execute(
                "UPDATE v2_orchestration_runs SET paused = 0, stopped = 0, "
                "status = ?, updated_at = ? WHERE run_id = ?",
                (RUN_RUNNING, utcnow(), self.run_id),
            )
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND COALESCE(skill_id, '') != ?",
                (STATE_PENDING, utcnow(), self.run_id, checkpoint.plan_digest,
                 STATE_RUNNING, "provider_visual_read"),
            )
            requeued = cur.rowcount
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, error = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "AND skill_id = ?",
                (
                    STATE_UNCERTAIN,
                    "external request may have been dispatched and billed without a "
                    "durably committed response; not retried automatically",
                    utcnow(), self.run_id, checkpoint.plan_digest, STATE_RUNNING,
                    "provider_visual_read",
                ),
            )
        return {"requeued": requeued, "completed": self.completed_ids()}

    # -- inspection ------------------------------------------------------
    def _plan_digest(self) -> str:
        row = self._run_row()
        if row is None:
            raise V2DurableError(f"no durable run for {self.run_id!r}")
        # Fail closed on an incompatible lifecycle version: a runtime constructed
        # with a different version must not claim/commit/inspect another version's
        # run (which would persist results fingerprinted under the wrong version
        # while the run row keeps reporting the original version).
        stored_version = str(row["lifecycle_version"])
        if stored_version != self.lifecycle_version:
            raise V2DurableError(
                f"lifecycle version mismatch for run {self.run_id!r}: stored "
                f"{stored_version!r} != runtime {self.lifecycle_version!r}"
            )
        return str(row["plan_digest"])

    def _run_row(self) -> Any:
        return self.db.conn.execute(
            "SELECT * FROM v2_orchestration_runs WHERE run_id = ?", (self.run_id,)
        ).fetchone()

    def _run_status(self) -> str | None:
        row = self._run_row()
        return None if row is None else str(row["status"])

    def _guard_run_writable(self, cur: Any) -> None:
        """Fail closed: a terminally cancelled run accepts no new work.

        Without this, a row inserted *after* ``cancel()`` (a late provider
        result/attempt or a normal commit) would be committed even though the run
        is terminal, so a cancelled run could be silently completed — defeating
        ``cancel()``'s contract. Every write transaction calls this first.
        """
        row = cur.execute(
            "SELECT status FROM v2_orchestration_runs WHERE run_id = ?", (self.run_id,)
        ).fetchone()
        if row is None:
            raise V2DurableError(f"no durable run for {self.run_id!r}")
        if str(row["status"]) == RUN_CANCELLED:
            raise V2DurableError(
                f"run {self.run_id!r} was cancelled (terminal); it cannot be given "
                "new work or committed — start a new run_id"
            )

    def checkpoint(self) -> V2DurableCheckpoint:
        row = self._run_row()
        if row is None:
            raise V2DurableError(f"no durable run for {self.run_id}")
        # Public reads fail closed on an incompatible lifecycle version too, so a
        # runtime of another version cannot *inspect* another version's run.
        if str(row["lifecycle_version"]) != self.lifecycle_version:
            raise V2DurableError(
                f"lifecycle version mismatch for run {self.run_id!r}: stored "
                f"{row['lifecycle_version']!r} != runtime {self.lifecycle_version!r}"
            )
        return V2DurableCheckpoint(
            run_id=str(row["run_id"]),
            lifecycle_version=str(row["lifecycle_version"]),
            orchestrator_version=str(row["orchestrator_version"]),
            plan_digest=str(row["plan_digest"]),
            snapshot_id=str(row["snapshot_id"]),
            status=str(row["status"]),
            paused=bool(row["paused"]),
            stopped=bool(row["stopped"]),
            suspended=bool(row["suspended"]),
        )

    def task_counts(self) -> dict[str, int]:
        counts = {state: 0 for state in V2_TASK_STATES}
        for row in self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? GROUP BY status",
            (self.run_id, self._plan_digest()),
        ):
            counts[str(row["status"])] = int(row["n"])
        return counts

    def completed_ids(self) -> tuple[str, ...]:
        return tuple(
            str(r["requirement_id"])
            for r in self.db.conn.execute(
                "SELECT requirement_id FROM v2_requirement_results "
                "WHERE run_id = ? AND plan_digest = ? AND status = ? "
                "ORDER BY requirement_id",
                (self.run_id, self._plan_digest(), STATE_COMPLETED),
            )
        )

    def results(self) -> dict[str, Mapping[str, Any]]:
        """Committed results by requirement id, in deterministic order."""
        out: dict[str, Mapping[str, Any]] = {}
        for row in self.db.conn.execute(
            "SELECT requirement_id, result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND status = ? "
            "ORDER BY requirement_id",
            (self.run_id, self._plan_digest(), STATE_COMPLETED),
        ):
            out[str(row["requirement_id"])] = json.loads(row["result_json"] or "{}")
        return out

    def provider_task_counts(self) -> dict[str, int]:
        """Durable counts of external provider rows (completed/failed/running/...)."""
        counts = {
            STATE_PENDING: 0, STATE_RUNNING: 0, STATE_COMPLETED: 0, STATE_FAILED: 0,
            STATE_BLOCKED: 0, STATE_DEFERRED: 0, STATE_CANCELLED: 0, STATE_UNCERTAIN: 0,
        }
        for row in self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND skill_id = ? "
            "GROUP BY status",
            (self.run_id, self._plan_digest(), "provider_visual_read"),
        ):
            counts[str(row["status"])] = int(row["n"])
        return counts

    def _uncertain_count(self) -> int:
        row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND status = ?",
            (self.run_id, self._plan_digest(), STATE_UNCERTAIN),
        ).fetchone()
        return 0 if row is None else int(row["n"])

    def provider_uncertain_count(self) -> int:
        """Uncertain external requests (may have been transmitted without a result)."""
        return self.provider_task_counts().get(STATE_UNCERTAIN, 0)

    def provider_request_uncertain(self, request_fingerprint: str) -> bool:
        """True when this exact external request is in the ``uncertain`` state."""
        row = self.db.conn.execute(
            "SELECT status FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
            (self.run_id, self._plan_digest(),
             _provider_requirement_id(request_fingerprint)),
        ).fetchone()
        return row is not None and str(row["status"]) == STATE_UNCERTAIN

    def last_activity(self) -> str | None:
        """The latest persisted task/run update (never a client-side timestamp)."""
        row = self.db.conn.execute(
            "SELECT MAX(updated_at) AS at FROM ("
            "SELECT updated_at FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? "
            "UNION ALL SELECT updated_at FROM v2_orchestration_runs WHERE run_id = ?)",
            (self.run_id, self._plan_digest(), self.run_id),
        ).fetchone()
        return None if row is None or row["at"] is None else str(row["at"])

    def progress(self) -> dict[str, Any]:
        """A truthful progress projection from persisted durable rows.

        Only committed work counts as completed. Every other state stays
        outstanding, and 100% is reported only when no non-terminal work remains
        (and there is real work). No timing/ETA is invented: the durable ledger
        does not record enough per-task timing to estimate one honestly.
        """
        counts = self.task_counts()
        total = sum(counts.values())
        completed = int(counts[STATE_COMPLETED])
        cancelled = int(counts[STATE_CANCELLED])
        outstanding = max(0, total - completed - cancelled)
        checkpoint = self.checkpoint()
        provider_rows = self.provider_row_count()
        provider_followups = max(0, provider_rows)
        initial_planned = max(0, total - provider_followups)
        # 100% is reserved for a *settled completed* run with no outstanding and no
        # cancelled task. An all-tasks-completed but still `insufficient`/`paused`
        # run (or a running one that has not settled yet) is capped at 99, because
        # required engineering work may remain even when every scheduled task
        # finished. Cancelled work is never completion.
        percent = (
            0 if total == 0 else
            100 if (
                outstanding == 0
                and cancelled == 0
                and checkpoint.status == RUN_COMPLETED
            ) else
            min(99, (completed * 100) // total)
        )
        provider = self.provider_task_counts()
        return {
            "total": total,
            "completed": completed,
            "failed": int(counts[STATE_FAILED]),
            "blocked": int(counts[STATE_BLOCKED]),
            "skipped": int(counts[STATE_DEFERRED]),
            "running": int(counts[STATE_RUNNING]),
            "pending": int(counts[STATE_PENDING]),
            "cancelled": cancelled,
            "uncertain": int(counts[STATE_UNCERTAIN]),
            "outstanding": outstanding,
            "percent": percent,
            "initial_planned": initial_planned,
            "followup_tasks_added": provider_followups,
            "workload_grew": provider_followups > 0,
            "status": checkpoint.status,
            "paused": checkpoint.status in (RUN_PAUSED, RUN_PAUSING),
            "pausing": checkpoint.status == RUN_PAUSING,
            "stopped": checkpoint.status == RUN_STOPPED,
            "resumable": checkpoint.status in (
                RUN_PAUSED, RUN_STOPPED, RUN_RUNNING, RUN_PLANNED,
            ),
            "last_activity_at": self.last_activity(),
            # Deliberately derived only from a completed provider response, never
            # from arbitrary durable activity (deterministic task updates).
            "last_successful_provider_response_at": (
                self.last_successful_provider_response_at()
            ),
            "provider": {
                "known_requests": self.provider_request_count(),
                "completed": int(provider[STATE_COMPLETED]),
                "failed": (
                    int(provider[STATE_FAILED]) + int(provider[STATE_BLOCKED])
                    + int(provider[STATE_DEFERRED])
                ),
                "uncertain": int(provider[STATE_UNCERTAIN]),
                "running": int(provider[STATE_RUNNING]),
                "retried_tasks": self.provider_retry_count(),
            },
        }

    def provider_request_count(self) -> int:
        """The cumulative number of external provider requests this run has made.

        This counts *attempts*, not distinct tasks: every call that recorded a
        retryable failure increments the row's ``attempts`` (each retry is another
        external request), and every committed read contributed exactly one
        successful call. ``SUM(attempts) + COUNT(completed)`` over the run's
        ``provider_visual_read`` rows is therefore a durable, cumulative count that
        cannot be reset by re-invoking the pilot — it is used to keep a bounded
        live pilot's request ceiling experiment-wide rather than per invocation.
        Scoped by ``run_id`` only, so it is safe to call before the run is planned.
        """
        row = self.db.conn.execute(
            "SELECT COALESCE(SUM(attempts), 0) AS attempts, "
            "COALESCE(SUM(CASE WHEN status = ? THEN 1 ELSE 0 END), 0) AS completed "
            "FROM v2_requirement_results WHERE run_id = ? AND skill_id = ?",
            (STATE_COMPLETED, self.run_id, "provider_visual_read"),
        ).fetchone()
        if row is None:
            return 0
        return int(row["attempts"]) + int(row["completed"])

    def provider_request_count_experiment_wide(self) -> int:
        """Cumulative external provider requests across the whole pilot database.

        Phase 9 Gate-0 (E): the authorized ceiling is experiment-wide, so it must
        not be reset by starting a new ``run_id`` in the same disposable pilot
        database. This counts every ``provider_visual_read`` row regardless of
        ``run_id``: ``SUM(attempts) + COUNT(completed)``. ``attempts`` counts every
        paid call that produced only a retryable failure; ``completed`` counts each
        committed read (exactly one successful call each), so no external attempt is
        under-counted. Scoped to the pilot database, which is dedicated to one
        bounded experiment.
        """
        row = self.db.conn.execute(
            "SELECT COALESCE(SUM(attempts), 0) AS attempts, "
            "COALESCE(SUM(CASE WHEN status = ? THEN 1 ELSE 0 END), 0) AS completed "
            "FROM v2_requirement_results WHERE skill_id = ?",
            (STATE_COMPLETED, "provider_visual_read"),
        ).fetchone()
        if row is None:
            return 0
        return int(row["attempts"]) + int(row["completed"])

    def provider_row_count(self) -> int:
        """How many durable provider-request rows exist for this run/plan."""
        row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND skill_id = ?",
            (self.run_id, self._plan_digest(), "provider_visual_read"),
        ).fetchone()
        return 0 if row is None else int(row["n"])

    def provider_retry_count(self) -> int:
        """Extra external attempts beyond the first attempt for each request.

        Derived from the durable counters, never a constant: a request that was
        failed/uncertain and later retried contributes one retry per extra call.
        """
        calls = self.provider_request_count()
        task_rows = self.provider_row_count()
        return max(0, calls - task_rows)

    def last_successful_provider_response_at(self) -> str | None:
        """When the last *confirmed* provider response was durably committed.

        Only a completed ``provider_visual_read`` row counts. Deterministic task
        updates (or a failed/uncertain attempt) are never presented as a successful
        provider response.
        """
        row = self.db.conn.execute(
            "SELECT MAX(completed_at) AS at FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND skill_id = ? "
            "AND status = ? AND completed_at IS NOT NULL",
            (
                self.run_id, self._plan_digest(), "provider_visual_read",
                STATE_COMPLETED,
            ),
        ).fetchone()
        return None if row is None or row["at"] is None else str(row["at"])

    def provider_accounting(self, *, model: str | None = None) -> dict[str, Any]:
        """Cumulative provider accounting reconstructed from durable evidence.

        Two different views of reality are preserved and never conflated:

        * **historical cumulative attempts** — every attempt that actually
          happened (or may have happened) across the append-only attempt history;
        * **current logical-request status** — the one row state per request
          fingerprint (pending/running/failed/uncertain/completed/...).

        A release or a later success must not rewrite what happened during an
        earlier attempt. The categories are therefore derived from the history
        (not from the final row state):

        * ``external_requests`` — all *actual or possibly external* physical
          attempts. A definitively unsent reservation/refusal is excluded.
        * ``confirmed_response_attempts`` — attempts whose transport produced a
          known response, including a malformed/unusable response.
        * ``failed_attempts`` — known-response attempts that were unusable.
        * ``uncertain_attempts`` / ``historical_uncertain_attempts`` — attempts
          that may have been transmitted without a confirmed response. Release
          and a later success do not erase them.
        * ``not_dispatched_attempts`` — reservations or local refusals that were
          definitively never transmitted.
        * ``released_uncertain_attempts`` — operator release decisions; not
          additional attempts and not billing evidence.
        * ``unresolved_uncertain_requests`` — *current* rows still uncertain (an
          attempt-level history count and a request-level current count are
          deliberately separate).
        * ``measured_cost_usd`` — provider-reported cost only for known-response
          attempts; ``uncertain_cost_usd`` / ``tentative_uncertain_cost_usd`` is
          tentative cost attached to possibly-transmitted attempts and is never
          labelled confirmed spend.

        A row written before the attempt-history contract (or with an incomplete
        history) is reported with an explicit limited classification:
        ``history_incomplete_rows`` / ``history_truncated_rows`` /
        ``history_legacy_rows`` / ``history_limited`` and
        ``unclassified_attempts``. A legacy attempt is counted conservatively as
        possibly external (it may have been billed), but is not fabricated into a
        known failed or confirmed category.

        A ``reclassified_legacy_unknown`` history entry is a *synthetic* marker,
        not historical evidence: it records that one earlier attempt was
        conservatively reclassified, but it does not contain the row's other
        historical attempts. Such a row remains ``history_limited`` and is
        reconciled against the durable attempt counter, so a no-dispatch
        reclassification can never reduce the cumulative external/unclassified
        total, the per-content retry budget, or the request ceiling. A complete
        history that matches the counter is never reconciled again (no double
        count).
        """
        rows = list(
            self.db.conn.execute(
                "SELECT status, attempts, result_json, completed_at "
                "FROM v2_requirement_results WHERE run_id = ? AND plan_digest = ? "
                "AND skill_id = ? ORDER BY requirement_id",
                (self.run_id, self._plan_digest(), "provider_visual_read"),
            )
        )
        current_status: dict[str, int] = {}
        external_requests = 0
        live_external_requests = 0
        confirmed_requests = 0
        live_confirmed_requests = 0
        confirmed_attempts = 0
        failed_attempts = 0
        uncertain_attempts = 0
        not_dispatched_attempts = 0
        released_attempts = 0
        unclassified_attempts = 0
        unresolved_possible_attempts = 0
        running_attempts = 0
        usage_totals = {
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "images": 0,
        }
        measured_cost = 0.0
        measured_seen = False
        uncertain_cost = 0.0
        uncertain_cost_seen = False
        priced_live_attempts = 0
        measured_outcomes = 0
        rows_with_usage = 0
        history_incomplete_rows = 0
        history_truncated_rows = 0
        history_legacy_rows = 0

        for row in rows:
            status = str(row["status"])
            attempts = int(row["attempts"] or 0)
            current_status[status] = current_status.get(status, 0) + 1
            if status == STATE_COMPLETED:
                confirmed_requests += 1

            payload = _load_attempt_payload(row["result_json"])
            provenance = payload.get("provenance")
            provenance = provenance if isinstance(provenance, Mapping) else {}
            provider_kind = str(
                provenance.get("provider")
                or provenance.get("responder_provider")
                or ""
            )
            # The durable ledger stores both mock (offline fixture) and genuinely
            # external requests. Only the latter may be reported as live requests
            # or as real spend. A persisted ``provider_live`` flag is authoritative;
            # the provider-kind heuristic is the fallback for a pre-remediation row.
            if "provider_live" in payload:
                is_live_row = bool(payload.get("provider_live"))
            else:
                # Conservative fallback: only a *known* mock/impossible provider is
                # non-live; unknown provenance is possibly external.
                is_live_row = provider_kind not in (
                    PROVIDER_SCRIPTED, PROVIDER_NULL,
                )
            if is_live_row and status == STATE_COMPLETED:
                live_confirmed_requests += 1

            summary = _summarize_attempt_history(payload, live=is_live_row)
            if summary.physical_entries > 0:
                row_external = summary.external_attempts
                row_confirmed = summary.confirmed_response_attempts
                row_failed = summary.failed_attempts
                row_uncertain = summary.uncertain_attempts
                row_not_dispatched = summary.not_dispatched_attempts
                row_released = summary.released_attempts
                row_unclassified = summary.unclassified_attempts
                row_unresolved = summary.unresolved_possible_attempts
                # The durable counter is the ledger's cumulative external-intent
                # total (``attempts`` excludes a committed success, which the
                # ``completed`` row contributes separately).
                durable_external = attempts + (
                    1 if status == STATE_COMPLETED else 0
                )
                if summary.legacy_marker_entries:
                    # A synthetic legacy marker is not complete historical
                    # evidence: it records *one* possible earlier transmission but
                    # does not contain the row's other historical attempts. Keep
                    # the ledger total rather than letting the marker replace it.
                    history_legacy_rows += 1
                if summary.history_truncated:
                    history_truncated_rows += 1
                if summary.history_truncated or summary.legacy_marker_entries:
                    # The bounded/legacy history may have dropped or never
                    # contained early attempts. The durable counter is the
                    # conservative upper bound; the gap stays explicitly
                    # unclassified (never a fabricated response or charge).
                    gap = max(0, durable_external - row_external)
                    if gap:
                        row_external += gap
                        row_unclassified += gap
                else:
                    # A non-truncated history that accounts for fewer attempts
                    # than the durable counter is an incomplete/contradictory
                    # legacy row. Proven not-dispatched events explain part of the
                    # counter and must not become external; the rest is a
                    # conservatively unclassified possible transmission.
                    unexplained = max(
                        0,
                        durable_external
                        - row_external
                        - row_not_dispatched,
                    )
                    if unexplained:
                        history_incomplete_rows += 1
                        row_external += unexplained
                        row_unclassified += unexplained
                if is_live_row:
                    measured_cost += summary.measured_cost
                    measured_seen = measured_seen or summary.measured_cost_seen
                    uncertain_cost += summary.uncertain_cost
                    uncertain_cost_seen = (
                        uncertain_cost_seen or summary.uncertain_cost_seen
                    )
                    priced_live_attempts += summary.priced_external_attempts
                    measured_outcomes += summary.measured_outcomes
                    for key in usage_totals:
                        usage_totals[key] += summary.usage_totals[key]
                    if summary.has_usage:
                        rows_with_usage += 1
            else:
                # No usable physical attempt history: a legacy row. Its content is
                # explicitly limited; the durable attempt counter is a conservative
                # upper bound on possibly-external attempts.
                history_incomplete_rows += 1
                legacy_usage = payload.get("usage")
                legacy_usage = (
                    dict(legacy_usage)
                    if is_live_row and isinstance(legacy_usage, Mapping) and legacy_usage
                    else {}
                )
                if status == STATE_COMPLETED:
                    row_external = attempts + 1
                    row_confirmed = 1
                    row_failed = 0
                    row_uncertain = 0
                    row_not_dispatched = 0
                    row_released = 0
                    row_unclassified = attempts
                    row_unresolved = 0
                    # A completed row's usage belongs to the committed response.
                    measured = legacy_usage
                    tentative = {}
                elif status == STATE_UNCERTAIN:
                    row_external = max(1, attempts)
                    row_confirmed = 0
                    row_failed = 0
                    row_uncertain = 1
                    row_not_dispatched = 0
                    row_released = 0
                    row_unclassified = max(0, row_external - 1)
                    row_unresolved = 0
                    measured = {}
                    tentative = legacy_usage
                elif status == STATE_RUNNING:
                    row_external = max(1, attempts)
                    row_confirmed = 0
                    row_failed = 0
                    row_uncertain = 0
                    row_not_dispatched = 0
                    row_released = 0
                    row_unclassified = max(0, row_external - attempts)
                    row_unresolved = row_external
                    measured = {}
                    tentative = {}
                elif status == STATE_FAILED:
                    row_external = max(1, attempts)
                    row_confirmed = 0
                    row_failed = 0
                    row_uncertain = 0
                    row_not_dispatched = 0
                    row_released = 0
                    row_unclassified = row_external
                    row_unresolved = 0
                    measured = {}
                    tentative = {}
                else:
                    row_external = attempts
                    row_confirmed = 0
                    row_failed = 0
                    row_uncertain = 0
                    row_not_dispatched = 0
                    row_released = 0
                    row_unclassified = row_external
                    row_unresolved = 0
                    measured = {}
                    tentative = {}
                if legacy_usage:
                    rows_with_usage += 1
                    for key in usage_totals:
                        try:
                            usage_totals[key] += int(legacy_usage.get(key) or 0)
                        except (TypeError, ValueError):
                            continue
                for usage, measured_kind in (
                    (measured, True), (tentative, False)
                ):
                    if not usage:
                        continue
                    cost = usage.get("cost_estimate")
                    if cost is None:
                        continue
                    try:
                        amount = float(cost)
                    except (TypeError, ValueError):
                        continue
                    priced_live_attempts += 1
                    if measured_kind:
                        measured_cost += amount
                        measured_seen = True
                        measured_outcomes += 1
                    else:
                        uncertain_cost += amount
                        uncertain_cost_seen = True

            external_requests += row_external
            if is_live_row:
                live_external_requests += row_external
            confirmed_attempts += row_confirmed
            failed_attempts += row_failed
            uncertain_attempts += row_uncertain
            not_dispatched_attempts += row_not_dispatched
            released_attempts += row_released
            unclassified_attempts += row_unclassified
            unresolved_possible_attempts += row_unresolved
            if status == STATE_RUNNING:
                running_attempts += row_unresolved

        unknown = max(0, live_external_requests - priced_live_attempts)
        history_limited = bool(
            history_incomplete_rows
            or history_truncated_rows
            or history_legacy_rows
        )
        result: dict[str, Any] = {
            # Cumulative historical attempt accounting (physical attempts).
            "external_requests": external_requests,
            "cumulative_external_attempts": external_requests,
            "possibly_external_attempts": external_requests,
            "live_external_requests": live_external_requests,
            "mock_external_requests": max(0, external_requests - live_external_requests),
            "confirmed_response_attempts": confirmed_attempts,
            "failed_attempts": failed_attempts,
            "historical_failed_attempts": failed_attempts,
            "uncertain_attempts": uncertain_attempts,
            "historical_uncertain_attempts": uncertain_attempts,
            "not_dispatched_attempts": not_dispatched_attempts,
            "released_uncertain_attempts": released_attempts,
            "unclassified_attempts": unclassified_attempts,
            "unresolved_possible_attempts": unresolved_possible_attempts,
            "running_attempts": running_attempts,
            # Current logical-request state (one row per request fingerprint).
            "confirmed_responses": confirmed_requests,
            "current_completed_requests": confirmed_requests,
            "live_confirmed_responses": live_confirmed_requests,
            "unresolved_uncertain_requests": int(current_status.get(STATE_UNCERTAIN, 0)),
            "current_failed_requests": int(current_status.get(STATE_FAILED, 0)),
            "current_running_requests": int(current_status.get(STATE_RUNNING, 0)),
            "current_request_status": dict(sorted(current_status.items())),
            # Evidence coverage and cost classification.
            "provider_rows": len(rows),
            "rows_with_usage": rows_with_usage,
            "input_tokens": usage_totals["input_tokens"],
            "output_tokens": usage_totals["output_tokens"],
            "total_tokens": usage_totals["total_tokens"],
            "images": usage_totals["images"],
            "measured_outcomes": measured_outcomes,
            "measured_cost_usd": (
                round(measured_cost, 9) if measured_seen else None
            ),
            "uncertain_cost_usd": (
                round(uncertain_cost, 9) if uncertain_cost_seen else None
            ),
            "tentative_uncertain_cost_usd": (
                round(uncertain_cost, 9) if uncertain_cost_seen else None
            ),
            "cost_unknown_attempts": unknown,
            "unknown_potentially_billable_attempts": unknown,
            "history_incomplete_rows": history_incomplete_rows,
            "history_truncated_rows": history_truncated_rows,
            "history_legacy_rows": history_legacy_rows,
            "history_limited": history_limited,
            "attempt_format_version": V2_PROVIDER_ATTEMPT_FORMAT_VERSION,
            "accounting_version": V2_PROVIDER_ACCOUNTING_VERSION,
        }
        cost, basis = _conservative_provider_cost(
            usage_totals["input_tokens"], usage_totals["output_tokens"], model,
            measured=bool(measured_outcomes),
        )
        if cost is not None:
            result["estimated_cost_usd"] = cost
        if basis is not None:
            result["cost_basis"] = basis
        return result

    def content_fingerprint(self) -> str:
        """A deterministic fingerprint of the *committed* work (coverage-stable).

        Only committed results contribute: attempts, progress and timing do not,
        so the same committed work always yields the same fingerprint.
        """
        return stable_hash(
            "v2-durable-content", self.lifecycle_version, self._plan_digest(),
            json.dumps(
                {
                    rid: stable_hash(
                        "v2-result",
                        json.dumps(dict(res), sort_keys=True, ensure_ascii=False,
                                   default=str),
                    )
                    for rid, res in self.results().items()
                },
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        )

    def coverage(self) -> tuple[dict[str, Any], ...]:
        """Deterministic per-requirement status reconstruction (never trusted).

        A requirement is only ``satisfied`` when it is durably ``completed``; every
        other state (pending/running/failed/blocked/deferred/cancelled) is
        reported unsatisfied, so coverage can never claim a scope complete while
        its specialist failed or did not run.
        """
        rows = list(self.db.conn.execute(
            "SELECT requirement_id, skill_id, status, attempts, error "
            "FROM v2_requirement_results WHERE run_id = ? AND plan_digest = ? "
            "ORDER BY requirement_id",
            (self.run_id, self._plan_digest()),
        ))
        return tuple(
            {
                "requirement_id": str(r["requirement_id"]),
                "skill_id": r["skill_id"],
                "status": str(r["status"]),
                "satisfied": str(r["status"]) == STATE_COMPLETED,
                "attempts": int(r["attempts"]),
                "reason": r["error"],
            }
            for r in rows
        )

    def status(self) -> dict[str, Any]:
        return {
            **self.checkpoint().to_dict(),
            "counts": self.task_counts(),
            "provider_counts": self.provider_task_counts(),
            "progress": self.progress(),
            "coverage": list(self.coverage()),
            "content_fingerprint": self.content_fingerprint(),
        }

    # -- provider-intent idempotency -------------------------------------
    def provider_result(self, request_fingerprint: str) -> Mapping[str, Any] | None:
        """A previously committed provider result for this exact request, if any.

        Keyed by the request fingerprint under a synthetic requirement id, so a
        resume/retry of an identical provider request returns the stored result
        instead of dispatching again (no duplicate billing).
        """
        rid = _provider_requirement_id(request_fingerprint)
        row = self.db.conn.execute(
            "SELECT status, result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
            (self.run_id, self._plan_digest(), rid),
        ).fetchone()
        if row is None or str(row["status"]) != STATE_COMPLETED:
            return None
        payload = _load_attempt_payload(row["result_json"])
        # Attempt bookkeeping is internal to the durable ledger; the reusable result
        # keeps its historical public shape (observations/method/usage/...).
        for key in (
            "attempt_history", "attempt_format_version", "attempt_class", "transport",
            "provider_live",
        ):
            payload.pop(key, None)
        return payload

    def provider_result_by_content(self, content_key: str) -> Mapping[str, Any] | None:
        """A previously committed provider result for the same image *content*.

        Content-level reuse (corrective action §3): a different engineering
        question raised about the same image pixels under the same contract is
        answered by the already committed read instead of re-transmitting identical
        content. The lookup is scoped to the run and the run-scoped, source-bound
        plan identity so a replay/restart reuses the same paid result. Distinct
        crops carry distinct image SHA-256 values, so this never conflates two
        different regions.
        """
        key = str(content_key or "")
        if not key:
            return None
        rows = self.db.conn.execute(
            "SELECT result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND skill_id = 'provider_visual_read' "
            "AND status = ? AND result_json IS NOT NULL",
            (self.run_id, self._plan_digest(), STATE_COMPLETED),
        ).fetchall()
        for row in rows:
            try:
                payload = json.loads(row["result_json"] or "{}")
            except (TypeError, ValueError):
                continue
            if str(payload.get("content_key") or "") == key:
                return payload
        return None

    @staticmethod
    def _provider_attempts_by_content_rows(
        rows: Sequence[Any], content_key: str, *, include_in_flight: bool = False
    ) -> int:
        """Count budget-relevant attempts for one content identity.

        The public :meth:`provider_failed_attempts_by_content` uses this with
        ``include_in_flight=False`` (its historical semantics).  The atomic
        admission inside :meth:`begin_provider_attempt` uses
        ``include_in_flight=True`` so a reservation that is already in flight
        consumes the bounded attempt budget before a concurrent worker can spend
        the same allowance.
        """
        key = str(content_key or "")
        if not key:
            return 0
        count = 0
        for row in rows:
            payload = _load_attempt_payload(row["result_json"])
            if str(payload.get("content_key") or "") != key:
                continue
            status = str(row["status"])
            attempts = int(row["attempts"] or 0)
            if include_in_flight and status == STATE_RUNNING:
                # A durable reservation is an attempt: the provider may be
                # transmitting right now.  It is not a *failure*, but it must
                # consume the bounded attempt allowance until it settles or is
                # abandoned.
                count += max(1, attempts)
                continue
            summary = _summarize_attempt_history(payload, live=False)
            if summary.physical_entries > 0:
                # The marker contributes to both the uncertain and unclassified
                # axes but represents one physical attempt; count it once.
                history_budget = max(
                    0,
                    summary.failed_attempts
                    + summary.uncertain_attempts
                    + summary.unclassified_attempts
                    - summary.legacy_marker_entries,
                )
                count += history_budget
                durable_external = attempts + (
                    1 if status == STATE_COMPLETED else 0
                )
                if summary.history_truncated or summary.legacy_marker_entries:
                    # The bounded/synthetic history may not contain every earlier
                    # attempt; the durable counter is the conservative bound.
                    count += max(0, durable_external - summary.external_attempts)
                else:
                    # An incomplete/contradictory non-truncated history: proven
                    # local refusals explain part of the counter and never consume
                    # the retry budget. The unexplained remainder is conservative.
                    count += max(
                        0,
                        durable_external
                        - summary.external_attempts
                        - summary.not_dispatched_attempts,
                    )
            elif status == STATE_COMPLETED:
                # Earlier attempts are not represented in history.
                count += attempts
            elif attempts > 0 or status in (STATE_FAILED, STATE_UNCERTAIN, STATE_RUNNING):
                count += max(1, attempts)
        return count

    @staticmethod
    def _live_external_attempts_rows(rows: Sequence[Any]) -> int:
        """Count physical external attempts that were (or may have been) live.

        This mirrors the accounting projection's conservative live classification:
        a persisted ``provider_live`` flag is authoritative; a row without one is
        treated as possibly live unless its provenance names a known non-live
        provider.  ``attempts`` counts reservations/failed attempts and a
        completed row contributes its one successful call.  Used only by the
        optional live request ceiling.
        """
        total = 0
        for row in rows:
            payload = _load_attempt_payload(row["result_json"])
            provenance = payload.get("provenance")
            provenance = provenance if isinstance(provenance, Mapping) else {}
            provider_kind = str(
                provenance.get("provider")
                or provenance.get("responder_provider")
                or ""
            )
            if "provider_live" in payload:
                is_live_row = bool(payload.get("provider_live"))
            else:
                is_live_row = provider_kind not in (PROVIDER_NULL, PROVIDER_SCRIPTED)
            if not is_live_row:
                continue
            status = str(row["status"])
            attempts = int(row["attempts"] or 0)
            total += attempts + (1 if status == STATE_COMPLETED else 0)
        return total

    def live_external_attempts_experiment_wide(self) -> int:
        """Cumulative physical live attempts across the pilot database.

        Read-only and run-independent (the authorized ceiling is experiment-wide,
        never reset by a new ``run_id``).  A row with no durable payload is
        conservatively treated as possibly live.
        """
        rows = self.db.conn.execute(
            "SELECT status, attempts, result_json FROM v2_requirement_results "
            "WHERE skill_id = ?",
            ("provider_visual_read",),
        ).fetchall()
        return self._live_external_attempts_rows(rows)

    def provider_failed_attempts_by_content(self, content_key: str) -> int:
        """How many *budget-relevant failed* attempts share this image content.

        The per-content retry budget is based on possible external transmission,
        not on reservations. It therefore counts, from the append-only attempt
        history:

        * known-response failures (the transport happened but the content was
          unusable);
        * possibly-transmitted (uncertain) attempts, including one explicitly
          released for retry — releasing does not erase what happened;
        * conservatively unclassified attempts.

        It does **not** count an abandoned/pre-send reservation or a local
        pre-transmission refusal. Repeated pause/resume can therefore never
        exhaust the budget without sending work. A completed result is not itself
        a failure, but an earlier failed/uncertain attempt on the same content
        remains historically counted. A legacy row without usable history is
        counted from its durable attempt counter as a documented limited
        classification (never as a fabricated known failure).

        A synthetic ``reclassified_legacy_unknown`` marker is *not* complete
        historical evidence. The marker entry is counted once (it appears in both
        the uncertain and unclassified axes) and the durable counter is reconciled
        for the unrepresented earlier attempts, so a no-dispatch reclassification
        can never reduce the retry budget. A complete, matching history is not
        reconciled again.
        """
        key = str(content_key or "")
        if not key:
            return 0
        rows = self.db.conn.execute(
            "SELECT status, attempts, result_json FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? AND skill_id = 'provider_visual_read' "
            "AND result_json IS NOT NULL",
            (self.run_id, self._plan_digest()),
        ).fetchall()
        return self._provider_attempts_by_content_rows(rows, key)

    def commit_provider_result(
        self, request_fingerprint: str, result: Mapping[str, Any], *, wave: int = 0
    ) -> str:
        """Register a provider request as a durable task and commit its result.

        Atomic: the registration and the commitment happen in ONE write
        transaction, so a crash can never leave a bare ``pending`` provider row
        that a later ``next_pending()`` would offer as ordinary analysis work.
        """
        rid = _provider_requirement_id(request_fingerprint)
        now = utcnow()
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            cur.execute(
                "INSERT OR IGNORE INTO v2_requirement_results (run_id, requirement_id, "
                "plan_digest, wave, priority, skill_id, skill_version, status, attempts, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
                (self.run_id, rid, self._plan_digest(), int(wave), int(wave),
                 "provider_visual_read", self.lifecycle_version, STATE_PENDING, now, now),
            )
            return self._commit_in_tx(cur, rid, result)

    def begin_provider_attempt(
        self,
        request_fingerprint: str,
        *,
        wave: int = 0,
        content_key: str | None = None,
        provider_live: bool | None = None,
        request_ceiling: int | None = None,
        request_ceiling_baseline: int | None = None,
        content_attempt_ceiling: int | None = None,
    ) -> str:
        """Persist the external-request intent **before** any provider call.

        This is the crash-uncertainty boundary (Stage 4C-1): a process killed
        after ``begin_provider_attempt`` but before the response is committed
        leaves a durable ``running`` provider row. Recovery turns exactly that row
        into ``uncertain`` instead of silently re-dispatching a request that may
        already have been transmitted and billed.

        Returns one of:

        * ``"started"`` — the caller may dispatch; the attempt is counted;
        * ``"completed"`` — this exact request is already committed (no dispatch);
        * ``"paused"`` — a durable pause is effective; do NOT dispatch;
        * ``"not_running"`` — the run is durably stopped or already terminally
          finished; a new external attempt must not start without an explicit
          resume that moves the run back to ``running``; do NOT dispatch;
        * ``"uncertain"`` — a prior attempt may have been transmitted; do NOT
          dispatch (this includes an unclassified pre-remediation ``failed`` row,
          which is converted to ``uncertain`` rather than silently retried);
        * ``"in_flight"`` — another attempt is already in flight; do NOT dispatch;
        * ``"ceiling_exhausted"`` — the optional live-request ceiling would be
          exceeded; do NOT dispatch (atomic with the reservation);
        * ``"content_exhausted"`` — the optional per-content attempt ceiling
          would be exceeded; do NOT dispatch (atomic with the reservation).

        The two optional ceilings are evaluated **inside this same
        ``BEGIN IMMEDIATE`` transaction**, so concurrent workers cannot both
        observe spare budget and then both spend it.  They are opt-in: a caller
        that does not pass them keeps the previous behaviour exactly.
        """
        rid = _provider_requirement_id(request_fingerprint)
        now = utcnow()
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            digest = self._plan_digest()
            run = cur.execute(
                "SELECT status, paused FROM v2_orchestration_runs WHERE run_id = ?",
                (self.run_id,),
            ).fetchone()
            row = cur.execute(
                "SELECT status, attempts, result_json FROM v2_requirement_results "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
                (self.run_id, digest, rid),
            ).fetchone()
            status = "" if row is None else str(row["status"])
            if status == STATE_COMPLETED:
                return "completed"
            if status == STATE_CANCELLED:
                raise V2DurableError(
                    f"refusing to dispatch cancelled provider request {rid!r}"
                )
            # The final durable dispatch gate. It is read inside the same
            # ``BEGIN IMMEDIATE`` transaction that records the intent, so a pause
            # committed by another connection before this point can never be
            # followed by a provider send.
            run_status = "" if run is None else str(run["status"])
            if (
                run is not None
                and (int(run["paused"] or 0) or run_status in (RUN_PAUSING, RUN_PAUSED))
            ):
                return "paused"
            # A durable Stop (or a finished run) must not admit a *new* external
            # attempt. Only an explicit resume moves the run back to ``running`` and
            # then passes this admission gate. This is the same existing-state
            # boundary as the pause check, not a second scheduler or lock.
            if run is not None and run_status in (
                RUN_STOPPED, RUN_COMPLETED, RUN_INSUFFICIENT, RUN_ERROR,
            ):
                return "not_running"
            if status == STATE_UNCERTAIN:
                return "uncertain"
            if status == STATE_RUNNING:
                return "in_flight"

            prior = _load_attempt_payload(row["result_json"]) if row is not None else {}
            prior_attempts = int(row["attempts"] or 0) if row is not None else 0
            if status == STATE_FAILED:
                cls = str(prior.get("attempt_class") or "")
                if cls not in SAFE_RETRY_ATTEMPT_CLASSES:
                    # A pre-remediation failed row carries no proven
                    # non-transmission evidence: treat it as possibly billed.
                    stored = _append_attempt_history(
                        {
                            **prior,
                            "status": STATE_UNCERTAIN,
                            "error": (
                                "historical failed attempt has no proven "
                                "non-transmission evidence; not retried automatically"
                            ),
                        },
                        {
                            "outcome": "reclassified_legacy_unknown",
                            "attempt_class": ATTEMPT_TRANSMISSION_UNKNOWN,
                            "at": now,
                        },
                    )
                    stored["attempt_class"] = ATTEMPT_TRANSMISSION_UNKNOWN
                    cur.execute(
                        "UPDATE v2_requirement_results SET status = ?, error = ?, "
                        "result_json = ?, updated_at = ? "
                        "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
                        "AND status = ?",
                        (
                            STATE_UNCERTAIN,
                            "historical failed attempt may have been transmitted; "
                            "not retried automatically",
                            json.dumps(stored, sort_keys=True, ensure_ascii=False,
                                       default=str),
                            now, self.run_id, digest, rid, STATE_FAILED,
                        ),
                    )
                    return "uncertain"

            # Atomic budget admission (Stage 4C-2).  These checks and the
            # reservation below are one write transaction, so no two workers can
            # both pass a stale "budget remains" read and then exceed it.  They
            # run *after* the legacy-failed reclassification (which dispatches
            # nothing) so an exhausted ceiling can never suppress the truthful
            # uncertain state of an older unknown attempt.
            if content_key and content_attempt_ceiling is not None:
                content_rows = cur.execute(
                    "SELECT status, attempts, result_json FROM v2_requirement_results "
                    "WHERE run_id = ? AND plan_digest = ? AND skill_id = ? "
                    "AND result_json IS NOT NULL",
                    (self.run_id, digest, "provider_visual_read"),
                ).fetchall()
                if (
                    self._provider_attempts_by_content_rows(
                        content_rows, content_key, include_in_flight=True
                    )
                    >= int(content_attempt_ceiling)
                ):
                    return "content_exhausted"
            if request_ceiling is not None:
                ceiling_rows = cur.execute(
                    "SELECT status, attempts, result_json FROM v2_requirement_results "
                    "WHERE skill_id = ?",
                    ("provider_visual_read",),
                ).fetchall()
                current = self._live_external_attempts_rows(ceiling_rows)
                baseline = 0 if request_ceiling_baseline is None else int(
                    request_ceiling_baseline
                )
                if current - baseline >= int(request_ceiling):
                    return "ceiling_exhausted"

            next_attempt = prior_attempts + 1
            metadata = _append_attempt_history(
                {
                    **prior,
                    "status": STATE_RUNNING,
                    "content_key": content_key,
                    **(
                        {"provider_live": bool(provider_live)}
                        if provider_live is not None
                        else {}
                    ),
                },
                {
                    "outcome": "in_flight",
                    "attempt": next_attempt,
                    "attempt_class": ATTEMPT_IN_FLIGHT,
                    "at": now,
                },
            )
            payload_json = json.dumps(
                metadata, sort_keys=True, ensure_ascii=False, default=str
            )
            if row is None:
                cur.execute(
                    "INSERT INTO v2_requirement_results (run_id, requirement_id, "
                    "plan_digest, wave, priority, skill_id, skill_version, status, "
                    "attempts, result_json, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
                    (self.run_id, rid, digest, int(wave), int(wave),
                     "provider_visual_read", self.lifecycle_version, STATE_RUNNING,
                     payload_json, now, now),
                )
            else:
                cur.execute(
                    "UPDATE v2_requirement_results SET status = ?, "
                    "attempts = attempts + 1, result_json = ?, error = NULL, "
                    "updated_at = ? WHERE run_id = ? AND plan_digest = ? "
                    "AND requirement_id = ?",
                    (STATE_RUNNING, payload_json, now, self.run_id, digest, rid),
                )
            return "started"

    def record_provider_attempt(
        self,
        request_fingerprint: str,
        result: Mapping[str, Any],
        *,
        wave: int = 0,
        increment_attempts: bool = True,
        attempt_class: str | None = None,
    ) -> None:
        """Record a non-usable provider attempt with its transmission evidence.

        A *known response* (malformed/unusable/truncated, an HTTP error body) is a
        retryable ``failed`` attempt. A timeout, an ambiguous connection failure or
        an exception after the dispatch intent is a possibly-transmitted attempt:
        it is recorded as ``uncertain`` and is never retried automatically. A local
        pre-transmission refusal (``not_dispatched``) is recorded for its
        diagnostic value but never consumes an external request/retry allowance.

        ``increment_attempts`` is ``False`` when the caller already persisted the
        intent with :meth:`begin_provider_attempt` (the attempt is counted there).
        """
        rid = _provider_requirement_id(request_fingerprint)
        now = utcnow()
        cls = str(
            attempt_class
            or result.get("attempt_class")
            or ATTEMPT_RESPONSE_RECEIVED
        )
        if cls not in (
            ATTEMPT_NOT_DISPATCHED, ATTEMPT_RESPONSE_RECEIVED,
            ATTEMPT_TRANSMISSION_UNKNOWN,
        ):
            raise V2DurableError(f"unknown provider attempt class {cls!r}")
        state = STATE_UNCERTAIN if cls == ATTEMPT_TRANSMISSION_UNKNOWN else STATE_FAILED
        if state == STATE_UNCERTAIN:
            history_outcome = "uncertain"
        elif cls == ATTEMPT_NOT_DISPATCHED:
            history_outcome = "not_dispatched"
        else:
            history_outcome = "failed"
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            digest = self._plan_digest()
            row = cur.execute(
                "SELECT status, attempts, result_json FROM v2_requirement_results "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
                (self.run_id, digest, rid),
            ).fetchone()
            if row is not None and str(row["status"]) in V2_TERMINAL_STATES:
                return
            prior = _load_attempt_payload(row["result_json"]) if row is not None else {}
            attempts_before = int(row["attempts"] or 0) if row is not None else 0
            stored = _append_attempt_history(
                {**prior, **dict(result)},
                {
                    "outcome": history_outcome,
                    "attempt": attempts_before,
                    "attempt_class": cls,
                    "status": str(result.get("status") or ""),
                    "transport": dict(result.get("transport") or {}),
                    "usage": dict(result.get("usage") or {}),
                    "errors": list(result.get("errors") or ()),
                    "error": str(result.get("error") or ""),
                    "at": now,
                },
            )
            stored["attempt_class"] = cls
            payload_json = json.dumps(
                stored, sort_keys=True, ensure_ascii=False, default=str
            )
            cur.execute(
                "INSERT OR IGNORE INTO v2_requirement_results (run_id, requirement_id, "
                "plan_digest, wave, priority, skill_id, skill_version, status, attempts, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
                (self.run_id, rid, digest, int(wave), int(wave),
                 "provider_visual_read", self.lifecycle_version, state, now, now),
            )
            attempts = "attempts + 1" if increment_attempts else "attempts"
            if cls == ATTEMPT_NOT_DISPATCHED:
                # A definitively unsent local refusal is not an external attempt.
                # When the caller had already reserved one intent, release that
                # reservation; a direct record (no reservation) adds no counter.
                attempts = (
                    "CASE WHEN attempts > 0 THEN attempts - 1 ELSE 0 END"
                    if not increment_attempts
                    else "attempts"
                )
            cur.execute(
                f"UPDATE v2_requirement_results SET status = ?, attempts = {attempts}, "
                f"result_json = ?, error = ?, updated_at = ? "
                f"WHERE run_id = ? AND requirement_id = ? AND plan_digest = ? "
                f"AND status NOT IN (?, ?)",
                (state, payload_json,
                 str(result.get("status") or "unusable provider response")[:1000],
                 now, self.run_id, rid, digest,
                 STATE_COMPLETED, STATE_CANCELLED),
            )

    def abandon_provider_attempt(
        self, request_fingerprint: str, *, reason: str
    ) -> bool:
        """Release a persisted intent that was *never sent* (a pre-send pause).

        This is deliberately restricted to a live ``running`` reservation: the
        attempt was counted by :meth:`begin_provider_attempt` but no provider call
        was made, so the attempt count is decremented and the row becomes a
        retryable ``failed``/``not_dispatched`` attempt. There is no uncertainty
        because the caller has positive evidence that transmission did not occur.
        """
        rid = _provider_requirement_id(request_fingerprint)
        now = utcnow()
        with self.db.transaction() as cur:
            self._guard_run_writable(cur)
            row = cur.execute(
                "SELECT status, attempts, result_json FROM v2_requirement_results "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ?",
                (self.run_id, self._plan_digest(), rid),
            ).fetchone()
            if row is None or str(row["status"]) != STATE_RUNNING:
                return False
            prior = _load_attempt_payload(row["result_json"])
            stored = _append_attempt_history(
                {
                    **prior,
                    "status": ATTEMPT_NOT_DISPATCHED,
                    "error": str(reason)[:1000],
                },
                {
                    "outcome": "abandoned_before_send",
                    "attempt_class": ATTEMPT_NOT_DISPATCHED,
                    "at": now,
                },
            )
            stored["attempt_class"] = ATTEMPT_NOT_DISPATCHED
            cur.execute(
                "UPDATE v2_requirement_results SET status = ?, "
                "attempts = CASE WHEN attempts > 0 THEN attempts - 1 ELSE 0 END, "
                "result_json = ?, error = ?, updated_at = ? "
                "WHERE run_id = ? AND plan_digest = ? AND requirement_id = ? "
                "AND status = ?",
                (
                    STATE_FAILED,
                    json.dumps(stored, sort_keys=True, ensure_ascii=False, default=str),
                    str(reason)[:1000], now, self.run_id, self._plan_digest(), rid,
                    STATE_RUNNING,
                ),
            )
            return cur.rowcount == 1


def _conservative_provider_cost(
    input_tokens: int, output_tokens: int, model: str | None, *, measured: bool
) -> tuple[float | None, dict[str, Any] | None]:
    """A peak, all-cache-miss upper bound over the durably measured tokens.

    Mirrors the runtime's conservative estimate without importing the runtime
    (which imports this module). With no measured call both values are ``None``.
    """
    if not measured:
        return None, None
    try:
        from .deepseek import pricing_for
    except Exception:  # pragma: no cover - pricing is local and deterministic
        return None, None
    pricing = pricing_for(model)
    if pricing is None:
        return None, None
    rates = pricing.conservative_prices_per_1k()
    cost = round(
        input_tokens / 1000.0 * rates["pricing_input_per_1k"]
        + output_tokens / 1000.0 * rates["pricing_output_per_1k"],
        9,
    )
    return cost, {
        "pricing_input_per_1k": rates["pricing_input_per_1k"],
        "pricing_output_per_1k": rates["pricing_output_per_1k"],
        "currency": rates["currency"],
        "note": "peak, all-cache-miss upper bound; reported, not enforced",
    }


def _provider_requirement_id(request_fingerprint: str) -> str:
    return stable_hash("v2-provider-task", request_fingerprint)


def recover_all(db: Database, run_id: str, *, lifecycle_version: str = V2_DURABLE_VERSION) -> int:
    """Convenience wrapper: recover a run after a crash (reset ``running`` rows)."""
    return V2DurableRun(db, run_id, lifecycle_version=lifecycle_version).recover()
