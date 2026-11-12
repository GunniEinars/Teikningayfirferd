"""V2 Phase 3 — evidence-driven specialist planning, routing and execution.

This module is the approved Phase 3 vertical slice: it takes the Phase 1/2
foundation (the canonical :class:`~bim_engine.drawing_model.CollectionModel`, the
provenance-complete envelope layer, the semantic gate) and the *existing* shipped
Engineering Skills, and performs one genuine, gated engineering-review workflow
end to end:

1. derive explicit analysis requirements from the canonical evidence **and** the
   deterministic Skill routing (a skill is never scheduled merely because a
   drawing exists);
2. check the evidence prerequisites of each requirement against the shared
   evidence index (fail closed: a missing prerequisite is named, never assumed);
3. order the requirements by their declared execution dependencies;
4. execute the deterministic specialist analysis where the evidence is
   sufficient, reusing the production engineering rules
   (:func:`~bim_engine.skill_dimension.compare_dimension_pairs`,
   :func:`~bim_engine.skill_evidence.assess_evidence`,
   :func:`~bim_engine.skill_dimension.build_dimension_candidate`);
5. preserve the structured specialist results, candidate findings, contradictions
   and unresolved questions;
6. assemble a reproducible coverage and decision record.

Design boundaries (kept explicit, from ``ARCHITECTURE_V2.md`` §F/§I/§J):

* **Off by default.** :data:`V2_SPECIALIST_PLANNING_ENABLED` is ``False`` and no
  production path (CLI / bridge / scheduler / controller) imports this module.
* **No second pipeline, queue, scheduler or worker pool.** It calls existing
  analysis functions over the *already-built* canonical evidence; it never
  re-extracts a page and never calls a model.
* **No writes.** Every function is read-only apart from the read-only SELECTs the
  reused parsers perform. It never persists a candidate and never raises an
  evidence level.
* **Determinism.** Given the same database it produces byte-identical
  :meth:`SpecialistPlan.fingerprint` / :meth:`SpecialistExecution.fingerprint`.
* **Honest coverage.** A scope is never ``complete`` while a requirement is
  unsatisfied or a question is open.

Follow-up proposals (:class:`FollowUpProposal`) are *proposals*: they record the
engineering question, the existing evidence, the exact missing information, why a
further inspection could resolve it, whether equivalent evidence already exists
and the effect on coverage. No model-powered follow-up pipeline is activated.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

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
    DIM_BASIS_NATIVE_MEASUREMENT,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    VALID_QUARANTINED,
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_VERIFIED_FACT,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VALID_OK,
)
from .drawing_model import (
    CollectionModel,
    DrawingModel,
    build_collection_model,
    engineering_reading_requires_localized_inspection,
)
from .evidence_envelope import (
    EVK_DRAWING_REFERENCE,
    EVK_NATIVE_DIMENSION,
    EVK_VISUAL_OBSERVATION,
    QUESTION_OPEN,
    EvidenceEnvelope,
    materialize_allowed,
)
from .index_store import stable_hash
from .native_evidence import extraction_completeness
from .profiles import norm_identifier
from .orchestration import (
    SCOPE_COLLECTION,
    SCOPE_PAGE,
    SCOPE_RELATIONSHIP,
    AnalysisRequirement,
    CoverageStatus,
    EvidenceAvailability,
    EvidencePrerequisite,
    FollowUpDecision,
    OrchestrationPlan,
    SharedEvidenceUse,
    SpecialistResult,
    TaskDependency,
    assemble_plan,
    build_coverage,
    decide_follow_up,
    resolve_requirements,
    shared_evidence_use,
)
from .skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    DimensionObservation,
    build_dimension_candidate,
    compare_dimension_pairs,
    detect_default_unit,
    dimension_subject,
    localized_dimension_observations,
    normalize_dimension_quantity,
)
from .skill_evidence import assess_evidence
from .skill_router import (
    ROUTE_SCOPE_PAGE,
    ROUTE_SCOPE_RELATIONSHIP,
    RoutingPlan,
    SkillRouter,
)
from .skills import SkillContext, SkillRegistry, default_registry
from .storage import Database
from .v2_engineering_policy import (
    COMPARISON_NOT_PERFORMED_ORIGIN,
    RELATIONSHIP_UNRESOLVED_ORIGIN,
    native_corroboration_for_basis,
)
from .visual_comparison import Quantity, parse_quantity

# A behavioural change to this workflow is a new version.
# 1.2.0 (E-1): the planner now projects correctly admitted, source-bound
# *localized* (model) dimension observations into the dimension-consistency
# specialist via the canonical adapter
# (``skill_dimension.canonical_dimension_from_observation``,
# ``DIMENSION_ADAPTER_VERSION``), and derives a conflict's native corroboration
# from BOTH sides. Versioned here (the planner owns *which* canonical evidence the
# specialist consumes); the skill's own deterministic comparison rules are
# unchanged. ``bim_engine/constants.py`` is a frozen Phase 5H artifact.
# 1.3.0 (schema/escalation correction) reuses the shared located-measurement
# predicate (drawing_model.engineering_reading_requires_localized_inspection) so
# the two relevance checks can never silently diverge.
# 1.5.0 (real V2 comparison correction) makes relationship-scope scheduling
# subject-gated and emits explicit pair_comparison observations; both are
# behavioural changes to the plan and its evidence contract, so a durable plan
# created under 1.4.0 must fail closed rather than be silently reused.
# 1.6.0 excludes native specification notes (concrete cover) from the
# has_axis_grid routing provenance, so a cover-only page is not described as
# exposing a structural grid.
# 1.7.0 adds the shared-element-mark subject allow-list. 1.8.0 accompanies the
# spatial dimension extractor (skill 1.6.0) and its printed column-class
# evidence; a plan created under an older skill version must fail closed.
# 1.9.0 projects the already-admitted general printed-dimension annotation
# subjects and the existing shared section/detail sibling relation into the V2
# planner, so the planner/executor see the same value-independent type-level
# subjects the V1 comparison already uses. This is an integration change, not a
# new comparator or correspondence heuristic.
SPECIALIST_PLANNER_VERSION = "1.9.0"

# The Phase 3 workflow is off by default: it is imported only by the offline
# tests and never by the live execution path.
V2_SPECIALIST_PLANNING_ENABLED = False

# The *canonical* evidence kinds each shipped skill's deterministic specialist
# consumes. These are the evidence prerequisites checked against the shared
# evidence index: a requirement is satisfied only when every listed kind is
# present (on both endpoints for a relationship-scope requirement).
SKILL_EVIDENCE_KINDS: Mapping[str, tuple[str, ...]] = {
    # Dimension consistency now consumes EITHER a native dimension OR a correctly
    # admitted, source-bound localized model dimension observation, so its
    # prerequisite is a disjunction (SKILL_ANY_OF_EVIDENCE_KINDS) rather than a
    # mandatory native dimension a raster-only page can never have. Which kind may
    # satisfy it is unchanged in strength: the visual alternative still requires an
    # approved candidate or better.
    SKILL_DIMENSION_CONSISTENCY: (),
    # The evidence-validation specialist assesses *candidate* evidence; which
    # canonical kind carries that candidate depends on how the page was read (a
    # natively parsed dimension, or a validated model observation). Its
    # prerequisite is therefore a disjunction (SKILL_ANY_OF_EVIDENCE_KINDS) rather
    # than a mandatory native dimension a raster-only page can never have.
    SKILL_EVIDENCE_VALIDATION: (),
}

# Phase 8 — a skill whose evidence prerequisite is a *disjunction* over the
# canonical kinds it can consume. Each scope page must supply at least one
# envelope of one of these kinds, still subject to the requirement's evidence
# LEVEL allow-list. This corrects *which kind* may satisfy the prerequisite; it
# never lowers how strongly that evidence must be supported.
SKILL_ANY_OF_EVIDENCE_KINDS: Mapping[str, tuple[str, ...]] = {
    SKILL_DIMENSION_CONSISTENCY: (EVK_NATIVE_DIMENSION, EVK_VISUAL_OBSERVATION),
    SKILL_EVIDENCE_VALIDATION: (EVK_NATIVE_DIMENSION, EVK_VISUAL_OBSERVATION),
}

# The evidence-level allow-list for a skill's *alternative* kinds. A
# model-consumable alternative must be an approved candidate or better: an
# `uncertain_observation`/`unsupported` model reading may not satisfy a
# prerequisite merely because it is the only evidence present. A kind with no
# entry (the native dimension) keeps the permissive bar it always had as a
# prerequisite kind — it is only *absent*, not tightened.
SKILL_ANY_OF_EVIDENCE_LEVELS: Mapping[str, Mapping[str, tuple[str, ...]]] = {
    SKILL_DIMENSION_CONSISTENCY: {
        EVK_VISUAL_OBSERVATION: (EVID_VERIFIED_FACT, EVID_AI_SUPPORTED_CANDIDATE),
    },
    SKILL_EVIDENCE_VALIDATION: {
        EVK_VISUAL_OBSERVATION: (EVID_VERIFIED_FACT, EVID_AI_SUPPORTED_CANDIDATE),
    },
}

# Execution *data* dependencies. This is deliberately distinct from the routing
# *selection* prerequisite in
# :data:`~bim_engine.skill_router.DEFAULT_PREREQUISITES` (which gates selection):
# here the evidence-validation specialist consumes the candidate output of the
# dimension specialist, so its task is released only after that analysis is
# terminal for the same scope (fail closed on permanent prerequisite failure).
EXECUTION_DEPENDENCIES: Mapping[str, tuple[str, ...]] = {
    SKILL_EVIDENCE_VALIDATION: (SKILL_DIMENSION_CONSISTENCY,),
}

# Result status vocabulary (fail closed).
STATUS_COMPLETED = "completed"
STATUS_INSUFFICIENT = "insufficient"
STATUS_BLOCKED = "blocked"
STATUS_SKIPPED = "skipped"
# Phase 4 (additive): a worker that raised, or one that was cooperatively
# cancelled before it ran. Both are isolated, visible, non-completed terminal
# states so a dependent specialist is released fail-closed.
STATUS_ERROR = "error"
STATUS_CANCELLED = "cancelled"

# The planner-derived requirement for a page whose native evidence is genuinely
# insufficient (an alternative read is required). It is a real requirement with a
# real evidence prerequisite that the run's canonical evidence does not satisfy,
# so it can never be silently dropped and coverage can never read "complete".
EVIDENCE_GAP_ORIGIN = "native_evidence_incomplete"

__all__ = [
    "SPECIALIST_PLANNER_VERSION",
    "V2_SPECIALIST_PLANNING_ENABLED",
    "SKILL_EVIDENCE_KINDS",
    "SKILL_ANY_OF_EVIDENCE_KINDS",
    "SKILL_ANY_OF_EVIDENCE_LEVELS",
    "EXECUTION_DEPENDENCIES",
    "EVIDENCE_GAP_ORIGIN",
    "STATUS_COMPLETED",
    "STATUS_INSUFFICIENT",
    "STATUS_BLOCKED",
    "STATUS_SKIPPED",
    "STATUS_ERROR",
    "STATUS_CANCELLED",
    "FollowUpProposal",
    "SpecialistPlan",
    "SpecialistExecution",
    "RequirementOutcome",
    "build_skill_contexts",
    "shared_section_annotation_pair_subjects",
    "comparison_connected_pairs",
    "derive_requirements",
    "derive_evidence_gap_requirements",
    "dependency_graph",
    "independent_requirements",
    "propose_follow_up",
    "plan_specialist_work",
    "run_deterministic_specialists",
    "build_shared_analysis",
    "execute_single_requirement",
    "coverage_report",
    "assemble_decision_record",
]


# ---------------------------------------------------------------------------
# Follow-up contract
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FollowUpProposal:
    """One evidence-driven follow-up *proposal* (never an execution).

    It answers, before any spend, the question-ledger fields required by
    ``ARCHITECTURE_V2.md`` §I.1: the engineering question, the existing
    supporting/conflicting evidence, the exact missing information, why a further
    inspection could resolve it, whether equivalent evidence already exists, and
    the effect on analysis coverage. The embedded :class:`FollowUpDecision` is the
    deterministic necessity verdict.
    """

    question_id: str
    engineering_question: str
    origin: str
    existing_evidence: tuple[str, ...] = ()
    conflicting_evidence: tuple[str, ...] = ()
    missing_information: str = ""
    why_inspection_could_resolve: str = ""
    equivalent_evidence_exists: bool = False
    effect_on_coverage: str = ""
    decision: FollowUpDecision | None = None

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "engineering_question": self.engineering_question,
            "origin": self.origin,
            "existing_evidence": list(self.existing_evidence),
            "conflicting_evidence": list(self.conflicting_evidence),
            "missing_information": self.missing_information,
            "why_inspection_could_resolve": self.why_inspection_could_resolve,
            "equivalent_evidence_exists": self.equivalent_evidence_exists,
            "effect_on_coverage": self.effect_on_coverage,
            "necessary": bool(self.decision and self.decision.necessary),
            "decision": self.decision.to_dict() if self.decision else None,
        }


# ---------------------------------------------------------------------------
# Plan / execution artifacts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SpecialistPlan:
    """The reproducible specialist plan for a run (decision record, no executor)."""

    run_id: str
    planner_version: str
    input_digest: str
    collection_digest: str
    requirements: tuple[AnalysisRequirement, ...]
    routing: RoutingPlan
    availability: tuple[EvidenceAvailability, ...]
    dependencies: tuple[TaskDependency, ...]
    independent_requirement_ids: tuple[str, ...]
    shared_evidence: tuple[SharedEvidenceUse, ...]
    coverage: tuple[CoverageStatus, ...]
    questions: tuple[Mapping[str, Any], ...]
    follow_up: tuple[FollowUpProposal, ...]
    orchestration: OrchestrationPlan

    def fingerprint(self) -> str:
        return stable_hash(
            "specialist-plan", SPECIALIST_PLANNER_VERSION,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")),
        )

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "planner_version": self.planner_version,
            "input_digest": self.input_digest,
            "collection_digest": self.collection_digest,
            "requirements": [r.to_dict() for r in self.requirements],
            "routing": self.routing.to_dict(),
            "availability": [a.to_dict() for a in self.availability],
            "dependencies": [d.to_dict() for d in self.dependencies],
            "independent_requirement_ids": list(self.independent_requirement_ids),
            "shared_evidence": [s.to_dict() for s in self.shared_evidence],
            "coverage": [c.to_dict() for c in self.coverage],
            "questions": [dict(q) for q in self.questions],
            "follow_up": [f.to_dict() for f in self.follow_up],
            "orchestration": self.orchestration.to_dict(),
        }


@dataclass(frozen=True)
class SpecialistExecution:
    """The structured results of executing a :class:`SpecialistPlan`."""

    run_id: str
    plan_digest: str
    results: tuple[SpecialistResult, ...]
    candidates: tuple[Mapping[str, Any], ...]
    contradictions: tuple[Mapping[str, Any], ...]
    unresolved_questions: tuple[Mapping[str, Any], ...]
    status: str

    def fingerprint(self) -> str:
        return stable_hash(
            "specialist-execution", self.status,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")),
        )

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "plan_digest": self.plan_digest,
            "status": self.status,
            "results": [r.to_dict() for r in self.results],
            "candidates": [dict(c) for c in self.candidates],
            "contradictions": [dict(c) for c in self.contradictions],
            "unresolved_questions": [dict(q) for q in self.unresolved_questions],
        }


# ---------------------------------------------------------------------------
# Skill contexts and evidence-driven requirements
# ---------------------------------------------------------------------------


def _edge_count(drawing: DrawingModel, graph: Any) -> int:
    if graph is not None:
        return sum(
            1
            for r in graph.relationships
            if drawing.page_uid in (r.source_page_uid, r.target_page_uid)
        )
    return sum(1 for r in drawing.relationships if r.resolved)


def build_skill_contexts(
    collection: CollectionModel, *, graph: Any = None, default_unit: str | None = None
) -> tuple[SkillContext, ...]:
    """Project the canonical collection into routing contexts (pure).

    The context is derived from the canonical evidence — never by re-extracting a
    page — so the router sees exactly the evidence the specialists will consume.
    The dimension counts include correctly admitted, source-bound *localized*
    (model) dimensions (via the canonical adapter), so a raster-only page that
    carries a trustworthy localized dimension is routed into the dimension skill
    exactly like a natively readable page — and a page whose localized reading is
    unusable is not.
    """
    out: list[SkillContext] = []
    for d in collection.drawings:
        identity = d.identity
        localized = localized_dimension_observations(
            d.observations,
            page_uid=d.page_uid,
            source_identifier=identity.full_identifier if identity else None,
            page_source_sha256=d.source_file_sha256,
            default_unit=default_unit,
        )
        # A level tag is an element identity, not a structural grid axis; a
        # scalar cover specification is an element-class property, not a grid
        # span. Keep the routing provenance honest.
        has_axis_grid = any(
            o.element_identifier
            and o.family != "level"
            and o.property_name != "concrete_cover"
            for o in d.dimensions
        ) or any(
            o.element_identifier and o.property_name != "concrete_cover"
            for o in localized
        )
        # The *logical comparison slots* this drawing can actually contribute.
        # The router uses the intersection across a related pair so an edge alone
        # never schedules a vacuous pair comparison. Incomparable readings are
        # excluded by ``dimension_subject``'s caller below (only comparable ones).
        subjects = sorted(
            {
                dimension_subject(o)
                for o in d.dimensions
                if o.comparable
            }
            | {
                dimension_subject(o)
                for o in localized
                if o.comparable()
            }
        )
        out.append(
            SkillContext(
                page_uid=d.page_uid,
                run_id=d.run_id,
                drawing_identifier=identity.full_identifier if identity else None,
                drawing_category=identity.drawing_category if identity else None,
                drawing_type=identity.drawing_type if identity else None,
                discipline=identity.discipline if identity else None,
                scale=identity.scale if identity else None,
                has_native_text=bool(d.native_text),
                dimension_token_count=len(d.dimensions) + len(localized),
                comparable_dimension_count=(
                    len(d.comparable_dimensions())
                    + sum(1 for o in localized if o.comparable())
                ),
                has_axis_grid=has_axis_grid,
                relationship_edge_count=_edge_count(d, graph),
                observation_types=tuple(
                    sorted({o.observation_type for o in d.observations})
                ),
                extra={"comparison_subjects": subjects},
            )
        )
    out.sort(key=lambda c: c.page_uid)
    return tuple(out)


def shared_section_annotation_pair_subjects(
    db: Database,
    run_id: str,
    collection: CollectionModel,
    *,
    graph: Any = None,
) -> dict[frozenset[str], frozenset[tuple[str, str, str]]]:
    """Admitted type-level subject slots for the shared-section sibling relation.

    This is the V2 projection of the correspondence the V1 native comparison
    already consumes. It reuses the single owner of the sibling relation
    (:func:`bim_engine.native_dimension_comparison.shared_section_context_pairs`)
    and only admits a pair when both pages carry the **same** already-admitted
    general printed-dimension annotation subject (element, property, direction).

    The pair selection mirrors the established V1 bound: for each subject, one
    deterministic anchor page is compared with each other page. The printed value
    is never used to choose a subject or a pair. The relation alone never widens a
    comparison: every returned pair is returned together with the exact subject
    slots it may compare.
    """
    try:
        from .native_dimension_comparison import shared_section_context_pairs

        shared_pairs, _evidence = shared_section_context_pairs(
            db, run_id, graph=graph
        )
    except Exception:
        # A relation derivation failure is an explicit coverage gap, never a
        # fabricated pair.
        return {}
    if not shared_pairs:
        return {}
    pages_by_subject: dict[tuple[str, str, str], set[str]] = {}
    for drawing in collection.drawings:
        for dimension in drawing.dimensions:
            if dimension.basis != DIM_BASIS_NATIVE_GENERAL_ANNOTATION:
                continue
            if not dimension.comparable or not dimension.element_identifier:
                continue
            pages_by_subject.setdefault(
                dimension_subject(dimension), set()
            ).add(drawing.page_uid)
    if not pages_by_subject:
        return {}
    ordered_shared = sorted(shared_pairs, key=lambda pair: tuple(sorted(pair)))
    out: dict[frozenset[str], set[tuple[str, str, str]]] = {}
    for subject, pages in sorted(pages_by_subject.items(), key=lambda item: repr(item[0])):
        ordered_pages = sorted(pages)
        anchor = ordered_pages[0]
        if len(ordered_pages) < 2:
            continue
        for pair in ordered_shared:
            if len(pair) != 2:
                continue
            if anchor not in pair:
                continue
            if set(pair) <= pages:
                out.setdefault(pair, set()).add(subject)
    return {pair: frozenset(subjects) for pair, subjects in out.items()}


def comparison_connected_pairs(
    db: Database,
    run_id: str,
    collection: CollectionModel,
    *,
    graph: Any = None,
) -> frozenset[frozenset[str]]:
    """The evidence-bounded page-pair set the deterministic comparator may use.

    The stored resolved relationships remain the general authority. The bounded
    shared-section sibling pairs are added only for the exact admitted type-level
    annotation subjects computed by
    :func:`shared_section_annotation_pair_subjects`.
    """
    pairs: set[frozenset[str]] = set(
        graph.resolved_page_pairs() if graph is not None else ()
    )
    pairs.update(
        shared_section_annotation_pair_subjects(
            db, run_id, collection, graph=graph
        )
    )
    return frozenset(pairs)



def derive_requirements(
    run_id: str,
    routing: RoutingPlan,
    *,
    evidence_kinds: Mapping[str, Sequence[str]] | None = None,
    any_of_evidence_kinds: Mapping[str, Sequence[str]] | None = None,
    any_of_evidence_levels: Mapping[str, Sequence[str]] | None = None,
) -> tuple[AnalysisRequirement, ...]:
    """Turn the *selected* routing decisions into explicit requirements.

    A skill that the router did not select yields **no** requirement (fail closed
    to no work). Each requirement names the canonical evidence kinds the
    specialist needs, so the prerequisite check is over real evidence rather than
    a plan-level assertion.
    """
    kinds_by_skill = evidence_kinds or SKILL_EVIDENCE_KINDS
    # An explicit `evidence_kinds` mapping (a caller defining the kind scheme
    # entirely) disables the default disjunction too; the defaults apply only when
    # the caller passes neither mapping.
    any_of_by_skill = (
        any_of_evidence_kinds
        if any_of_evidence_kinds is not None
        else (SKILL_ANY_OF_EVIDENCE_KINDS if evidence_kinds is None else {})
    )
    any_levels_by_skill = (
        any_of_evidence_levels
        if any_of_evidence_levels is not None
        else (SKILL_ANY_OF_EVIDENCE_LEVELS if evidence_kinds is None else {})
    )
    out: list[AnalysisRequirement] = []
    for decision in routing.decisions:
        if not decision.selected:
            continue
        req_kinds = tuple(kinds_by_skill.get(decision.skill_id, ()))
        any_kinds = tuple(any_of_by_skill.get(decision.skill_id, ()))
        any_levels = tuple(
            sorted(
                (kind, tuple(levels))
                for kind, levels in any_levels_by_skill.get(
                    decision.skill_id, {}
                ).items()
            )
        )
        if not req_kinds and not any_kinds:
            # A selected skill with no declared canonical evidence prerequisite
            # (neither mandatory nor alternative) would otherwise be trivially
            # "satisfied" by zero evidence. Fail closed to no work instead of
            # emitting a vacuous requirement.
            continue
        prerequisites = tuple(
            EvidencePrerequisite(evidence_kind=k) for k in req_kinds
        )
        if (
            decision.scope == ROUTE_SCOPE_RELATIONSHIP
            and decision.page_uid
            and decision.target_page_uid
        ):
            out.append(
                AnalysisRequirement(
                    requirement_id=stable_hash(
                        "v2-req", run_id, decision.skill_id, decision.skill_version,
                        decision.scope, decision.page_uid, decision.target_page_uid,
                    ),
                    question=(
                        f"do the related drawings {decision.page_uid} and "
                        f"{decision.target_page_uid} carry the evidence "
                        f"{decision.skill_id} needs, and does that evidence agree?"
                    ),
                    scope=SCOPE_RELATIONSHIP,
                    skill_id=decision.skill_id,
                    skill_version=decision.skill_version,
                    page_uid=decision.page_uid,
                    target_page_uid=decision.target_page_uid,
                    required_evidence_kinds=req_kinds,
                    any_of_evidence_kinds=any_kinds,
                    any_of_evidence_levels=any_levels,
                    prerequisites=prerequisites,
                    severity=SEV_INQUIRY,
                    subject_element_identifiers=tuple(
                        getattr(decision, "subject_filter", ()) or ()
                    ),
                )
            )
        elif decision.page_uid:
            out.append(
                AnalysisRequirement(
                    requirement_id=stable_hash(
                        "v2-req", run_id, decision.skill_id, decision.skill_version,
                        decision.scope, decision.page_uid, "",
                    ),
                    question=(
                        f"does page {decision.page_uid} carry the evidence "
                        f"{decision.skill_id} needs?"
                    ),
                    scope=SCOPE_PAGE,
                    skill_id=decision.skill_id,
                    skill_version=decision.skill_version,
                    page_uid=decision.page_uid,
                    required_evidence_kinds=req_kinds,
                    any_of_evidence_kinds=any_kinds,
                    any_of_evidence_levels=any_levels,
                    prerequisites=prerequisites,
                )
            )
    out.sort(key=lambda r: r.dedupe_key())
    return tuple(out)


def derive_evidence_gap_requirements(
    db: Database,
    run_id: str,
    collection: CollectionModel,
    *,
    page_completeness: Mapping[str, Any] | None = None,
) -> tuple[AnalysisRequirement, ...]:
    """Requirements for pages whose native evidence is genuinely insufficient.

    A page that could not be read natively (``requires_alternative`` or not
    ``extracted``) yields a requirement whose prerequisite is a visual
    observation the run does not have. It is therefore never satisfied, so the
    page cannot be reported as covered — the gap stays explicit and a further
    interpretation is demonstrably required. No evidence is fabricated.
    """
    out: list[AnalysisRequirement] = []
    for drawing in collection.drawings:
        if page_completeness is not None and drawing.page_uid in page_completeness:
            completeness = page_completeness[drawing.page_uid]
        else:
            completeness = extraction_completeness(db, drawing.page_uid)
        if completeness.complete:
            continue
        out.append(
            AnalysisRequirement(
                requirement_id=stable_hash(
                    "v2-req", run_id, "", "", SCOPE_PAGE, drawing.page_uid,
                    EVIDENCE_GAP_ORIGIN,
                ),
                question=(
                    f"can the content of page {drawing.page_uid} be read at all? "
                    "its native extraction was insufficient and requires an "
                    "alternative read"
                ),
                scope=SCOPE_PAGE,
                skill_id=None,
                skill_version=None,
                page_uid=drawing.page_uid,
                required_evidence_kinds=(EVK_VISUAL_OBSERVATION,),
                # Only a *conclusive* visual read closes the readability gap: a
                # verified fact, or a localized+cross-checked model candidate. A
                # merely-present but semantically insufficient observation
                # (uncertain/unusable) must not close a genuine question.
                required_evidence_levels=(
                    EVID_VERIFIED_FACT,
                    EVID_AI_SUPPORTED_CANDIDATE,
                ),
                prerequisites=(
                    EvidencePrerequisite(evidence_kind=EVK_VISUAL_OBSERVATION),
                ),
                severity=SEV_INQUIRY,
            )
        )
    out.sort(key=lambda r: r.dedupe_key())
    return tuple(out)


def _gap_questions(
    requirements: Sequence[AnalysisRequirement],
    availability_by_req: Mapping[str, EvidenceAvailability],
) -> tuple[Mapping[str, Any], ...]:
    """Project the *unsatisfied* evidence-gap requirements into the ledger.

    A gap requirement that has been satisfied (a usable visual observation now
    closes it) must not leave a contradictory open question behind.
    """
    out: list[Mapping[str, Any]] = []
    for req in requirements:
        if req.skill_id is not None:
            continue
        availability = availability_by_req.get(req.requirement_id)
        if availability is not None and availability.satisfied:
            continue
        out.append(
            {
                "question_id": stable_hash("v2-q", req.requirement_id, EVIDENCE_GAP_ORIGIN),
                "statement": req.question,
                "origin": EVIDENCE_GAP_ORIGIN,
                "status": QUESTION_OPEN,
                "existing_evidence": [],
                "why_insufficient": (
                    "the page's native text layer was insufficient and no usable "
                    "visual observation evidence resolves it"
                ),
                "resolution_requirement": "a higher-resolution visual read of the page",
                "missing_kind": "missing_evidence",
                "page_uid": req.page_uid,
                "subject_key": None,
            }
        )
    return tuple(out)


def _relationship_gap_questions(
    run_id: str, pairs: Sequence[tuple[str, str]]
) -> tuple[Mapping[str, Any], ...]:
    """Questions for a routed page pair that has no resolved relationship edge.

    The router's candidate set and the comparison's allowed set must not diverge:
    scheduling a cross-drawing comparison the executor cannot perform would
    silently report the pair as covered. A routed-but-unresolvable pair is
    surfaced as an explicit open question instead.
    """
    out: list[Mapping[str, Any]] = []
    for a, b in sorted({tuple(sorted((x, y))) for x, y in pairs}):
        out.append(
            {
                "question_id": stable_hash(
                    "v2-q", run_id, a, b, RELATIONSHIP_UNRESOLVED_ORIGIN
                ),
                "statement": (
                    f"do drawings {a} and {b} have a resolved relationship that "
                    "permits a cross-drawing comparison?"
                ),
                "origin": RELATIONSHIP_UNRESOLVED_ORIGIN,
                "status": QUESTION_OPEN,
                "existing_evidence": [],
                "why_insufficient": (
                    "the routing candidate pair has no resolved relationship edge, "
                    "so a cross-drawing comparison cannot be performed"
                ),
                "resolution_requirement": "a resolved relationship edge between the two drawings",
                "missing_kind": "missing_evidence",
                "page_uid": a,
                "subject_key": b,
            }
        )
    return tuple(out)


def _required_comparison_questions(
    run_id: str,
    collection: CollectionModel,
    graph: Any,
    *,
    page_completeness: Mapping[str, Any],
    default_unit: str | None = None,
) -> tuple[Mapping[str, Any], ...]:
    """Questions for a comparison-ready visual reading that was never compared.

    A page whose native extraction was insufficient has **no** native evidence; its
    only evidence is a model (visual) reading. When that reading is
    *comparison-ready* — a model-localized, element-bound grid-span measurement
    (``localized_dimension_observations`` already refuses everything weaker) — the
    engineering review must corroborate it by comparing it against the counterpart
    drawing. That comparison requires a **resolved relationship edge**. If the
    page has none, the required comparison was not performed, so the page (and the
    review) must not be reported as covered.

    This is deliberately narrow: it is *not* "a drawing without cross-references is
    incomplete". Only a page that (a) genuinely required an alternative read, (b)
    actually produced an element-bound comparison-ready reading, and (c) has no
    resolved relationship is affected. A natively-readable drawing with no
    relationship, and an unreadable page whose model reading is not element-bound
    (e.g. a bare value or a non-engineering fragment), are unaffected. The
    resolution is a resolved relationship edge, never a further page read, so it
    justifies no paid perception.
    """
    resolved = frozenset(frozenset(pair) for pair in graph.resolved_page_pairs())
    out: list[Mapping[str, Any]] = []
    for drawing in collection.drawings:
        page_uid = drawing.page_uid
        # `page_completeness` is required (the planner always supplies the full
        # map); a page missing from it is treated as *not* flagged, so the rule can
        # never over-flag on incomplete information.
        completeness = page_completeness.get(page_uid)
        if completeness is None or completeness.complete:
            continue
        if any(page_uid in pair for pair in resolved):
            # The page participates in at least one resolved relationship, so its
            # comparison-ready readings can (and do) take part in comparisons.
            continue
        identity = drawing.identity
        localized = localized_dimension_observations(
            drawing.observations,
            page_uid=page_uid,
            source_identifier=identity.full_identifier if identity else None,
            page_source_sha256=drawing.source_file_sha256,
            default_unit=default_unit,
        )
        elements = sorted(
            {
                str(x.element_identifier)
                for x in localized
                if x.comparable() and x.element_identifier
            }
        )
        if not elements:
            continue
        out.append(
            {
                "question_id": stable_hash(
                    "v2-q", run_id, page_uid, COMPARISON_NOT_PERFORMED_ORIGIN
                ),
                "statement": (
                    f"was the comparison-ready visual reading of grid element "
                    f"{', '.join(elements)} on page {page_uid} corroborated against "
                    "a related drawing?"
                ),
                "origin": COMPARISON_NOT_PERFORMED_ORIGIN,
                "status": QUESTION_OPEN,
                "existing_evidence": [f"page:{page_uid}"],
                "why_insufficient": (
                    "the page's native text was insufficient, so its only evidence is "
                    "a model reading; the reading is comparison-ready but the page has "
                    "no resolved relationship to a counterpart drawing, so the "
                    "cross-drawing comparison that would corroborate it was not "
                    "performed"
                ),
                "resolution_requirement": (
                    "a resolved relationship edge to the counterpart drawing and a "
                    "performed dimension comparison (or an independent native "
                    "corroboration of the reading)"
                ),
                "missing_kind": "missing_evidence",
                "page_uid": page_uid,
                # A distinct subject key: this question is not the page-readability
                # gap and must not share its follow-up region identity.
                "subject_key": "uncompared:" + ",".join(elements),
            }
        )
    out.sort(key=lambda q: str(q["question_id"]))
    return tuple(out)


def _non_comparable_questions(
    collection: CollectionModel,
) -> tuple[Mapping[str, Any], ...]:
    """Questions for a page whose printed dimensions could not all be resolved.

    A page is not covered merely because a dimension envelope exists: it must be
    flagged when it has **no** individually-comparable dimension annotation, or
    when it carries any *quarantined* token (combined/ambiguous/unsupported) —
    even alongside comparable tokens. A native element-class specification note
    (such as a concrete-cover declaration) is not a dimension annotation and does
    not resolve the page's generic dimension readings, so it cannot suppress this
    question. Otherwise the ambiguous or unbound reading would silently disappear.
    """
    out: list[Mapping[str, Any]] = []
    for drawing in collection.drawings:
        if not drawing.dimensions:
            continue
        drawing_label = (
            drawing.identity.full_identifier
            if drawing.identity and drawing.identity.full_identifier
            else drawing.page_uid
        )
        page_label = (
            f"blaðsíða {int(drawing.page_index) + 1}"
            if isinstance(drawing.page_index, int)
            else f"blað {drawing.page_uid[:12]}"
        )
        unresolved_locations = [
            d
            for d in drawing.dimensions
            if (
                d.validation_status == VALID_QUARANTINED
                or not d.comparable
                or not d.element_identifier
            )
            and d.pdf_x is not None
            and d.pdf_y is not None
        ]
        location_text = ""
        if unresolved_locations:
            shown = ", ".join(
                f"({float(d.pdf_x):.0f}, {float(d.pdf_y):.0f}) pt"
                for d in unresolved_locations[:3]
            )
            location_text = f" nálægt {shown}"
        has_quarantined = any(
            d.validation_status == VALID_QUARANTINED for d in drawing.dimensions
        )
        # A page that gained a new element-bound chain must not be reported as
        # fully covered while its other printed dimensions remain unbound. This
        # branch only affects pages that actually carry chained evidence; the
        # existing rule is unchanged for every other page.
        has_chain_evidence = any(
            d.basis == DIM_BASIS_NATIVE_TAGGED_CHAIN for d in drawing.dimensions
        )
        has_chain = any(
            d.basis == DIM_BASIS_NATIVE_TAGGED_CHAIN and d.comparable
            for d in drawing.dimensions
        )
        unbound_measurements = [
            d
            for d in drawing.dimensions
            if d.basis == DIM_BASIS_NATIVE_MEASUREMENT and not d.element_identifier
        ]
        if (
            drawing.comparable_annotation_dimensions()
            and not has_quarantined
            and not (has_chain and unbound_measurements)
        ):
            continue
        if has_chain_evidence:
            quarantine_notes = [
                d.validation_note
                for d in drawing.dimensions
                if d.validation_status == VALID_QUARANTINED and d.validation_note
            ]
            if unbound_measurements and has_chain:
                statement = (
                    f"do the remaining {len(unbound_measurements)} printed dimension "
                    f"annotations on drawing {drawing_label} ({page_label})"
                    f"{location_text} have a defensible "
                    "element/property binding? some element-bound chains were resolved, "
                    "but not all printed dimensions are bound"
                )
                why = (
                    "the page carries at least one geometrically bound element/property "
                    "reading, but other printed dimension tokens remain unbound and "
                    "cannot be compared"
                )
                resolution = (
                    "a defensible element/property binding for the remaining printed "
                    "dimension annotations"
                )
            else:
                statement = (
                    f"do the quarantined dimension readings on drawing "
                    f"{drawing_label} ({page_label}){location_text} have a "
                    "defensible unit/element binding?"
                )
                why = (
                    "at least one printed dimension reading was quarantined"
                    + (
                        ": " + "; ".join(dict.fromkeys(quarantine_notes))
                        if quarantine_notes
                        else " for insufficient evidence"
                    )
                )
                resolution = (
                    "the missing unit/geometry evidence, or a corrected/cleaned "
                    "annotation"
                )
        else:
            statement = (
                f"are the dimension annotations on drawing {drawing_label} "
                f"({page_label}){location_text} comparable? none could be "
                "individually resolved"
            )
            why = (
                "every printed dimension token was ambiguous or combined and was "
                "quarantined for investigation"
            )
            resolution = (
                "a defensible element/property binding for the remaining printed "
                "dimension annotations (for example a printed element mark whose "
                "dimension line and measured span are geometrically attached)"
            )
        out.append(
            {
                "question_id": stable_hash(
                    "v2-q", drawing.run_id, drawing.page_uid, "dimensions_not_comparable"
                ),
                "statement": statement,
                "origin": "dimensions_not_comparable",
                "status": QUESTION_OPEN,
                "existing_evidence": [
                    f"drawing:{drawing_label}",
                    f"page:{drawing.page_uid}",
                    *(
                        [
                            "location:"
                            f"{float(unresolved_locations[0].pdf_x):.1f},"
                            f"{float(unresolved_locations[0].pdf_y):.1f}"
                        ]
                        if unresolved_locations
                        else []
                    ),
                ],
                "why_insufficient": why,
                "resolution_requirement": resolution,
                "missing_kind": "insufficient_evidence",
                "page_uid": drawing.page_uid,
                # A deterministic, page-scoped *subject* (not ``None``): the
                # follow-up region identity is ``hash(page, subject_key)``, so a
                # subject-less origin would collide with the other subject-less
                # native questions on the same page (``native_projection_truncated``,
                # ``native_evidence_incomplete``) and one could suppress or
                # mis-route the other's escalation. Scoping this question to the
                # page's dimension annotations keeps its region disjoint.
                "subject_key": stable_hash(
                    "v2-dims", drawing.run_id, drawing.page_uid
                ),
            }
        )
    return tuple(out)


def dependency_graph(
    requirements: Sequence[AnalysisRequirement],
) -> tuple[TaskDependency, ...]:
    """The execution dependency edges for the requirements (deterministic)."""
    out: list[TaskDependency] = []
    for req in requirements:
        dep_skills = EXECUTION_DEPENDENCIES.get(req.skill_id or "", ())
        deps: set[str] = set()
        for dep_skill in dep_skills:
            for other in requirements:
                if other.skill_id != dep_skill:
                    continue
                if other.page_uid == req.page_uid or other.target_page_uid == req.page_uid:
                    deps.add(other.dedupe_key())
        out.append(
            TaskDependency(
                task_dedupe_key=req.dedupe_key(),
                depends_on=tuple(sorted(deps)),
            )
        )
    out.sort(key=lambda d: d.task_dedupe_key)
    return tuple(out)


def independent_requirements(
    plan_dependencies: Sequence[TaskDependency],
) -> tuple[str, ...]:
    """The requirement keys with no execution dependency (genuinely independent)."""
    return tuple(
        sorted(d.task_dedupe_key for d in plan_dependencies if not d.depends_on)
    )


def _plan_order(
    requirements: Sequence[AnalysisRequirement],
    dependencies: Sequence[TaskDependency],
) -> tuple[str, ...]:
    """A deterministic topological order (stable; cycles fail open to sort order)."""
    deps_by = {d.task_dedupe_key: set(d.depends_on) for d in dependencies}
    remaining = {r.dedupe_key() for r in requirements}
    order: list[str] = []
    while remaining:
        ready = sorted(
            k for k in remaining if not (deps_by.get(k, set()) & remaining)
        )
        if not ready:
            # A cycle is a contract bug: fail open to a deterministic order
            # rather than dropping work silently.
            order.extend(sorted(remaining))
            break
        for k in ready:
            order.append(k)
            remaining.discard(k)
    return tuple(order)


# ---------------------------------------------------------------------------
# Follow-up proposals
# ---------------------------------------------------------------------------


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip().startswith("{"):
        try:
            obj = json.loads(value)
        except (ValueError, TypeError):
            return None
        if isinstance(obj, Mapping):
            return _as_number(obj.get("value"))
        return None
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _observation_for(
    collection: CollectionModel, question: Mapping[str, Any]
) -> Any:
    page_uid = question.get("page_uid")
    subject_key = question.get("subject_key")
    drawing = collection.drawing(page_uid) if page_uid else None
    if drawing is None or not subject_key:
        return None
    return next(
        (o for o in drawing.observations if o.identity_key == subject_key), None
    )


def _page_envelopes(
    collection: CollectionModel,
    page_uid: str,
    cache: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> tuple[EvidenceEnvelope, ...]:
    """Page envelopes, optionally from a bounded per-plan projection.

    ``envelope_list()`` rebuilds every page's envelopes (including all stable
    hashes). The planner asks for one page's slice per question, so passing a
    per-plan cache avoids thousands of identical full-collection projections
    without changing the envelopes or their order.
    """
    if cache is not None:
        return cache.get(page_uid, ())
    return tuple(
        e for e in collection.envelope_list() if e.page_uid == page_uid
    )


def _normalized_reading_key(value: Any, unit: Any, family: Any) -> tuple[str, float] | None:
    """A comparable ``(family, base_value)`` key via the shared unit rule.

    Uses :func:`~bim_engine.skill_dimension.normalize_dimension_quantity` (the
    single engine conversion) so a native ``7200 mm`` and an observation ``7.2 m``
    compare equal instead of being reported as a false conflict.
    """
    number = _as_number(value)
    if number is None:
        return None
    # A non-finite magnitude is not a comparable reading: refuse it rather than
    # letting NaN/Inf produce a spurious conflict.
    if not math.isfinite(number):
        return None
    unit = str(unit or "").lower()
    family = str(family or ("length" if unit else "unitless"))
    try:
        _u, base, base_family, _basis = normalize_dimension_quantity(
            Quantity(value=float(number), unit=unit, family=family), None
        )
    except (TypeError, ValueError, KeyError):
        # A declared length family with an unlisted unit (e.g. "ft") is not
        # comparable here: refuse rather than propagate the shared rule's error.
        return None
    if not math.isfinite(float(base)):
        return None
    return (str(base_family), float(base))


def _observation_reading_key(obs: Any) -> tuple[str, float] | None:
    normalized = getattr(obs, "normalized_value", None)
    data: Any = normalized
    if isinstance(normalized, str) and normalized.strip().startswith("{"):
        try:
            data = json.loads(normalized)
        except (ValueError, TypeError):
            data = normalized
    if isinstance(data, Mapping):
        return _normalized_reading_key(
            data.get("value"), data.get("unit"), data.get("family")
        )
    return _normalized_reading_key(normalized, None, None)


def _native_reading(
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> tuple[EvidenceEnvelope, bool | None] | None:
    """The deterministic native dimension that re-derives a low-trust observation.

    Returns ``(envelope, agrees)`` where ``agrees`` is ``True`` when the native
    value equals the observed value (in the same unit family, using the shared
    unit rule), ``False`` when a single unambiguous native reading disagrees, and
    ``None`` when the values cannot be compared.

    A native dimension is only bound when the binding is *unambiguous*: several
    native dimensions can share an element/property pair on one sheet (a grid
    span is commonly dimensioned more than once), so the observed value selects
    the exact match. If no value matches and more than one candidate exists, the
    binding is refused (``None``) rather than guessing — a wrong binding would
    emit a false conflict or a false "native answer". A cross-family comparison
    is likewise refused.
    """
    obs = _observation_for(collection, question)
    page_uid = question.get("page_uid")
    if obs is None or not page_uid:
        return None
    candidates = [
        e
        for e in _page_envelopes(collection, page_uid, page_envelopes)
        if e.evidence_kind == EVK_NATIVE_DIMENSION
        # Only a genuine, comparable native reading is a candidate: a
        # quarantined/combined token is preserved (value 0.0 placeholder,
        # comparable False) but must never bind as a conflict or a native answer.
        and e.claim.get("comparable") is True
        # ``ObservationEvidence`` does not project a direction, so only the
        # element and property binding can be matched.
        and e.claim.get("element_identifier") == obs.element_identifier
        and e.claim.get("property_name") == obs.property_name
    ]
    if not candidates:
        return None
    observed_key = _observation_reading_key(obs)
    if observed_key is None:
        # No observed magnitude to compare: only an unambiguous single candidate.
        if len(candidates) == 1:
            return (candidates[0], None)
        return None
    keyed = [
        (e, _normalized_reading_key(e.claim.get("value"), e.claim.get("unit"), e.claim.get("family")))
        for e in candidates
    ]
    # Compare only within the same unit family; a cross-family or unknown-unit
    # pair is not comparable and must not be reported as a conflict.
    same_family = [
        (e, key) for e, key in keyed if key is not None and key[0] == observed_key[0]
    ]
    if not same_family:
        return None
    exact = [e for e, key in same_family if abs(key[1] - observed_key[1]) <= 1e-6]
    if len(exact) == 1:
        return (exact[0], True)
    if len(exact) > 1:
        return None  # two identical native readings: ambiguous
    if len(same_family) == 1:
        return (same_family[0][0], False)  # a single, genuinely disagreeing read
    return None  # several disagreeing readings: ambiguous


def _related_envelope_refs(
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> tuple[str, ...]:
    subject_key = question.get("subject_key")
    page_uid = question.get("page_uid")
    if not subject_key or not page_uid:
        return ()
    return tuple(
        sorted(
            e.identity_key
            for e in _page_envelopes(collection, page_uid, page_envelopes)
            if e.subject_key == subject_key
            # A visual observation's envelope subject is
            # ``element_identifier or identity_key``; match its claim identity too
            # so the observation the question is *about* counts as existing.
            or (
                e.evidence_kind == EVK_VISUAL_OBSERVATION
                and e.claim.get("identity_key") == subject_key
            )
        )
    )


def _page_observation_refs(
    collection: CollectionModel,
    page_uid: Any,
    *,
    usable_only: bool = False,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> tuple[str, ...]:
    """Identity keys of visual observation envelopes on a page.

    ``usable_only`` keeps only evidence that could actually be materialised (so
    an unsupported/rejected claim is never counted as *equivalent evidence*),
    while the unfiltered form recognises that a region was *already inspected*
    (so a redundant paid re-read is suppressed) without closing the question.
    """
    if not page_uid:
        return ()
    return tuple(
        sorted(
            e.identity_key
            for e in _page_envelopes(collection, page_uid, page_envelopes)
            if e.evidence_kind == EVK_VISUAL_OBSERVATION
            and (not usable_only or materialize_allowed(e))
        )
    )


def _native_answer_available(
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> bool:
    if str(question.get("origin") or "") != "low_trust_observation":
        return False
    reading = _native_reading(collection, question, page_envelopes=page_envelopes)
    return reading is not None and reading[1] is True


def _conflicting_evidence_refs(
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> tuple[str, ...]:
    """Native evidence that *contradicts* a low-trust observation, if any.

    Only an unambiguous single disagreeing native reading is reported; an
    ambiguous multi-candidate binding is refused (never guessed) so the decision
    record cannot claim a conflict that was not established.
    """
    if str(question.get("origin") or "") != "low_trust_observation":
        return ()
    reading = _native_reading(collection, question, page_envelopes=page_envelopes)
    if reading is None or reading[1] is not False:
        return ()
    return (reading[0].identity_key,)


def _marginal_resolution_gain(
    db: Database,
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_completeness: Mapping[str, Any] | None = None,
) -> bool:
    """Whether a further inspection could genuinely add resolution.

    Conservative: only a page whose native extraction was *incomplete* and whose
    question needs visual interpretation can gain from a further read. A question
    the native layer can already answer, or one about a drawing that is not in
    the collection, gains nothing. Page completeness is run-invariant and is
    reused from the planner's map when supplied (it is otherwise an extra query).
    """
    origin = str(question.get("origin") or "")
    page_uid = question.get("page_uid")
    if not page_uid:
        return False
    drawing = collection.drawing(page_uid)
    if drawing is None:
        return False
    if origin == "dimensions_not_comparable":
        # A page whose printed dimensions could not be individually resolved is
        # not a dead end. Its own resolution requirement is "a higher-resolution
        # read, or a corrected/cleaned annotation", i.e. a *reading* question —
        # not an extraction failure — so it does not require an incomplete native
        # extraction. A bounded localized read of the ambiguous annotation region
        # can genuinely resolve it, but only when those annotations actually
        # carry a known source coordinate (a trustworthy crop location); with no
        # located ambiguity the question stays native/human and no paid read is
        # authorized.
        return any(
            d.pdf_x is not None
            and d.pdf_y is not None
            and d.validation_status != VALID_QUARANTINED
            for d in getattr(drawing, "dimensions", ()) or ()
        )
    if origin not in ("identity_missing", "low_trust_observation", EVIDENCE_GAP_ORIGIN):
        return False
    if page_completeness is not None and page_uid in page_completeness:
        completeness = page_completeness[page_uid]
    else:
        completeness = extraction_completeness(db, page_uid)
    return bool(completeness.requires_alternative or not completeness.complete)


def _page_observation_evidence(collection: CollectionModel, page_uid: str) -> tuple:
    for d in getattr(collection, "drawings", ()) or ():
        if d.page_uid == page_uid:
            return tuple(getattr(d, "observations", ()) or ())
    return ()


#: Corrective action (§4): a weak reading only warrants a paid re-inspection when
#: it is *engineering-relevant*. The live qualification's fan-out (20 -> 41 pending
#: follow-ups) came from whole-page re-reads of a raster sheet whose short grid
#: markers ("A", "1", "B", ...) were each turned into a mandatory inspection. A
#: non-engineering fragment is still recorded and auditable (the observation stays
#: in the canonical model), but it must not, on its own, authorize a paid crop.
_WEAK_ENGINEERING_OBSERVATION_TYPES = {
    "dimension",
    "measurement",
    "level",
    "elevation",
    "elevation_marker",
    "datum",
    "technical_note",
    "material_note",
    "reinforcement_schedule",
    "section_or_profile",
}


def _weak_reading_is_engineering_relevant(
    collection: CollectionModel, question: Mapping[str, Any]
) -> bool:
    """Whether a weak (low-trust) reading is worth a paid localized re-inspection.

    Deterministic and conservative:

    * a structured measurement/reference observation type is relevant;
    * a reading carrying a unit, or a numeric value of at least three digits (a
      plausible dimension/level), is relevant;
    * a bare 1-2 character fragment (a grid letter/number marker) is **not**
      relevant — it is recorded but not re-inspected.

    A question with no resolvable subject observation defaults to relevant, so a
    genuine engineering gap is never silently suppressed.
    """
    subject = str(question.get("subject_key") or "")
    if not subject:
        return True
    page = str(question.get("page_uid") or "")
    same = [
        o for o in _page_observation_evidence(collection, page)
        if getattr(o, "identity_key", "") == subject
    ]
    if not same:
        return True
    for obs in same:
        if engineering_reading_requires_localized_inspection(obs):
            return True
        otype = str(getattr(obs, "observation_type", "") or "").strip().lower()
        if otype in _WEAK_ENGINEERING_OBSERVATION_TYPES:
            return True
        if getattr(obs, "unit", None):
            return True
        text = str(
            getattr(obs, "text_seen", None)
            or getattr(obs, "target_identifier", None)
            or getattr(obs, "evidence_text", None)
            or ""
        )
        q = parse_quantity(text)
        if q is not None:
            digits = "".join(ch for ch in text if ch.isdigit())
            has_decimal = bool(re.search(r"\d\s*[.,]\s*\d", text))
            # A recognised *length* unit is a measurement; a stray letter suffixed to
            # a digit ("1A", "2x") is a grid/coordinate marker, not a dimension, so
            # only a real measurement family counts (never a bare `q.unit`).
            if len(digits) >= 3 or has_decimal or q.family == "length":
                return True
    return False


def _localized_escalation_justified(
    collection: CollectionModel, question: Mapping[str, Any]
) -> bool:
    """Whether a low-trust overview reading justifies exactly one localized crop.

    Phase 9 (escalation): a low-trust reading of a whole-page overview is not a
    final inspection. A *localized* crop of the same region is justified to obtain
    stronger visual grounding **once**, bounded by two facts stored on the
    evidence itself:

    * a claim that already carries a *trusted* acquisition is resolved — no crop;
    * a claim that already carries a *localized* acquisition was escalated once
      already — no further crop (no uncontrolled re-inspection cycle).

    Only a whole-page overview acquisition (the weak regime) is escalated from.
    """
    from .drawing_model import _OBSERVATION_TRUSTED
    from .v2_localized_inspection import LOCALIZED_RENDER_KIND

    page = str(question.get("page_uid") or "")
    subject = str(question.get("subject_key") or "")
    if not page or not subject:
        return False
    same = [
        o for o in _page_observation_evidence(collection, page)
        if o.identity_key == subject
    ]
    if not same:
        return False
    if any(o.validation_status in _OBSERVATION_TRUSTED for o in same):
        return False
    # Bound escalation to the *region*, not the claim: a localized acquisition
    # already taken for this exact (page, subject) region satisfies the "one
    # justified crop" bound even if it read a *different* value. Without this a
    # crop that disagrees with the overview would re-justify a crop forever
    # (Phase 9 review: escalation convergence).
    region_key = stable_hash(
        "followup-region",
        page.strip().casefold(),
        subject.strip().casefold(),
    )
    page_observations = _page_observation_evidence(collection, page)
    if any(
        str((o.acquisition or {}).get("render_kind") or "") == LOCALIZED_RENDER_KIND
        and str((o.acquisition or {}).get("region_key") or "") == region_key
        for o in page_observations
    ):
        return False
    if any(
        str((o.acquisition or {}).get("render_kind") or "") == LOCALIZED_RENDER_KIND
        for o in same
    ):
        return False
    return any(
        str((o.acquisition or {}).get("render_kind") or "")
        in ("page_overview", "overview", "")
        for o in same
    )


def propose_follow_up(
    db: Database,
    collection: CollectionModel,
    question: Mapping[str, Any],
    *,
    page_completeness: Mapping[str, Any] | None = None,
    localized_escalation: bool = False,
    page_envelopes: Mapping[str, tuple[EvidenceEnvelope, ...]] | None = None,
) -> FollowUpProposal:
    """Build one evidence-driven follow-up proposal for an unresolved question."""
    qid = str(question.get("question_id") or "")
    origin = str(question.get("origin") or "")
    statement = str(question.get("statement") or "")
    related = _related_envelope_refs(
        collection, question, page_envelopes=page_envelopes
    )
    inspected = False
    if origin == EVIDENCE_GAP_ORIGIN:
        # The gap question has no subject_key. Recognise an existing inspection of
        # the page's region so a redundant read is not re-authorized (the gap stays
        # open â€” a weak observation does not close it); only *usable* prior
        # evidence counts as equivalent evidence.
        page_uid = question.get("page_uid")
        inspected = bool(
            _page_observation_refs(
                collection, page_uid, page_envelopes=page_envelopes
            )
        )
        related = tuple(
            sorted(
                set(related)
                | set(
                    _page_observation_refs(
                        collection,
                        page_uid,
                        usable_only=True,
                        page_envelopes=page_envelopes,
                    )
                )
            )
        )
    conflicting = _conflicting_evidence_refs(
        collection, question, page_envelopes=page_envelopes
    )
    existing = tuple(
        sorted(set(question.get("existing_evidence") or ()) | set(related))
    )
    equivalent = bool(related)
    native_answer = _native_answer_available(
        collection, question, page_envelopes=page_envelopes
    )
    marginal = _marginal_resolution_gain(
        db, collection, question, page_completeness=page_completeness
    )
    # Corrective action (§4): a weak reading that is not engineering-relevant (a
    # bare grid marker/fragment) does not on its own justify a paid re-inspection.
    # It stays recorded as an observation; the inspection is simply not necessary.
    engineering_relevant = True
    if origin == "low_trust_observation":
        engineering_relevant = _weak_reading_is_engineering_relevant(collection, question)
        if not engineering_relevant:
            marginal = False
    # Anti-amplification (the DEMO21 failure): a follow-up the model itself
    # requested is not a new region — it has already been inspected. A low-trust
    # observation is the model's own reading of a region it already looked at, and
    # a question whose equivalent evidence already exists must not be re-cropped
    # either. In all three cases no new paid read is justified.
    if localized_escalation and origin == "low_trust_observation":
        # Phase 9: one justified localized crop may follow a low-trust *overview*
        # read; a claim that is trusted or already localized is not re-read.
        already_investigated = not _localized_escalation_justified(collection, question)
    else:
        already_investigated = (
            origin in ("model_requested_followup", "low_trust_observation")
            or inspected
            or (equivalent and origin != "identity_missing")
        )
    decision = decide_follow_up(
        question,
        native_answer_available=native_answer,
        marginal_resolution_gain=marginal,
        already_investigated=already_investigated,
    )
    reason = question.get("why_insufficient") or ""
    requirement = question.get("resolution_requirement") or ""
    if not engineering_relevant:
        why = (
            "the weak reading is a non-engineering fragment/marker (no measurement "
            "or referenced quantity); it stays recorded and auditable, but a paid "
            "re-inspection is not justified"
        )
    elif marginal and not already_investigated and not native_answer:
        why = (
            "the page's native extraction was incomplete and no native evidence "
            "already answers this question, so a higher-resolution read could "
            "recover the missing information"
        )
    elif inspected and not equivalent:
        why = (
            "the page's region was already inspected; the existing observation is "
            "not usable evidence, so the question stays open for human review "
            "without an automatic re-read"
        )
    else:
        why = (
            "a further read would not resolve this question: "
            + (requirement or "no native-evidence gap was established")
        )
    effect = (
        "keeps the containing scope's coverage partial while the question is open"
    )
    return FollowUpProposal(
        question_id=qid,
        engineering_question=statement,
        origin=origin,
        existing_evidence=tuple(existing),
        conflicting_evidence=tuple(conflicting),
        missing_information=str(reason),
        why_inspection_could_resolve=why,
        equivalent_evidence_exists=equivalent,
        effect_on_coverage=effect,
        decision=decision,
    )


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------


def _coverage(
    collection: CollectionModel,
    requirements: Sequence[AnalysisRequirement],
    availability: Sequence[EvidenceAvailability],
    questions: Sequence[Mapping[str, Any]],
) -> tuple[CoverageStatus, ...]:
    # Index the inputs once (page/requirement) so the per-page and per-relationship
    # passes do not rescan the whole collections.
    reqs_by_page: dict[Any, list[AnalysisRequirement]] = {}
    for req in requirements:
        reqs_by_page.setdefault(req.page_uid, []).append(req)
    avail_by_req = {a.requirement_id: a for a in availability}
    questions_by_page: dict[Any, list[Mapping[str, Any]]] = {}
    for q in questions:
        questions_by_page.setdefault(q.get("page_uid"), []).append(q)

    out: list[CoverageStatus] = []
    for d in collection.drawings:
        page_reqs = reqs_by_page.get(d.page_uid, [])
        page_avail = [
            avail_by_req[r.requirement_id]
            for r in page_reqs
            if r.requirement_id in avail_by_req
        ]
        out.append(
            build_coverage(
                SCOPE_PAGE, d.page_uid, page_reqs, page_avail,
                questions_by_page.get(d.page_uid, []),
            )
        )
    # One relationship coverage row per page pair (aggregating every
    # relationship-scope requirement for that pair), so a second relationship
    # skill cannot silently duplicate the row.
    rel_by_key: dict[str, list[AnalysisRequirement]] = {}
    for r in requirements:
        if r.scope == SCOPE_RELATIONSHIP:
            pair_key = "->".join(sorted((str(r.page_uid), str(r.target_page_uid))))
            rel_by_key.setdefault(pair_key, []).append(r)
    for key, rel_reqs in rel_by_key.items():
        avail = [
            avail_by_req[r.requirement_id]
            for r in rel_reqs
            if r.requirement_id in avail_by_req
        ]
        out.append(build_coverage(SCOPE_RELATIONSHIP, key, rel_reqs, avail, []))
    out.append(
        build_coverage(SCOPE_COLLECTION, collection.run_id, requirements, availability, questions)
    )
    return tuple(out)


def plan_specialist_work(
    db: Database,
    run_id: str,
    *,
    collection: CollectionModel | None = None,
    registry: SkillRegistry | None = None,
    graph: Any = None,
    additional_pair_subjects: (
        Mapping[frozenset[str], frozenset[tuple[str, str, str]]] | None
    ) = None,
) -> SpecialistPlan:
    """Plan the deterministic specialist work for a run (pure decision record).

    Uses the existing :class:`~bim_engine.skill_router.SkillRouter` for selection
    and the existing canonical evidence index for prerequisite resolution. It
    performs no scheduling and no writes.
    """
    from .cross_drawing import build_cross_drawing_graph

    registry = registry or default_registry()
    collection = collection or build_collection_model(db, run_id)
    graph = graph or build_cross_drawing_graph(db, run_id)
    collection_digest = collection.fingerprint()
    default_unit = detect_default_unit(db, run_id)

    contexts = build_skill_contexts(
        collection, graph=graph, default_unit=default_unit
    )
    if additional_pair_subjects is None:
        additional_pair_subjects = shared_section_annotation_pair_subjects(
            db, run_id, collection, graph=graph
        )
    routing = SkillRouter(registry).route(
        run_id, contexts, graph=graph, require_subject_gate=True,
        additional_pair_subjects=additional_pair_subjects,
    )
    routed = derive_requirements(run_id, routing)

    # The router's candidate set and the comparison's allowed set must not
    # diverge: a relationship requirement is only actionable when the pair has a
    # *resolved* edge (the executor compares resolved pairs) or an independently
    # derived, subject-bounded shared-section relation. A routed pair without one
    # is dropped and surfaced as an explicit open question.
    allowed_pairs = frozenset(graph.resolved_page_pairs()) | frozenset(
        additional_pair_subjects
    )
    actionable: list[AnalysisRequirement] = []
    dropped_pairs: set[tuple[str, str]] = set()
    for req in routed:
        if req.scope == SCOPE_RELATIONSHIP and req.page_uid and req.target_page_uid:
            if frozenset((req.page_uid, req.target_page_uid)) not in allowed_pairs:
                dropped_pairs.add(tuple(sorted((req.page_uid, req.target_page_uid))))
                continue
        actionable.append(req)

    # Page extraction completeness is run-invariant: compute it once and reuse it
    # for gap derivation and for the follow-up proposals.
    page_completeness = {
        d.page_uid: extraction_completeness(db, d.page_uid) for d in collection.drawings
    }

    gaps = derive_evidence_gap_requirements(
        db, run_id, collection, page_completeness=page_completeness
    )
    requirements = tuple(sorted((*actionable, *gaps), key=lambda r: r.dedupe_key()))
    index = collection.evidence_index()
    # Resolve the prerequisites once against the current run's evidence. The
    # planner has no *prior accepted* generation to compare against, so it does
    # not pass `known_envelopes` (passing the live index as its own "known" set
    # would be a self-comparison that can never detect staleness); generation
    # fail-closed lives in `resolve_requirements` for callers that do supply one.
    availability = resolve_requirements(requirements, index)
    availability_by_req = {a.requirement_id: a for a in availability}
    shared = shared_evidence_use(requirements, availability)
    dependencies = dependency_graph(requirements)
    questions = tuple(
        sorted(
            (
                *(q.to_dict() for q in collection.questions),
                *_gap_questions(gaps, availability_by_req),
                *_non_comparable_questions(collection),
                *_relationship_gap_questions(run_id, sorted(dropped_pairs)),
                *_required_comparison_questions(
                    run_id, collection, graph,
                    page_completeness=page_completeness, default_unit=default_unit,
                ),
            ),
            key=lambda q: q["question_id"],
        )
    )
    # Bounded per-plan projection. The canonical envelope order is preserved
    # exactly (the list comes from `CollectionModel.envelope_list()`), so every
    # identity key, generation key, evidence input and follow-up decision is
    # unchanged; only repeated full-collection recomputation is avoided.
    grouped_envelopes: dict[str, list[EvidenceEnvelope]] = {
        d.page_uid: [] for d in collection.drawings
    }
    for envelope in collection.envelope_list():
        grouped_envelopes.setdefault(envelope.page_uid, []).append(envelope)
    envelopes_by_page = {
        page_uid: tuple(items) for page_uid, items in grouped_envelopes.items()
    }
    follow_up = tuple(
        propose_follow_up(
            db,
            collection,
            q,
            page_completeness=page_completeness,
            page_envelopes=envelopes_by_page,
        )
        for q in questions
    )
    coverage = _coverage(collection, requirements, availability, questions)
    orchestration = assemble_plan(
        run_id,
        requirements=requirements,
        evidence_index=index,
        questions=questions,
        follow_up_decisions=tuple(
            p.decision for p in follow_up if p.decision is not None
        ),
        input_digest=collection_digest,
        availability=availability,
        shared_evidence=shared,
    )
    return SpecialistPlan(
        run_id=run_id,
        planner_version=SPECIALIST_PLANNER_VERSION,
        input_digest=collection_digest,
        collection_digest=collection_digest,
        requirements=requirements,
        routing=routing,
        availability=availability,
        dependencies=dependencies,
        independent_requirement_ids=independent_requirements(dependencies),
        shared_evidence=shared,
        coverage=coverage,
        questions=questions,
        follow_up=follow_up,
        orchestration=orchestration,
    )


# ---------------------------------------------------------------------------
# Deterministic execution
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _ExecContext:
    db: Database
    run_id: str
    collection: CollectionModel
    graph: Any
    requirement: AnalysisRequirement
    availability: EvidenceAvailability
    analysis: Any
    prior_contradictions: tuple[Mapping[str, Any], ...]
    #: The drawing set's declared default unit, resolved once on the main thread.
    #: A worker must never touch the (thread-affine) SQLite connection, so the
    #: value is threaded through the execution context rather than re-derived
    #: inside the specialist.
    default_unit: str | None = None


@dataclass(frozen=True)
class _ExecOutcome:
    candidates: tuple[Mapping[str, Any], ...] = ()
    contradictions: tuple[Mapping[str, Any], ...] = ()
    observations: tuple[Mapping[str, Any], ...] = ()
    questions: tuple[Mapping[str, Any], ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)


def _to_dimension_observation(
    page_uid: str, source_identifier: str | None, d: Any
) -> DimensionObservation:
    """Adapt canonical :class:`DimensionEvidence` to the comparison value type.

    This is a value adapter, not a second extractor: the comparison rule itself
    remains :func:`~bim_engine.skill_dimension.compare_dimension_pairs`.
    """
    loc = ""
    if d.pdf_x is not None and d.pdf_y is not None:
        loc = f" at ({float(d.pdf_x):.0f}, {float(d.pdf_y):.0f}) pt"
    between = f" between axes {d.element_identifier}" if d.element_identifier else ""
    preserved = getattr(d, "evidence_text", None)
    return DimensionObservation(
        page_uid=page_uid,
        source_identifier=source_identifier,
        raw_value=d.raw_value,
        value=float(d.value),
        unit=d.unit,
        family=d.family,
        direction=d.direction,
        element_identifier=d.element_identifier,
        property_name=d.property_name,
        pdf_x=float(d.pdf_x or 0.0),
        pdf_y=float(d.pdf_y or 0.0),
        evidence_text=preserved or f"{d.raw_value}{loc}{between}",
        basis=d.basis,
        validation_status=d.validation_status,
        unit_basis=d.unit_basis,
        datum=getattr(d, "datum", None),
        validation_note=getattr(d, "validation_note", None),
        element_type=getattr(d, "element_type", None),
        evidence_geometry=getattr(d, "evidence_geometry", None),
        matching_basis=getattr(d, "matching_basis", None),
    )


def _observations_for_page(
    collection: CollectionModel, page_uid: str, *, default_unit: str | None = None
) -> tuple[DimensionObservation, ...]:
    """Every comparison-ready dimension on a page: native + localized model.

    The localized (model) dimensions come from the canonical adapter, which admits
    a reading only when it is trusted, source-bound, genuinely localized,
    element-bound and a valid length measurement. A raw model number is therefore
    never turned into a dimension.
    """
    drawing = collection.drawing(page_uid)
    if drawing is None:
        return ()
    source_identifier = drawing.identity.full_identifier if drawing.identity else None
    native = tuple(
        _to_dimension_observation(page_uid, source_identifier, d)
        for d in drawing.dimensions
    )
    localized = localized_dimension_observations(
        drawing.observations,
        page_uid=page_uid,
        source_identifier=source_identifier,
        page_source_sha256=drawing.source_file_sha256,
        default_unit=default_unit,
    )
    return native + localized


def _comparison_anchor(o: DimensionObservation) -> Mapping[str, Any]:
    """One side of a comparison with its source-grounded provenance.

    Coordinates, basis and datum are copied verbatim. A model-localized reading
    keeps its ``basis`` and approximate status, so an AI-supported side can never
    be mistaken for verified native PDF text downstream.
    """
    return {
        "page_uid": o.page_uid,
        "source_identifier": o.source_identifier,
        "raw_value": o.raw_value,
        "value": o.value,
        "unit": o.unit,
        "family": o.family,
        "direction": o.direction,
        "element_identifier": o.element_identifier,
        "property_name": o.property_name,
        "datum": o.datum,
        "basis": o.basis,
        "unit_basis": o.unit_basis,
        "validation_status": o.validation_status,
        "validation_note": o.validation_note,
        "pdf_x": o.pdf_x,
        "pdf_y": o.pdf_y,
        "evidence_text": o.evidence_text,
        "approximate": o.basis == DIM_BASIS_MODEL_LOCALIZED,
        "element_type": o.element_type,
        "matching_basis": o.matching_basis,
        "evidence_geometry": (
            dict(o.evidence_geometry) if o.evidence_geometry else None
        ),
    }


def _comparison_type_for(o: DimensionObservation) -> str:
    return (
        COMPARISON_TYPE_ELEVATION
        if o.family == "level"
        else COMPARISON_TYPE_NUMERIC
    )


def _comparison_record(
    *,
    run_id: str,
    skill_version: str,
    outcome: str,
    comparison_state: str,
    reason: str,
    source: DimensionObservation | None,
    target: DimensionObservation | None,
    delta: float | None = None,
    source_page_uid: str | None = None,
    target_page_uid: str | None = None,
) -> Mapping[str, Any]:
    """A deterministic, source-grounded comparison record (persistable as-is).

    The record is a *performed comparison*, not a finding. Equality is preserved
    as a completed comparison; only a genuine supported difference becomes an
    advisory candidate through the existing conflict path.
    """
    src = _comparison_anchor(source) if source is not None else None
    tgt = _comparison_anchor(target) if target is not None else None
    src_page = source.page_uid if source else (source_page_uid or "")
    tgt_page = target.page_uid if target else (target_page_uid or "")
    element_identifier = (
        (source.element_identifier if source else None)
        or (target.element_identifier if target else None)
    )
    # The general printed-mark annotation subject is explicitly type-level, like
    # the existing ``COLUMN TYPE …`` chain. Recording the scope keeps a persisted
    # V2 comparison honest when the reviewer (or the review contract) compares it
    # with the V1 record for the same value-specific claim.
    comparison_scope = (
        "type_level"
        if str(element_identifier or "").upper().startswith(
            ("TYPELEVEL:", "COLUMN TYPE ")
        )
        else None
    )
    key = stable_hash(
        "v2-comparison",
        skill_version,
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
    record = {
        "kind": "pair_comparison",
        "comparison_family": "dimension_consistency",
        "comparison_key": key,
        "run_id": run_id,
        "source_page_uid": src_page or None,
        "target_page_uid": tgt_page or None,
        "skill_id": SKILL_DIMENSION_CONSISTENCY,
        "skill_version": skill_version,
        "comparison_type": (
            _comparison_type_for(source or target)
            if (source or target)
            else None
        ),
        "outcome": outcome,
        "comparison_state": comparison_state,
        # Grouping identity for reporting: repeated instances of the same marked
        # element/property are one engineering subject, not independent checks.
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
        # Type-level scope is part of the persisted evidence truth, not a UI
        # inference. The key is omitted when the subject is not type-level so an
        # existing consumer's default is never silently changed.
        **({"scope": comparison_scope} if comparison_scope else {}),
        "reason": reason,
        "element_identifier": element_identifier,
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
    }
    return record


def _execute_dimension_consistency(ctx: _ExecContext) -> _ExecOutcome:
    req = ctx.requirement
    default_unit = ctx.default_unit
    if req.scope == ROUTE_SCOPE_RELATIONSHIP:
        pair = {req.page_uid, req.target_page_uid}
        allowed_subjects = frozenset(
            getattr(req, "subject_element_identifiers", ()) or ()
        )

        def subject_allowed(observation: Any) -> bool:
            return not allowed_subjects or norm_identifier(
                observation.element_identifier or ""
            ) in allowed_subjects

        observations = tuple(
            o
            for p in (req.page_uid, req.target_page_uid)
            if p
            for o in _observations_for_page(ctx.collection, p, default_unit=default_unit)
            if subject_allowed(o)
        )
        conflicts = [
            c
            for c in ctx.analysis.conflicts
            if {c.source.page_uid, c.target.page_uid} == pair
            and subject_allowed(c.source)
            and subject_allowed(c.target)
        ]
        equal_pairs = [
            (a, b)
            for (a, b) in ctx.analysis.equal_pairs
            if {a.page_uid, b.page_uid} == pair
            and subject_allowed(a)
            and subject_allowed(b)
        ]
        contradictions = tuple(
            {**c.to_dict(), "kind": "conflicting_dimension"} for c in conflicts
        )
        candidates = tuple(
            _candidate_to_dict(c, ctx) for c in conflicts
        )
        refused = [
            (a, b)
            for (a, b) in ctx.analysis.refused_unrelated
            if {a.page_uid, b.page_uid} == pair
            and subject_allowed(a)
            and subject_allowed(b)
        ]
        incompatible = [
            (a, b)
            for (a, b) in ctx.analysis.incompatible_pairs
            if {a.page_uid, b.page_uid} == pair
            and subject_allowed(a)
            and subject_allowed(b)
        ]
        comparable_by_page: dict[str, int] = {}
        for o in observations:
            if o.comparable():
                comparable_by_page[o.page_uid] = comparable_by_page.get(o.page_uid, 0) + 1
        # Explicit pair-level comparison records. This is the durable evidence that
        # a pair was *attempted*, whether it agreed, conflicted, or was refused as
        # incomparable. Equality is persisted as a completed comparison (never as
        # an invented finding).
        records: list[Mapping[str, Any]] = []
        for a, b in equal_pairs:
            records.append(
                _comparison_record(
                    run_id=ctx.run_id,
                    skill_version=req.skill_version or "",
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic comparison: the same element/property/"
                        "direction resolves to equal values under a compatible "
                        "unit basis (and datum basis where applicable)"
                    ),
                    source=a,
                    target=b,
                )
            )
        for conflict in conflicts:
            records.append(
                _comparison_record(
                    run_id=ctx.run_id,
                    skill_version=req.skill_version or "",
                    outcome=DCMP_DIFFERENT,
                    comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                    reason=(
                        conflict.comparison.reason
                        or "deterministic comparison found a supported value difference"
                    ),
                    source=conflict.source,
                    target=conflict.target,
                    delta=conflict.delta,
                )
            )
        for a, b in incompatible:
            records.append(
                _comparison_record(
                    run_id=ctx.run_id,
                    skill_version=req.skill_version or "",
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "the readings share an element/property slot but the "
                        "deterministic rule refused them (incompatible datum, unit "
                        "or comparison semantics)"
                    ),
                    source=a,
                    target=b,
                )
            )
        for a, b in refused:
            records.append(
                _comparison_record(
                    run_id=ctx.run_id,
                    skill_version=req.skill_version or "",
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "no resolved relationship edge permits this comparison; the "
                        "pair is refused rather than treated as unrelated values"
                    ),
                    source=a,
                    target=b,
                )
            )
        if not records:
            if len({o.page_uid for o in observations if o.comparable()}) >= 2:
                reason = (
                    "no shared element/property/direction slot among the comparable "
                    "readings on both endpoints"
                )
                attempted = True
            else:
                reason = (
                    "no comparable reading on one or both endpoints; the pair was "
                    "not examined"
                )
                attempted = False
            records.append(
                _comparison_record(
                    run_id=ctx.run_id,
                    skill_version=req.skill_version or "",
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=reason,
                    source=None,
                    target=None,
                    source_page_uid=req.page_uid,
                    target_page_uid=req.target_page_uid,
                )
            )
            records[-1] = {
                **records[-1],
                "attempted": attempted,
                # The fallback has no anchors, so the primary key cannot
                # distinguish "not examined" from "refused with no shared
                # subject". Include the discriminator in the durable identity.
                "comparison_key": stable_hash(
                    "v2-comparison-pair",
                    records[-1]["comparison_key"],
                    bool(attempted),
                ),
            }
        return _ExecOutcome(
            candidates=candidates,
            contradictions=contradictions,
            observations=tuple(records),
            detail={
                "conflicts": len(conflicts),
                "equal_pairs": len(equal_pairs),
                "observations_compared": len(observations),
                # Honest coverage: same-subject readings were found, but the
                # relationship gate refused them; and comparable readings with no
                # counterpart on the other endpoint.
                "refused_unrelated_pairs": len(refused),
                "incompatible_pairs": len(incompatible),
                "unpaired": len(
                    [
                        o
                        for o in ctx.analysis.unpaired
                        if o.page_uid in pair and subject_allowed(o)
                    ]
                ),
                "comparable_source": comparable_by_page.get(req.page_uid or "", 0),
                "comparable_target": comparable_by_page.get(
                    req.target_page_uid or "", 0
                ),
                "comparison_records": len(records),
                "pair_outcome": (
                    "compared_equal"
                    if equal_pairs
                    else "compared_conflicting"
                    if conflicts
                    else "not_comparable"
                ),
            },
        )
    # Page scope: read the individual native/localized dimensions from the
    # canonical model.
    observations = _observations_for_page(
        ctx.collection, req.page_uid, default_unit=default_unit
    )
    readings = tuple(
        {
            "kind": "dimension_reading",
            "page_uid": o.page_uid,
            "raw_value": o.raw_value,
            "value": o.value,
            "unit": o.unit,
            "family": o.family,
            "direction": o.direction,
            "element_identifier": o.element_identifier,
            "property_name": o.property_name,
            "basis": o.basis,
            "unit_basis": o.unit_basis,
            "datum": o.datum,
            "validation_status": o.validation_status,
            "validation_note": o.validation_note,
            "evidence_text": o.evidence_text,
            "source_identifier": o.source_identifier,
            "pdf_x": o.pdf_x,
            "pdf_y": o.pdf_y,
            "comparable": o.comparable(),
        }
        for o in observations
    )
    return _ExecOutcome(
        observations=readings,
        detail={
            "readings": len(readings),
            "comparable": sum(1 for o in observations if o.comparable()),
            "incomparable": sum(1 for o in observations if not o.comparable()),
            "unpaired": len(
                [o for o in ctx.analysis.unpaired if o.page_uid == req.page_uid]
            ),
            "incompatible_pairs": len(
                [
                    (a, b)
                    for (a, b) in ctx.analysis.incompatible_pairs
                    if req.page_uid in (a.page_uid, b.page_uid)
                ]
            ),
        },
    )


def _candidate_to_dict(conflict: Any, ctx: _ExecContext) -> Mapping[str, Any]:
    s, t = conflict.source, conflict.target
    candidate = build_dimension_candidate(
        conflict,
        run_id=ctx.run_id,
        source_identifier=s.source_identifier,
        rel_path=None,
        page_index=None,
        # ``build_dimension_candidate`` already includes the target's own
        # identifier; passing it again would duplicate it.
        target_identifier=None,
        dedupe_index=None,
    )
    comparison = dict(candidate.comparison)
    # The V2 skill object carries its own behavioural version while the V1
    # constant is versioned separately. The persisted finding must use the
    # requirement's exact identity and never mix the two.
    comparison["skill_id"] = ctx.requirement.skill_id
    comparison["skill_version"] = ctx.requirement.skill_version
    # Producer provenance: the deterministic V2 dimension skill is not a provider
    # call merely because it passed through the V2 pipeline.
    comparison["pipeline"] = "v2_deterministic"
    element_identifier = str(comparison.get("element_identifier") or "")
    if element_identifier.upper().startswith(("COLUMN TYPE ", "TYPELEVEL:")):
        comparison["scope"] = "type_level"
    else:
        comparison.setdefault("scope", "cross_drawing")
    data = {
        "kind": "candidate",
        "category": candidate.category,
        "canonical_category": candidate.canonical_category,
        "severity": candidate.severity,
        "confidence": candidate.confidence,
        "title_is": candidate.title_is,
        "summary_is": candidate.summary_is,
        "detail_is": candidate.detail_is,
        "reviewer_action_is": candidate.reviewer_action_is,
        "uncertainty_is": candidate.uncertainty_is,
        "source_identifier": candidate.source_identifier,
        "source_page_uid": candidate.source_page_uid,
        "target_identifiers": list(candidate.target_identifiers),
        "target_page_uids": list(candidate.target_page_uids),
        "comparison": comparison,
        "fingerprint": candidate.fingerprint,
        "skill_id": ctx.requirement.skill_id,
        "skill_version": ctx.requirement.skill_version,
    }
    return data


def _execute_evidence_validation(ctx: _ExecContext) -> _ExecOutcome:
    """Validate the evidentiary support of this page's candidate output (read-only).

    Scoped to the requirement's own page so a cross-drawing conflict is assessed
    exactly once (by the page that owns the candidate), never double-counted by
    both endpoints.
    """
    assessments: list[Mapping[str, Any]] = []
    admitted = 0
    for contradiction in ctx.prior_contradictions:
        source = contradiction.get("source") or {}
        target = contradiction.get("target") or {}
        if ctx.requirement.page_uid and source.get("page_uid") != ctx.requirement.page_uid:
            continue
        assessment = assess_evidence(
            source_page_uid=source.get("page_uid"),
            source_identifier=source.get("source_identifier"),
            pdf_x=source.get("pdf_x"),
            pdf_y=source.get("pdf_y"),
            observed_value=source.get("raw_value"),
            evidence_text=(
                f"{source.get('raw_value')} vs {target.get('raw_value')}"
            ),
            explanation_is=(
                f"{contradiction.get('element_identifier') or contradiction.get('property_name')} "
                f"er {source.get('raw_value')} hér en {target.get('raw_value')} á móti."
            ),
            related_drawings=[target.get("source_identifier")] if target.get("source_identifier") else [],
            # Native corroboration is a property of the reading's basis, not an
            # assumption: a model-localised reading is never native-corroborated
            # (otherwise it would be promoted to a *verified fact*). See
            # ``v2_engineering_policy.native_corroboration_for_basis``. The whole
            # *conflict* is native-corroborated only when BOTH sides are: a conflict
            # with any model-localized side is at most an AI-supported candidate,
            # never silently upgraded because the other side happens to be native.
            native_text_corroborated=(
                native_corroboration_for_basis(source.get("basis"))
                and native_corroboration_for_basis(target.get("basis"))
            ),
            validation_status=VALID_OK,
        )
        if assessment.materialize:
            admitted += 1
        assessments.append(
            {
                "kind": "evidence_assessment",
                "candidate_element": contradiction.get("element_identifier"),
                "candidate_page_uid": source.get("page_uid"),
                "candidate_property_name": contradiction.get("property_name"),
                "candidate_direction": contradiction.get("direction"),
                "candidate_target_page_uid": target.get("page_uid"),
                "classification": assessment.classification,
                "materialize": assessment.materialize,
                "reasons": list(assessment.reasons),
                "requirements": dict(assessment.requirements),
                "validation": assessment.to_dict(),
            }
        )
    return _ExecOutcome(
        observations=tuple(assessments),
        detail={"assessed": len(assessments), "admitted": admitted},
    )


_DETERMINISTIC_EXECUTORS: Mapping[str, Any] = {
    SKILL_DIMENSION_CONSISTENCY: _execute_dimension_consistency,
    SKILL_EVIDENCE_VALIDATION: _execute_evidence_validation,
}


def _evidence_refs(availability: EvidenceAvailability) -> tuple[str, ...]:
    return tuple(sorted({m.identity_key for m in availability.matched}))


def _all_observations(
    collection: CollectionModel, *, default_unit: str | None = None
) -> tuple[DimensionObservation, ...]:
    out: list[DimensionObservation] = []
    for d in collection.drawings:
        source_identifier = d.identity.full_identifier if d.identity else None
        out.extend(
            _to_dimension_observation(d.page_uid, source_identifier, dim)
            for dim in d.dimensions
        )
        out.extend(
            localized_dimension_observations(
                d.observations,
                page_uid=d.page_uid,
                source_identifier=source_identifier,
                page_source_sha256=d.source_file_sha256,
                default_unit=default_unit,
            )
        )
    return tuple(out)


@dataclass(frozen=True)
class RequirementOutcome:
    """The result of executing exactly one requirement, with its contradictions.

    Phase 4 additive: this is the single-requirement unit the (bounded, possibly
    concurrent) orchestrator executes. It carries the structured
    :class:`SpecialistResult` plus the contradictions that requirement produced,
    so the orchestrator can aggregate deterministically without re-deriving it.
    """

    result: SpecialistResult
    contradictions: tuple[Mapping[str, Any], ...] = ()


def build_shared_analysis(
    collection: CollectionModel, *, connected_pairs: Any, default_unit: str | None = None
) -> Any:
    """The one shared deterministic dimension analysis for a whole collection.

    Computed once and shared read-only by every specialist that needs it (the
    dimension comparison is a pure function of the canonical evidence), so
    independent specialists never repeat the same derivation. The comparison rule
    itself is :func:`~bim_engine.skill_dimension.compare_dimension_pairs`, reused
    unchanged, over native *and* correctly admitted localized model dimensions.
    """
    return compare_dimension_pairs(
        _all_observations(collection, default_unit=default_unit),
        connected_pairs=connected_pairs,
    )


def execute_single_requirement(
    db: Database,
    *,
    run_id: str,
    collection: CollectionModel,
    graph: Any,
    requirement: AnalysisRequirement,
    availability: EvidenceAvailability,
    analysis: Any,
    prior_contradictions: Sequence[Mapping[str, Any]] = (),
    default_unit: str | None = None,
) -> RequirementOutcome:
    """Execute exactly one *already-resolved* requirement (pure, read-only).

    The caller (the Phase 4 orchestrator) has already established that the
    requirement's evidence prerequisites are satisfied and that its execution
    dependencies are terminal; this function therefore only dispatches to the
    deterministic executor for the requirement's skill. A skill with no
    registered deterministic executor is ``skipped`` (fail closed) rather than
    silently treated as done. It never re-extracts a page and never calls a model.

    ``default_unit`` (the drawing set's declared default unit) is resolved by the
    caller on the main thread: this function may run on a worker thread, and the
    SQLite connection must never be used from another thread.
    """
    refs = _evidence_refs(availability)
    executor = _DETERMINISTIC_EXECUTORS.get(requirement.skill_id or "")
    if executor is None:
        return RequirementOutcome(
            result=SpecialistResult(
                skill_id=requirement.skill_id or "",
                skill_version=requirement.skill_version or "",
                status=STATUS_SKIPPED,
                evidence_refs=refs,
                error="no deterministic executor is registered for this skill",
            )
        )
    outcome = executor(
        _ExecContext(
            db=db,
            run_id=run_id,
            collection=collection,
            graph=graph,
            requirement=requirement,
            availability=availability,
            analysis=analysis,
            prior_contradictions=tuple(prior_contradictions),
            default_unit=default_unit,
        )
    )
    return RequirementOutcome(
        result=SpecialistResult(
            skill_id=requirement.skill_id or "",
            skill_version=requirement.skill_version or "",
            status=STATUS_COMPLETED,
            candidates=tuple(outcome.candidates),
            observations=tuple(outcome.observations),
            questions=tuple(outcome.questions),
            evidence_refs=refs,
            detail=dict(outcome.detail),
        ),
        contradictions=tuple(outcome.contradictions),
    )


def coverage_report(
    collection: CollectionModel,
    requirements: Sequence[AnalysisRequirement],
    availability: Sequence[EvidenceAvailability],
    questions: Sequence[Mapping[str, Any]],
) -> tuple[CoverageStatus, ...]:
    """Public wrapper over the coverage assembly (used by the Phase 4 orchestrator).

    Exposes the *same* deterministic coverage computation the Phase 3 planner
    uses, so the orchestrator can recompute coverage across its boundary without
    duplicating (and risking divergence from) the contract in
    :func:`~bim_engine.orchestration.build_coverage`.
    """
    return _coverage(collection, requirements, availability, questions)


def run_deterministic_specialists(
    db: Database,
    plan: SpecialistPlan,
    *,
    collection: CollectionModel | None = None,
    graph: Any = None,
    connected_pairs: frozenset[frozenset[str]] | None = None,
) -> SpecialistExecution:
    """Execute the plan's deterministic specialists where the evidence suffices.

    Reuses the production engineering rules over the canonical evidence; it never
    re-extracts a page and never calls a model. A requirement whose prerequisites
    are unmet is ``insufficient``; one whose execution dependency did not complete
    is ``blocked`` (fail closed); a skill with no deterministic executor is
    ``skipped``.
    """
    from .cross_drawing import build_cross_drawing_graph

    collection = collection or build_collection_model(db, plan.run_id)
    graph = graph or build_cross_drawing_graph(db, plan.run_id)
    by_key = {r.dedupe_key(): r for r in plan.requirements}
    avail_by_req = {a.requirement_id: a for a in plan.availability}
    deps_by_key = {d.task_dedupe_key: d for d in plan.dependencies}
    default_unit = detect_default_unit(db, plan.run_id)

    # The dimension comparison is computed once over the whole collection's
    # canonical evidence and then filtered per relationship requirement, so
    # independent specialists share one derivation (no duplicate work).
    analysis = compare_dimension_pairs(
        _all_observations(collection, default_unit=default_unit),
        connected_pairs=(
            connected_pairs
            if connected_pairs is not None
            else comparison_connected_pairs(
                db, plan.run_id, collection, graph=graph
            )
        ),
    )

    results: list[SpecialistResult] = []
    candidates_all: list[Mapping[str, Any]] = []
    contradictions_all: list[Mapping[str, Any]] = []
    status_by_key: dict[str, str] = {}

    for key in _plan_order(plan.requirements, plan.dependencies):
        req = by_key[key]
        availability = avail_by_req[req.requirement_id]
        refs = _evidence_refs(availability)
        dependency = deps_by_key.get(key)
        unmet = [
            dep
            for dep in (dependency.depends_on if dependency else ())
            if status_by_key.get(dep) != STATUS_COMPLETED
        ]
        if unmet:
            status_by_key[key] = STATUS_BLOCKED
            results.append(
                SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_BLOCKED,
                    evidence_refs=refs,
                    error=(
                        "an execution dependency did not complete; released fail-closed: "
                        + ", ".join(sorted(unmet))
                    ),
                    detail={"unmet_dependencies": sorted(unmet)},
                )
            )
            continue
        if not availability.satisfied:
            status_by_key[key] = STATUS_INSUFFICIENT
            results.append(
                SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_INSUFFICIENT,
                    evidence_refs=refs,
                    error=availability.reason,
                    questions=(
                        {
                            "kind": "missing_evidence",
                            "requirement_id": req.requirement_id,
                            "missing_kinds": list(availability.missing_kinds),
                            "reason": availability.reason,
                        },
                    ),
                    detail={"missing_kinds": list(availability.missing_kinds)},
                )
            )
            continue
        executor = _DETERMINISTIC_EXECUTORS.get(req.skill_id or "")
        if executor is None:
            status_by_key[key] = STATUS_SKIPPED
            results.append(
                SpecialistResult(
                    skill_id=req.skill_id or "",
                    skill_version=req.skill_version or "",
                    status=STATUS_SKIPPED,
                    evidence_refs=refs,
                    error="no deterministic executor is registered for this skill",
                )
            )
            continue
        outcome = executor(
            _ExecContext(
                db=db,
                run_id=plan.run_id,
                collection=collection,
                graph=graph,
                requirement=req,
                availability=availability,
                analysis=analysis,
                prior_contradictions=tuple(contradictions_all),
                default_unit=default_unit,
            )
        )
        status_by_key[key] = STATUS_COMPLETED
        results.append(
            SpecialistResult(
                skill_id=req.skill_id or "",
                skill_version=req.skill_version or "",
                status=STATUS_COMPLETED,
                candidates=tuple(outcome.candidates),
                observations=tuple(outcome.observations),
                questions=tuple(outcome.questions),
                evidence_refs=refs,
                detail=dict(outcome.detail),
            )
        )
        candidates_all.extend(outcome.candidates)
        contradictions_all.extend(outcome.contradictions)

    unresolved = tuple(
        dict(q) for q in plan.questions if q.get("status") != "resolved"
    )
    overall = (
        STATUS_COMPLETED
        if all(r.status == STATUS_COMPLETED for r in results)
        else STATUS_INSUFFICIENT
    )
    return SpecialistExecution(
        run_id=plan.run_id,
        plan_digest=plan.fingerprint(),
        results=tuple(results),
        candidates=tuple(candidates_all),
        contradictions=tuple(contradictions_all),
        unresolved_questions=unresolved,
        status=overall,
    )


def assemble_decision_record(
    plan: SpecialistPlan, execution: SpecialistExecution
) -> dict:
    """The complete, reproducible coverage and decision record for a run."""
    return {
        "planner_version": plan.planner_version,
        "run_id": plan.run_id,
        "input_digest": plan.input_digest,
        "plan_fingerprint": plan.fingerprint(),
        "execution_fingerprint": execution.fingerprint(),
        "status": execution.status,
        "routing": plan.routing.summary(),
        "requirements": [r.to_dict() for r in plan.requirements],
        "availability": [a.to_dict() for a in plan.availability],
        "dependencies": [d.to_dict() for d in plan.dependencies],
        "independent_requirement_ids": list(plan.independent_requirement_ids),
        "shared_evidence": [s.to_dict() for s in plan.shared_evidence],
        "coverage": [c.to_dict() for c in plan.coverage],
        "specialist_results": [r.to_dict() for r in execution.results],
        "candidates": [dict(c) for c in execution.candidates],
        "contradictions": [dict(c) for c in execution.contradictions],
        "follow_up": [f.to_dict() for f in plan.follow_up],
        "unresolved_questions": [dict(q) for q in execution.unresolved_questions],
    }
