"""V2 orchestrator / worker / Skill execution contracts (contracts only).

This module implements the *contracts* of component #4 and #8 of
``ARCHITECTURE_V2.md`` §E.1 (§F.2 orchestrator contract, §I question ledger,
§J coverage object). It deliberately contains **no executor**: there is no queue,
no scheduler, no provider gate and no autonomous loop here. Every function is
pure and deterministic and can be unit-tested in isolation.

Boundaries (from ``ARCHITECTURE_V2.md`` §F.1, kept explicit):

* **Orchestrator** — decides *what* work is required and manages dependency and
  coverage state. It may rank, link, merge and raise questions; it may never
  raise an evidence level (see
  :data:`~bim_engine.evidence_envelope.CONFIRMATION_MATRIX`).
* **Worker** — executes exactly one assigned task; it has no scheduling
  authority and is represented here only by :class:`TaskDependency` state.
* **Skill** — supplies a versioned capability contract; represented by the
  existing :class:`~bim_engine.skills.Skill` Protocol and the
  :func:`build_page_requirements` projection below.
* **Model provider** — supplies interpretation only when deterministic evidence
  is insufficient; never represented as an evidence level it cannot set.
* **Evidence store/projection** — the canonical
  :class:`~bim_engine.drawing_model.CollectionModel` and its provenance-complete
  envelopes.

This is a foundation contract for future concurrent specialist execution; it is
not wired into ``VisualController`` and changes no live behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .evidence_envelope import (
    COVERAGE_COMPLETE,
    COVERAGE_NOT_COVERED,
    COVERAGE_PARTIAL,
    QUESTION_DEFERRED,
    QUESTION_NEEDS_HUMAN,
    QUESTION_OPEN,
    QUESTION_RESOLVED,
    EvidenceEnvelope,
    ReuseDecision,
    materialize_allowed,
    reuse_decision,
)
from .index_store import stable_hash
from .skills import SkillContext, SkillRegistry, default_registry

# Version of the orchestrator contract and of the evidence-driven follow-up
# necessity *contract* (ARCHITECTURE_V2 §F.2/§I.2). The live engine's
# FOLLOWUP_POLICY_VERSION is untouched.
ORCHESTRATOR_CONTRACT_VERSION = "1.0.0"
# 4.0.0 (corrective action §4): a weak (low-trust) reading authorizes a paid
# re-inspection only when it is engineering-relevant; a bare grid marker/fragment
# is recorded but is not, on its own, a mandatory inspection.
# 5.0.0 (schema/escalation correction): inspection necessity is separated from
# evidence authority — an uncertain-but-*located engineering measurement* (e.g. an
# ``unverified_target_reference`` overview dimension) is inspection-eligible, so a
# correct reading is never suppressed merely because its identifier is unverified.
# The bound is unchanged: one localized crop per (page, subject) region.
FOLLOWUP_NECESSITY_POLICY_VERSION = "5.0.0-uncertain-measurement-eligibility"

#: Question origins that are **advisory model suggestions**, not independently
#: justified engineering requirements. A `model_requested_followup` is a model's own
#: request that further inspection might help; it is preserved and reported
#: separately but it must never, on its own, make a scope report incomplete (the
#: corrected question-backlog policy). Only independently justified requirements
#: (native-evidence gaps, subject/readability and relationship questions,
#: `additional_evidence_required`, unknown origins) block completeness.
ADVISORY_QUESTION_ORIGINS = frozenset({"model_requested_followup"})

__all__ = [
    "ADVISORY_QUESTION_ORIGINS",
    "ORCHESTRATOR_CONTRACT_VERSION",
    "FOLLOWUP_NECESSITY_POLICY_VERSION",
    "SCOPE_PAGE",
    "SCOPE_RELATIONSHIP",
    "SCOPE_COLLECTION",
    "AnalysisRequirement",
    "EvidencePrerequisite",
    "EvidenceMatch",
    "EvidenceAvailability",
    "SharedEvidenceUse",
    "FollowUpDecision",
    "CoverageStatus",
    "SpecialistResult",
    "TaskDependency",
    "OrchestrationPlan",
    "build_page_requirements",
    "resolve_requirements",
    "shared_evidence_use",
    "decide_follow_up",
    "build_coverage",
    "assemble_plan",
]

SCOPE_PAGE = "page"
SCOPE_RELATIONSHIP = "relationship"
SCOPE_COLLECTION = "collection"


@dataclass(frozen=True)
class EvidencePrerequisite:
    """One evidence kind a requirement needs, with a minimum count."""

    evidence_kind: str
    min_count: int = 1
    required_fields: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "evidence_kind": self.evidence_kind,
            "min_count": self.min_count,
            "required_fields": list(self.required_fields),
        }


@dataclass(frozen=True)
class AnalysisRequirement:
    """One explicit, testable analysis requirement (what work is needed, and why)."""

    requirement_id: str
    question: str
    scope: str = SCOPE_PAGE
    skill_id: str | None = None
    skill_version: str | None = None
    page_uid: str | None = None
    target_page_uid: str | None = None
    required_evidence_kinds: tuple[str, ...] = ()
    # Optional evidence-level allow-list: when non-empty, a required kind is
    # satisfied only by an envelope whose evidence level is listed. This lets a
    # requirement refuse an ``unsupported_claim`` (or any level it cannot use)
    # rather than being satisfied by unusable evidence. Empty means "any level"
    # (the Phase 1 behaviour).
    required_evidence_levels: tuple[str, ...] = ()
    # Optional *disjunction*: when non-empty, each scope page must supply at least
    # one canonical envelope of one of these kinds (at the required level) *in
    # addition* to every ``required_evidence_kinds`` entry. Used when a skill can
    # consume candidate evidence of more than one canonical kind — e.g. the
    # evidence-validation skill assesses a natively parsed dimension *or* a
    # validated model observation, so a raster-only page must not be forced to
    # supply a native dimension it can never have. The evidence *level* bar is
    # never lowered: an alternative kind must still be materializable at the
    # required level.
    any_of_evidence_kinds: tuple[str, ...] = ()
    # Per-*kind* evidence-level bars for the alternatives above, as
    # ``((kind, levels), ...)``. A kind with an entry must appear at one of its
    # levels; a kind with no entry keeps the permissive bar it would have as a
    # mandatory kind (only ``materialize_allowed`` applies). This lets a
    # model-consumable alternative (e.g. ``visual_observation``) be held to
    # ``ai_supported_candidate`` or better without tightening the native dimension
    # alternative that has always shared the prerequisite.
    any_of_evidence_levels: tuple[tuple[str, tuple[str, ...]], ...] = ()
    prerequisites: tuple[EvidencePrerequisite, ...] = ()
    severity: str | None = None
    # Optional normalised element allow-list. A relationship created solely by a
    # shared explicit element mark authorises a comparison of that element only;
    # the executor must not widen it to unrelated shared notes.
    subject_element_identifiers: tuple[str, ...] = ()

    def evidence_scopes(self) -> tuple[str | None, ...]:
        """The page(s) on which this requirement's evidence must be present.

        A page-scope requirement is satisfied by evidence for its own page; a
        relationship-scope requirement needs the required evidence on **both**
        endpoints, because a cross-drawing analysis is meaningless if either side
        is missing its evidence. A page-less requirement keeps the ``(None,)``
        scope, which matches any page (the Phase 1 behaviour).
        """
        if (
            self.scope == SCOPE_RELATIONSHIP
            and self.page_uid
            and self.target_page_uid
        ):
            return (self.page_uid, self.target_page_uid)
        return (self.page_uid,)

    def dedupe_key(self) -> str:
        return stable_hash(
            "requirement", self.requirement_id, self.scope, self.skill_id or "",
            self.skill_version or "", self.page_uid or "", self.target_page_uid or "",
        )

    def to_dict(self) -> dict:
        return {
            "requirement_id": self.requirement_id,
            "question": self.question,
            "scope": self.scope,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "page_uid": self.page_uid,
            "target_page_uid": self.target_page_uid,
            "required_evidence_kinds": list(self.required_evidence_kinds),
            "required_evidence_levels": list(self.required_evidence_levels),
            "any_of_evidence_kinds": list(self.any_of_evidence_kinds),
            "any_of_evidence_levels": [
                [kind, list(levels)] for kind, levels in self.any_of_evidence_levels
            ],
            "prerequisites": [p.to_dict() for p in self.prerequisites],
            "severity": self.severity,
            "subject_element_identifiers": list(self.subject_element_identifiers),
            "dedupe_key": self.dedupe_key(),
        }


@dataclass(frozen=True)
class EvidenceMatch:
    """One canonical evidence envelope matched a requirement's evidence kind."""

    identity_key: str
    evidence_kind: str
    page_uid: str
    producer_kind: str
    evidence_level: str
    reuse: ReuseDecision

    def to_dict(self) -> dict:
        return {
            "identity_key": self.identity_key,
            "evidence_kind": self.evidence_kind,
            "page_uid": self.page_uid,
            "producer_kind": self.producer_kind,
            "evidence_level": self.evidence_level,
            "reuse": self.reuse.to_dict(),
        }


@dataclass(frozen=True)
class EvidenceAvailability:
    """Whether a requirement's evidence prerequisites are already satisfied."""

    requirement_id: str
    satisfied: bool
    matched: tuple[EvidenceMatch, ...] = ()
    missing_kinds: tuple[str, ...] = ()
    new_work_required: bool = True
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "requirement_id": self.requirement_id,
            "satisfied": self.satisfied,
            "matched": [m.to_dict() for m in self.matched],
            "missing_kinds": list(self.missing_kinds),
            "new_work_required": self.new_work_required,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class SharedEvidenceUse:
    """Evidence consumed by more than one requirement without re-perception."""

    identity_key: str
    evidence_kind: str
    page_uid: str
    requirement_ids: tuple[str, ...]
    reuse_count: int
    avoids_duplicate_perception: bool

    def to_dict(self) -> dict:
        return {
            "identity_key": self.identity_key,
            "evidence_kind": self.evidence_kind,
            "page_uid": self.page_uid,
            "requirement_ids": list(self.requirement_ids),
            "reuse_count": self.reuse_count,
            "avoids_duplicate_perception": self.avoids_duplicate_perception,
        }


@dataclass(frozen=True)
class FollowUpDecision:
    """A deterministic follow-up necessity decision for one question."""

    question_id: str
    necessary: bool
    reason: str
    policy_version: str = FOLLOWUP_NECESSITY_POLICY_VERSION
    native_answer_available: bool = False
    marginal_resolution_gain: bool = False
    already_investigated: bool = False
    budget_exceeded: bool = False

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "necessary": self.necessary,
            "reason": self.reason,
            "policy_version": self.policy_version,
            "native_answer_available": self.native_answer_available,
            "marginal_resolution_gain": self.marginal_resolution_gain,
            "already_investigated": self.already_investigated,
            "budget_exceeded": self.budget_exceeded,
        }


@dataclass(frozen=True)
class CoverageStatus:
    """The machine-checkable coverage/completeness object for one scope.

    ``completeness`` is never inferred from "no error": a scope is ``complete``
    only when every requirement is satisfied and no *mandatory* question is open.
    Advisory model suggestions (:data:`ADVISORY_QUESTION_ORIGINS`) are reported
    separately (``advisory_questions``) and never, on their own, keep a scope
    incomplete.
    """

    scope_kind: str
    scope_key: str
    planned: int
    resolved: int
    open_questions: int
    deferred_questions: int
    needs_human_questions: int
    completeness: str
    reason: str
    #: Advisory model-suggestion questions in this scope (visible but non-blocking).
    advisory_questions: int = 0

    def to_dict(self) -> dict:
        return {
            "scope_kind": self.scope_kind,
            "scope_key": self.scope_key,
            "planned": self.planned,
            "resolved": self.resolved,
            "open_questions": self.open_questions,
            "deferred_questions": self.deferred_questions,
            "needs_human_questions": self.needs_human_questions,
            "advisory_questions": self.advisory_questions,
            "completeness": self.completeness,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class SpecialistResult:
    """A structured specialist (Skill) result: candidates and questions only.

    ``observations`` carries the structured, non-candidate readings the
    specialist produced (e.g. the individual native dimensions it read); it is
    kept distinct from ``candidates`` so a raw observation is never conflated
    with an engineering candidate/finding. ``detail`` is a bounded, serialisable
    per-specialist summary (counts, routing reasons) safe to persist.
    """

    skill_id: str
    skill_version: str
    status: str
    candidates: tuple[Mapping[str, Any], ...] = ()
    questions: tuple[Mapping[str, Any], ...] = ()
    evidence_refs: tuple[str, ...] = ()
    error: str | None = None
    observations: tuple[Mapping[str, Any], ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "status": self.status,
            "candidates": [dict(c) for c in self.candidates],
            "questions": [dict(q) for q in self.questions],
            "evidence_refs": list(self.evidence_refs),
            "error": self.error,
            "observations": [dict(o) for o in self.observations],
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class TaskDependency:
    """A dependency edge; a task releases when its prerequisites are terminal."""

    task_dedupe_key: str
    depends_on: tuple[str, ...] = ()
    release_condition: str = "all_dependencies_terminal"

    def to_dict(self) -> dict:
        return {
            "task_dedupe_key": self.task_dedupe_key,
            "depends_on": list(self.depends_on),
            "release_condition": self.release_condition,
        }


@dataclass(frozen=True)
class OrchestrationPlan:
    """The durable, versioned orchestration artifact shape (contract only)."""

    run_id: str
    orchestrator_version: str
    input_digest: str
    requirements: tuple[AnalysisRequirement, ...] = ()
    availability: tuple[EvidenceAvailability, ...] = ()
    shared_evidence: tuple[SharedEvidenceUse, ...] = ()
    follow_up: tuple[FollowUpDecision, ...] = ()
    coverage: tuple[CoverageStatus, ...] = ()
    specialist_results: tuple[SpecialistResult, ...] = ()
    unresolved_questions: tuple[Mapping[str, Any], ...] = ()

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "orchestrator_version": self.orchestrator_version,
            "input_digest": self.input_digest,
            "requirements": [r.to_dict() for r in self.requirements],
            "availability": [a.to_dict() for a in self.availability],
            "shared_evidence": [s.to_dict() for s in self.shared_evidence],
            "follow_up": [f.to_dict() for f in self.follow_up],
            "coverage": [c.to_dict() for c in self.coverage],
            "specialist_results": [r.to_dict() for r in self.specialist_results],
            "unresolved_questions": [dict(q) for q in self.unresolved_questions],
        }


# ---------------------------------------------------------------------------
# Pure decision functions
# ---------------------------------------------------------------------------


def build_page_requirements(
    run_id: str,
    contexts: Iterable[SkillContext],
    *,
    registry: SkillRegistry | None = None,
    kinds_by_skill: Mapping[str, Sequence[str]] | None = None,
) -> tuple[AnalysisRequirement, ...]:
    """Project applicable Skills into explicit page-scope requirements.

    Reuses the existing registry applicability rules; a skill that is not
    applicable produces **no** requirement (fail closed to no work).
    """
    registry = registry or default_registry()
    kinds_by_skill = kinds_by_skill or {}
    out: list[AnalysisRequirement] = []
    for ctx in sorted(contexts, key=lambda c: c.page_uid or ""):
        for skill in registry.applicable(ctx):
            kinds = tuple(kinds_by_skill.get(skill.skill_id, ()))
            out.append(
                AnalysisRequirement(
                    requirement_id=stable_hash(
                        "req", run_id, ctx.page_uid, skill.skill_id, skill.skill_version
                    ),
                    question=(
                        f"does {skill.skill_id} have the evidence it needs for page "
                        f"{ctx.page_uid}?"
                    ),
                    scope=SCOPE_PAGE,
                    skill_id=skill.skill_id,
                    skill_version=skill.skill_version,
                    page_uid=ctx.page_uid,
                    required_evidence_kinds=kinds,
                )
            )
    out.sort(key=lambda r: r.requirement_id)
    return tuple(out)


def resolve_requirements(
    requirements: Sequence[AnalysisRequirement],
    index: Mapping[str, EvidenceEnvelope],
    *,
    known_envelopes: Mapping[str, EvidenceEnvelope] | None = None,
) -> tuple[EvidenceAvailability, ...]:
    """Resolve each requirement against the canonical shared evidence index.

    A requirement is ``satisfied`` only when *every* required evidence kind is
    present for its page/scope. A relationship-scope requirement is satisfied only
    when the required evidence is present on **both** endpoints
    (:meth:`AnalysisRequirement.evidence_scopes`). When ``known_envelopes`` is
    supplied (evidence a consumer has already accepted), the match records whether
    reuse is safe via
    :func:`~bim_engine.evidence_envelope.reuse_decision`; a changed source
    fingerprint or generation invalidates the reuse.
    """
    known = dict(known_envelopes or {})
    out: list[EvidenceAvailability] = []
    for req in requirements:
        matched: list[EvidenceMatch] = []
        missing: list[str] = []
        for kind in req.required_evidence_kinds:
            for scope_page in req.evidence_scopes():
                candidates = sorted(
                    (
                        e for e in index.values()
                        if e.evidence_kind == kind
                        and (not scope_page or e.page_uid == scope_page)
                        # Only *usable* evidence satisfies a prerequisite: an
                        # unsupported claim or a verified_fact without its
                        # replayable proof is not evidence.
                        and materialize_allowed(e)
                        and (
                            not req.required_evidence_levels
                            or e.evidence_level in req.required_evidence_levels
                        )
                    ),
                    key=lambda e: e.identity_key,
                )
                if not candidates:
                    if kind not in missing:
                        missing.append(kind)
                    continue
                env = candidates[0]
                prior = known.get(env.identity_key, env)
                decision = reuse_decision(prior, env)
                matched.append(
                    EvidenceMatch(
                        identity_key=env.identity_key,
                        evidence_kind=env.evidence_kind,
                        page_uid=env.page_uid,
                        producer_kind=env.producer.kind,
                        evidence_level=env.evidence_level,
                        reuse=decision,
                    )
                )
        if req.any_of_evidence_kinds:
            # Each alternative kind carries its own bar; a kind with no declared bar
            # keeps the permissive (materialize-only) behaviour of a native kind.
            bars = dict(req.any_of_evidence_levels)
            # Alternatives are chosen deterministically *by declared kind order*
            # first, then identity. A requirement that can be satisfied by either a
            # native kind or a model kind must prefer the native one when both are
            # present, so the *reported* evidence authority of a native-only result
            # never depends on which envelope happens to hash first (a pure native
            # conflict must never be relabelled ``interpreted`` merely because an
            # unrelated model observation exists on the same page).
            kind_order = {
                k: i for i, k in enumerate(req.any_of_evidence_kinds)
            }
            for scope_page in req.evidence_scopes():
                alternatives = sorted(
                    (
                        e for e in index.values()
                        if e.evidence_kind in req.any_of_evidence_kinds
                        and (not scope_page or e.page_uid == scope_page)
                        and materialize_allowed(e)
                        and (
                            not bars.get(e.evidence_kind)
                            or e.evidence_level in bars[e.evidence_kind]
                        )
                    ),
                    key=lambda e: (
                        kind_order.get(e.evidence_kind, len(kind_order)),
                        e.identity_key,
                    ),
                )
                if not alternatives:
                    label = (
                        "any_of(" + ",".join(sorted(req.any_of_evidence_kinds)) + ")"
                    )
                    if label not in missing:
                        missing.append(label)
                    continue
                env = alternatives[0]
                prior = known.get(env.identity_key, env)
                decision = reuse_decision(prior, env)
                matched.append(
                    EvidenceMatch(
                        identity_key=env.identity_key,
                        evidence_kind=env.evidence_kind,
                        page_uid=env.page_uid,
                        producer_kind=env.producer.kind,
                        evidence_level=env.evidence_level,
                        reuse=decision,
                    )
                )
        stale = sorted(m.identity_key for m in matched if not m.reuse.reusable)
        satisfied = (not missing) and not stale
        if missing:
            reason = "missing evidence kinds: " + ", ".join(sorted(missing))
        elif stale:
            reason = (
                "evidence present but not safely reusable (source revision or "
                "producer generation changed): " + ", ".join(stale)
            )
        else:
            reason = "all required evidence is present and safely reusable"
        out.append(
            EvidenceAvailability(
                requirement_id=req.requirement_id, satisfied=satisfied,
                matched=tuple(matched), missing_kinds=tuple(sorted(missing)),
                new_work_required=not satisfied, reason=reason,
            )
        )
    return tuple(out)


def shared_evidence_use(
    requirements: Sequence[AnalysisRequirement],
    availability: Sequence[EvidenceAvailability],
) -> tuple[SharedEvidenceUse, ...]:
    """Evidence consumed by more than one requirement — the reuse report.

    A canonical identity consumed by N requirements appears once with
    ``reuse_count = N - 1`` and ``avoids_duplicate_perception = True`` when N > 1,
    which is the *measurable* elimination of repeated perception.
    """
    by_key: dict[str, set[str]] = {}
    meta: dict[str, EvidenceMatch] = {}
    for av in availability:
        for m in av.matched:
            # Only safely-reusable evidence counts as an avoided perception: if
            # the consumer must re-derive it (generation/source changed), that is
            # new work, not a shared reuse.
            if not m.reuse.reusable:
                continue
            by_key.setdefault(m.identity_key, set()).add(av.requirement_id)
            meta.setdefault(m.identity_key, m)
    out: list[SharedEvidenceUse] = []
    for key in sorted(by_key):
        req_ids = by_key[key]
        if len(req_ids) < 2:
            continue
        m = meta[key]
        out.append(
            SharedEvidenceUse(
                identity_key=key, evidence_kind=m.evidence_kind, page_uid=m.page_uid,
                requirement_ids=tuple(sorted(req_ids)),
                reuse_count=len(req_ids) - 1,
                avoids_duplicate_perception=True,
            )
        )
    out.sort(key=lambda s: s.identity_key)
    return tuple(out)


def decide_follow_up(
    question: Mapping[str, Any],
    *,
    native_answer_available: bool,
    marginal_resolution_gain: bool,
    already_investigated: bool,
    budget_exceeded: bool = False,
) -> FollowUpDecision:
    """The necessity predicate (policy v3 contract, ARCHITECTURE_V2 §I.2).

    A paid follow-up is necessary only when the question is genuinely open, no
    native explanation exists, the region is semantically new (not already
    investigated), the crop buys a marginal resolution gain, and the budget is
    not exceeded. It never *reduces* coverage: a not-necessary decision records
    the reason so an unresolved question stays visible.
    """
    qid = str(question.get("question_id") or "")
    status = question.get("status")
    if status != QUESTION_OPEN:
        return FollowUpDecision(
            qid, False, f"question status is {status!r}; no follow-up is warranted",
            native_answer_available=native_answer_available,
            marginal_resolution_gain=marginal_resolution_gain,
            already_investigated=already_investigated, budget_exceeded=budget_exceeded,
        )
    if native_answer_available:
        return FollowUpDecision(
            qid, False,
            "a native-evidence explanation already exists; do not re-perceive",
            native_answer_available=True,
            marginal_resolution_gain=marginal_resolution_gain,
            already_investigated=already_investigated, budget_exceeded=budget_exceeded,
        )
    if already_investigated:
        return FollowUpDecision(
            qid, False, "the question/region has already been investigated; dedupe",
            native_answer_available=False,
            marginal_resolution_gain=marginal_resolution_gain,
            already_investigated=True, budget_exceeded=budget_exceeded,
        )
    if budget_exceeded:
        return FollowUpDecision(
            qid, False, "the round/task budget is exhausted; the question stays visible",
            native_answer_available=False,
            marginal_resolution_gain=marginal_resolution_gain,
            already_investigated=already_investigated, budget_exceeded=True,
        )
    if not marginal_resolution_gain:
        return FollowUpDecision(
            qid, False,
            "no marginal resolution gain over the image already seen; a paid crop is unjustified",
            native_answer_available=False, marginal_resolution_gain=False,
            already_investigated=already_investigated, budget_exceeded=budget_exceeded,
        )
    return FollowUpDecision(
        qid, True,
        "open question with no native answer, new region and a marginal resolution gain",
        native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=False, budget_exceeded=False,
    )


def build_coverage(
    scope_kind: str,
    scope_key: str,
    requirements: Sequence[AnalysisRequirement],
    availability: Sequence[EvidenceAvailability],
    questions: Sequence[Mapping[str, Any]],
) -> CoverageStatus:
    """Assemble the machine-checkable coverage verdict for one scope.

    Only **mandatory** questions block completeness. A question whose origin is an
    advisory model suggestion (:data:`ADVISORY_QUESTION_ORIGINS`) is counted in
    ``advisory_questions`` and reported, but it never, on its own, keeps the scope
    incomplete — the corrected question-backlog policy. Independently justified
    requirements (including an unknown origin, which fails closed) still block.
    """
    planned = len(requirements)
    resolved = sum(1 for a in availability if a.satisfied)
    mandatory_questions = [
        q for q in questions
        if str(q.get("origin") or "") not in ADVISORY_QUESTION_ORIGINS
    ]
    advisory_q = sum(
        1 for q in questions
        if str(q.get("origin") or "") in ADVISORY_QUESTION_ORIGINS
        and q.get("status") == QUESTION_OPEN
    )
    open_q = sum(1 for q in mandatory_questions if q.get("status") == QUESTION_OPEN)
    deferred_q = sum(1 for q in mandatory_questions if q.get("status") == QUESTION_DEFERRED)
    human_q = sum(1 for q in mandatory_questions if q.get("status") == QUESTION_NEEDS_HUMAN)
    # Any question that is not explicitly resolved is unresolved work: an
    # unknown/blank status must never let a scope report 'complete'.
    resolved_q = sum(1 for q in mandatory_questions if q.get("status") == QUESTION_RESOLVED)
    unknown_q = len(mandatory_questions) - resolved_q - open_q - deferred_q - human_q
    if planned == 0 and not (open_q or deferred_q or human_q or unknown_q):
        completeness = COVERAGE_COMPLETE
        reason = "no analysis requirement and no unresolved mandatory question"
    elif resolved == planned and not (open_q or deferred_q or human_q or unknown_q):
        completeness = COVERAGE_COMPLETE
        reason = "every requirement is satisfied and no mandatory question is unresolved"
    elif resolved == 0 and planned > 0:
        completeness = COVERAGE_NOT_COVERED
        reason = "no requirement is satisfied by the canonical evidence"
    else:
        completeness = COVERAGE_PARTIAL
        reason = (
            f"{resolved}/{planned} requirements satisfied; "
            f"{open_q} mandatory question(s) open, {deferred_q} deferred, "
            f"{human_q} awaiting human review, {unknown_q} in another state"
        )
    if advisory_q:
        reason = f"{reason}; {advisory_q} advisory model suggestion(s) recorded"
    return CoverageStatus(
        scope_kind=scope_kind, scope_key=scope_key, planned=planned, resolved=resolved,
        open_questions=open_q, deferred_questions=deferred_q, needs_human_questions=human_q,
        completeness=completeness, reason=reason, advisory_questions=advisory_q,
    )


def assemble_plan(
    run_id: str,
    *,
    requirements: Sequence[AnalysisRequirement],
    evidence_index: Mapping[str, EvidenceEnvelope],
    questions: Sequence[Mapping[str, Any]] = (),
    known_envelopes: Mapping[str, EvidenceEnvelope] | None = None,
    follow_up_decisions: Sequence[FollowUpDecision] = (),
    specialist_results: Sequence[SpecialistResult] = (),
    input_digest: str = "",
    availability: Sequence[EvidenceAvailability] | None = None,
    shared_evidence: Sequence[SharedEvidenceUse] | None = None,
) -> OrchestrationPlan:
    """Assemble the versioned plan artifact from already-computed pure inputs.

    It performs no scheduling and no mutation: it is the durable *shape* of the
    future orchestrator's decision record, not the executor. A caller that has
    already resolved the prerequisites (and shared evidence) may pass them in so
    the whole-index resolution is not repeated; the collection coverage is always
    derived from the resolved ``availability`` so the "never complete while a
    requirement is unsatisfied / a question is open" invariant cannot be broken
    by a caller-supplied value.
    """
    if availability is None:
        availability = resolve_requirements(
            requirements, evidence_index, known_envelopes=known_envelopes
        )
    if shared_evidence is None:
        shared_evidence = shared_evidence_use(requirements, availability)
    coverage: tuple[CoverageStatus, ...] = (
        build_coverage(SCOPE_COLLECTION, run_id, requirements, availability, questions),
    )
    if not input_digest:
        input_digest = stable_hash(
            "orchestration-input", run_id,
            *(sorted(e.identity_key for e in evidence_index.values())),
        )
    return OrchestrationPlan(
        run_id=run_id,
        orchestrator_version=ORCHESTRATOR_CONTRACT_VERSION,
        input_digest=input_digest,
        requirements=tuple(requirements),
        availability=tuple(availability),
        shared_evidence=tuple(shared_evidence),
        follow_up=tuple(follow_up_decisions),
        coverage=coverage,
        specialist_results=tuple(specialist_results),
        unresolved_questions=tuple(
            dict(q) for q in questions if q.get("status") == QUESTION_OPEN
        ),
    )
