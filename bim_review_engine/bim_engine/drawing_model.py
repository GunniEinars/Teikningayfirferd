"""V2 Canonical Drawing Model — a pure, read-only, versioned projection.

This module implements component #2 of ``ARCHITECTURE_V2.md`` §E.1: one shared,
deterministic representation of a page (and, at collection scope, of a run), so
specialist Skills inspect **one** object instead of re-perceiving the same
evidence.

It is modelled on the existing :mod:`bim_engine.cross_drawing` projection and the
exactness policy of :mod:`bim_engine.drawing_evidence`:

* it reads only persisted Phase 1–4 evidence (spans, identities, markers,
  references, the relationship graph, regions, observations) and never writes;
* it never fabricates a coordinate, an identity or a relationship — an
  unresolved reference stays unresolved and an unsupported view kind is
  ``unknown``;
* it is a pure function of the database plus the pinned ``DRAWING_MODEL_VERSION``,
  with stable ordering and a ``fingerprint()`` so two replays are diffable;
* it introduces **no table, no migration and no second source of truth**.

The model carries the six distinctions the assignment requires — extracted
source data, model interpretation, deterministically verified facts, hypotheses,
unresolved questions and human-confirmed findings — and converts the
producer-bearing evidence into immutable
:class:`~bim_engine.evidence_envelope.EvidenceEnvelope` records for reuse.

Vector geometry is persisted only as the compact dimension-geometry subset in
``page_geometry`` (dashed strokes and extension ticks); the full vector drawing
and the PDF annotation layer remain extension points. A projection must never
invent geometry that was not preserved.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any, Mapping

from .constants import (
    AMBIGUOUS,
    EVID_AI_SUPPORTED_CANDIDATE,
    DIM_BASIS_NATIVE_SPECIFICATION,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
    INSUFFICIENT,
    OBS_DIMENSION,
    OBS_EVIDENCE_INFERENCE,
    OBS_EVIDENCE_QUARANTINED,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
    VALID_APPROXIMATE,
    VALID_CONTEXTUAL_LABEL,
    VALID_INCOMPLETE,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VALID_SHORT_LABEL_SUPPORTED,
    VALID_UNTRUSTED,
    VALID_UNVERIFIED_REF,
)
from .cross_drawing import classify_view_kinds
from .evidence_envelope import (
    CorroborationProof,
    EVK_ANNOTATION,
    EVK_DRAWING_IDENTITY,
    EVK_DRAWING_MARKER,
    EVK_DRAWING_REFERENCE,
    EVK_NATIVE_DIMENSION,
    EVK_NATIVE_TEXT,
    EVK_REGION,
    EVK_RELATIONSHIP_EDGE,
    EVK_VECTOR_GEOMETRY,
    EVK_VISUAL_OBSERVATION,
    PRODUCER_DETERMINISTIC,
    PRODUCER_DETERMINISTIC_SPECIALIST,
    PRODUCER_MODEL,
    QUESTION_OPEN,
    EvidenceEnvelope,
    ProducerIdentity,
    SourceRef,
    compute_generation_key,
    compute_identity_key,
)
from .index_store import IndexStore, stable_hash
from .skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    extract_native_dimensions,
    general_annotation_dimensions,
)
from .storage import Database
from .visual_store import VisualStore

# Version of the canonical projection. A behavioural change is a new version.
# 1.2.0 adds the native element-class specification note (concrete cover)
# observation family; 1.3.0 scopes it to the native ``Steypuhulur:`` note block
# and removes the non-cover layer-thickness labels. Identity/normalisation of
# existing evidence is unchanged. 1.4.0 projects the already-persisted,
# admitted general printed-dimension annotation subjects (the same value
# adapter the V1 comparison consumes) into the canonical dimension model, so the
# V2 drawing model and its planner/executor see the same source-grounded
# type-level subjects. No new extractor, evidence or comparison rule is added.
# 1.5.0 (EV-15B-8J) reads the page identity through the identity guard's
# effective view; a rejected sheet number is projected as no number.
DRAWING_MODEL_VERSION = "1.5.0"


def native_span_anchor_key(
    page_uid: str, block_no: int, line_no: int, span_no: int
) -> str:
    """The stable, address-derived identity of one native PDF text span.

    Shared by the database projection (:func:`_native_text`) and the live
    extraction adapter (:mod:`bim_engine.native_evidence`) so both paths derive
    the *same* anchor for the same physical span.
    """
    return stable_hash("native-span", page_uid, block_no, line_no, span_no)


__all__ = [
    "DRAWING_MODEL_VERSION",
    "EVIDENCE_CONTRACT",
    "native_span_anchor_key",
    "drawing_envelopes",
    "PageFrame",
    "TextEvidence",
    "IdentityEvidence",
    "DimensionEvidence",
    "MarkerEvidence",
    "ReferenceEvidence",
    "RelationshipEvidence",
    "ObservationEvidence",
    "RegionEvidence",
    "QuestionEvidence",
    "DrawingModel",
    "CollectionModel",
    "build_drawing_model",
    "build_collection_model",
    "derive_questions",
]

# Explicit extension contract: which canonical evidence kinds this engine can
# currently project, and which are declared but deferred. A deferred kind is
# never represented — the projection must not fabricate evidence.
EVIDENCE_CONTRACT: Mapping[str, Mapping[str, Any]] = {
    EVK_NATIVE_TEXT: {"status": "implemented", "source": "text_spans"},
    EVK_DRAWING_IDENTITY: {"status": "implemented", "source": "drawing_identities"},
    EVK_DRAWING_MARKER: {"status": "implemented", "source": "markers"},
    EVK_DRAWING_REFERENCE: {"status": "implemented", "source": '"references"'},
    EVK_NATIVE_DIMENSION: {"status": "implemented", "source": "text_spans (deterministic)"},
    EVK_RELATIONSHIP_EDGE: {"status": "implemented", "source": "relationship_edges"},
    EVK_VISUAL_OBSERVATION: {"status": "implemented", "source": "visual_observations"},
    EVK_REGION: {"status": "implemented", "source": "visual_regions"},
    EVK_VECTOR_GEOMETRY: {
        "status": "implemented_partial",
        "source": "page_geometry (compact dimension-geometry subset)",
        "note": "dashed strokes and extension ticks only; full vector drawing remains an extension point",
    },
    EVK_ANNOTATION: {
        "status": "deferred",
        "source": "page.annots",
        "note": "PDF annotation layer is not read by the engine yet",
    },
}


def _json_obj(raw: Any) -> dict:
    if not raw:
        return {}
    try:
        loaded = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _row(row: Any, key: str, default: Any = None) -> Any:
    try:
        return row[key]
    except (IndexError, KeyError, TypeError):
        return default


# ---------------------------------------------------------------------------
# Per-evidence projections (all frozen value objects)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PageFrame:
    page_uid: str
    source_file_sha256: str
    page_index: int | None
    width_pt: float | None
    height_pt: float | None
    crop_x0: float | None
    crop_y0: float | None
    crop_x1: float | None
    crop_y1: float | None
    rotation: int | None
    coord_origin: str
    coord_unit: str

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "page_index": self.page_index,
            "width_pt": self.width_pt,
            "height_pt": self.height_pt,
            "crop_x0": self.crop_x0,
            "crop_y0": self.crop_y0,
            "crop_x1": self.crop_x1,
            "crop_y1": self.crop_y1,
            "rotation": self.rotation,
            "coord_origin": self.coord_origin,
            "coord_unit": self.coord_unit,
        }


@dataclass(frozen=True)
class TextEvidence:
    """One native PDF text span (extracted, not interpreted)."""

    anchor_key: str
    text: str
    x0: float | None
    y0: float | None
    x1: float | None
    y1: float | None
    font: str | None
    size: float | None
    provenance: str = "text_spans"

    def to_dict(self) -> dict:
        return {
            "anchor_key": self.anchor_key,
            "text": self.text,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "font": self.font,
            "size": self.size,
            "provenance": self.provenance,
        }


@dataclass(frozen=True)
class IdentityEvidence:
    full_identifier: str | None
    normalized_identifier: str | None
    filename_identifier: str | None
    titleblock_identifier: str | None
    agreement: str | None
    discipline: str | None
    drawing_type: str | None
    drawing_category: str | None
    revision: str | None
    scale: str | None
    confidence: float | None
    method: str | None
    rule_version: str | None
    provenance: tuple[str, ...] = ("drawing_identities",)

    def to_dict(self) -> dict:
        return {
            "full_identifier": self.full_identifier,
            "normalized_identifier": self.normalized_identifier,
            "filename_identifier": self.filename_identifier,
            "titleblock_identifier": self.titleblock_identifier,
            "agreement": self.agreement,
            "discipline": self.discipline,
            "drawing_type": self.drawing_type,
            "drawing_category": self.drawing_category,
            "revision": self.revision,
            "scale": self.scale,
            "confidence": self.confidence,
            "method": self.method,
            "rule_version": self.rule_version,
            "provenance": list(self.provenance),
        }


@dataclass(frozen=True)
class DimensionEvidence:
    """One deterministic native dimension reading with its identity/provenance."""

    identity_key: str
    generation_key: str
    raw_value: str
    value: float
    unit: str
    family: str
    direction: str
    element_identifier: str | None
    property_name: str
    pdf_x: float | None
    pdf_y: float | None
    validation_status: str
    basis: str
    unit_basis: str | None
    comparable: bool
    datum: str | None = None
    validation_note: str | None = None
    # The extractor's located, human-readable provenance (kept verbatim so a
    # downstream projector never re-describes a scalar specification as an
    # axis span).
    evidence_text: str | None = None
    # Optional element-bound geometry evidence (native tagged dimension chain).
    element_type: str | None = None
    evidence_geometry: Mapping[str, Any] | None = None
    matching_basis: str | None = None

    def normalized_value(self) -> str:
        return (
            f"{self.element_identifier or ''}|{self.property_name}|{self.direction}|"
            f"{round(self.value, 3):g}{self.unit}"
        )

    def to_dict(self) -> dict:
        return {
            "identity_key": self.identity_key,
            "generation_key": self.generation_key,
            "raw_value": self.raw_value,
            "value": self.value,
            "unit": self.unit,
            "family": self.family,
            "direction": self.direction,
            "element_identifier": self.element_identifier,
            "property_name": self.property_name,
            "pdf_x": self.pdf_x,
            "pdf_y": self.pdf_y,
            "validation_status": self.validation_status,
            "basis": self.basis,
            "unit_basis": self.unit_basis,
            "comparable": self.comparable,
            "datum": self.datum,
            "validation_note": self.validation_note,
            "evidence_text": self.evidence_text,
            "element_type": self.element_type,
            "evidence_geometry": (
                dict(self.evidence_geometry) if self.evidence_geometry else None
            ),
            "matching_basis": self.matching_basis,
        }


@dataclass(frozen=True)
class MarkerEvidence:
    marker_id: int
    marker_key: str
    marker_kind: str
    marker_label: str | None
    raw_text: str | None
    x0: float | None
    y0: float | None
    x1: float | None
    y1: float | None
    confidence: float | None
    provenance: tuple[str, ...] = ("markers",)

    def to_dict(self) -> dict:
        return {
            "marker_id": self.marker_id,
            "marker_key": self.marker_key,
            "marker_kind": self.marker_kind,
            "marker_label": self.marker_label,
            "raw_text": self.raw_text,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "confidence": self.confidence,
            "provenance": list(self.provenance),
        }


@dataclass(frozen=True)
class ReferenceEvidence:
    reference_id: int
    reference_key: str
    reference_type: str
    raw_identifier: str
    normalized_identifier: str
    resolution_status: str
    resolved_target_page_uid: str | None
    candidate_count: int
    x0: float | None
    y0: float | None
    x1: float | None
    y1: float | None
    confidence: float | None
    marker_id: int | None
    provenance: tuple[str, ...] = ('"references"',)

    @property
    def unresolved(self) -> bool:
        return self.resolution_status in (AMBIGUOUS, INSUFFICIENT, TARGET_ABSENT)

    def to_dict(self) -> dict:
        return {
            "reference_id": self.reference_id,
            "reference_key": self.reference_key,
            "reference_type": self.reference_type,
            "raw_identifier": self.raw_identifier,
            "normalized_identifier": self.normalized_identifier,
            "resolution_status": self.resolution_status,
            "resolved_target_page_uid": self.resolved_target_page_uid,
            "candidate_count": self.candidate_count,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "confidence": self.confidence,
            "marker_id": self.marker_id,
            "provenance": list(self.provenance),
        }


@dataclass(frozen=True)
class RelationshipEvidence:
    dedupe_key: str
    edge_type: str
    basis: str
    source_page_uid: str
    target_page_uid: str | None
    target_identifier: str | None
    resolution_status: str
    provenance: tuple[str, ...] = ()

    @property
    def resolved(self) -> bool:
        return (
            self.resolution_status in (RESOLVED_UNIQUE, RESOLVED_SELF)
            and bool(self.source_page_uid)
            and bool(self.target_page_uid)
        )

    def to_dict(self) -> dict:
        return {
            "dedupe_key": self.dedupe_key,
            "edge_type": self.edge_type,
            "basis": self.basis,
            "source_page_uid": self.source_page_uid,
            "target_page_uid": self.target_page_uid,
            "target_identifier": self.target_identifier,
            "resolution_status": self.resolution_status,
            "provenance": list(self.provenance),
        }


@dataclass(frozen=True)
class ObservationEvidence:
    observation_id: int
    identity_key: str
    generation_key: str
    observation_type: str
    text_seen: str | None
    target_identifier: str | None
    target_page_uid: str | None
    pdf_x: float | None
    pdf_y: float | None
    coordinate_approximate: bool
    evidence_text: str | None
    uncertainty: str | None
    confidence: str | None
    requires_further_inspection: bool
    recognition_basis: str | None
    evidence_level: str | None
    validation_status: str
    comparison_type: str | None
    element_identifier: str | None
    property_name: str | None
    unit: str | None
    datum: str | None
    normalized_value: Any
    comparison_group: str | None
    comparison_role: str | None
    skill_id: str | None
    skill_version: str | None
    producer: ProducerIdentity
    #: Phase 9 (A1): the versioned acquisition provenance (source content
    #: fingerprint, source region/crop, image identity, task kind and the
    #: provider/prompt/schema/validator versions) that produced this reading, when
    #: the row carries one. It distinguishes an overview-derived reading from a
    #: localized-crop-derived reading of the same claim.
    acquisition: dict | None = None

    def to_dict(self) -> dict:
        return {
            "observation_id": self.observation_id,
            "identity_key": self.identity_key,
            "generation_key": self.generation_key,
            "observation_type": self.observation_type,
            "text_seen": self.text_seen,
            "target_identifier": self.target_identifier,
            "target_page_uid": self.target_page_uid,
            "pdf_x": self.pdf_x,
            "pdf_y": self.pdf_y,
            "coordinate_approximate": self.coordinate_approximate,
            "evidence_text": self.evidence_text,
            "uncertainty": self.uncertainty,
            "confidence": self.confidence,
            "requires_further_inspection": self.requires_further_inspection,
            "recognition_basis": self.recognition_basis,
            "evidence_level": self.evidence_level,
            "validation_status": self.validation_status,
            "comparison_type": self.comparison_type,
            "element_identifier": self.element_identifier,
            "property_name": self.property_name,
            "unit": self.unit,
            "datum": self.datum,
            "normalized_value": self.normalized_value,
            "comparison_group": self.comparison_group,
            "comparison_role": self.comparison_role,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "producer": self.producer.to_dict(),
            "acquisition": self.acquisition,
        }


@dataclass(frozen=True)
class RegionEvidence:
    region_id: int
    source: str
    reason: str | None
    pdf_x0: float | None
    pdf_y0: float | None
    pdf_x1: float | None
    pdf_y1: float | None
    status: str

    def to_dict(self) -> dict:
        return {
            "region_id": self.region_id,
            "source": self.source,
            "reason": self.reason,
            "pdf_x0": self.pdf_x0,
            "pdf_y0": self.pdf_y0,
            "pdf_x1": self.pdf_x1,
            "pdf_y1": self.pdf_y1,
            "status": self.status,
        }


@dataclass(frozen=True)
class QuestionEvidence:
    """One unresolved engineering question with a stable identity.

    ``missing_kind`` distinguishes a genuine gap ("no evidence") from a *declared
    uncertainty* ("evidence exists but is insufficient") — an important honesty
    distinction: missing evidence must never read as confirmed absence.
    """

    question_id: str
    statement: str
    origin: str
    status: str
    existing_evidence: tuple[str, ...] = ()
    why_insufficient: str | None = None
    resolution_requirement: str | None = None
    missing_kind: str = "insufficient_evidence"
    page_uid: str | None = None
    subject_key: str | None = None

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "statement": self.statement,
            "origin": self.origin,
            "status": self.status,
            "existing_evidence": list(self.existing_evidence),
            "why_insufficient": self.why_insufficient,
            "resolution_requirement": self.resolution_requirement,
            "missing_kind": self.missing_kind,
            "page_uid": self.page_uid,
            "subject_key": self.subject_key,
        }


# ---------------------------------------------------------------------------
# Drawing model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DrawingModel:
    """The canonical, read-only projection of one page."""

    model_version: str
    run_id: str
    page_uid: str
    source_file_sha256: str
    page_index: int | None
    frame: PageFrame | None
    identity: IdentityEvidence | None
    view_kinds: tuple[str, ...]
    native_text: tuple[TextEvidence, ...]
    native_text_truncated: bool
    dimensions: tuple[DimensionEvidence, ...]
    markers: tuple[MarkerEvidence, ...]
    references: tuple[ReferenceEvidence, ...]
    relationships: tuple[RelationshipEvidence, ...]
    observations: tuple[ObservationEvidence, ...]
    regions: tuple[RegionEvidence, ...]
    questions: tuple[QuestionEvidence, ...]
    questions_truncated: bool
    visual_run_id: str | None = None

    # -- convenience --------------------------------------------------------
    def unresolved_references(self) -> tuple[ReferenceEvidence, ...]:
        return tuple(r for r in self.references if r.unresolved)

    def comparable_dimensions(self) -> tuple[DimensionEvidence, ...]:
        return tuple(d for d in self.dimensions if d.comparable)

    def comparable_annotation_dimensions(self) -> tuple[DimensionEvidence, ...]:
        """Comparable *dimension annotations*, excluding specification notes.

        A native element-class specification note (for example a concrete-cover
        declaration) is a comparable reading in its own family, but it does not
        resolve the page's ordinary dimension annotations. It must therefore
        not suppress the ``dimensions_not_comparable`` question or the V1 model
        fallback for genuinely unreadable native dimensions.
        """
        return tuple(
            d
            for d in self.dimensions
            if d.comparable and d.basis != DIM_BASIS_NATIVE_SPECIFICATION
        )

    def open_questions(self) -> tuple[QuestionEvidence, ...]:
        return tuple(q for q in self.questions if q.status == QUESTION_OPEN)

    def to_dict(self) -> dict:
        return {
            "model_version": self.model_version,
            "run_id": self.run_id,
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "page_index": self.page_index,
            "visual_run_id": self.visual_run_id,
            "frame": self.frame.to_dict() if self.frame else None,
            "identity": self.identity.to_dict() if self.identity else None,
            "view_kinds": list(self.view_kinds),
            "native_text": [t.to_dict() for t in self.native_text],
            "native_text_truncated": self.native_text_truncated,
            "dimensions": [d.to_dict() for d in self.dimensions],
            "markers": [m.to_dict() for m in self.markers],
            "references": [r.to_dict() for r in self.references],
            "relationships": [r.to_dict() for r in self.relationships],
            "observations": [o.to_dict() for o in self.observations],
            "regions": [r.to_dict() for r in self.regions],
            "questions": [q.to_dict() for q in self.questions],
            "questions_truncated": self.questions_truncated,
        }

    def fingerprint(self) -> str:
        """A deterministic content signature of the projection (stable replay)."""
        return stable_hash(
            "drawing-model",
            self.model_version,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")),
        )


@dataclass(frozen=True)
class CollectionModel:
    """The canonical projection of a whole run (drawings + cross-drawing graph)."""

    model_version: str
    run_id: str
    drawings: tuple[DrawingModel, ...]
    relationships: tuple[RelationshipEvidence, ...]
    questions: tuple[QuestionEvidence, ...]

    def drawing(self, page_uid: str) -> DrawingModel | None:
        for d in self.drawings:
            if d.page_uid == page_uid:
                return d
        return None

    def envelope_list(self) -> tuple[EvidenceEnvelope, ...]:
        """Every reusable, provenance-complete evidence envelope in the run."""
        out: list[EvidenceEnvelope] = []
        for d in self.drawings:
            out.extend(_drawing_envelopes(d))
        return tuple(sorted(out, key=lambda e: (e.identity_key, e.generation_key)))

    def evidence_index(self) -> dict[str, EvidenceEnvelope]:
        """``identity_key -> envelope`` with a deterministic, safe resolution.

        Identity keys are distinct for distinct evidence. Where two envelopes
        nonetheless share an identity, the strongest evidence level wins, with a
        stable tiebreak on producer kind then generation key, so the result never
        depends on iteration or hash order.
        """
        rank = {
            EVID_VERIFIED_FACT: 3, EVID_AI_SUPPORTED_CANDIDATE: 2,
            EVID_UNCERTAIN_OBSERVATION: 1, EVID_UNSUPPORTED: 0,
        }
        best: dict[str, EvidenceEnvelope] = {}
        for env in self.envelope_list():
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

    def to_dict(self) -> dict:
        return {
            "model_version": self.model_version,
            "run_id": self.run_id,
            "drawings": [d.to_dict() for d in self.drawings],
            "relationships": [r.to_dict() for r in self.relationships],
            "questions": [q.to_dict() for q in self.questions],
        }

    def fingerprint(self) -> str:
        return stable_hash(
            "collection-model",
            self.model_version,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")),
        )


# ---------------------------------------------------------------------------
# Builders (pure, read-only)
# ---------------------------------------------------------------------------


def _frame(db: Database, page_uid: str) -> PageFrame | None:
    row = db.conn.execute(
        "SELECT sha256, page_index, width_pt, height_pt, crop_x0, crop_y0, crop_x1, "
        "crop_y1, rotation, coord_origin, coord_unit FROM pages WHERE page_uid = ?",
        (page_uid,),
    ).fetchone()
    if row is None:
        return None
    return PageFrame(
        page_uid=page_uid,
        source_file_sha256=row["sha256"],
        page_index=row["page_index"],
        width_pt=row["width_pt"],
        height_pt=row["height_pt"],
        crop_x0=row["crop_x0"],
        crop_y0=row["crop_y0"],
        crop_x1=row["crop_x1"],
        crop_y1=row["crop_y1"],
        rotation=row["rotation"],
        coord_origin=row["coord_origin"],
        coord_unit=row["coord_unit"],
    )


def _identity(store: IndexStore, run_id: str, page_uid: str) -> IdentityEvidence | None:
    """The page identity as the page model must see it (EV-15B-8J).

    Read through the identity guard's effective view, so a sheet number the
    guard rejected is exactly like a page with no number.
    """
    from .identity_guard import effective_identity

    row = store.get_identity_for_page(run_id, page_uid)
    if row is None:
        return None
    effective = effective_identity(row)
    return IdentityEvidence(
        full_identifier=effective["full_identifier"],
        normalized_identifier=effective["normalized_identifier"],
        filename_identifier=effective["filename_identifier"],
        titleblock_identifier=effective["titleblock_identifier"],
        agreement=effective["agreement"],
        discipline=effective["discipline"],
        drawing_type=effective["drawing_type"],
        drawing_category=effective["drawing_category"],
        revision=effective["revision_issue"],
        scale=effective["scale"],
        confidence=(
            float(effective["confidence"])
            if effective["confidence"] is not None
            else None
        ),
        method=effective["method"],
        rule_version=effective["rule_version"],
    )


def _native_text(
    db: Database, page_uid: str, sha: str, *, max_spans: int
) -> tuple[tuple[TextEvidence, ...], bool]:
    rows = db.conn.execute(
        "SELECT span_id, block_no, line_no, span_no, text, x0, y0, x1, y1, font, size "
        "FROM text_spans WHERE page_uid = ? ORDER BY block_no, line_no, span_no",
        (page_uid,),
    ).fetchall()
    # The canonical projection budget is sheet-size aware (see
    # ``native_evidence.native_span_budget``): a physically larger, more densely
    # annotated sheet is not silently truncated by a fixed per-page cap, while the
    # projection always stays bounded. A missing page row keeps the plain budget.
    page_row = db.conn.execute(
        "SELECT width_pt, height_pt FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if page_row is not None:
        from .native_evidence import native_span_budget

        effective_spans = native_span_budget(
            max_spans, page_row["width_pt"], page_row["height_pt"]
        )
    else:
        effective_spans = max_spans
    truncated = effective_spans is not None and len(rows) > effective_spans
    out: list[TextEvidence] = []
    for r in rows[:effective_spans]:
        out.append(
            TextEvidence(
                anchor_key=native_span_anchor_key(
                    page_uid, r["block_no"], r["line_no"], r["span_no"]
                ),
                text=r["text"],
                x0=r["x0"], y0=r["y0"], x1=r["x1"], y1=r["y1"],
                font=r["font"], size=r["size"],
            )
        )
    return tuple(out), truncated


def _dimensions(
    db: Database, run_id: str, page_uid: str, sha: str,
    *, source_identifier: str | None, default_unit: str | None,
) -> tuple[DimensionEvidence, ...]:
    producer = ProducerIdentity(kind=PRODUCER_DETERMINISTIC)
    gen = compute_generation_key(producer)
    out: list[DimensionEvidence] = []
    for o in extract_native_dimensions(
        db, run_id, page_uid, source_identifier, default_unit=default_unit
    ):
        ident = compute_identity_key(
            run_id=run_id, source_file_sha256=sha, page_uid=page_uid,
            evidence_kind=EVK_NATIVE_DIMENSION,
            normalized_value=(
                f"{o.element_identifier or ''}|{o.property_name}|{o.direction}|"
                f"{round(o.value, 3):g}{o.unit}"
            ),
        )
        out.append(
            DimensionEvidence(
                identity_key=ident, generation_key=gen, raw_value=o.raw_value,
                value=o.value, unit=o.unit, family=o.family, direction=o.direction,
                element_identifier=o.element_identifier, property_name=o.property_name,
                pdf_x=o.pdf_x, pdf_y=o.pdf_y, validation_status=o.validation_status,
                basis=o.basis, unit_basis=o.unit_basis, comparable=o.comparable(),
                datum=o.datum,
                validation_note=o.validation_note,
                evidence_text=o.evidence_text,
                element_type=getattr(o, "element_type", None),
                evidence_geometry=getattr(o, "evidence_geometry", None),
                matching_basis=getattr(o, "matching_basis", None),
            )
        )
    # The general printed-dimension annotation family is *already persisted* and
    # already consumed by the V1 native comparison through the same value adapter.
    # Projecting it here closes the V2 integration gap without a second extractor:
    # a row is present only when the adapter admitted it (supported annotation,
    # real line + terminations, agreeing declared scale, conservative printed-mark
    # association). Repeat readings of one page/subject/value are collapsed to one
    # canonical reading, matching the V1 admitted-observation identity and keeping
    # the pairwise comparison bounded.
    seen_general: set[tuple] = set()
    for o in general_annotation_dimensions(db, run_id, page_uid, source_identifier):
        if o.basis != DIM_BASIS_NATIVE_GENERAL_ANNOTATION:
            continue
        reading_key = (
            o.element_identifier, o.property_name, o.direction,
            round(o.value, 3), o.unit, o.unit_basis,
        )
        if reading_key in seen_general:
            continue
        seen_general.add(reading_key)
        ident = compute_identity_key(
            run_id=run_id, source_file_sha256=sha, page_uid=page_uid,
            evidence_kind=EVK_NATIVE_DIMENSION,
            normalized_value=(
                f"{o.element_identifier or ''}|{o.property_name}|{o.direction}|"
                f"{round(o.value, 3):g}{o.unit}"
            ),
        )
        out.append(
            DimensionEvidence(
                identity_key=ident, generation_key=gen, raw_value=o.raw_value,
                value=o.value, unit=o.unit, family=o.family, direction=o.direction,
                element_identifier=o.element_identifier, property_name=o.property_name,
                pdf_x=o.pdf_x, pdf_y=o.pdf_y, validation_status=o.validation_status,
                basis=o.basis, unit_basis=o.unit_basis, comparable=o.comparable(),
                datum=o.datum,
                validation_note=o.validation_note,
                evidence_text=o.evidence_text,
                element_type=getattr(o, "element_type", None),
                evidence_geometry=getattr(o, "evidence_geometry", None),
                matching_basis=getattr(o, "matching_basis", None),
            )
        )
    # The same logical reading must not appear twice from the *annotation*
    # family, but the existing native extractor projection keeps every reading it
    # already returned (the evidence index resolves identity ties). Only the
    # newly projected annotation readings are de-duplicated above, so the
    # existing drawing-model evidence population is not silently reduced.
    out.sort(key=lambda d: (d.identity_key,))
    return tuple(out)



def _visual_run_id(db: Database, run_id: str) -> str | None:
    row = db.conn.execute(
        "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
        "AND COALESCE(phase, '') <> 'v2_engineering_comparison' "
        "ORDER BY COALESCE(started_at, ''), visual_run_id DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return row["visual_run_id"] if row is not None else None


def _obs_producer(row: Any) -> ProducerIdentity:
    provider = _row(row, "provider")
    skill_id = _row(row, "skill_id")
    if provider == "deterministic" or provider is None:
        kind = PRODUCER_DETERMINISTIC_SPECIALIST if skill_id else PRODUCER_DETERMINISTIC
    else:
        kind = PRODUCER_MODEL
    return ProducerIdentity(
        kind=kind,
        provider=provider,
        model=_row(row, "model"),
        prompt_version=_row(row, "prompt_version"),
        skill_id=skill_id,
        skill_version=_row(row, "skill_version"),
        response_schema_version=_row(row, "response_schema_version"),
    )


def _observations(
    db: Database, run_id: str, page_uid: str, sha: str, store: VisualStore,
    visual_run_id: str | None,
) -> tuple[ObservationEvidence, ...]:
    if not visual_run_id:
        return ()
    out: list[ObservationEvidence] = []
    for row in store.list_observations(visual_run_id, page_uid=page_uid):
        structured = _json_obj(_row(row, "comparison_json")).get("structured") or {}
        value = _row(row, "normalized_value_json")
        text_seen = _row(row, "text_seen")
        ident = compute_identity_key(
            run_id=run_id, source_file_sha256=sha, page_uid=page_uid,
            evidence_kind=EVK_VISUAL_OBSERVATION,
            normalized_value=(
                f"{_row(row, 'observation_type')}|{text_seen or ''}|"
                f"{_row(row, 'target_identifier') or ''}|{value or ''}"
            ),
        )
        out.append(
            ObservationEvidence(
                observation_id=int(row["observation_id"]),
                identity_key=ident,
                generation_key=compute_generation_key(_obs_producer(row)),
                observation_type=row["observation_type"],
                text_seen=text_seen,
                target_identifier=_row(row, "target_identifier"),
                target_page_uid=_row(row, "target_page_uid"),
                pdf_x=_row(row, "pdf_x0"),
                pdf_y=_row(row, "pdf_y0"),
                coordinate_approximate=bool(_row(row, "coordinate_approximate")),
                evidence_text=_row(row, "evidence_text"),
                uncertainty=_row(row, "uncertainty"),
                confidence=_row(row, "confidence"),
                requires_further_inspection=bool(_row(row, "requires_further_inspection")),
                recognition_basis=structured.get("recognition_basis"),
                evidence_level=structured.get("evidence_level"),
                validation_status=_row(row, "validation_status") or "",
                comparison_type=_row(row, "comparison_type"),
                element_identifier=_row(row, "element_identifier"),
                property_name=_row(row, "property_name"),
                unit=_row(row, "unit"),
                datum=_row(row, "datum"),
                normalized_value=value,
                comparison_group=_row(row, "comparison_group"),
                comparison_role=_row(row, "comparison_role"),
                skill_id=_row(row, "skill_id"),
                skill_version=_row(row, "skill_version"),
                producer=_obs_producer(row),
                acquisition=_json_obj(_row(row, "region_json")).get("acquisition"),
            )
        )
    out.sort(key=lambda o: (o.identity_key, o.observation_id))
    return tuple(out)


#: Observation types whose reading is an engineering measurement/level — a value a
#: higher-resolution, genuinely localized read could corroborate. Deliberately
#: narrow: a cross-reference, a view title, a scale label, a note or a bare marker
#: is not, on its own, a quantity whose inspection is necessary.
_ENGINEERING_MEASUREMENT_OBSERVATION_TYPES = frozenset({
    OBS_DIMENSION,
    "measurement",
    "level",
    "elevation",
    "elevation_marker",
    "datum",
})


def engineering_reading_requires_localized_inspection(obs: Any) -> bool:
    """Whether an *uncertain* reading is a located engineering measurement.

    This is the evidence-derived counterpart to the validation-status gate. The
    governing rule (live requalification at ``d2e3793``): **insufficient evidence
    authority must not, on its own, mean that a justified inspection is
    unnecessary.** An ``unverified_target_reference`` overview dimension is a real
    reading of a located engineering quantity; it must remain eligible for exactly
    one localized crop even though its *identifier* is not yet corroborated. The
    predicate is intentionally conservative so no irrelevant paid work is created:

    * it fires only for a *measurement-like* reading (a dimension / measurement /
      level / elevation / datum), never for a reference, view title, scale label,
      note or bare marker fragment; and
    * it requires a *located* source coordinate (an unlocated reading cannot justify
      a bounded crop).

    The model's own ``requires_further_inspection`` flag is deliberately **not**
    consulted here: a flag alone must never manufacture a mandatory inspection.
    """
    otype = str(getattr(obs, "observation_type", "") or "").strip().lower()
    if otype not in _ENGINEERING_MEASUREMENT_OBSERVATION_TYPES:
        return False
    return getattr(obs, "pdf_x", None) is not None and getattr(obs, "pdf_y", None) is not None


def derive_questions(
    model: DrawingModel, *, max_questions: int = 200
) -> tuple[tuple[QuestionEvidence, ...], bool]:
    """Derive the deterministic unresolved-question ledger for one page.

    A question is derived only from stored evidence: an unresolved reference, a
    low-trust or quarantined observation, an observation the model flagged for
    further inspection, or a page with no drawing identity. An unresolved
    reference that the native layer cannot resolve is recorded honestly as an
    open question — never as a resolved edge.
    """
    questions: list[QuestionEvidence] = []
    if model.identity is None:
        questions.append(
            QuestionEvidence(
                question_id=stable_hash("q", model.page_uid, "identity_missing"),
                statement="What drawing is this page, and what is its identity?",
                origin="identity_missing",
                status=QUESTION_OPEN,
                existing_evidence=(f"page:{model.page_uid}",),
                why_insufficient="no drawing identity was derived from the filename or title block",
                resolution_requirement="a title-block filename/identifier match on the source PDF",
                missing_kind="missing_evidence",
                page_uid=model.page_uid,
            )
        )
    for ref in model.unresolved_references():
        questions.append(
            QuestionEvidence(
                question_id=stable_hash("q", model.page_uid, ref.reference_key, "reference"),
                statement=f"Which drawing does reference {ref.raw_identifier!r} target?",
                origin="reference_resolution",
                status=QUESTION_OPEN,
                existing_evidence=(f"reference:{ref.reference_key}",),
                why_insufficient=f"reference resolution is {ref.resolution_status!r}",
                resolution_requirement=(
                    "a persisted resolution edge, or a native text span naming the target drawing"
                ),
                # A reference whose target is genuinely absent is missing evidence;
                # an ambiguous/insufficient match is present-but-insufficient.
                missing_kind=(
                    "missing_evidence"
                    if ref.resolution_status == TARGET_ABSENT
                    else "insufficient_evidence"
                ),
                page_uid=model.page_uid,
                subject_key=ref.reference_key,
            )
        )
    # Phase 9 (A1): a weaker reading is superseded only by a *trusted reading of
    # the same subject* — the same claim identity AND approximately the same source
    # coordinate. A trusted reading of the same text elsewhere on the sheet must not
    # suppress a genuinely unresolved reading of a different element (Phase 9
    # review, finding A1-F1). A claim with no trusted sibling keeps its open
    # question: genuinely unresolved evidence stays unresolved.
    def _same_subject(a, b, tol: float = 2.0) -> bool:
        if (
            a.pdf_x is None and b.pdf_x is None
            and a.pdf_y is None and b.pdf_y is None
        ):
            return True
        if a.pdf_x is None or b.pdf_x is None:
            return False
        return (
            abs(float(a.pdf_x) - float(b.pdf_x)) <= tol
            and abs(float(a.pdf_y or 0.0) - float(b.pdf_y or 0.0)) <= tol
        )

    trusted_by_key: dict = {}
    for obs in model.observations:
        if (
            obs.validation_status in _OBSERVATION_TRUSTED
            and observation_source_bound(model.source_file_sha256, obs)
        ):
            trusted_by_key.setdefault(obs.identity_key, []).append(obs)
    for obs in model.observations:
        source_ok = observation_source_bound(model.source_file_sha256, obs)
        if (
            (obs.validation_status not in _OBSERVATION_TRUSTED or not source_ok)
            and any(
                _same_subject(obs, t)
                for t in trusted_by_key.get(obs.identity_key, ())
            )
        ):
            # The same subject (same claim text at the same coordinate) already has a
            # trusted, source-bound reading, so this weak OR source-mismatched/stale
            # duplicate raises no new engineering question (Phase 9 review finding
            # F3: a stale trusted duplicate must not keep a resolved subject open).
            continue
        # Inspection necessity is separated from evidence authority: a reading that
        # is not trusted, OR that is an uncertain-but-located engineering
        # measurement, is eligible for one justified localized re-inspection. The
        # second clause is the correction for the live ``d2e3793`` failure, where an
        # ``unverified_target_reference`` overview dimension (real evidence, an
        # uncorroborated identifier) was routed to the *advisory* follow-up origin
        # and so never justified the crop that could corroborate it.
        inspection_eligible = (
            not source_ok
            or obs.validation_status in VALID_UNTRUSTED
            or obs.evidence_level == OBS_EVIDENCE_QUARANTINED
            or (
                obs.validation_status not in _OBSERVATION_TRUSTED
                and engineering_reading_requires_localized_inspection(obs)
            )
        )
        if inspection_eligible:
            if not source_ok:
                why_insufficient = (
                    "the reading's acquisition was taken from a different source "
                    "revision than the page's current content, so it is not evidence "
                    "about the current source"
                )
            elif (
                obs.validation_status in VALID_UNTRUSTED
                or obs.evidence_level == OBS_EVIDENCE_QUARANTINED
            ):
                why_insufficient = (
                    f"validation status {obs.validation_status!r} is not trusted"
                )
            else:
                why_insufficient = (
                    f"the reading is a located engineering measurement whose "
                    f"validation status {obs.validation_status!r} is not yet "
                    "corroborated by a trusted read; a localized read of the region "
                    "is justified"
                )
            questions.append(
                QuestionEvidence(
                    question_id=stable_hash(
                        "q", model.page_uid, obs.identity_key,
                        "" if obs.pdf_x is None else f"{round(float(obs.pdf_x), 0):.0f}",
                        "" if obs.pdf_y is None else f"{round(float(obs.pdf_y), 0):.0f}",
                        "low_trust",
                    ),
                    statement=(
                        f"What does the flagged reading {obs.text_seen!r} actually show?"
                    ),
                    origin="low_trust_observation",
                    status=QUESTION_OPEN,
                    existing_evidence=(f"observation:{obs.identity_key}",),
                    why_insufficient=why_insufficient,
                    resolution_requirement=(
                        "a higher-resolution deterministic read, or an independent corroboration"
                    ),
                    missing_kind="insufficient_evidence",
                    page_uid=model.page_uid,
                    subject_key=obs.identity_key,
                )
            )
        elif obs.requires_further_inspection:
            questions.append(
                QuestionEvidence(
                    question_id=stable_hash("q", model.page_uid, obs.identity_key, "followup"),
                    statement="Did the model-flagged region leave an engineering question open?",
                    origin="model_requested_followup",
                    status=QUESTION_OPEN,
                    existing_evidence=(f"observation:{obs.identity_key}",),
                    why_insufficient="a model requested further inspection; necessity is not yet established",
                    resolution_requirement=(
                        "a proven native-evidence gap and a marginal-resolution gain before any paid re-crop"
                    ),
                    missing_kind="insufficient_evidence",
                    page_uid=model.page_uid,
                    subject_key=obs.identity_key,
                )
            )
    questions.sort(key=lambda q: q.question_id)
    # One engineering question per subject: several acquisitions of the same claim
    # (e.g. a weak overview and a weak close-up of the same text) describe one
    # unanswered question, so a duplicate must not be counted twice in the coverage
    # ledger. The first (deterministic) occurrence wins.
    deduped: list[QuestionEvidence] = []
    seen_ids: set[str] = set()
    for q in questions:
        if q.question_id in seen_ids:
            continue
        seen_ids.add(q.question_id)
        deduped.append(q)
    truncated = len(deduped) > max_questions
    return tuple(deduped[:max_questions]), truncated


def _relationships(
    db: Database, run_id: str, page_uid: str
) -> tuple[RelationshipEvidence, ...]:
    from .cross_drawing import build_cross_drawing_graph

    graph = build_cross_drawing_graph(db, run_id)
    out: list[RelationshipEvidence] = []
    for r in (*graph.relationships, *graph.unresolved):
        if r.source_page_uid != page_uid and r.target_page_uid != page_uid:
            continue
        out.append(
            RelationshipEvidence(
                dedupe_key=r.dedupe_key, edge_type=r.edge_type, basis=r.basis,
                source_page_uid=r.source_page_uid, target_page_uid=r.target_page_uid,
                target_identifier=r.target_identifier,
                resolution_status=r.resolution_status, provenance=r.provenance,
            )
        )
    out.sort(key=lambda r: (r.source_page_uid, r.target_page_uid or "", r.edge_type, r.dedupe_key))
    return tuple(out)


def build_drawing_model(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    index_store: IndexStore | None = None,
    visual_store: VisualStore | None = None,
    visual_run_id: str | None = None,
    default_unit: str | None = None,
    max_native_spans: int = 500,
    max_questions: int = 200,
    relationships: tuple[RelationshipEvidence, ...] | None = None,
) -> DrawingModel:
    """Build the canonical model for one page (pure; performs no writes)."""
    index_store = index_store or IndexStore(db)
    visual_store = visual_store or VisualStore(db)
    if visual_run_id is None:
        # Match the collection builder so a single-page projection is identical
        # to the same page inside a collection projection.
        visual_run_id = _visual_run_id(db, run_id)
    frame = _frame(db, page_uid)
    sha = frame.source_file_sha256 if frame else ""
    identity = _identity(index_store, run_id, page_uid)
    source_identifier = identity.full_identifier if identity else None
    markers = tuple(
        MarkerEvidence(
            marker_id=int(m["marker_id"]), marker_key=m["marker_key"],
            marker_kind=m["marker_kind"], marker_label=m["marker_label"],
            raw_text=m["raw_text"], x0=m["x0"], y0=m["y0"], x1=m["x1"], y1=m["y1"],
            confidence=float(m["confidence"]) if m["confidence"] is not None else None,
        )
        for m in index_store.iter_markers(run_id, page_uid)
    )
    references = tuple(
        ReferenceEvidence(
            reference_id=int(r["reference_id"]), reference_key=r["reference_key"],
            reference_type=r["reference_type"], raw_identifier=r["raw_identifier"],
            normalized_identifier=r["normalized_identifier"],
            resolution_status=r["resolution_status"],
            resolved_target_page_uid=r["resolved_target_page_uid"],
            candidate_count=int(r["candidate_count"] or 0),
            x0=r["x0"], y0=r["y0"], x1=r["x1"], y1=r["y1"],
            confidence=float(r["confidence"]) if r["confidence"] is not None else None,
            marker_id=r["marker_id"],
        )
        for r in index_store.iter_references(run_id, page_uid)
    )
    native_text, text_truncated = _native_text(db, page_uid, sha, max_spans=max_native_spans)
    regions = tuple(
        RegionEvidence(
            region_id=int(row["region_id"]), source=row["source"], reason=row["reason"],
            pdf_x0=row["pdf_x0"], pdf_y0=row["pdf_y0"], pdf_x1=row["pdf_x1"],
            pdf_y1=row["pdf_y1"], status=row["status"],
        )
        for row in (visual_store.list_regions(visual_run_id) if visual_run_id else [])
        if row["page_uid"] == page_uid
    )
    view_kinds = classify_view_kinds(
        marker_kinds=(m.marker_kind for m in markers),
        drawing_category=identity.drawing_category if identity else None,
    )
    model = DrawingModel(
        model_version=DRAWING_MODEL_VERSION, run_id=run_id, page_uid=page_uid,
        source_file_sha256=sha, page_index=frame.page_index if frame else None,
        frame=frame, identity=identity, view_kinds=view_kinds,
        native_text=native_text, native_text_truncated=text_truncated,
        dimensions=_dimensions(
            db, run_id, page_uid, sha,
            source_identifier=source_identifier, default_unit=default_unit,
        ),
        markers=markers, references=references,
        relationships=(
            relationships
            if relationships is not None
            else _relationships(db, run_id, page_uid)
        ),
        observations=_observations(db, run_id, page_uid, sha, visual_store, visual_run_id),
        regions=regions,
        questions=(), questions_truncated=False, visual_run_id=visual_run_id,
    )
    questions, questions_truncated = derive_questions(model, max_questions=max_questions)
    return replace(model, questions=questions, questions_truncated=questions_truncated)


def _detect_default_unit(db: Database, run_id: str) -> str | None:
    from .skill_dimension import detect_default_unit

    return detect_default_unit(db, run_id)


def build_collection_model(
    db: Database,
    run_id: str,
    *,
    visual_run_id: str | None = None,
    index_store: IndexStore | None = None,
    visual_store: VisualStore | None = None,
    max_native_spans: int = 500,
    max_questions: int = 200,
) -> CollectionModel:
    """Build the canonical model for a whole run (pure; performs no writes)."""
    from .cross_drawing import build_cross_drawing_graph

    index_store = index_store or IndexStore(db)
    visual_store = visual_store or VisualStore(db)
    if visual_run_id is None:
        visual_run_id = _visual_run_id(db, run_id)
    default_unit = _detect_default_unit(db, run_id)
    graph = build_cross_drawing_graph(db, run_id, store=index_store)

    page_uids: set[str] = {rp["page_uid"] for rp in db.get_run_pages(run_id)}
    page_uids.update(i["page_uid"] for i in index_store.iter_identities(run_id))

    rels = tuple(
        sorted(
            (
                RelationshipEvidence(
                    dedupe_key=r.dedupe_key, edge_type=r.edge_type, basis=r.basis,
                    source_page_uid=r.source_page_uid, target_page_uid=r.target_page_uid,
                    target_identifier=r.target_identifier,
                    resolution_status=r.resolution_status, provenance=r.provenance,
                )
                for r in (*graph.relationships, *graph.unresolved)
            ),
            key=lambda r: (r.source_page_uid, r.target_page_uid or "", r.edge_type, r.dedupe_key),
        )
    )
    drawings: list[DrawingModel] = []
    for puid in sorted(page_uids):
        drawings.append(
            build_drawing_model(
                db, run_id, puid,
                index_store=index_store, visual_store=visual_store,
                visual_run_id=visual_run_id, default_unit=default_unit,
                max_native_spans=max_native_spans, max_questions=max_questions,
                relationships=tuple(
                    r for r in rels
                    if r.source_page_uid == puid or r.target_page_uid == puid
                ),
            )
        )
    all_questions = tuple(
        sorted((q for d in drawings for q in d.questions), key=lambda q: q.question_id)
    )
    return CollectionModel(
        model_version=DRAWING_MODEL_VERSION, run_id=run_id,
        drawings=tuple(drawings), relationships=rels, questions=all_questions,
    )


# ---------------------------------------------------------------------------
# Envelope projection (canonical evidence -> provenance-complete envelopes)
# ---------------------------------------------------------------------------


# Observation validation statuses that must never yield a verified fact: a
# rejected/quarantined read is unsupported, and any non-trusted read is at most
# an uncertain observation, regardless of the producer.
_OBSERVATION_REJECTED = frozenset({
    VALID_REJECTED, VALID_SCHEMA_ERROR, VALID_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT, VALID_INCOMPLETE,
})
# Other non-trusted statuses (e.g. contextual_label_not_reference,
# unverified_target_reference) are real readings but at most uncertain.
_OBSERVATION_TRUSTED = frozenset({VALID_OK, VALID_APPROXIMATE, VALID_SHORT_LABEL_SUPPORTED})


def observation_source_bound(page_source_sha256: str | None, obs: Any) -> bool:
    """Whether a stored observation's acquisition is bound to the page's source.

    Phase 9 (per-question coverage, fail closed). A versioned acquisition records
    the exact *source content* the reading was acquired from
    (``acquisition.source_content_fingerprint``). If it is present and disagrees
    with the page's current canonical source SHA-256, the observation was acquired
    from a *different* (e.g. superseded) source revision and must not be trusted to
    resolve an engineering question: a reading of an old revision is not evidence
    about the current one. A legacy observation with no acquisition at all carries
    no source claim and is left unchanged (backwards compatible).

    Failing closed here is what stops a source-mismatched (or stale-revision)
    observation from closing a question or satisfying a requirement.
    """
    acquisition = getattr(obs, "acquisition", None)
    if acquisition is None:
        return True  # legacy observation with no acquisition: not comparable
    if not isinstance(acquisition, Mapping):
        # A malformed (present but non-mapping) acquisition cannot be verified
        # against the source: fail closed rather than crash the model build.
        return False
    recorded = str(acquisition.get("source_content_fingerprint") or "")
    if not recorded:
        return True
    return bool(page_source_sha256) and recorded == str(page_source_sha256)


def _obs_envelope_level(
    producer_kind: str, validation_status: str, obs_level: str | None, has_proof: bool,
    *, source_ok: bool = True,
) -> str:
    # A rejected/quarantined reading is never a fact, even from a deterministic
    # producer: the deterministic extractor preserves combined/ambiguous tokens as
    # quarantined observations on purpose.
    if validation_status in _OBSERVATION_REJECTED:
        return EVID_UNSUPPORTED
    if not source_ok:
        # A reading whose acquisition was taken from a different source revision is
        # not evidence about the current source: fail closed to unsupported rather
        # than letting stale/mismatched content satisfy a requirement.
        return EVID_UNSUPPORTED
    if validation_status not in _OBSERVATION_TRUSTED:
        return EVID_UNCERTAIN_OBSERVATION
    if producer_kind in (PRODUCER_DETERMINISTIC, PRODUCER_DETERMINISTIC_SPECIALIST):
        return EVID_VERIFIED_FACT if has_proof else EVID_UNCERTAIN_OBSERVATION
    if obs_level == OBS_EVIDENCE_QUARANTINED:
        return EVID_UNSUPPORTED
    if obs_level == OBS_EVIDENCE_INFERENCE:
        return EVID_UNCERTAIN_OBSERVATION
    return EVID_AI_SUPPORTED_CANDIDATE


def _proof_from_observation(
    model: DrawingModel, obs: ObservationEvidence, producer_kind: str,
    *, source_ok: bool = True,
) -> CorroborationProof | None:
    """A replayable proof, only for a trusted deterministic reading of native text.

    A model-produced claim is never given a corroboration proof here: the
    deterministic re-derivation that could corroborate it is a separate step, and
    the envelope must not advertise a proof it did not obtain. A quarantined or
    otherwise non-trusted reading likewise gets no proof, and a reading acquired
    from a different source revision gets none either (it is not evidence about the
    current source).
    """
    if not source_ok:
        return None
    if producer_kind not in (PRODUCER_DETERMINISTIC, PRODUCER_DETERMINISTIC_SPECIALIST):
        return None
    if obs.validation_status not in _OBSERVATION_TRUSTED:
        return None
    if not (obs.text_seen or "").strip() or obs.coordinate_approximate:
        return None
    # A deterministic read of a native span: replayable by re-reading the span at
    # the stored coordinate on the recorded source fingerprint.
    return CorroborationProof(
        page_uid=model.page_uid,
        source_file_sha256=model.source_file_sha256,
        matched_text=obs.text_seen,
        method="deterministic_native_span",
        x0=obs.pdf_x, y0=obs.pdf_y,
    )


def _drawing_envelopes(model: DrawingModel) -> list[EvidenceEnvelope]:
    out: list[EvidenceEnvelope] = []
    sha = model.source_file_sha256
    det = ProducerIdentity(kind=PRODUCER_DETERMINISTIC)

    for d in model.dimensions:
        proof = CorroborationProof(
            page_uid=model.page_uid, source_file_sha256=sha, matched_text=d.raw_value,
            method="deterministic_native_span", x0=d.pdf_x, y0=d.pdf_y,
        )
        out.append(
            EvidenceEnvelope(
                run_id=model.run_id, page_uid=model.page_uid,
                evidence_kind=EVK_NATIVE_DIMENSION, source_file_sha256=sha,
                claim=d.to_dict(), producer=det, normalized_value=d.normalized_value(),
                subject_key=d.element_identifier,
                source_refs=(
                    SourceRef(
                        evidence_kind=EVK_NATIVE_DIMENSION, page_uid=model.page_uid,
                        source_file_sha256=sha, text=d.raw_value,
                        x0=d.pdf_x, y0=d.pdf_y, role=d.basis,
                    ),
                ),
                corroboration_proofs=(proof,),
                decode_method="deterministic",
                evidence_level=(
                    EVID_VERIFIED_FACT
                    if (d.comparable and bool(d.raw_value)
                        and d.validation_status not in VALID_UNTRUSTED)
                    else EVID_UNCERTAIN_OBSERVATION
                ),
                confidence="high",
                validation={"validation_status": d.validation_status, "comparable": d.comparable},
            )
        )

    for m in model.markers:
        out.append(
            EvidenceEnvelope(
                run_id=model.run_id, page_uid=model.page_uid,
                evidence_kind=EVK_DRAWING_MARKER, source_file_sha256=sha,
                claim=m.to_dict(), producer=det,
                normalized_value=f"{m.marker_kind}|{m.marker_label or ''}",
                subject_key=m.marker_key,
                source_refs=(
                    SourceRef(
                        evidence_kind=EVK_DRAWING_MARKER, page_uid=model.page_uid,
                        source_file_sha256=sha, text=m.raw_text,
                        x0=m.x0, y0=m.y0, x1=m.x1, y1=m.y1,
                    ),
                ),
                corroboration_proofs=(
                    CorroborationProof(
                        page_uid=model.page_uid, source_file_sha256=sha,
                        matched_text=m.marker_label or m.raw_text or "",
                        method="located_marker_glyph", x0=m.x0, y0=m.y0,
                    ),
                ),
                evidence_level=(
                    EVID_VERIFIED_FACT
                    if (m.marker_label or m.raw_text)
                    else EVID_UNCERTAIN_OBSERVATION
                ),
                validation={"marker_kind": m.marker_kind},
            )
        )

    for r in model.references:
        out.append(
            EvidenceEnvelope(
                run_id=model.run_id, page_uid=model.page_uid,
                evidence_kind=EVK_DRAWING_REFERENCE, source_file_sha256=sha,
                claim=r.to_dict(), producer=det,
                normalized_value=r.normalized_identifier,
                subject_key=r.reference_key,
                source_refs=(
                    SourceRef(
                        evidence_kind=EVK_DRAWING_REFERENCE, page_uid=model.page_uid,
                        source_file_sha256=sha, text=r.raw_identifier,
                        x0=r.x0, y0=r.y0, x1=r.x1, y1=r.y1,
                    ),
                ),
                corroboration_proofs=(
                    CorroborationProof(
                        page_uid=model.page_uid, source_file_sha256=sha,
                        matched_text=r.raw_identifier, method="printed_reference_text",
                        x0=r.x0, y0=r.y0,
                    ),
                ),
                # An unresolved reference is honestly not a verified fact.
                evidence_level=(
                    EVID_VERIFIED_FACT
                    if (not r.unresolved and bool(r.raw_identifier))
                    else EVID_UNCERTAIN_OBSERVATION
                ),
                validation={"resolution_status": r.resolution_status},
            )
        )

    for obs in model.observations:
        producer = obs.producer
        source_ok = observation_source_bound(model.source_file_sha256, obs)
        proof = _proof_from_observation(model, obs, producer.kind, source_ok=source_ok)
        level = _obs_envelope_level(
            producer.kind, obs.validation_status, obs.evidence_level,
            proof is not None, source_ok=source_ok,
        )
        out.append(
            EvidenceEnvelope(
                run_id=model.run_id, page_uid=model.page_uid,
                evidence_kind=EVK_VISUAL_OBSERVATION, source_file_sha256=sha,
                claim=obs.to_dict(), producer=producer,
                normalized_value=f"{obs.observation_type}|{obs.text_seen or ''}",
                subject_key=obs.element_identifier or obs.identity_key,
                source_refs=(
                    SourceRef(
                        evidence_kind=EVK_VISUAL_OBSERVATION, page_uid=model.page_uid,
                        source_file_sha256=sha, text=obs.text_seen,
                        x0=obs.pdf_x, y0=obs.pdf_y,
                    ),
                ),
                corroboration_proofs=(proof,) if proof else (),
                decode_method="parsed",
                evidence_level=level,
                confidence=obs.confidence,
                uncertainty=obs.uncertainty,
                validation={
                    "validation_status": obs.validation_status,
                    "recognition_basis": obs.recognition_basis,
                    "coordinate_approximate": obs.coordinate_approximate,
                    # Phase 9 (A1): the versioned acquisition provenance
                    # distinguishes an overview-derived reading from a
                    # localized-crop-derived reading of the same claim.
                    "acquisition": obs.acquisition,
                },
            )
        )
    return out


def drawing_envelopes(model: DrawingModel) -> tuple[EvidenceEnvelope, ...]:
    """Public accessor for a single page's provenance-complete envelopes.

    A thin, read-only wrapper over the same projection
    :meth:`CollectionModel.envelope_list` uses, so a caller that has one page's
    model does not need to build a whole collection to reach its envelopes.
    """
    return tuple(_drawing_envelopes(model))
