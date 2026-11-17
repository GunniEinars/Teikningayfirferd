"""V2 Phase 2 — replayable semantic corroboration.

Phase 1 established that a :class:`~bim_engine.evidence_envelope.CorroborationProof`
binds a claim to a source *location* (page uid, file hash, span/anchor, bbox and
the matched text). That proves **presence and binding** — it does not by itself
prove that the claim **agrees** with what the source actually says. Phase 2 adds
the missing layer: a narrowly scoped, deterministic, replayable verification that
re-derives the claim from the drawing's own native evidence and only reports
``verified`` when the re-derivation agrees on every required aspect.

Scope, stated exactly
---------------------
Each proof type is authorized to verify **only** these claim kinds, and each
checks exactly the listed aspects:

* ``dimension_native_replay`` → ``native_dimension``. Checks: the printed
  measurement is a *single* measurement and is located on the bound source span
  (source identified); the unit/normalisation is re-derived (from the printed unit
  or the drawing set's declared default) and must equal the claim (units valid);
  the element/property/direction binding is re-derived from the page's own axis
  geometry and must equal the claim (entity binding); the page/source fingerprint
  and proof binding must match (provenance bound); the normalised value must equal
  the re-derived value (semantic agreement).
* ``reference_native_text_replay`` → ``drawing_reference``. The raw identifier must
  appear as native text at the bound location; its normalisation must be
  reproducible; a *resolved* reference must point at a page whose identity actually
  matches — an unresolved reference is never verified.
* ``marker_native_text_replay`` → ``drawing_marker``. The marker label/glyph must
  appear as native text at the bound bbox, and its kind must be determinable
  (a glyph-less marker is only ever ``uncertain``).
* ``identity_titleblock_replay`` → ``drawing_identity``. The identifier must appear
  in the page's native text and agree with the persisted identity row.
* ``relationship_edge_replay`` → ``relationship_edge``. A resolved edge must exist
  in the persisted relationship graph between exactly those pages; an unresolved
  claim is never verified.
* ``observation_native_replay`` → ``visual_observation``. A *deterministic*
  observation that reads a native measurement (the dimension-consistency skill's
  persisted reading) must be a single measurement located on the page whose
  element/property/unit/value equal the deterministic re-derivation. A
  deterministic observation that is not a native measurement is ``uncertain``.

Everything else is **unprovable by construction** and fails closed: this module
never returns ``verified`` for an evidence kind it has no proof type for, and
never for a model-produced claim, an ambiguous measurement, or a missing source.
A claim that cannot be verified is reported as ``uncertain``/``unsupported``/
``unprovable`` — it is never silently promoted to ``verified_fact``.

Outcome semantics (fail closed): ``refuted`` means the source *contradicts* the
claim; ``uncertain`` means agreement *could not be established*; ``unsupported``
means the producer is not authorized for this proof; ``unprovable`` means no proof
type exists for the claim kind. Only ``verified`` permits promotion.

The module is pure apart from read-only SELECTs: it writes nothing, calls no
model, and is deterministic (equal inputs yield an equal ``to_dict`` digest).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from .constants import (
    AMBIGUOUS,
    EVID_VERIFIED_FACT,
    INSUFFICIENT,
    MARKER_DETAIL,
    MARKER_SECTION,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
)
from .cross_drawing import RELATIONSHIP_EDGE_TYPES
from .drawing_model import CollectionModel
from .evidence_envelope import (
    EVK_DRAWING_IDENTITY,
    EVK_DRAWING_MARKER,
    EVK_DRAWING_REFERENCE,
    EVK_NATIVE_DIMENSION,
    EVK_RELATIONSHIP_EDGE,
    EVK_VISUAL_OBSERVATION,
    PRODUCER_DETERMINISTIC,
    PRODUCER_DETERMINISTIC_SPECIALIST,
    EvidenceEnvelope,
    materialize_allowed,
    proof_binding_violations,
)
from .index_store import IndexStore, stable_hash
from .profiles import norm_identifier
from .skill_dimension import (
    classify_dimension_text,
    detect_default_unit,
    extract_native_dimensions,
    normalize_dimension_quantity,
)
from .storage import Database
from .visual_comparison import Quantity

#: 1.1.0 (EV-15B-8J): identity claims are verified against the identity guard's
#: effective view, so a rejected sheet number cannot bind a page.
SEMANTIC_VERIFICATION_VERSION = "1.1.0"

# -- outcomes ---------------------------------------------------------------
SEMANTIC_VERIFIED = "verified"
SEMANTIC_REFUTED = "refuted"
SEMANTIC_UNCERTAIN = "uncertain"
SEMANTIC_UNSUPPORTED = "unsupported"
SEMANTIC_UNPROVABLE = "unprovable"

# -- proof types ------------------------------------------------------------
PROOF_DIMENSION_NATIVE_REPLAY = "dimension_native_replay"
PROOF_REFERENCE_NATIVE_TEXT = "reference_native_text_replay"
PROOF_MARKER_NATIVE_TEXT = "marker_native_text_replay"
PROOF_IDENTITY_TITLEBLOCK = "identity_titleblock_replay"
PROOF_RELATIONSHIP_EDGE = "relationship_edge_replay"
# A deterministic observation that reads a native measurement (e.g. the
# dimension-consistency skill's persisted reading) is verified by the same native
# replay: the observed text must be a single measurement, located on the page, and
# its element/property/unit/value must equal the deterministic re-derivation.
PROOF_OBSERVATION_NATIVE_REPLAY = "observation_native_replay"

# -- aspects -----------------------------------------------------------------
ASPECT_SOURCE_IDENTIFIED = "source_measurement_identified"
ASPECT_UNIT_NORMALIZATION = "units_and_normalization_valid"
ASPECT_ENTITY_BINDING = "drawing_entity_or_relationship_binding_valid"
ASPECT_PROVENANCE_BOUND = "source_provenance_bound"
ASPECT_SEMANTIC_AGREEMENT = "semantic_agreement_with_claim"

_ALL_ASPECTS = (
    ASPECT_SOURCE_IDENTIFIED,
    ASPECT_UNIT_NORMALIZATION,
    ASPECT_ENTITY_BINDING,
    ASPECT_PROVENANCE_BOUND,
    ASPECT_SEMANTIC_AGREEMENT,
)

# Exactly which claim kind each proof type may verify (frozen capability set).
PROOF_CAPABILITIES: Mapping[str, frozenset[str]] = {
    PROOF_DIMENSION_NATIVE_REPLAY: frozenset({EVK_NATIVE_DIMENSION}),
    PROOF_REFERENCE_NATIVE_TEXT: frozenset({EVK_DRAWING_REFERENCE}),
    PROOF_MARKER_NATIVE_TEXT: frozenset({EVK_DRAWING_MARKER}),
    PROOF_IDENTITY_TITLEBLOCK: frozenset({EVK_DRAWING_IDENTITY}),
    PROOF_RELATIONSHIP_EDGE: frozenset({EVK_RELATIONSHIP_EDGE}),
    PROOF_OBSERVATION_NATIVE_REPLAY: frozenset({EVK_VISUAL_OBSERVATION}),
}

# The claim kinds for which a semantic proof type exists.
VERIFIABLE_EVIDENCE_KINDS: frozenset[str] = frozenset(
    k for kinds in PROOF_CAPABILITIES.values() for k in kinds
)

# The mandatory aspects per proof type (all of them must hold to verify).
REQUIRED_ASPECTS: Mapping[str, frozenset[str]] = {
    PROOF_DIMENSION_NATIVE_REPLAY: frozenset(_ALL_ASPECTS),
    PROOF_REFERENCE_NATIVE_TEXT: frozenset(
        {ASPECT_SOURCE_IDENTIFIED, ASPECT_UNIT_NORMALIZATION, ASPECT_PROVENANCE_BOUND,
         ASPECT_SEMANTIC_AGREEMENT}
    ),
    PROOF_MARKER_NATIVE_TEXT: frozenset(
        {ASPECT_SOURCE_IDENTIFIED, ASPECT_ENTITY_BINDING, ASPECT_PROVENANCE_BOUND,
         ASPECT_SEMANTIC_AGREEMENT}
    ),
    PROOF_IDENTITY_TITLEBLOCK: frozenset(
        {ASPECT_SOURCE_IDENTIFIED, ASPECT_ENTITY_BINDING, ASPECT_PROVENANCE_BOUND,
         ASPECT_SEMANTIC_AGREEMENT}
    ),
    PROOF_RELATIONSHIP_EDGE: frozenset(
        {ASPECT_ENTITY_BINDING, ASPECT_PROVENANCE_BOUND, ASPECT_SEMANTIC_AGREEMENT}
    ),
    PROOF_OBSERVATION_NATIVE_REPLAY: frozenset(_ALL_ASPECTS),
}

_KIND_TO_PROOF: Mapping[str, str] = {
    kind: proof for proof, kinds in PROOF_CAPABILITIES.items() for kind in kinds
}

__all__ = [
    "SEMANTIC_VERIFICATION_VERSION",
    "SEMANTIC_VERIFIED",
    "SEMANTIC_REFUTED",
    "SEMANTIC_UNCERTAIN",
    "SEMANTIC_UNSUPPORTED",
    "SEMANTIC_UNPROVABLE",
    "PROOF_DIMENSION_NATIVE_REPLAY",
    "PROOF_REFERENCE_NATIVE_TEXT",
    "PROOF_MARKER_NATIVE_TEXT",
    "PROOF_IDENTITY_TITLEBLOCK",
    "PROOF_RELATIONSHIP_EDGE",
    "PROOF_OBSERVATION_NATIVE_REPLAY",
    "ASPECT_SOURCE_IDENTIFIED",
    "ASPECT_UNIT_NORMALIZATION",
    "ASPECT_ENTITY_BINDING",
    "ASPECT_PROVENANCE_BOUND",
    "ASPECT_SEMANTIC_AGREEMENT",
    "PROOF_CAPABILITIES",
    "VERIFIABLE_EVIDENCE_KINDS",
    "REQUIRED_ASPECTS",
    "proof_type_for",
    "SemanticVerification",
    "verify_evidence_claim",
    "semantic_promotion_allowed",
    "attach_semantic_proof",
    "SemanticEvidenceIndex",
    "verify_collection",
]


def proof_type_for(evidence_kind: str) -> str | None:
    """The proof type authorized to verify this claim kind (or ``None``)."""
    return _KIND_TO_PROOF.get(evidence_kind)


@dataclass(frozen=True)
class SemanticVerification:
    """The outcome of semantically verifying one claim against the source.

    ``verified`` is true only when *every* required aspect for the proof type was
    independently re-derived and agreed. ``verified_aspects``/``missing_aspects``
    make a soft failure explicit; ``violations`` are disagreements with the source
    (refuted) while ``gaps`` are places where agreement could not be established
    (uncertain). ``claim_digest`` binds the verification to the exact claim it was
    computed for, so a verification can never be applied to a different claim.
    """

    identity_key: str
    evidence_kind: str
    proof_type: str | None
    outcome: str
    verified: bool
    claim_digest: str = ""
    verified_aspects: tuple[str, ...] = ()
    missing_aspects: tuple[str, ...] = ()
    violations: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    rederived: Mapping[str, Any] = field(default_factory=dict)

    @property
    def is_verified(self) -> bool:
        return self.verified

    def to_dict(self) -> dict:
        return {
            "identity_key": self.identity_key,
            "evidence_kind": self.evidence_kind,
            "proof_type": self.proof_type,
            "outcome": self.outcome,
            "verified": self.verified,
            "claim_digest": self.claim_digest,
            "verified_aspects": list(self.verified_aspects),
            "missing_aspects": list(self.missing_aspects),
            "violations": list(self.violations),
            "gaps": list(self.gaps),
            "rederived": dict(self.rederived),
        }

    def digest(self) -> str:
        return stable_hash(
            "semantic-verification", SEMANTIC_VERIFICATION_VERSION,
            self.identity_key, self.evidence_kind, self.proof_type or "",
            self.outcome, self.claim_digest, tuple(sorted(self.verified_aspects)),
            tuple(sorted(self.missing_aspects)), tuple(self.violations),
            tuple(self.gaps),
            tuple(sorted((k, repr(v)) for k, v in self.rederived.items())),
        )


def _claim_digest(envelope: EvidenceEnvelope) -> str:
    return stable_hash(
        "semantic-claim", envelope.evidence_kind,
        tuple(sorted((k, repr(v)) for k, v in envelope.claim.items())),
        envelope.normalized_value or "", envelope.subject_key or "",
    )


# ---------------------------------------------------------------------------
# Small deterministic helpers
# ---------------------------------------------------------------------------


def _terminal(
    envelope: EvidenceEnvelope, outcome: str, reason: str
) -> SemanticVerification:
    return SemanticVerification(
        identity_key=envelope.identity_key,
        evidence_kind=envelope.evidence_kind,
        proof_type=None,
        outcome=outcome,
        verified=False,
        claim_digest=_claim_digest(envelope),
        verified_aspects=(),
        missing_aspects=(),
        violations=(),
        gaps=(reason,),
    )


def _producer_terminal(
    envelope: EvidenceEnvelope, proof_type: str
) -> SemanticVerification | None:
    """Fail closed for a non-deterministic producer (checked by every verifier)."""
    if _producer_is_deterministic(envelope):
        return None
    return SemanticVerification(
        identity_key=envelope.identity_key,
        evidence_kind=envelope.evidence_kind,
        proof_type=proof_type,
        outcome=SEMANTIC_UNSUPPORTED,
        verified=False,
        claim_digest=_claim_digest(envelope),
        violations=(),
        gaps=(
            "only a deterministic producer can be semantically verified by native "
            "replay",
        ),
    )


def _finish(
    envelope: EvidenceEnvelope,
    proof_type: str,
    aspects: set[str],
    required: frozenset[str],
    violations: list[str],
    gaps: list[str],
    rederived: Mapping[str, Any] | None = None,
) -> SemanticVerification:
    """Assemble a verification, failing closed.

    ``violations`` are disagreements with the source (→ ``refuted``); ``gaps``
    are places where agreement could not be established at all (→ ``uncertain``).
    A claim verifies only when there is no violation and no gap and every required
    aspect was independently re-derived.
    """
    missing = tuple(sorted(required - aspects))
    if violations:
        outcome = SEMANTIC_REFUTED
    elif gaps:
        outcome = SEMANTIC_UNCERTAIN
    elif required <= aspects:
        outcome = SEMANTIC_VERIFIED
    else:
        outcome = SEMANTIC_UNCERTAIN
    return SemanticVerification(
        identity_key=envelope.identity_key,
        evidence_kind=envelope.evidence_kind,
        proof_type=proof_type,
        outcome=outcome,
        verified=outcome == SEMANTIC_VERIFIED,
        claim_digest=_claim_digest(envelope),
        verified_aspects=tuple(sorted(aspects)),
        missing_aspects=missing,
        violations=tuple(violations),
        gaps=tuple(gaps),
        rederived=dict(rederived or {}),
    )


def _close(a: float, b: float, *, rel: float = 1e-6, abs_tol: float = 1e-6) -> bool:
    return abs(a - b) <= max(abs_tol, rel * max(abs(a), abs(b)))


def _page_row(db: Database, page_uid: str):
    return db.conn.execute("SELECT * FROM pages WHERE page_uid = ?", (page_uid,)).fetchone()


def _span_rows(db: Database, page_uid: str):
    return db.conn.execute(
        "SELECT block_no, line_no, span_no, text, x0, y0, x1, y1 "
        "FROM text_spans WHERE page_uid = ? ORDER BY block_no, line_no, span_no",
        (page_uid,),
    ).fetchall()


_UNSET = object()


class _VerifyContext:
    """Per-operation, read-only derivation cache.

    A context lives for exactly one verification operation — a single
    :func:`verify_evidence_claim` call, or one :func:`verify_collection` call — and
    only memoises reads. Page-derived values are re-derived from the page's own
    source fingerprint (the page row's ``sha256``), so evidence from a different
    source revision can never be mixed into a verification.
    """

    def __init__(self, db: Database, run_id: str):
        self.db = db
        self.run_id = run_id
        self._pages: dict[str, Any] = {}
        self._spans: dict[str, Any] = {}
        self._identities: dict[str, Any] = {}
        self._dimensions: dict[tuple[str, str], Any] = {}
        self._default_unit: Any = _UNSET

    def page(self, page_uid: str):
        if page_uid not in self._pages:
            self._pages[page_uid] = _page_row(self.db, page_uid)
        return self._pages[page_uid]

    def spans(self, page_uid: str):
        if page_uid not in self._spans:
            self._spans[page_uid] = _span_rows(self.db, page_uid)
        return self._spans[page_uid]

    def identity(self, page_uid: str):
        if page_uid not in self._identities:
            from .identity_guard import effective_identity

            row = IndexStore(self.db).get_identity_for_page(self.run_id, page_uid)
            # EV-15B-8J: the guard's effective view; a rejected sheet number is
            # treated like no number by every verification path here.
            self._identities[page_uid] = (
                effective_identity(row) if row is not None else None
            )
        return self._identities[page_uid]

    def default_unit(self) -> str | None:
        if self._default_unit is _UNSET:
            self._default_unit = detect_default_unit(self.db, self.run_id)
        return self._default_unit

    def dimensions(self, page_uid: str):
        row = self.page(page_uid)
        sha = str(row["sha256"]) if row is not None else ""
        key = (page_uid, sha)
        if key not in self._dimensions:
            identity = self.identity(page_uid)
            source_identifier = identity["full_identifier"] if identity else None
            self._dimensions[key] = extract_native_dimensions(
                self.db, self.run_id, page_uid, source_identifier,
                default_unit=self.default_unit(),
            )
        return self._dimensions[key]


def _find_text_at(spans, text: str, cx: float | None, cy: float | None, tol: float = 2.5):
    """The source span whose text equals ``text`` and centre matches (cx, cy).

    When no coordinates are supplied, only the text must match. Matching both
    text *and* location is what distinguishes a located measurement from the same
    digits appearing elsewhere on the sheet.
    """
    want = (text or "").strip()
    for s in spans:
        if (s["text"] or "").strip() != want:
            continue
        if cx is None or cy is None:
            return s
        scx = (float(s["x0"]) + float(s["x1"])) / 2.0
        scy = (float(s["y0"]) + float(s["y1"])) / 2.0
        if abs(scx - cx) <= tol and abs(scy - cy) <= tol:
            return s
    return None


def _claim_bbox(claim: Mapping[str, Any]) -> tuple[float, float, float, float] | None:
    """The claim's bound source box, or ``None`` when any coordinate is absent."""
    vals = [claim.get(k) for k in ("x0", "y0", "x1", "y1")]
    if any(not isinstance(v, (int, float)) for v in vals):
        return None
    return (float(vals[0]), float(vals[1]), float(vals[2]), float(vals[3]))


def _bbox_overlaps(a, b, tol: float = 4.0) -> bool:
    return not (
        a[2] < b[0] - tol or a[0] > b[2] + tol
        or a[3] < b[1] - tol or a[1] > b[3] + tol
    )


def _text_within_box(spans, box, normalized_target: str) -> bool:
    """Whether ``normalized_target`` is printed by spans overlapping ``box``.

    Scoping the (possibly multi-span) identifier to the bound box is what makes a
    reference location-bound: an identifier printed elsewhere on the sheet does
    not satisfy it. Spans without usable coordinates are ignored (fail closed).
    """
    if not normalized_target:
        return False
    parts: list[str] = []
    for s in sorted(
        spans, key=lambda r: (float(r["x0"] or 0.0), float(r["y0"] or 0.0))
    ):
        try:
            sb = (float(s["x0"]), float(s["y0"]), float(s["x1"]), float(s["y1"]))
        except (TypeError, ValueError):
            continue
        if _bbox_overlaps(sb, box):
            parts.append(s["text"] or "")
    return normalized_target in norm_identifier(" ".join(parts))


def _unit_normalize(quantity: Quantity, default_unit: str | None):
    """Re-derive ``(unit, value, unit_basis)`` via the extractor's shared rule.

    The arithmetic conversion is shared with the extractor so verification can
    never drift; the verifier still independently classifies the text, locates the
    source span, re-derives the entity binding and compares the normalised value.
    """
    unit, value, _family, unit_basis = normalize_dimension_quantity(
        quantity, default_unit
    )
    return unit, value, unit_basis


def _norm_unit(unit: Any) -> str:
    return str(unit or "").strip().lower()


# ---------------------------------------------------------------------------
# Per-kind verifiers
# ---------------------------------------------------------------------------


def _producer_is_deterministic(envelope: EvidenceEnvelope) -> bool:
    return envelope.producer.kind in (
        PRODUCER_DETERMINISTIC, PRODUCER_DETERMINISTIC_SPECIALIST
    )


def _provenance_ok(db, envelope, page) -> tuple[bool, list[str]]:
    violations: list[str] = []
    if page is None:
        violations.append("the claim's page does not exist in the run")
        return False, violations
    if not envelope.source_file_sha256:
        violations.append("the claim has no source content fingerprint")
    elif str(page["sha256"] or "") != envelope.source_file_sha256:
        violations.append(
            "the claim is bound to a different source fingerprint than the page"
        )
    violations.extend(proof_binding_violations(envelope))
    if not envelope.source_refs:
        violations.append("the claim has no source reference binding")
    return (not violations), violations


def _verify_dimension(ctx, envelope) -> SemanticVerification:
    proof = PROOF_DIMENSION_NATIVE_REPLAY
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    rederived: dict[str, Any] = {}
    claim = dict(envelope.claim)
    raw = str(claim.get("raw_value") or "")
    claimed_value = _as_float(claim.get("value"))
    claimed_unit = _norm_unit(claim.get("unit"))
    claimed_element = claim.get("element_identifier")
    claimed_direction = claim.get("direction")
    claimed_property = claim.get("property_name")
    cx = _as_float(claim.get("pdf_x"))
    cy = _as_float(claim.get("pdf_y"))

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    # (1) source measurement identified: the exact printed text is on the page at
    # the claimed location.
    spans = ctx.spans(envelope.page_uid)
    located = cx is not None and cy is not None
    if not located:
        gaps.append("the claim has no usable source location")
    elif _find_text_at(spans, raw, cx, cy) is None:
        gaps.append("no native source span matches the claimed measurement and location")
    else:
        aspects.add(ASPECT_SOURCE_IDENTIFIED)

    # (2) units and normalisation re-derived.
    classified = classify_dimension_text(raw)
    if classified.kind != "single" or classified.ambiguous or classified.quantity is None:
        gaps.append(
            "the printed measurement is not a single unambiguous measurement "
            f"({classified.reason})"
        )
    else:
        default_unit = ctx.default_unit()
        unit, value, unit_basis = _unit_normalize(classified.quantity, default_unit)
        rederived.update(
            {"unit": unit, "value": value, "unit_basis": unit_basis,
             "declared_default_unit": default_unit}
        )
        if _norm_unit(unit) != claimed_unit:
            violations.append(
                f"re-derived unit {unit!r} disagrees with the claimed unit "
                f"{claim.get('unit')!r}"
            )
        elif claimed_value is None or not _close(value, claimed_value):
            violations.append(
                f"re-derived value {value!r} disagrees with the claimed value "
                f"{claimed_value!r}"
            )
        else:
            aspects.add(ASPECT_UNIT_NORMALIZATION)

    # (3) entity binding re-derived from the page's own axis geometry.
    rederived_dims = ctx.dimensions(envelope.page_uid) if located else []
    match = None
    for d in rederived_dims:
        if d.raw_value.strip() != raw.strip():
            continue
        if cx is not None and cy is not None:
            if abs(d.pdf_x - cx) > 2.5 or abs(d.pdf_y - cy) > 2.5:
                continue
        match = d
        break
    if match is None:
        gaps.append(
            "the deterministic re-derivation did not reproduce the claimed reading"
        )
    else:
        rederived.update(
            {"element_identifier": match.element_identifier,
             "direction": match.direction, "property_name": match.property_name}
        )
        if match.element_identifier != claimed_element:
            violations.append(
                f"re-derived element {match.element_identifier!r} disagrees with the "
                f"claimed element {claimed_element!r}"
            )
        elif match.direction != claimed_direction:
            violations.append(
                f"re-derived direction {match.direction!r} disagrees with the claimed "
                f"direction {claimed_direction!r}"
            )
        elif match.property_name != claimed_property:
            violations.append(
                f"re-derived property {match.property_name!r} disagrees with the "
                f"claimed property {claimed_property!r}"
            )
        else:
            aspects.add(ASPECT_ENTITY_BINDING)

    # (4) semantic agreement: the normalised claim value equals the re-derived one.
    if ASPECT_UNIT_NORMALIZATION in aspects and match is not None:
        recomputed_norm = (
            f"{match.element_identifier or ''}|{match.property_name}|{match.direction}|"
            f"{round(match.value, 3):g}{match.unit}"
        )
        rederived["normalized_value"] = recomputed_norm
        if recomputed_norm != (envelope.normalized_value or ""):
            violations.append(
                "the claim's normalised value does not equal the re-derived value"
            )
        else:
            aspects.add(ASPECT_SEMANTIC_AGREEMENT)

    return _finish(envelope, proof, aspects, required, violations, gaps, rederived)


def _page_resolves_to(ctx, target_page_uid: str, normalized_identifier: str) -> bool:
    row = ctx.identity(target_page_uid)
    if row is None:
        return False
    return normalized_identifier in (
        norm_identifier(row["normalized_identifier"]),
        norm_identifier(row["full_identifier"]),
    )


def _verify_reference(ctx, envelope) -> SemanticVerification:
    proof = PROOF_REFERENCE_NATIVE_TEXT
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    claim = dict(envelope.claim)
    raw = str(claim.get("raw_identifier") or "")
    claimed_norm = str(claim.get("normalized_identifier") or "")
    status = str(claim.get("resolution_status") or "")
    target_page = claim.get("resolved_target_page_uid")

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    # The identifier must be present *at the bound location*; an identifier
    # printed elsewhere on the sheet does not satisfy the claim.
    spans = ctx.spans(envelope.page_uid)
    box = _claim_bbox(claim)
    whole_text = norm_identifier(" ".join((s["text"] or "") for s in spans))
    if box is not None:
        if _text_within_box(spans, box, norm_identifier(raw)):
            aspects.add(ASPECT_SOURCE_IDENTIFIED)
        elif norm_identifier(raw) and norm_identifier(raw) in whole_text:
            violations.append(
                "the reference text is present on the page but not at the bound location"
            )
        else:
            gaps.append("the reference text is not present in the page's native text")
    else:
        span = _find_text_at(spans, raw, None, None)
        if span is not None:
            aspects.add(ASPECT_SOURCE_IDENTIFIED)
        else:
            gaps.append(
                "the reference has no bound location and its text was not found"
            )

    if claimed_norm and claimed_norm == norm_identifier(raw):
        aspects.add(ASPECT_UNIT_NORMALIZATION)  # normalisation reproducible
    else:
        violations.append("the reference's normalisation is not reproducible from its text")

    # Semantic agreement: only a genuinely resolved reference verifies; an
    # unresolved/ambiguous reference is uncertain (not a refutation of the sheet).
    if status in (RESOLVED_UNIQUE, RESOLVED_SELF):
        target_ok = True
        if status == RESOLVED_SELF:
            identity_row = ctx.identity(envelope.page_uid)
            target_ok = bool(
                identity_row
                and norm_identifier(identity_row["normalized_identifier"]) == claimed_norm
            )
        elif status == RESOLVED_UNIQUE:
            target_ok = bool(target_page) and _page_resolves_to(
                ctx, str(target_page), claimed_norm
            )
        if target_ok:
            aspects.add(ASPECT_SEMANTIC_AGREEMENT)
        else:
            violations.append(
                "the resolved target does not bind to a page whose identity matches the "
                "reference"
            )
    else:
        reason = {
            AMBIGUOUS: "the reference is ambiguous",
            INSUFFICIENT: "the reference match is insufficient",
            TARGET_ABSENT: "the referenced target is absent",
        }.get(status, f"the reference is unresolved ({status!r})")
        gaps.append(f"{reason}; an unresolved reference is never a verified fact")

    return _finish(envelope, proof, aspects, required, violations, gaps)


_MARKER_KNOWN_KINDS = frozenset({MARKER_SECTION, MARKER_DETAIL})


def _verify_marker(ctx, envelope) -> SemanticVerification:
    proof = PROOF_MARKER_NATIVE_TEXT
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    claim = dict(envelope.claim)
    label = str(claim.get("marker_label") or claim.get("raw_text") or "")
    kind = str(claim.get("marker_kind") or "")

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    spans = ctx.spans(envelope.page_uid)
    box = _claim_bbox(claim)
    if box is not None:
        if _text_within_box(spans, box, norm_identifier(label)):
            aspects.add(ASPECT_SOURCE_IDENTIFIED)
        else:
            gaps.append("the marker label is not present at the bound location")
    else:
        span = _find_text_at(spans, label, None, None)
        if span is not None:
            aspects.add(ASPECT_SOURCE_IDENTIFIED)
        else:
            gaps.append("the marker label is not present in the page's native text")

    # Entity binding re-read from the persisted deterministic marker extraction:
    # a marker kind is never verified from the claim's own string.
    persisted = ctx.db.conn.execute(
        "SELECT marker_kind, marker_label, raw_text, x0, y0, x1, y1 FROM markers "
        "WHERE run_id = ? AND page_uid = ?",
        (ctx.run_id, envelope.page_uid),
    ).fetchall()
    match = None
    for row in persisted:
        if str(row["marker_label"] or row["raw_text"] or "") != label:
            continue
        if box is not None:
            try:
                rb = (float(row["x0"]), float(row["y0"]), float(row["x1"]), float(row["y1"]))
            except (TypeError, ValueError):
                continue
            if not _bbox_overlaps(rb, box):
                continue
        match = row
        break
    if match is None:
        gaps.append("no persisted deterministic marker matches the claimed marker")
    else:
        persisted_kind = str(match["marker_kind"] or "")
        if persisted_kind != kind:
            violations.append(
                f"re-derived marker kind {persisted_kind!r} disagrees with the claimed "
                f"kind {kind!r}"
            )
        elif persisted_kind not in _MARKER_KNOWN_KINDS:
            gaps.append(
                f"the persisted marker kind {persisted_kind!r} is not determinable"
            )
        else:
            aspects.add(ASPECT_ENTITY_BINDING)

    if ASPECT_SOURCE_IDENTIFIED in aspects and ASPECT_ENTITY_BINDING in aspects:
        aspects.add(ASPECT_SEMANTIC_AGREEMENT)

    return _finish(envelope, proof, aspects, required, violations, gaps)


def _verify_identity(ctx, envelope) -> SemanticVerification:
    proof = PROOF_IDENTITY_TITLEBLOCK
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    claim = dict(envelope.claim)
    full = claim.get("full_identifier")
    claimed_norm = norm_identifier(full)

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    joined = norm_identifier(
        " ".join((s["text"] or "") for s in ctx.spans(envelope.page_uid))
    )
    if claimed_norm and claimed_norm in joined:
        aspects.add(ASPECT_SOURCE_IDENTIFIED)
    else:
        violations.append("the claimed identifier does not appear in the page's native text")

    identity_row = ctx.identity(envelope.page_uid)
    if identity_row is not None and (
        norm_identifier(identity_row["full_identifier"]) == claimed_norm
    ):
        aspects.add(ASPECT_ENTITY_BINDING)
    else:
        violations.append(
            "no persisted identity row binds this page to the claimed identifier"
        )

    if ASPECT_SOURCE_IDENTIFIED in aspects and ASPECT_ENTITY_BINDING in aspects:
        aspects.add(ASPECT_SEMANTIC_AGREEMENT)

    return _finish(envelope, proof, aspects, required, violations, gaps)


def _verify_relationship_edge(ctx, envelope) -> SemanticVerification:
    proof = PROOF_RELATIONSHIP_EDGE
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    claim = dict(envelope.claim)
    src = claim.get("source_page_uid")
    dst = claim.get("target_page_uid")
    edge_type = claim.get("edge_type")
    status = str(claim.get("resolution_status") or "")

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    edges = ctx.db.conn.execute(
        """
        SELECT e.edge_type, ns.page_uid AS src, nd.page_uid AS dst
        FROM relationship_edges e
        JOIN relationship_nodes ns ON ns.node_id = e.src_node_id
        JOIN relationship_nodes nd ON nd.node_id = e.dst_node_id
        WHERE e.run_id = ?
        """,
        (ctx.run_id,),
    ).fetchall()
    if edge_type not in RELATIONSHIP_EDGE_TYPES:
        violations.append(
            "the claimed edge type is not an admitted comparison relationship edge"
        )
        edges = []
    present = any(
        e["edge_type"] == edge_type and e["src"] == src and e["dst"] == dst
        for e in edges
    )
    if present:
        aspects.add(ASPECT_ENTITY_BINDING)
    else:
        violations.append(
            "no persisted relationship edge matches the claimed endpoints and type"
        )

    if status in (RESOLVED_UNIQUE, RESOLVED_SELF) and ASPECT_ENTITY_BINDING in aspects:
        aspects.add(ASPECT_SEMANTIC_AGREEMENT)
    else:
        gaps.append(f"the claimed edge is not resolved ({status!r})")

    return _finish(envelope, proof, aspects, required, violations, gaps)


def _as_float(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _observation_value(value: Any) -> float | None:
    """Extract the numeric magnitude from an observation's normalized value.

    A persisted deterministic reading stores its normalised value as a small JSON
    object (``{"family":..., "unit":..., "value":...}``); a model observation may
    store a plain number. Neither is trusted blindly — an unparseable value fails
    closed.
    """
    if isinstance(value, str) and value.strip().startswith("{"):
        import json

        try:
            obj = json.loads(value)
        except (ValueError, TypeError):
            return None
        if isinstance(obj, Mapping):
            return _as_float(obj.get("value"))
        return None
    return _as_float(value)


def _verify_observation(ctx, envelope) -> SemanticVerification:
    """Verify a deterministic observation that reads a native measurement.

    This covers the dimension-consistency skill's persisted readings: the
    observed text must be a *single* measurement located on the page, and its
    element/property/unit/value must equal the deterministic re-derivation. A
    deterministic observation that is not a native measurement cannot be verified
    here (it fails closed to ``uncertain``).
    """
    proof = PROOF_OBSERVATION_NATIVE_REPLAY
    required = REQUIRED_ASPECTS[proof]
    aspects: set[str] = set()
    violations: list[str] = []
    gaps: list[str] = []
    rederived: dict[str, Any] = {}
    claim = dict(envelope.claim)
    text = str(claim.get("text_seen") or "")
    cx = _as_float(claim.get("pdf_x"))
    cy = _as_float(claim.get("pdf_y"))
    claimed_unit = _norm_unit(claim.get("unit"))
    claimed_element = claim.get("element_identifier")
    claimed_property = claim.get("property_name")

    terminal = _producer_terminal(envelope, proof)
    if terminal is not None:
        return terminal
    page = ctx.page(envelope.page_uid)
    prov_ok, prov_violations = _provenance_ok(ctx.db, envelope, page)
    if prov_ok:
        aspects.add(ASPECT_PROVENANCE_BOUND)
    else:
        violations.extend(prov_violations)

    if not text.strip():
        gaps.append("the observation carries no observed text to replay")
        return _finish(envelope, proof, aspects, required, violations, gaps, rederived)

    located = cx is not None and cy is not None
    if not located:
        gaps.append("the observation has no usable source location")
    elif _find_text_at(ctx.spans(envelope.page_uid), text, cx, cy) is None:
        gaps.append("no native source span matches the observed text and location")
    else:
        aspects.add(ASPECT_SOURCE_IDENTIFIED)

    classified = classify_dimension_text(text)
    if classified.kind != "single" or classified.ambiguous or classified.quantity is None:
        gaps.append(
            "the observed text is not a single native measurement; native replay "
            "cannot verify it"
        )
    else:
        default_unit = ctx.default_unit()
        unit, value, unit_basis = _unit_normalize(classified.quantity, default_unit)
        rederived.update(
            {"unit": unit, "value": value, "unit_basis": unit_basis,
             "declared_default_unit": default_unit}
        )
        claim_value = _observation_value(claim.get("normalized_value"))
        if _norm_unit(unit) != claimed_unit:
            violations.append(
                f"re-derived unit {unit!r} disagrees with the observed unit "
                f"{claim.get('unit')!r}"
            )
        elif claim_value is None or not _close(value, claim_value):
            gaps.append("the observation's normalised value cannot be re-derived")
        else:
            aspects.add(ASPECT_UNIT_NORMALIZATION)

    rederived_dims = ctx.dimensions(envelope.page_uid) if located else []
    match = None
    for d in rederived_dims:
        if d.raw_value.strip() != text.strip():
            continue
        if cx is not None and cy is not None:
            if abs(d.pdf_x - cx) > 2.5 or abs(d.pdf_y - cy) > 2.5:
                continue
        match = d
        break
    if match is None:
        gaps.append("the deterministic re-derivation did not reproduce the observation")
    else:
        rederived.update(
            {"element_identifier": match.element_identifier,
             "property_name": match.property_name}
        )
        if match.element_identifier != claimed_element:
            violations.append(
                f"re-derived element {match.element_identifier!r} disagrees with the "
                f"observed element {claimed_element!r}"
            )
        elif match.property_name != claimed_property:
            violations.append(
                f"re-derived property {match.property_name!r} disagrees with the "
                f"observed property {claimed_property!r}"
            )
        else:
            aspects.add(ASPECT_ENTITY_BINDING)

    if (ASPECT_UNIT_NORMALIZATION in aspects and ASPECT_SOURCE_IDENTIFIED in aspects
            and ASPECT_ENTITY_BINDING in aspects):
        aspects.add(ASPECT_SEMANTIC_AGREEMENT)

    return _finish(envelope, proof, aspects, required, violations, gaps, rederived)


_VERIFIERS = {
    EVK_NATIVE_DIMENSION: _verify_dimension,
    EVK_DRAWING_REFERENCE: _verify_reference,
    EVK_DRAWING_MARKER: _verify_marker,
    EVK_DRAWING_IDENTITY: _verify_identity,
    EVK_RELATIONSHIP_EDGE: _verify_relationship_edge,
    EVK_VISUAL_OBSERVATION: _verify_observation,
}


def _verify_with(ctx: _VerifyContext, envelope: EvidenceEnvelope) -> SemanticVerification:
    verifier = _VERIFIERS.get(envelope.evidence_kind)
    if verifier is None:
        return _terminal(
            envelope, SEMANTIC_UNPROVABLE,
            f"no semantic proof type is defined for evidence kind "
            f"{envelope.evidence_kind!r}; it fails closed and is never a verified fact",
        )
    return verifier(ctx, envelope)


def verify_evidence_claim(
    db: Database, run_id: str, envelope: EvidenceEnvelope
) -> SemanticVerification:
    """Semantically verify one claim against the drawing's own native evidence.

    Fails closed: an evidence kind with no proof type, a model producer, an
    ambiguous measurement or a missing source never verifies. The derivation cache
    is scoped to this one call.
    """
    return _verify_with(_VerifyContext(db, run_id), envelope)


def semantic_promotion_allowed(
    db: Database,
    run_id: str,
    envelope: EvidenceEnvelope,
    *,
    verification: SemanticVerification | None = None,
) -> bool:
    """Whether the Phase 2 semantic gate permits promoting this claim.

    The structural gate :func:`evidence_envelope.materialize_allowed` must still
    hold. In addition, a ``verified_fact`` is only permitted when a semantic proof
    actually verifies the claim against the source. Any other evidence level is
    governed by the structural gate alone (the semantic gate never *raises* a
    level).
    """
    if not materialize_allowed(envelope):
        return False
    if envelope.evidence_level != EVID_VERIFIED_FACT:
        return True
    # A supplied verification is only trusted when it is bound to *this* claim:
    # same identity, same evidence kind and the same claim content digest. An
    # unbound verification is discarded and recomputed (never trusted blindly).
    if verification is not None and not _verification_binds(envelope, verification):
        verification = None
    check = verification or verify_evidence_claim(db, run_id, envelope)
    return check.verified


def _verification_binds(
    envelope: EvidenceEnvelope, verification: SemanticVerification
) -> bool:
    return (
        verification.identity_key == envelope.identity_key
        and verification.evidence_kind == envelope.evidence_kind
        and verification.claim_digest == _claim_digest(envelope)
    )


def attach_semantic_proof(
    envelope: EvidenceEnvelope, verification: SemanticVerification
) -> EvidenceEnvelope:
    """Return a copy of ``envelope`` carrying the semantic proof in ``properties``.

    The evidence *level* is deliberately untouched: attaching a proof never raises
    a level; only :func:`semantic_promotion_allowed` decides promotion.
    """
    props = dict(envelope.properties)
    props["semantic_verification"] = verification.to_dict()
    return replace(envelope, properties=props)


@dataclass(frozen=True)
class SemanticEvidenceIndex:
    """A deterministic index of semantic verifications for a collection."""

    run_id: str
    verifications: Mapping[str, SemanticVerification]

    def get(self, identity_key: str) -> SemanticVerification | None:
        return self.verifications.get(identity_key)

    @property
    def verified_count(self) -> int:
        return sum(1 for v in self.verifications.values() if v.verified)

    def verified_fact_envelopes(
        self, envelopes: tuple[EvidenceEnvelope, ...]
    ) -> tuple[EvidenceEnvelope, ...]:
        """Those envelopes at ``verified_fact`` whose semantic proof verifies.

        A model-produced claim is never promoted here even if a verification were
        somehow recorded for it: the producer and the structural promotion gate are
        re-checked, not merely the stored verification.
        """
        out = []
        for e in envelopes:
            if e.evidence_level != EVID_VERIFIED_FACT:
                continue
            if not _producer_is_deterministic(e):
                continue
            if not materialize_allowed(e):
                continue
            v = self.verifications.get(e.identity_key)
            if v is not None and v.verified and _verification_binds(e, v):
                out.append(e)
        return tuple(out)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "verifications": {
                k: v.to_dict() for k, v in sorted(self.verifications.items())
            },
        }


def verify_collection(
    db: Database, collection: CollectionModel
) -> SemanticEvidenceIndex:
    """Semantically verify every envelope in a collection (deterministic)."""
    ctx = _VerifyContext(db, collection.run_id)
    out: dict[str, SemanticVerification] = {}
    for env in collection.envelope_list():
        out[env.identity_key] = _verify_with(ctx, env)
    return SemanticEvidenceIndex(run_id=collection.run_id, verifications=out)
