"""Phase 8 reusable, versioned Engineering Skills architecture.

The visual analysis engine already knows how to plan, claim, execute and persist
bounded work units cheaply and durably. This module adds a thin *skill* layer on
top of that foundation rather than a second execution pipeline:

* a :class:`Skill` contract that declares, for one engineering-analysis
  capability, its identifier/version, applicability criteria, required context,
  model instruction/output contract, deterministic validation rules, evidence
  requirements, failure policy and qualification fixtures;
* a :class:`SkillRegistry` that owns the available skills and resolves which are
  applicable to a given :class:`SkillContext`;
* deterministic routing that selects only applicable skills (a skill is never
  executed blindly against every drawing).

Nothing here touches the database, the network or the model: routing is pure and
offline, so it can be unit-tested and reasoned about in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Protocol, runtime_checkable

from .constants import (
    SKILL_API_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)

__all__ = [
    "SKILL_API_VERSION",
    "SkillContext",
    "SkillRoute",
    "Skill",
    "SkillRegistry",
    "default_registry",
]


@dataclass(frozen=True)
class SkillContext:
    """The evidence a router may use to decide whether a skill applies.

    It is deliberately a small, serialisable projection of persisted state: the
    drawing's Phase-2 identity, whether it carries individually-resolvable native
    dimensions, and how it participates in the Phase-2 relationship graph. It
    never carries raw drawing text (that stays in the engine), so it is safe to
    log and cheap to build.
    """

    page_uid: str
    run_id: str = ""
    drawing_identifier: str | None = None
    drawing_category: str | None = None
    drawing_type: str | None = None
    discipline: str | None = None
    scale: str | None = None
    has_native_text: bool = False
    dimension_token_count: int = 0
    comparable_dimension_count: int = 0
    has_axis_grid: bool = False
    relationship_edge_count: int = 0
    observation_types: tuple[str, ...] = ()
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def has_dimension_evidence(self) -> bool:
        return self.dimension_token_count > 0

    @property
    def has_comparable_dimensions(self) -> bool:
        return self.comparable_dimension_count > 0


@dataclass(frozen=True)
class SkillRoute:
    """A decision to run one skill against one context, with its reason."""

    skill_id: str
    skill_version: str
    reason: str
    page_uid: str = ""
    params: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "reason": self.reason,
            "page_uid": self.page_uid,
            "params": dict(self.params),
        }


@runtime_checkable
class Skill(Protocol):
    """The versioned contract every engineering skill must satisfy."""

    skill_id: str
    skill_version: str
    title_is: str
    description: str
    # Task kinds this skill may schedule through the existing scheduler. The
    # skill never invents an execution mechanism; it selects existing kinds.
    task_kinds: tuple[str, ...]

    def applies_to(self, ctx: SkillContext) -> bool:
        ...

    def required_context(self, ctx: SkillContext) -> Mapping[str, Any]:
        ...


class SkillRegistry:
    """An ordered, id-keyed registry of versioned skills."""

    def __init__(self, skills: Iterable[Skill] = ()) -> None:
        self._skills: dict[str, Skill] = {}
        for skill in skills:
            self.register(skill)

    def register(self, skill: Skill) -> None:
        if not getattr(skill, "skill_id", None):
            raise ValueError("skill must declare a non-empty skill_id")
        if not getattr(skill, "skill_version", None):
            raise ValueError("skill must declare a non-empty skill_version")
        self._skills[skill.skill_id] = skill

    def get(self, skill_id: str) -> Skill | None:
        return self._skills.get(skill_id)

    def skills(self) -> tuple[Skill, ...]:
        return tuple(self._skills[k] for k in sorted(self._skills))

    def applicable(self, ctx: SkillContext) -> list[Skill]:
        """Every registered skill whose applicability criteria admit ``ctx``."""
        return [s for s in self.skills() if s.applies_to(ctx)]

    def route(self, ctx: SkillContext) -> list[SkillRoute]:
        """Applicability decisions for one context (deterministic order)."""
        out: list[SkillRoute] = []
        for skill in self.applicable(ctx):
            out.append(
                SkillRoute(
                    skill_id=skill.skill_id,
                    skill_version=skill.skill_version,
                    reason=getattr(skill, "applicability_reason", lambda c: "applicable")(ctx),
                    page_uid=ctx.page_uid,
                    params=dict(skill.required_context(ctx)),
                )
            )
        return out


def default_registry() -> SkillRegistry:
    """Build the registry of skills shipped with this engine.

    Imported lazily so the skill modules can import this module without a
    circular import at module-load time.
    """
    from .skill_dimension import DimensionConsistencySkill
    from .skill_evidence import EvidenceFindingValidationSkill

    return SkillRegistry([DimensionConsistencySkill(), EvidenceFindingValidationSkill()])


_DEFAULT: SkillRegistry | None = None


