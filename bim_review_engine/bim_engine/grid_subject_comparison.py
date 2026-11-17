"""Cross-page grid-axis-span subject correspondence (CONSTRUCTION REVIEW-1).

ADAPTIVE ENGINE-2A admitted page-scoped ``grid_axis_span`` measurement subjects
and deliberately withheld any cross-page identity or comparison authority. CORE-
Q12 later established a *read-only* cross-page grid-system correspondence from
independent evidence (shared printed axes, native grid lines, agreeing
scale-normalised spacings, native project/discipline/drawing identity and an
existing shared-section relationship).

This module is the smallest reusable bridge between those two existing layers.
It does not re-classify a page, does not re-implement the correspondence rule and
does not introduce a second compare/store pipeline:

1. it consumes :func:`bim_engine.grid_correspondence.build_grid_correspondence`;
2. it reads the already-persisted admitted ``grid_axis_span`` measurement
   subjects from ``dimension_annotations.evidence_json``;
3. for one *confirmed* grid-system correspondence it matches the same
   value-independent canonical axis pair (for example ``A10``-``A11``) on the two
   pages and projects the two printed readings as the existing
   ``DimensionObservation`` type;
4. the caller feeds those observations to the unchanged
   ``skill_dimension.compare_dimension_pairs`` and persists through the existing
   comparison/finding store.

Authority boundaries preserved
------------------------------
* A shared axis label, an equal printed value or a matching measurement is never
  correspondence. Only a CORE-Q12 *confirmed* system is consumed.
* The printed value is documentary: it is never used to select or rank an axis
  pair. Identity is the value-independent axis pair + orientation.
* The comparison is type-level. It is not a physical grid-line instance and it is
  not an engineering sign-off.
* A grid span that is not inside the confirmed shared-axis interval, a page that
  carries two different printed values for one axis pair, a non-millimetre unit
  and a missing scale relationship are explicit refusals, never guesses.
* No comparison or finding is written by this module. The caller owns persistence.

The representation is intentionally extensible: a later correspondence provider
(plan/section, printed view reference, ...) can reuse the same
``GridSubjectCorrespondence``/``GridSubjectResult`` shape and the same pass
contract.
"""

from __future__ import annotations

import sqlite3

import json
import math
from dataclasses import dataclass, field
from typing import Any, Mapping

from .constants import VALID_OK
from .correspondence_contract import (
    CORRESPONDENCE_CONTRACT_VERSION,
    contract_is_comparison_eligible,
)
from .dimension_subject_binding import PROPERTY_GRID_SPAN_LENGTH
from .index_store import stable_hash
from .measurement_subject import (
    MEASUREMENT_SUBJECT_AUTHORITY,
    SUBJECT_CLASS_GRID_AXIS_SPAN,
)
from .skill_dimension import DimensionObservation

#: Behavioural version of the correspondence-to-comparison adapter.
#:
#: 1.1.0 (CONSTRUCTION REVIEW-2) additionally consumes the value-independent
#: structural grid correspondence. The printed span values are not used to
#: establish the correspondence, so a genuinely corresponding pair with
#: different values reaches the unchanged comparator.
#: 1.2.0 (EV-15B-8J) reads the compared page's identifier through the identity
#: guard's effective view (a rejected sheet number reads as no number).
GRID_SUBJECT_COMPARISON_VERSION = "1.2.0"

#: The comparison basis recorded on every observation produced by this adapter.
DIM_BASIS_NATIVE_GRID_AXIS_SPAN = "native_grid_axis_span"

#: Comparison scope and correspondence basis.
GRID_SUBJECT_COMPARISON_SCOPE = "cross_page_grid_system"
GRID_SUBJECT_CORRESPONDENCE = (
    "confirmed_cross_page_grid_system+value_independent_axis_pair"
)
GRID_SUBJECT_COMPARISON_AUTHORITY = "advisory_type_level_grid_correspondence"

#: Pass statuses, aligned with the other bounded comparison passes.
GRID_SUBJECT_STATUS_COMPLETED = "completed"
GRID_SUBJECT_STATUS_NOT_APPLICABLE = "not_applicable"
GRID_SUBJECT_STATUS_NOT_EVALUATED = "not_evaluated"
GRID_SUBJECT_STATUS_FAILED = "failed"

_NEUTRAL_STATUSES = frozenset(
    {
        GRID_SUBJECT_STATUS_COMPLETED,
        GRID_SUBJECT_STATUS_NOT_APPLICABLE,
        GRID_SUBJECT_STATUS_NOT_EVALUATED,
    }
)

#: Refusal vocabulary. Every refusal is persisted/counted; none becomes a
#: finding and none is silently dropped.
REFUSAL_VALUE_CONFLICT = "grid_subject_value_conflict_on_one_page"
REFUSAL_UNIT = "grid_subject_unit_not_millimetres"
REFUSAL_NATIVE_VALUE = "grid_subject_value_not_native"
REFUSAL_SCALE = "grid_subject_scale_agreement_missing"
REFUSAL_NOT_SHARED = "grid_subject_not_in_confirmed_shared_interval"
REFUSAL_DUPLICATE_IDENTITY = "grid_subject_duplicate_axis_pair_identity"
REFUSAL_CONTRACT = "grid_subject_correspondence_contract_not_eligible"

_REASON_NOT_APPLICABLE = "no_confirmed_grid_system_correspondence"
_REASON_NO_SUBJECTS = "no_admitted_grid_axis_span_subjects"
_REASON_FAILED = "grid_correspondence_unavailable"


def _round(value: Any, digits: int = 4) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _direction_from_subject(subject: Mapping[str, Any]) -> str | None:
    orientation = str(subject.get("orientation") or "").strip().upper()
    if orientation in {"H", "V"}:
        return orientation
    direction = str(subject.get("direction") or "").strip().lower()
    if direction == "horizontal":
        return "H"
    if direction == "vertical":
        return "V"
    return None


def _evidence(subject: Mapping[str, Any]) -> Mapping[str, Any]:
    evidence = subject.get("evidence")
    return evidence if isinstance(evidence, Mapping) else {}


def _axis_pair(subject: Mapping[str, Any]) -> tuple[str, str] | None:
    pair = _evidence(subject).get("axis_pair")
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        return None
    left, right = str(pair[0] or "").strip(), str(pair[1] or "").strip()
    if not left or not right or left == right:
        return None
    return tuple(sorted((left, right)))


@dataclass(frozen=True)
class GridSubjectCorrespondence:
    """One admitted cross-page grid-axis-span correspondence."""

    pair: frozenset[str]
    identifier: str
    axis_pair: tuple[str, str]
    direction: str
    observations: tuple[DimensionObservation, ...]
    proof: Mapping[str, Any]

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "page_pair": sorted(self.pair),
            "identifier": self.identifier,
            "axis_pair": list(self.axis_pair),
            "direction": self.direction,
            "proof": dict(self.proof),
        }


@dataclass
class GridSubjectResult:
    status: str
    version: str = GRID_SUBJECT_COMPARISON_VERSION
    reason: str | None = None
    confirmations: tuple[GridSubjectCorrespondence, ...] = ()
    systems_confirmed: int = 0
    value_agreement_systems_confirmed: int = 0
    value_independent_systems_confirmed: int = 0
    page_pairs_confirmed: int = 0
    pairs_considered: int = 0
    pairs_admitted: int = 0
    value_independent_pairs_admitted: int = 0
    pairs_with_value_difference: int = 0
    pairs_refused: int = 0
    distinct_axis_pairs: int = 0
    correspondence_contract_version: str = CORRESPONDENCE_CONTRACT_VERSION
    refusal_counts: Mapping[str, int] = field(default_factory=dict)
    refusal_examples: tuple[dict[str, Any], ...] = ()
    limitations: tuple[str, ...] = ()

    def digest_inputs(self) -> tuple[Any, ...]:
        """Value-bearing but selection-independent input identity.

        The axis pair and the page pair select the claim; the printed values are
        part of the comparison identity (via the observations) but never of the
        subject identity. A changed correspondence or a changed admitted set
        must create a new comparison container.
        """

        return (
            GRID_SUBJECT_COMPARISON_VERSION,
            CORRESPONDENCE_CONTRACT_VERSION,
            self.status,
            tuple(
                sorted(
                    (
                        tuple(sorted(item.pair)),
                        item.identifier,
                        item.direction,
                        str(item.proof.get("correspondence_qualification") or ""),
                        str(
                            item.proof.get(
                                "value_independent_correspondence_version"
                            )
                            or ""
                        ),
                        str(item.proof.get("correspondence_contract_version") or ""),
                        bool(item.proof.get("q12_value_agreement_corroborated")),
                        tuple(
                            (
                                obs.page_uid,
                                round(float(obs.value), 3),
                                obs.unit,
                            )
                            for obs in item.observations
                        ),
                    )
                    for item in self.confirmations
                )
            ),
            tuple(sorted(self.refusal_counts.items())),
        )

    def to_report(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "version": self.version,
            "reason": self.reason,
            "systems_confirmed": int(self.systems_confirmed),
            "value_agreement_systems_confirmed": int(
                self.value_agreement_systems_confirmed
            ),
            "value_independent_systems_confirmed": int(
                self.value_independent_systems_confirmed
            ),
            "page_pairs_confirmed": int(self.page_pairs_confirmed),
            "pairs_considered": int(self.pairs_considered),
            "pairs_admitted": int(self.pairs_admitted),
            "value_independent_pairs_admitted": int(
                self.value_independent_pairs_admitted
            ),
            "pairs_with_value_difference": int(self.pairs_with_value_difference),
            "pairs_refused": int(self.pairs_refused),
            "distinct_axis_pairs": int(self.distinct_axis_pairs),
            "correspondence_contract_version": self.correspondence_contract_version,
            "refusal_counts": dict(self.refusal_counts),
            "refusal_examples": list(self.refusal_examples),
            "limitations": list(self.limitations),
        }


def _load_admitted_grid_subject_evidence(
    db: Any, run_id: str
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Read admitted grid-axis-span subjects, grouped by page then identifier.

    The evidence is read from the existing ``dimension_annotations.evidence_json``
    column; no table is added and no row is rewritten.
    """

    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    try:
        rows = db.conn.execute(
            "SELECT page_uid, evidence_json FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
        return grouped
    for row in rows:
        page_uid = str(row[0] or "")
        raw = row[1]
        if not page_uid or not raw:
            continue
        try:
            evidence = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(evidence, Mapping):
            continue
        geometric = evidence.get("geometric_subject")
        if not isinstance(geometric, Mapping):
            continue
        subject = geometric.get("measurement_subject")
        if not isinstance(subject, Mapping):
            continue
        if str(subject.get("admission") or "") != "admitted":
            continue
        if str(subject.get("subject_class") or "") != SUBJECT_CLASS_GRID_AXIS_SPAN:
            continue
        identifier = str(subject.get("identifier") or "").strip()
        if not identifier:
            continue
        grouped.setdefault(page_uid, {}).setdefault(identifier, []).append(
            dict(subject)
        )
    return grouped


def _single_subject(
    subjects: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, str | None]:
    """One admitted subject per (page, identifier), or an explicit refusal.

    Duplicate chain-level readings of one axis pair share the same identity and
    the same reading. Two *different* readings for one identity on one page are
    a genuine conflict and are refused; the adapter never picks one.
    """

    if not subjects:
        return None, None
    values: dict[float, dict[str, Any]] = {}
    for subject in subjects:
        evidence = _evidence(subject)
        value = _round(evidence.get("printed_value_documentary"), 6)
        if value is None:
            return None, REFUSAL_NATIVE_VALUE
        values.setdefault(value, subject)
    if len(values) == 1:
        return next(iter(values.values())), None
    if len(values) > 1:
        return None, REFUSAL_VALUE_CONFLICT
    return None, REFUSAL_DUPLICATE_IDENTITY


def _observation(
    *,
    page_uid: str,
    source_identifier: str | None,
    subject: Mapping[str, Any],
    direction: str,
) -> DimensionObservation | None:
    evidence = _evidence(subject)
    value = _round(evidence.get("printed_value_documentary"), 6)
    if value is None:
        return None
    bbox = evidence.get("text_bbox")
    pdf_x = pdf_y = 0.0
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        try:
            pdf_x = (float(bbox[0]) + float(bbox[2])) / 2.0
            pdf_y = (float(bbox[1]) + float(bbox[3])) / 2.0
        except (TypeError, ValueError):
            pdf_x = pdf_y = 0.0
    else:
        line = evidence.get("dimension_line")
        if isinstance(line, (int, float)):
            pdf_y = float(line)
    printed_text = str(evidence.get("printed_text_documentary") or "").strip()
    return DimensionObservation(
        page_uid=page_uid,
        source_identifier=source_identifier,
        raw_value=printed_text or f"{value:g} mm",
        value=float(value),
        unit="mm",
        family="length",
        direction=direction,
        element_identifier=str(subject.get("identifier") or ""),
        property_name=PROPERTY_GRID_SPAN_LENGTH,
        pdf_x=float(pdf_x),
        pdf_y=float(pdf_y),
        evidence_text=printed_text or str(subject.get("identifier") or ""),
        basis=DIM_BASIS_NATIVE_GRID_AXIS_SPAN,
        validation_status=VALID_OK,
        unit_basis="declared_scale",
        matching_basis="grid_axis_span_correspondence",
        view_key=(str(evidence.get("view_key")) if evidence.get("view_key") else None),
        evidence_geometry={
            "grid_system_id": subject.get("grid_system_id"),
            "axis_pair": list(_axis_pair(subject) or ()),
            "printed_value_documentary": value,
            "grid_line_span_mm": _round(evidence.get("grid_line_span_mm")),
            "scale_denominator": evidence.get("scale_denominator"),
            "page_uid": page_uid,
            "evidence_authority": MEASUREMENT_SUBJECT_AUTHORITY,
            "correspondence_version": GRID_SUBJECT_COMPARISON_VERSION,
        },
    )


def _source_identifier_for(db: Any, run_id: str, page_uid: str) -> str | None:
    from .identity_guard import effective_identity

    try:
        # A cursor-level row factory: this reader's connection need not return named rows.
        cursor = db.conn.cursor()
        cursor.row_factory = sqlite3.Row
        row = cursor.execute(
            "SELECT * FROM drawing_identities "
            "WHERE run_id = ? AND page_uid = ? ORDER BY identity_id LIMIT 1",
            (run_id, page_uid),
        ).fetchone()
    except Exception:
        return None
    if row is None:
        return None
    # EV-15B-8J: the guard's effective view; a rejected sheet number is shown
    # exactly like a page with no number.
    value = effective_identity(row)["full_identifier"]
    return str(value) if value else None


def _merge_independent_shared_section(
    relationships: dict[frozenset[str], dict[str, Any]],
    evidence: Mapping[frozenset[str], Mapping[str, Any]] | None,
) -> dict[frozenset[str], dict[str, Any]]:
    """Add graph-derived shared-section relationships to the persisted set.

    ``load_page_relationship_evidence`` historically obtained the confirming
    ``shared_section_reference_context`` basis from *persisted*
    ``visual_comparisons`` rows. On a first comparison pass those rows do not
    exist yet, so the grid pass silently depended on an earlier pass. The native
    comparison derives the same relationship independently from the reconciled
    drawing-reference graph; this helper merges that evidence without inventing
    any target, project or discipline value.
    """

    if not evidence:
        return relationships
    for pair, item in evidence.items():
        if not isinstance(item, Mapping):
            continue
        key = frozenset(str(part) for part in pair)
        if len(key) != 2:
            continue
        record = relationships.get(key)
        if record is None:
            record = {
                "bases": [],
                "shared_target_page_uids": [],
                "shared_target_identifiers": [],
                "project_values": [],
                "discipline_values": [],
                "comparison_count": 0,
                "details": [],
                "graph_error": None,
            }
            relationships[key] = record
        bases = set(record.get("bases") or ())
        bases.add("shared_section_reference_context")
        record["bases"] = sorted(bases)

        def _merge(field: str, values: Any) -> None:
            merged = set(record.get(field) or ())
            for value in values or ():
                text = str(value or "").strip()
                if text:
                    merged.add(text)
            record[field] = sorted(merged)

        _merge("shared_target_page_uids", item.get("shared_target_page_uids"))
        _merge(
            "shared_target_identifiers", item.get("shared_target_identifiers")
        )
        project = str(item.get("project") or "").strip()
        discipline = str(item.get("discipline") or "").strip()
        if project:
            _merge("project_values", (project,))
        if discipline:
            _merge("discipline_values", (discipline,))
        details = record.setdefault("details", [])
        details.append({"source": "derived_shared_section_context"})
    return relationships


def find_grid_subject_correspondences(
    db: Any,
    run_id: str,
    *,
    projection: Mapping[str, Any] | None = None,
    independent_shared_section: Mapping[
        frozenset[str], Mapping[str, Any]
    ] | None = None,
) -> GridSubjectResult:
    """Match admitted grid-axis spans inside confirmed grid correspondences.

    The function is read-only. It returns one correspondence per matched,
    value-independent axis pair inside a structurally qualified cross-page
    grid-system correspondence. Both the accepted CORE-Q12 value-agreement
    confirmation and the CONSTRUCTION REVIEW-2 value-independent structural
    confirmation are consumed. Any classification other than confirmed, or any
    missing independent evidence the correspondence rule requires, yields no
    correspondence.

    ``independent_shared_section`` carries a graph-derived
    ``shared_section_reference_context`` relationship computed by the current
    pass. It is merged with the persisted relationship evidence so the first
    full-review comparison pass does not depend on a previous pass having
    written comparison rows.
    """

    try:
        from .grid_correspondence import (
            CORRESPONDENCE_CONFIRMED,
            CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT,
            CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
            GRID_CORRESPONDENCE_VERSION,
            build_grid_correspondence,
            is_confirmed_classification,
            load_page_relationship_evidence,
        )
    except Exception as exc:  # pragma: no cover - import guard only
        return GridSubjectResult(
            status=GRID_SUBJECT_STATUS_FAILED,
            reason=f"{_REASON_FAILED}:{type(exc).__name__}",
        )

    # Read the already-persisted admitted subjects first. A set with no grid
    # subject has nothing this pass can admit, so it never pays the cost of the
    # cross-page grid classification.
    grouped = _load_admitted_grid_subject_evidence(db, run_id)
    if not grouped:
        return GridSubjectResult(
            status=GRID_SUBJECT_STATUS_NOT_APPLICABLE,
            reason=_REASON_NO_SUBJECTS,
        )

    if projection is None:
        try:
            # A confirmed correspondence requires an existing independent page
            # relationship. Restricting the candidate pairs to the reconciled
            # relationship graph keeps the pass bounded on large collections and
            # cannot exclude a pair the confirmation rule would accept.
            relationships = load_page_relationship_evidence(db, run_id)
            relationships = _merge_independent_shared_section(
                relationships, independent_shared_section
            )
            projection = build_grid_correspondence(
                db,
                run_id,
                page_pairs=(
                    [tuple(sorted(pair)) for pair in relationships.keys()]
                    if relationships
                    else []
                ),
                page_relationships=relationships,
                correspondence_mode=CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
            )
        except Exception as exc:  # fail closed; no subject correspondence
            return GridSubjectResult(
                status=GRID_SUBJECT_STATUS_FAILED,
                reason=f"{_REASON_FAILED}:{type(exc).__name__}",
            )

    summary = projection.get("summary") if isinstance(projection, Mapping) else None
    if not isinstance(summary, Mapping):
        summary = {}
    value_independent_version = (
        projection.get("value_independent_version")
        if isinstance(projection, Mapping)
        else None
    )
    value_agreement_systems = int(summary.get("confirmed_systems") or 0)
    value_independent_systems = int(
        summary.get("value_independent_confirmed_systems") or 0
    )
    systems_confirmed = value_agreement_systems + value_independent_systems
    page_pairs_confirmed = int(summary.get("confirmed_page_pairs") or 0) + int(
        summary.get("value_independent_confirmed_page_pairs") or 0
    )
    if systems_confirmed <= 0:
        return GridSubjectResult(
            status=GRID_SUBJECT_STATUS_NOT_APPLICABLE,
            reason=_REASON_NOT_APPLICABLE,
            systems_confirmed=0,
            page_pairs_confirmed=0,
        )

    systems = projection.get("systems")
    if not isinstance(systems, (list, tuple)):
        systems = []

    # Keep one record per independent system. A future projection may carry both
    # confirmation tiers for the same system; the value-independent record is the
    # stronger, value-blind qualification and is preferred. It also reports the
    # Q12 value-agreement corroboration explicitly.
    selected_systems: dict[tuple[Any, ...], Mapping[str, Any]] = {}
    for system in systems:
        if not isinstance(system, Mapping):
            continue
        classification = str(system.get("classification") or "")
        if not is_confirmed_classification(classification):
            continue
        raw_pair = system.get("page_pair")
        if not isinstance(raw_pair, (list, tuple)) or len(raw_pair) != 2:
            continue
        system_payload = system.get("system")
        system_payload = (
            system_payload if isinstance(system_payload, Mapping) else {}
        )
        shared = system.get("shared_axis_labels")
        shared_labels = (
            tuple(str(label) for label in shared)
            if isinstance(shared, (list, tuple))
            else ()
        )
        key = (
            tuple(sorted((str(raw_pair[0]), str(raw_pair[1])))),
            str(system_payload.get("orientation") or "").upper(),
            str(system_payload.get("edge") or ""),
            str(system_payload.get("family_key") or ""),
            shared_labels,
        )
        previous = selected_systems.get(key)
        if previous is None or (
            classification == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
            and str(previous.get("classification") or "")
            != CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
        ):
            selected_systems[key] = system
    systems = [selected_systems[key] for key in sorted(selected_systems)]
    # The tier counts are descriptive, not additive: a structurally confirmed
    # system may also be corroborated by the accepted Q12 value-agreement rule.
    # The distinct confirmed-system count is the number of selected records.
    systems_confirmed = len(systems)
    value_independent_systems = max(
        value_independent_systems,
        sum(
            1
            for system in systems
            if str(system.get("classification") or "")
            == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
        ),
    )
    if value_agreement_systems == 0:
        value_agreement_systems = sum(
            1
            for system in systems
            if bool(system.get("q12_value_agreement_corroborated"))
        )

    confirmations: list[GridSubjectCorrespondence] = []
    considered = admitted = refused = 0
    value_independent_admitted = 0
    pairs_with_value_difference = 0
    refusal_counts: dict[str, int] = {}
    refusal_examples: list[dict[str, Any]] = []
    distinct_pairs: set[tuple[str, str]] = set()
    source_identifier_cache: dict[str, str | None] = {}

    def refuse(reason: str, pair: frozenset[str], identifier: str) -> None:
        nonlocal refused
        refused += 1
        refusal_counts[reason] = refusal_counts.get(reason, 0) + 1
        if len(refusal_examples) < 20:
            refusal_examples.append(
                {
                    "reason": reason,
                    "page_pair": sorted(pair),
                    "identifier": identifier,
                }
            )

    for system in systems:
        if not isinstance(system, Mapping):
            continue
        classification = str(system.get("classification") or "")
        if not is_confirmed_classification(classification):
            continue
        raw_pair = system.get("page_pair")
        if not isinstance(raw_pair, (list, tuple)) or len(raw_pair) != 2:
            continue
        source_uid, target_uid = str(raw_pair[0]), str(raw_pair[1])
        if not source_uid or not target_uid or source_uid == target_uid:
            continue
        pair = frozenset((source_uid, target_uid))
        system_payload = system.get("system")
        system_payload = (
            system_payload if isinstance(system_payload, Mapping) else {}
        )
        orientation = str(system_payload.get("orientation") or "").upper()
        shared = system.get("shared_axis_labels")
        shared_labels = (
            {str(label).strip() for label in shared if str(label).strip()}
            if isinstance(shared, (list, tuple))
            else set()
        )
        if not shared_labels:
            continue
        system_id = str(system_payload.get("system_id") or system_payload.get("family_key") or "")

        def page_candidates(page_uid: str) -> dict[str, dict[str, Any]]:
            out: dict[str, dict[str, Any]] = {}
            for identifier, subjects in grouped.get(page_uid, {}).items():
                subject, refusal = _single_subject(subjects)
                if refusal is not None:
                    # The identifier is present but unusable on this page. It is
                    # only counted as a refusal when the other page also carries
                    # the same value-independent axis pair.
                    out[identifier] = {
                        "identifier": identifier,
                        "refusal": refusal,
                    }
                    continue
                if subject is None:
                    continue
                if _direction_from_subject(subject) != orientation:
                    continue
                axis = _axis_pair(subject)
                if axis is None or not set(axis) <= shared_labels:
                    continue
                evidence = _evidence(subject)
                if str(evidence.get("unit") or "") != "mm":
                    out[identifier] = {
                        "identifier": identifier,
                        "refusal": REFUSAL_UNIT,
                    }
                    continue
                if bool(evidence.get("native_value")) is not True:
                    out[identifier] = {
                        "identifier": identifier,
                        "refusal": REFUSAL_NATIVE_VALUE,
                    }
                    continue
                if (
                    evidence.get("scale_denominator") is None
                    or not bool(evidence.get("scale_agreement"))
                ):
                    out[identifier] = {
                        "identifier": identifier,
                        "refusal": REFUSAL_SCALE,
                    }
                    continue
                out[identifier] = {"identifier": identifier, "subject": subject}
            return out

        left = page_candidates(source_uid)
        right = page_candidates(target_uid)
        identifiers = set(left) & set(right)
        for identifier in sorted(identifiers):
            left_entry = left.get(identifier)
            right_entry = right.get(identifier)
            if left_entry is None or right_entry is None:
                # The axis pair is not admitted on both sides inside this
                # interval. Only count it when both sides actually carry the
                # identifier; otherwise it is simply outside the correspondence.
                continue
            considered += 1
            left_refusal = left_entry.get("refusal")
            right_refusal = right_entry.get("refusal")
            if left_refusal or right_refusal:
                refuse(left_refusal or right_refusal, pair, identifier)
                continue
            left_subject = left_entry.get("subject")
            right_subject = right_entry.get("subject")
            if not isinstance(left_subject, Mapping) or not isinstance(
                right_subject, Mapping
            ):
                refuse(REFUSAL_DUPLICATE_IDENTITY, pair, identifier)
                continue
            axis = _axis_pair(left_subject)
            if axis is None:
                refuse(REFUSAL_NOT_SHARED, pair, identifier)
                continue
            direction = _direction_from_subject(left_subject) or orientation
            if source_uid not in source_identifier_cache:
                source_identifier_cache[source_uid] = _source_identifier_for(
                    db, run_id, source_uid
                )
            if target_uid not in source_identifier_cache:
                source_identifier_cache[target_uid] = _source_identifier_for(
                    db, run_id, target_uid
                )
            source_obs = _observation(
                page_uid=source_uid,
                source_identifier=source_identifier_cache[source_uid],
                subject=left_subject,
                direction=direction,
            )
            target_obs = _observation(
                page_uid=target_uid,
                source_identifier=source_identifier_cache[target_uid],
                subject=right_subject,
                direction=direction,
            )
            if source_obs is None or target_obs is None:
                refuse(REFUSAL_NATIVE_VALUE, pair, identifier)
                continue
            # A newer provider carries the reusable correspondence contract. If
            # it is present it must explicitly be comparison-eligible; a legacy
            # projection without the contract keeps the accepted CR1 behaviour.
            contract = system.get("correspondence_contract")
            if contract is not None and not contract_is_comparison_eligible(contract):
                refuse(REFUSAL_CONTRACT, pair, identifier)
                continue
            axis_identity = frozenset(axis)
            axis_value_differences = [
                item
                for item in (system.get("value_differences") or ())
                if isinstance(item, Mapping)
                and frozenset(item.get("axis_pair") or ()) == axis_identity
            ]
            proof = {
                "version": GRID_SUBJECT_COMPARISON_VERSION,
                "correspondence_version": GRID_CORRESPONDENCE_VERSION,
                "value_independent_correspondence_version": (
                    value_independent_version
                ),
                "correspondence_basis": GRID_SUBJECT_CORRESPONDENCE,
                "correspondence_contract_version": CORRESPONDENCE_CONTRACT_VERSION,
                "correspondence_qualification": (
                    system.get("correspondence_qualification")
                    or (
                        "value_independent_structural"
                        if classification
                        == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
                        else "value_agreement"
                    )
                ),
                "correspondence_contract": system.get("correspondence_contract"),
                "comparison_eligible": True,
                "scope": GRID_SUBJECT_COMPARISON_SCOPE,
                "authority": GRID_SUBJECT_COMPARISON_AUTHORITY,
                "system_id": system_id,
                "orientation": orientation,
                "axis_pair": list(axis),
                "shared_axis_labels": sorted(shared_labels),
                "value_independent_identity": True,
                "value_agreement_observed": not axis_value_differences,
                "q12_value_agreement_corroborated": system.get(
                    "q12_value_agreement_corroborated"
                ),
                "value_differences": axis_value_differences,
                "printed_value_used_for_identity": False,
                "printed_value_used_for_correspondence": bool(
                    system.get("printed_value_used_for_correspondence")
                ),
                "same_physical_grid_line_claimed": False,
                "physical_instance_identity": False,
                "source": {
                    "page_uid": source_uid,
                    "printed_value_mm": _round(
                        _evidence(left_subject).get("printed_value_documentary")
                    ),
                    "grid_line_span_mm": _round(
                        _evidence(left_subject).get("grid_line_span_mm")
                    ),
                    "scale_denominator": _evidence(left_subject).get(
                        "scale_denominator"
                    ),
                    "grid_system_id": left_subject.get("grid_system_id"),
                },
                "target": {
                    "page_uid": target_uid,
                    "printed_value_mm": _round(
                        _evidence(right_subject).get("printed_value_documentary")
                    ),
                    "grid_line_span_mm": _round(
                        _evidence(right_subject).get("grid_line_span_mm")
                    ),
                    "scale_denominator": _evidence(right_subject).get(
                        "scale_denominator"
                    ),
                    "grid_system_id": right_subject.get("grid_system_id"),
                },
            }
            confirmations.append(
                GridSubjectCorrespondence(
                    pair=pair,
                    identifier=identifier,
                    axis_pair=axis,
                    direction=direction,
                    observations=(source_obs, target_obs),
                    proof=proof,
                )
            )
            admitted += 1
            if classification == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT:
                value_independent_admitted += 1
            if proof.get("value_differences"):
                pairs_with_value_difference += 1
            distinct_pairs.add(axis)

    if not confirmations and not refused:
        return GridSubjectResult(
            status=GRID_SUBJECT_STATUS_NOT_APPLICABLE,
            reason="confirmed_grid_system_without_matched_axis_pair_subjects",
            systems_confirmed=systems_confirmed,
            value_agreement_systems_confirmed=value_agreement_systems,
            value_independent_systems_confirmed=value_independent_systems,
            page_pairs_confirmed=page_pairs_confirmed,
        )

    return GridSubjectResult(
        status=GRID_SUBJECT_STATUS_COMPLETED,
        confirmations=tuple(confirmations),
        systems_confirmed=systems_confirmed,
        value_agreement_systems_confirmed=value_agreement_systems,
        value_independent_systems_confirmed=value_independent_systems,
        page_pairs_confirmed=page_pairs_confirmed,
        pairs_considered=considered,
        pairs_admitted=admitted,
        value_independent_pairs_admitted=value_independent_admitted,
        pairs_with_value_difference=pairs_with_value_difference,
        pairs_refused=refused,
        distinct_axis_pairs=len(distinct_pairs),
        refusal_counts=dict(sorted(refusal_counts.items())),
        refusal_examples=tuple(refusal_examples),
    )


def grid_subject_engineering_gap(report: Mapping[str, Any] | None) -> str | None:
    """Return a truthful coverage gap for a grid-subject pass, if any.

    ``not_applicable`` and ``not_evaluated`` are neutral: a set with no confirmed
    grid correspondence has nothing this pass can admit. A failed pass or a
    refused candidate is an explicit gap and must keep engineering coverage
    partial.
    """

    if not isinstance(report, Mapping):
        return None
    status = str(
        report.get("grid_correspondence_status") or report.get("status") or ""
    ).strip()
    raw_refused = report.get("grid_correspondence_pairs_refused")
    if raw_refused is None:
        raw_refused = report.get("pairs_refused")
    refused = int(raw_refused or 0)
    if status == GRID_SUBJECT_STATUS_FAILED:
        return "grid_correspondence_failed"
    if status not in _NEUTRAL_STATUSES and status:
        return f"grid_correspondence_{status}"
    if refused > 0:
        return "grid_correspondence_candidate_refused"
    return None


__all__ = [
    "GRID_SUBJECT_COMPARISON_VERSION",
    "GRID_SUBJECT_COMPARISON_SCOPE",
    "GRID_SUBJECT_CORRESPONDENCE",
    "GRID_SUBJECT_COMPARISON_AUTHORITY",
    "DIM_BASIS_NATIVE_GRID_AXIS_SPAN",
    "GRID_SUBJECT_STATUS_COMPLETED",
    "GRID_SUBJECT_STATUS_NOT_APPLICABLE",
    "GRID_SUBJECT_STATUS_NOT_EVALUATED",
    "GRID_SUBJECT_STATUS_FAILED",
    "REFUSAL_VALUE_CONFLICT",
    "REFUSAL_UNIT",
    "REFUSAL_NATIVE_VALUE",
    "REFUSAL_SCALE",
    "REFUSAL_NOT_SHARED",
    "REFUSAL_DUPLICATE_IDENTITY",
    "REFUSAL_CONTRACT",
    "GridSubjectCorrespondence",
    "GridSubjectResult",
    "find_grid_subject_correspondences",
    "grid_subject_engineering_gap",
]
