"""Phase 9C — deterministic-first Engineering Skill Router.

The Phase 8 registry answers a single question per drawing ("is this skill
applicable here?"). Phase 9 needs a router that explains and audits a *plan*:
which skill runs on which drawing or relationship, **why**, what its
prerequisites are, and which skills were deliberately skipped and why.

The router is:

* **deterministic** — the same stored evidence always yields the same decisions
  in the same order, so a plan can be diffed and reproduced;
* **evidence-first** — routing reasons are derived from persisted identity,
  extracted content, relationship-graph participation, existing observations and
  findings, never from a model;
* **honest** — a skill with insufficient context is recorded as skipped with the
  missing context named, not silently executed;
* **bounded** — it selects existing task kinds only; it never invents an
  execution mechanism, an external agent or a new pipeline;
* **stable** — every decision carries a stable dedupe identity so a re-plan is
  idempotent and duplicate work is never dispatched.

It reads no database and calls no model: the caller builds
:class:`~bim_engine.skills.SkillContext` objects plus an optional
:class:`~bim_engine.cross_drawing.CrossDrawingGraph`, and the router is pure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .constants import (
    EDGE_SHARED_ELEMENT_MARK,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from .index_store import stable_hash
from .profiles import norm_identifier
from .skills import SkillContext, SkillRegistry, default_registry

__all__ = [
    "ROUTE_SCOPE_PAGE",
    "ROUTE_SCOPE_RELATIONSHIP",
    "SKIP_NOT_APPLICABLE",
    "SKIP_PREREQUISITE_UNMET",
    "SKIP_INSUFFICIENT_CONTEXT",
    "DEFAULT_PREREQUISITES",
    "SkillDecision",
    "RoutingPlan",
    "SkillRouter",
]

ROUTE_SCOPE_PAGE = "page"
ROUTE_SCOPE_RELATIONSHIP = "relationship"

SKIP_NOT_APPLICABLE = "not_applicable"
SKIP_PREREQUISITE_UNMET = "prerequisite_unmet"
SKIP_INSUFFICIENT_CONTEXT = "insufficient_context"

# A skill's prerequisites must be *selected* for the same scope before the skill
# itself can be scheduled. The evidence-validation skill gates the
# dimension-consistency skill: a numeric conflict is only materialised after its
# evidentiary support has been classified (Phase 8 behaviour, made explicit and
# auditable here).
DEFAULT_PREREQUISITES: Mapping[str, tuple[str, ...]] = {
    SKILL_DIMENSION_CONSISTENCY: (SKILL_EVIDENCE_VALIDATION,),
    SKILL_EVIDENCE_VALIDATION: (),
}


@dataclass(frozen=True)
class SkillDecision:
    """One auditable routing decision for one skill against one scope."""

    skill_id: str
    skill_version: str
    selected: bool
    scope: str
    reason: str
    skipped_reason: str | None = None
    page_uid: str | None = None
    target_page_uid: str | None = None
    prerequisites: tuple[str, ...] = ()
    missing_context: tuple[str, ...] = ()
    context_digest: str = ""
    dedupe_key: str = ""
    # Optional subject allow-list (normalised element identifiers). A relationship
    # that exists only because two drawings share an explicit element mark
    # authorises a comparison of that marked element, not every unrelated note
    # the two drawings happen to share.
    subject_filter: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "selected": self.selected,
            "scope": self.scope,
            "reason": self.reason,
            "skipped_reason": self.skipped_reason,
            "page_uid": self.page_uid,
            "target_page_uid": self.target_page_uid,
            "prerequisites": list(self.prerequisites),
            "missing_context": list(self.missing_context),
            "context_digest": self.context_digest,
            "dedupe_key": self.dedupe_key,
            "subject_filter": list(self.subject_filter),
        }


@dataclass
class RoutingPlan:
    """The complete, ordered routing plan for one analysis run."""

    run_id: str
    decisions: list[SkillDecision] = field(default_factory=list)

    @property
    def selected(self) -> tuple[SkillDecision, ...]:
        return tuple(d for d in self.decisions if d.selected)

    @property
    def skipped(self) -> tuple[SkillDecision, ...]:
        return tuple(d for d in self.decisions if not d.selected)

    def selected_pages(self, skill_id: str) -> set[str]:
        return {
            d.page_uid
            for d in self.decisions
            if d.selected and d.skill_id == skill_id and d.scope == ROUTE_SCOPE_PAGE
            and d.page_uid
        }

    def selected_relationships(self, skill_id: str) -> tuple[SkillDecision, ...]:
        return tuple(
            d for d in self.decisions
            if d.selected and d.skill_id == skill_id and d.scope == ROUTE_SCOPE_RELATIONSHIP
        )

    def summary(self) -> dict:
        """A compact, bounded audit projection of the plan (safe to persist)."""
        counts: dict[str, dict[str, int]] = {}
        skip_reasons: dict[str, int] = {}
        for d in self.decisions:
            bucket = counts.setdefault(d.skill_id, {"selected": 0, "skipped": 0})
            if d.selected:
                bucket["selected"] += 1
            else:
                bucket["skipped"] += 1
                if d.skipped_reason:
                    key = f"{d.skipped_reason}"
                    skip_reasons[key] = skip_reasons.get(key, 0) + 1
        return {
            "run_id": self.run_id,
            "decisions": len(self.decisions),
            "by_skill": counts,
            "skipped_reasons": skip_reasons,
            "selected_pages": {
                skill_id: sorted(self.selected_pages(skill_id))
                for skill_id in sorted({d.skill_id for d in self.decisions})
            },
        }

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "decisions": [d.to_dict() for d in self.decisions],
            "summary": self.summary(),
        }


def _context_digest(ctx: SkillContext) -> str:
    """A stable digest of the routing-relevant context (never raw drawing text)."""
    return stable_hash(
        "skillctx",
        ctx.page_uid,
        ctx.drawing_identifier or "",
        ctx.drawing_category or "",
        ctx.drawing_type or "",
        ctx.discipline or "",
        ctx.scale or "",
        int(ctx.has_native_text),
        ctx.dimension_token_count,
        ctx.comparable_dimension_count,
        int(ctx.has_axis_grid),
        ctx.relationship_edge_count,
        "|".join(sorted(ctx.observation_types)),
    )


class SkillRouter:
    """Deterministic router over a versioned :class:`SkillRegistry`."""

    def __init__(
        self,
        registry: SkillRegistry | None = None,
        *,
        prerequisites: Mapping[str, tuple[str, ...]] | None = None,
    ) -> None:
        self.registry = registry or default_registry()
        self.prerequisites = dict(prerequisites or DEFAULT_PREREQUISITES)

    def _selected_ids(self, ctx: SkillContext) -> set[str]:
        """Skill ids that are both applicable *and* prerequisite-satisfied.

        This is the single source of truth for "would this skill be selected on
        this context?", so page-scope and relationship-scope decisions cannot
        diverge: a skill whose prerequisite is unmet is never scheduled on
        either scope.
        """
        applicable_ids = {s.skill_id for s in self.registry.applicable(ctx)}
        selected: set[str] = set()
        for skill in self.registry.skills():
            prereqs = self.prerequisites.get(skill.skill_id, ())
            if skill.skill_id in applicable_ids and all(p in applicable_ids for p in prereqs):
                selected.add(skill.skill_id)
        return selected

    def _page_decisions(self, run_id: str, ctx: SkillContext) -> list[SkillDecision]:
        out: list[SkillDecision] = []
        applicable_ids = {s.skill_id for s in self.registry.applicable(ctx)}
        selected_ids = self._selected_ids(ctx)
        digest = _context_digest(ctx)
        for skill in self.registry.skills():
            prereqs = tuple(self.prerequisites.get(skill.skill_id, ()))
            missing: list[str] = []
            reason = ""
            skipped: str | None = None
            selected = False
            if not ctx.page_uid:
                selected = False
                skipped = SKIP_INSUFFICIENT_CONTEXT
                missing.append("page_uid")
                reason = f"{skill.skill_id} has no page identity to route against"
            elif skill.skill_id not in applicable_ids:
                selected = False
                skipped = SKIP_NOT_APPLICABLE
                reason = f"{skill.skill_id} applicability criteria not met for this drawing"
            else:
                reason = getattr(
                    skill, "applicability_reason", lambda c: "applicable"
                )(ctx)
                if skill.skill_id not in selected_ids:
                    unmet = [p for p in prereqs if p not in applicable_ids]
                    selected = False
                    skipped = SKIP_PREREQUISITE_UNMET
                    missing.extend(unmet)
                    reason = (
                        f"{skill.skill_id} applicable but prerequisite "
                        f"{', '.join(unmet)} is not applicable here"
                    )
                else:
                    selected = True
            out.append(
                SkillDecision(
                    skill_id=skill.skill_id,
                    skill_version=skill.skill_version,
                    selected=selected,
                    scope=ROUTE_SCOPE_PAGE,
                    reason=reason,
                    skipped_reason=skipped,
                    page_uid=ctx.page_uid or None,
                    prerequisites=prereqs,
                    missing_context=tuple(missing),
                    context_digest=digest,
                    dedupe_key=stable_hash(
                        "skillroute", run_id, skill.skill_id, skill.skill_version,
                        ROUTE_SCOPE_PAGE, ctx.page_uid, digest,
                    ),
                )
            )
        return out

    def _relationship_decisions(
        self,
        run_id: str,
        contexts_by_page: dict[str, SkillContext],
        graph: Any,
        *,
        max_pairs: int | None = None,
        require_subject_gate: bool = False,
        additional_pair_subjects: (
            Mapping[frozenset[str], frozenset[tuple[str, str, str]]] | None
        ) = None,
    ) -> list[SkillDecision]:
        """Targeted cross-drawing decisions for each candidate page pair.

        A relationship decision is only produced for a pair that the graph
        established from stored evidence, and only when both endpoints' page
        decisions already selected the skill. No pair is added speculatively.

        ``additional_pair_subjects`` admits an independently derived, bounded
        pair set (currently the shared section/detail sibling relation) **together
        with the exact value-independent subject slots that pair may compare**.
        The subject filter is mandatory: the pair relation alone never widens a
        comparison to every note the two pages happen to share.

        No valid pair is dropped by an arbitrary cap: by default the full
        evidence-bounded candidate set is scheduled. ``max_pairs`` exists only so
        a caller can deliberately bound a pathological graph, and it is never
        applied implicitly (the candidate set is already bounded by the stored
        relationship edges, so iterating it costs no extra memory).
        """
        if graph is None and not additional_pair_subjects:
            return []
        extra_pair_subjects = {
            frozenset(pair): frozenset(subjects)
            for pair, subjects in (additional_pair_subjects or {}).items()
            if len(pair) == 2 and subjects
        }
        page_selected: dict[str, set[str]] = {}
        subjects_by_page: dict[str, frozenset[tuple[str, str, str]]] = {}
        for ctx in contexts_by_page.values():
            page_selected[ctx.page_uid] = self._selected_ids(ctx)
            raw = (ctx.extra or {}).get("comparison_subjects")
            if raw is not None:
                subjects_by_page[ctx.page_uid] = frozenset(
                    tuple(str(x) for x in subject) for subject in raw
                )
        out: list[SkillDecision] = []
        pair_relationships: dict[frozenset[str], list[Any]] = {}
        for rel in (getattr(graph, "relationships", ()) if graph is not None else ()):
            if not getattr(rel, "is_resolved", False):
                continue
            src = getattr(rel, "source_page_uid", None)
            dst = getattr(rel, "target_page_uid", None)
            if src and dst:
                pair_relationships.setdefault(frozenset((src, dst)), []).append(rel)
        candidates: set[tuple[str, str]] = set()
        if graph is not None:
            candidates.update(tuple(pair) for pair in graph.candidate_pairs())
        candidates.update(
            tuple(sorted(pair)) for pair in extra_pair_subjects
        )
        pairs = tuple(sorted(candidates))
        for a, b in (pairs if max_pairs is None else pairs[:max_pairs]):
            if not a or not b:
                continue
            pair_key = frozenset((a, b))
            admitted_subjects = extra_pair_subjects.get(pair_key)
            pair_rels = pair_relationships.get(pair_key, [])
            shared_marks = {
                str((rel.evidence or {}).get("element_mark"))
                for rel in pair_rels
                if getattr(rel, "edge_type", None) == EDGE_SHARED_ELEMENT_MARK
                and (rel.evidence or {}).get("element_mark")
            }
            # A pair that is related *only* by an explicit element mark must not
            # inherit an unrelated note comparison (for example the same general
            # concrete-cover note on both sheets). The mark's own element is the
            # authorised subject. A genuine drawing-reference edge, when present,
            # keeps its existing broader authority.
            only_mark_relationship = bool(shared_marks) and not any(
                getattr(rel, "edge_type", None) != EDGE_SHARED_ELEMENT_MARK
                for rel in pair_rels
            )
            allowed_subject_ids = {
                norm_identifier(
                    str(
                        (rel.evidence or {}).get("subject_identifier")
                        or f"COLUMN TYPE {(rel.evidence or {}).get('element_mark')}"
                    )
                )
                for rel in pair_rels
                if getattr(rel, "edge_type", None) == EDGE_SHARED_ELEMENT_MARK
                and (rel.evidence or {}).get("element_mark")
            } if only_mark_relationship else set()
            if admitted_subjects:
                # Exact, value-independent subject slots the independently derived
                # pair is allowed to compare.
                allowed_subject_ids |= {subject[0] for subject in admitted_subjects}
            for skill in self.registry.skills():
                if not getattr(skill, "relationship_scope", False):
                    # Only skills that declare relationship-scope applicability
                    # are scheduled across a pair; others stay page-scoped.
                    continue
                if skill.skill_id not in page_selected.get(a, set()):
                    continue
                if skill.skill_id not in page_selected.get(b, set()):
                    continue
                shared_subjects: frozenset[tuple[str, str, str]] = frozenset()
                if require_subject_gate and getattr(
                    skill, "requires_shared_subject", False
                ):
                    # A relationship edge only makes the pair *eligible for
                    # investigation*. The subject projection is required: if either
                    # endpoint did not supply it, fail closed rather than silently
                    # scheduling the old vacuous pair set.
                    if a not in subjects_by_page or b not in subjects_by_page:
                        continue
                    shared_subjects = subjects_by_page[a] & subjects_by_page[b]
                    if admitted_subjects is not None:
                        # Only the exact admitted shared-section subject slots.
                        shared_subjects = shared_subjects & admitted_subjects
                    if allowed_subject_ids:
                        shared_subjects = frozenset(
                            s for s in shared_subjects
                            if s[0] in allowed_subject_ids
                        )
                    if not shared_subjects:
                        continue
                digest = stable_hash(
                    "skillpairctx", a, b,
                    _context_digest(contexts_by_page[a]),
                    _context_digest(contexts_by_page[b]),
                )
                reason = (
                    "both drawings are related by a stored relationship and carry "
                    "comparable evidence; schedule a targeted cross-drawing comparison"
                )
                if admitted_subjects:
                    reason = (
                        "both drawings are sibling parts of one plan that call out "
                        "the same section/detail sheet and carry the same admitted "
                        "printed-mark subject; schedule a targeted type-level "
                        "comparison"
                    )
                if shared_subjects:
                    reason += (
                        f" of {len(shared_subjects)} shared element/property slot(s)"
                    )
                out.append(
                    SkillDecision(
                        skill_id=skill.skill_id,
                        skill_version=skill.skill_version,
                        selected=True,
                        scope=ROUTE_SCOPE_RELATIONSHIP,
                        reason=reason,
                        page_uid=a,
                        target_page_uid=b,
                        prerequisites=tuple(self.prerequisites.get(skill.skill_id, ())),
                        context_digest=digest,
                        dedupe_key=stable_hash(
                            "skillroute", run_id, skill.skill_id, skill.skill_version,
                            ROUTE_SCOPE_RELATIONSHIP, a, b, digest,
                        ),
                        subject_filter=tuple(sorted(allowed_subject_ids)),
                    )
                )
        out.sort(key=lambda d: (d.page_uid or "", d.target_page_uid or "", d.skill_id))
        return out


    def route(
        self,
        run_id: str,
        contexts: Iterable[SkillContext],
        *,
        graph: Any = None,
        require_subject_gate: bool = False,
        additional_pair_subjects: (
            Mapping[frozenset[str], frozenset[tuple[str, str, str]]] | None
        ) = None,
    ) -> RoutingPlan:
        """Build the full routing plan for a run (pure, deterministic).

        Contexts are de-duplicated by ``page_uid`` (the same drawing cannot be
        routed twice) and ordered by ``(page_uid, context_digest)`` so the plan
        is independent of the caller's input order even when two contexts share
        a page. Identical decisions are collapsed by their stable ``dedupe_key``.
        """
        ordered = sorted(
            contexts, key=lambda c: (c.page_uid or "", _context_digest(c))
        )
        contexts_by_page: dict[str, SkillContext] = {}
        for c in ordered:
            if c.page_uid:
                contexts_by_page.setdefault(c.page_uid, c)
        decisions: list[SkillDecision] = []
        emitted_pages: set[str] = set()
        for ctx in ordered:
            if ctx.page_uid:
                if ctx.page_uid in emitted_pages:
                    continue
                emitted_pages.add(ctx.page_uid)
                ctx = contexts_by_page[ctx.page_uid]
            decisions.extend(self._page_decisions(run_id, ctx))
        decisions.extend(
            self._relationship_decisions(
                run_id, contexts_by_page, graph,
                require_subject_gate=require_subject_gate,
                additional_pair_subjects=additional_pair_subjects,
            )
        )
        decisions.sort(
            key=lambda d: (
                d.scope,
                d.page_uid or "",
                d.target_page_uid or "",
                d.skill_id,
                d.skill_version,
            )
        )
        unique: list[SkillDecision] = []
        seen_keys: set[str] = set()
        for d in decisions:
            if d.dedupe_key in seen_keys:
                continue
            seen_keys.add(d.dedupe_key)
            unique.append(d)
        return RoutingPlan(run_id=run_id, decisions=unique)
