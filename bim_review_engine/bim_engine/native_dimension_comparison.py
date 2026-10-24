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

import time
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any, Mapping

from .constants import (
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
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
from .visual_store import VisualStore

#: Behavioural version of this V1 integration. A change to the admitted
#: correspondence, revision rule or persisted payload requires a new version.
NATIVE_DIMENSION_COMPARISON_VERSION = "1.0.0"

# Container/event vocabulary lives with the integration module so the frozen
# historical Phase 5H `constants.py` artifact is not rewritten by this slice.
NATIVE_DIMENSION_COMPARISON_PHASE = "v1_native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_KIND = "v1_native_dimension_consistency"
NATIVE_DIMENSION_COMPARISON_EVENT_KIND = "native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED = "disabled"
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE = (
    "deferred_index_incomplete"
)
NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED = "completed"
NATIVE_DIMENSION_COMPARISON_STATUS_FAILED = "failed"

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
REFUSAL_PROJECT_MISSING = "project_missing"
REFUSAL_PROJECT_AMBIGUOUS = "project_ambiguous"
REFUSAL_PROJECT_MISMATCH = "project_mismatch"
REFUSAL_OBSERVATION_MISSING = "observation_missing"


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
        source). A refusal is an explicit gap in coverage, not agreement, so it
        must not let the run present itself as fully analyzed.
        """
        return self.complete and self.pairs_refused == 0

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
    project: str | None
    project_ambiguous: bool
    source_ok: bool
    identity_ok: bool

    def refusal_for_pair(self, other: "_PageContext") -> str | None:
        if not self.identity_ok or not other.identity_ok:
            return REFUSAL_IDENTITY
        if not self.source_ok or not other.source_ok:
            return REFUSAL_SOURCE
        if self.revision_ambiguous or other.revision_ambiguous:
            return REFUSAL_REVISION_AMBIGUOUS
        if self.revision is None or other.revision is None:
            return REFUSAL_REVISION_MISSING
        if self.revision != other.revision:
            return REFUSAL_REVISION_MISMATCH
        if self.project_ambiguous or other.project_ambiguous:
            return REFUSAL_PROJECT_AMBIGUOUS
        if self.project is None or other.project is None:
            return REFUSAL_PROJECT_MISSING
        if self.project != other.project:
            return REFUSAL_PROJECT_MISMATCH
        return None


def _normalized_revision(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    return text or None


def _normalized_project(value: Any) -> str | None:
    if value is None:
        return None
    text = norm_identifier(str(value))
    return text or None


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
    fields_by_page: dict[str, dict[str, list[str]]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, field_key, field_value FROM titleblock_fields "
        "WHERE run_id = ? ORDER BY page_uid, field_key, rowid",
        (run_id,),
    ):
        key = str(row["field_key"] or "")
        value = str(row["field_value"] or "").strip()
        if not value:
            continue
        fields_by_page.setdefault(str(row["page_uid"]), {}).setdefault(key, []).append(
            value
        )

    out: dict[str, _PageContext] = {}
    for row in rows:
        puid = str(row["page_uid"])
        identity_row = store.get_identity_for_page(run_id, puid)
        identity = dict(identity_row) if identity_row is not None else None
        fields = fields_by_page.get(puid, {})

        revision_values = {
            value
            for key in ("issue", "revision")
            for value in (_normalized_revision(v) for v in fields.get(key, ()))
            if value
        }
        identity_revision = _normalized_revision(
            identity.get("revision_issue") if identity else None
        )
        if identity_revision:
            revision_values.add(identity_revision)
        revision_ambiguous = len(revision_values) > 1
        revision = next(iter(revision_values)) if len(revision_values) == 1 else None

        project_values = {
            value
            for value in (
                _normalized_project(v) for v in fields.get("project_number", ())
            )
            if value
        }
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
            project=project,
            project_ambiguous=project_ambiguous,
            source_ok=source_ok,
            identity_ok=identity_ok,
        )
    return out


def _admitted_observations(
    db: Database, run_id: str, contexts: Mapping[str, _PageContext]
) -> dict[str, DimensionObservation]:
    out: dict[str, DimensionObservation] = {}
    for puid, ctx in contexts.items():
        for observation in native_tagged_dimension_observations(
            db, run_id, puid, ctx.source_identifier
        ):
            if observation.basis != DIM_BASIS_NATIVE_TAGGED_CHAIN:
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
    key = stable_hash(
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
    )
    return {
        "kind": "pair_comparison",
        "comparison_family": "dimension_consistency",
        "comparison_pipeline": "v1_native",
        "scope": "type_level",
        "correspondence_basis": "explicit_element_mark+shared_element_mark_edge",
        "comparison_method": "skill_dimension.compare_dimension_pairs",
        "native_dimension_comparison_version": NATIVE_DIMENSION_COMPARISON_VERSION,
        "comparison_key": key,
        "run_id": run_id,
        "source_page_uid": src_page or None,
        "target_page_uid": tgt_page or None,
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
            else "verified_native"
        ),
        "relationship": dict(relationship or {}),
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
            "comparison_pipeline": "v1_native",
            "scope": "type_level",
            "correspondence_basis": "explicit_element_mark+shared_element_mark_edge",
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
    comparison = dict(candidate.comparison or {})
    comparison.update(
        {
            "pipeline": "v1_native",
            "scope": "type_level",
            "element_type": ELEMENT_TYPE_COLUMN,
            "correspondence_basis": (
                "explicit_element_mark+shared_element_mark_edge"
            ),
            "comparison_method": "skill_dimension.compare_dimension_pairs",
            "comparison_engine_version": NATIVE_DIMENSION_COMPARISON_VERSION,
            "source_revision": record.get("source_revision"),
            "target_revision": record.get("target_revision"),
            "source_project": record.get("source_project"),
            "target_project": record.get("target_project"),
            "relationship": record.get("relationship"),
            "type_level_scope_note_is": (
                "Samanburður á skilgreindri gerð (t.d. S2) milli teikninga, "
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
        "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu; "
        "hann staðfestir ekki hönnunarvillu og er aðeins vísbending sem þarf "
        "verkfræðilega yfirferð."
    ).strip()
    return replace(
        candidate,
        title_is=(
            "Mögulegt ósamræmi í málsetningu milli teikninga (gerðarstig)"
        ),
        comparison=comparison,
        uncertainty_is=uncertainty,
    )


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
) -> NativeComparisonReport:
    """Run the deterministic V1 type-level comparison for one indexed run.

    The function is idempotent: comparison rows are keyed by the existing
    durable comparison identity and findings by their existing fingerprint, so a
    resumed detection pass or a later V2 comparison does not create a duplicate
    operator-facing issue.
    """

    started = time.perf_counter()
    if config is None or not bool(
        getattr(config, "native_dimension_comparison_enabled", False)
    ):
        return _empty_report(
            run_id, NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED, started=started
        )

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

    vrid: str | None = None
    try:
        contexts = _contexts(db, run_id)
        observations = _admitted_observations(db, run_id, contexts)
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

        admitted_pairs: set[frozenset[str]] = set()
        admitted_keys: set[tuple[tuple, frozenset[str]]] = set()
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

        try:
            store.set_visual_run_status(vrid, VIS_STATUS_COMPLETED, completed=True)
        except Exception:
            # The comparison rows/findings remain durable; a status-write
            # failure must not be converted into a claimed completed container.
            pass

        report = NativeComparisonReport(
            status=NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
            run_id=run_id,
            index_digest=index_digest,
            comparison_input_digest=input_digest,
            visual_run_id=vrid,
            pairs_considered=pairs_considered,
            pairs_admitted=len(admitted_keys),
            pairs_refused=len(refusal_reason),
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
    "NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED",
    "NATIVE_DIMENSION_COMPARISON_STATUS_FAILED",
    "NativeComparisonReport",
    "run_native_dimension_comparison",
    "latest_native_dimension_comparison",
]
