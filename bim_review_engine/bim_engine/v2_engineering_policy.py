"""V2 Phase 6 — consistent engineering-review policy (off by default).

This module encodes the *policy invariants* that Phase 5 left implicit, so the
two execution paths (the shipped V1 deterministic engineering-skills stage and
the V2 orchestrator) and every later phase reason about evidence, relationships
and candidate admission the same way. It adds no executor, no scheduler and no
provider boundary; it is a small, pure, read-only policy module.

Invariants (frozen for Phase 6):

1. **A resolved relationship enables the deterministic comparison.** A
   cross-drawing comparison is meaningful only across a relationship the engine
   can confirm. When the relationship is resolved, the existing deterministic
   comparison rule (``skill_dimension.compare_dimension_pairs``) applies.
2. **An unconfirmed relationship cannot support a confirmed engineering
   contradiction.** An unresolved edge (e.g. ``basis='inferred'``,
   ``resolution_status='target_absent'``) must never materialise a conflict; the
   uncertainty is raised as an explicit, traceable open question instead.
3. **A potentially important inconsistency must not silently disappear.**
   A candidate that is not admitted by its own evidence validation is preserved
   as an explicit, classified uncertainty — never dropped without a trace.
4. **Additional evidence requirements must be explicit.** A non-admitted
   candidate names exactly what evidence would resolve it.
5. **Native corroboration is a property of the evidence, not an assumption.**
   A reading is native-corroborated unless it was localised by a model
   (``DIM_BASIS_MODEL_LOCALIZED``). Asserting corroboration unconditionally
   would promote model-localised evidence to a *verified fact*.
6. **Human review remains authoritative.** Nothing here confirms a defect; every
   output is an advisory candidate or an open question.

The module is pure and read-only. It is imported only by the *off-by-default* V2
modules (the orchestrator and the specialist planner) and the Phase 6
qualification tests — never by the V1 production execution path.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .constants import (
    DIM_BASIS_NATIVE_AXIS_SPAN,
    DIM_BASIS_NATIVE_LEVEL,
    DIM_BASIS_NATIVE_MEASUREMENT,
    DIM_BASIS_NATIVE_SPECIFICATION,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
)
from .index_store import stable_hash

V2_ENGINEERING_POLICY_VERSION = "1.1.0"
#: The policy module is pure and read-only; nothing activates it implicitly.
V2_ENGINEERING_POLICY_ENABLED = False

#: The evidence-class vocabulary a synthesised candidate may carry. ``verified``
#: is reserved for a candidate every deterministic assessment of its subject
#: admitted; ``unvalidated`` is the explicit class for a candidate its own
#: evidence validation did **not** admit (never silently labelled ``extracted``).
EVIDENCE_CLASS_VERIFIED = "verified"
EVIDENCE_CLASS_EXTRACTED = "extracted"
EVIDENCE_CLASS_INTERPRETED = "interpreted"
EVIDENCE_CLASS_UNVALIDATED = "unvalidated"
V2_EVIDENCE_CLASSES = (
    EVIDENCE_CLASS_VERIFIED,
    EVIDENCE_CLASS_EXTRACTED,
    EVIDENCE_CLASS_INTERPRETED,
    EVIDENCE_CLASS_UNVALIDATED,
)

#: Question origin for a candidate whose own validation did not admit it.
ADDITIONAL_EVIDENCE_ORIGIN = "additional_evidence_required"
#: Question origin for a routed cross-drawing pair with no resolved relationship.
RELATIONSHIP_UNRESOLVED_ORIGIN = "relationship_unresolved"
#: Question origin for an alternative-read page whose conclusive visual reading of
#: a grid element could not be compared against a counterpart drawing because the
#: page had no resolved relationship. The reading is comparison-ready (a
#: model-localized, element-bound measurement) but the required cross-drawing
#: comparison was never performed, so the engineering review must not report
#: itself complete. A resolved relationship edge (never a further page read)
#: resolves it.
COMPARISON_NOT_PERFORMED_ORIGIN = "required_comparison_not_performed"
#: ``missing_kind`` for an evidence gap that more (not different) evidence closes.
MISSING_KIND_INSUFFICIENT = "insufficient_evidence"


def native_corroboration_for_basis(basis: str | None) -> bool:
    """Whether a reading is corroborated by the drawing's own native text.

    Only a model-localised reading (``DIM_BASIS_MODEL_LOCALIZED``) is *not* native
    corroboration; every native basis (axis span / printed measurement / tagged
    level annotation / specification note) is. V2's evidence validator now derives
    corroboration from this rule.

    **Documented limitation.** The shipped V1 stage
    (``VisualController._run_engineering_skills``) and
    ``skill_dimension._to_structured`` still hard-code the corroboration flag;
    they are *not* routed through this helper, because changing V1's evidence
    behaviour would be a skill-versioned change out of Phase 6's scope. The rule
    is therefore authoritative for V2, not yet for V1 — stated here so the
    guarantee is not overstated. (No production code currently emits
    ``DIM_BASIS_MODEL_LOCALIZED``, so V1's behaviour is unchanged in practice.)
    """
    # Fail closed: only an *explicit* native basis is corroboration. A model-local
    # basis, an unknown basis, or a missing basis is never treated as a native
    # fact — a later producer that forgets to tag its basis cannot silently
    # promote a model reading to a verified fact.
    return basis in (
        DIM_BASIS_NATIVE_AXIS_SPAN,
        DIM_BASIS_NATIVE_MEASUREMENT,
        DIM_BASIS_NATIVE_LEVEL,
        DIM_BASIS_NATIVE_SPECIFICATION,
    )


#: The engine's *resolved* relationship statuses (the production vocabulary). A
#: ``basis`` of ``inferred`` never counts as resolved even if a status is claimed.
RESOLVED_RELATIONSHIP_STATUSES = (RESOLVED_UNIQUE, RESOLVED_SELF)
_INFERRED_BASES = frozenset({"inferred"})


def relationship_permits_comparison(
    *,
    resolution_status: str | None,
    basis: str | None = None,
    evidence_on_both_endpoints: bool = True,
) -> bool:
    """Whether a relationship may support a confirmed cross-drawing comparison.

    A relationship permits a comparison only when its status is one the engine
    actually produces for a confirmed relationship (``resolved_unique`` /
    ``resolved_self``), it is not merely an ``inferred`` basis, and the evidence is
    present on both endpoints. An ``target_absent``/``ambiguous``/``insufficient``
    edge (or an unknown status) never does — the caller must raise an explicit
    unresolved-relationship question instead of materialising a contradiction.
    """
    if not evidence_on_both_endpoints:
        return False
    if resolution_status is None:
        return False
    if basis is not None and str(basis).strip().lower() in _INFERRED_BASES:
        return False
    return str(resolution_status).strip().lower() in RESOLVED_RELATIONSHIP_STATUSES


def classify_candidate_evidence(
    *,
    refs: Sequence[str],
    model_keys: Sequence[str] | frozenset[str],
    subject: tuple[str, ...],
    admitted_by_subject: Mapping[tuple[str, ...], bool],
    model_involved: bool = False,
) -> str:
    """Classify the evidence a candidate rests on (never a conclusion).

    * ``interpreted`` — the candidate rests on model-produced evidence;
    * ``unvalidated`` — a deterministic assessment of the candidate's own subject
      did **not** admit it (the fact is surfaced, never silently dropped);
    * ``verified`` — every deterministic assessment of the subject admitted it;
    * ``extracted`` — otherwise (native/extracted evidence, not yet validated).

    ``model_involved`` is the candidate's **own** declaration that one of its two
    compared readings is model-localized (carried in its payload). It is honoured
    independently of ``refs``: which prerequisite envelope a page happened to
    satisfy must never make a model-supported candidate look native. It is checked
    first, exactly like the ``refs``-based model rule below it, so a model-supported
    candidate is always ``interpreted`` — never ``verified`` and never
    ``extracted`` (this matches the pre-existing precedence in which model-produced
    evidence outranks the admission check). It can never *raise* a candidate to
    ``verified``.
    """
    if model_involved or (set(refs) & set(model_keys)):
        return EVIDENCE_CLASS_INTERPRETED
    if subject:
        admission = admitted_by_subject.get(subject)
        if admission is False:
            # A non-admitted candidate is never silently ``extracted`` — even when
            # it has no element label (defensive path).
            return EVIDENCE_CLASS_UNVALIDATED
        if admission is True and subject[1]:
            return EVIDENCE_CLASS_VERIFIED
    return EVIDENCE_CLASS_EXTRACTED


def additional_evidence_question(
    *,
    run_id: str,
    candidate_id: str,
    element: str | None,
    source_page_uid: str | None,
    existing_evidence: Sequence[str] = (),
    reason: str = (
        "the candidate's own evidence validation did not admit it; independent "
        "native evidence is required before it can be treated as a finding"
    ),
) -> Mapping[str, Any]:
    """The explicit additional-evidence requirement for a non-admitted candidate."""
    return {
        "question_id": stable_hash(
            "v2-q", run_id, candidate_id, ADDITIONAL_EVIDENCE_ORIGIN
        ),
        "statement": (
            f"is the {element or 'unidentified'} conflict supported by independent "
            "native evidence?"
        ),
        "origin": ADDITIONAL_EVIDENCE_ORIGIN,
        "status": "open",
        "existing_evidence": list(existing_evidence),
        "why_insufficient": reason,
        "resolution_requirement": (
            "independently corroborated, located native evidence for the reading; "
            "repeat/no-location claims are not sufficient"
        ),
        "missing_kind": MISSING_KIND_INSUFFICIENT,
        "page_uid": source_page_uid,
        "subject_key": element,
        "candidate_id": candidate_id,
    }


__all__ = [
    "V2_ENGINEERING_POLICY_VERSION",
    "V2_ENGINEERING_POLICY_ENABLED",
    "EVIDENCE_CLASS_VERIFIED",
    "EVIDENCE_CLASS_EXTRACTED",
    "EVIDENCE_CLASS_INTERPRETED",
    "EVIDENCE_CLASS_UNVALIDATED",
    "V2_EVIDENCE_CLASSES",
    "ADDITIONAL_EVIDENCE_ORIGIN",
    "RELATIONSHIP_UNRESOLVED_ORIGIN",
    "COMPARISON_NOT_PERFORMED_ORIGIN",
    "RESOLVED_RELATIONSHIP_STATUSES",
    "MISSING_KIND_INSUFFICIENT",
    "native_corroboration_for_basis",
    "relationship_permits_comparison",
    "classify_candidate_evidence",
    "additional_evidence_question",
]
