"""CONSTRUCTION REVIEW-3 — project-scoped explicit property consistency.

This module adds one bounded, deterministic, **non-grid** drawing-set review
capability:

1. It establishes a *project identity scope* from the native printed title-block
   project number and the drawing-number series.  A page in a coherent series
   whose printed project number differs from the series majority is an advisory
   documentary inquiry, never a confirmed error.
2. Within a resolved project scope it compares **explicit printed engineering
   properties** that carry their own value-independent identity:

   * a native tagged level annotation (``TC10 +41.000``): the printed tag is the
     property identity and the project datum is the scope;
   * a native concrete-cover declaration (``Súlur: 40 mm`` inside a printed
     ``Steypuhulur:`` note block): the printed element-class label is the
     property identity.

The printed value is never used to establish correspondence.  A different value
is an advisory inquiry, not a confirmed defect.  A same-page disagreement for one
property identity is also preserved as an inquiry.

The pass reuses the existing native extractor, the unchanged
``skill_dimension.compare_dimension_pairs`` comparator, the existing
``visual_comparisons`` / ``visual_findings`` lifecycle and the existing project/
title-block identity evidence.  It adds no parser, schema, provider, OCR model or
second relationship store.

Authority boundary
------------------
A match here is a **project-property** (type-level) correspondence.  It is not a
physical-instance identity, not a drawing identity, and not engineering sign-off.
A page whose project identity is unresolved or conflicts is excluded from the
comparison rather than mixed with another project.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    DIM_BASIS_NATIVE_LEVEL,
    DIM_BASIS_NATIVE_SPECIFICATION,
    SEV_INQUIRY,
    VALID_OK,
    VCONF_HIGH,
)
from .index_store import stable_hash
from .profiles import norm_identifier, normalize_for_matching
from .skill_dimension import (
    DimensionObservation,
    classify_level_text,
    compare_dimension_pairs,
    extract_native_dimensions,
)

PROJECT_PROPERTY_CONSISTENCY_VERSION = "1.0.0"

PROJECT_PROPERTY_SCOPE = "project_scoped_explicit_property"
PROJECT_PROPERTY_CORRESPONDENCE = (
    "explicit_printed_property_identity+same_project_datum"
)
PROJECT_PROPERTY_AUTHORITY = "advisory_type_level_project_property"

VCAT_PROPERTY_CONFLICT = "conflicting_explicit_property"
VCAT_PROJECT_IDENTITY = "conflicting_project_identity"

PROPERTY_LEVEL = "level"
PROPERTY_CONCRETE_COVER = "concrete_cover"

STATUS_COMPLETED = "completed"
STATUS_NOT_APPLICABLE = "not_applicable"
STATUS_FAILED = "failed"

REFUSAL_PROJECT_IDENTITY_CONFLICT = "project_identity_conflict"
REFUSAL_PROJECT_IDENTITY_UNRESOLVED = "project_identity_unresolved"
REFUSAL_PAGE_VALUE_CONFLICT = "page_value_conflict"
REFUSAL_INCOMPATIBLE_UNIT = "incompatible_unit_or_datum"
REFUSAL_UNPAIRED_SUBJECT = "unpaired_subject"

_PROPERTY_LABEL_IS = {
    PROPERTY_LEVEL: "hæðarkóti",
    PROPERTY_CONCRETE_COVER: "steypuhula",
}

#: Only a native title-block/label field is allowed to establish project
#: identity.  A filename-derived or OCR-only value is never project authority.
_NATIVE_IDENTITY_SOURCES = {"titleblock", "titleblock_only", "fused"}


@dataclass(frozen=True)
class ProjectPage:
    page_uid: str
    page_index: int | None
    rel_path: str | None
    source_identifier: str | None
    normalized_identifier: str
    discipline: str | None
    discipline_key: str
    series_key: str
    project_number: str | None
    project_key: str | None
    project_method: str | None
    project_field: Mapping[str, Any] | None
    identity_source: str | None
    native_project_authority: bool
    project_ambiguous: bool
    project_unresolved: bool


@dataclass(frozen=True)
class ProjectIdentityConflict:
    page: ProjectPage
    dominant_project: str
    dominant_page: ProjectPage
    series_key: str
    series_pages: int
    dominant_pages: int
    conflicting_pages: int


@dataclass(frozen=True)
class PropertyConflict:
    property_name: str
    element_identifier: str
    source: DimensionObservation
    target: DimensionObservation | None
    delta: float | None = None
    reason: str | None = None


@dataclass(frozen=True)
class SamePagePropertyConflict:
    property_name: str
    element_identifier: str
    page_uid: str
    values: tuple[float, ...]
    readings: tuple[DimensionObservation, ...]


@dataclass
class ProjectPropertyResult:
    status: str
    version: str = PROJECT_PROPERTY_CONSISTENCY_VERSION
    reason: str | None = None
    pages_total: int = 0
    pages_project_resolved: int = 0
    pages_project_unresolved: int = 0
    pages_project_conflict: int = 0
    project_scopes: tuple[tuple[str, str | None], ...] = ()
    project_numbers: tuple[str, ...] = ()
    page_project_keys: Mapping[str, str] = field(default_factory=dict)
    identity_conflicts: tuple[ProjectIdentityConflict, ...] = ()
    property_candidate_pages: int = 0
    property_pages_read: int = 0
    property_readings: int = 0
    property_subjects: int = 0
    property_pairs_considered: int = 0
    property_pairs_admitted: int = 0
    property_equal_comparisons: int = 0
    property_different_comparisons: int = 0
    property_incompatible_comparisons: int = 0
    property_unpaired_subjects: int = 0
    property_conflicts: tuple[PropertyConflict, ...] = ()
    property_confirmations: tuple[PropertyConflict, ...] = ()
    same_page_conflicts: tuple[SamePagePropertyConflict, ...] = ()
    refusal_counts: Mapping[str, int] = field(default_factory=dict)
    refusal_examples: tuple[dict[str, Any], ...] = ()
    limitations: tuple[str, ...] = ()
    duration_ms: float = 0.0

    @property
    def complete(self) -> bool:
        return self.status in (STATUS_COMPLETED, STATUS_NOT_APPLICABLE)

    @property
    def identity_conflict_count(self) -> int:
        return len(self.identity_conflicts)

    @property
    def property_finding_count(self) -> int:
        return len([c for c in self.property_conflicts if c.target is not None])

    @property
    def same_page_finding_count(self) -> int:
        return len(self.same_page_conflicts)

    @property
    def limited(self) -> bool:
        # A different value is a completed comparison and a reportable finding,
        # not a coverage limitation. Only a failed pass, an excluded/conflicting
        # project identity, a same-page conflict or an incompatible pair makes
        # the property pass limited.
        return bool(
            self.status == STATUS_FAILED
            or self.identity_conflicts
            or self.same_page_conflicts
            or self.property_incompatible_comparisons
        )

    def digest_inputs(self) -> tuple[Any, ...]:
        """Stable content tokens for the comparison input digest."""

        return (
            self.version,
            self.project_scopes,
            self.project_numbers,
            tuple(sorted(self.page_project_keys.items())),
            tuple(
                (c.page.page_uid, c.dominant_page.page_uid, c.series_key)
                for c in self.identity_conflicts
            ),
            tuple(
                (
                    c.property_name,
                    c.element_identifier,
                    c.source.page_uid,
                    (c.target.page_uid if c.target else None),
                    round(c.source.value, 3),
                    (round(c.target.value, 3) if c.target else None),
                )
                for c in self.property_conflicts
            ),
            tuple(
                (
                    c.property_name,
                    c.element_identifier,
                    c.source.page_uid,
                    (c.target.page_uid if c.target else None),
                    round(c.source.value, 3),
                    (round(c.target.value, 3) if c.target else None),
                )
                for c in self.property_confirmations
            ),
        )

    def to_report(self) -> dict[str, Any]:
        return {
            "project_property_status": self.status,
            "project_property_version": self.version,
            "project_property_reason": self.reason,
            "project_property_pages_total": self.pages_total,
            "project_property_pages_resolved": self.pages_project_resolved,
            "project_property_pages_unresolved": self.pages_project_unresolved,
            "project_property_pages_conflict": self.pages_project_conflict,
            "project_property_scopes": len(self.project_scopes),
            "project_property_project_numbers": list(self.project_numbers),
            "project_property_identity_conflicts": self.identity_conflict_count,
            "project_property_candidate_pages": self.property_candidate_pages,
            "project_property_pages_read": self.property_pages_read,
            "project_property_readings": self.property_readings,
            "project_property_subjects": self.property_subjects,
            "project_property_pairs_considered": self.property_pairs_considered,
            "project_property_pairs_admitted": self.property_pairs_admitted,
            "project_property_equal_comparisons": self.property_equal_comparisons,
            "project_property_different_comparisons": (
                self.property_different_comparisons
            ),
            "project_property_incompatible_comparisons": (
                self.property_incompatible_comparisons
            ),
            "project_property_unpaired_subjects": self.property_unpaired_subjects,
            "project_property_findings": (
                self.identity_conflict_count
                + self.property_finding_count
                + self.same_page_finding_count
            ),
            "project_property_same_page_conflicts": self.same_page_finding_count,
            "project_property_identity_findings": self.identity_conflict_count,
            "project_property_refusal_counts": dict(self.refusal_counts),
            "project_property_refusal_examples": list(self.refusal_examples),
            "project_property_limited": self.limited,
        }


def _text(value: Any) -> str:
    return str(value or "").strip()


def _series_key(identifier: str | None) -> str:
    canon = norm_identifier(identifier)
    if not canon:
        return ""
    if "-" in canon:
        parts = [part for part in canon.split("-") if part]
        if len(parts) >= 4:
            return "-".join(parts[:4])
        if len(parts) >= 2:
            return "-".join(parts[:2])
        return parts[0] if parts else canon
    if "." in canon:
        parts = [part for part in canon.split(".") if part]
        if len(parts) >= 2 and parts[-1].isdigit():
            return ".".join(parts[:-1])
        return parts[0] if parts else canon
    return canon


def _native_authority(identity_source: str | None, method: str | None) -> bool:
    source = _text(identity_source).casefold()
    method_text = _text(method).casefold()
    if source not in _NATIVE_IDENTITY_SOURCES:
        return False
    if "ocr" in method_text or "fused" in method_text:
        # A fused field is only native authority when the field itself records a
        # non-OCR provenance.  The identity layer records that per field; a
        # method string that says OCR/fused does not.
        return False
    return True


def _project_fields(db: Any, run_id: str) -> dict[str, list[Mapping[str, Any]]]:
    out: dict[str, list[Mapping[str, Any]]] = {}
    try:
        rows = db.conn.execute(
            "SELECT page_uid, field_value, method, x0, y0, x1, y1, "
            "field_key_hash FROM titleblock_fields "
            "WHERE run_id = ? AND field_key = 'project_number' "
            "ORDER BY page_uid, field_id",
            (run_id,),
        ).fetchall()
    except Exception:
        return out
    for row in rows:
        data = dict(row)
        page_uid = _text(data.get("page_uid"))
        value = _text(data.get("field_value"))
        if page_uid and value:
            out.setdefault(page_uid, []).append(data)
    return out


def _identity_rows(db: Any, run_id: str) -> dict[str, Mapping[str, Any]]:
    # EV-9F deliberate limit: this module groups pages by the printed drawing
    # series to compare their *project* numbers. The identifier is a project/
    # series grouping key here, never a sheet-number claim, and a per-file job
    # constant is a legitimate file/project grouping for that check. The raw
    # persisted value is therefore kept; the separate sheet-identity consumers
    # (reconcile, rules, revision/grid/view pairing) use the effective view.
    out: dict[str, Mapping[str, Any]] = {}
    try:
        rows = db.conn.execute(
            "SELECT page_uid, full_identifier, normalized_identifier, discipline, "
            "identifier_source FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
        return out
    for row in rows:
        data = dict(row)
        page_uid = _text(data.get("page_uid"))
        if page_uid:
            out[page_uid] = data
    return out


def _run_pages(db: Any, run_id: str) -> list[Mapping[str, Any]]:
    try:
        rows = db.conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.rel_path "
            "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id = ? ORDER BY rp.page_index, rp.page_uid",
            (run_id,),
        ).fetchall()
    except Exception:
        return []
    return [dict(row) for row in rows]


def build_project_pages(db: Any, run_id: str) -> tuple[list[ProjectPage], dict[str, int]]:
    """Load pages and resolve each page's printed project identity."""

    fields = _project_fields(db, run_id)
    identities = _identity_rows(db, run_id)
    pages: list[ProjectPage] = []
    unresolved = 0
    for row in _run_pages(db, run_id):
        page_uid = _text(row.get("page_uid"))
        identity = identities.get(page_uid) or {}
        identifier = _text(identity.get("full_identifier"))
        normalized_identifier = _text(identity.get("normalized_identifier")) or norm_identifier(identifier)
        discipline = _text(identity.get("discipline")) or None
        identity_source = _text(identity.get("identifier_source")) or None
        page_fields = fields.get(page_uid) or []
        distinct: dict[str, Mapping[str, Any]] = {}
        for item in page_fields:
            key = norm_identifier(_text(item.get("field_value")))
            if key and key not in distinct:
                distinct[key] = item
        project_ambiguous = len(distinct) > 1
        chosen: Mapping[str, Any] | None = None
        if len(distinct) == 1:
            chosen = next(iter(distinct.values()))
        native = bool(chosen) and _native_authority(
            identity_source, _text(chosen.get("method") if chosen else "")
        )
        project_unresolved = not bool(chosen) or project_ambiguous or not native
        if project_unresolved:
            unresolved += 1
        pages.append(
            ProjectPage(
                page_uid=page_uid,
                page_index=int(row["page_index"]) if row.get("page_index") is not None else None,
                rel_path=_text(row.get("rel_path")) or None,
                source_identifier=identifier or None,
                normalized_identifier=normalized_identifier,
                discipline=discipline,
                discipline_key=normalize_for_matching(discipline or ""),
                series_key=_series_key(normalized_identifier or identifier),
                project_number=_text(chosen.get("field_value")) if chosen else None,
                project_key=(
                    norm_identifier(_text(chosen.get("field_value"))) if chosen else None
                ),
                project_method=_text(chosen.get("method")) if chosen else None,
                project_field=dict(chosen) if chosen else None,
                identity_source=identity_source,
                native_project_authority=native,
                project_ambiguous=project_ambiguous,
                project_unresolved=project_unresolved,
            )
        )
    return pages, {"unresolved": unresolved}


def resolve_project_scopes(
    pages: Sequence[ProjectPage],
) -> tuple[
    dict[tuple[str, str], list[ProjectPage]],
    list[ProjectIdentityConflict],
    dict[str, int],
]:
    """Resolve coherent project scopes and documentary identity conflicts.

    A series with a single printed project number is coherent without a vote.  A
    series with more than one project number is only interpreted when one value
    holds a strict majority; a 1:1 tie or a two-page disagreement is ambiguous and
    is not converted into a finding.
    """

    conflicts: list[ProjectIdentityConflict] = []
    refusal: dict[str, int] = {}
    by_series: dict[str, list[ProjectPage]] = {}
    for page in pages:
        if page.project_unresolved or not page.project_key:
            refusal[REFUSAL_PROJECT_IDENTITY_UNRESOLVED] = (
                refusal.get(REFUSAL_PROJECT_IDENTITY_UNRESOLVED, 0) + 1
            )
            continue
        by_series.setdefault(page.series_key or page.project_key, []).append(page)

    eligible: list[ProjectPage] = []
    for series_key, series_pages in sorted(by_series.items()):
        counts: dict[str, int] = {}
        for page in series_pages:
            counts[page.project_key] = counts.get(page.project_key, 0) + 1
        if len(counts) == 1:
            eligible.extend(series_pages)
            continue
        dominant_key, dominant_count = max(
            counts.items(), key=lambda item: (item[1], item[0])
        )
        others = len(series_pages) - dominant_count
        if len(series_pages) < 3 or dominant_count <= others:
            refusal[REFUSAL_PROJECT_IDENTITY_UNRESOLVED] = (
                refusal.get(REFUSAL_PROJECT_IDENTITY_UNRESOLVED, 0)
                + len(series_pages)
            )
            continue
        dominant_pages = [p for p in series_pages if p.project_key == dominant_key]
        dominant_page = sorted(
            dominant_pages, key=lambda p: (p.page_index if p.page_index is not None else 0, p.page_uid)
        )[0]
        conflicting_pages = [p for p in series_pages if p.project_key != dominant_key]
        for page in conflicting_pages:
            conflicts.append(
                ProjectIdentityConflict(
                    page=page,
                    dominant_project=_text(dominant_page.project_number),
                    dominant_page=dominant_page,
                    series_key=series_key,
                    series_pages=len(series_pages),
                    dominant_pages=dominant_count,
                    conflicting_pages=len(conflicting_pages),
                )
            )
        refusal[REFUSAL_PROJECT_IDENTITY_CONFLICT] = (
            refusal.get(REFUSAL_PROJECT_IDENTITY_CONFLICT, 0)
            + len(conflicting_pages)
        )
        eligible.extend(dominant_pages)

    scopes: dict[tuple[str, str], list[ProjectPage]] = {}
    for page in eligible:
        if not page.project_key:
            continue
        scopes.setdefault((page.project_key, page.discipline_key), []).append(page)
    for pages_in_scope in scopes.values():
        pages_in_scope.sort(
            key=lambda p: (p.page_index if p.page_index is not None else 0, p.page_uid)
        )
    return scopes, conflicts, refusal


def _has_property_candidate(spans: Sequence[Mapping[str, Any]]) -> bool:
    for span in spans:
        text = _text(span.get("text"))
        if not text:
            continue
        if len(text) <= 24 and classify_level_text(text) is not None:
            return True
        if "steypuhulur" in text.casefold():
            return True
    return False


def _native_property_observations(
    db: Any, run_id: str, page: ProjectPage
) -> list[DimensionObservation]:
    try:
        spans = db.conn.execute(
            "SELECT text FROM text_spans WHERE page_uid = ?", (page.page_uid,)
        ).fetchall()
    except Exception:
        return []
    if not _has_property_candidate([dict(s) for s in spans]):
        return []
    try:
        observations = extract_native_dimensions(
            db, run_id, page.page_uid, page.source_identifier
        )
    except Exception:
        return []
    out: list[DimensionObservation] = []
    for observation in observations:
        if observation.family == "level":
            if observation.basis != DIM_BASIS_NATIVE_LEVEL:
                continue
            if observation.validation_status != VALID_OK:
                continue
            if not observation.element_identifier or not observation.datum:
                continue
            if observation.unit != "mm":
                continue
            datum_key = norm_identifier(observation.datum)
            if datum_key.startswith("PROJECT:"):
                datum_key = datum_key[len("PROJECT:") :]
            if page.project_key and datum_key != page.project_key:
                continue
        elif observation.property_name == PROPERTY_CONCRETE_COVER:
            if observation.basis != DIM_BASIS_NATIVE_SPECIFICATION:
                continue
            if observation.validation_status != VALID_OK:
                continue
            if not observation.element_identifier or observation.unit != "mm":
                continue
        else:
            continue
        out.append(observation)
    return out


def _reading_key(observation: DimensionObservation) -> tuple[Any, ...]:
    return (
        observation.page_uid,
        observation.property_name,
        norm_identifier(observation.element_identifier or ""),
        observation.direction,
        round(float(observation.value), 3),
        observation.unit,
        round(float(observation.pdf_x or 0.0), 2),
        round(float(observation.pdf_y or 0.0), 2),
        observation.raw_value,
    )


def _dedupe_readings(
    observations: Iterable[DimensionObservation],
) -> list[DimensionObservation]:
    out: list[DimensionObservation] = []
    seen: set[tuple[Any, ...]] = set()
    for observation in observations:
        key = _reading_key(observation)
        if key in seen:
            continue
        seen.add(key)
        out.append(observation)
    out.sort(
        key=lambda o: (
            norm_identifier(o.element_identifier or ""),
            o.property_name,
            o.direction,
            o.page_uid,
            float(o.pdf_y or 0.0),
            float(o.pdf_x or 0.0),
        )
    )
    return out


def _representative(
    observations: Sequence[DimensionObservation],
) -> DimensionObservation:
    return sorted(
        observations,
        key=lambda o: (
            round(float(o.value), 3),
            o.page_uid,
            float(o.pdf_y or 0.0),
            float(o.pdf_x or 0.0),
        ),
    )[0]


def _observation_page_order(
    observations: Sequence[DimensionObservation], page_order: Mapping[str, int]
) -> list[DimensionObservation]:
    return sorted(
        observations,
        key=lambda o: (page_order.get(o.page_uid, 10**9), o.page_uid),
    )


def find_project_property_correspondences(
    db: Any, run_id: str
) -> ProjectPropertyResult:
    """Run the read-only project-scope and explicit-property analysis."""

    import time

    started = time.monotonic()
    pages, unresolved = build_project_pages(db, run_id)
    scopes, identity_conflicts, refusal = resolve_project_scopes(pages)

    scope_pages: list[ProjectPage] = []
    for pages_in_scope in scopes.values():
        scope_pages.extend(pages_in_scope)
    scope_pages.sort(key=lambda p: (p.page_index if p.page_index is not None else 0, p.page_uid))

    readings: list[DimensionObservation] = []
    candidate_pages = 0
    read_pages = 0
    for page in scope_pages:
        try:
            spans = db.conn.execute(
                "SELECT text FROM text_spans WHERE page_uid = ?", (page.page_uid,)
            ).fetchall()
        except Exception:
            spans = []
        if not _has_property_candidate([dict(s) for s in spans]):
            continue
        candidate_pages += 1
        page_readings = _native_property_observations(db, run_id, page)
        if page_readings:
            read_pages += 1
            readings.extend(page_readings)
    readings = _dedupe_readings(readings)

    grouped: dict[tuple[str, str, str], list[DimensionObservation]] = {}
    for observation in readings:
        subject = (
            norm_identifier(observation.element_identifier or ""),
            observation.property_name,
            observation.direction,
        )
        grouped.setdefault(subject, []).append(observation)

    page_order = {
        page.page_uid: (page.page_index if page.page_index is not None else 10**6)
        for page in pages
    }
    conflicts: list[PropertyConflict] = []
    confirmations: list[PropertyConflict] = []
    same_page: list[SamePagePropertyConflict] = []
    pairs_considered = 0
    pairs_admitted = 0
    equal = different = incompatible = 0
    unpaired = 0
    refusal_examples: list[dict[str, Any]] = []

    for subject, observations in sorted(grouped.items()):
        element, property_name, _direction = subject
        by_page: dict[str, list[DimensionObservation]] = {}
        for observation in observations:
            by_page.setdefault(observation.page_uid, []).append(observation)
        page_values: dict[str, tuple[float, ...]] = {}
        for page_uid, items in by_page.items():
            page_values[page_uid] = tuple(
                sorted({round(float(item.value), 3) for item in items})
            )
        conflicted_pages = {
            page_uid for page_uid, values in page_values.items() if len(values) > 1
        }
        for page_uid in sorted(conflicted_pages):
            items = sorted(
                by_page[page_uid],
                key=lambda o: (round(float(o.value), 3), o.raw_value, float(o.pdf_y or 0.0)),
            )
            same_page.append(
                SamePagePropertyConflict(
                    property_name=property_name,
                    element_identifier=element,
                    page_uid=page_uid,
                    values=tuple(sorted({round(float(o.value), 3) for o in items})),
                    readings=tuple(items),
                )
            )
            refusal[REFUSAL_PAGE_VALUE_CONFLICT] = (
                refusal.get(REFUSAL_PAGE_VALUE_CONFLICT, 0) + 1
            )
            refusal_examples.append(
                {
                    "reason": REFUSAL_PAGE_VALUE_CONFLICT,
                    "property_name": property_name,
                    "element_identifier": element,
                    "page_uid": page_uid,
                    "values": list(sorted({round(float(o.value), 3) for o in items})),
                }
            )

        usable_pages = [
            page_uid for page_uid in by_page if page_uid not in conflicted_pages
        ]
        if len(usable_pages) < 2:
            if len(usable_pages) == 1 and not conflicted_pages:
                unpaired += 1
                refusal[REFUSAL_UNPAIRED_SUBJECT] = (
                    refusal.get(REFUSAL_UNPAIRED_SUBJECT, 0) + 1
                )
            continue

        value_groups: dict[float, list[DimensionObservation]] = {}
        for page_uid in usable_pages:
            value = page_values[page_uid][0]
            value_groups.setdefault(value, []).extend(by_page[page_uid])
        anchor_page = sorted(usable_pages, key=lambda p: page_order.get(p, 10**9))[0]
        anchor_value = page_values[anchor_page][0]
        anchor_group = value_groups.get(anchor_value) or []
        anchor = _representative(anchor_group) if anchor_group else _representative(
            by_page[anchor_page]
        )

        other_representatives: list[DimensionObservation] = []
        for value, group in sorted(value_groups.items()):
            if value == anchor_value:
                continue
            other_representatives.append(_representative(group))
        if not other_representatives:
            # A unanimous subject is cross-checked by one additional page, so a
            # real two-page agreement is recorded instead of merely counted.
            same_value_other = [
                obs
                for page_uid in usable_pages
                if page_uid != anchor.page_uid
                for obs in by_page[page_uid]
            ]
            if same_value_other:
                other_representatives = [_representative(same_value_other)]

        for target in other_representatives:
            if target.page_uid == anchor.page_uid:
                continue
            pairs_considered += 1
            pair = frozenset({anchor.page_uid, target.page_uid})
            analysis = compare_dimension_pairs(
                [anchor, target], connected_pairs=frozenset({pair})
            )
            if analysis.conflicts:
                for conflict in analysis.conflicts:
                    pairs_admitted += 1
                    different += 1
                    conflicts.append(
                        PropertyConflict(
                            property_name=property_name,
                            element_identifier=element,
                            source=conflict.source,
                            target=conflict.target,
                            delta=conflict.delta,
                        )
                    )
            elif analysis.equal_pairs:
                pairs_admitted += 1
                equal += 1
                pair_source, pair_target = analysis.equal_pairs[0]
                confirmations.append(
                    PropertyConflict(
                        property_name=property_name,
                        element_identifier=element,
                        source=pair_source,
                        target=pair_target,
                        delta=0.0,
                    )
                )
            elif analysis.incompatible_pairs:
                incompatible += 1
                refusal[REFUSAL_INCOMPATIBLE_UNIT] = (
                    refusal.get(REFUSAL_INCOMPATIBLE_UNIT, 0) + 1
                )
                refusal_examples.append(
                    {
                        "reason": REFUSAL_INCOMPATIBLE_UNIT,
                        "property_name": property_name,
                        "element_identifier": element,
                        "source_page_uid": anchor.page_uid,
                        "target_page_uid": target.page_uid,
                    }
                )
            else:
                incompatible += 1
                refusal[REFUSAL_INCOMPATIBLE_UNIT] = (
                    refusal.get(REFUSAL_INCOMPATIBLE_UNIT, 0) + 1
                )

    status = STATUS_COMPLETED
    reason = None
    if not pages:
        status = STATUS_NOT_APPLICABLE
        reason = "no_pages"
    elif not scopes and not identity_conflicts:
        status = STATUS_COMPLETED
        reason = "no_resolved_project_scope"
    elif candidate_pages == 0 and not identity_conflicts:
        reason = "no_explicit_property_evidence"

    result = ProjectPropertyResult(
        status=status,
        reason=reason,
        pages_total=len(pages),
        pages_project_resolved=len({p.page_uid for p in scope_pages}),
        pages_project_unresolved=int(unresolved.get("unresolved") or 0),
        pages_project_conflict=len({c.page.page_uid for c in identity_conflicts}),
        project_scopes=tuple(
            (project_key, discipline_key or None)
            for project_key, discipline_key in sorted(scopes)
        ),
        project_numbers=tuple(
            sorted(
                {
                    _text(p.project_number)
                    for p in scope_pages
                    if _text(p.project_number)
                }
            )
        ),
        page_project_keys={
            p.page_uid: p.project_key for p in scope_pages if p.project_key
        },
        identity_conflicts=tuple(identity_conflicts),
        property_candidate_pages=candidate_pages,
        property_pages_read=read_pages,
        property_readings=len(readings),
        property_subjects=len(grouped),
        property_pairs_considered=pairs_considered,
        property_pairs_admitted=pairs_admitted,
        property_equal_comparisons=equal,
        property_different_comparisons=different,
        property_incompatible_comparisons=incompatible,
        property_unpaired_subjects=unpaired,
        property_conflicts=tuple(conflicts),
        property_confirmations=tuple(confirmations),
        same_page_conflicts=tuple(same_page),
        refusal_counts=dict(sorted(refusal.items())),
        refusal_examples=tuple(refusal_examples[:50]),
        limitations=_limitations(identity_conflicts, refusal, candidate_pages),
    )
    result.duration_ms = round((time.monotonic() - started) * 1000.0, 1)
    return result


def _limitations(
    conflicts: Sequence[ProjectIdentityConflict],
    refusals: Mapping[str, int],
    candidate_pages: int,
) -> tuple[str, ...]:
    out: list[str] = []
    if conflicts:
        out.append(
            f"{len(conflicts)} blað/plötur bera annað prentað verkefnisnúmer en "
            "meirihluti sömu teikningarafðar og voru ekki blönduð í samanburðinn."
        )
    if refusals.get(REFUSAL_PAGE_VALUE_CONFLICT):
        out.append(
            "Sama skýrta eiginleikamerkið er prentað með mismunandi gildum á sömu "
            "teikningu; þau gildi eru ekki borin saman milli blaða."
        )
    if candidate_pages and not refusals.get(REFUSAL_PROJECT_IDENTITY_CONFLICT):
        out.append(
            "Aðeins skýrt prentuð hæðarmerki og steypuhulu-fyrirmæli í "
            "frumtexta eru borin saman; ómerkt hæðargildi og myndræn teikning "
            "eru ekki notuð."
        )
    return tuple(out)


def project_property_engineering_gap(record: Mapping[str, Any] | None) -> str | None:
    """Return a truthful coverage gap for the project-property pass."""

    if not record:
        return None
    status = _text(record.get("project_property_status"))
    if status not in ("", STATUS_COMPLETED, STATUS_NOT_APPLICABLE):
        return f"project_property_status:{status}"
    if int(record.get("project_property_identity_conflicts") or 0):
        return "project_property_identity_conflict"
    if int(record.get("project_property_incompatible_comparisons") or 0):
        return "project_property_incompatible"
    if int(record.get("project_property_same_page_conflicts") or 0):
        return "project_property_page_conflict"
    return None


# ---------------------------------------------------------------------------
# Finding candidates
# ---------------------------------------------------------------------------


def _property_label(property_name: str) -> str:
    return _PROPERTY_LABEL_IS.get(property_name, property_name or "eiginleiki")


def build_property_conflict_candidate(
    conflict: PropertyConflict,
    *,
    run_id: str,
    project_key: str | None,
    source_context: Any | None = None,
    target_context: Any | None = None,
) -> Any:
    """Build one advisory finding candidate for a project-property mismatch."""

    from .visual_discovery import DiscoveredCandidate

    source = conflict.source
    target = conflict.target
    element = _text(conflict.element_identifier) or _text(source.element_identifier)
    label = _property_label(conflict.property_name)
    source_drawing = _text(source.source_identifier) or source.page_uid
    target_drawing = (
        _text(target.source_identifier) if target else source.page_uid
    )
    delta_text = f"{conflict.delta:g} mm" if conflict.delta is not None else "—"
    target_uid = target.page_uid if target else None
    target_identifier = _text(target.source_identifier) if target else None
    summary = (
        f"Mögulegt ósamræmi í skýrðum eiginleika ({label}): „{element}“ er "
        f"{_text(source.raw_value)} á {source_drawing} en "
        f"{_text(target.raw_value) if target else '—'} á {target_drawing}."
    )
    detail = (
        f"Hvað fannst: skýrt prentað eiginleikamerki „{element}“ ({label}) er "
        f"lesið sem {_text(source.raw_value)} á {source_drawing} og "
        f"{_text(target.raw_value) if target else '—'} á {target_drawing}. "
        f"Munur: {delta_text}.\n"
        f"Hvaða teikningar eiga í hlut: {source_drawing} og {target_drawing}.\n"
        f"Hvar upplýsingarnar eru staðsettar: ({source.evidence_text}"
        + (f"; {target.evidence_text}" if target else "")
        + ").\n"
        "Heimild: bæði gildin eru lesin úr prentuðum frumtexta og bera sama "
        "skýrta eiginleikamerkið innan sama verkefnis. Þetta er tillaga að "
        "athugun, ekki staðfest villa; staðfesta þarf hvort merkið eigi við sama "
        "byggingarhluta og hvort annað gildið sé rétt."
    )
    uncertainty = (
        "Merkið er sjálfstætt auðkenni eiginleikans, en munur á tölum er ekki "
        "staðfesting á villu. Gildin gætu átt við mismunandi byggingarhluta eða "
        "mismunandi útgáfu; verkfræðingur þarf að staðfesta hvort þau eigi að vera "
        "þau sömu."
    )
    comparison = {
        "kind": "project_property_comparison",
        "provenance_class": "deterministic_native_advisory",
        "scope": PROJECT_PROPERTY_SCOPE,
        "correspondence_basis": PROJECT_PROPERTY_CORRESPONDENCE,
        "advisory_authority": PROJECT_PROPERTY_AUTHORITY,
        "project_scope": project_key,
        "property_name": conflict.property_name,
        "element_identifier": element,
        "direction": source.direction,
        "source_page_uid": source.page_uid,
        "target_page_uid": target_uid,
        "source_value": source.value,
        "target_value": target.value if target else None,
        "source_raw_value": source.raw_value,
        "target_raw_value": target.raw_value if target else None,
        "unit": source.unit,
        "delta": conflict.delta,
        "datum": source.datum,
        "physical_instance_identity": False,
        "printed_value_used_for_identity": False,
        "source": {
            "page_uid": source.page_uid,
            "drawing_identifier": source.source_identifier,
            "x": source.pdf_x,
            "y": source.pdf_y,
            "value": source.value,
            "raw_value": source.raw_value,
            "unit": source.unit,
            "evidence_text": source.evidence_text,
        },
        "target": (
            {
                "page_uid": target.page_uid,
                "drawing_identifier": target.source_identifier,
                "x": target.pdf_x,
                "y": target.pdf_y,
                "value": target.value,
                "raw_value": target.raw_value,
                "unit": target.unit,
                "evidence_text": target.evidence_text,
            }
            if target
            else None
        ),
        "native_dimension_comparison_version": None,
    }
    fingerprint = stable_hash(
        "vfind",
        VCAT_PROPERTY_CONFLICT,
        norm_identifier(element),
        conflict.property_name,
        source.direction,
        source.page_uid,
        target_uid or "",
        round(float(source.value), 3),
        round(float(target.value), 3) if target else "",
    )
    return DiscoveredCandidate(
        category=VCAT_PROPERTY_CONFLICT,
        canonical_category=VCAT_PROPERTY_CONFLICT,
        severity=SEV_INQUIRY,
        confidence=VCONF_HIGH,
        title_is="Mismunandi gildi fyrir sama skýrta eiginleika",
        summary_is=summary,
        detail_is=detail,
        reviewer_action_is=(
            f"Opnaðu báðar teikningarnar, staðfestu að „{element}“ sé sami "
            "eiginleiki og ákvarðaðu rétt gildi."
        ),
        uncertainty_is=uncertainty,
        source_identifier=_text(source.source_identifier) or None,
        source_page_uid=source.page_uid,
        target_identifiers=[target_identifier] if target_identifier else [],
        target_page_uids=[target_uid] if target_uid else [],
        comparison=comparison,
        fingerprint=fingerprint,
        duplicate_group_key=None,
    )


def build_same_page_property_candidate(
    conflict: SamePagePropertyConflict,
    *,
    run_id: str,
    project_key: str | None,
    source_identifier: str | None = None,
) -> Any:
    """Build one advisory candidate for two values on one page."""

    from .visual_discovery import DiscoveredCandidate

    element = _text(conflict.element_identifier)
    label = _property_label(conflict.property_name)
    values = ", ".join(f"{value:g} mm" for value in conflict.values)
    reading = conflict.readings[0] if conflict.readings else None
    drawing = _text(source_identifier) or (reading.source_identifier if reading else "") or conflict.page_uid
    comparison = {
        "kind": "project_property_page_conflict",
        "provenance_class": "deterministic_native_advisory",
        "scope": PROJECT_PROPERTY_SCOPE,
        "correspondence_basis": "same_printed_property_identity_on_one_page",
        "advisory_authority": PROJECT_PROPERTY_AUTHORITY,
        "project_scope": project_key,
        "property_name": conflict.property_name,
        "element_identifier": element,
        "source_page_uid": conflict.page_uid,
        "values": list(conflict.values),
        "unit": reading.unit if reading else "mm",
        "physical_instance_identity": False,
        "printed_value_used_for_identity": False,
        "source": (
            {
                "page_uid": reading.page_uid,
                "drawing_identifier": reading.source_identifier,
                "x": reading.pdf_x,
                "y": reading.pdf_y,
                "value": reading.value,
                "raw_value": reading.raw_value,
                "unit": reading.unit,
                "evidence_text": reading.evidence_text,
            }
            if reading
            else None
        ),
        "native_dimension_comparison_version": None,
    }
    fingerprint = stable_hash(
        "vfind",
        VCAT_PROPERTY_CONFLICT,
        "same_page",
        norm_identifier(element),
        conflict.property_name,
        conflict.page_uid,
        tuple(round(float(value), 3) for value in conflict.values),
    )
    return DiscoveredCandidate(
        category=VCAT_PROPERTY_CONFLICT,
        canonical_category=VCAT_PROPERTY_CONFLICT,
        severity=SEV_INQUIRY,
        confidence=VCONF_HIGH,
        title_is="Sama skýrta eiginleikamerkið er prentað með ólíkum gildum",
        summary_is=(
            f"Á {drawing} er „{element}“ ({label}) prentað með {values} á sama "
            "blaði."
        ),
        detail_is=(
            f"Hvað fannst: skýrt prentað eiginleikamerki „{element}“ ({label}) "
            f"kemur fyrir með fleiri en eitt gildi á sama blaði: {values}.\n"
            f"Hvaða teikning á í hlut: {drawing}.\n"
            "Heimild: gildin eru lesin úr prentuðum frumtexta. Þetta er tillaga "
            "að athugun, ekki staðfest villa; staðfesta þarf hvort merkið eigi við "
            "sama byggingarhluta og hvaða gildi á við."
        ),
        reviewer_action_is=(
            "Opnaðu teikninguna, staðfestu hvaða gildi á við „"
            f"{element}“ og hvort hitt gildið sé úrelt eða ranglega merkt."
        ),
        uncertainty_is=(
            "Bæði gildin eru prentuð á sömu teikningu; ekki er hægt að ákvarða "
            "hvort þau eiga við mismunandi byggingarhluta eða hvort annað sé "
            "úrelt án yfirferðar."
        ),
        source_identifier=_text(source_identifier) or (reading.source_identifier if reading else None),
        source_page_uid=conflict.page_uid,
        target_identifiers=[],
        target_page_uids=[],
        comparison=comparison,
        fingerprint=fingerprint,
        duplicate_group_key=None,
    )


def build_project_identity_candidate(
    conflict: ProjectIdentityConflict,
    *,
    run_id: str,
) -> Any:
    """Build one advisory candidate for a minority printed project number."""

    from .visual_discovery import DiscoveredCandidate

    page = conflict.page
    dominant = conflict.dominant_page
    page_drawing = _text(page.source_identifier) or page.page_uid
    dominant_drawing = _text(dominant.source_identifier) or dominant.page_uid
    page_field = page.project_field or {}
    dominant_field = dominant.project_field or {}
    comparison = {
        "kind": "project_identity_coherence",
        "provenance_class": "deterministic_native_advisory",
        "scope": "drawing_set_project_identity",
        "correspondence_basis": "native_titleblock_project_number+drawing_series",
        "advisory_authority": "advisory_documentary_drawing_set_check",
        "series_key": conflict.series_key,
        "series_pages": conflict.series_pages,
        "dominant_project": conflict.dominant_project,
        "dominant_pages": conflict.dominant_pages,
        "conflicting_pages": conflict.conflicting_pages,
        "source_page_uid": page.page_uid,
        "target_page_uid": dominant.page_uid,
        "source_project_number": page.project_number,
        "target_project_number": dominant.project_number,
        "physical_instance_identity": False,
        "printed_value_used_for_identity": False,
        "source": {
            "page_uid": page.page_uid,
            "drawing_identifier": page.source_identifier,
            "project_number": page.project_number,
            "x0": page_field.get("x0"),
            "y0": page_field.get("y0"),
            "x1": page_field.get("x1"),
            "y1": page_field.get("y1"),
            "label_text": page_field.get("label_text"),
            "method": page.project_method,
        },
        "target": {
            "page_uid": dominant.page_uid,
            "drawing_identifier": dominant.source_identifier,
            "project_number": dominant.project_number,
            "x0": dominant_field.get("x0"),
            "y0": dominant_field.get("y0"),
            "x1": dominant_field.get("x1"),
            "y1": dominant_field.get("y1"),
            "label_text": dominant_field.get("label_text"),
            "method": dominant.project_method,
        },
        "native_dimension_comparison_version": None,
    }
    fingerprint = stable_hash(
        "vfind",
        VCAT_PROJECT_IDENTITY,
        page.page_uid,
        norm_identifier(page.project_number or ""),
        norm_identifier(conflict.dominant_project),
        conflict.series_key,
    )
    return DiscoveredCandidate(
        category=VCAT_PROJECT_IDENTITY,
        canonical_category=VCAT_PROJECT_IDENTITY,
        severity=SEV_INQUIRY,
        confidence=VCONF_HIGH,
        title_is="Prentað verkefnisnúmer er frábrugðið öðrum teikningum í sama safni",
        summary_is=(
            f"„{page_drawing}“ ber verkefnisnúmerið {page.project_number} en "
            f"meirihluti teikninga í sömu teikningaröð ({conflict.series_key}) "
            f"ber {conflict.dominant_project} ({conflict.dominant_pages} af "
            f"{conflict.series_pages} blaða)."
        ),
        detail_is=(
            f"Hvað fannst: prentað verkefnisnúmer á „{page_drawing}“ er "
            f"{page.project_number}, en {conflict.dominant_pages} af "
            f"{conflict.series_pages} blaða í sömu röð bera "
            f"{conflict.dominant_project}.\n"
            f"Hvaða teikningar eiga í hlut: {page_drawing} og "
            f"dæmigerð teikning í röðinni, {dominant_drawing}.\n"
            f"Hvar upplýsingarnar eru staðsettar: í prentuðu titilblokki "
            f"(„{_text(page_field.get('label_text'))}“ á báðum blöðum).\n"
            "Heimild: verkefnisnúmerið er lesið úr prentuðum titilblokk; þetta "
            "er skjalleg athugun, ekki staðfest villa. Blaðið gæti verið "
            "endurnýtt úr öðru verkefni eða númerið gæti verið rangt."
        ),
        reviewer_action_is=(
            f"Opnaðu „{page_drawing}“ og berðu verkefnisnúmer þess saman við "
            "aðrar teikningar sömu raðar; staðfestu hvort blaðið tilheyri "
            "verkefninu eða hvort númerið sé rangt."
        ),
        uncertainty_is=(
            "Annað verkefnisnúmer er prentuð staðreynd, en það er ekki sjálfkrafa "
            "villa: blaðið getur verið meðvituð endurnotkun eða hluti af öðru "
            "undirverkefni. Staðfesta þarf hvort það eigi heima í safninu."
        ),
        source_identifier=page.source_identifier,
        source_page_uid=page.page_uid,
        target_identifiers=[dominant.source_identifier] if dominant.source_identifier else [],
        target_page_uids=[dominant.page_uid],
        comparison=comparison,
        fingerprint=fingerprint,
        duplicate_group_key=None,
    )


__all__ = [
    "PROJECT_PROPERTY_AUTHORITY",
    "PROJECT_PROPERTY_CONSISTENCY_VERSION",
    "PROJECT_PROPERTY_CORRESPONDENCE",
    "PROJECT_PROPERTY_SCOPE",
    "PROPERTY_CONCRETE_COVER",
    "PROPERTY_LEVEL",
    "ProjectIdentityConflict",
    "ProjectPage",
    "ProjectPropertyResult",
    "PropertyConflict",
    "SamePagePropertyConflict",
    "STATUS_COMPLETED",
    "STATUS_FAILED",
    "STATUS_NOT_APPLICABLE",
    "VCAT_PROJECT_IDENTITY",
    "VCAT_PROPERTY_CONFLICT",
    "build_project_identity_candidate",
    "build_property_conflict_candidate",
    "build_same_page_property_candidate",
    "build_project_pages",
    "find_project_property_correspondences",
    "project_property_engineering_gap",
    "resolve_project_scopes",
]
