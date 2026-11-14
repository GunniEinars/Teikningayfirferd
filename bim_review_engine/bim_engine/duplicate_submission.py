"""Duplicate-submission layout correspondence for the V1 dimension comparator.

This module is a **correspondence adapter**, not a second comparison engine. It
reads persisted native evidence for one indexed run, establishes that two
*different source documents* are duplicate submissions of the same drawing sheet,
and projects the exactly matching native dimension geometry into the existing
:class:`bim_engine.skill_dimension.DimensionObservation` contract. The actual
numeric outcome is decided by the unchanged
:func:`bim_engine.skill_dimension.compare_dimension_pairs`.

Why this exists
---------------

The GENERALIZATION-4 audit proved one real equal comparison between two archive
submissions of the same drawing (``case-USK23070155``). The production identity
layer stores both pages as ``identity_source=none`` because the sheets carry no
authoritative printed sheet number. The proven correspondence therefore needs a
narrow, explicitly typed representation that is **not** a printed drawing
identity:

* the two pages must agree on native printed project number, drawing title and
  declared scale;
* they must be different physical source documents (different PDF SHA-256) with
  distinct, parseable printed submission dates;
* at least one supported native dimension must occupy the same dimension-line and
  boundary coordinates on both pages;
* the page structure must meet a conservative similarity floor that is recorded
  as a *calibrated, provisional* threshold, never as universal proof; and
* at least one unique geometry match must remain after competing matches are
  excluded.

The printed dimension **value is never an input to correspondence selection**.
Only geometry, native title-block fields and source/submission identity are.
The comparator sees the values afterwards.

Safety boundaries
-----------------

* A page with a usable authoritative printed title-block identifier is not owned
  by this adapter: the existing same-sheet or cross-revision paths keep it.
* OCR-only title-block fields, ambiguous fields, placeholders and unverified
  field origins fail closed.
* A pair with competing candidate sheets, ambiguous dimension geometry or
  conflicting scales is refused. It is never resolved by nearest-wins.
* This module writes no comparison and no finding. The integration pass in
  :mod:`bim_engine.native_dimension_comparison` persists through the existing
  durable comparison/finding path.
"""

from __future__ import annotations

import json
import re
import zlib
from dataclasses import dataclass, replace
from typing import Any, Mapping, Sequence

from .constants import DIM_DIRECTION_HORIZONTAL, DIM_DIRECTION_VERTICAL
from .index_store import stable_hash
from .profiles import norm_identifier
from .scale_convention import scale_denominator_in_text
from .skill_dimension import DimensionObservation, VALID_OK
from .storage import Database

#: Behavioural version of the correspondence rule and the observation projection.
#: A change to any admission condition or to the persisted correspondence payload
#: requires a new version.
DUPLICATE_SUBMISSION_VERSION = "1.0.0"

DUPLICATE_SUBMISSION_SCOPE = "duplicate_submission_type_level"
DUPLICATE_SUBMISSION_CORRESPONDENCE = (
    "native_project_title_scale+distinct_submission+page_structure+"
    "exact_native_dimension_geometry"
)
DUPLICATE_SUBMISSION_PROPERTY = "layout_corresponding_extent"
DUPLICATE_SUBMISSION_BASIS = "native_duplicate_submission_layout"
DUPLICATE_SUBMISSION_MATCHING_BASIS = (
    "duplicate_submission_native_dimension_geometry"
)
DUPLICATE_SUBMISSION_ADMISSION_REASON = (
    "same_native_project_title_scale+distinct_submission_dates_and_sources+"
    "page_structure_floor+unique_exact_native_dimension_geometry"
)

#: Status vocabulary for the bounded pass.
DUPLICATE_SUBMISSION_STATUS_COMPLETED = "completed"
DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE = "not_applicable"
DUPLICATE_SUBMISSION_STATUS_FAILED = "failed"

_NEUTRAL_STATUSES = frozenset(
    {DUPLICATE_SUBMISSION_STATUS_COMPLETED, DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE}
)

#: Exact geometry tolerance for one matched dimension. The dimension line and
#: both structural boundaries must agree to this many PDF points. It is a
#: *coordinate* tolerance, never a value tolerance.
DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT = 0.5

#: Calibrated page-structure similarity floor. The GENERALIZATION-4 labelled
#: sample contains one positive duplicate submission at Jaccard 0.9563 and a
#: strongest same-project negative at 0.8712. The floor is deliberately below the
#: positive and above the strongest negative, but it is **not** sufficient
#: evidence on its own: an admission also requires native identity, distinct
#: submissions and at least one unique exact dimension-geometry match. A future
#: independently labelled sample must re-calibrate it; it is not universal.
DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD = 0.90
DUPLICATE_SUBMISSION_CALIBRATION = {
    "version": "1.0.0",
    "source": "GENERALIZATION-4 labelled sample (2026-11-06)",
    "positive_example_jaccard": 0.9563,
    "strongest_labelled_negative_jaccard": 0.8712,
    "floor": DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD,
    "sufficient_alone": False,
    "universal_threshold": False,
    "note": (
        "Provisional floor for the supplied labelled sample. Admission also "
        "requires native title-block authority, distinct submissions and one "
        "unique exact native dimension-geometry match. A different producer "
        "must be independently labelled before this value is reused."
    ),
}

# Refusal/screening vocabulary. ``screened`` means the pair did not meet the
# candidate definition (for example, the same physical source imported twice);
# ``refused`` means it met the identity/similarity candidate definition but an
# admission condition could not be proven. Both are reported; only a refusal is
# an engineering-coverage gap.
DUP_PAIR_PROJECT_MISSING = "duplicate_submission_project_missing"
DUP_PAIR_PROJECT_AMBIGUOUS = "duplicate_submission_project_ambiguous"
DUP_PAIR_PROJECT_AUTHORITY_UNPROVEN = "duplicate_submission_project_authority_unproven"
DUP_PAIR_TITLE_MISSING = "duplicate_submission_title_missing"
DUP_PAIR_TITLE_AMBIGUOUS = "duplicate_submission_title_ambiguous"
DUP_PAIR_TITLE_AUTHORITY_UNPROVEN = "duplicate_submission_title_authority_unproven"
DUP_PAIR_SCALE_MISSING = "duplicate_submission_scale_missing"
DUP_PAIR_SCALE_AMBIGUOUS = "duplicate_submission_scale_ambiguous"
DUP_PAIR_SCALE_AUTHORITY_UNPROVEN = "duplicate_submission_scale_authority_unproven"
DUP_PAIR_SCALE_MISMATCH = "duplicate_submission_scale_mismatch"
DUP_PAIR_DATE_MISSING = "duplicate_submission_date_missing"
DUP_PAIR_DATE_AMBIGUOUS = "duplicate_submission_date_ambiguous"
DUP_PAIR_DATE_AUTHORITY_UNPROVEN = "duplicate_submission_date_authority_unproven"
DUP_PAIR_DATE_NOT_DISTINCT = "duplicate_submission_date_not_distinct"
DUP_PAIR_SAME_SOURCE = "duplicate_submission_same_source"
DUP_PAIR_SAME_PHYSICAL_SOURCE = "duplicate_submission_same_physical_source"
DUP_PAIR_PRINTED_IDENTITY_PRESENT = "duplicate_submission_printed_identity_present"
DUP_PAIR_PRINTED_IDENTITY_CONFLICT = "duplicate_submission_printed_identity_conflict"
DUP_PAIR_STRUCTURAL_GEOMETRY_MISSING = "duplicate_submission_structural_geometry_missing"
DUP_PAIR_STRUCTURAL_BELOW_FLOOR = "duplicate_submission_structural_similarity_below_floor"
DUP_PAIR_NO_MATCHING_GEOMETRY = "duplicate_submission_no_matching_dimension_geometry"
DUP_PAIR_AMBIGUOUS_GEOMETRY = "duplicate_submission_ambiguous_dimension_geometry"
DUP_PAIR_COMPETING_CANDIDATE = "duplicate_submission_competing_candidate"
DUP_PAIR_ANNOTATION_SCALE_CONFLICT = "duplicate_submission_annotation_scale_conflict"
DUP_PAIR_ANNOTATION_UNIT_MISSING = "duplicate_submission_annotation_unit_missing"
DUP_PAIR_ANNOTATION_AMBIGUOUS = "duplicate_submission_annotation_ambiguous"
DUP_PAIR_ANNOTATION_LOCATION_MISSING = "duplicate_submission_annotation_location_missing"
DUP_PAIR_ANNOTATION_VERSION_UNSUPPORTED = (
    "duplicate_submission_annotation_version_unsupported"
)
DUP_PAIR_ANNOTATION_OCR_ONLY = "duplicate_submission_annotation_ocr_only"
DUP_PAIR_EVIDENCE_UNREADABLE = "duplicate_submission_evidence_unreadable"

# Date token extraction intentionally accepts only an explicit printed date. It
# never infers chronology and never treats a missing date as a distinct
# submission.
_DATE_TOKEN_RE = re.compile(r"\b\d{1,4}[./-]\d{1,2}[./-]\d{2,4}\b")

_TITLEBLOCK_FIELD_KEYS = ("project_number", "drawing_title", "scale", "date")
_PROJECT_PLACEHOLDERS = frozenset(
    {"NA", "N/A", "N.A.", "NIL", "NULL", "NONE", "NOTAPPLICABLE", "TBD", "TBC",
     "TBA", "UNKNOWN", "EKKI", "EKKITIL", "?", "??", "???"}
)
_PROJECT_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/\-]{0,63}$")


@dataclass(frozen=True)
class DuplicateSubmissionPage:
    """The value-blind identity facts of one page for this adapter."""

    page_uid: str
    page_index: int
    rel_path: str
    source_sha256: str
    project_number: str | None
    drawing_title: str | None
    scale: str | None
    submission_date: str | None
    project_origin: str
    title_origin: str
    scale_origin: str
    date_origin: str
    project_problem: str | None
    title_problem: str | None
    scale_problem: str | None
    date_problem: str | None
    titleblock_identifier: str | None
    titleblock_evidence_origin: str | None
    ocr_only_titleblock_identity: bool
    structural_signature: Mapping[tuple, int] | None


@dataclass(frozen=True)
class DuplicateSubmissionDimension:
    """One supported native dimension selected for geometry-only correspondence."""

    page_uid: str
    annotation_key: str
    orientation: str
    dimension_line: float
    boundary0: float
    boundary1: float
    span_pt: float | None
    printed_value: float
    printed_text: str
    declared_scale_denominator: int
    scale_error: float | None
    text_bbox: tuple[float, float, float, float]
    evidence_bbox: tuple[float, float, float, float]
    view_key: str | None
    annotation_extractor_version: str
    unit: str
    unit_status: str
    evidence_geometry: Mapping[str, Any]


@dataclass(frozen=True)
class DuplicateSubmissionCorrespondence:
    """A proven duplicate-submission pair and its value-blind observations."""

    source_page_uid: str
    target_page_uid: str
    correspondence_key: str
    proof: Mapping[str, Any]
    observations: tuple[DimensionObservation, ...]
    matched_geometry_count: int
    source_supported_count: int
    target_supported_count: int
    source_unmatched_count: int
    target_unmatched_count: int

    @property
    def pair(self) -> frozenset[str]:
        return frozenset((self.source_page_uid, self.target_page_uid))


@dataclass(frozen=True)
class DuplicateSubmissionResult:
    """Outcome of one deterministic duplicate-submission correspondence pass."""

    status: str
    pairs_considered: int = 0
    correspondences: tuple[DuplicateSubmissionCorrespondence, ...] = ()
    screened_counts: Mapping[str, int] | None = None
    refusal_counts: Mapping[str, int] | None = None
    refusal_examples: tuple[dict[str, Any], ...] = ()
    screened_examples: tuple[dict[str, Any], ...] = ()
    annotation_refusal_counts: Mapping[str, int] | None = None
    dimension_matches_considered: int = 0
    dimension_matches_admitted: int = 0
    dimension_matches_ambiguous: int = 0
    unmatched_dimensions: int = 0
    calibration: Mapping[str, Any] | None = None
    reason: str | None = None

    @property
    def admitted_pairs(self) -> int:
        return len(self.correspondences)

    @property
    def refused_pairs(self) -> int:
        return sum((self.refusal_counts or {}).values())

    @property
    def screened_pairs(self) -> int:
        return sum((self.screened_counts or {}).values())

    def digest_inputs(self) -> tuple:
        """A deterministic input identity for the comparison container."""

        return (
            DUPLICATE_SUBMISSION_VERSION,
            self.status,
            tuple(
                sorted(
                    (
                        item.source_page_uid,
                        item.target_page_uid,
                        item.correspondence_key,
                        tuple(
                            sorted(
                                (
                                    obs.page_uid,
                                    obs.element_identifier or "",
                                    obs.property_name,
                                    obs.direction,
                                    round(float(obs.value), 6),
                                    obs.unit,
                                )
                                for obs in item.observations
                            )
                        ),
                    )
                    for item in self.correspondences
                )
            ),
        )

    def to_report(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "version": DUPLICATE_SUBMISSION_VERSION,
            "pairs_considered": int(self.pairs_considered),
            "pairs_admitted": int(self.admitted_pairs),
            "pairs_refused": int(self.refused_pairs),
            "pairs_screened": int(self.screened_pairs),
            "dimension_matches_considered": int(self.dimension_matches_considered),
            "dimension_matches_admitted": int(self.dimension_matches_admitted),
            "dimension_matches_ambiguous": int(self.dimension_matches_ambiguous),
            "unmatched_dimensions": int(self.unmatched_dimensions),
            "refusal_counts": dict(self.refusal_counts or {}),
            "refusal_examples": list(self.refusal_examples),
            "screened_counts": dict(self.screened_counts or {}),
            "screened_examples": list(self.screened_examples),
            "annotation_refusal_counts": dict(self.annotation_refusal_counts or {}),
            "correspondence_examples": [
                _sanitized_correspondence_example(item)
                for item in self.correspondences[:10]
            ],
            "calibration": dict(self.calibration or {}),
            "reason": self.reason,
        }


def duplicate_submission_engineering_gap(record: Any) -> str | None:
    """Return the non-neutral pass status, or ``None``.

    ``completed`` and ``not_applicable`` are neutral; an explicit failure is an
    engineering-coverage gap. A missing key on a legacy report is neutral.
    """

    if record is None:
        return None
    if isinstance(record, Mapping):
        raw = record.get("duplicate_submission_status")
    else:
        raw = getattr(record, "duplicate_submission_status", None)
    status = str(raw or "").strip().lower()
    if not status or status in _NEUTRAL_STATUSES:
        return None
    return status


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _collapse_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _unique_field_values(
    fields: Mapping[str, Sequence[Mapping[str, Any]]],
    key: str,
    *,
    normalizer,
) -> tuple[str | None, list[str], str | None]:
    """Return one unambiguous normalized value plus explicit problem codes.

    The returned problem is one of ``missing``, ``ambiguous`` or ``placeholder``.
    Field origin authority is checked separately because it is a property of the
    persisted evidence row, not of the printed value.
    """

    values: list[str] = []
    raw_values: list[str] = []
    for item in fields.get(key, ()) or ():
        raw = _text(item.get("value")).strip()
        if not raw:
            continue
        normalized = normalizer(raw)
        if not normalized:
            continue
        if normalized in _PROJECT_PLACEHOLDERS:
            continue
        if normalized not in values:
            values.append(normalized)
            raw_values.append(raw)
    if not values:
        return None, raw_values, "missing"
    if len(values) > 1:
        return None, raw_values, "ambiguous"
    return values[0], raw_values, None


def _project_normalizer(value: str) -> str:
    normalized = norm_identifier(value)
    if not normalized or normalized in _PROJECT_PLACEHOLDERS:
        return ""
    if not re.search(r"[A-Z0-9]", normalized):
        return ""
    if re.fullmatch(r"0+", normalized):
        return ""
    if not _PROJECT_TOKEN_RE.fullmatch(normalized):
        return ""
    return normalized


def _title_normalizer(value: str) -> str:
    normalized = norm_identifier(value)
    return "" if normalized in _PROJECT_PLACEHOLDERS else normalized


def _scale_normalizer(value: str) -> str:
    normalized = norm_identifier(value)
    return "" if normalized in _PROJECT_PLACEHOLDERS else normalized


def _scale_denominator(value: str | None) -> int | None:
    text = _text(value).strip()
    denominator = scale_denominator_in_text(text)
    return denominator if denominator and denominator > 0 else None


def _date_tokens(value: str | None) -> list[str]:
    return [token for token in _DATE_TOKEN_RE.findall(_text(value))]


def _field_origins(identity: Mapping[str, Any] | None) -> dict[str, str]:
    if not identity:
        return {}
    try:
        evidence = json.loads(identity.get("evidence_json") or "{}")
    except (TypeError, ValueError):
        return {}
    if not isinstance(evidence, Mapping):
        return {}
    raw = evidence.get("titleblock_field_origins")
    if not isinstance(raw, Mapping):
        return {}
    out: dict[str, str] = {}
    for key, value in raw.items():
        key_text = _text(key).strip()
        origin = _text(value).strip().lower()
        if key_text and origin:
            out[key_text] = origin
    return out


def _structural_signature(db: Database, page_uid: str) -> Mapping[tuple, int] | None:
    """A translation-invariant? No: an absolute-frame stroke multiset.

    The signature is the exact stored-frame stroke geometry the page already
    persisted. It is deliberately *absolute* because duplicate submissions of the
    same drawing share the same page frame. A translated view would not match and
    would be refused, not fuzzily accepted.
    """

    try:
        row = db.conn.execute(
            "SELECT geometry_blob FROM page_geometry WHERE page_uid = ?",
            (page_uid,),
        ).fetchone()
    except Exception:
        return None
    if row is None or not row["geometry_blob"]:
        return None
    try:
        primitives = json.loads(zlib.decompress(row["geometry_blob"]).decode("utf-8"))
    except (TypeError, ValueError, zlib.error):
        return None
    counter: dict[tuple, int] = {}
    for primitive in primitives or ():
        if not isinstance(primitive, Mapping) or primitive.get("k") != "s":
            continue
        try:
            key = (
                round(float(primitive["x0"]), 1),
                round(float(primitive["y0"]), 1),
                round(float(primitive["x1"]), 1),
                round(float(primitive["y1"]), 1),
                round(float(primitive.get("w") or 0.0), 2),
            )
        except (KeyError, TypeError, ValueError):
            continue
        counter[key] = counter.get(key, 0) + 1
    return counter


def _jaccard(left: Mapping[tuple, int] | None, right: Mapping[tuple, int] | None) -> float | None:
    if not left or not right:
        return None
    intersection = sum(min(count, right.get(key, 0)) for key, count in left.items())
    union = sum(max(count, right.get(key, 0)) for key, count in left.items())
    return (intersection / union) if union else None


def _load_pages(db: Database, run_id: str) -> dict[str, DuplicateSubmissionPage]:
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.rel_path, rf.sha256 AS source_sha256,
               p.sha256 AS page_sha256
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        ORDER BY rp.page_uid
        """,
        (run_id,),
    ).fetchall()
    fields_by_page: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, field_key, field_value, method, label_text "
        "FROM titleblock_fields WHERE run_id = ? ORDER BY page_uid, field_key, rowid",
        (run_id,),
    ):
        key = _text(row["field_key"]).strip()
        value = _text(row["field_value"]).strip()
        if not value:
            continue
        fields_by_page.setdefault(_text(row["page_uid"]), {}).setdefault(key, []).append(
            {
                "value": value,
                "method": _text(row["method"]),
                "label_text": _text(row["label_text"]),
            }
        )
    identities: dict[str, Mapping[str, Any]] = {}
    try:
        for row in db.conn.execute(
            "SELECT page_uid, titleblock_identifier, evidence_json "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ):
            # EV-9F: a guard-rejected number is not a printed sheet identity.
            from .identity_guard import guard_reason

            identities[_text(row["page_uid"])] = {
                "titleblock_identifier": (
                    None
                    if guard_reason(row) is not None
                    else _text(row["titleblock_identifier"]).strip() or None
                ),
                "evidence_json": row["evidence_json"],
            }
    except Exception:
        identities = {}
    out: dict[str, DuplicateSubmissionPage] = {}
    for row in rows:
        page_uid = _text(row["page_uid"])
        fields = fields_by_page.get(page_uid, {})
        identity = identities.get(page_uid, {})
        origins = _field_origins(identity)
        project, _project_raw, project_problem = _unique_field_values(
            fields, "project_number", normalizer=_project_normalizer
        )
        title, _title_raw, title_problem = _unique_field_values(
            fields, "drawing_title", normalizer=_title_normalizer
        )
        scale, _scale_raw, scale_problem = _unique_field_values(
            fields, "scale", normalizer=_scale_normalizer
        )
        date_values: list[str] = []
        date_problem: str | None = None
        saw_multiple_date_tokens = False
        for item in fields.get("date", ()) or ():
            raw = _text(item.get("value")).strip()
            if not raw:
                continue
            tokens = _date_tokens(raw)
            if len(set(tokens)) > 1:
                saw_multiple_date_tokens = True
                continue
            if not tokens:
                continue
            token = tokens[0]
            if token not in date_values:
                date_values.append(token)
        if len(date_values) > 1 or saw_multiple_date_tokens:
            date_token = None
            date_problem = "ambiguous"
        elif date_values:
            date_token = date_values[0]
            date_problem = None
        else:
            date_token = None
            date_problem = "missing"
        evidence_origin = "unknown"
        ocr_only = False
        if identity:
            try:
                evidence = json.loads(identity.get("evidence_json") or "{}")
            except (TypeError, ValueError):
                evidence = {}
            if isinstance(evidence, Mapping):
                evidence_origin = (
                    _text(evidence.get("titleblock_evidence_origin")).strip().lower()
                    or "unknown"
                )
                ocr_only = bool(evidence.get("ocr_only_titleblock_identity"))
        out[page_uid] = DuplicateSubmissionPage(
            page_uid=page_uid,
            page_index=int(row["page_index"] or 0),
            rel_path=_text(row["rel_path"]),
            source_sha256=_text(row["source_sha256"] or row["page_sha256"]),
            project_number=project,
            drawing_title=title,
            scale=scale,
            submission_date=date_token,
            project_origin=origins.get("project_number", "unknown"),
            title_origin=origins.get("drawing_title", "unknown"),
            scale_origin=origins.get("scale", "unknown"),
            date_origin=origins.get("date", "unknown"),
            project_problem=project_problem,
            title_problem=title_problem,
            scale_problem=scale_problem,
            date_problem=date_problem,
            titleblock_identifier=identity.get("titleblock_identifier"),
            titleblock_evidence_origin=evidence_origin,
            ocr_only_titleblock_identity=ocr_only,
            structural_signature=None,
        )
    return out


def _annotation_unit(
    evidence: Mapping[str, Any], row: Mapping[str, Any]
) -> tuple[str, str]:
    unit = _text(evidence.get("unit") or row.get("printed_unit")).strip().lower()
    unit_status = _text(
        evidence.get("unit_status") or row.get("unit_status")
    ).strip()
    if unit in ("mm", "millimetre", "millimeter"):
        return "mm", unit_status or "printed_mm"
    if not unit and unit_status == "inferred_construction_mm_convention":
        return "mm", unit_status
    return unit, unit_status


def _supported_dimensions(
    db: Database,
    run_id: str,
    page: DuplicateSubmissionPage,
    page_scale_denominator: int | None,
    *,
    annotation_refusals: dict[str, int],
) -> list[DuplicateSubmissionDimension]:
    try:
        rows = db.conn.execute(
            "SELECT * FROM dimension_annotations "
            "WHERE run_id = ? AND page_uid = ? AND status = 'supported' "
            "ORDER BY orientation, dimension_line, boundary0, boundary1",
            (run_id, page.page_uid),
        ).fetchall()
    except Exception:
        annotation_refusals[DUP_PAIR_EVIDENCE_UNREADABLE] = (
            annotation_refusals.get(DUP_PAIR_EVIDENCE_UNREADABLE, 0) + 1
        )
        return []
    out: list[DuplicateSubmissionDimension] = []
    for row in rows:
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except (TypeError, ValueError):
            annotation_refusals[DUP_PAIR_EVIDENCE_UNREADABLE] = (
                annotation_refusals.get(DUP_PAIR_EVIDENCE_UNREADABLE, 0) + 1
            )
            continue
        if not isinstance(evidence, Mapping):
            annotation_refusals[DUP_PAIR_EVIDENCE_UNREADABLE] = (
                annotation_refusals.get(DUP_PAIR_EVIDENCE_UNREADABLE, 0) + 1
            )
            continue
        if _text(evidence.get("page_role") or "drawing") != "drawing":
            continue
        # OCR-only geometry is advisory and never establishes an engineering
        # correspondence. Only native/vector extent evidence may be used.
        if (
            _text(evidence.get("evidence_origin")).strip().lower() == "ocr"
            or bool(evidence.get("ocr_only"))
        ):
            annotation_refusals[DUP_PAIR_ANNOTATION_OCR_ONLY] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_OCR_ONLY, 0) + 1
            )
            continue
        try:
            scale_agreement = int(row["scale_agreement"] or 0)
        except (TypeError, ValueError):
            scale_agreement = 0
        if not scale_agreement:
            continue
        unit, unit_status = _annotation_unit(evidence, row)
        if unit != "mm":
            annotation_refusals[DUP_PAIR_ANNOTATION_UNIT_MISSING] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_UNIT_MISSING, 0) + 1
            )
            continue
        try:
            declared_scale = int(row["declared_scale_denominator"])
        except (TypeError, ValueError):
            declared_scale = None
        if declared_scale is None:
            annotation_refusals[DUP_PAIR_ANNOTATION_SCALE_CONFLICT] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_SCALE_CONFLICT, 0) + 1
            )
            continue
        if (
            page_scale_denominator is not None
            and declared_scale != page_scale_denominator
        ):
            annotation_refusals[DUP_PAIR_ANNOTATION_SCALE_CONFLICT] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_SCALE_CONFLICT, 0) + 1
            )
            continue
        orientation = _text(row["orientation"]).strip().upper()
        if orientation not in ("H", "V"):
            annotation_refusals[DUP_PAIR_ANNOTATION_LOCATION_MISSING] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_LOCATION_MISSING, 0) + 1
            )
            continue
        try:
            dimension_line = float(row["dimension_line"])
            boundary0 = float(row["boundary0"])
            boundary1 = float(row["boundary1"])
            printed_value = float(row["printed_value"])
            text_bbox_values = [
                float(value) for value in json.loads(row["text_bbox_json"] or "[]")
            ]
        except (TypeError, ValueError, json.JSONDecodeError):
            annotation_refusals[DUP_PAIR_ANNOTATION_LOCATION_MISSING] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_LOCATION_MISSING, 0) + 1
            )
            continue
        if len(text_bbox_values) < 4:
            annotation_refusals[DUP_PAIR_ANNOTATION_LOCATION_MISSING] = (
                annotation_refusals.get(DUP_PAIR_ANNOTATION_LOCATION_MISSING, 0) + 1
            )
            continue
        if not (20.0 <= printed_value <= 20000.0):
            continue
        text_bbox = (
            min(text_bbox_values[0], text_bbox_values[2]),
            min(text_bbox_values[1], text_bbox_values[3]),
            max(text_bbox_values[0], text_bbox_values[2]),
            max(text_bbox_values[1], text_bbox_values[3]),
        )
        if orientation == "H":
            line_x0 = line_x1 = dimension_line
            line_y0, line_y1 = sorted((boundary0, boundary1))
        else:
            line_y0 = line_y1 = dimension_line
            line_x0, line_x1 = sorted((boundary0, boundary1))
        evidence_bbox = (
            min(text_bbox[0], line_x0, line_x1),
            min(text_bbox[1], line_y0, line_y1),
            max(text_bbox[2], line_x0, line_x1),
            max(text_bbox[3], line_y0, line_y1),
        )
        span_pt = row["span_pt"]
        scale_error = row["scale_error"]
        out.append(
            DuplicateSubmissionDimension(
                page_uid=page.page_uid,
                annotation_key=_text(row["annotation_key"]),
                orientation=orientation,
                dimension_line=dimension_line,
                boundary0=boundary0,
                boundary1=boundary1,
                span_pt=float(span_pt) if span_pt is not None else None,
                printed_value=printed_value,
                printed_text=_text(row["printed_text"]).strip(),
                declared_scale_denominator=declared_scale,
                scale_error=float(scale_error) if scale_error is not None else None,
                text_bbox=text_bbox,
                evidence_bbox=evidence_bbox,
                view_key=_text(row["view_key"]).strip() or None,
                annotation_extractor_version=_text(row["extractor_version"]),
                unit=unit,
                unit_status=unit_status,
                evidence_geometry=dict(evidence),
            )
        )
    return out


def _geometry_delta(
    left: DuplicateSubmissionDimension,
    right: DuplicateSubmissionDimension,
) -> float:
    return max(
        abs(left.dimension_line - right.dimension_line),
        abs(left.boundary0 - right.boundary0),
        abs(left.boundary1 - right.boundary1),
    )


def _unique_geometry_matches(
    source: Sequence[DuplicateSubmissionDimension],
    target: Sequence[DuplicateSubmissionDimension],
) -> tuple[
    list[tuple[DuplicateSubmissionDimension, DuplicateSubmissionDimension, float]],
    int,
]:
    """One-to-one exact geometry matches plus the ambiguous-match count.

    A source or target reading that has more than one candidate within tolerance
    is ambiguous and is never resolved by nearest-wins.
    """

    source_candidates: dict[int, list[tuple[int, float]]] = {}
    target_candidates: dict[int, list[tuple[int, float]]] = {}
    for source_index, left in enumerate(source):
        for target_index, right in enumerate(target):
            if left.orientation != right.orientation:
                continue
            delta = _geometry_delta(left, right)
            if delta <= DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT:
                source_candidates.setdefault(source_index, []).append(
                    (target_index, delta)
                )
                target_candidates.setdefault(target_index, []).append(
                    (source_index, delta)
                )
    ambiguous = 0
    matches: list[
        tuple[DuplicateSubmissionDimension, DuplicateSubmissionDimension, float]
    ] = []
    for source_index, candidates in source_candidates.items():
        if len(candidates) != 1:
            ambiguous += 1
            continue
        target_index, delta = candidates[0]
        if len(target_candidates.get(target_index, ())) != 1:
            ambiguous += 1
            continue
        matches.append((source[source_index], target[target_index], delta))
    # A target with multiple source candidates that was already counted through
    # its own ambiguous source entries must not be counted twice.
    for target_index, candidates in target_candidates.items():
        if len(candidates) > 1:
            already = any(
                match[1] is target[target_index] for match in matches
            )
            if not already:
                ambiguous += 1
    return matches, ambiguous


def _subject_identifier(
    correspondence_key: str,
    dimension: DuplicateSubmissionDimension,
) -> str:
    return (
        "TYPELEVEL:DUPLICATE_SUBMISSION:"
        f"{correspondence_key[:16]}:{dimension.orientation}:"
        f"{round(dimension.dimension_line, 2):.2f}:"
        f"{round(dimension.boundary0, 2):.2f}:"
        f"{round(dimension.boundary1, 2):.2f}"
    )


def _observation(
    page: DuplicateSubmissionPage,
    dimension: DuplicateSubmissionDimension,
    *,
    correspondence_key: str,
    proof: Mapping[str, Any],
) -> DimensionObservation:
    identifier = _subject_identifier(correspondence_key, dimension)
    center_x = (dimension.text_bbox[0] + dimension.text_bbox[2]) / 2.0
    center_y = (dimension.text_bbox[1] + dimension.text_bbox[3]) / 2.0
    direction = (
        DIM_DIRECTION_HORIZONTAL
        if dimension.orientation == "H"
        else DIM_DIRECTION_VERTICAL
    )
    evidence_geometry = {
        "kind": "duplicate_submission_layout_dimension",
        "version": DUPLICATE_SUBMISSION_VERSION,
        "annotation_key": dimension.annotation_key,
        "annotation_extractor_version": dimension.annotation_extractor_version,
        "text_bbox": list(dimension.text_bbox),
        "evidence_bbox": list(dimension.evidence_bbox),
        "dimension_line": dimension.dimension_line,
        "boundaries": [dimension.boundary0, dimension.boundary1],
        "span_pt": dimension.span_pt,
        "declared_scale": dimension.declared_scale_denominator,
        "scale_error": dimension.scale_error,
        "view_key": dimension.view_key,
        "coordinate_orientation": dimension.evidence_geometry.get(
            "coordinate_orientation"
        ),
        "correspondence_key": correspondence_key,
        "correspondence": dict(proof),
        "unit_status": dimension.unit_status,
    }
    return DimensionObservation(
        page_uid=page.page_uid,
        source_identifier=None,
        raw_value=dimension.printed_text,
        value=dimension.printed_value,
        unit="mm" if dimension.unit == "mm" else dimension.unit,
        family="length",
        direction=direction,
        element_identifier=identifier,
        property_name=DUPLICATE_SUBMISSION_PROPERTY,
        pdf_x=center_x,
        pdf_y=center_y,
        evidence_text=(
            f"printed {dimension.printed_text} at dimension line "
            f"{dimension.dimension_line:.2f} pt between "
            f"{dimension.boundary0:.2f} and {dimension.boundary1:.2f} pt; "
            f"declared scale 1:{dimension.declared_scale_denominator}; "
            f"source {page.rel_path} page {page.page_index + 1}"
        ),
        basis=DUPLICATE_SUBMISSION_BASIS,
        validation_status=VALID_OK,
        unit_basis=f"annotation_{dimension.unit_status or 'native_printed_mm'}",
        element_type="duplicate_submission_layout",
        evidence_geometry=evidence_geometry,
        matching_basis=DUPLICATE_SUBMISSION_MATCHING_BASIS,
        view_key=dimension.view_key,
    )


def _sanitized_correspondence_example(
    item: DuplicateSubmissionCorrespondence,
) -> dict[str, Any]:
    proof = dict(item.proof or {})
    identity = dict(proof.get("identity") or {})
    return {
        "source_page_uid": item.source_page_uid,
        "target_page_uid": item.target_page_uid,
        "correspondence_key": item.correspondence_key,
        "matched_geometry_count": item.matched_geometry_count,
        "source_supported_count": item.source_supported_count,
        "target_supported_count": item.target_supported_count,
        "source_unmatched_count": item.source_unmatched_count,
        "target_unmatched_count": item.target_unmatched_count,
        "identity": {
            "project_identity_sha256": identity.get("project_identity_sha256"),
            "drawing_title_sha256": identity.get("drawing_title_sha256"),
            "scale": identity.get("scale"),
            "page_structure_jaccard": identity.get("page_structure_jaccard"),
            "structural_floor": identity.get("structural_floor"),
            "submission_dates_differ": identity.get("submission_dates_differ"),
            "source_pages_distinct": identity.get("source_pages_distinct"),
            "authoritative_drawing_number": identity.get(
                "authoritative_drawing_number"
            ),
            "printed_sheet_identifier": identity.get("printed_sheet_identifier"),
        },
        "admission_reason": proof.get("admission_reason"),
    }


def _example(
    reason: str,
    source: DuplicateSubmissionPage,
    target: DuplicateSubmissionPage,
    *,
    stage: str,
    structural_jaccard: float | None = None,
) -> dict[str, Any]:
    return {
        "reason": reason,
        "stage": stage,
        "source_page_uid": source.page_uid,
        "target_page_uid": target.page_uid,
        "source_page_index": source.page_index,
        "target_page_index": target.page_index,
        "structural_jaccard": (
            round(structural_jaccard, 4) if structural_jaccard is not None else None
        ),
        "authoritative_drawing_number": False,
    }


def _authority_problem(
    page: DuplicateSubmissionPage, field: str, origin: str
) -> str | None:
    if page.ocr_only_titleblock_identity or origin == "ocr":
        return {
            "project_number": DUP_PAIR_PROJECT_AUTHORITY_UNPROVEN,
            "drawing_title": DUP_PAIR_TITLE_AUTHORITY_UNPROVEN,
            "scale": DUP_PAIR_SCALE_AUTHORITY_UNPROVEN,
            "date": DUP_PAIR_DATE_AUTHORITY_UNPROVEN,
        }[field]
    if origin != "native":
        return {
            "project_number": DUP_PAIR_PROJECT_AUTHORITY_UNPROVEN,
            "drawing_title": DUP_PAIR_TITLE_AUTHORITY_UNPROVEN,
            "scale": DUP_PAIR_SCALE_AUTHORITY_UNPROVEN,
            "date": DUP_PAIR_DATE_AUTHORITY_UNPROVEN,
        }[field]
    return None


def _field_problem(page: DuplicateSubmissionPage, field: str) -> str | None:
    problems = {
        "project_number": page.project_problem,
        "drawing_title": page.title_problem,
        "scale": page.scale_problem,
        "date": page.date_problem,
    }
    problem = problems[field]
    if problem == "missing":
        return {
            "project_number": DUP_PAIR_PROJECT_MISSING,
            "drawing_title": DUP_PAIR_TITLE_MISSING,
            "scale": DUP_PAIR_SCALE_MISSING,
            "date": DUP_PAIR_DATE_MISSING,
        }[field]
    if problem == "ambiguous":
        return {
            "project_number": DUP_PAIR_PROJECT_AMBIGUOUS,
            "drawing_title": DUP_PAIR_TITLE_AMBIGUOUS,
            "scale": DUP_PAIR_SCALE_AMBIGUOUS,
            "date": DUP_PAIR_DATE_AMBIGUOUS,
        }[field]
    origins = {
        "project_number": page.project_origin,
        "drawing_title": page.title_origin,
        "scale": page.scale_origin,
        "date": page.date_origin,
    }
    return _authority_problem(page, field, origins[field])


def _printed_identifier(
    page: DuplicateSubmissionPage,
) -> tuple[str | None, str | None]:
    """The already-resolved native printed drawing number, if any.

    This adapter never promotes its own correspondence into a printed identity.
    It may only reuse a printed identifier the identity layer already resolved
    from native text. Two equal identifiers are corroboration and are preserved
    as such; one-sided or conflicting identifiers are a refusal.
    """

    if page.ocr_only_titleblock_identity or page.titleblock_evidence_origin == "ocr":
        return None, None
    raw_text = _text(page.titleblock_identifier).strip()
    if not raw_text:
        return None, None
    compact = norm_identifier(raw_text)
    if not compact or compact in _PROJECT_PLACEHOLDERS or re.fullmatch(r"0+", compact):
        return None, None
    return compact, raw_text


def find_duplicate_submission_correspondences(
    db: Database,
    run_id: str,
) -> DuplicateSubmissionResult:
    """Find proven duplicate-submission pairs among the run's pages.

    The function performs no comparison and writes nothing. It returns the
    correspondences with value-blind observations for the integration pass.
    """

    try:
        pages = _load_pages(db, run_id)
    except Exception as exc:  # fail closed; never claim a completed pass
        return DuplicateSubmissionResult(
            status=DUPLICATE_SUBMISSION_STATUS_FAILED,
            calibration=dict(DUPLICATE_SUBMISSION_CALIBRATION),
            reason=f"{type(exc).__name__}: {exc}",
        )
    groups: dict[tuple[str, str, str], list[DuplicateSubmissionPage]] = {}
    for page in pages.values():
        if not page.project_number or not page.drawing_title or not page.scale:
            continue
        groups.setdefault(
            (page.project_number, page.drawing_title, page.scale), []
        ).append(page)
    # Structural signatures are only needed for a group that can actually
    # produce a pair. A run with many unique sheets must not pay to decompress
    # every page's geometry.
    for key, group in list(groups.items()):
        if len(group) < 2:
            continue
        groups[key] = [
            replace(
                page,
                structural_signature=_structural_signature(db, page.page_uid),
            )
            for page in group
        ]
    for group in groups.values():
        for page in group:
            pages[page.page_uid] = page

    screened_counts: dict[str, int] = {}
    refusal_counts: dict[str, int] = {}
    annotation_refusals: dict[str, int] = {}
    refusal_examples: list[dict[str, Any]] = []
    screened_examples: list[dict[str, Any]] = []
    passing: list[dict[str, Any]] = []
    pairs_considered = 0
    dimension_matches_considered = 0
    dimension_matches_ambiguous = 0
    unmatched_dimensions = 0

    def screened(reason: str, a: DuplicateSubmissionPage, b: DuplicateSubmissionPage, jaccard: float | None) -> None:
        nonlocal pairs_considered
        pairs_considered += 1
        screened_counts[reason] = screened_counts.get(reason, 0) + 1
        if len(screened_examples) < 20:
            screened_examples.append(
                _example(reason, a, b, stage="screened", structural_jaccard=jaccard)
            )

    def refused(
        reason: str,
        a: DuplicateSubmissionPage,
        b: DuplicateSubmissionPage,
        jaccard: float | None,
        *,
        count_pair: bool = True,
    ) -> None:
        nonlocal pairs_considered
        if count_pair:
            pairs_considered += 1
        refusal_counts[reason] = refusal_counts.get(reason, 0) + 1
        if len(refusal_examples) < 20:
            refusal_examples.append(
                _example(reason, a, b, stage="refused", structural_jaccard=jaccard)
            )

    for group in groups.values():
        ordered = sorted(group, key=lambda page: page.page_uid)
        for index in range(len(ordered)):
            for other_index in range(index + 1, len(ordered)):
                left = ordered[index]
                right = ordered[other_index]
                # The core name/scale identity is already proven by membership in
                # this group. Provenance and distinctness are checked per pair.
                problem = None
                for field in _TITLEBLOCK_FIELD_KEYS:
                    page_problem = _field_problem(left, field) or _field_problem(
                        right, field
                    )
                    if page_problem:
                        problem = page_problem
                        break
                if problem:
                    refused(problem, left, right, None)
                    continue
                if (
                    left.project_number != right.project_number
                    or left.drawing_title != right.drawing_title
                    or left.scale != right.scale
                ):
                    refused(DUP_PAIR_SCALE_MISMATCH, left, right, None)
                    continue
                if not left.submission_date or not right.submission_date:
                    refused(DUP_PAIR_DATE_MISSING, left, right, None)
                    continue
                if left.submission_date == right.submission_date:
                    refused(DUP_PAIR_DATE_NOT_DISTINCT, left, right, None)
                    continue
                if left.rel_path == right.rel_path:
                    refused(DUP_PAIR_SAME_SOURCE, left, right, None)
                    continue
                if (
                    left.source_sha256
                    and right.source_sha256
                    and left.source_sha256 == right.source_sha256
                ):
                    refused(DUP_PAIR_SAME_PHYSICAL_SOURCE, left, right, None)
                    continue
                left_printed_norm, left_printed_raw = _printed_identifier(left)
                right_printed_norm, right_printed_raw = _printed_identifier(right)
                printed_sheet_identifier: str | None = None
                authoritative_drawing_number = False
                if left_printed_norm and right_printed_norm:
                    if left_printed_norm != right_printed_norm:
                        # Two different printed sheet numbers are different
                        # drawings, never a duplicate-submission equality.
                        refused(
                            DUP_PAIR_PRINTED_IDENTITY_CONFLICT, left, right, None
                        )
                        continue
                    # The identity layer already resolved the *same* native
                    # printed drawing number on both documents. It is preserved as
                    # corroborating identity; the correspondence itself remains a
                    # duplicate submission, not a new or promoted drawing number.
                    printed_sheet_identifier = (
                        left_printed_raw or right_printed_raw
                    )
                    authoritative_drawing_number = True
                elif left_printed_norm or right_printed_norm:
                    # A one-sided authoritative printed identifier leaves the
                    # correspondence unproven; the existing identity paths own it.
                    refused(DUP_PAIR_PRINTED_IDENTITY_CONFLICT, left, right, None)
                    continue
                if not left.structural_signature or not right.structural_signature:
                    refused(DUP_PAIR_STRUCTURAL_GEOMETRY_MISSING, left, right, None)
                    continue
                jaccard = _jaccard(left.structural_signature, right.structural_signature)
                if jaccard is None:
                    refused(DUP_PAIR_STRUCTURAL_GEOMETRY_MISSING, left, right, None)
                    continue
                if jaccard < DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD:
                    screened(DUP_PAIR_STRUCTURAL_BELOW_FLOOR, left, right, jaccard)
                    continue
                left_scale = _scale_denominator(left.scale)
                right_scale = _scale_denominator(right.scale)
                if left_scale is None or right_scale is None or left_scale != right_scale:
                    refused(DUP_PAIR_SCALE_MISMATCH, left, right, jaccard)
                    continue
                left_dimensions = _supported_dimensions(
                    db,
                    run_id,
                    left,
                    left_scale,
                    annotation_refusals=annotation_refusals,
                )
                right_dimensions = _supported_dimensions(
                    db,
                    run_id,
                    right,
                    right_scale,
                    annotation_refusals=annotation_refusals,
                )
                matches, ambiguous = _unique_geometry_matches(
                    left_dimensions, right_dimensions
                )
                dimension_matches_considered += len(matches) + ambiguous
                dimension_matches_ambiguous += ambiguous
                if ambiguous:
                    # An ambiguous match means at least one geometric subject has
                    # competing counterparts. It is never resolved by nearest-wins;
                    # the affected pair is refused rather than partially admitted.
                    refused(DUP_PAIR_AMBIGUOUS_GEOMETRY, left, right, jaccard)
                    continue
                if not matches:
                    refused(DUP_PAIR_NO_MATCHING_GEOMETRY, left, right, jaccard)
                    continue
                correspondence_key = stable_hash(
                    "duplicate-submission-correspondence",
                    tuple(sorted((left.page_uid, right.page_uid))),
                    left.project_number,
                    left.drawing_title,
                    left.scale,
                    tuple(sorted((left.source_sha256, right.source_sha256))),
                )
                proof = {
                    "kind": "duplicate_submission_layout",
                    "version": DUPLICATE_SUBMISSION_VERSION,
                    "correspondence_basis": DUPLICATE_SUBMISSION_CORRESPONDENCE,
                    "value_independent_identity": True,
                    "not_a_drawing_identity": True,
                    # True only when the identity layer already resolved the same
                    # native printed drawing number on both documents. It is
                    # corroboration, not a promoted correspondence identity.
                    "authoritative_drawing_number": authoritative_drawing_number,
                    "printed_sheet_identifier": printed_sheet_identifier,
                    "printed_identity_is_correspondence": False,
                    "admission_reason": DUPLICATE_SUBMISSION_ADMISSION_REASON,
                    "identity": {
                        "project_identity_sha256": stable_hash(
                            "duplicate-submission-project", left.project_number
                        ),
                        "drawing_title_sha256": stable_hash(
                            "duplicate-submission-title", left.drawing_title
                        ),
                        "scale": left.scale,
                        "page_structure_jaccard": round(jaccard, 4),
                        "structural_floor": (
                            DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD
                        ),
                        "structural_floor_calibration": (
                            DUPLICATE_SUBMISSION_CALIBRATION["version"]
                        ),
                        "submission_dates_differ": True,
                        "source_pages_distinct": True,
                        "source_sha256": [
                            left.source_sha256,
                            right.source_sha256,
                        ],
                        "authoritative_drawing_number": (
                            authoritative_drawing_number
                        ),
                        "printed_sheet_identifier": printed_sheet_identifier,
                        "raw_project_metadata_committed": False,
                    },
                    "calibration": dict(DUPLICATE_SUBMISSION_CALIBRATION),
                    "source": _page_side(
                        left,
                        jaccard,
                        printed_sheet_identifier=printed_sheet_identifier,
                        authoritative_drawing_number=authoritative_drawing_number,
                    ),
                    "target": _page_side(
                        right,
                        jaccard,
                        printed_sheet_identifier=printed_sheet_identifier,
                        authoritative_drawing_number=authoritative_drawing_number,
                    ),
                    "matched_dimension_geometry_count": len(matches),
                    "ambiguous_dimension_geometry_count": 0,
                    "advisory_authority": (
                        "advisory_type_level_duplicate_submission"
                    ),
                }
                observations = tuple(
                    _observation(
                        left,
                        source_dimension,
                        correspondence_key=correspondence_key,
                        proof=proof,
                    )
                    for source_dimension, _target_dimension, _delta in matches
                ) + tuple(
                    _observation(
                        right,
                        target_dimension,
                        correspondence_key=correspondence_key,
                        proof=proof,
                    )
                    for _source_dimension, target_dimension, _delta in matches
                )
                pairs_considered += 1
                passing.append(
                    {
                        "correspondence": DuplicateSubmissionCorrespondence(
                            source_page_uid=left.page_uid,
                            target_page_uid=right.page_uid,
                            correspondence_key=correspondence_key,
                            proof=proof,
                            observations=observations,
                            matched_geometry_count=len(matches),
                            source_supported_count=len(left_dimensions),
                            target_supported_count=len(right_dimensions),
                            source_unmatched_count=len(left_dimensions) - len(matches),
                            target_unmatched_count=len(right_dimensions) - len(matches),
                        ),
                        "pages": {left.page_uid, right.page_uid},
                        "pair": frozenset((left.page_uid, right.page_uid)),
                    }
                )
                unmatched_dimensions += len(left_dimensions) - len(matches)
                unmatched_dimensions += len(right_dimensions) - len(matches)

    # Competing candidates: a page that would be a duplicate submission of more
    # than one other page is ambiguous. Refuse every passing pair that involves
    # that page rather than choosing one by order.
    page_counts: dict[str, int] = {}
    for item in passing:
        for page_uid in item["pages"]:
            page_counts[page_uid] = page_counts.get(page_uid, 0) + 1
    admitted: list[DuplicateSubmissionCorrespondence] = []
    for item in sorted(
        passing, key=lambda item: tuple(sorted(item["pair"]))
    ):
        if any(page_counts.get(page_uid, 0) > 1 for page_uid in item["pages"]):
            correspondence: DuplicateSubmissionCorrespondence = item["correspondence"]
            left = pages[correspondence.source_page_uid]
            right = pages[correspondence.target_page_uid]
            refused(DUP_PAIR_COMPETING_CANDIDATE, left, right, None, count_pair=False)
            continue
        admitted.append(item["correspondence"])

    if not groups:
        status = DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE
        reason = "no_shared_native_project_title_scale_group"
    elif not admitted:
        status = DUPLICATE_SUBMISSION_STATUS_COMPLETED
        reason = (
            "no_admitted_duplicate_submission"
            if refusal_counts
            else "no_candidate_duplicate_submission"
        )
    else:
        status = DUPLICATE_SUBMISSION_STATUS_COMPLETED
        reason = None

    return DuplicateSubmissionResult(
        status=status,
        pairs_considered=pairs_considered,
        correspondences=tuple(admitted),
        screened_counts=screened_counts,
        refusal_counts=refusal_counts,
        refusal_examples=tuple(refusal_examples),
        screened_examples=tuple(screened_examples),
        annotation_refusal_counts=annotation_refusals,
        dimension_matches_considered=dimension_matches_considered,
        dimension_matches_admitted=sum(
            item.matched_geometry_count for item in admitted
        ),
        dimension_matches_ambiguous=dimension_matches_ambiguous,
        unmatched_dimensions=unmatched_dimensions,
        calibration=dict(DUPLICATE_SUBMISSION_CALIBRATION),
        reason=reason,
    )


def _page_side(
    page: DuplicateSubmissionPage,
    structural_jaccard: float,
    *,
    printed_sheet_identifier: str | None,
    authoritative_drawing_number: bool,
) -> dict[str, Any]:
    return {
        "page_uid": page.page_uid,
        "page_index": page.page_index,
        "rel_path": page.rel_path,
        "source_sha256": page.source_sha256,
        "project_identity_sha256": stable_hash(
            "duplicate-submission-project", page.project_number or ""
        ),
        "drawing_title_sha256": stable_hash(
            "duplicate-submission-title", page.drawing_title or ""
        ),
        "scale": page.scale,
        "submission_date": page.submission_date,
        "submission_date_sha256": stable_hash(
            "duplicate-submission-date", page.submission_date or ""
        ),
        "submission_order_known": False,
        "submission_order_basis": "not_established_by_authoritative_metadata",
        "printed_sheet_identifier": printed_sheet_identifier,
        "authoritative_drawing_number": authoritative_drawing_number,
        "printed_identity_is_correspondence": False,
        "field_authority": {
            "project_number": page.project_origin,
            "drawing_title": page.title_origin,
            "scale": page.scale_origin,
            "date": page.date_origin,
        },
        "structural_jaccard": round(structural_jaccard, 4),
    }


__all__ = [
    "DUPLICATE_SUBMISSION_VERSION",
    "DUPLICATE_SUBMISSION_SCOPE",
    "DUPLICATE_SUBMISSION_CORRESPONDENCE",
    "DUPLICATE_SUBMISSION_PROPERTY",
    "DUPLICATE_SUBMISSION_BASIS",
    "DUPLICATE_SUBMISSION_MATCHING_BASIS",
    "DUPLICATE_SUBMISSION_ADMISSION_REASON",
    "DUPLICATE_SUBMISSION_STATUS_COMPLETED",
    "DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE",
    "DUPLICATE_SUBMISSION_STATUS_FAILED",
    "DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT",
    "DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD",
    "DUPLICATE_SUBMISSION_CALIBRATION",
    "DuplicateSubmissionPage",
    "DuplicateSubmissionDimension",
    "DuplicateSubmissionCorrespondence",
    "DuplicateSubmissionResult",
    "duplicate_submission_engineering_gap",
    "find_duplicate_submission_correspondences",
]
