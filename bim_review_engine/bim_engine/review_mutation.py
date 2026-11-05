"""Phase 5C — the single validated, auditable path for human review writes.

This module is the *only* place a human review decision is written. It reuses the
existing review contract (the ``review_status`` vocabulary and the
``review_status``/``review_note``/``reviewed_by``/``reviewed_at`` columns on
``findings`` and ``visual_findings``); it does not introduce a parallel status
system.

Guarantees:

* **Identity is revalidated at write time.** The run must exist and the finding
  must belong to that exact run; a finding from another project/run is rejected
  rather than mutated. The polymorphic integer id is always qualified by an
  explicit ``kind`` (``phase3_finding`` vs ``visual_finding``) because the two
  tables have independent id spaces.
* **Transitions are validated.** Unknown statuses are rejected, and a status
  change must be an allowed move in :data:`REVIEW_TRANSITIONS`. A same-status
  edit is only accepted when the explanation actually changes.
* **Writes are transactional.** The status columns, the revision counter and the
  append-only audit event are committed together or not at all.
* **The audit trail is non-destructive.** Every decision appends a row to
  ``review_events`` (enforced append-only by triggers). The original AI text,
  the finding fingerprint and the evidence are never rewritten.
* **Optimistic concurrency.** When the caller supplies ``expected_revision`` and
  it does not match the persisted counter, a :class:`ReviewConflictError` is
  raised and nothing is written.
* **Fail closed.** A blank reviewer identity or an over-long note is rejected
  before any SQL runs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from .constants import (
    REVIEW_KIND_PHASE3,
    REVIEW_KIND_VISUAL,
    REVIEW_KINDS,
    REVIEW_NOTE_MAX_LEN,
    REVIEW_ORIGIN_HUMAN_LOCAL,
    REVIEW_STATUSES,
    REVIEW_TRANSITIONS,
    REVIEW_UNREVIEWED,
)
from .storage import Database, utcnow

# (table, primary-key column, fingerprint column)
_KIND_TABLE: dict[str, tuple[str, str, str]] = {
    REVIEW_KIND_PHASE3: ("findings", "finding_id", "finding_fingerprint"),
    REVIEW_KIND_VISUAL: ("visual_findings", "visual_finding_id", "fingerprint"),
}


class ReviewError(Exception):
    """Base class for a rejected human review mutation."""


class ReviewValidationError(ReviewError):
    """Invalid kind, status, transition, identity or note."""


class ReviewNotFoundError(ReviewError):
    """The run or finding does not exist (or is out of scope)."""


class ReviewConflictError(ReviewError):
    """The finding changed since the caller read it, or the write is a no-op."""


@dataclass(frozen=True)
class ReviewBatchItem:
    """One explicitly identified finding in a bulk review request."""

    finding_kind: str
    finding_id: int
    expected_revision: int | None = None


# A bulk action is a reviewer productivity operation over one filtered list. It
# is deliberately bounded: a caller cannot submit an unbounded mutation request.
MAX_BULK_REVIEW_ITEMS = 1000


@dataclass(frozen=True)
class ReviewOutcome:
    """The authoritative state after a review write."""

    finding_kind: str
    finding_id: int
    run_id: str
    visual_run_id: str | None
    previous_status: str
    new_status: str
    note: str | None
    reviewed_by: str
    reviewed_at: str
    review_revision: int
    event_id: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding_kind": self.finding_kind,
            "finding_id": self.finding_id,
            "run_id": self.run_id,
            "visual_run_id": self.visual_run_id,
            "previous_status": self.previous_status,
            "new_status": self.new_status,
            "note": self.note,
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at,
            "review_revision": self.review_revision,
            "event_id": self.event_id,
        }


def _normalize_note(note: Any) -> str | None:
    if note is None:
        return None
    if not isinstance(note, str):
        raise ReviewValidationError("skýring verður að vera texti")
    cleaned = note.strip()
    if not cleaned:
        return None
    if len(cleaned) > REVIEW_NOTE_MAX_LEN:
        raise ReviewValidationError(
            f"skýring er of löng (hámark {REVIEW_NOTE_MAX_LEN} stafir)"
        )
    return cleaned


def _normalize_identity(reviewed_by: Any) -> str:
    if not isinstance(reviewed_by, str) or not reviewed_by.strip():
        raise ReviewValidationError("auðkenni yfirferðarmanns vantar")
    return reviewed_by.strip()[:200]


def _normalize_expected_revision(expected_revision: Any) -> int | None:
    if expected_revision is None:
        return None
    try:
        value = int(expected_revision)
    except (TypeError, ValueError) as exc:
        raise ReviewValidationError("ógilt endurskoðunarnúmer") from exc
    if value < 0:
        raise ReviewValidationError("endurskoðunarnúmer má ekki vera neikvætt")
    return value


def _row_get(row: Any, key: str, default: Any = None) -> Any:
    try:
        return row[key]
    except (IndexError, KeyError):
        return default


def _validate_transition(previous: str, new: str) -> None:
    if new not in REVIEW_STATUSES:
        raise ReviewValidationError(f"óþekkt yfirferðarstaða: {new}")
    if new == previous:
        return  # a same-status edit is allowed only when the note changes
    allowed = REVIEW_TRANSITIONS.get(previous, ())
    if new not in allowed:
        raise ReviewValidationError(
            f"óheimil yfirferð: {previous} -> {new}"
        )


def _require_run(cur: Any, run_id: str) -> None:
    run = cur.execute("SELECT run_id FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if run is None:
        raise ReviewNotFoundError(f"greining fannst ekki: {run_id}")


def _apply_review_in_transaction(
    cur: Any,
    *,
    run_id: str,
    finding_kind: str,
    finding_id: int,
    new_status: str,
    clean_note: str | None,
    reviewer: str,
    expected: int | None,
    allow_noop: bool,
    preserve_note_if_none: bool = False,
) -> tuple[ReviewOutcome, bool]:
    """Apply one already-validated decision inside an open transaction.

    The caller owns the transaction and has already validated the shared
    request fields (kind/status/note/reviewer). Returns the authoritative
    outcome and whether a durable change was written. A same-status request
    with an unchanged note is either an explicit no-op (allowed) or a truthful
    conflict (single-finding save), matching the pre-existing semantics.

    ``preserve_note_if_none`` is used only by the bulk path: when the reviewer
    did not type a shared explanation, each finding keeps its own pre-existing
    note. A bulk action must never silently erase individual reviewer notes.
    """
    table, id_col, fp_col = _KIND_TABLE[finding_kind]
    now = utcnow()

    row = cur.execute(
        f"SELECT * FROM {table} WHERE {id_col} = ?", (finding_id,)
    ).fetchone()
    if row is None:
        raise ReviewNotFoundError(f"athugasemd fannst ekki: {finding_id}")

    # Scope check: a caller cannot mutate a finding that belongs to another
    # project/run by guessing its integer id.
    if _row_get(row, "run_id") != run_id:
        raise ReviewNotFoundError("athugasemdin tilheyrir annarri greiningu")

    previous_status = _row_get(row, "review_status") or REVIEW_UNREVIEWED
    previous_note = _row_get(row, "review_note")
    previous_revision = int(_row_get(row, "review_revision", 0) or 0)
    visual_run_id = _row_get(row, "visual_run_id")
    fingerprint = _row_get(row, fp_col)

    # The single-finding path intentionally keeps its long-standing meaning:
    # `None` clears the note. The bulk path preserves each existing note unless
    # the reviewer explicitly typed a shared explanation.
    effective_note = (
        previous_note
        if preserve_note_if_none and clean_note is None
        else clean_note
    )

    if expected is not None and expected != previous_revision:
        raise ReviewConflictError(
            "athugasemdin hefur breyst síðan hún var sótt "
            f"(vænt {expected}, raun {previous_revision})"
        )

    _validate_transition(previous_status, new_status)
    if new_status == previous_status and (previous_note or None) == (effective_note or None):
        if allow_noop:
            return (
                ReviewOutcome(
                    finding_kind=finding_kind,
                    finding_id=finding_id,
                    run_id=run_id,
                    visual_run_id=visual_run_id,
                    previous_status=previous_status,
                    new_status=new_status,
                    note=effective_note,
                    reviewed_by=reviewer,
                    reviewed_at=_row_get(row, "reviewed_at") or now,
                    review_revision=previous_revision,
                    event_id=0,
                ),
                False,
            )
        raise ReviewConflictError("engin breyting á yfirferð")

    resulting_revision = previous_revision + 1
    updated = cur.execute(
        f"UPDATE {table} SET review_status = ?, review_note = ?, "
        "reviewed_by = ?, reviewed_at = ?, review_revision = ?, updated_at = ? "
        f"WHERE {id_col} = ?",
        (
            new_status, effective_note, reviewer, now, resulting_revision, now,
            finding_id,
        ),
    )
    if updated.rowcount != 1:
        # The row disappeared inside the transaction; fail closed.
        raise ReviewConflictError("athugasemdin fannst ekki við skrif")

    event = cur.execute(
        """
        INSERT INTO review_events (run_id, finding_kind, finding_id,
            visual_run_id, finding_fingerprint, previous_status, new_status,
            previous_note, note, reviewed_by, reviewed_at, expected_revision,
            resulting_revision, origin, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id, finding_kind, finding_id, visual_run_id, fingerprint,
            previous_status, new_status, previous_note, effective_note, reviewer,
            now, expected, resulting_revision, REVIEW_ORIGIN_HUMAN_LOCAL, now,
        ),
    )
    event_id = int(event.lastrowid)

    return (
        ReviewOutcome(
            finding_kind=finding_kind,
            finding_id=finding_id,
            run_id=run_id,
            visual_run_id=visual_run_id,
            previous_status=previous_status,
            new_status=new_status,
            note=effective_note,
            reviewed_by=reviewer,
            reviewed_at=now,
            review_revision=resulting_revision,
            event_id=event_id,
        ),
        True,
    )


def apply_review(
    db: Database,
    *,
    run_id: str,
    finding_kind: str,
    finding_id: int,
    new_status: str,
    note: Any = None,
    reviewed_by: str,
    expected_revision: int | None = None,
    allow_noop: bool = False,
) -> ReviewOutcome:
    """Validate and persist one human review decision, atomically.

    ``allow_noop`` is used only by the legacy store wrappers so that repeating the
    exact same decision is a harmless no-op instead of an error; a real edit or
    status change always writes a new audit event. The native mutation path
    (bridge/CLI) leaves it ``False`` so a stale no-op is surfaced honestly.
    """
    if finding_kind not in REVIEW_KINDS:
        raise ReviewValidationError(f"óþekkt tegund athugasemdar: {finding_kind}")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ReviewValidationError("greiningarauðkenni vantar")
    run_id = run_id.strip()
    try:
        finding_id = int(finding_id)
    except (TypeError, ValueError) as exc:
        raise ReviewValidationError("ógilt auðkenni athugasemdar") from exc
    if finding_id <= 0:
        raise ReviewValidationError("auðkenni athugasemdar verður að vera jákvæð heiltala")
    if not isinstance(new_status, str) or new_status not in REVIEW_STATUSES:
        raise ReviewValidationError(f"óþekkt yfirferðarstaða: {new_status}")

    clean_note = _normalize_note(note)
    reviewer = _normalize_identity(reviewed_by)
    expected = _normalize_expected_revision(expected_revision)

    with db.transaction() as cur:
        _require_run(cur, run_id)
        outcome, _changed = _apply_review_in_transaction(
            cur,
            run_id=run_id,
            finding_kind=finding_kind,
            finding_id=finding_id,
            new_status=new_status,
            clean_note=clean_note,
            reviewer=reviewer,
            expected=expected,
            allow_noop=allow_noop,
        )
        return outcome


def _normalize_batch_items(items: Any) -> list[ReviewBatchItem]:
    if not isinstance(items, (list, tuple)):
        raise ReviewValidationError("lotuyfirferð krefst lista af athugasemdum")
    if not items:
        raise ReviewValidationError("engin athugasemd valin")
    if len(items) > MAX_BULK_REVIEW_ITEMS:
        raise ReviewValidationError(
            f"of margar athugasemdir í einni aðgerð (hámark {MAX_BULK_REVIEW_ITEMS})"
        )
    normalized: list[ReviewBatchItem] = []
    seen: set[tuple[str, int]] = set()
    for raw in items:
        if isinstance(raw, ReviewBatchItem):
            kind = raw.finding_kind
            finding_id = raw.finding_id
            expected = raw.expected_revision
        elif isinstance(raw, dict):
            kind = raw.get("finding_kind", raw.get("kind"))
            finding_id = raw.get("finding_id")
            expected = raw.get("expected_revision")
        else:
            raise ReviewValidationError("ógilt atriði í lotuyfirferð")
        if kind not in REVIEW_KINDS:
            raise ReviewValidationError(f"óþekkt tegund athugasemdar: {kind}")
        try:
            finding_id = int(finding_id)
        except (TypeError, ValueError) as exc:
            raise ReviewValidationError("ógilt auðkenni athugasemdar") from exc
        if finding_id <= 0:
            raise ReviewValidationError(
                "auðkenni athugasemdar verður að vera jákvæð heiltala"
            )
        key = (str(kind), finding_id)
        if key in seen:
            raise ReviewValidationError(
                f"athugasemd er tvítekin í lotunni: {kind} {finding_id}"
            )
        seen.add(key)
        normalized.append(
            ReviewBatchItem(
                finding_kind=str(kind),
                finding_id=finding_id,
                expected_revision=_normalize_expected_revision(expected),
            )
        )
    return normalized


def apply_review_batch(
    db: Database,
    *,
    run_id: str,
    new_status: str,
    items: Any,
    note: Any = None,
    reviewed_by: str,
    allow_noop: bool = True,
) -> dict[str, Any]:
    """Apply one shared reviewer decision to explicitly identified findings.

    This is a thin extension of :func:`apply_review`: every item is still
    revalidated against the exact run, its own current revision and the same
    allowed-transition table, and every durable write appends its own
    independent audit event. Per-item review records, revisions, notes and
    provenance are never merged.

    The whole batch is one SQLite transaction. A validation/conflict/not-found
    refusal rolls the entire batch back, so the caller can never observe a
    partially applied action as complete success. A finding that is already in
    the requested status with the same effective note is reported as an
    explicit unchanged item (``changed=False``) and writes nothing.

    When ``note`` is omitted, each finding keeps its own pre-existing note; a
    shared explanation is applied only when the reviewer actually supplied one.
    """
    if not isinstance(run_id, str) or not run_id.strip():
        raise ReviewValidationError("greiningarauðkenni vantar")
    run_id = run_id.strip()
    if not isinstance(new_status, str) or new_status not in REVIEW_STATUSES:
        raise ReviewValidationError(f"óþekkt yfirferðarstaða: {new_status}")

    clean_note = _normalize_note(note)
    reviewer = _normalize_identity(reviewed_by)
    batch_items = _normalize_batch_items(items)

    outcomes: list[dict[str, Any]] = []
    changed = 0
    with db.transaction() as cur:
        _require_run(cur, run_id)
        for item in batch_items:
            outcome, wrote = _apply_review_in_transaction(
                cur,
                run_id=run_id,
                finding_kind=item.finding_kind,
                finding_id=item.finding_id,
                new_status=new_status,
                clean_note=clean_note,
                reviewer=reviewer,
                expected=item.expected_revision,
                allow_noop=allow_noop,
                preserve_note_if_none=True,
            )
            payload = outcome.to_dict()
            payload["changed"] = wrote
            outcomes.append(payload)
            if wrote:
                changed += 1

    return {
        "run_id": run_id,
        "new_status": new_status,
        "note": clean_note,
        "reviewed_by": reviewer,
        "requested": len(batch_items),
        "changed": changed,
        "unchanged": len(batch_items) - changed,
        "outcomes": outcomes,
    }


def list_review_events(
    db: Database, run_id: str, finding_kind: str, finding_id: int
) -> list[dict[str, Any]]:
    """Complete, append-only history for one finding (oldest first)."""
    if finding_kind not in REVIEW_KINDS:
        raise ReviewValidationError(f"óþekkt tegund athugasemdar: {finding_kind}")
    try:
        finding_id = int(finding_id)
    except (TypeError, ValueError) as exc:
        raise ReviewValidationError("ógilt auðkenni athugasemdar") from exc
    rows = db.conn.execute(
        "SELECT * FROM review_events WHERE run_id = ? AND finding_kind = ? "
        "AND finding_id = ? ORDER BY event_id",
        (run_id, finding_kind, finding_id),
    ).fetchall()
    return [dict(r) for r in rows]


def review_event_count(db: Database, run_id: str, finding_kind: str, finding_id: int) -> int:
    row = db.conn.execute(
        "SELECT COUNT(*) AS n FROM review_events WHERE run_id = ? AND finding_kind = ? "
        "AND finding_id = ?",
        (run_id, finding_kind, finding_id),
    ).fetchone()
    return int(row["n"]) if row else 0


def local_reviewer_identity() -> str:
    """The local Windows-user identity for this development build.

    This is a *local* operating-system account name (``DOMAIN\\user`` when a
    domain is present), not a verified enterprise identity. It is derived from
    the process environment of the trusted native backend and is never accepted
    from the user interface, so a caller cannot claim to be someone else.
    """
    domain = (os.environ.get("USERDOMAIN") or "").strip()
    user = (os.environ.get("USERNAME") or os.environ.get("USER") or "").strip()
    if not user:
        return "staðbundinn notandi"
    computer = (os.environ.get("COMPUTERNAME") or "").strip()
    if domain and domain.upper() not in ("", "WORKGROUP") and domain.upper() != computer.upper():
        return f"{domain}\\{user}"
    return user


__all__ = [
    "ReviewError",
    "ReviewValidationError",
    "ReviewNotFoundError",
    "ReviewConflictError",
    "ReviewOutcome",
    "ReviewBatchItem",
    "MAX_BULK_REVIEW_ITEMS",
    "apply_review",
    "apply_review_batch",
    "list_review_events",
    "review_event_count",
    "local_reviewer_identity",
]
