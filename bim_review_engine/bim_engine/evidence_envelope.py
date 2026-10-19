"""V2 canonical engineering evidence — the provenance-complete evidence envelope.

This module is the *foundation* for the shared-evidence layer described in
``ARCHITECTURE_V2.md`` §G (and Specialist E's controls C1–C4). It adds **no
table, no migration, no scheduler and no provider gate**: it is a pure,
dependency-light value layer that describes one immutable engineering-evidence
claim together with:

* *what it is* — a stable **identity key** over
  ``run, source_file_sha256, page_uid, evidence_kind, normalized_value,
  relationship_edge`` (stable across re-analysis, and revision-safe because the
  source content hash is part of it);
* *how it was produced* — a **generation key** over the producer
  (provider/model/model-version/prompt-version/skill-id/skill-version/schema);
* *where it came from* — immutable ``SourceRef`` rows (page uid, source file
  hash, span/anchor address, bbox, matched text);
* *that it is independently corroborated* — replayable ``CorroborationProof``
  objects (the exact matched source text + span + file hash), replacing a bare
  ``native_text_corroborated`` boolean with something a reviewer can re-derive
  from the source;
* *who may assert it* — the frozen "who may confirm what" matrix
  (``ARCHITECTURE_V2.md`` §F.4).

Invariants enforced here (never relaxed):

* an AI assertion is never a verified engineering fact
  (``PRODUCER_MODEL`` may not set ``EVID_VERIFIED_FACT``);
* an accepted extraction never implies an accepted interpretation (the envelope
  carries evidence *level*, not a conclusion; only a human review event yields a
  conclusion);
* ``verified_fact`` requires a replayable corroboration proof, not a boolean;
* the orchestrator/synthesis producer may rank, link, merge and raise questions
  but may **never** raise an evidence level;
* merge happens on identity, invalidation on generation (or source fingerprint)
  change;
* missing evidence stays distinguishable from confirmed absence.

Everything is pure and offline; the module reads no database and calls no model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
)
from .index_store import stable_hash

# ---------------------------------------------------------------------------
# V2 canonical-evidence vocabulary
#
# These names are owned here rather than in ``bim_engine.constants`` so the V2
# foundation is purely additive and leaves the frozen Phase 5H constants file
# byte-identical (the repository's frozen-artifact guard). ``constants`` remains
# the authority for the pre-existing evidence *levels* (EVID_*) that are reused
# unchanged.
# ---------------------------------------------------------------------------

EVIDENCE_LEVELS = (
    EVID_VERIFIED_FACT,
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
)

# The V2 foundation is off by default: legacy behaviour is byte-identical until
# the documented integration/quality gates pass, and the live engine never
# imports these modules on the execution path.
V2_EVIDENCE_FOUNDATION_ENABLED = False

EVIDENCE_ENVELOPE_VERSION = "1.0.0"

# "Who may confirm what" producer kinds (ARCHITECTURE_V2 §F.4, frozen).
PRODUCER_DETERMINISTIC = "deterministic"
PRODUCER_DETERMINISTIC_SPECIALIST = "deterministic_specialist"
PRODUCER_MODEL = "model_perception"
PRODUCER_ORCHESTRATOR = "orchestrator_synthesis"
PRODUCER_HUMAN = "human_reviewer"

# Canonical evidence kinds. VECTOR_GEOMETRY and ANNOTATION are declared but NOT
# persisted by this engine yet (see drawing_model.EVIDENCE_CONTRACT): they are
# the documented extension points, not fabricated evidence.
EVK_NATIVE_TEXT = "native_text"
EVK_DRAWING_IDENTITY = "drawing_identity"
EVK_DRAWING_MARKER = "drawing_marker"
EVK_DRAWING_REFERENCE = "drawing_reference"
EVK_NATIVE_DIMENSION = "native_dimension"
EVK_RELATIONSHIP_EDGE = "relationship_edge"
EVK_VISUAL_OBSERVATION = "visual_observation"
EVK_VISUAL_COMPARISON = "visual_comparison"
EVK_REGION = "region"
EVK_VECTOR_GEOMETRY = "vector_geometry"   # compact dimension subset persisted in page_geometry
EVK_ANNOTATION = "annotation"             # declared extension point (not persisted)

# Region provenance (why a region exists), mirroring visual_regions.source.
REGION_SOURCE_NATIVE = "native_anchor"
REGION_SOURCE_MODEL = "model_request"
REGION_SOURCE_COMPARISON = "comparison_gap"
REGION_SOURCE_COVERAGE = "coverage_gap"

# Unresolved-question lifecycle (ARCHITECTURE_V2 §I.1/§J).
QUESTION_OPEN = "open"
QUESTION_RESOLVED = "resolved"
QUESTION_DEFERRED = "deferred"
QUESTION_NEEDS_HUMAN = "needs_human_review"

# Coverage completeness verdicts for the machine-checkable coverage object.
COVERAGE_COMPLETE = "complete"
COVERAGE_PARTIAL = "partial"
COVERAGE_NOT_COVERED = "not_covered"
COVERAGE_FAILED = "failed"

__all__ = [
    "EVIDENCE_ENVELOPE_VERSION",
    "EVIDENCE_LEVELS",
    "V2_EVIDENCE_FOUNDATION_ENABLED",
    "PRODUCER_DETERMINISTIC",
    "PRODUCER_DETERMINISTIC_SPECIALIST",
    "PRODUCER_MODEL",
    "PRODUCER_ORCHESTRATOR",
    "PRODUCER_HUMAN",
    "EVK_NATIVE_TEXT",
    "EVK_DRAWING_IDENTITY",
    "EVK_DRAWING_MARKER",
    "EVK_DRAWING_REFERENCE",
    "EVK_NATIVE_DIMENSION",
    "EVK_RELATIONSHIP_EDGE",
    "EVK_VISUAL_OBSERVATION",
    "EVK_VISUAL_COMPARISON",
    "EVK_REGION",
    "EVK_VECTOR_GEOMETRY",
    "EVK_ANNOTATION",
    "REGION_SOURCE_NATIVE",
    "REGION_SOURCE_MODEL",
    "REGION_SOURCE_COMPARISON",
    "REGION_SOURCE_COVERAGE",
    "QUESTION_OPEN",
    "QUESTION_RESOLVED",
    "QUESTION_DEFERRED",
    "QUESTION_NEEDS_HUMAN",
    "COVERAGE_COMPLETE",
    "COVERAGE_PARTIAL",
    "COVERAGE_NOT_COVERED",
    "COVERAGE_FAILED",
    "ProducerIdentity",
    "SourceRef",
    "CorroborationProof",
    "EvidenceEnvelope",
    "ReuseDecision",
    "CONFIRMATION_MATRIX",
    "compute_identity_key",
    "compute_generation_key",
    "compute_input_hash",
    "may_set_evidence_level",
    "authority_violations",
    "proof_binding_violations",
    "validate_envelope",
    "materialize_allowed",
    "reuse_decision",
    "can_reuse",
]


@dataclass(frozen=True)
class ProducerIdentity:
    """Who produced a claim, at which generation."""

    kind: str
    provider: str | None = None
    model: str | None = None
    model_version: str | None = None
    prompt_version: str | None = None
    skill_id: str | None = None
    skill_version: str | None = None
    task_id: int | None = None
    response_schema_version: str | None = None

    @property
    def is_model(self) -> bool:
        return self.kind == PRODUCER_MODEL

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "provider": self.provider,
            "model": self.model,
            "model_version": self.model_version,
            "prompt_version": self.prompt_version,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "task_id": self.task_id,
            "response_schema_version": self.response_schema_version,
        }


@dataclass(frozen=True)
class SourceRef:
    """One immutable source location an evidence claim rests on."""

    evidence_kind: str
    page_uid: str
    source_file_sha256: str
    anchor_key: str | None = None
    text: str | None = None
    x0: float | None = None
    y0: float | None = None
    x1: float | None = None
    y1: float | None = None
    role: str | None = None

    @property
    def located(self) -> bool:
        return self.x0 is not None and self.y0 is not None

    def digest(self) -> str:
        return stable_hash(
            "source-ref", self.evidence_kind, self.page_uid, self.source_file_sha256,
            self.anchor_key or "", self.text or "",
            self.x0, self.y0, self.x1, self.y1, self.role or "",
        )

    def to_dict(self) -> dict:
        return {
            "evidence_kind": self.evidence_kind,
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "anchor_key": self.anchor_key,
            "text": self.text,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "role": self.role,
            "located": self.located,
        }


@dataclass(frozen=True)
class CorroborationProof:
    """A *replayable* proof that a claim matches the drawing's own native content.

    This replaces the caller-supplied ``native_text_corroborated`` boolean
    (Specialist E F2): it names the exact matched text, its span address and
    bounding box, and the source file hash, so the corroboration can be
    re-derived from the source instead of trusted as an assertion.
    """

    page_uid: str
    source_file_sha256: str
    matched_text: str
    method: str
    anchor_key: str | None = None
    x0: float | None = None
    y0: float | None = None
    x1: float | None = None
    y1: float | None = None

    def proof_digest(self) -> str:
        return stable_hash(
            "corroboration", self.method, self.page_uid, self.source_file_sha256,
            self.anchor_key or "", self.matched_text, self.x0, self.y0, self.x1, self.y1,
        )

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "matched_text": self.matched_text,
            "method": self.method,
            "anchor_key": self.anchor_key,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "proof_digest": self.proof_digest(),
        }


def compute_identity_key(
    *,
    run_id: str,
    source_file_sha256: str,
    page_uid: str,
    evidence_kind: str,
    normalized_value: str | None,
    subject_key: str | None = None,
    relationship_edge_key: str | None = None,
) -> str:
    """The stable identity of a piece of evidence (what it *is*).

    Because the source content hash is part of the key, two drawing revisions
    can never silently share stale evidence: a changed file/content changes the
    identity. ``subject_key`` (a stable locator such as a marker/reference/anchor
    key or an element identifier) is included so two pieces of evidence that
    share a normalized value but concern different subjects/locations do not
    collide. Generation (prompt/skill/model) is deliberately **excluded** here
    and bound by :func:`compute_generation_key` instead, so identical evidence
    produced by a new generation is *invalidated* rather than merged.
    """
    return stable_hash(
        "evidence-identity", run_id, source_file_sha256, page_uid, evidence_kind,
        normalized_value or "", subject_key or "", relationship_edge_key or "",
    )


def compute_generation_key(producer: ProducerIdentity) -> str:
    """The generation of a claim (how it was produced)."""
    return stable_hash(
        "evidence-generation", producer.kind, producer.provider or "",
        producer.model or "", producer.model_version or "", producer.prompt_version or "",
        producer.skill_id or "", producer.skill_version or "",
        producer.response_schema_version or "",
    )


def compute_input_hash(
    page_uid: str, evidence_kind: str, normalized_value: str | None,
    source_refs: tuple[SourceRef, ...],
) -> str:
    return stable_hash(
        "evidence-input", page_uid, evidence_kind, normalized_value or "",
        tuple(sorted(ref.digest() for ref in source_refs)),
    )


@dataclass(frozen=True)
class EvidenceEnvelope:
    """One immutable, provenance-complete engineering-evidence claim.

    The ``identity_key``, ``generation_key`` and ``input_hash`` are *always*
    derived from the fields in ``__post_init__`` (any supplied value is
    ignored), so a stored key can never contradict the envelope's own data and
    ``dataclasses.replace`` recomputes the affected keys.
    """

    run_id: str
    page_uid: str
    evidence_kind: str
    source_file_sha256: str
    claim: Mapping[str, Any]
    producer: ProducerIdentity
    identity_key: str = ""
    generation_key: str = ""
    envelope_version: str = EVIDENCE_ENVELOPE_VERSION
    normalized_value: str | None = None
    subject_key: str | None = None
    relationship_edge_key: str | None = None
    source_refs: tuple[SourceRef, ...] = ()
    corroboration_proofs: tuple[CorroborationProof, ...] = ()
    input_hash: str = ""
    decode_method: str = "deterministic"
    evidence_level: str = EVID_UNCERTAIN_OBSERVATION
    confidence: str | None = None
    uncertainty: str | None = None
    validation: Mapping[str, Any] = field(default_factory=dict)
    properties: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Keys are always derived from the fields (a supplied value is ignored)
        # so a stored key can never contradict the envelope's own data.
        object.__setattr__(
            self, "identity_key",
            compute_identity_key(
                run_id=self.run_id,
                source_file_sha256=self.source_file_sha256,
                page_uid=self.page_uid,
                evidence_kind=self.evidence_kind,
                normalized_value=self.normalized_value,
                subject_key=self.subject_key,
                relationship_edge_key=self.relationship_edge_key,
            ),
        )
        object.__setattr__(self, "generation_key", compute_generation_key(self.producer))
        object.__setattr__(
            self, "input_hash",
            compute_input_hash(
                self.page_uid, self.evidence_kind, self.normalized_value, self.source_refs
            ),
        )

    @property
    def is_model_derived(self) -> bool:
        return self.producer.kind == PRODUCER_MODEL

    @property
    def has_corroboration_proof(self) -> bool:
        return bool(self.corroboration_proofs)

    def authority_violations(self) -> tuple[str, ...]:
        return authority_violations(self)

    def may_materialize(self) -> bool:
        return materialize_allowed(self)

    def to_dict(self) -> dict:
        return {
            "envelope_version": self.envelope_version,
            "run_id": self.run_id,
            "page_uid": self.page_uid,
            "evidence_kind": self.evidence_kind,
            "source_file_sha256": self.source_file_sha256,
            "normalized_value": self.normalized_value,
            "subject_key": self.subject_key,
            "relationship_edge_key": self.relationship_edge_key,
            "claim": dict(self.claim),
            "identity_key": self.identity_key,
            "generation_key": self.generation_key,
            "input_hash": self.input_hash,
            "decode_method": self.decode_method,
            "evidence_level": self.evidence_level,
            "confidence": self.confidence,
            "uncertainty": self.uncertainty,
            "producer": self.producer.to_dict(),
            "source_refs": [r.to_dict() for r in self.source_refs],
            "corroboration_proofs": [p.to_dict() for p in self.corroboration_proofs],
            "validation": dict(self.validation),
            "properties": dict(self.properties),
            "is_model_derived": self.is_model_derived,
            "may_materialize": self.may_materialize(),
        }


# -- "Who may confirm what" matrix (ARCHITECTURE_V2 §F.4, frozen) ------------

CONFIRMATION_MATRIX: Mapping[str, frozenset[str]] = {
    # Deterministic extraction/rules/comparison may assert a verified fact (with
    # a replayable proof), and may fail closed to uncertain/unsupported.
    PRODUCER_DETERMINISTIC: frozenset(
        {EVID_VERIFIED_FACT, EVID_UNCERTAIN_OBSERVATION, EVID_UNSUPPORTED}
    ),
    # A deterministic specialist re-reading bound source spans may confirm/refute
    # by reading the source, never by restating another producer's claim.
    PRODUCER_DETERMINISTIC_SPECIALIST: frozenset(
        {EVID_VERIFIED_FACT, EVID_UNCERTAIN_OBSERVATION, EVID_UNSUPPORTED}
    ),
    # A model of any kind may produce a candidate or an uncertain observation,
    # and its ungrounded output is classified unsupported — never a fact.
    PRODUCER_MODEL: frozenset(
        {EVID_AI_SUPPORTED_CANDIDATE, EVID_UNCERTAIN_OBSERVATION, EVID_UNSUPPORTED}
    ),
    # The orchestrator/synthesis may rank, link, merge and raise questions, but
    # may never raise an evidence level.
    PRODUCER_ORCHESTRATOR: frozenset(),
    # A human yields a *conclusion* (recorded as a review event), not an evidence
    # level; the evidence layer therefore grants no level to the reviewer.
    PRODUCER_HUMAN: frozenset(),
}


def may_set_evidence_level(producer_kind: str, evidence_level: str) -> bool:
    """Whether a producer kind may set an evidence level (frozen matrix)."""
    return evidence_level in CONFIRMATION_MATRIX.get(producer_kind, frozenset())


def authority_violations(envelope: EvidenceEnvelope) -> tuple[str, ...]:
    """Hard authority violations (who may confirm what). Never softened."""
    out: list[str] = []
    kind = envelope.producer.kind
    if kind not in CONFIRMATION_MATRIX:
        out.append(f"unknown producer kind {kind!r}")
        return tuple(out)
    if envelope.evidence_level not in EVIDENCE_LEVELS:
        out.append(f"unknown evidence level {envelope.evidence_level!r}")
        return tuple(out)
    if not may_set_evidence_level(kind, envelope.evidence_level):
        out.append(
            f"producer {kind!r} may not set evidence level {envelope.evidence_level!r}"
        )
    # Explicit, security-critical restatement of the matrix rule.
    if kind == PRODUCER_MODEL and envelope.evidence_level == EVID_VERIFIED_FACT:
        out.append("a model may never set verified_fact")
    if envelope.evidence_level == EVID_VERIFIED_FACT and not envelope.corroboration_proofs:
        out.append(
            "verified_fact requires a replayable corroboration proof, not an assertion"
        )
    return tuple(out)


def proof_binding_violations(envelope: EvidenceEnvelope) -> tuple[str, ...]:
    """A corroboration proof must bind to *this* envelope's source, not merely exist.

    A proof for a different page or a different source fingerprint (or with no
    matched source text) is not evidence that this claim is corroborated.
    """
    out: list[str] = []
    for proof in envelope.corroboration_proofs:
        if not (proof.matched_text or "").strip():
            out.append("corroboration proof has no matched source text")
        if proof.page_uid != envelope.page_uid:
            out.append("corroboration proof is for a different page")
        if not envelope.source_file_sha256 or (
            proof.source_file_sha256 != envelope.source_file_sha256
        ):
            out.append("corroboration proof is for a different source fingerprint")
    return tuple(out)


def validate_envelope(envelope: EvidenceEnvelope) -> tuple[str, ...]:
    """All structural violations of an envelope (authority + traceability)."""
    out = list(authority_violations(envelope))
    out.extend(proof_binding_violations(envelope))
    if not envelope.page_uid:
        out.append("no page identity; the claim cannot be located")
    if not envelope.source_file_sha256:
        out.append("no source content fingerprint; the claim cannot be revision-bound")
    if not envelope.identity_key:
        out.append("missing identity key")
    if not envelope.generation_key:
        out.append("missing generation key")
    return tuple(out)


def materialize_allowed(envelope: EvidenceEnvelope) -> bool:
    """The envelope-level promotion gate.

    Consumes only the envelope. An unsupported claim never materialises; a
    ``verified_fact`` requires a corroboration proof; an authority violation
    blocks promotion; a model-derived candidate may materialise as a candidate.
    """
    if envelope.evidence_level == EVID_UNSUPPORTED:
        return False
    if envelope.authority_violations():
        return False
    if not envelope.page_uid or not envelope.source_file_sha256:
        # Evidence that cannot be located or revision-bound is never promoted.
        return False
    if envelope.evidence_level == EVID_VERIFIED_FACT:
        if not envelope.corroboration_proofs:
            return False
        if proof_binding_violations(envelope):
            return False
        return True
    return True


@dataclass(frozen=True)
class ReuseDecision:
    """Whether a persisted envelope may be reused for a new requirement."""

    reusable: bool
    reason: str
    identity_match: bool
    generation_match: bool
    source_fingerprint_match: bool
    version_match: bool = True
    input_match: bool = True

    def to_dict(self) -> dict:
        return {
            "reusable": self.reusable,
            "reason": self.reason,
            "identity_match": self.identity_match,
            "generation_match": self.generation_match,
            "source_fingerprint_match": self.source_fingerprint_match,
            "version_match": self.version_match,
            "input_match": self.input_match,
        }


def reuse_decision(
    existing: EvidenceEnvelope | None, candidate: EvidenceEnvelope | None
) -> ReuseDecision:
    """Decide whether persisted evidence is safely reusable for a new consumer.

    Merge on identity; invalidate on source-fingerprint or generation change.
    A changed source content hash (a different drawing revision) invalidates
    reuse; a changed prompt/skill/model generation invalidates reuse even when
    the identity is unchanged.
    """
    if existing is None or candidate is None:
        return ReuseDecision(False, "no persisted evidence to reuse", False, False, False)
    source_match = bool(existing.source_file_sha256) and (
        existing.source_file_sha256 == candidate.source_file_sha256
    )
    identity_match = existing.identity_key == candidate.identity_key
    generation_match = existing.generation_key == candidate.generation_key
    version_match = existing.envelope_version == candidate.envelope_version
    input_match = existing.input_hash == candidate.input_hash
    if not source_match:
        return ReuseDecision(
            False,
            "source content fingerprint changed; persisted evidence is stale for this revision",
            identity_match, generation_match, False,
        )
    if not identity_match:
        return ReuseDecision(
            False, "different evidence identity; this is not the same observation",
            False, generation_match, source_match,
        )
    if not generation_match:
        return ReuseDecision(
            False,
            "producer generation changed (prompt/skill/model/schema); evidence must be re-derived",
            identity_match, False, source_match,
        )
    if not version_match:
        return ReuseDecision(
            False, "envelope contract version changed; reuse is unsafe",
            identity_match, generation_match, source_match, False, input_match,
        )
    if not input_match:
        return ReuseDecision(
            False, "recorded source binding changed; evidence must be re-derived",
            identity_match, generation_match, source_match, version_match, False,
        )
    return ReuseDecision(
        True,
        "identity, generation and source binding match; persisted evidence is reusable "
        "without re-perception",
        True, True, True, True, True,
    )


def can_reuse(
    existing: EvidenceEnvelope | None, candidate: EvidenceEnvelope | None
) -> bool:
    return reuse_decision(existing, candidate).reusable
