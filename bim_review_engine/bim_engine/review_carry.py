"""PHASE 3A — read-only previous-decision planner (derive-on-read).

The planner answers one question for the review contract: *does the immediately
preceding analysis run of the same project hold a human decision for this exact
finding, and is it safe to present as a one-click carry candidate?* It never
writes a review status, a review event, a finding, a comparison or a schema row.
The current run's review state therefore remains exactly as persisted.

Owner decisions implemented here (binding for PHASE 3A):

* confirmation-first — a candidate is displayed, never applied;
* no schema change and no persisted candidate table;
* ``rejected``/``resolved`` are never candidates;
* the display-only ancestry walk is bounded to three valid ``previous_run``
  links; confirmation always refers to the nearest human decision;
* a candidate counts as *unreviewed* in every existing count/report bucket;
* any rule/rule-set/index/engine version difference is ``needs_confirmation``;
* missing metadata or an unknown producer fails closed as ``context_unproven``.

Previous-run pointer
--------------------
``desktop/src-tauri/src/commands.rs::prepare_fresh_review_run`` stores exactly::

    Fresh review after verified source change; previous_run=<run-id>

Only that exact single-token note is accepted. A missing note is
``no_previous_run_pointer``; any other shape is
``malformed_previous_run_note``. The pointer must resolve to a run in this
database with the same normalised ``runs.source_root`` and a completed latest
detection pass.

Rule/producer context registry (Q3)
-----------------------------------
Only the stored fields named by Q3 are implemented. Every other rule or
producer has no checker and therefore resolves to
``needs_confirmation`` / ``context_unproven`` (fail closed).

======================  ======================================================
Key                     Compared persisted context
======================  ======================================================
R-A1                    evidence page set + versions only (evidence-local)
R-I1                    evidence page set + versions only (evidence-local)
R-J1                    evidence page set + versions only (evidence-local)
R-J2                    ``type_page_uid``, ``type_footprint``, ``tolerance_mm``
R-J3                    ``schedule_page_uid``, ``defined_marks``
R-J4                    ``source_page_uid``/``target_page_uid``,
                        ``source_rectangle``/``target_rectangle``, ``basis``,
                        ``property_kind`` (Q3 pages/rectangles/property)
R-J6                    ``source_levels_mm``, ``target_levels_mm``,
                        ``rank``, ``level_count``
cross_view              evidence page set + versions only (evidence-local)
cross_revision          evidence page set + versions only (evidence-local)
native dimension        ``correspondence_basis``, ``pipeline``,
comparison              ``scope``, relationship/page relationship
duplicate submission    persisted ``duplicate_submission`` proof
project property        persisted ``project_property`` scope/property/values
grid subject            persisted ``grid_correspondence`` proof + scales
everything else         no checker → ``context_unproven``
======================  ======================================================

The comparison of each stored field is a JSON canonical-equality test. Missing
input on either side is ``context_unproven``; a difference is
``context_changed``. A value is never used to *infer* identity; this module only
compares context that the finding producer already persisted.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping

from .constants import (
    DET_COMPLETED,
    REVIEW_ACCEPTED,
    REVIEW_DEFERRED,
    REVIEW_KIND_PHASE3,
    REVIEW_KIND_VISUAL,
    REVIEW_ORIGIN_HUMAN_LOCAL,
    REVIEW_REJECTED,
    REVIEW_RESOLVED,
    REVIEW_UNREVIEWED,
)
from .cross_view_comparison import CROSS_VIEW_SCOPE
from .duplicate_submission import DUPLICATE_SUBMISSION_SCOPE
from .finding_provenance import (
    PRODUCER_UNKNOWN,
    PRODUCER_V1_DUPLICATE_SUBMISSION,
    PRODUCER_V1_NATIVE,
    PRODUCER_V1_OCR_ASSISTED,
    PRODUCER_V2_DETERMINISTIC,
    producer_key,
)
from .native_dimension_comparison import CROSS_REVISION_SCOPE
from .storage import Database


REVIEW_CARRY_VERSION = "1.0.0"

#: Classification values. A dropped finding has no entry at all.
CLASSIFICATION_CANDIDATE = "candidate"
CLASSIFICATION_NEEDS_CONFIRMATION = "needs_confirmation"

#: Closed reason enum for ``needs_confirmation``.
REASON_REJECTED_OR_RESOLVED = "rejected_or_resolved_never_auto"
REASON_EVIDENCE_CHANGED = "evidence_changed"
REASON_VERSION_CHANGED = "version_changed"
REASON_VERSION_UNPROVEN = "version_unproven"
REASON_CONTEXT_CHANGED = "context_changed"
REASON_CONTEXT_UNPROVEN = "context_unproven"
REASON_CURRENT_STALE = "current_stale"
REASON_CURRENT_ALREADY_REVIEWED = "current_already_reviewed"
REASON_CHAIN_GAP = "chain_gap"
REASON_CURRENT_SOURCE_UNVERIFIED = "current_source_unverified"

NEEDS_CONFIRMATION_REASONS = frozenset(
    {
        REASON_REJECTED_OR_RESOLVED,
        REASON_EVIDENCE_CHANGED,
        REASON_VERSION_CHANGED,
        REASON_VERSION_UNPROVEN,
        REASON_CONTEXT_CHANGED,
        REASON_CONTEXT_UNPROVEN,
        REASON_CURRENT_STALE,
        REASON_CURRENT_ALREADY_REVIEWED,
        REASON_CHAIN_GAP,
        REASON_CURRENT_SOURCE_UNVERIFIED,
    }
)

#: Reasons why the whole plan is unavailable. These are not finding reasons.
UNAVAILABLE_NO_POINTER = "no_previous_run_pointer"
UNAVAILABLE_MALFORMED = "malformed_previous_run_note"
UNAVAILABLE_SELF = "self_referencing_previous_run"
UNAVAILABLE_NOT_FOUND = "previous_run_not_found"
UNAVAILABLE_CROSS_PROJECT = "previous_run_cross_project"
UNAVAILABLE_DETECTION_INCOMPLETE = "previous_run_detection_incomplete"
UNAVAILABLE_CURRENT_NOT_FOUND = "current_run_not_found"

_PREVIOUS_RUN_NOTE_RE = re.compile(
    r"^Fresh review after verified source change; previous_run=([A-Za-z0-9._:-]+)$"
)

#: Bound SQL parameters below the common SQLite limit. The finding fetch also
#: binds the run id, so 499 fingerprints + run id stays at 500 parameters.
_SQL_CHUNK = 499
_NOTE_MAX = 500
_ELLIPSIS = "\u2026"

_ACCEPTED_PREVIOUS_STATUSES = frozenset({REVIEW_ACCEPTED, REVIEW_DEFERRED})
_HUMAN_DECISION_STATUSES = frozenset(
    {REVIEW_ACCEPTED, REVIEW_REJECTED, REVIEW_DEFERRED, REVIEW_RESOLVED}
)

_VISUAL_VERSION_KEYS = (
    "rule_version",
    "comparison_engine_version",
    "native_dimension_comparison_version",
    "cross_view_comparison_version",
    "cross_revision_comparison_version",
    "revision_pair_version",
    "duplicate_submission_version",
    "project_property_version",
    "grid_subject_comparison_version",
    "correspondence_version",
    "value_independent_correspondence_version",
)


@dataclass(frozen=True)
class CarryPlan:
    """The complete read-only projection for one review-contract build."""

    policy_version: str = REVIEW_CARRY_VERSION
    available: bool = False
    reason: str | None = None
    previous_run_id: str | None = None
    decisions: Mapping[tuple[str, str], Mapping[str, Any]] = field(
        default_factory=dict
    )
    candidate_count: int = 0
    needs_confirmation_count: int = 0
    reason_counts: Mapping[str, int] = field(default_factory=dict)

    def decision_for(
        self, kind: str | None, fingerprint: str | None
    ) -> Mapping[str, Any] | None:
        if not kind or not fingerprint:
            return None
        return self.decisions.get((str(kind), str(fingerprint)))

    def contract(self) -> dict[str, Any]:
        return {
            "policy_version": self.policy_version,
            "available": bool(self.available),
            "reason": self.reason,
            "candidate_count": int(self.candidate_count),
            "needs_confirmation_count": int(self.needs_confirmation_count),
            "reason_counts": dict(self.reason_counts),
            "previous_run_id": self.previous_run_id,
        }


@dataclass(frozen=True)
class _RunMeta:
    run_id: str
    source_root: str
    started_at: str | None
    latest_detection_status: str | None
    rule_set_version: str | None
    engine_version: str | None
    index_rule_version: str | None
    previous_run_id: str | None
    notes_error: str | None


@dataclass
class _Decision:
    classification: str
    reason: str | None
    payload: dict[str, Any]


def _chunks(values: Iterable[Any], size: int = _SQL_CHUNK) -> Iterable[list[Any]]:
    items = list(values)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _placeholders(count: int) -> str:
    return ",".join("?" for _ in range(count))


def _normalize_path(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return os.path.normcase(os.path.normpath(text))


def _text(value: Any) -> str:
    return str(value or "").strip()


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def _canonical(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def _load_json_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    try:
        parsed = json.loads(str(value or "{}"))
    except (TypeError, ValueError):
        return {}
    return dict(parsed) if isinstance(parsed, Mapping) else {}


def _truncate_note(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    if not text:
        return None
    if len(text) <= _NOTE_MAX:
        return text
    return text[: _NOTE_MAX - 1] + _ELLIPSIS


def _parse_previous_run(notes: Any) -> tuple[str | None, str | None]:
    if notes is None or not str(notes).strip():
        return None, UNAVAILABLE_NO_POINTER
    text = str(notes).strip()
    if "previous_run=" not in text:
        return None, UNAVAILABLE_NO_POINTER
    if text.count("previous_run=") != 1:
        return None, UNAVAILABLE_MALFORMED
    match = _PREVIOUS_RUN_NOTE_RE.fullmatch(text)
    if match is None:
        return None, UNAVAILABLE_MALFORMED
    return match.group(1), None


def _latest_detection(db: Database, run_id: str) -> sqlite3.Row | None:
    return db.conn.execute(
        "SELECT * FROM detection_runs WHERE run_id = ? "
        "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()


def _run_meta(db: Database, run_id: str) -> _RunMeta | None:
    run = db.get_run(run_id)
    if run is None:
        return None
    detection = _latest_detection(db, run_id)
    index_row = db.conn.execute(
        "SELECT rule_version FROM index_run_meta WHERE run_id = ?", (run_id,)
    ).fetchone()
    engine_version = (
        _text(detection["engine_version"]) if detection is not None else ""
    ) or _text(run["engine_version"])
    previous_run_id, notes_error = _parse_previous_run(run["notes"])
    return _RunMeta(
        run_id=run_id,
        source_root=_text(run["source_root"]),
        started_at=run["started_at"] if "started_at" in run.keys() else None,
        latest_detection_status=(
            _text(detection["status"]) if detection is not None else None
        ),
        rule_set_version=(
            _text(detection["rule_set_version"])
            if detection is not None
            else None
        ),
        engine_version=engine_version or None,
        index_rule_version=(
            _text(index_row["rule_version"]) if index_row is not None else None
        ),
        previous_run_id=previous_run_id,
        notes_error=notes_error,
    )


def _link_error(parent: _RunMeta | None, candidate: _RunMeta | None) -> str | None:
    if candidate is None:
        return UNAVAILABLE_NOT_FOUND
    if parent is not None and candidate.run_id == parent.run_id:
        return UNAVAILABLE_SELF
    if parent is not None and _normalize_path(parent.source_root) != _normalize_path(
        candidate.source_root
    ):
        return UNAVAILABLE_CROSS_PROJECT
    if _text(candidate.latest_detection_status) != DET_COMPLETED:
        return UNAVAILABLE_DETECTION_INCOMPLETE
    return None


def _fetch_findings(
    db: Database, run_id: str, kind: str, fingerprints: Iterable[str]
) -> dict[str, sqlite3.Row]:
    table = "findings" if kind == REVIEW_KIND_PHASE3 else "visual_findings"
    column = "finding_fingerprint" if kind == REVIEW_KIND_PHASE3 else "fingerprint"
    out: dict[str, sqlite3.Row] = {}
    for chunk in _chunks(sorted({str(item) for item in fingerprints if item})):
        if not chunk:
            continue
        rows = db.conn.execute(
            f"SELECT * FROM {table} WHERE run_id = ? AND {column} IN "
            f"({_placeholders(len(chunk))})",
            (run_id, *chunk),
        )
        for row in rows:
            out[str(row[column])] = row
    return out


def _phase3_evidence_pages(
    db: Database, finding_ids: Iterable[int]
) -> dict[int, set[str]]:
    ids = sorted({int(item) for item in finding_ids})
    pages: dict[int, set[str]] = {item: set() for item in ids}
    for chunk in _chunks(ids):
        if not chunk:
            continue
        placeholders = _placeholders(len(chunk))
        for row in db.conn.execute(
            f"SELECT finding_id, page_uid FROM finding_evidence "
            f"WHERE finding_id IN ({placeholders})",
            tuple(chunk),
        ):
            page = _text(row["page_uid"])
            if page:
                pages[int(row["finding_id"])].add(page)
        for row in db.conn.execute(
            f"SELECT finding_id, page_uid FROM finding_drawings "
            f"WHERE finding_id IN ({placeholders})",
            tuple(chunk),
        ):
            page = _text(row["page_uid"])
            if page:
                pages[int(row["finding_id"])].add(page)
    return pages


def _visual_evidence_pages(
    db: Database, rows: Iterable[sqlite3.Row]
) -> dict[int, set[str]]:
    rows = list(rows)
    pages: dict[int, set[str]] = {}
    observation_to_findings: dict[int, list[int]] = {}
    for row in rows:
        finding_id = int(row["visual_finding_id"])
        bucket = pages.setdefault(finding_id, set())
        page = _text(row["source_page_uid"])
        if page:
            bucket.add(page)
        try:
            targets = json.loads(str(row["target_page_uids_json"] or "[]"))
        except (TypeError, ValueError):
            targets = []
        if isinstance(targets, list):
            for target in targets:
                if _text(target):
                    bucket.add(_text(target))
        comparison = _load_json_mapping(row["comparison_json"])
        for side in ("source", "target"):
            side_value = comparison.get(side)
            if isinstance(side_value, Mapping) and _text(side_value.get("page_uid")):
                bucket.add(_text(side_value.get("page_uid")))
        observation_id = row["observation_id"]
        if observation_id is not None:
            observation_to_findings.setdefault(int(observation_id), []).append(
                finding_id
            )
    for chunk in _chunks(sorted(observation_to_findings)):
        if not chunk:
            continue
        for row in db.conn.execute(
            f"SELECT observation_id, page_uid FROM visual_observations "
            f"WHERE observation_id IN ({_placeholders(len(chunk))})",
            tuple(chunk),
        ):
            page = _text(row["page_uid"])
            if not page:
                continue
            for finding_id in observation_to_findings.get(
                int(row["observation_id"]), []
            ):
                pages[finding_id].add(page)
    return pages


def _review_events(
    db: Database, run_id: str
) -> dict[tuple[str, int], list[sqlite3.Row]]:
    out: dict[tuple[str, int], list[sqlite3.Row]] = {}
    for row in db.conn.execute(
        "SELECT * FROM review_events WHERE run_id = ? ORDER BY event_id",
        (run_id,),
    ):
        out.setdefault(
            (str(row["finding_kind"]), int(row["finding_id"])), []
        ).append(row)
    return out


def _human_decision(
    events: Mapping[tuple[str, int], list[sqlite3.Row]],
    kind: str,
    finding_id: int,
    review_revision: int,
) -> sqlite3.Row | None:
    for event in reversed(events.get((kind, int(finding_id)), [])):
        if str(event["origin"]) != REVIEW_ORIGIN_HUMAN_LOCAL:
            continue
        if int(event["resulting_revision"] or 0) != int(review_revision):
            continue
        if str(event["new_status"]) not in _HUMAN_DECISION_STATUSES:
            return None
        return event
    return None


def _version_signature(
    kind: str, row: sqlite3.Row, comparison: Mapping[str, Any]
) -> dict[str, str] | None:
    if kind == REVIEW_KIND_PHASE3:
        version = _text(row["rule_version"])
        return {"rule_version": version} if version else None
    signature: dict[str, str] = {}
    for key in _VISUAL_VERSION_KEYS:
        value = comparison.get(key)
        if _has_value(value):
            signature[key] = str(value)
    return signature or None


def _compare_version_maps(
    current: Mapping[str, str] | None, previous: Mapping[str, str] | None
) -> str:
    if not current or not previous:
        return "unproven"
    keys = set(current) | set(previous)
    if not keys:
        return "unproven"
    for key in sorted(keys):
        current_value = current.get(key)
        previous_value = previous.get(key)
        if not current_value or not previous_value:
            return "unproven"
        if current_value != previous_value:
            return "changed"
    return "match"


def _run_version_status(current: _RunMeta, previous: _RunMeta) -> str:
    for field_name in (
        "rule_set_version",
        "index_rule_version",
        "engine_version",
    ):
        current_value = getattr(current, field_name)
        previous_value = getattr(previous, field_name)
        if not current_value or not previous_value:
            return "unproven"
        if current_value != previous_value:
            return "changed"
    if (
        _text(current.latest_detection_status) != DET_COMPLETED
        or _text(previous.latest_detection_status) != DET_COMPLETED
    ):
        return "unproven"
    return "match"


# ---------------------------------------------------------------------------
# Context checkers (Q3). These are intentionally small and field-based.
# ---------------------------------------------------------------------------


def _evidence_local(
    current: Mapping[str, Any], previous: Mapping[str, Any]
) -> tuple[str, str | None]:
    return "match", None


def _field_checker(
    fields: tuple[str, ...],
) -> Callable[[Mapping[str, Any], Mapping[str, Any]], tuple[str, str | None]]:
    def check(
        current: Mapping[str, Any], previous: Mapping[str, Any]
    ) -> tuple[str, str | None]:
        for field_name in fields:
            if not _has_value(current.get(field_name)) or not _has_value(
                previous.get(field_name)
            ):
                return "unproven", REASON_CONTEXT_UNPROVEN
        for field_name in fields:
            if _canonical(current.get(field_name)) != _canonical(
                previous.get(field_name)
            ):
                return "changed", REASON_CONTEXT_CHANGED
        return "match", None

    return check


def _check_native_dimension(
    current: Mapping[str, Any], previous: Mapping[str, Any]
) -> tuple[str, str | None]:
    for field_name in ("correspondence_basis", "pipeline", "scope"):
        if not _has_value(current.get(field_name)) or not _has_value(
            previous.get(field_name)
        ):
            return "unproven", REASON_CONTEXT_UNPROVEN
    for field_name in ("correspondence_basis", "pipeline", "scope"):
        if current.get(field_name) != previous.get(field_name):
            return "changed", REASON_CONTEXT_CHANGED
    for field_name in ("relationship", "page_relationship"):
        current_value = current.get(field_name)
        previous_value = previous.get(field_name)
        if current_value is None and previous_value is None:
            continue
        if _canonical(current_value) != _canonical(previous_value):
            return "changed", REASON_CONTEXT_CHANGED
    return "match", None


def _check_duplicate_submission(
    current: Mapping[str, Any], previous: Mapping[str, Any]
) -> tuple[str, str | None]:
    current_proof = current.get("duplicate_submission")
    previous_proof = previous.get("duplicate_submission")
    if not isinstance(current_proof, Mapping) or not isinstance(
        previous_proof, Mapping
    ):
        return "unproven", REASON_CONTEXT_UNPROVEN
    if _canonical(current_proof) != _canonical(previous_proof):
        return "changed", REASON_CONTEXT_CHANGED
    return "match", None


def _check_project_property(
    current: Mapping[str, Any], previous: Mapping[str, Any]
) -> tuple[str, str | None]:
    fields = (
        "project_scope",
        "property_name",
        "element_identifier",
        "direction",
        "unit",
        "datum",
        "source_value",
        "target_value",
        "source_page_uid",
        "target_page_uid",
    )
    current_payload = current.get("project_property")
    previous_payload = previous.get("project_property")
    if not isinstance(current_payload, Mapping) or not isinstance(
        previous_payload, Mapping
    ):
        return "unproven", REASON_CONTEXT_UNPROVEN
    return _field_checker(fields)(current_payload, previous_payload)


def _check_grid_subject(
    current: Mapping[str, Any], previous: Mapping[str, Any]
) -> tuple[str, str | None]:
    current_proof = current.get("grid_correspondence")
    previous_proof = previous.get("grid_correspondence")
    if not isinstance(current_proof, Mapping) or not isinstance(
        previous_proof, Mapping
    ):
        return "unproven", REASON_CONTEXT_UNPROVEN
    fields = (
        "correspondence_basis",
        "correspondence_version",
        "comparison_eligible",
        "scope",
        "system_id",
        "orientation",
        "axis_pair",
    )
    for field_name in fields:
        if not _has_value(current_proof.get(field_name)) or not _has_value(
            previous_proof.get(field_name)
        ):
            return "unproven", REASON_CONTEXT_UNPROVEN
    for field_name in fields:
        if _canonical(current_proof.get(field_name)) != _canonical(
            previous_proof.get(field_name)
        ):
            return "changed", REASON_CONTEXT_CHANGED
    for side in ("source", "target"):
        current_side = current_proof.get(side)
        previous_side = previous_proof.get(side)
        if not isinstance(current_side, Mapping) or not isinstance(
            previous_side, Mapping
        ):
            return "unproven", REASON_CONTEXT_UNPROVEN
        current_scale = current_side.get("scale_denominator")
        previous_scale = previous_side.get("scale_denominator")
        if not _has_value(current_scale) or not _has_value(previous_scale):
            return "unproven", REASON_CONTEXT_UNPROVEN
        if current_scale != previous_scale:
            return "changed", REASON_CONTEXT_CHANGED
    return "match", None


#: Closed registry. Unknown keys never fall back to a permissive checker.
CONTEXT_CHECKERS: dict[
    str, Callable[[Mapping[str, Any], Mapping[str, Any]], tuple[str, str | None]]
] = {
    "R-A1": _evidence_local,
    "R-I1": _evidence_local,
    "R-J1": _evidence_local,
    "R-J2": _field_checker(("type_page_uid", "type_footprint", "tolerance_mm")),
    "R-J3": _field_checker(("schedule_page_uid", "defined_marks")),
    "R-J4": _field_checker(
        (
            "source_page_uid",
            "target_page_uid",
            "source_rectangle",
            "target_rectangle",
            "basis",
            "property_kind",
        )
    ),
    "R-J6": _field_checker(
        ("source_levels_mm", "target_levels_mm", "rank", "level_count")
    ),
    "cross_view": _evidence_local,
    "cross_revision": _evidence_local,
    "native_dimension_comparison": _check_native_dimension,
    "duplicate_submission": _check_duplicate_submission,
    "project_property": _check_project_property,
    "grid_subject": _check_grid_subject,
}


def _context_key(
    kind: str, row: sqlite3.Row, comparison: Mapping[str, Any]
) -> str | None:
    if kind == REVIEW_KIND_PHASE3:
        rule_id = _text(row["rule_id"]).upper()
        return rule_id or None
    if isinstance(comparison.get("duplicate_submission"), Mapping):
        return "duplicate_submission"
    if isinstance(comparison.get("grid_correspondence"), Mapping):
        return "grid_subject"
    pipeline = _text(
        comparison.get("pipeline") or comparison.get("comparison_pipeline")
    )
    if pipeline == "v1_project_property" or isinstance(
        comparison.get("project_property"), Mapping
    ):
        return "project_property"
    scope = _text(comparison.get("scope"))
    if comparison.get("cross_view") is not None or scope == CROSS_VIEW_SCOPE:
        return "cross_view"
    if (
        comparison.get("revision_pair") is not None
        or comparison.get("revision_basis")
        or comparison.get("base_identifier")
        or scope == CROSS_REVISION_SCOPE
    ):
        return "cross_revision"
    producer = producer_key(
        comparison,
        provider=row["provider"] if "provider" in row.keys() else None,
        skill_id=row["skill_id"] if "skill_id" in row.keys() else None,
    )
    if producer == PRODUCER_V1_DUPLICATE_SUBMISSION:
        return "duplicate_submission"
    if producer in {
        PRODUCER_V1_NATIVE,
        PRODUCER_V1_OCR_ASSISTED,
        PRODUCER_V2_DETERMINISTIC,
    }:
        return "native_dimension_comparison"
    if producer == PRODUCER_UNKNOWN:
        return None
    return None


def _context_status(
    kind: str,
    current_row: sqlite3.Row,
    previous_row: sqlite3.Row,
    current_comparison: Mapping[str, Any],
    previous_comparison: Mapping[str, Any],
) -> tuple[str, str | None]:
    key = _context_key(kind, current_row, current_comparison)
    if key is None or key != _context_key(kind, previous_row, previous_comparison):
        return "unproven", REASON_CONTEXT_UNPROVEN
    checker = CONTEXT_CHECKERS.get(key)
    if checker is None:
        return "unproven", REASON_CONTEXT_UNPROVEN
    return checker(current_comparison, previous_comparison)


# ---------------------------------------------------------------------------
# Current-state helpers (fallback for direct calls; the contract passes its
# already-projected findings so staleness is authoritative there).
# ---------------------------------------------------------------------------


def _current_visual_runs(db: Database, run_id: str) -> dict[str, dict[str, Any]]:
    from .native_dimension_comparison import NATIVE_DIMENSION_COMPARISON_PHASE
    from .v2_comparison import V2_COMPARISON_PHASE

    rows = list(
        db.conn.execute(
            "SELECT visual_run_id, phase, started_at FROM visual_runs "
            "WHERE run_id = ? ORDER BY started_at, visual_run_id",
            (run_id,),
        )
    )
    meta: dict[str, dict[str, Any]] = {}
    provider = [
        row
        for row in rows
        if _text(row["phase"])
        not in {V2_COMPARISON_PHASE, NATIVE_DIMENSION_COMPARISON_PHASE}
    ]
    native = [
        row
        for row in rows
        if _text(row["phase"]) == NATIVE_DIMENSION_COMPARISON_PHASE
    ]
    latest_provider = _text(provider[-1]["visual_run_id"]) if provider else None
    latest_native = _text(native[-1]["visual_run_id"]) if native else None
    for row in rows:
        phase = _text(row["phase"])
        latest = (
            latest_native
            if phase == NATIVE_DIMENSION_COMPARISON_PHASE
            else latest_provider
        )
        visual_run_id = _text(row["visual_run_id"])
        meta[visual_run_id] = {
            "visual_run_id": visual_run_id,
            "stale": latest is None or visual_run_id != latest,
        }
    return meta


def _current_machine_stale(
    db: Database,
    run_id: str,
    row: sqlite3.Row,
    kind: str,
    latest_detection_id: str | None,
    visual_runs: Mapping[str, dict[str, Any]],
) -> bool:
    if kind == REVIEW_KIND_PHASE3:
        if not latest_detection_id:
            return True
        return _text(row["last_seen_detection_id"]) != latest_detection_id
    visual_run_id = _text(row["visual_run_id"])
    meta = visual_runs.get(visual_run_id)
    return True if meta is None else bool(meta["stale"])


# ---------------------------------------------------------------------------
# Public planner
# ---------------------------------------------------------------------------


def _unavailable(
    reason: str, previous_run_id: str | None
) -> CarryPlan:
    return CarryPlan(
        available=False,
        reason=reason,
        previous_run_id=previous_run_id,
    )


def sources_verified_current(source_freshness: Mapping[str, Any] | None) -> bool:
    """Return True only for the contract's explicit verified-current projection.

    Missing, malformed or incomplete freshness input fails closed. The contract
    states are ``current``, ``changed``, ``missing``, ``unreadable``,
    ``unavailable`` and ``unverified``; only an explicit ``current=True`` with
    ``status="current"`` permits a one-click candidate.
    """
    if not isinstance(source_freshness, Mapping):
        return False
    if source_freshness.get("current") is not True:
        return False
    return _text(source_freshness.get("status")) == "current"


def _gate_on_source_freshness(
    classification: str,
    reason: str | None,
    *,
    sources_current: bool,
    current_override: Mapping[str, Any],
) -> tuple[str, str | None]:
    """Fail closed when the current run's sources are not verified current.

    An otherwise-eligible candidate becomes ``needs_confirmation`` with
    ``current_source_unverified``. A source-staleness reason (changed, missing
    or unreadable bytes) is replaced by the same reason because the machine
    claim itself is not verifiably current. Every other existing
    ``needs_confirmation`` reason is preserved.
    """
    if sources_current:
        return classification, reason
    if classification == CLASSIFICATION_CANDIDATE:
        return CLASSIFICATION_NEEDS_CONFIRMATION, REASON_CURRENT_SOURCE_UNVERIFIED
    if (
        classification == CLASSIFICATION_NEEDS_CONFIRMATION
        and reason == REASON_CURRENT_STALE
        and bool(current_override.get("source_freshness_stale"))
    ):
        return CLASSIFICATION_NEEDS_CONFIRMATION, REASON_CURRENT_SOURCE_UNVERIFIED
    return classification, reason


def plan_previous_decisions(
    db: Database,
    run_id: str,
    *,
    current_findings: Iterable[Mapping[str, Any]] | None = None,
    source_freshness: Mapping[str, Any] | None = None,
) -> CarryPlan:
    """Plan the previous-decision projection for one run. Read-only.

    ``current_findings`` is the contract's already-projected finding list. When
    supplied, its ``machine_stale``/``review_status`` values are authoritative;
    this avoids duplicating the contract's V2/dependency staleness rules. A
    direct two-argument call uses a conservative fallback documented above.

    ``source_freshness`` is the contract's current-run source projection. A
    missing value (the default) is treated as *unverified* so a caller outside
    the contract can never receive a candidate from unproven sources.
    """
    current_meta = _run_meta(db, run_id)
    if current_meta is None:
        return _unavailable(UNAVAILABLE_CURRENT_NOT_FOUND, None)
    if current_meta.notes_error is not None:
        return _unavailable(current_meta.notes_error, current_meta.previous_run_id)

    previous_run_id = current_meta.previous_run_id
    if not previous_run_id:
        return _unavailable(UNAVAILABLE_NO_POINTER, None)

    previous_meta = _run_meta(db, previous_run_id)
    link_error = _link_error(current_meta, previous_meta)
    if link_error is not None:
        return _unavailable(link_error, previous_run_id)
    assert previous_meta is not None

    # Bound the display-only ancestry walk to three valid links. A malformed
    # older pointer is a chain gap, not a reason to fail the whole plan.
    chain: list[tuple[int, _RunMeta]] = [(1, previous_meta)]
    chain_link_error: str | None = None
    parent = previous_meta
    if previous_meta.notes_error not in (None, UNAVAILABLE_NO_POINTER):
        chain_link_error = previous_meta.notes_error
    else:
        next_run_id = previous_meta.previous_run_id
        depth = 2
        while next_run_id and depth <= 3:
            meta = _run_meta(db, next_run_id)
            error = _link_error(parent, meta)
            if error is not None:
                chain_link_error = error
                break
            assert meta is not None
            chain.append((depth, meta))
            parent = meta
            if meta.notes_error not in (None, UNAVAILABLE_NO_POINTER):
                chain_link_error = meta.notes_error
                break
            next_run_id = meta.previous_run_id
            depth += 1

    # Current rows (grouped queries; no per-finding SQL).
    current_rows: dict[str, list[sqlite3.Row]] = {
        REVIEW_KIND_PHASE3: list(
            db.conn.execute("SELECT * FROM findings WHERE run_id = ?", (run_id,))
        ),
        REVIEW_KIND_VISUAL: list(
            db.conn.execute(
                "SELECT * FROM visual_findings WHERE run_id = ?", (run_id,)
            )
        ),
    }
    fingerprints: dict[str, set[str]] = {
        REVIEW_KIND_PHASE3: set(),
        REVIEW_KIND_VISUAL: set(),
    }
    current_by_key: dict[tuple[str, str], sqlite3.Row] = {}
    for kind, rows in current_rows.items():
        column = "finding_fingerprint" if kind == REVIEW_KIND_PHASE3 else "fingerprint"
        for row in rows:
            fingerprint = _text(row[column])
            if not fingerprint:
                continue
            fingerprints[kind].add(fingerprint)
            current_by_key[(kind, fingerprint)] = row

    previous_rows: dict[tuple[str, str], dict[str, sqlite3.Row]] = {}
    previous_events: dict[str, dict[tuple[str, int], list[sqlite3.Row]]] = {}
    for depth, meta in chain:
        for kind in (REVIEW_KIND_PHASE3, REVIEW_KIND_VISUAL):
            if fingerprints[kind]:
                previous_rows[(meta.run_id, kind)] = _fetch_findings(
                    db, meta.run_id, kind, fingerprints[kind]
                )
        previous_events[meta.run_id] = _review_events(db, meta.run_id)

    # Current evidence/maps.
    current_phase3_pages = _phase3_evidence_pages(
        db,
        [int(row["finding_id"]) for row in current_rows[REVIEW_KIND_PHASE3]],
    )
    current_visual_pages = _visual_evidence_pages(
        db, current_rows[REVIEW_KIND_VISUAL]
    )
    current_comparison: dict[tuple[str, str], dict[str, Any]] = {}
    for kind, rows in current_rows.items():
        column = "finding_fingerprint" if kind == REVIEW_KIND_PHASE3 else "fingerprint"
        for row in rows:
            fingerprint = _text(row[column])
            if fingerprint:
                current_comparison[(kind, fingerprint)] = _load_json_mapping(
                    row["comparison_json"]
                )

    # Previous evidence/maps only for rows that match a current fingerprint.
    previous_phase3_pages: dict[str, dict[int, set[str]]] = {}
    previous_visual_pages: dict[str, dict[int, set[str]]] = {}
    previous_comparison: dict[
        tuple[str, str, str], dict[str, Any]
    ] = {}
    for depth, meta in chain:
        p3_rows = previous_rows.get((meta.run_id, REVIEW_KIND_PHASE3), {})
        if p3_rows:
            previous_phase3_pages[meta.run_id] = _phase3_evidence_pages(
                db, [int(row["finding_id"]) for row in p3_rows.values()]
            )
        visual_rows = previous_rows.get((meta.run_id, REVIEW_KIND_VISUAL), {})
        if visual_rows:
            previous_visual_pages[meta.run_id] = _visual_evidence_pages(
                db, visual_rows.values()
            )
        for kind, rows in (
            (REVIEW_KIND_PHASE3, p3_rows),
            (REVIEW_KIND_VISUAL, visual_rows),
        ):
            for fingerprint, row in rows.items():
                previous_comparison[(meta.run_id, kind, fingerprint)] = (
                    _load_json_mapping(row["comparison_json"])
                )

    # Authoritative current state from the contract projection when available.
    # The contract may have deduplicated a V2 provenance duplicate out of its
    # authoritative ``findings`` list; such a row is not a current finding and
    # must not inflate the aggregate carry counts.
    override: dict[tuple[str, str], Mapping[str, Any]] = {}
    allowed_keys: set[tuple[str, str]] | None = (
        set() if current_findings is not None else None
    )
    for finding in current_findings or ():
        if not isinstance(finding, Mapping):
            continue
        kind = _text(finding.get("kind"))
        fingerprint = _text(finding.get("fingerprint"))
        if kind and fingerprint:
            override[(kind, fingerprint)] = finding
            if allowed_keys is not None:
                allowed_keys.add((kind, fingerprint))

    current_detection = _latest_detection(db, run_id)
    latest_detection_id = (
        _text(current_detection["detection_id"])
        if current_detection is not None
        else None
    )
    visual_runs = _current_visual_runs(db, run_id)
    sources_current = sources_verified_current(source_freshness)

    decisions: dict[tuple[str, str], _Decision] = {}
    candidate_count = 0
    needs_confirmation_count = 0
    reason_counts: dict[str, int] = {}

    for kind in (REVIEW_KIND_PHASE3, REVIEW_KIND_VISUAL):
        column = "finding_fingerprint" if kind == REVIEW_KIND_PHASE3 else "fingerprint"
        id_column = "finding_id" if kind == REVIEW_KIND_PHASE3 else "visual_finding_id"
        for current_row in current_rows[kind]:
            fingerprint = _text(current_row[column])
            if not fingerprint:
                continue
            if allowed_keys is not None and (kind, fingerprint) not in allowed_keys:
                continue
            current_override = override.get((kind, fingerprint), {})
            current_status = _text(
                current_override.get("review_status", current_row["review_status"])
            )
            if "machine_stale" in current_override:
                current_stale = bool(current_override.get("machine_stale"))
            else:
                current_stale = _current_machine_stale(
                    db,
                    run_id,
                    current_row,
                    kind,
                    latest_detection_id,
                    visual_runs,
                )

            source: tuple[int, _RunMeta, sqlite3.Row, sqlite3.Row] | None = None
            matched_any = False
            gap_depth = 0
            for depth, meta in chain:
                row = previous_rows.get((meta.run_id, kind), {}).get(fingerprint)
                if row is None:
                    continue
                matched_any = True
                gap_depth = depth
                event = _human_decision(
                    previous_events[meta.run_id],
                    kind,
                    int(row[id_column]),
                    int(row["review_revision"] or 0),
                )
                if event is not None:
                    source = (depth, meta, row, event)
                    break

            if source is None:
                if matched_any and chain_link_error is not None:
                    decision = _Decision(
                        classification=CLASSIFICATION_NEEDS_CONFIRMATION,
                        reason=REASON_CHAIN_GAP,
                        payload={
                            "status": None,
                            "reviewed_by": None,
                            "reviewed_at": None,
                            "note": None,
                            "source_run_id": None,
                            "source_run_started_at": None,
                            "source_finding_id": None,
                            "source_kind": kind,
                            "chain_depth": gap_depth,
                            "classification": CLASSIFICATION_NEEDS_CONFIRMATION,
                            "reason": REASON_CHAIN_GAP,
                            "carry_policy_version": REVIEW_CARRY_VERSION,
                        },
                    )
                    decisions[(kind, fingerprint)] = decision
                    needs_confirmation_count += 1
                    reason_counts[REASON_CHAIN_GAP] = (
                        reason_counts.get(REASON_CHAIN_GAP, 0) + 1
                    )
                # No entry otherwise: no same finding or no human decision.
                continue

            depth, source_meta, previous_row, event = source
            previous_status = _text(event["new_status"])
            current_pages = (
                current_phase3_pages.get(int(current_row["finding_id"]), set())
                if kind == REVIEW_KIND_PHASE3
                else current_visual_pages.get(
                    int(current_row["visual_finding_id"]), set()
                )
            )
            previous_pages = (
                previous_phase3_pages.get(source_meta.run_id, {}).get(
                    int(previous_row["finding_id"]), set()
                )
                if kind == REVIEW_KIND_PHASE3
                else previous_visual_pages.get(source_meta.run_id, {}).get(
                    int(previous_row["visual_finding_id"]), set()
                )
            )
            current_context = current_comparison.get((kind, fingerprint), {})
            previous_context = previous_comparison.get(
                (source_meta.run_id, kind, fingerprint), {}
            )

            classification = CLASSIFICATION_CANDIDATE
            reason: str | None = None
            if current_status != REVIEW_UNREVIEWED:
                classification = CLASSIFICATION_NEEDS_CONFIRMATION
                reason = REASON_CURRENT_ALREADY_REVIEWED
            elif current_stale:
                classification = CLASSIFICATION_NEEDS_CONFIRMATION
                reason = REASON_CURRENT_STALE
            elif previous_status not in _ACCEPTED_PREVIOUS_STATUSES:
                classification = CLASSIFICATION_NEEDS_CONFIRMATION
                reason = REASON_REJECTED_OR_RESOLVED
            else:
                finding_version = _compare_version_maps(
                    _version_signature(kind, current_row, current_context),
                    _version_signature(kind, previous_row, previous_context),
                )
                run_version = _run_version_status(current_meta, source_meta)
                if "changed" in (finding_version, run_version):
                    classification = CLASSIFICATION_NEEDS_CONFIRMATION
                    reason = REASON_VERSION_CHANGED
                elif "unproven" in (finding_version, run_version):
                    classification = CLASSIFICATION_NEEDS_CONFIRMATION
                    reason = REASON_VERSION_UNPROVEN
                elif (
                    not current_pages
                    or not previous_pages
                    or current_pages != previous_pages
                ):
                    classification = CLASSIFICATION_NEEDS_CONFIRMATION
                    reason = REASON_EVIDENCE_CHANGED
                else:
                    context_status, context_reason = _context_status(
                        kind,
                        current_row,
                        previous_row,
                        current_context,
                        previous_context,
                    )
                    if context_status == "changed":
                        classification = CLASSIFICATION_NEEDS_CONFIRMATION
                        reason = REASON_CONTEXT_CHANGED
                    elif context_status == "unproven":
                        classification = CLASSIFICATION_NEEDS_CONFIRMATION
                        reason = REASON_CONTEXT_UNPROVEN
                    else:
                        classification = CLASSIFICATION_CANDIDATE
                        reason = None

            classification, reason = _gate_on_source_freshness(
                classification,
                reason,
                sources_current=sources_current,
                current_override=current_override,
            )

            payload = {
                "status": previous_status,
                "reviewed_by": _text(event["reviewed_by"]) or None,
                "reviewed_at": _text(event["reviewed_at"]) or None,
                "note": _truncate_note(
                    previous_row["review_note"]
                    if previous_row["review_note"] is not None
                    else event["note"]
                ),
                "source_run_id": source_meta.run_id,
                "source_run_started_at": source_meta.started_at,
                "source_finding_id": int(previous_row[id_column]),
                "source_kind": kind,
                "chain_depth": int(depth),
                "classification": classification,
                "reason": reason,
                "carry_policy_version": REVIEW_CARRY_VERSION,
            }
            decisions[(kind, fingerprint)] = _Decision(
                classification=classification,
                reason=reason,
                payload=payload,
            )
            if classification == CLASSIFICATION_CANDIDATE:
                candidate_count += 1
            else:
                needs_confirmation_count += 1
                if reason is not None:
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1

    return CarryPlan(
        available=True,
        reason=None,
        previous_run_id=previous_run_id,
        decisions={
            key: decision.payload for key, decision in decisions.items()
        },
        candidate_count=candidate_count,
        needs_confirmation_count=needs_confirmation_count,
        reason_counts=reason_counts,
    )


__all__ = [
    "CLASSIFICATION_CANDIDATE",
    "CLASSIFICATION_NEEDS_CONFIRMATION",
    "CONTEXT_CHECKERS",
    "CarryPlan",
    "NEEDS_CONFIRMATION_REASONS",
    "REVIEW_CARRY_VERSION",
    "plan_previous_decisions",
]
