"""Reusable value-independent engineering-correspondence contract (CONSTRUCTION REVIEW-2).

The application already persists several different kinds of drawing relationship.
They are not interchangeable, and a lower level must never be presented as a
higher one:

``documentary_navigation``
    A printed reference/callout tells the reviewer where to look. It is not a
    subject correspondence.
``view_relationship``
    A printed detail/section callout resolves to a named view on another page.
``region_assembly_relationship``
    A source pointer reaches a region/assembly without a single component.
``type_level_subject_correspondence``
    Two readings describe the same *type-level* engineering subject (for example
    the same canonical grid-axis pair, or the same printed element mark).
``engineering_property_correspondence``
    The two readings measure the same engineering property in the same unit
    family and direction.
``physical_instance_correspondence``
    The two readings are the same physical object/instance. No current provider
    claims this; every contract states it explicitly as unsupported.
``comparison_eligible``
    The correspondence is strong enough for the existing comparator to compare
    the two observed values.

The contract deliberately separates *identity inputs* from *observed value
inputs*. A value that will be compared may not also be used to establish the
correspondence. :func:`build_correspondence_contract` refuses that overlap, so a
provider cannot accidentally make equality of the compared property part of the
identity proof.

This module contains no comparator, storage, scheduling or UI logic. It is a
small, versioned evidence vocabulary consumed by the existing correspondence
providers and persisted inside their existing provenance payloads.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

#: Version of the correspondence-authority vocabulary. A behavioural change to
#: the level semantics is a new version recorded in every contract.
CORRESPONDENCE_CONTRACT_VERSION = "1.0.0"

#: Authority levels, ordered from weakest documentary evidence to the strongest
#: engineering claim. The order is descriptive; the contract records each flag
#: independently.
LEVEL_DOCUMENTARY_NAVIGATION = "documentary_navigation"
LEVEL_VIEW_RELATIONSHIP = "view_relationship"
LEVEL_REGION_ASSEMBLY = "region_assembly_relationship"
LEVEL_TYPE_LEVEL_SUBJECT = "type_level_subject_correspondence"
LEVEL_ENGINEERING_PROPERTY = "engineering_property_correspondence"
LEVEL_PHYSICAL_INSTANCE = "physical_instance_correspondence"
COMPARISON_ELIGIBILITY = "comparison_eligible"

LEVELS = (
    LEVEL_DOCUMENTARY_NAVIGATION,
    LEVEL_VIEW_RELATIONSHIP,
    LEVEL_REGION_ASSEMBLY,
    LEVEL_TYPE_LEVEL_SUBJECT,
    LEVEL_ENGINEERING_PROPERTY,
    LEVEL_PHYSICAL_INSTANCE,
    COMPARISON_ELIGIBILITY,
)

#: This project never claims same-physical-instance identity from two-dimensional
#: drawing evidence. The key is present in every contract so a consumer cannot
#: mistake an absent flag for a claim.
PHYSICAL_INSTANCE_SUPPORTED = False


class CorrespondenceContractError(ValueError):
    """The supplied correspondence evidence is internally inconsistent."""


def _clean(values: Sequence[Any]) -> tuple[str, ...]:
    out: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in out:
            out.append(text)
    return tuple(out)


def build_correspondence_contract(
    *,
    qualification: str,
    qualification_version: str,
    documentary_navigation: bool,
    view_relationship: bool,
    region_assembly: bool,
    type_level_subject: bool,
    engineering_property: bool,
    comparison_eligible: bool,
    identity_inputs: Sequence[Any],
    observed_value_inputs: Sequence[Any] = (),
    competing_candidates: Sequence[Any] = (),
    ambiguity_reasons: Sequence[Any] = (),
    refusal_reasons: Sequence[Any] = (),
    provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build one versioned correspondence contract.

    Identity inputs and observed value inputs are kept disjoint. A provider that
    tries to use the compared value as identity evidence fails closed here rather
    than silently weakening the correspondence.
    """

    identity = _clean(identity_inputs)
    observed = _clean(observed_value_inputs)
    overlap = sorted(set(identity) & set(observed))
    if overlap:
        raise CorrespondenceContractError(
            "observed value input(s) cannot also be correspondence identity "
            "inputs: " + ", ".join(overlap)
        )
    if not identity:
        raise CorrespondenceContractError(
            "a correspondence contract needs at least one value-independent "
            "identity input"
        )
    if comparison_eligible and not engineering_property:
        raise CorrespondenceContractError(
            "comparison eligibility requires an engineering property "
            "correspondence"
        )
    if comparison_eligible and not (type_level_subject or region_assembly):
        raise CorrespondenceContractError(
            "comparison eligibility requires a subject or region correspondence"
        )
    if comparison_eligible and not (documentary_navigation or view_relationship
                                   or region_assembly or type_level_subject):
        raise CorrespondenceContractError(
            "comparison eligibility requires at least one supporting "
            "relationship level"
        )

    return {
        "version": CORRESPONDENCE_CONTRACT_VERSION,
        "qualification": str(qualification or "").strip(),
        "qualification_version": str(qualification_version or "").strip(),
        "levels": {
            LEVEL_DOCUMENTARY_NAVIGATION: bool(documentary_navigation),
            LEVEL_VIEW_RELATIONSHIP: bool(view_relationship),
            LEVEL_REGION_ASSEMBLY: bool(region_assembly),
            LEVEL_TYPE_LEVEL_SUBJECT: bool(type_level_subject),
            LEVEL_ENGINEERING_PROPERTY: bool(engineering_property),
            # Never inferred from a weaker level.
            LEVEL_PHYSICAL_INSTANCE: False,
            COMPARISON_ELIGIBILITY: bool(comparison_eligible),
        },
        "physical_instance_supported": PHYSICAL_INSTANCE_SUPPORTED,
        "identity_inputs": list(identity),
        "observed_value_inputs": list(observed),
        "value_inputs_used_for_identity": False,
        "competing_candidates": list(competing_candidates),
        "ambiguity_reasons": list(_clean(ambiguity_reasons)),
        "refusal_reasons": list(_clean(refusal_reasons)),
        "provenance": dict(provenance or {}),
    }


def contract_is_comparison_eligible(contract: Mapping[str, Any] | None) -> bool:
    """Fail-closed read of an existing contract payload."""

    if not isinstance(contract, Mapping):
        return False
    if contract.get("physical_instance_supported") is not False:
        return False
    if bool(contract.get("value_inputs_used_for_identity")):
        return False
    levels = contract.get("levels")
    if not isinstance(levels, Mapping):
        return False
    return bool(
        levels.get(LEVEL_TYPE_LEVEL_SUBJECT)
        and levels.get(LEVEL_ENGINEERING_PROPERTY)
        and levels.get(COMPARISON_ELIGIBILITY)
        and not levels.get(LEVEL_PHYSICAL_INSTANCE)
    )


__all__ = [
    "CORRESPONDENCE_CONTRACT_VERSION",
    "LEVEL_DOCUMENTARY_NAVIGATION",
    "LEVEL_VIEW_RELATIONSHIP",
    "LEVEL_REGION_ASSEMBLY",
    "LEVEL_TYPE_LEVEL_SUBJECT",
    "LEVEL_ENGINEERING_PROPERTY",
    "LEVEL_PHYSICAL_INSTANCE",
    "COMPARISON_ELIGIBILITY",
    "LEVELS",
    "PHYSICAL_INSTANCE_SUPPORTED",
    "CorrespondenceContractError",
    "build_correspondence_contract",
    "contract_is_comparison_eligible",
]
