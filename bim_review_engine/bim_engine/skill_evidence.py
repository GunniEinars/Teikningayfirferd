"""Phase 8 skill: **Evidence & Finding Validation**.

Purpose
-------
Validate the evidentiary support for an observation or candidate *before* it is
presented as a finding, and classify it as exactly one of:

* ``verified_fact`` — a value/observation grounded in the drawing's own native
  text and located on a page;
* ``ai_supported_candidate`` — a concrete hypothesis with page/sheet identity,
  a declared location (coordinates or an explicit location uncertainty),
  original observed value or reference text, related drawings and an explanation;
* ``uncertain_observation`` — a real observation that does not yet meet the
  evidence bar; preserved for human investigation, never promoted to a finding;
* ``unsupported_claim`` — an assertion with no independent evidence. A model can
  **never** validate its own claim merely by repeating it: if the only support
  for a claim is a restatement of the claim, it is unsupported.

The skill keeps the existing human-review requirement: no classification here
confirms a defect, and nothing it produces is "human reviewed".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
    SKILL_EVIDENCE_VALIDATION,
    SKILL_EVIDENCE_VALIDATION_VERSION,
    VALID_UNTRUSTED,
)
from .profiles import norm_identifier
from .skills import SkillContext

__all__ = [
    "EvidenceAssessment",
    "assess_evidence",
    "assess_potential_evidence",
    "EvidenceFindingValidationSkill",
]

# Minimum length of an evidence statement before it is treated as substantive.
_MIN_EVIDENCE_CHARS = 8


@dataclass(frozen=True)
class EvidenceAssessment:
    """The validated evidentiary support for one observation/candidate."""

    classification: str
    materialize: bool
    reasons: tuple[str, ...]
    requirements: Mapping[str, bool] = field(default_factory=dict)

    @property
    def is_verified_fact(self) -> bool:
        return self.classification == EVID_VERIFIED_FACT

    @property
    def is_candidate(self) -> bool:
        return self.classification == EVID_AI_SUPPORTED_CANDIDATE

    @property
    def is_uncertain(self) -> bool:
        return self.classification == EVID_UNCERTAIN_OBSERVATION

    @property
    def is_unsupported(self) -> bool:
        return self.classification == EVID_UNSUPPORTED

    def to_dict(self) -> dict:
        return {
            "classification": self.classification,
            "materialize": self.materialize,
            "reasons": list(self.reasons),
            "requirements": dict(self.requirements),
            "skill_id": SKILL_EVIDENCE_VALIDATION,
            "skill_version": SKILL_EVIDENCE_VALIDATION_VERSION,
        }


# Tokens that carry no independent observational content once the claim text is
# removed: units and connective words. Numbers are excluded from the word match
# and are therefore never treated as independent verification on their own.
_UNIT_CONNECTOR_TOKENS = frozenset({
    "mm", "cm", "km", "ft", "in", "mtr", "metrar", "metri",
    "vs", "og", "and", "en", "til", "the", "is", "er", "eru",
})
# Words that add no independent observational content on their own; a claim is
# not independently validated by appending one of these to a restatement.
_FILLER_TOKENS = frozenset({
    "here", "there", "reported", "notices", "noticed", "observed", "observe",
    "found", "located", "same", "also", "still", "value", "values",
})
_NON_SUBSTANTIVE_TOKENS = _UNIT_CONNECTOR_TOKENS | _FILLER_TOKENS
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def _restatement_class(claim: str | None, evidence: str | None) -> str:
    """How much independent content ``evidence`` adds over ``claim``.

    ``"same"`` — the evidence adds nothing (pure repetition of the claim);
    ``"numbers_only"`` — the evidence adds only numbers/units/connectors, which
    are **not** independent verification; ``"independent"`` — the evidence adds
    substantive (source/reference) content.
    """
    c_raw = (claim or "").strip()
    e_raw = (evidence or "").strip()
    c = norm_identifier(c_raw)
    e = norm_identifier(e_raw)
    if not c or not e:
        return "independent"
    if c == e:
        return "same"
    if c in e:
        from collections import Counter

        claim_tokens = Counter(_WORD_RE.findall(c_raw.lower()))
        residual = []
        for word in _WORD_RE.findall(e_raw.lower()):
            if claim_tokens[word] > 0:
                claim_tokens[word] -= 1
            else:
                residual.append(word)
        substantive = [w for w in residual if w not in _NON_SUBSTANTIVE_TOKENS]
    elif e in c:
        return "same"
    else:
        substantive = [w for w in _WORD_RE.findall(e_raw.lower())
                       if w not in _NON_SUBSTANTIVE_TOKENS]
    if substantive:
        return "independent"
    # No substantive words: the addition is only numbers (or nothing at all).
    return "numbers_only" if re.search(r"\d", e_raw) else "same"


def assess_evidence(
    *,
    source_page_uid: str | None,
    source_identifier: str | None = None,
    pdf_x: float | None = None,
    pdf_y: float | None = None,
    coordinate_approximate: bool = False,
    declared_uncertainty: bool = False,
    observed_value: str | None = None,
    evidence_text: str | None = None,
    explanation_is: str | None = None,
    related_drawings: Sequence[str] | None = None,
    native_text_corroborated: bool = False,
    validation_status: str | None = None,
    target_identifier: str | None = None,
    model_confidence: str | None = None,
) -> EvidenceAssessment:
    """Assess the evidentiary support for one observation/candidate."""
    related = [r for r in (related_drawings or []) if r]
    located = (pdf_x is not None and pdf_y is not None) or coordinate_approximate or declared_uncertainty
    has_value = bool((observed_value or "").strip() or (evidence_text or "").strip())
    has_explanation = bool((explanation_is or "").strip())
    evidence_len = len((evidence_text or "").strip())

    requirements = {
        "source_page_and_drawing": bool(source_page_uid),
        "declared_location_or_uncertainty": bool(located),
        "original_value_or_reference": bool(has_value),
        "explanation_of_proposed_inconsistency": bool(has_explanation),
        "related_drawings_identified": bool(related or target_identifier),
        "independent_native_corroboration": bool(native_text_corroborated),
    }

    reasons: list[str] = []
    if validation_status in VALID_UNTRUSTED:
        return EvidenceAssessment(
            EVID_UNSUPPORTED, False,
            (f"validation status {validation_status!r} is not trusted",),
            requirements,
        )
    if not source_page_uid:
        return EvidenceAssessment(
            EVID_UNSUPPORTED, False,
            ("no source page/drawing identity; the claim cannot be located",),
            requirements,
        )
    if not located and not has_value:
        return EvidenceAssessment(
            EVID_UNSUPPORTED, False,
            ("no location and no observed value/reference text",),
            requirements,
        )

    # Repetition is not validation: an assertion whose only support is itself is
    # unsupported; evidence that adds only numbers/units is not independent
    # verification and is retained as an uncertain observation (never promoted).
    if not native_text_corroborated:
        rc_evidence = _restatement_class(explanation_is, evidence_text)
        rc_value = (
            _restatement_class(explanation_is, observed_value) if observed_value else "absent"
        )
        if rc_evidence == "same" or rc_value == "same":
            return EvidenceAssessment(
                EVID_UNSUPPORTED, False,
                ("the claim is only supported by restating itself; repetition is not evidence",),
                requirements,
            )
        # A restatement whose only addition is numeric is not independently
        # verified: retained as an uncertain observation, never promoted.
        if (rc_evidence == "numbers_only" and rc_value != "independent") or (
            rc_value == "numbers_only" and rc_evidence != "independent"
        ):
            return EvidenceAssessment(
                EVID_UNCERTAIN_OBSERVATION, False,
                ("the claim is restated and the only addition is numeric; numbers alone "
                 "are not independent verification",),
                requirements,
            )

    # A verified fact: the drawing's own native text corroborates the value and it
    # is located.
    if native_text_corroborated and has_value and located:
        return EvidenceAssessment(
            EVID_VERIFIED_FACT, True,
            ("value is corroborated by the drawing's native text and located on a page",),
            requirements,
        )

    core_ok = (
        has_value
        and has_explanation
        and evidence_len >= _MIN_EVIDENCE_CHARS
        and requirements["related_drawings_identified"]
    )
    if core_ok and located:
        return EvidenceAssessment(
            EVID_AI_SUPPORTED_CANDIDATE, True,
            ("concrete hypothesis with source, location, value, related drawings and explanation",),
            requirements,
        )

    missing = [k for k, v in requirements.items() if not v]
    reasons.append("observation retained but does not meet the promotion evidence bar")
    if missing:
        reasons.append("missing: " + ", ".join(missing))
    return EvidenceAssessment(EVID_UNCERTAIN_OBSERVATION, False, tuple(reasons), requirements)


def assess_potential_evidence(
    potential: Any,
    *,
    source_page_uid: str | None,
    source_identifier: str | None = None,
    native_text_corroborated: bool = False,
    related_drawings: Sequence[str] | None = None,
) -> EvidenceAssessment:
    """Adapter over a validated discovery potential (``ValidatedPotential``)."""
    return assess_evidence(
        source_page_uid=source_page_uid,
        source_identifier=source_identifier,
        pdf_x=getattr(potential, "pdf_x", None),
        pdf_y=getattr(potential, "pdf_y", None),
        coordinate_approximate=bool(getattr(potential, "coordinate_approximate", False)),
        declared_uncertainty=bool(getattr(potential, "requires_further_inspection", False)),
        observed_value=None,
        evidence_text=getattr(potential, "evidence_text", None),
        explanation_is=getattr(potential, "explanation_is", None),
        related_drawings=related_drawings,
        native_text_corroborated=native_text_corroborated,
        validation_status=getattr(potential, "validation_status", None),
        target_identifier=getattr(potential, "target_identifier", None),
        model_confidence=getattr(potential, "confidence", None),
    )


class EvidenceFindingValidationSkill:
    """Versioned skill contract for evidence/finding validation."""

    skill_id = SKILL_EVIDENCE_VALIDATION
    skill_version = SKILL_EVIDENCE_VALIDATION_VERSION
    title_is = "Réttmæti heimilda og athugasemda"
    description = (
        "Metur heimildagrund athugana áður en þær verða að athugasemd: krefst blöðs-/"
        "teikningaraðkenni, staðsetningar eða skýrrar óvissu, upprunalegs gildis, "
        "tengdra teikninga og skýringar; aðskilur staðreyndir, tillögur og óvissar "
        "athuganir og leyfir líkani ekki að staðfesta eigin fullyrðingu með endurtekningu."
    )
    task_kinds = ()
    evidence_requirements = (
        "source_drawing_and_page",
        "evidence_coordinates_or_declared_uncertainty",
        "original_observed_value_or_reference_text",
        "related_drawings",
        "explanation_of_proposed_inconsistency",
        "separation_of_verified_candidate_uncertain",
    )
    failure_policy = (
        "An unsupported or repated claim is retained only as an uncertain observation (or "
        "classified unsupported) and is never promoted to a finding; human review remains "
        "the only path to confirmation."
    )

    def applies_to(self, ctx: SkillContext) -> bool:
        return bool(
            ctx.observation_types
            or ctx.dimension_token_count > 0
            or ctx.relationship_edge_count > 0
        )

    def applicability_reason(self, ctx: SkillContext) -> str:
        return "validates the evidentiary support of every candidate observation"

    def required_context(self, ctx: SkillContext) -> Mapping[str, Any]:
        return {
            "observation_types": list(ctx.observation_types),
            "dimension_token_count": ctx.dimension_token_count,
            "relationship_edge_count": ctx.relationship_edge_count,
        }
