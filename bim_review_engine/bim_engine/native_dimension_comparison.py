"""Stage 4B-2 — ordinary V1 reuse of the existing type-level comparison.

This module is an *integration adapter*, not a second comparison engine. It
does not parse a drawing, build geometry, re-extract a page or call a provider.
It reads the native tagged-dimension evidence that V1 already admitted at index
time, projects it through the existing
:func:`bim_engine.skill_dimension.native_tagged_dimension_observations` value
adapter, and calls the existing
:func:`bim_engine.skill_dimension.compare_dimension_pairs`.

Two boundaries are deliberately strict and fail closed:

* **Correspondence is type-level.** A comparison subject is the explicitly
  printed element mark (for example ``COLUMN TYPE S2``), the declared property
  (cross-section width/depth) and the measurement direction. The compared value
  is never part of the correspondence key, and no pair is admitted merely
  because two values happen to be equal.
* **The only admitted drawing relationship is an existing persisted
  ``shared_element_mark`` edge.** That edge was produced by V1 reconciliation
  from the same independent, validated mark/property evidence on both pages.

Revision/project/source comparability is established from existing title-block
and run evidence. Missing, ambiguous or differing revisions/projects refuse the
pair; they are never equated or invented. Refusals are persisted as performed
but not-comparable comparisons and are never turned into a finding.

An equal comparison is a completed comparison with no finding. A genuine
difference reuses the existing advisory candidate
(:func:`bim_engine.skill_dimension.build_dimension_candidate`) and the existing
``visual_findings`` admission/review store. It is explicitly labelled
type-level and never claims a physical-instance defect or a confirmed design
error.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any, Mapping

from .constants import (
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    INDEX_RULE_VERSION,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_VERTICAL,
    EDGE_SHARED_ELEMENT_MARK,
    PAGE_EXTRACTED,
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VALID_OK,
    VIS_STATUS_COMPLETED,
    VIS_STATUS_FAILED,
)
from .cross_drawing import build_cross_drawing_graph
from .identity import page_uid as make_page_uid
from .index_store import IndexStore, stable_hash
from .profiles import norm_identifier
from .skill_dimension import (
    DimensionObservation,
    build_dimension_candidate,
    compare_dimension_pairs,
    dimension_subject,
    native_tagged_dimension_observations,
)
from .storage import Database
from .tagged_dimensions import (
    ELEMENT_TYPE_COLUMN,
    PROPERTY_DEPTH,
    PROPERTY_WIDTH,
    UNIT_BASIS_PRINTED_MM,
)
from .cross_view_comparison import (
    CROSS_VIEW_COMPARISON_VERSION,
    CROSS_VIEW_CORRESPONDENCE,
    CROSS_VIEW_SCOPE,
    build_cross_view_inputs,
    compare_cross_view,
)
from .visual_store import VisualStore

#: Behavioural version of this V1 integration. A change to the admitted
#: correspondence, revision rule or persisted payload requires a new version.
#: 1.2.0 adds the Offline Core 1R OCR-assisted observation source. It is
#: opt-in (``ocr_engineering_comparison_enabled``) and admits only chains that
#: native geometry, scale and an explicit element mark already corroborate.
#: 1.3.0 adds the semantic evidence-compatibility gate: a run carrying chains or
#: OCR annotations from an older evidence-admission interpretation is deferred
#: for revalidation instead of being compared from legacy rows.
#: 1.4.0 adds the CORE 3A bounded same-sheet cross-view pass. It reuses the same
#: persisted chains and comparator; it does not open view-reference property
#: comparison, cross-page view inference or any new component recognition.
#: 1.5.0 (CORE 3A-R) orients cross-view evidence to the actual comparator pair and
#: records quarantined same-mark candidates as coverage limitations. The
#: comparator, admission gates and durable schema are unchanged.
NATIVE_DIMENSION_COMPARISON_VERSION = "1.5.0"

# Container/event vocabulary lives with the integration module so the frozen
# historical Phase 5H `constants.py` artifact is not rewritten by this slice.
NATIVE_DIMENSION_COMPARISON_PHASE = "v1_native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_KIND = "v1_native_dimension_consistency"
NATIVE_DIMENSION_COMPARISON_EVENT_KIND = "native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED = "disabled"
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE = (
    "deferred_index_incomplete"
)
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE = (
    "deferred_index_incompatible"
)
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE = (
    "deferred_evidence_incompatible"
)
NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED = "completed"
NATIVE_DIMENSION_COMPARISON_STATUS_FAILED = "failed"

#: The same-sheet cross-view pass has its own status inside the page-level
#: comparison report. Only these two values leave engineering coverage
#: unaffected; every other value (failed, stopped, interrupted, not started, a
#: future lifecycle value) is an explicit engineering gap and must never be
#: projected as complete coverage. A legacy report without the key is neutral.
CROSS_VIEW_STATUS_COMPLETED = "completed"
CROSS_VIEW_STATUS_NOT_APPLICABLE = "not_applicable"

_CROSS_VIEW_NEUTRAL_STATUSES = frozenset(
    {CROSS_VIEW_STATUS_COMPLETED, CROSS_VIEW_STATUS_NOT_APPLICABLE}
)


def cross_view_engineering_gap(record: Any) -> str | None:
    """Return the cross-view status when it cannot establish complete coverage.

    ``record`` is a persisted report mapping (or the report object). A missing
    key is a legacy report that never ran a cross-view pass and is neutral; an
    explicit non-completed status is a gap. An execution failure is never
    converted into a fabricated finding or a failed whole review.
    """

    if record is None:
        return None
    if isinstance(record, Mapping):
        raw = record.get("cross_view_status")
    else:
        raw = getattr(record, "cross_view_status", None)
    status = str(raw or "").strip().lower()
    if not status or status in _CROSS_VIEW_NEUTRAL_STATUSES:
        return None
    return status


_TYPE_LEVEL_PREFIX = "COLUMN TYPE "
_ALLOWED_PROPERTIES = frozenset({PROPERTY_WIDTH, PROPERTY_DEPTH})
_PROPERTY_DIRECTION = {
    PROPERTY_WIDTH: DIM_DIRECTION_HORIZONTAL,
    PROPERTY_DEPTH: DIM_DIRECTION_VERTICAL,
}

# Refusal reasons are stable and explicit. They are stored in the comparison
# record and counted; they are never converted into a finding.
REFUSAL_IDENTITY = "identity_missing_or_conflicting"
REFUSAL_SOURCE = "source_content_mismatch"
REFUSAL_REVISION_MISSING = "revision_missing"
REFUSAL_REVISION_AMBIGUOUS = "revision_ambiguous"
REFUSAL_REVISION_MISMATCH = "revision_mismatch"
REFUSAL_REVISION_PLACEHOLDER = "revision_placeholder"
REFUSAL_REVISION_UNPARSEABLE = "revision_unparseable"
REFUSAL_PROJECT_MISSING = "project_missing"
REFUSAL_PROJECT_AMBIGUOUS = "project_ambiguous"
REFUSAL_PROJECT_MISMATCH = "project_mismatch"
REFUSAL_PROJECT_PLACEHOLDER = "project_placeholder"
REFUSAL_PROJECT_UNPARSEABLE = "project_unparseable"
REFUSAL_OBSERVATION_MISSING = "observation_missing"

# Placeholder vocabulary is deliberately conservative: these tokens carry no
# engineering revision/project meaning and can never establish compatibility.
_PLACEHOLDER_COMPACT = frozenset(
    {
        "NA", "N/A", "N.A.", "NIL", "NULL", "NONE", "NOTAPPLICABLE",
        "TBD", "TBC", "TBA", "UNKNOWN", "EKKI", "EKKITIL", "?",
        "??", "???",
    }
)
_REVISION_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/\-]{0,15}$")
_PROJECT_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/\-]{0,31}$")


@dataclass(frozen=True)
class NativeComparisonReport:
    """Counts and status of one deterministic V1 comparison pass."""

    status: str
    run_id: str
    version: str = NATIVE_DIMENSION_COMPARISON_VERSION
    index_digest: str | None = None
    comparison_input_digest: str | None = None
    visual_run_id: str | None = None
    pairs_considered: int = 0
    pairs_admitted: int = 0
    pairs_refused: int = 0
    pairs_suppressed_by_subject_anchor: int = 0
    subject_pages_covered: int = 0
    pair_selection: str = "all_pairs"
    equal_comparisons: int = 0
    different_comparisons: int = 0
    incompatible_comparisons: int = 0
    advisory_candidates: int = 0
    comparisons_inserted: int = 0
    comparisons_deduplicated: int = 0
    findings_inserted: int = 0
    findings_refreshed: int = 0
    duplicate_findings_avoided: int = 0
    refusal_counts: Mapping[str, int] | None = None
    refusal_examples: tuple[dict[str, Any], ...] = ()
    # Offline Core 1R additive accounting. `ocr_observations` counts the
    # geometry-corroborated OCR-assisted chains that entered this pass;
    # `ocr_assisted_comparisons` counts durable pair records that involved one;
    # `ocr_assisted_findings` counts operator-facing advisory candidates that
    # involved one. None of these is a confirmed native text reading.
    ocr_comparison_enabled: bool = False
    ocr_observations: int = 0
    ocr_assisted_comparisons: int = 0
    ocr_assisted_findings: int = 0
    # CORE 3A additive accounting. The cross-view pass is same-sheet and
    # type-level; it is not a second pipeline. `not_applicable` means no page in
    # the run had two independently identified closed-frame views.
    cross_view_status: str = "not_applicable"
    cross_view_version: str = CROSS_VIEW_COMPARISON_VERSION
    cross_view_reason: str | None = None
    cross_view_pages_considered: int = 0
    cross_view_pairs_considered: int = 0
    cross_view_pairs_admitted: int = 0
    cross_view_pairs_refused: int = 0
    cross_view_refusal_events: int = 0
    # CORE 3A-R units of counting. ``cross_view_pairs_*`` above historically
    # counts engineering property comparisons, not views or view pairs. These
    # additive fields make each unit explicit so UI/report copy cannot relabel a
    # comparison count as a view count.
    cross_view_distinct_views: int = 0
    cross_view_view_pairs_considered: int = 0
    cross_view_view_pairs_admitted: int = 0
    cross_view_property_comparisons_considered: int = 0
    cross_view_property_comparisons_admitted: int = 0
    #: Same-mark candidates the chain extractor quarantined but which could not
    #: be compared. Counted once per subject/property/limitation, never once per
    #: duplicated chain row. They produce no finding and leave coverage partial.
    cross_view_quarantined_candidates: int = 0
    cross_view_equal_comparisons: int = 0
    cross_view_different_comparisons: int = 0
    cross_view_incompatible_comparisons: int = 0
    cross_view_findings_inserted: int = 0
    cross_view_findings_refreshed: int = 0
    cross_view_refusal_counts: Mapping[str, int] | None = None
    cross_view_refusal_examples: tuple[dict[str, Any], ...] = ()
    duration_ms: float = 0.0
    reason: str | None = None

    @property
    def complete(self) -> bool:
        return self.status in (
            NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
            NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED,
        )

    @property
    def engineering_complete(self) -> bool:
        """Whether the comparison leaves engineering coverage complete.

        The comparison can *run* to completion while some candidate subjects
        were refused (missing/ambiguous/differing revision, project or current
        source) or while a relevant same-mark cross-view candidate was
        quarantined by the chain extractor. A refusal or quarantine is an
        explicit gap in coverage, not agreement, so it must not let the run
        present itself as fully analyzed.
        """
        return (
            self.complete
            and self.pairs_refused == 0
            and cross_view_engineering_gap(self) is None
            and self.cross_view_pairs_refused == 0
            and not int(self.cross_view_refusal_events or 0)
            and not int(self.cross_view_quarantined_candidates or 0)
        )

    @property
    def cross_view_limited(self) -> bool:
        return bool(
            cross_view_engineering_gap(self) is not None
            or self.cross_view_pairs_refused
            or self.cross_view_refusal_events
            or self.cross_view_quarantined_candidates
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "run_id": self.run_id,
            "version": self.version,
            "index_digest": self.index_digest,
            "comparison_input_digest": self.comparison_input_digest,
            "visual_run_id": self.visual_run_id,
            "pairs_considered": self.pairs_considered,
            "pairs_admitted": self.pairs_admitted,
            "pairs_refused": self.pairs_refused,
            "pairs_suppressed_by_subject_anchor": (
                self.pairs_suppressed_by_subject_anchor
            ),
            "subject_pages_covered": self.subject_pages_covered,
            "pair_selection": self.pair_selection,
            "equal_comparisons": self.equal_comparisons,
            "different_comparisons": self.different_comparisons,
            "incompatible_comparisons": self.incompatible_comparisons,
            "advisory_candidates": self.advisory_candidates,
            "comparisons_inserted": self.comparisons_inserted,
            "comparisons_deduplicated": self.comparisons_deduplicated,
            "findings_inserted": self.findings_inserted,
            "findings_refreshed": self.findings_refreshed,
            "duplicate_findings_avoided": self.duplicate_findings_avoided,
            "refusal_counts": dict(self.refusal_counts or {}),
            "refusal_examples": list(self.refusal_examples),
            "ocr_comparison_enabled": bool(self.ocr_comparison_enabled),
            "ocr_observations": int(self.ocr_observations),
            "ocr_assisted_comparisons": int(self.ocr_assisted_comparisons),
            "ocr_assisted_findings": int(self.ocr_assisted_findings),
            "cross_view_status": self.cross_view_status,
            "cross_view_version": self.cross_view_version,
            "cross_view_reason": self.cross_view_reason,
            "cross_view_pages_considered": int(self.cross_view_pages_considered),
            "cross_view_pairs_considered": int(self.cross_view_pairs_considered),
            "cross_view_pairs_admitted": int(self.cross_view_pairs_admitted),
            "cross_view_pairs_refused": int(self.cross_view_pairs_refused),
            "cross_view_refusal_events": int(self.cross_view_refusal_events),
            "cross_view_distinct_views": int(self.cross_view_distinct_views),
            "cross_view_view_pairs_considered": int(
                self.cross_view_view_pairs_considered
            ),
            "cross_view_view_pairs_admitted": int(
                self.cross_view_view_pairs_admitted
            ),
            "cross_view_property_comparisons_considered": int(
                self.cross_view_property_comparisons_considered
            ),
            "cross_view_property_comparisons_admitted": int(
                self.cross_view_property_comparisons_admitted
            ),
            "cross_view_quarantined_candidates": int(
                self.cross_view_quarantined_candidates
            ),
            "cross_view_limited": bool(self.cross_view_limited),
            "cross_view_equal_comparisons": int(self.cross_view_equal_comparisons),
            "cross_view_different_comparisons": int(
                self.cross_view_different_comparisons
            ),
            "cross_view_incompatible_comparisons": int(
                self.cross_view_incompatible_comparisons
            ),
            "cross_view_findings_inserted": int(self.cross_view_findings_inserted),
            "cross_view_findings_refreshed": int(self.cross_view_findings_refreshed),
            "cross_view_findings": int(
                self.cross_view_findings_inserted + self.cross_view_findings_refreshed
            ),
            "cross_view_refusal_counts": dict(self.cross_view_refusal_counts or {}),
            "cross_view_refusal_examples": list(self.cross_view_refusal_examples),
            "engineering_complete": bool(self.engineering_complete),
            "duration_ms": round(float(self.duration_ms), 3),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class _PageContext:
    page_uid: str
    page_index: int
    rel_path: str
    source_identifier: str | None
    revision: str | None
    revision_ambiguous: bool
    revision_problem: str | None
    project: str | None
    project_ambiguous: bool
    project_problem: str | None
    source_ok: bool
    identity_ok: bool

    def refusal_for_pair(self, other: "_PageContext") -> str | None:
        if not self.identity_ok or not other.identity_ok:
            return REFUSAL_IDENTITY
        if not self.source_ok or not other.source_ok:
            return REFUSAL_SOURCE
        if self.revision_ambiguous or other.revision_ambiguous:
            return REFUSAL_REVISION_AMBIGUOUS
        if self.revision_problem or other.revision_problem:
            return (
                REFUSAL_REVISION_PLACEHOLDER
                if "placeholder" in {
                    self.revision_problem, other.revision_problem,
                }
                else REFUSAL_REVISION_UNPARSEABLE
            )
        if self.revision is None or other.revision is None:
            return REFUSAL_REVISION_MISSING
        if self.revision != other.revision:
            return REFUSAL_REVISION_MISMATCH
        if self.project_ambiguous or other.project_ambiguous:
            return REFUSAL_PROJECT_AMBIGUOUS
        if self.project_problem or other.project_problem:
            return (
                REFUSAL_PROJECT_PLACEHOLDER
                if "placeholder" in {
                    self.project_problem, other.project_problem,
                }
                else REFUSAL_PROJECT_UNPARSEABLE
            )
        if self.project is None or other.project is None:
            return REFUSAL_PROJECT_MISSING
        if self.project != other.project:
            return REFUSAL_PROJECT_MISMATCH
        return None


def _compact_token(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "").strip()).upper()


def _revision_evidence(
    value: Any, *, method: str | None = None, label_text: str | None = None
) -> tuple[str | None, str | None]:
    """Classify one revision/issue value.

    Returns ``(normalized_value, problem)`` where ``problem`` is ``placeholder``
    or ``unparseable``. A bare numeric zero is only accepted when the field's own
    label is an explicit ``REV``/``REVISION`` token; otherwise the available
    evidence cannot distinguish a legitimate initial revision from a placeholder,
    so the pair fails closed. This preserves genuinely supported ``REV 0`` fields.
    """
    text = str(value or "").strip()
    if not text:
        return None, None
    compact = _compact_token(text)
    if compact in _PLACEHOLDER_COMPACT:
        return None, "placeholder"
    if not re.search(r"[A-Z0-9]", compact):
        return None, "placeholder"
    upper = text.upper()
    if compact == "0":
        label = str(label_text or "").upper()
        if "REV" in label or method == "titleblock_spatial_pattern":
            return upper, None
        return None, "placeholder"
    if not _REVISION_TOKEN_RE.fullmatch(upper):
        return None, "unparseable"
    return upper, None


def _project_evidence(
    value: Any, *, method: str | None = None, label_text: str | None = None
) -> tuple[str | None, str | None]:
    """Classify one project-number value (fail closed on placeholders)."""
    text = str(value or "").strip()
    if not text:
        return None, None
    compact = _compact_token(text)
    if compact in _PLACEHOLDER_COMPACT:
        return None, "placeholder"
    if not re.search(r"[A-Z0-9]", compact):
        return None, "placeholder"
    normalized = norm_identifier(text)
    if not normalized:
        return None, "placeholder"
    if re.fullmatch(r"0+", normalized):
        # A project identified only by zero is not a usable project number.
        return None, "placeholder"
    if not re.search(r"[0-9]", normalized):
        return None, "unparseable"
    if not _PROJECT_TOKEN_RE.fullmatch(normalized):
        return None, "unparseable"
    return normalized, None



def _pair_key(a: str, b: str) -> frozenset[str]:
    return frozenset((a, b))


def _contexts(db: Database, run_id: str) -> dict[str, _PageContext]:
    store = IndexStore(db)
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index,
               rf.rel_path, rf.sha256 AS run_file_sha256,
               p.sha256 AS page_sha256, p.extraction_status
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
        "FROM titleblock_fields WHERE run_id = ? "
        "ORDER BY page_uid, field_key, rowid",
        (run_id,),
    ):
        key = str(row["field_key"] or "")
        value = str(row["field_value"] or "").strip()
        if not value:
            continue
        fields_by_page.setdefault(str(row["page_uid"]), {}).setdefault(key, []).append(
            {
                "value": value,
                "method": str(row["method"] or ""),
                "label_text": str(row["label_text"] or ""),
            }
        )

    out: dict[str, _PageContext] = {}
    for row in rows:
        puid = str(row["page_uid"])
        identity_row = store.get_identity_for_page(run_id, puid)
        identity = dict(identity_row) if identity_row is not None else None
        fields = fields_by_page.get(puid, {})

        revision_values: set[str] = set()
        revision_problem: str | None = None
        for key in ("issue", "revision"):
            for item in fields.get(key, ()):
                normalized, problem = _revision_evidence(
                    item.get("value"),
                    method=item.get("method"),
                    label_text=item.get("label_text"),
                )
                if normalized:
                    revision_values.add(normalized)
                elif problem and revision_problem is None:
                    revision_problem = problem
        identity_revision_value = (
            identity.get("revision_issue") if identity else None
        )
        # ``drawing_identities.revision_issue`` is derived from the same title-block
        # fields. Re-validating it without the field's label would lose the
        # explicit ``REV`` evidence (notably a legitimate revision ``0``), so it is
        # only a fallback when the page has no issue/revision field at all.
        if identity_revision_value and not fields.get("issue") and not fields.get(
            "revision"
        ):
            identity_revision, identity_problem = _revision_evidence(
                identity_revision_value
            )
            if identity_revision:
                revision_values.add(identity_revision)
            elif identity_problem and revision_problem is None:
                revision_problem = identity_problem
        revision_ambiguous = len(revision_values) > 1
        revision = next(iter(revision_values)) if len(revision_values) == 1 else None

        project_values: set[str] = set()
        project_problem: str | None = None
        for item in fields.get("project_number", ()):
            normalized, problem = _project_evidence(
                item.get("value"),
                method=item.get("method"),
                label_text=item.get("label_text"),
            )
            if normalized:
                project_values.add(normalized)
            elif problem and project_problem is None:
                project_problem = problem
        project_ambiguous = len(project_values) > 1
        project = next(iter(project_values)) if len(project_values) == 1 else None

        page_sha = str(row["page_sha256"] or "")
        file_sha = str(row["run_file_sha256"] or "")
        page_index = int(row["page_index"] or 0)
        # A page_uid is content-derived. If either hash or the page index no
        # longer reproduces it, the persisted evidence is not the current source.
        source_ok = bool(
            page_sha
            and file_sha
            and page_sha == file_sha
            and make_page_uid(page_sha, page_index) == puid
            and str(row["extraction_status"] or "") == PAGE_EXTRACTED
        )
        agreement = str((identity or {}).get("agreement") or "")
        identity_ok = bool(
            identity
            and str(identity.get("full_identifier") or "").strip()
            and agreement not in ("disagree", "ambiguous", "conflict")
        )
        out[puid] = _PageContext(
            page_uid=puid,
            page_index=page_index,
            rel_path=str(row["rel_path"] or ""),
            source_identifier=(
                str(identity.get("full_identifier") or "").strip() or None
                if identity
                else None
            ),
            revision=revision,
            revision_ambiguous=revision_ambiguous,
            revision_problem=revision_problem,
            project=project,
            project_ambiguous=project_ambiguous,
            project_problem=project_problem,
            source_ok=source_ok,
            identity_ok=identity_ok,
        )
    return out


def _admitted_observations(
    db: Database,
    run_id: str,
    contexts: Mapping[str, _PageContext],
    *,
    include_ocr: bool,
) -> dict[str, DimensionObservation]:
    out: dict[str, DimensionObservation] = {}
    admitted_bases = {DIM_BASIS_NATIVE_TAGGED_CHAIN}
    if include_ocr:
        admitted_bases.add(DIM_BASIS_OCR_CORROBORATED_CHAIN)
    for puid, ctx in contexts.items():
        for observation in native_tagged_dimension_observations(
            db, run_id, puid, ctx.source_identifier, include_ocr=include_ocr
        ):
            if observation.basis not in admitted_bases:
                continue
            if observation.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN:
                # Fail closed: an OCR-assisted observation must still carry the
                # complete native geometric provenance and the exact element
                # correspondence. OCR confidence is never sufficient evidence.
                geometry = dict(observation.evidence_geometry or {})
                provenance = geometry.get("ocr_provenance")
                if (
                    geometry.get("evidence_origins") != ["ocr"]
                    or not isinstance(provenance, Mapping)
                    or not provenance.get("observation_id")
                    or not provenance.get("ocr_source_file_sha256")
                    or not provenance.get("ocr_render_id")
                ):
                    continue
            if observation.validation_status != VALID_OK:
                continue
            if observation.element_type != ELEMENT_TYPE_COLUMN:
                continue
            if observation.unit != "mm" or observation.unit_basis != UNIT_BASIS_PRINTED_MM:
                continue
            if observation.property_name not in _ALLOWED_PROPERTIES:
                continue
            if not str(observation.element_identifier or "").startswith(
                _TYPE_LEVEL_PREFIX
            ):
                continue
            if "explicit_element_mark" not in str(observation.matching_basis or ""):
                continue
            out[stable_hash(
                "v1-native-observation",
                observation.page_uid,
                observation.element_identifier,
                observation.property_name,
                observation.direction,
                observation.value,
                observation.unit,
                observation.unit_basis,
            )] = observation
    return out


def _edge_subjects(graph: Any) -> tuple[dict[tuple, set[frozenset[str]]], dict[tuple, dict]]:
    """Shared-mark edge evidence grouped by the type-level comparison subject."""

    by_subject: dict[tuple, set[frozenset[str]]] = {}
    edge_by_subject_pair: dict[tuple, dict] = {}
    for relationship in graph.relationships:
        if relationship.edge_type != EDGE_SHARED_ELEMENT_MARK:
            continue
        if not relationship.is_resolved:
            continue
        src = relationship.source_page_uid
        tgt = relationship.target_page_uid
        if not src or not tgt or src == tgt:
            continue
        evidence = relationship.evidence or {}
        if str(evidence.get("element_type") or "") != ELEMENT_TYPE_COLUMN:
            continue
        mark = str(evidence.get("element_mark") or "").strip()
        subject_identifier = str(evidence.get("subject_identifier") or "").strip()
        if not subject_identifier and mark:
            subject_identifier = f"{_TYPE_LEVEL_PREFIX}{mark}"
        if not subject_identifier:
            continue
        properties = evidence.get("properties")
        if not isinstance(properties, (list, tuple)):
            properties = ()
        for prop in properties:
            property_name = str(prop or "").strip()
            if property_name not in _ALLOWED_PROPERTIES:
                continue
            subject = (
                norm_identifier(subject_identifier),
                norm_identifier(property_name),
                _PROPERTY_DIRECTION[property_name],
            )
            pair = _pair_key(src, tgt)
            by_subject.setdefault(subject, set()).add(pair)
            edge_by_subject_pair[(subject, pair)] = {
                "edge_key": relationship.edge_key,
                "edge_basis": relationship.basis,
                "element_mark": mark,
                "properties": list(properties),
                "evidence": dict(evidence),
            }
    return by_subject, edge_by_subject_pair


def _comparison_anchor(observation: DimensionObservation | None) -> Mapping[str, Any] | None:
    if observation is None:
        return None
    return {
        "page_uid": observation.page_uid,
        "source_identifier": observation.source_identifier,
        "raw_value": observation.raw_value,
        "value": observation.value,
        "unit": observation.unit,
        "family": observation.family,
        "direction": observation.direction,
        "element_identifier": observation.element_identifier,
        "property_name": observation.property_name,
        "datum": observation.datum,
        "basis": observation.basis,
        "unit_basis": observation.unit_basis,
        "validation_status": observation.validation_status,
        "validation_note": observation.validation_note,
        "pdf_x": observation.pdf_x,
        "pdf_y": observation.pdf_y,
        "evidence_text": observation.evidence_text,
        "approximate": observation.basis == DIM_BASIS_MODEL_LOCALIZED,
        "element_type": observation.element_type,
        "matching_basis": observation.matching_basis,
        "evidence_geometry": (
            dict(observation.evidence_geometry)
            if observation.evidence_geometry
            else None
        ),
    }


def _comparison_type_for(observation: DimensionObservation | None) -> str | None:
    if observation is None:
        return None
    return (
        COMPARISON_TYPE_ELEVATION
        if observation.family == "level"
        else COMPARISON_TYPE_NUMERIC
    )


def _comparison_record(
    *,
    run_id: str,
    outcome: str,
    comparison_state: str,
    reason: str,
    source: DimensionObservation | None,
    target: DimensionObservation | None,
    delta: float | None = None,
    source_page_uid: str | None = None,
    target_page_uid: str | None = None,
    relationship: Mapping[str, Any] | None = None,
    source_context: _PageContext | None = None,
    target_context: _PageContext | None = None,
    subject_observations: Any | None = None,
    pair_selection: str = "all_pairs",
    view_evidence: Mapping[str, Any] | None = None,
) -> Mapping[str, Any]:
    """Mirror the existing durable comparison shape for cross-run dedupe.

    The key prefix and key inputs intentionally match the existing V2 durable
    comparison record: the *same* logical evidence pair has one comparison
    identity regardless of which V1/V2 path observed it. The payload additionally
    names the V1 pipeline, scope and correspondence basis so provenance is never
    confused.
    """

    src = _comparison_anchor(source)
    tgt = _comparison_anchor(target)
    src_page = source.page_uid if source else (source_page_uid or "")
    tgt_page = target.page_uid if target else (target_page_uid or "")
    ocr_sides = sorted(
        side
        for side, obs in (("source", source), ("target", target))
        if obs is not None and obs.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
    )
    ocr_involved = bool(ocr_sides)
    cross_view = bool(view_evidence)
    pipeline = (
        "v1_ocr_assisted"
        if ocr_involved
        else "v1_cross_view"
        if cross_view
        else "v1_native"
    )
    source_view_key = str((source.view_key if source else "") or "")
    target_view_key = str((target.view_key if target else "") or "")
    key_inputs = [
        "v2-comparison",
        SKILL_DIMENSION_CONSISTENCY_VERSION,
        outcome,
        src_page,
        tgt_page,
        (source.element_identifier if source else ""),
        (source.property_name if source else ""),
        (source.direction if source else ""),
        (round(float(source.value), 3) if source else ""),
        (source.unit if source else ""),
        (source.datum if source else ""),
        (round(float(source.pdf_x or 0), 2) if source else ""),
        (round(float(source.pdf_y or 0), 2) if source else ""),
        (target.page_uid if target else ""),
        (round(float(target.value), 3) if target else ""),
        (target.unit if target else ""),
        (target.datum if target else ""),
        (round(float(target.pdf_x or 0), 2) if target else ""),
        (round(float(target.pdf_y or 0), 2) if target else ""),
    ]
    if cross_view:
        # Only the new same-sheet claim carries view identity. Appending empty
        # view keys to every existing page-level claim would change its durable
        # comparison identity and break V1/V2 deduplication.
        key_inputs.extend([source_view_key, target_view_key])
    key = stable_hash(*key_inputs)
    relationship_payload = dict(relationship or {})
    if cross_view and not relationship_payload:
        relationship_payload = {
            "kind": "same_sheet_cross_view_explicit_element_mark",
            "page_uid": src_page,
            "source_view_key": source_view_key,
            "target_view_key": target_view_key,
            "correspondence_basis": CROSS_VIEW_CORRESPONDENCE,
        }
    return {
        "kind": "pair_comparison",
        "comparison_family": "dimension_consistency",
        "comparison_pipeline": pipeline,
        "pipeline": pipeline,
        "evidence_class": "ocr_geometry_corroborated" if ocr_involved else "verified",
        "provenance_class": (
            "deterministic_ocr_corroborated" if ocr_involved else "deterministic_native"
        ),
        "ocr_assisted": ocr_involved,
        "ocr_corroborated_sides": ocr_sides,
        "scope": CROSS_VIEW_SCOPE if cross_view else "type_level",
        "correspondence_basis": (
            CROSS_VIEW_CORRESPONDENCE
            if cross_view
            else "explicit_element_mark+shared_element_mark_edge"
        ),
        "comparison_method": "skill_dimension.compare_dimension_pairs",
        "native_dimension_comparison_version": NATIVE_DIMENSION_COMPARISON_VERSION,
        "cross_view": dict(view_evidence) if view_evidence else None,
        "comparison_key": key,
        "run_id": run_id,
        "source_page_uid": src_page or None,
        "target_page_uid": tgt_page or None,
        "source_view_key": source_view_key or None,
        "target_view_key": target_view_key or None,
        "skill_id": SKILL_DIMENSION_CONSISTENCY,
        "skill_version": SKILL_DIMENSION_CONSISTENCY_VERSION,
        "comparison_type": _comparison_type_for(source or target),
        "outcome": outcome,
        "comparison_state": comparison_state,
        "subject_key": stable_hash(
            "v2-dimension-subject",
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
            or "",
            (source.property_name if source else None)
            or (target.property_name if target else None)
            or "",
            (source.direction if source else None)
            or (target.direction if target else None)
            or "",
        ),
        "comparison_group": "|".join(
            filter(
                None,
                [
                    (source.element_identifier if source else None)
                    or (target.element_identifier if target else None),
                    (source.property_name if source else None)
                    or (target.property_name if target else None),
                ],
            )
        ),
        "element_type": (
            (source.element_type if source else None)
            or (target.element_type if target else None)
        ),
        "reason": reason,
        "element_identifier": (
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
        ),
        "property_name": (
            (source.property_name if source else None)
            or (target.property_name if target else None)
        ),
        "direction": (
            (source.direction if source else None)
            or (target.direction if target else None)
        ),
        "source": src,
        "target": tgt,
        "delta": round(float(delta), 6) if delta is not None else None,
        "evidence_authority": (
            "no_source_evidence"
            if source is None and target is None
            else "ai_supported_candidate"
            if (
                (source is not None and source.basis == DIM_BASIS_MODEL_LOCALIZED)
                or (target is not None and target.basis == DIM_BASIS_MODEL_LOCALIZED)
            )
            else "ocr_corroborated_candidate"
            if ocr_involved
            else "verified_native"
        ),
        "relationship": relationship_payload,
        # Every distinct supporting observation for the subject, even when the
        # bounded subject-anchor selection does not perform every pairwise
        # comparison. This preserves the evidence without multiplying duplicate
        # operator-facing questions.
        "subject_observations": [dict(item) for item in (subject_observations or [])],
        "pair_selection": pair_selection,
        "source_revision": source_context.revision if source_context else None,
        "target_revision": target_context.revision if target_context else None,
        "source_project": source_context.project if source_context else None,
        "target_project": target_context.project if target_context else None,
    }


def _comparison_state(value: str) -> str:
    return {
        DCMP_EQUAL: CSTATE_COMPARABLE_EQUAL,
        DCMP_DIFFERENT: CSTATE_COMPARABLE_DIFFERENT,
        DCMP_NOT_COMPARABLE: CSTATE_NOT_COMPARABLE,
    }.get(value, CSTATE_NOT_COMPARABLE)


def _ensure_visual_run(
    store: VisualStore,
    run_id: str,
    *,
    index_digest: str,
    input_digest: str,
) -> str:
    vrid = stable_hash(
        "v1-native-dimension-comparison-run",
        NATIVE_DIMENSION_COMPARISON_VERSION,
        run_id,
        index_digest,
        input_digest,
    )
    existing = store.get_visual_run(vrid)
    if existing:
        return vrid
    run_row = store.db.get_run(run_id)
    run = dict(run_row) if run_row is not None else {}
    store.create_visual_run(
        vrid,
        run_id,
        phase=NATIVE_DIMENSION_COMPARISON_PHASE,
        provider="deterministic",
        model=None,
        model_version=None,
        prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        visual_rule_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        engine_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        schema_version=SCHEMA_VERSION,
        visual_config=None,
        manifest_fingerprint=run.get("source_root_hash"),
        index_digest=index_digest,
        detection_id=None,
        authorized=True,
        is_live=False,
        budget=None,
        status="running",
        notes=(
            "V1 deterministic type-level dimension comparison over persisted "
            "native evidence; no provider call, no OCR and no visual job."
        ),
    )
    return vrid


def _persist_record(
    store: VisualStore,
    vrid: str,
    run_id: str,
    record: Mapping[str, Any],
) -> bool:
    outcome = str(record.get("outcome") or "")
    state = str(record.get("comparison_state") or _comparison_state(outcome))
    cmp = SimpleNamespace(
        outcome=outcome,
        confidence="high" if outcome == DCMP_EQUAL else "medium",
        explanation_is=str(record.get("reason") or ""),
        source_value=(
            (record.get("source") or {}).get("value")
            if isinstance(record.get("source"), Mapping)
            else None
        ),
        target_value=(
            (record.get("target") or {}).get("value")
            if isinstance(record.get("target"), Mapping)
            else None
        ),
        limitations_is="",
    )
    source = record.get("source") if isinstance(record.get("source"), Mapping) else None
    target = record.get("target") if isinstance(record.get("target"), Mapping) else None
    result = store.record_comparison_once(
        vrid,
        run_id,
        source_page_uid=record.get("source_page_uid"),
        target_page_uid=record.get("target_page_uid"),
        relationship_edge_id=None,
        both_sides_examined=bool(source and target),
        cmp=cmp,
        observation_id=None,
        comparison_kind=NATIVE_DIMENSION_COMPARISON_KIND,
        comparison_type=record.get("comparison_type"),
        deterministic_outcome=outcome,
        deterministic=dict(record),
        rule_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
        comparison_state=state,
        completeness={
            "attempted": True,
            "comparison_pipeline": record.get("pipeline") or "v1_native",
            "scope": record.get("scope") or "type_level",
            "correspondence_basis": (
                record.get("correspondence_basis")
                or "explicit_element_mark+shared_element_mark_edge"
            ),
            "cross_view": record.get("cross_view"),
            "source_view_key": record.get("source_view_key"),
            "target_view_key": record.get("target_view_key"),
            "ocr_assisted": bool(record.get("ocr_assisted")),
            "ocr_corroborated_sides": list(
                record.get("ocr_corroborated_sides") or ()
            ),
            "subject_key": record.get("subject_key"),
            "comparison_group": record.get("comparison_group"),
            "relationship": record.get("relationship"),
        },
        source_region={"evidence": source} if source else None,
        target_region={"evidence": target} if target else None,
        skill_id=SKILL_DIMENSION_CONSISTENCY,
        skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
    )
    return bool(result[1])


def _enrich_candidate(candidate: Any, record: Mapping[str, Any]) -> Any:
    ocr_assisted = bool(record.get("ocr_assisted"))
    cross_view = dict(record.get("cross_view") or {})
    cross_view_scope = bool(cross_view)
    comparison = dict(candidate.comparison or {})
    comparison.update(
        {
            "pipeline": record.get("pipeline") or "v1_native",
            "scope": CROSS_VIEW_SCOPE if cross_view_scope else "type_level",
            "element_type": ELEMENT_TYPE_COLUMN,
            "correspondence_basis": (
                CROSS_VIEW_CORRESPONDENCE
                if cross_view_scope
                else "explicit_element_mark+shared_element_mark_edge"
            ),
            "comparison_method": "skill_dimension.compare_dimension_pairs",
            "comparison_engine_version": NATIVE_DIMENSION_COMPARISON_VERSION,
            "native_dimension_comparison_version": (
                NATIVE_DIMENSION_COMPARISON_VERSION
            ),
            "cross_view_comparison_version": (
                CROSS_VIEW_COMPARISON_VERSION if cross_view_scope else None
            ),
            "cross_view": cross_view or None,
            "source_view_key": (
                (cross_view.get("source_view") or {}).get("view_key")
                if cross_view_scope
                else None
            ),
            "target_view_key": (
                (cross_view.get("target_view") or {}).get("view_key")
                if cross_view_scope
                else None
            ),
            "evidence_class": record.get("evidence_class") or "verified",
            "provenance_class": (
                record.get("provenance_class") or "deterministic_native"
            ),
            "ocr_assisted": ocr_assisted,
            "ocr_corroborated_sides": list(
                record.get("ocr_corroborated_sides") or ()
            ),
            "subject_observations": record.get("subject_observations"),
            "pair_selection": record.get("pair_selection", "subject_anchor"),
            "source_revision": record.get("source_revision"),
            "target_revision": record.get("target_revision"),
            "source_project": record.get("source_project"),
            "target_project": record.get("target_project"),
            "relationship": record.get("relationship"),
            "type_level_scope_note_is": (
                "Samanburður á skilgreindri gerð (t.d. S2) milli tveggja "
                "sjónarhorna á sömu teikningu, ekki einstakri steypu, súlu eða "
                "öðrum líkamlegum eintaki."
                if cross_view_scope
                else "Samanburður á skilgreindri gerð (t.d. S2) milli teikninga, "
                "ekki einstakri steypu, súlu eða öðrum líkamlegum eintaki."
            ),
            "source_value": (record.get("source") or {}).get("value"),
            "target_value": (record.get("target") or {}).get("value"),
            "source_unit": (record.get("source") or {}).get("unit"),
            "target_unit": (record.get("target") or {}).get("unit"),
            "source_raw_value": (record.get("source") or {}).get("raw_value"),
            "target_raw_value": (record.get("target") or {}).get("raw_value"),
        }
    )
    uncertainty = (
        f"{candidate.uncertainty_is} "
        + (
            "Annar samanburðarhliðanna er tala sem staðbundið OCR las; hún "
            "var studd óháðri frumtextarúmfræði, endum málsetningarlína, "
            "mælikvarða og skýrri einingu, en OCR-lesningin sjálf er vélræn og "
            "krefst yfirferðar. "
            if ocr_assisted
            else ""
        )
        + "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu; "
        "hann staðfestir ekki hönnunarvillu og er aðeins vísbending sem þarf "
        "verkfræðilega yfirferð."
    ).strip()
    if cross_view_scope:
        uncertainty = (
            f"{uncertainty} Samanburðurinn er innan sömu teikningar milli "
            "tveggja sjónarhorna sem voru hvort um sig staðfest með prentuðu "
            "fyrirsögn, skýrum mælikvarða og lokuðum ramma; hann er samt sem "
            "áður aðeins vísbending um gerðarstig og staðfestir ekki hönnunarvillu."
        )
    property_label = {
        "cross_section_width": "breidd",
        "cross_section_depth": "dýpt",
        "cross_section_area": "flatarmál",
    }.get(str(record.get("property_name") or ""), "")
    title_prefix = (
        f"Mögulegt ósamræmi í málsetningu ({property_label})"
        if property_label
        else "Mögulegt ósamræmi í málsetningu"
    )
    if cross_view_scope:
        source_view = dict(cross_view.get("source_view") or {})
        target_view = dict(cross_view.get("target_view") or {})
        source_heading = str(
            source_view.get("view_heading")
            or source_view.get("view_key")
            or "sjónarhorn 1"
        )
        target_heading = str(
            target_view.get("view_heading")
            or target_view.get("view_key")
            or "sjónarhorn 2"
        )
        element = str(record.get("element_identifier") or "tilgreind gerð")
        source_value = (record.get("source") or {}).get("value")
        target_value = (record.get("target") or {}).get("value")
        unit = (record.get("source") or {}).get("unit") or "mm"
        summary_is = (
            f"Mögulegt ósamræmi í {property_label or 'málsetningu'} fyrir "
            f"{element} milli sjónarhorna „{source_heading}“ og "
            f"„{target_heading}“ á sömu teikningu: {source_value} {unit} á "
            f"móti {target_value} {unit}."
        )
        detail_is = (
            f"Í sjónarhorninu „{source_heading}“ á sömu teikningu var "
            f"{element} {property_label or 'málsetning'} mæld {source_value} "
            f"{unit}. Í sjónarhorninu „{target_heading}“ var sama skýra "
            f"S-merkingin mæld {target_value} {unit}. Bæði sjónarhornin eru "
            "afmörkuð með lokuðum ramma, prentaðri fyrirsögn og sama skýra "
            "mælikvarða; sömu einingar og sama málsetningargrunnur gilda. "
            + (
                "Annar eða báðir hlutar byggja á staðbundinni OCR-greiningu sem "
                "hefur verið studd af óháðum native rúmfræðigögnum; OCR-confidence "
                "eitt sér veitir ekki aðgang. "
                if ocr_assisted
                else ""
            )
            + "Þetta er gerðarstigssamanburður, ekki staðfesting á einstakri "
            "steypu eða súlu."
        )
        reviewer_action_is = (
            "Opnaðu teikninguna, staðfestu að sjónarhornin tvö séu óháð og að "
            "S-merkingin vísi til sömu skilgreindu gerðar. Berðu síðan "
            "málsetninguna saman við hönnunargögn og aðrar viðeigandi teikningar."
        )
        return replace(
            candidate,
            title_is=(
                f"{title_prefix} milli sjónarhorna á sömu teikningu "
                + (
                    "(gerðarstig, OCR-studningur)"
                    if ocr_assisted
                    else "(gerðarstig)"
                )
            ),
            summary_is=summary_is,
            detail_is=detail_is,
            reviewer_action_is=reviewer_action_is,
            comparison=comparison,
            uncertainty_is=uncertainty,
        )
    return replace(
        candidate,
        title_is=(
            f"{title_prefix} milli teikninga (gerðarstig, OCR-studningur)"
            if ocr_assisted
            else f"{title_prefix} milli teikninga (gerðarstig)"
        ),
        comparison=comparison,
        uncertainty_is=uncertainty,
    )


def _cross_view_subject_observations(
    inputs: Any, subject: tuple[str, str, str]
) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    for observation in inputs.observations:
        if dimension_subject(observation) != subject:
            continue
        values.append(
            {
                "page_uid": observation.page_uid,
                "view_key": observation.view_key,
                "source_identifier": observation.source_identifier,
                "value": observation.value,
                "raw_value": observation.raw_value,
                "unit": observation.unit,
                "unit_basis": observation.unit_basis,
                "direction": observation.direction,
                "element_identifier": observation.element_identifier,
                "property_name": observation.property_name,
                "basis": observation.basis,
                "validation_status": observation.validation_status,
                "pdf_x": observation.pdf_x,
                "pdf_y": observation.pdf_y,
            }
        )
    values.sort(
        key=lambda item: (
            str(item.get("view_key") or ""),
            float(item.get("value") or 0.0),
        )
    )
    return values


def _run_cross_view_pass(
    db: Database,
    run_id: str,
    *,
    contexts: Mapping[str, _PageContext],
    include_ocr: bool,
    store: VisualStore,
    vrid: str,
) -> dict[str, Any]:
    """Run and persist the bounded same-sheet cross-view pass.

    The pass has its own counts and failure status, but it shares the same
    comparison container, comparison identity family, finding store and
    fingerprint lifecycle as the page-level pass. An error is reported as a
    coverage gap, never as a completed comparison.
    """

    source_identifier_by_page = {
        page_uid: context.source_identifier for page_uid, context in contexts.items()
    }
    try:
        inputs = build_cross_view_inputs(
            db,
            run_id,
            page_uids=tuple(contexts),
            source_identifier_by_page=source_identifier_by_page,
            include_ocr=include_ocr,
        )
        if not inputs.pages_considered:
            return {
                "status": "not_applicable",
                "reason": "no_page_with_two_identified_views",
                "pages_considered": 0,
                "pairs_considered": 0,
                "pairs_admitted": 0,
                "pairs_refused": 0,
                "refusal_events": 0,
                "refusal_counts": {},
                "refusal_examples": (),
                "equal": 0,
                "different": 0,
                "incompatible": 0,
                "comparisons_inserted": 0,
                "comparisons_deduplicated": 0,
                "findings_inserted": 0,
                "findings_refreshed": 0,
                "distinct_views": 0,
                "view_pairs_considered": 0,
                "view_pairs_admitted": 0,
                "quarantined_candidates": 0,
            }
        analysis = compare_cross_view(inputs)
        records: list[Mapping[str, Any]] = []
        conflicts: list[tuple[Any, Mapping[str, Any], Mapping[str, Any]]] = []

        for conflict in analysis.conflicts:
            source = conflict.source
            target = conflict.target
            evidence = analysis.evidence_for(source, target)
            if not evidence:
                continue
            subject = dimension_subject(source)
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic same-sheet cross-view comparison: the same "
                    "explicitly marked type/property/direction resolves to "
                    "different values in two independently identified views at "
                    "the same declared scale"
                ),
                source=source,
                target=target,
                delta=conflict.delta,
                source_context=contexts.get(source.page_uid),
                target_context=contexts.get(target.page_uid),
                subject_observations=_cross_view_subject_observations(
                    inputs, subject
                ),
                pair_selection="same_sheet_view_anchor",
                view_evidence=evidence,
            )
            records.append(record)
            conflicts.append((conflict, record, evidence))

        for a, b in analysis.equal_pairs:
            subject = dimension_subject(a)
            evidence = analysis.evidence_for(a, b)
            if not evidence:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic same-sheet cross-view comparison: the same "
                        "explicitly marked type/property/direction resolves to "
                        "equal values in two independently identified views"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=_cross_view_subject_observations(
                        inputs, subject
                    ),
                    pair_selection="same_sheet_view_anchor",
                    view_evidence=evidence,
                )
            )

        for a, b in analysis.incompatible_pairs:
            subject = dimension_subject(a)
            evidence = analysis.evidence_for(a, b)
            if not evidence:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic same-sheet cross-view comparison refused: "
                        "the two view-scoped readings are not compatible"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=_cross_view_subject_observations(
                        inputs, subject
                    ),
                    pair_selection="same_sheet_view_anchor",
                    view_evidence=evidence,
                )
            )

        inserted = deduplicated = 0
        for record in records:
            if _persist_record(store, vrid, run_id, record):
                inserted += 1
            else:
                deduplicated += 1

        findings_inserted = findings_refreshed = 0
        for conflict, record, evidence in conflicts:
            source = conflict.source
            context = contexts.get(source.page_uid)
            candidate = build_dimension_candidate(
                conflict,
                run_id=run_id,
                source_identifier=source.source_identifier,
                rel_path=context.rel_path if context else None,
                page_index=context.page_index if context else None,
                target_identifier=None,
                dedupe_index=None,
            )
            candidate = _enrich_candidate(candidate, record)
            candidate = replace(
                candidate,
                fingerprint=stable_hash(
                    "vfind-cross-view",
                    candidate.fingerprint,
                    str((evidence.get("source_view") or {}).get("view_key") or ""),
                    str((evidence.get("target_view") or {}).get("view_key") or ""),
                ),
            )
            _finding_id, is_new = store.upsert_visual_finding(
                vrid,
                run_id,
                fingerprint=candidate.fingerprint,
                category=candidate.category,
                confidence=candidate.confidence,
                severity=candidate.severity,
                title_is=candidate.title_is,
                summary_is=candidate.summary_is,
                detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison,
                observation_id=None,
                provider="deterministic",
                model=None,
                prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                duplicate_of_finding_id=None,
                duplicate_group_key=candidate.duplicate_group_key,
                skill_id=SKILL_DIMENSION_CONSISTENCY,
                skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            )
            if is_new:
                findings_inserted += 1
            else:
                findings_refreshed += 1

        refusal_events = sum(int(v) for v in inputs.refusal_counts.values())
        admitted = len(inputs.allowed_subject_pairs)
        refused_pairs = max(0, int(inputs.pairs_considered) - admitted)
        quarantined = int(inputs.quarantined_candidates)
        return {
            "status": "completed",
            "reason": (
                None
                if inputs.allowed_subject_pairs
                else "quarantined_cross_view_candidate"
                if quarantined
                else "no_admitted_same_sheet_view_pairs"
            ),
            "pages_considered": int(inputs.pages_considered),
            "pairs_considered": int(inputs.pairs_considered),
            "pairs_admitted": admitted,
            "pairs_refused": refused_pairs,
            "refusal_events": refusal_events,
            "refusal_counts": dict(inputs.refusal_counts),
            "refusal_examples": tuple(inputs.refusals),
            "equal": len(analysis.equal_pairs),
            "different": len(analysis.conflicts),
            "incompatible": len(analysis.incompatible_pairs),
            "comparisons_inserted": inserted,
            "comparisons_deduplicated": deduplicated,
            "findings_inserted": findings_inserted,
            "findings_refreshed": findings_refreshed,
            "distinct_views": int(inputs.distinct_views),
            "view_pairs_considered": int(inputs.view_pairs_considered),
            "view_pairs_admitted": len(inputs.allowed_pairs),
            "quarantined_candidates": quarantined,
        }
    except Exception as exc:  # fail closed; never claim coverage
        return {
            "status": "failed",
            "reason": f"{type(exc).__name__}: {exc}",
            "pages_considered": 0,
            "pairs_considered": 0,
            "pairs_admitted": 0,
            "pairs_refused": 0,
            "refusal_events": 0,
            "refusal_counts": {},
            "refusal_examples": (),
            "equal": 0,
            "different": 0,
            "incompatible": 0,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
            "distinct_views": 0,
            "view_pairs_considered": 0,
            "view_pairs_admitted": 0,
            "quarantined_candidates": 0,
        }


def latest_native_dimension_comparison(
    db: Database, run_id: str
) -> Mapping[str, Any] | None:
    """Latest persisted Stage 4B-2 pass report for the review contract."""

    try:
        row = db.conn.execute(
            "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
            "ORDER BY event_id DESC LIMIT 1",
            (run_id, NATIVE_DIMENSION_COMPARISON_EVENT_KIND),
        ).fetchone()
    except Exception:
        return None
    if not row or not row["detail"]:
        return None
    try:
        import json

        payload = json.loads(row["detail"])
    except Exception:
        return None
    return payload if isinstance(payload, Mapping) else None


def _record_event(db: Database, run_id: str, report: NativeComparisonReport) -> None:
    import json

    try:
        db.add_event(
            run_id,
            NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
            json.dumps(report.to_dict(), sort_keys=True, ensure_ascii=False),
        )
    except Exception:
        # The comparison report is still returned; a missing event makes the
        # caller's coverage conservative, never more complete.
        pass


def _empty_report(
    run_id: str,
    status: str,
    *,
    reason: str | None = None,
    started: float | None = None,
) -> NativeComparisonReport:
    return NativeComparisonReport(
        status=status,
        run_id=run_id,
        reason=reason,
        duration_ms=((time.perf_counter() - started) * 1000.0) if started else 0.0,
    )


def run_native_dimension_comparison(
    db: Database,
    run_id: str,
    *,
    config: Any | None = None,
    index_store: IndexStore | None = None,
    graph: Any | None = None,
    include_ocr: bool | None = None,
) -> NativeComparisonReport:
    """Run the deterministic V1 type-level comparison for one indexed run.

    The function is idempotent: comparison rows are keyed by the existing
    durable comparison identity and findings by their existing fingerprint, so a
    resumed detection pass or a later V2 comparison does not create a duplicate
    operator-facing issue.

    ``ocr_engineering_comparison_enabled`` (Offline Core 1R qualification mode)
    may enable this pass without the Stage 4B-2 native flag and admits only
    geometry-corroborated OCR-assisted chains in addition to native chains.
    """

    started = time.perf_counter()
    native_enabled = bool(
        config is not None
        and getattr(config, "native_dimension_comparison_enabled", False)
    )
    ocr_enabled = bool(
        config is not None
        and getattr(config, "ocr_engineering_comparison_enabled", False)
    )
    if config is None or not (native_enabled or ocr_enabled):
        return _empty_report(
            run_id, NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED, started=started
        )
    if include_ocr is None:
        include_ocr = ocr_enabled

    store_index = index_store or IndexStore(db)
    meta_row = store_index.get_index_meta(run_id)
    meta = dict(meta_row) if meta_row is not None else None
    if not meta or str(meta.get("status") or "") != "completed":
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE,
            reason="index_not_completed",
            started=started,
        )
        report = replace(report, index_digest=(meta or {}).get("digest"))
        _record_event(db, run_id, report)
        return report

    index_digest = str(meta.get("digest") or "").strip()
    if not index_digest:
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE,
            reason="index_digest_missing",
            started=started,
        )
        _record_event(db, run_id, report)
        return report

    # A completed status alone does not make an index current evidence. The index
    # rule version controls the persisted derivation; an incompatible old index
    # (for example a legacy ``0.0.0`` marker) must be re-indexed before its rows
    # can qualify as current comparison evidence. A genuinely current index stays
    # reusable with no cache change.
    index_rule_version = str(meta.get("rule_version") or "").strip()
    if index_rule_version != INDEX_RULE_VERSION:
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE,
            reason=(
                "index_rule_version_incompatible:"
                f"{index_rule_version or 'missing'}!={INDEX_RULE_VERSION}"
            ),
            started=started,
        )
        report = replace(report, index_digest=index_digest)
        _record_event(db, run_id, report)
        return report

    vrid: str | None = None
    try:
        # A current index rule version and an unchanged source PDF hash do not
        # make derived engineering evidence current. Any chain/OCR annotation
        # produced under an older admission interpretation must be re-derived
        # (or explicitly left stale) before this run may claim a comparison.
        stale_evidence_pages = store_index.evidence_revalidation_pages(run_id)
        if stale_evidence_pages:
            report = _empty_report(
                run_id,
                NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE,
                reason=(
                    "engineering_evidence_version_incompatible:"
                    f"{len(stale_evidence_pages)}_page(s)_require_revalidation"
                ),
                started=started,
            )
            report = replace(report, index_digest=index_digest)
            _record_event(db, run_id, report)
            return report
        contexts = _contexts(db, run_id)
        observations = _admitted_observations(
            db, run_id, contexts, include_ocr=bool(include_ocr)
        )
        ocr_observations = sum(
            1
            for observation in observations.values()
            if observation.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
        )
        if graph is None:
            graph = build_cross_drawing_graph(db, run_id)
        subjects, edge_by_subject_pair = _edge_subjects(graph)
        input_digest = stable_hash(
            "v1-native-dimension-comparison-input",
            NATIVE_DIMENSION_COMPARISON_VERSION,
            index_digest,
            # Revision/project/source comparability is part of the input
            # identity: a changed revision must create a new comparison
            # container and make older, unreconfirmed findings stale.
            tuple(
                sorted(
                    (
                        ctx.page_uid,
                        ctx.revision or "",
                        ctx.revision_ambiguous,
                        ctx.project or "",
                        ctx.project_ambiguous,
                        ctx.source_ok,
                        ctx.identity_ok,
                    )
                    for ctx in contexts.values()
                )
            ),
            tuple(
                sorted(
                    (
                        o.page_uid,
                        o.element_identifier,
                        o.property_name,
                        o.direction,
                        round(float(o.value), 6),
                        o.unit,
                        o.unit_basis,
                    )
                    for o in observations.values()
                )
            ),
            tuple(
                sorted(
                    (
                        subject,
                        tuple(sorted(tuple(sorted(p)) for p in pairs)),
                    )
                    for subject, pairs in subjects.items()
                )
            ),
        )
        vrid = _ensure_visual_run(
            VisualStore(db), run_id, index_digest=index_digest, input_digest=input_digest
        )

        observation_subjects = {
            oid: dimension_subject(o) for oid, o in observations.items()
        }
        obs_by_page_subject: dict[tuple[str, tuple], DimensionObservation] = {
            (o.page_uid, observation_subjects[oid]): o
            for oid, o in observations.items()
        }
        observations_by_subject: dict[tuple, list[dict[str, Any]]] = {}
        for oid, observation in observations.items():
            observations_by_subject.setdefault(
                observation_subjects[oid], []
            ).append(
                {
                    "page_uid": observation.page_uid,
                    "source_identifier": observation.source_identifier,
                    "value": observation.value,
                    "raw_value": observation.raw_value,
                    "unit": observation.unit,
                    "unit_basis": observation.unit_basis,
                    "direction": observation.direction,
                    "element_identifier": observation.element_identifier,
                    "property_name": observation.property_name,
                    "basis": observation.basis,
                    "validation_status": observation.validation_status,
                    "pdf_x": observation.pdf_x,
                    "pdf_y": observation.pdf_y,
                }
            )
        for values in observations_by_subject.values():
            values.sort(
                key=lambda item: (
                    str(item.get("page_uid") or ""),
                    float(item.get("value") or 0.0),
                )
            )

        admitted_pairs: set[frozenset[str]] = set()
        admitted_keys: set[tuple[tuple, frozenset[str]]] = set()
        admitted_by_subject: dict[tuple, set[frozenset[str]]] = {}
        refusal_reason: dict[tuple[tuple, frozenset[str]], str] = {}
        refusal_examples: list[dict[str, Any]] = []
        refusal_counts: dict[str, int] = {}
        pairs_considered = 0
        for subject, pairs in sorted(subjects.items(), key=lambda item: repr(item[0])):
            for pair in sorted(pairs, key=lambda p: tuple(sorted(p))):
                pairs_considered += 1
                pages = tuple(sorted(pair))
                left = contexts.get(pages[0])
                right = contexts.get(pages[1])
                if left is None or right is None:
                    reason = REFUSAL_IDENTITY
                elif (
                    (left.page_uid, subject) not in obs_by_page_subject
                    or (right.page_uid, subject) not in obs_by_page_subject
                ):
                    reason = REFUSAL_OBSERVATION_MISSING
                else:
                    reason = left.refusal_for_pair(right)
                key = (subject, pair)
                if reason is None:
                    admitted_pairs.add(pair)
                    admitted_keys.add(key)
                    admitted_by_subject.setdefault(subject, set()).add(pair)
                else:
                    refusal_reason[key] = reason
                    refusal_counts[reason] = refusal_counts.get(reason, 0) + 1
                    if len(refusal_examples) < 10:
                        refusal_examples.append(
                            {
                                "reason": reason,
                                "subject": {
                                    "element": subject[0],
                                    "property": subject[1],
                                    "direction": subject[2],
                                },
                                "source_page_uid": pages[0],
                                "target_page_uid": pages[1],
                                "source_identifier": (
                                    left.source_identifier if left else None
                                ),
                                "target_identifier": (
                                    right.source_identifier if right else None
                                ),
                            }
                        )

        # Shared-mark reconciliation creates a complete pair graph per mark, so a
        # mark present on P pages yields P(P-1)/2 candidate pairs. Pairwise
        # comparison is redundant for the scalar engineering question "do all
        # pages agree?": if every page agrees with one deterministic anchor page,
        # all values agree; any page that differs from the anchor is reported.
        # The bound is therefore O(P) comparisons per subject while every distinct
        # observation remains in the finding payload. Refusals are still evaluated
        # for all candidate pairs above and are never hidden by this selection.
        bounded_pairs: set[frozenset[str]] = set()
        bounded_keys: set[tuple[tuple, frozenset[str]]] = set()
        pairs_suppressed = 0
        covered_pages: set[str] = set()
        for subject, pairs in admitted_by_subject.items():
            pages = sorted({page for pair in pairs for page in pair})
            if not pages:
                continue
            anchor = pages[0]
            covered_pages.update(pages)
            for pair in pairs:
                if anchor in pair:
                    bounded_pairs.add(pair)
                    bounded_keys.add((subject, pair))
                else:
                    pairs_suppressed += 1
        pair_selection = "subject_anchor" if pairs_suppressed else "all_pairs"
        if pairs_suppressed:
            admitted_pairs = bounded_pairs
            admitted_keys = bounded_keys

        # Only subjects with an admitted shared-mark candidate can ever be
        # compared. Restricting the comparator input keeps the work bounded by
        # persisted shared subjects instead of every extracted dimension.
        candidate_subjects = set(subjects)
        comparison_observations = tuple(
            observation
            for observation in observations.values()
            if dimension_subject(observation) in candidate_subjects
        )
        analysis = compare_dimension_pairs(
            comparison_observations, connected_pairs=admitted_pairs
        )

        def allowed(source: DimensionObservation, target: DimensionObservation) -> bool:
            pair = _pair_key(source.page_uid, target.page_uid)
            subject = dimension_subject(source)
            return (subject, pair) in admitted_keys

        records: list[Mapping[str, Any]] = []
        conflicts: list[tuple[Any, Mapping[str, Any]]] = []
        for conflict in analysis.conflicts:
            if not allowed(conflict.source, conflict.target):
                continue
            pair = _pair_key(conflict.source.page_uid, conflict.target.page_uid)
            subject = dimension_subject(conflict.source)
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic type-level comparison: the same explicitly "
                    "marked element/property/direction resolves to different "
                    "values under a compatible unit basis"
                ),
                source=conflict.source,
                target=conflict.target,
                delta=conflict.delta,
                relationship=edge_by_subject_pair.get((subject, pair)),
                source_context=contexts.get(conflict.source.page_uid),
                target_context=contexts.get(conflict.target.page_uid),
                subject_observations=observations_by_subject.get(subject),
                pair_selection=pair_selection,
            )
            records.append(record)
            conflicts.append((conflict, record))

        equal_pairs: list[tuple[DimensionObservation, DimensionObservation]] = []
        for a, b in analysis.equal_pairs:
            if not allowed(a, b):
                continue
            pair = _pair_key(a.page_uid, b.page_uid)
            subject = dimension_subject(a)
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic type-level comparison: the same explicitly "
                        "marked element/property/direction resolves to equal values "
                        "under a compatible unit basis"
                    ),
                    source=a,
                    target=b,
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                )
            )
            equal_pairs.append((a, b))

        incompatible_pairs: list[tuple[DimensionObservation, DimensionObservation]] = []
        for a, b in analysis.incompatible_pairs:
            if not allowed(a, b):
                continue
            pair = _pair_key(a.page_uid, b.page_uid)
            subject = dimension_subject(a)
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic comparison refused: the two observations "
                        "are not compatible for a supported comparison"
                    ),
                    source=a,
                    target=b,
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                )
            )
            incompatible_pairs.append((a, b))

        # Refused pairs with an actual shared-mark candidate are persisted as
        # performed-but-not-comparable. Truly unrelated pairs are only counted,
        # never presented as an examined comparison.
        for (subject, pair), reason in sorted(
            refusal_reason.items(), key=lambda item: (repr(item[0][0]), tuple(sorted(item[0][1])))
        ):
            pages = tuple(sorted(pair))
            source = obs_by_page_subject.get((pages[0], subject))
            target = obs_by_page_subject.get((pages[1], subject))
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=f"refused:{reason}",
                    source=source,
                    target=target,
                    source_page_uid=pages[0],
                    target_page_uid=pages[1],
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    source_context=contexts.get(pages[0]),
                    target_context=contexts.get(pages[1]),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                )
            )

        store = VisualStore(db)
        inserted = deduplicated = 0
        for record in records:
            if _persist_record(store, vrid, run_id, record):
                inserted += 1
            else:
                deduplicated += 1

        findings_inserted = findings_refreshed = 0
        for conflict, record in conflicts:
            source = conflict.source
            target = conflict.target
            candidate = build_dimension_candidate(
                conflict,
                run_id=run_id,
                source_identifier=source.source_identifier,
                rel_path=(
                    contexts.get(source.page_uid).rel_path
                    if contexts.get(source.page_uid)
                    else None
                ),
                page_index=(
                    contexts.get(source.page_uid).page_index
                    if contexts.get(source.page_uid)
                    else None
                ),
                # `build_dimension_candidate` already includes the target's own
                # identifier; passing it again would duplicate it.
                target_identifier=None,
                dedupe_index=None,
            )
            candidate = _enrich_candidate(candidate, record)
            _finding_id, is_new = store.upsert_visual_finding(
                vrid,
                run_id,
                fingerprint=candidate.fingerprint,
                category=candidate.category,
                confidence=candidate.confidence,
                severity=candidate.severity,
                title_is=candidate.title_is,
                summary_is=candidate.summary_is,
                detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison,
                observation_id=None,
                provider="deterministic",
                model=None,
                prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                duplicate_of_finding_id=None,
                duplicate_group_key=candidate.duplicate_group_key,
                skill_id=SKILL_DIMENSION_CONSISTENCY,
                skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            )
            if is_new:
                findings_inserted += 1
            else:
                findings_refreshed += 1

        cross = _run_cross_view_pass(
            db,
            run_id,
            contexts=contexts,
            include_ocr=bool(include_ocr),
            store=store,
            vrid=vrid,
        )
        inserted += int(cross.get("comparisons_inserted") or 0)
        deduplicated += int(cross.get("comparisons_deduplicated") or 0)
        findings_inserted += int(cross.get("findings_inserted") or 0)
        findings_refreshed += int(cross.get("findings_refreshed") or 0)

        try:
            store.set_visual_run_status(vrid, VIS_STATUS_COMPLETED, completed=True)
        except Exception:
            # The comparison rows/findings remain durable; a status-write
            # failure must not be converted into a claimed completed container.
            pass

        ocr_assisted_comparisons = sum(
            1 for record in records if bool(record.get("ocr_assisted"))
        )
        ocr_assisted_findings = sum(
            1
            for _conflict, record in conflicts
            if bool(record.get("ocr_assisted"))
        )
        report = NativeComparisonReport(
            status=NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
            run_id=run_id,
            index_digest=index_digest,
            comparison_input_digest=input_digest,
            visual_run_id=vrid,
            ocr_comparison_enabled=bool(include_ocr),
            ocr_observations=ocr_observations,
            ocr_assisted_comparisons=ocr_assisted_comparisons,
            ocr_assisted_findings=ocr_assisted_findings,
            pairs_considered=pairs_considered,
            pairs_admitted=len(admitted_keys),
            pairs_refused=len(refusal_reason),
            pairs_suppressed_by_subject_anchor=pairs_suppressed,
            subject_pages_covered=len(covered_pages),
            pair_selection=pair_selection,
            equal_comparisons=len(equal_pairs),
            different_comparisons=len(conflicts),
            incompatible_comparisons=len(incompatible_pairs),
            advisory_candidates=len(conflicts),
            comparisons_inserted=inserted,
            comparisons_deduplicated=deduplicated,
            findings_inserted=findings_inserted,
            findings_refreshed=findings_refreshed,
            duplicate_findings_avoided=findings_refreshed,
            refusal_counts=refusal_counts,
            refusal_examples=tuple(refusal_examples),
            cross_view_status=str(cross.get("status") or "not_applicable"),
            cross_view_reason=cross.get("reason"),
            cross_view_pages_considered=int(
                cross.get("pages_considered") or 0
            ),
            cross_view_pairs_considered=int(
                cross.get("pairs_considered") or 0
            ),
            cross_view_pairs_admitted=int(cross.get("pairs_admitted") or 0),
            cross_view_pairs_refused=int(cross.get("pairs_refused") or 0),
            cross_view_refusal_events=int(cross.get("refusal_events") or 0),
            cross_view_equal_comparisons=int(cross.get("equal") or 0),
            cross_view_different_comparisons=int(cross.get("different") or 0),
            cross_view_incompatible_comparisons=int(
                cross.get("incompatible") or 0
            ),
            cross_view_findings_inserted=int(
                cross.get("findings_inserted") or 0
            ),
            cross_view_findings_refreshed=int(
                cross.get("findings_refreshed") or 0
            ),
            cross_view_refusal_counts=dict(cross.get("refusal_counts") or {}),
            cross_view_refusal_examples=tuple(
                cross.get("refusal_examples") or ()
            ),
            cross_view_distinct_views=int(cross.get("distinct_views") or 0),
            cross_view_view_pairs_considered=int(
                cross.get("view_pairs_considered") or 0
            ),
            cross_view_view_pairs_admitted=int(
                cross.get("view_pairs_admitted") or 0
            ),
            cross_view_property_comparisons_considered=int(
                cross.get("pairs_considered") or 0
            ),
            cross_view_property_comparisons_admitted=int(
                cross.get("pairs_admitted") or 0
            ),
            cross_view_quarantined_candidates=int(
                cross.get("quarantined_candidates") or 0
            ),
            duration_ms=(time.perf_counter() - started) * 1000.0,
        )
        _record_event(db, run_id, report)
        return report
    except Exception as exc:  # fail closed; never report a completed check
        if vrid:
            try:
                VisualStore(db).set_visual_run_status(vrid, VIS_STATUS_FAILED)
            except Exception:
                pass
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_FAILED,
            reason=f"{type(exc).__name__}: {exc}",
            started=started,
        )
        report = replace(report, index_digest=index_digest)
        _record_event(db, run_id, report)
        return report


__all__ = [
    "NATIVE_DIMENSION_COMPARISON_VERSION",
    "NATIVE_DIMENSION_COMPARISON_PHASE",
    "NATIVE_DIMENSION_COMPARISON_KIND",
    "NATIVE_DIMENSION_COMPARISON_EVENT_KIND",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED",
    "NATIVE_DIMENSION_COMPARISON_STATUS_FAILED",
    "CROSS_VIEW_STATUS_COMPLETED",
    "CROSS_VIEW_STATUS_NOT_APPLICABLE",
    "cross_view_engineering_gap",
    "NativeComparisonReport",
    "run_native_dimension_comparison",
    "latest_native_dimension_comparison",
]
