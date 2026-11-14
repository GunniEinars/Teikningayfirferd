"""Phase 22 — deterministic drawing-set reference coverage review.

This module turns the existing persisted *printed reference* and *view link*
evidence into a reviewer-facing package review. It deliberately does not create
a second graph, a second extraction pipeline or a new Findings class.

The distinction that matters here is between:

* a **verified package observation** — the printed reference exists in the PDF
  and the referenced identifier is not present in the supplied collection; and
* a **review question** — the application could not locate a target view, could
  not ground a source view, or found an identifier variant that might be the
  same document.

A missing target is never reported as a design error, a required deliverable or
a defective printed reference. There is no drawing list or package-scope
authority in the current evidence, so those claims cannot be made.

Everything in this module is read-time and deterministic. Stable, versioned
issue keys are derived from the review version and the evidence identity, so a
replay of the same persisted evidence produces the same groups and does not
duplicate findings.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    AMBIGUOUS,
    INSUFFICIENT,
    REF_CALLOUT,
    REF_TITLE_BLOCK,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
)
from .profiles import identifier_parts, norm_identifier
from .view_references import (
    REVISION_RELATION_DIFFERENT_DRAWINGS,
    TARGET_VIEW_NOT_APPLICABLE,
    VIEW_LINK_ADMITTED,
    VIEW_LINK_AMBIGUOUS,
    VIEW_LINK_REFUSED,
    VIEW_LINK_SELF,
    VIEW_LINK_UNRESOLVED,
    ViewReferenceProjection,
)

DRAWING_SET_REVIEW_VERSION = "drawing-set-review/1.1.0"

# Group categories. The first four are package/identity observations; the rest
# are unresolved navigation questions. None is an engineering severity.
CATEGORY_NOT_SUPPLIED = "referenced_target_not_supplied"
CATEGORY_IDENTIFIER_VARIANT = "referenced_identifier_variant_supplied"
CATEGORY_OUTSIDE_PROJECT = "referenced_outside_project_series"
CATEGORY_INCOMPLETE_IDENTIFIER = "incomplete_reference_identifier"
CATEGORY_AMBIGUOUS_TARGET = "ambiguous_target_drawing"
CATEGORY_TARGET_RESOLUTION_INCOMPLETE = "target_resolution_incomplete"
CATEGORY_TARGET_VIEW_NOT_LOCATED = "target_view_not_located"
CATEGORY_SOURCE_VIEW_NOT_GROUNDED = "source_view_not_grounded"
CATEGORY_REVISION_UNRESOLVED = "revision_authority_unresolved"
CATEGORY_AMBIGUOUS_VIEW = "ambiguous_view_relationship"
CATEGORY_UNRESOLVED_VIEW = "unresolved_view_relationship"

CATEGORY_ORDER = (
    CATEGORY_NOT_SUPPLIED,
    CATEGORY_IDENTIFIER_VARIANT,
    CATEGORY_OUTSIDE_PROJECT,
    CATEGORY_INCOMPLETE_IDENTIFIER,
    CATEGORY_AMBIGUOUS_TARGET,
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
    CATEGORY_TARGET_VIEW_NOT_LOCATED,
    CATEGORY_SOURCE_VIEW_NOT_GROUNDED,
    CATEGORY_REVISION_UNRESOLVED,
    CATEGORY_AMBIGUOUS_VIEW,
    CATEGORY_UNRESOLVED_VIEW,
)

CATEGORY_TITLES_IS = {
    CATEGORY_NOT_SUPPLIED: "Vísað í teikningu sem er ekki í pakkanum",
    CATEGORY_IDENTIFIER_VARIANT: "Auðkenni passar við annað eintak í pakkanum",
    CATEGORY_OUTSIDE_PROJECT: "Vísað utan verkþáttar eða pakka",
    CATEGORY_INCOMPLETE_IDENTIFIER: "Ófullnægjandi auðkenni tilvísunar",
    CATEGORY_AMBIGUOUS_TARGET: "Tvírætt markauðkenni",
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE: "Markaupplausn ófullnægjandi",
    CATEGORY_TARGET_VIEW_NOT_LOCATED: "Markteikning til, marksýn fannst ekki",
    CATEGORY_SOURCE_VIEW_NOT_GROUNDED: "Upprunasýn óstaðfest",
    CATEGORY_REVISION_UNRESOLVED: "Útgáfuheimild óstaðfest",
    CATEGORY_AMBIGUOUS_VIEW: "Tvíræð sýnartenging",
    CATEGORY_UNRESOLVED_VIEW: "Óleyst sýnartenging",
}

CATEGORY_DESCRIPTIONS_IS = {
    CATEGORY_NOT_SUPPLIED: (
        "Prentað auðkenni er ekki að finna meðal skráðra teikninga í "
        "pakkanum. Þetta er staðfest pakkaathugun, ekki fullyrðing um að "
        "teikningunni vanti eða að hönnun sé röng."
    ),
    CATEGORY_IDENTIFIER_VARIANT: (
        "Nákvæmlega prentaða auðkennið er ekki í pakkanum, en eitt skráð "
        "eintak er að öllu leyti eins nema einn hluti auðkennisins. Staðfesta "
        "þarf hvort um sama skjal er að ræða."
    ),
    CATEGORY_OUTSIDE_PROJECT: (
        "Prentaða auðkennið ber annað verk- eða lotuauðkenni en aðalteikningar "
        "pakkans. Ekki er hægt að fullyrða að teikningin eigi að fylgja þessum "
        "pakka; teikningalisti eða skilaskrá þarf til."
    ),
    CATEGORY_INCOMPLETE_IDENTIFIER: (
        "Prentaða auðkennið er of stutt til að vera einkvæmt og passar við "
        "fleiri en eitt skráð auðkenni. Heildarauðkenni þarf til að leysa "
        "tilvísunina."
    ),
    CATEGORY_AMBIGUOUS_TARGET: (
        "Prentaða auðkennið passar við fleiri en eina skráða teikningu. "
        "Ekkert mark er valið án frekari sönnunar."
    ),
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE: (
        "Upplausn markteikningar er ófullnægjandi eða ókláruð. Ekki er hægt "
        "að fullyrða að markteikningin sé í pakkanum eða utan hans."
    ),
    CATEGORY_TARGET_VIEW_NOT_LOCATED: (
        "Markteikningin er í pakkanum, en engin einkvæm prentuð sýn á henni "
        "passaði við hringmerkinguna. Þetta er ekki sönnun um að sýnin vanti."
    ),
    CATEGORY_SOURCE_VIEW_NOT_GROUNDED: (
        "Prentuð hringtenging fannst, en ekki tókst að tengja hana afmarkaðri "
        "sýn á upprunablaðinu án ágiskunar."
    ),
    CATEGORY_REVISION_UNRESOLVED: (
        "Ekki tókst að staðfesta útgáfusamræmi milli uppruna og marks. "
        "Útgáfuheimild þarf að koma úr prentuðum gögnum eða teikningalista."
    ),
    CATEGORY_AMBIGUOUS_VIEW: (
        "Sýnartengingin passar við fleiri en eina mögulega sýn eða merking "
        "hennar er ófullnægjandi."
    ),
    CATEGORY_UNRESOLVED_VIEW: (
        "Sýnartengingin var ekki leyst með núverandi sönnunargögnum og er "
        "varðveitt sem opin rýnispurning."
    ),
}

CATEGORY_EVIDENCE_STATE = {
    CATEGORY_NOT_SUPPLIED: "confirmed_package_observation",
    CATEGORY_IDENTIFIER_VARIANT: "confirmed_printed_observation_review_question",
    CATEGORY_OUTSIDE_PROJECT: "confirmed_printed_observation_review_question",
    CATEGORY_INCOMPLETE_IDENTIFIER: "ambiguous_identifier",
    CATEGORY_AMBIGUOUS_TARGET: "ambiguous_identifier",
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE: "open_review_question",
    CATEGORY_TARGET_VIEW_NOT_LOCATED: "open_review_question",
    CATEGORY_SOURCE_VIEW_NOT_GROUNDED: "open_review_question",
    CATEGORY_REVISION_UNRESOLVED: "open_review_question",
    CATEGORY_AMBIGUOUS_VIEW: "ambiguous_evidence",
    CATEGORY_UNRESOLVED_VIEW: "open_review_question",
}

CATEGORY_PRIORITY = {category: index for index, category in enumerate(CATEGORY_ORDER, start=1)}

_REASON_IS = {
    "target_drawing_absent": "Auðkennið er ekki meðal skráðra teikninga í pakkanum.",
    "target_drawing_ambiguous": "Auðkennið passar við fleiri en eina skráða teikningu.",
    "target_drawing_unresolved": "Markteikningin var ekki leyst úr vistuðum gögnum.",
    "no_printed_view_label_match": (
        "Engin prentuð fyrirsögn á markblaðinu passar við hringmerkinguna."
    ),
    "target_heading_bbox_missing": (
        "Fyrirsögn marksýnar hefur ekki staðfestan texta-hólf og er því ekki "
        "notuð sem staðbundin sönnun."
    ),
    "bare_target_marker_bubble": (
        "Fyrirsögnin er aðeins hringmerki án nálægrar prentaðrar titils eða "
        "stærðartákningar; hún getur verið hringtenging, ekki deilifyrirsögn."
    ),
    "source_view_unresolved": (
        "Hringtengingin liggur ekki innan afmarkaðrar sýnar og var ekki tengd "
        "með fjarlægðarágiskun."
    ),
    "source_target_revision_mismatch": (
        "Prentuð útgáfa uppruna og marks er ekki sú sama."
    ),
    "target_view_unresolved": "Marksýn var ekki leyst með öruggum hætti.",
    "target_view_ambiguous": "Fleiri en ein marksýn passar við hringmerkinguna.",
    "not_a_printed_callout": "Textinn er ekki prentuð hringtenging með markteikningu.",
}


def _stable_key(*parts: Any) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(repr(part).encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


def _value(row: Any, key: str, default: Any = None) -> Any:
    if row is None:
        return default
    if isinstance(row, Mapping):
        value = row.get(key, default)
    else:
        try:
            value = row[key]
        except (KeyError, IndexError, TypeError):
            value = getattr(row, key, default)
    return default if value is None else value


def _normalized(value: Any) -> str:
    return norm_identifier(str(value or ""))


def _segment_count(value: str) -> int:
    return len(identifier_parts(value))


def _project_prefix(value: str) -> str:
    parts = identifier_parts(value)
    return parts[0] if parts else ""


def _one_segment_variants(target: str, supplied: Iterable[str]) -> list[dict[str, Any]]:
    """Supplied identifiers that differ in exactly one segment and share the tail.

    The rule is deliberately symmetric and conservative. A candidate must have
    the same number of segments, the same final two segments and exactly one
    different segment. It is evidence for a *review question*, never proof of a
    typo or of the same document.
    """

    target_parts = identifier_parts(target)
    if len(target_parts) < 3:
        return []
    out: list[dict[str, Any]] = []
    for candidate in supplied:
        parts = identifier_parts(candidate)
        if len(parts) != len(target_parts) or parts[-2:] != target_parts[-2:]:
            continue
        differences = [
            index
            for index, (left, right) in enumerate(zip(target_parts, parts))
            if left != right
        ]
        if len(differences) != 1:
            continue
        index = differences[0]
        out.append(
            {
                "identifier": candidate,
                "different_part_index": index,
                "printed_part": target_parts[index],
                "supplied_part": parts[index],
            }
        )
    return sorted(out, key=lambda item: item["identifier"])


def _display_identifier(link: Any) -> str:
    return str(
        _value(link, "target_drawing_identifier")
        or _value(link, "normalized_identifier")
        or _value(link, "raw_identifier")
        or ""
    )


def _source_identifier(link: Any) -> str:
    return str(_value(link, "source_drawing_identifier") or "")


def _is_self_reference(link: Any) -> bool:
    if str(_value(link, "page_resolution_status") or "") == RESOLVED_SELF:
        return True
    target = _normalized(_value(link, "normalized_identifier"))
    source = _normalized(_value(link, "source_drawing_identifier"))
    return bool(target and source and target == source)


def _target_availability(
    link: Any,
    supplied: set[str],
    variants: Sequence[Mapping[str, Any]],
) -> str:
    target = _normalized(_value(link, "normalized_identifier"))
    page_status = str(_value(link, "page_resolution_status") or "")
    if page_status == AMBIGUOUS:
        return "ambiguous_multiple_supplied"
    if page_status == TARGET_ABSENT:
        return "supplied_variant_only" if variants else "not_supplied"
    if target in supplied:
        return "supplied_exact"
    if _value(link, "target_page_uid"):
        return "supplied_exact"
    return "unresolved"


def _side(
    link: Any,
    role: str,
    *,
    identity_by_page: Mapping[str, Any],
    page_context: Mapping[str, Mapping[str, Any]],
    reference_context: Mapping[int, Mapping[str, Any]],
) -> dict[str, Any]:
    reference_id = int(_value(link, "reference_id") or 0)
    ref = reference_context.get(reference_id, {})
    page_uid = (
        str(_value(link, "source_page_uid") or "")
        if role == "source"
        else str(_value(link, "target_page_uid") or "")
    )
    identity = identity_by_page.get(page_uid) if page_uid else None
    context = page_context.get(page_uid, {}) if page_uid else {}
    view = (
        _value(link, "source_view")
        if role == "source"
        else _value(link, "target_view_resolution").target_view
        if _value(link, "target_view_resolution") is not None
        else None
    )
    identifier = (
        _value(identity, "full_identifier")
        if identity is not None
        else (
            _source_identifier(link)
            if role == "source"
            else _display_identifier(link) or None
        )
    )
    revision = (
        _value(link, "source_revision")
        if role == "source"
        else _value(link, "target_revision")
    )
    if revision is None and identity is not None:
        revision = _value(identity, "revision_issue")
    bbox = _value(link, "evidence_bbox") if role == "source" else None
    marker_bbox = _value(link, "marker_bbox") if role == "source" else None
    return {
        "drawing_identifier": identifier,
        "normalized_identifier": _normalized(identifier) if identifier else None,
        "revision": revision,
        "discipline": _value(identity, "discipline") if identity is not None else None,
        "drawing_type": _value(identity, "drawing_type") if identity is not None else None,
        "drawing_category": (
            _value(identity, "drawing_category") if identity is not None else None
        ),
        "page_uid": page_uid or None,
        "page_index": context.get("page_index"),
        "rel_path": context.get("rel_path"),
        "sha256": context.get("sha256"),
        "size_bytes": context.get("size_bytes"),
        "frame": context.get("frame") or {},
        "pdf_available": bool(context.get("rel_path")),
        "view_key": _value(view, "view_key") if view is not None else None,
        "heading": _value(view, "heading") if view is not None else None,
        "scope_kind": _value(view, "scope_kind") if view is not None else None,
        "scale_status": _value(view, "scale_status") if view is not None else None,
        "applicable_scales": list(_value(view, "applicable_scales") or ())
        if view is not None
        else [],
        "view_basis": _value(link, "source_view_basis")
        if role == "source"
        else None,
        "heading_bbox": (
            list(_value(view, "heading_bbox"))
            if view is not None and _value(view, "heading_bbox")
            else None
        ),
        "evidence_bbox": list(bbox) if bbox else None,
        "marker_bbox": list(marker_bbox) if marker_bbox else None,
        "marker_label": _value(link, "printed_marker_label") if role == "source" else None,
        "marker_kind": _value(link, "marker_kind") if role == "source" else None,
        "marker_method": _value(link, "marker_method") if role == "source" else None,
        "marker_confidence": _value(link, "marker_confidence")
        if role == "source"
        else None,
        "source_text": str(ref.get("context_text") or "") or None,
        "reference_method": _value(ref, "method"),
        "reference_confidence": _value(ref, "confidence"),
    }


def _occurrence(
    link: Any,
    *,
    identity_by_page: Mapping[str, Any],
    page_context: Mapping[str, Mapping[str, Any]],
    reference_context: Mapping[int, Mapping[str, Any]],
    target_availability: str,
    variants: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    source = _side(
        link,
        "source",
        identity_by_page=identity_by_page,
        page_context=page_context,
        reference_context=reference_context,
    )
    target = (
        _side(
            link,
            "target",
            identity_by_page=identity_by_page,
            page_context=page_context,
            reference_context=reference_context,
        )
        if _value(link, "target_page_uid")
        else None
    )
    target_view_resolution = _value(link, "target_view_resolution")
    return {
        "reference_id": int(_value(link, "reference_id") or 0),
        "reference_type": _value(link, "reference_type"),
        "page_resolution_status": _value(link, "page_resolution_status"),
        "printed_reference": _value(link, "raw_identifier"),
        "normalized_printed_reference": _value(link, "normalized_identifier"),
        "printed_marker_label": _value(link, "printed_marker_label"),
        "marker_kind": _value(link, "marker_kind"),
        "marker_bbox": list(_value(link, "marker_bbox") or ()) or None,
        "marker_method": _value(link, "marker_method"),
        "marker_confidence": _value(link, "marker_confidence"),
        "source": source,
        "target": target,
        "target_availability": target_availability,
        "target_variant_identifiers": [item["identifier"] for item in variants],
        "target_variant_candidates": [dict(item) for item in variants],
        "target_view_status": _value(target_view_resolution, "status"),
        "target_view_basis": _value(target_view_resolution, "basis"),
        "target_view_reason": _value(target_view_resolution, "reason"),
        "target_view_candidates": [
            candidate.to_dict()
            for candidate in (_value(target_view_resolution, "candidates") or ())
        ],
        "target_candidates": list(_value(link, "target_candidates") or ()),
        "relationship_status": _value(link, "relationship_status"),
        "relationship_basis": _value(link, "relationship_basis"),
        "relationship_refusal_reason": _value(link, "relationship_refusal_reason"),
        "revision_status": _revision_status(link),
    }


def _revision_status(link: Any) -> str:
    source = str(_value(link, "source_revision") or "").strip().upper()
    target = str(_value(link, "target_revision") or "").strip().upper()
    if not source or not target:
        return "unresolved"
    if source != target:
        return "conflict"
    return "explicit_match"


def _category_technical_reason(link: Any, category: str) -> Any:
    resolution = _value(link, "target_view_resolution")
    if category in {
        CATEGORY_NOT_SUPPLIED,
        CATEGORY_IDENTIFIER_VARIANT,
        CATEGORY_OUTSIDE_PROJECT,
        CATEGORY_INCOMPLETE_IDENTIFIER,
        CATEGORY_AMBIGUOUS_TARGET,
        CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
        CATEGORY_TARGET_VIEW_NOT_LOCATED,
        CATEGORY_AMBIGUOUS_VIEW,
        CATEGORY_UNRESOLVED_VIEW,
    }:
        return _value(resolution, "reason") or _value(
            link, "relationship_refusal_reason"
        )
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        return _value(link, "relationship_refusal_reason")
    return _value(link, "relationship_refusal_reason") or _value(resolution, "reason")


def _category_reason_basis(link: Any, category: str) -> str:
    relationship_basis = str(_value(link, "relationship_basis") or "")
    if category in {
        CATEGORY_NOT_SUPPLIED,
        CATEGORY_IDENTIFIER_VARIANT,
        CATEGORY_OUTSIDE_PROJECT,
        CATEGORY_INCOMPLETE_IDENTIFIER,
        CATEGORY_AMBIGUOUS_TARGET,
        CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
        CATEGORY_TARGET_VIEW_NOT_LOCATED,
        CATEGORY_AMBIGUOUS_VIEW,
        CATEGORY_UNRESOLVED_VIEW,
    }:
        target_basis = str(
            _value(_value(link, "target_view_resolution"), "basis") or ""
        )
        if target_basis and any(key in target_basis for key in _REASON_IS):
            return target_basis
        return relationship_basis or target_basis
    return relationship_basis


def _reason_is(technical: Any, basis: Any = None) -> str:
    text = str(technical or "").strip()
    basis_text = str(basis or "").strip()
    for key in (basis_text, text):
        if key in _REASON_IS:
            return _REASON_IS[key]
        for map_key, value in _REASON_IS.items():
            if map_key in key:
                return value
    if not text and not basis_text:
        return "Nákvæm ástæða er ekki skráð."
    if "not present in this collection" in text:
        return "Auðkennið er ekki meðal skráðra teikninga í pakkanum."
    if "matches multiple" in text:
        return "Auðkennið passar við fleiri en eina skráða teikningu."
    if "no printed target view heading" in text:
        return "Engin prentuð fyrirsögn á markblaðinu passar við hringmerkinguna."
    if "source callout could not be assigned" in text:
        return (
            "Hringtengingin liggur ekki innan afmarkaðrar sýnar og var ekki "
            "tengd með fjarlægðarágiskun."
        )
    return "Nákvæm tæknileg ástæða er skráð í reitnum hér fyrir neðan."


def _preferred_variant(
    variants: Sequence[Mapping[str, Any]], *, project_prefix: bool = False
) -> Mapping[str, Any] | None:
    if project_prefix:
        for item in variants:
            if item.get("different_part_index") == 0:
                return item
    return variants[0] if variants else None


def _labels_text(values: Sequence[str], limit: int = 6) -> str:
    unique = sorted(
        {value for value in values if value},
        key=lambda value: (0, int(value)) if value.isdigit() else (1, value),
    )
    if not unique:
        return "–"
    if len(unique) <= limit:
        return ", ".join(unique)
    return ", ".join(unique[:limit]) + " …"


def _group_identity(
    category: str, link: Any, variants: Sequence[Mapping[str, Any]]
) -> tuple[str, str | None]:
    target = _display_identifier(link)
    normalized_target = _normalized(_value(link, "normalized_identifier")) or _normalized(target)
    if category in {
        CATEGORY_NOT_SUPPLIED,
        CATEGORY_IDENTIFIER_VARIANT,
        CATEGORY_OUTSIDE_PROJECT,
        CATEGORY_INCOMPLETE_IDENTIFIER,
        CATEGORY_AMBIGUOUS_TARGET,
        CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
        CATEGORY_TARGET_VIEW_NOT_LOCATED,
        CATEGORY_AMBIGUOUS_VIEW,
        CATEGORY_UNRESOLVED_VIEW,
    }:
        return normalized_target, target or None
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        source = _source_identifier(link)
        return _normalized(source) or source, source or None
    if category == CATEGORY_REVISION_UNRESOLVED:
        return (
            f"{normalized_target}|{_value(link, 'source_revision') or ''}|"
            f"{_value(link, 'target_revision') or ''}",
            target or None,
        )
    return normalized_target, target or None


def _group_title_is(
    category: str,
    link: Any,
    *,
    variants: Sequence[Mapping[str, Any]],
    labels: Sequence[str],
) -> str:
    target = _display_identifier(link) or "óþekkt"
    source = _source_identifier(link) or "óþekkt"
    if category in {CATEGORY_NOT_SUPPLIED, CATEGORY_OUTSIDE_PROJECT}:
        return target
    if category == CATEGORY_IDENTIFIER_VARIANT:
        preferred = _preferred_variant(variants)
        variant = preferred["identifier"] if preferred else "?"
        return f"{target} -> {variant}"
    if category == CATEGORY_INCOMPLETE_IDENTIFIER:
        return f"Ófullnægjandi auðkenni: {target}"
    if category == CATEGORY_AMBIGUOUS_TARGET:
        return f"Tvírætt mark: {target}"
    if category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE:
        return f"Markaupplausn ófullnægjandi: {target}"
    if category == CATEGORY_TARGET_VIEW_NOT_LOCATED:
        return f"{target} · hringmerki {_labels_text(labels)}"
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        return f"Uppruni: {source}"
    if category == CATEGORY_REVISION_UNRESOLVED:
        return f"{target} · útgáfa"
    if category == CATEGORY_AMBIGUOUS_VIEW:
        return f"{target} · tvíræð sýn"
    return f"{target} · óleyst"


def _summary_is(
    category: str,
    link: Any,
    *,
    occurrence_count: int,
    source_count: int,
    labels: Sequence[str],
    variants: Sequence[Mapping[str, Any]],
    target_count: int = 1,
    target_name: str | None = None,
) -> str:
    target = target_name or _display_identifier(link) or "óþekkt"
    source = _source_identifier(link) or "óþekkt"
    if category == CATEGORY_NOT_SUPPLIED:
        return (
            f"Prentuð tilvísun bendir á {target}. Engin skráð teikning í "
            f"pakkanum ber þetta auðkenni. {occurrence_count} tilvísun(ar) frá "
            f"{source_count} upprunateikningu(m). Þetta er pakkaathugun, ekki "
            "fullyrðing um að skjalið vanti eða að hönnun sé röng."
        )
    if category == CATEGORY_IDENTIFIER_VARIANT:
        preferred = _preferred_variant(variants)
        variant = preferred["identifier"] if preferred else "óþekkt"
        multiple = (
            ("eitt eða fleiri skráð eintök", "eru")
            if len(variants) > 1
            else ("eitt skráð eintak", "er")
        )
        return (
            f"Prentuð tilvísun bendir á {target}. Þetta nákvæma auðkenni er "
            f"ekki í pakkanum, en {multiple[0]} {multiple[1]} til; {variant} "
            "er að öllu leyti eins nema einn hluti. Staðfesta þarf hvort um "
            "sama skjal er að ræða."
        )
    if category == CATEGORY_OUTSIDE_PROJECT:
        preferred = _preferred_variant(variants, project_prefix=True)
        variant = preferred["identifier"] if preferred else "óþekkt"
        return (
            f"Prentuð tilvísun bendir á {target}, sem ber annað verk- eða "
            f"lotuauðkenni en aðalteikningar pakkans. {variant} er til með "
            "sama endingarhluta, en ekki er hægt að fullyrða að um sama skjal "
            "eða skylt fylgiskjal sé að ræða."
        )
    if category == CATEGORY_INCOMPLETE_IDENTIFIER:
        return (
            f"Prentaða auðkennið {target} er of stutt til að vera einkvæmt. "
            "Það passar við fleiri en eitt skráð auðkenni og ekkert mark er "
            "valið án frekari sönnunar."
        )
    if category == CATEGORY_AMBIGUOUS_TARGET:
        return (
            f"Prentaða auðkennið {target} passar við fleiri en eina skráða "
            "teikningu. Ekkert mark er valið án frekari sönnunar."
        )
    if category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE:
        return (
            f"Upplausn markteikningar fyrir {target} er ófullnægjandi eða "
            f"ókláruð. {occurrence_count} tilvísun(ar) frá {source_count} "
            "upprunateikningu(m) eru varðveittar sem opin rýnispurning. Ekki "
            "er hægt að fullyrða að markið sé í pakkanum eða utan hans."
        )
    if category == CATEGORY_TARGET_VIEW_NOT_LOCATED:
        return (
            f"Markteikningin {target} er í pakkanum. Engin einkvæm prentuð sýn "
            f"passaði við hringmerki {_labels_text(labels)}. {occurrence_count} "
            f"tilvísun(ar) frá {source_count} upprunateikningu(m). Þetta er "
            "ekki sönnun um að sýnin vanti."
        )
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        targets = (
            f" {target_count} markteikningar koma við sögu."
            if target_count > 1
            else ""
        )
        return (
            f"Hringtenging á {source} fannst, en ekki tókst að tengja hana "
            f"afmarkaðri sýn á upprunablaðinu.{targets} {occurrence_count} "
            "tilvísun(ar) eru varðveittar sem opnar rýnispurningar."
        )
    if category == CATEGORY_REVISION_UNRESOLVED:
        return (
            f"Ekki tókst að staðfesta útgáfusamræmi fyrir {target}. "
            "Útgáfuheimild þarf úr prentuðum gögnum eða teikningalista."
        )
    if category == CATEGORY_AMBIGUOUS_VIEW:
        return (
            f"Sýnartenging fyrir {target} passar við fleiri en eina mögulega "
            "sýn eða merking hennar er ófullnægjandi."
        )
    return (
        f"Sýnartenging fyrir {target} var ekki leyst með núverandi "
        "sönnunargögnum og er varðveitt sem opin rýnispurning."
    )


def _checked_is(category: str, link: Any, variants: Sequence[Mapping[str, Any]]) -> str:
    target = _display_identifier(link) or "óþekkt"
    if category in {CATEGORY_NOT_SUPPLIED, CATEGORY_IDENTIFIER_VARIANT, CATEGORY_OUTSIDE_PROJECT}:
        return (
            f"Borið saman við skráð auðkenni allra teikninga í pakkanum; "
            f"nákvæmt auðkenni {target} fannst ekki."
        )
    if category == CATEGORY_INCOMPLETE_IDENTIFIER:
        return (
            f"Talið að auðkennið hafi {_segment_count(target)} hluta en full "
            "auðkenni pakkans hafa fleiri; leitað var að samsvarandi forskeyti."
        )
    if category == CATEGORY_AMBIGUOUS_TARGET:
        return (
            "Leitað var að einkvæmu auðkenni í skráðum teikningum pakkans; "
            "fleiri en ein teikning passar."
        )
    if category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE:
        return (
            "Reynt var að leysa prentaða auðkennið í skráðum teikningum "
            "pakkans, en upplausnin er ófullnægjandi eða ókláruð."
        )
    if category == CATEGORY_TARGET_VIEW_NOT_LOCATED:
        return (
            "Markteikning fannst. Leitað var að prentaðri sýnarfyrirsögn sem "
            "passar við hringmerkinguna; engin einkvæm fyrirsögn fannst."
        )
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        return (
            "Reynt var að tengja hringtenginguna við afmarkaða prentaða sýn á "
            "upprunablaðinu; engin ótvíræð sýn fannst."
        )
    if category == CATEGORY_REVISION_UNRESOLVED:
        return "Bornar voru saman prentaðar útgáfur uppruna og marks."
    if category == CATEGORY_AMBIGUOUS_VIEW:
        return "Bornar voru saman allar mögulegar prentaðar sýnir á markblaðinu."
    return "Reynt var að leysa sýnartenginguna úr vistuðum sönnunargögnum."


def _resolve_with_is(category: str, link: Any, variants: Sequence[Mapping[str, Any]]) -> str:
    target = _display_identifier(link) or "óþekkt"
    if category == CATEGORY_NOT_SUPPLIED:
        return (
            f"Viðeigandi teikning úr skilaskrá eða staðfesting á að {target} sé "
            "utan pakkans. Teikningalisti eða útsendingarskrá þarf til að "
            "ákvarða hvort hún sé skilyrt fylgiskjal."
        )
    if category == CATEGORY_IDENTIFIER_VARIANT:
        variant = variants[0]["identifier"] if variants else "mögulegt eintak"
        return (
            f"Staðfesting á réttu auðkenni úr teikningalisti eða skilaskrá; "
            f"bera saman prentaða tilvísun og {variant}."
        )
    if category == CATEGORY_OUTSIDE_PROJECT:
        return (
            "Teikningalisti eða skilaskrá sem staðfestir verk- og lotuauðkenni. "
            "Ekkert skjal er sjálfgefið talið utan pakkans án slíkrar heimildar."
        )
    if category == CATEGORY_INCOMPLETE_IDENTIFIER:
        return (
            "Heildarauðkenni teikningar (verk-, lotu- og blaðnúmer) eða "
            "teikningalisti sem leysir hvaða skjal er átt við."
        )
    if category == CATEGORY_AMBIGUOUS_TARGET:
        return "Teikningalisti eða skýrara prentað auðkenni sem velur eitt mark."
    if category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE:
        return (
            "Heildarauðkenni og áreiðanleg upplausn markteikningar úr "
            "teikningalista eða skilaskrá."
        )
    if category == CATEGORY_TARGET_VIEW_NOT_LOCATED:
        return (
            "Staðfesting á því hvar deilið er prentað (blað og sýn) eða "
            "skýrari fyrirsögn á markblaðinu. Deilaskrá eða teikningalisti getur "
            "einnig leyst hvort sýnin er á öðru blaði."
        )
    if category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED:
        return (
            "Stækkun eða skoðun upprunateikningar sem sýnir hvaða prentaða sýn "
            "hringtengingin tilheyrir; engin fjarlægðarágiskun er notuð."
        )
    if category == CATEGORY_REVISION_UNRESOLVED:
        return "Prentuð útgáfumerking beggja blaða eða útgáfulisti verkefnisins."
    return "Viðbótarsönnun úr teikningalista, prentaðri sýn eða skilaskrá."


def _category_group(
    *,
    run_id: str,
    category: str,
    link: Any,
    occurrences: list[dict[str, Any]],
    variants: Sequence[Mapping[str, Any]],
    target_availability: str,
) -> "DrawingSetReviewGroup":
    source_names = sorted(
        {
            str(occ["source"].get("drawing_identifier") or "")
            for occ in occurrences
            if occ["source"].get("drawing_identifier")
        }
    )
    labels = sorted(
        {
            str(occ.get("printed_marker_label") or "")
            for occ in occurrences
            if occ.get("printed_marker_label")
        }
    )
    target_names = sorted(
        {
            str(occ["target"].get("drawing_identifier") or "")
            for occ in occurrences
            if occ.get("target") and occ["target"].get("drawing_identifier")
        }
    )
    target_norms = sorted(
        {
            str(occ["target"].get("normalized_identifier") or "")
            for occ in occurrences
            if occ.get("target") and occ["target"].get("normalized_identifier")
        }
    )
    if not target_names:
        fallback_target = _display_identifier(link)
        if fallback_target:
            target_names = [fallback_target]
    if not target_norms:
        fallback_norm = _normalized(_value(link, "normalized_identifier"))
        if fallback_norm:
            target_norms = [fallback_norm]
    availabilities = sorted(
        {
            str(occ.get("target_availability") or "")
            for occ in occurrences
            if occ.get("target_availability")
        }
    )
    disciplines = sorted(
        {
            str(occ["target"].get("discipline") or "")
            for occ in occurrences
            if occ.get("target") and occ["target"].get("discipline")
        }
    )
    group_identity, display_target = _group_identity(category, link, variants)
    issue_key = _stable_key(
        "drawing-set-review",
        DRAWING_SET_REVIEW_VERSION,
        run_id,
        category,
        group_identity,
    )
    summary_target = target_names[0] if len(target_names) == 1 else (
        display_target or "óþekkt"
    )
    return DrawingSetReviewGroup(
        issue_key=issue_key,
        category=category,
        title_is=_group_title_is(category, link, variants=variants, labels=labels),
        summary_is=_summary_is(
            category,
            link,
            occurrence_count=len(occurrences),
            source_count=len(source_names),
            labels=labels,
            variants=variants,
            target_count=len(target_names),
            target_name=summary_target,
        ),
        evidence_state=CATEGORY_EVIDENCE_STATE[category],
        review_status="unreviewed",
        priority=CATEGORY_PRIORITY[category],
        target_drawing_identifier=target_names[0] if len(target_names) == 1 else None,
        target_drawing_identifiers=tuple(target_names),
        normalized_target_identifier=target_norms[0] if len(target_norms) == 1 else None,
        target_availability=availabilities[0] if len(availabilities) == 1 else "mixed",
        target_variant_identifiers=tuple(
            sorted({item["identifier"] for item in variants})
        ),
        source_drawing_identifiers=tuple(source_names),
        # Discipline is a property of the target, not of the source. When the
        # target is absent, ambiguous, or spans several disciplines, it stays
        # unknown; we never infer it from the source drawing's discipline.
        discipline=disciplines[0] if len(disciplines) == 1 else None,
        occurrence_count=len(occurrences),
        source_drawing_count=len(source_names),
        distinct_marker_labels=tuple(labels),
        checked_is=_checked_is(category, link, variants),
        why_is=_reason_is(
            _category_technical_reason(link, category),
            _category_reason_basis(link, category),
        ),
        resolve_with_is=_resolve_with_is(category, link, variants),
        technical_reason=_category_technical_reason(link, category),
        occurrences=tuple(
            sorted(
                occurrences,
                key=lambda occ: (
                    str(occ["source"].get("drawing_identifier") or ""),
                    occ["source"].get("page_index")
                    if occ["source"].get("page_index") is not None
                    else 0,
                    occ["reference_id"],
                ),
            )
        ),
    )


@dataclass(frozen=True)
class DrawingSetReviewGroup:
    issue_key: str
    category: str
    title_is: str
    summary_is: str
    evidence_state: str
    review_status: str
    priority: int
    target_drawing_identifier: str | None
    target_drawing_identifiers: tuple[str, ...]
    normalized_target_identifier: str | None
    target_availability: str
    target_variant_identifiers: tuple[str, ...]
    source_drawing_identifiers: tuple[str, ...]
    discipline: str | None
    occurrence_count: int
    source_drawing_count: int
    distinct_marker_labels: tuple[str, ...]
    checked_is: str
    why_is: str
    resolve_with_is: str
    technical_reason: str | None
    occurrences: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "issue_key": self.issue_key,
            "version": DRAWING_SET_REVIEW_VERSION,
            "category": self.category,
            "category_title_is": CATEGORY_TITLES_IS[self.category],
            "title_is": self.title_is,
            "summary_is": self.summary_is,
            "evidence_state": self.evidence_state,
            "review_status": self.review_status,
            "priority": self.priority,
            "target_drawing_identifier": self.target_drawing_identifier,
            "target_drawing_identifiers": list(self.target_drawing_identifiers),
            "normalized_target_identifier": self.normalized_target_identifier,
            "target_availability": self.target_availability,
            "target_variant_identifiers": list(self.target_variant_identifiers),
            "source_drawing_identifiers": list(self.source_drawing_identifiers),
            "discipline": self.discipline,
            "occurrence_count": self.occurrence_count,
            "source_drawing_count": self.source_drawing_count,
            "distinct_marker_labels": list(self.distinct_marker_labels),
            "checked_is": self.checked_is,
            "why_is": self.why_is,
            "resolve_with_is": self.resolve_with_is,
            "technical_reason": self.technical_reason,
            "occurrences": [dict(occ) for occ in self.occurrences],
        }


@dataclass(frozen=True)
class DrawingSetReview:
    run_id: str
    counts: dict[str, int]
    categories: tuple[dict[str, Any], ...]
    groups: tuple[DrawingSetReviewGroup, ...]
    limitations: tuple[str, ...] = ()
    stale_evidence: bool = False
    stale_reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": DRAWING_SET_REVIEW_VERSION,
            "run_id": self.run_id,
            "counts": dict(self.counts),
            "categories": [dict(category) for category in self.categories],
            "groups": [group.to_dict() for group in self.groups],
            "limitations": list(self.limitations),
            "stale_evidence": self.stale_evidence,
            "stale_reasons": list(self.stale_reasons),
        }


def _reference_context_map(
    reference_rows: Mapping[int, Mapping[str, Any]] | Sequence[Any],
) -> dict[int, Mapping[str, Any]]:
    if isinstance(reference_rows, Mapping):
        return {int(key): value for key, value in reference_rows.items()}
    out: dict[int, Mapping[str, Any]] = {}
    for row in reference_rows:
        reference_id = _value(row, "reference_id")
        if reference_id is None:
            continue
        out[int(reference_id)] = row if isinstance(row, Mapping) else dict(row)
    return out


def _classify(
    link: Any,
    *,
    supplied: set[str],
    dominant_prefix: str | None,
    modal_segments: int,
) -> tuple[str, str, list[dict[str, Any]]]:
    reference_type = str(_value(link, "reference_type") or "")
    if reference_type == REF_TITLE_BLOCK:
        return "title_block", "not_applicable", []
    if _is_self_reference(link):
        return "self_reference", "not_applicable", []

    target = _normalized(_value(link, "normalized_identifier"))
    page_status = str(_value(link, "page_resolution_status") or "")
    variants = _one_segment_variants(target, supplied)
    availability = _target_availability(link, supplied, variants)

    if page_status == TARGET_ABSENT:
        if variants:
            if (
                dominant_prefix
                and _project_prefix(target) != dominant_prefix
                and any(
                    _project_prefix(item["identifier"]) == dominant_prefix
                    for item in variants
                )
            ):
                return CATEGORY_OUTSIDE_PROJECT, availability, variants
            return CATEGORY_IDENTIFIER_VARIANT, availability, variants
        return CATEGORY_NOT_SUPPLIED, availability, []

    if page_status == AMBIGUOUS:
        if _segment_count(target) < modal_segments:
            return CATEGORY_INCOMPLETE_IDENTIFIER, availability, []
        return CATEGORY_AMBIGUOUS_TARGET, availability, []

    if page_status not in (RESOLVED_UNIQUE, RESOLVED_SELF):
        # INSUFFICIENT, INVALID, pending or any future non-terminal state is a
        # review question, never evidence that a drawing is present or absent.
        return CATEGORY_TARGET_RESOLUTION_INCOMPLETE, "unresolved", variants

    if reference_type != REF_CALLOUT:
        return "resolved_document", availability, variants

    source_view = _value(link, "source_view")
    target_resolution = _value(link, "target_view_resolution")
    target_view = _value(target_resolution, "target_view")
    target_status = str(_value(target_resolution, "status") or "")
    relationship_status = str(_value(link, "relationship_status") or "")
    relationship_basis = str(_value(link, "relationship_basis") or "")

    if source_view is None:
        return CATEGORY_SOURCE_VIEW_NOT_GROUNDED, availability, variants
    if target_status == TARGET_VIEW_NOT_APPLICABLE:
        # The callout label is generic ("SNIÐ", "DETAIL", ...). No specific
        # target view exists to locate; this is an ambiguous view marker, not a
        # missing target view.
        return CATEGORY_AMBIGUOUS_VIEW, availability, variants
    if target_status == AMBIGUOUS:
        return CATEGORY_AMBIGUOUS_VIEW, availability, variants
    if target_status != RESOLVED_UNIQUE or target_view is None:
        return CATEGORY_TARGET_VIEW_NOT_LOCATED, availability, variants
    if relationship_basis == "source_target_revision_mismatch":
        return CATEGORY_REVISION_UNRESOLVED, availability, variants
    # GENERALIZATION-4H: two independent printed drawings have independent
    # revision histories. The view-reference layer admits such a printed callout
    # as navigation evidence and records the revision difference explicitly. It
    # is not a revision-authority conflict, so the drawing-set review must not
    # re-open the 276 admitted links as unresolved revision questions. A refused
    # same-base or unknown-base mismatch keeps the category above.
    admitted_cross_drawing_revision = bool(
        relationship_status == VIEW_LINK_ADMITTED
        and str(_value(link, "revision_relationship") or "")
        == REVISION_RELATION_DIFFERENT_DRAWINGS
    )
    if _revision_status(link) == "conflict" and not admitted_cross_drawing_revision:
        return CATEGORY_REVISION_UNRESOLVED, availability, variants
    if relationship_status == VIEW_LINK_AMBIGUOUS:
        return CATEGORY_AMBIGUOUS_VIEW, availability, variants
    if relationship_status == VIEW_LINK_REFUSED:
        return CATEGORY_UNRESOLVED_VIEW, availability, variants
    if relationship_status == VIEW_LINK_UNRESOLVED:
        return CATEGORY_UNRESOLVED_VIEW, availability, variants
    if relationship_status == VIEW_LINK_ADMITTED:
        return "resolved_view", availability, variants
    if relationship_status == VIEW_LINK_SELF:
        return "self_reference", "not_applicable", variants
    return CATEGORY_UNRESOLVED_VIEW, availability, variants


def build_drawing_set_review(
    *,
    projection: ViewReferenceProjection,
    identities: Sequence[Any],
    page_context: Mapping[str, Mapping[str, Any]],
    reference_rows: Mapping[int, Mapping[str, Any]] | Sequence[Any] = (),
) -> DrawingSetReview:
    """Build the deterministic drawing-set package review.

    ``projection`` is the existing read-time view-reference projection.
    ``identities`` and ``page_context`` are the persisted drawing/page records
    already used by the inspector. No PDF is opened and no provider is called.
    """

    identity_by_page = {
        str(_value(row, "page_uid")): row
        for row in identities
        if _value(row, "page_uid")
    }
    supplied: set[str] = set()
    for row in identities:
        for key in ("normalized_identifier", "full_identifier"):
            value = _normalized(_value(row, key))
            if value:
                supplied.add(value)
    part_counts = Counter(_segment_count(value) for value in supplied)
    modal_segments = (
        sorted(part_counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
        if part_counts
        else 0
    )
    prefix_counts = Counter(
        _project_prefix(value) for value in supplied if _project_prefix(value)
    )
    dominant_prefix = (
        sorted(prefix_counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
        if prefix_counts
        else None
    )
    references = _reference_context_map(reference_rows)

    links = list(projection.links)
    counts: Counter[str] = Counter()
    counts["evaluated_reference_records"] = len(links)
    counts["supplied_drawings"] = len(supplied)
    counts["view_links_admitted"] = int(projection.counts.get("view_links_admitted", 0))
    counts["view_links_ambiguous"] = int(projection.counts.get("view_links_ambiguous", 0))
    counts["view_links_refused"] = int(projection.counts.get("view_links_refused", 0))
    counts["view_links_unresolved"] = int(projection.counts.get("view_links_unresolved", 0))
    counts["view_links_self"] = int(projection.counts.get("view_links_self", 0))

    grouped: dict[str, list[tuple[Any, dict[str, Any], str, list[dict[str, Any]]]]] = defaultdict(list)
    for link in links:
        reference_type = str(_value(link, "reference_type") or "")
        if reference_type == REF_TITLE_BLOCK:
            counts["title_block_identity_records"] += 1
            continue
        # Every non-title printed identifier is accounted for before any
        # self/resolved skip, so the reconciliation total cannot lose records.
        counts["printed_reference_records"] += 1
        if reference_type == REF_CALLOUT:
            counts["callout_reference_records"] += 1
        else:
            counts["other_printed_reference_records"] += 1
        category, availability, variants = _classify(
            link,
            supplied=supplied,
            dominant_prefix=dominant_prefix,
            modal_segments=modal_segments,
        )
        if category == "self_reference":
            counts["self_reference_records"] += 1
            continue
        if category == "resolved_document":
            counts["document_references_resolved"] += 1
            continue
        if category == "resolved_view":
            counts["view_references_resolved"] += 1
            continue
        occurrence = _occurrence(
            link,
            identity_by_page=identity_by_page,
            page_context=page_context,
            reference_context=references,
            target_availability=availability,
            variants=variants,
        )
        group_identity, _target_display = _group_identity(category, link, variants)
        key = _stable_key(
            "drawing-set-group",
            DRAWING_SET_REVIEW_VERSION,
            projection.run_id,
            category,
            group_identity,
        )
        grouped[key].append((link, occurrence, availability, variants))

    groups: list[DrawingSetReviewGroup] = []
    for key, values in grouped.items():
        first_link, _first_occurrence, availability, variants = values[0]
        occurrences = [item[1] for item in values]
        group = _category_group(
            run_id=projection.run_id,
            category=_classify(
                first_link,
                supplied=supplied,
                dominant_prefix=dominant_prefix,
                modal_segments=modal_segments,
            )[0],
            link=first_link,
            occurrences=occurrences,
            variants=variants,
            target_availability=availability,
        )
        # The stable key must not depend on the occurrence list. Recompute from
        # the category and evidence identity so replay keeps the same identity.
        group = DrawingSetReviewGroup(
            issue_key=key,
            category=group.category,
            title_is=group.title_is,
            summary_is=group.summary_is,
            evidence_state=group.evidence_state,
            review_status=group.review_status,
            priority=group.priority,
            target_drawing_identifier=group.target_drawing_identifier,
            target_drawing_identifiers=group.target_drawing_identifiers,
            normalized_target_identifier=group.normalized_target_identifier,
            target_availability=group.target_availability,
            target_variant_identifiers=group.target_variant_identifiers,
            source_drawing_identifiers=group.source_drawing_identifiers,
            discipline=group.discipline,
            occurrence_count=group.occurrence_count,
            source_drawing_count=group.source_drawing_count,
            distinct_marker_labels=group.distinct_marker_labels,
            checked_is=group.checked_is,
            why_is=group.why_is,
            resolve_with_is=group.resolve_with_is,
            technical_reason=group.technical_reason,
            occurrences=group.occurrences,
        )
        groups.append(group)

    groups.sort(
        key=lambda group: (
            group.priority,
            group.category,
            group.normalized_target_identifier or "",
            group.title_is,
        )
    )

    counts["references_needing_review"] = sum(group.occurrence_count for group in groups)
    counts["review_groups"] = len(groups)
    absent_package_groups = [
        group
        for group in groups
        if group.category
        in {
            CATEGORY_NOT_SUPPLIED,
            CATEGORY_IDENTIFIER_VARIANT,
            CATEGORY_OUTSIDE_PROJECT,
        }
    ]
    counts["not_supplied_target_count"] = len(
        {
            group.normalized_target_identifier
            for group in absent_package_groups
            if group.normalized_target_identifier
        }
    )
    counts["not_supplied_source_drawing_count"] = len(
        {
            source
            for group in absent_package_groups
            for source in group.source_drawing_identifiers
        }
    )
    counts["not_supplied_location_count"] = sum(
        group.occurrence_count for group in absent_package_groups
    )
    counts["ambiguous_reference_records"] = sum(
        group.occurrence_count
        for group in groups
        if group.category
        in {CATEGORY_INCOMPLETE_IDENTIFIER, CATEGORY_AMBIGUOUS_TARGET, CATEGORY_AMBIGUOUS_VIEW}
    )
    counts["target_view_not_located_records"] = sum(
        group.occurrence_count
        for group in groups
        if group.category == CATEGORY_TARGET_VIEW_NOT_LOCATED
    )
    counts["source_view_unresolved_records"] = sum(
        group.occurrence_count
        for group in groups
        if group.category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED
    )
    counts["revision_conflict_records"] = sum(
        group.occurrence_count
        for group in groups
        if group.category == CATEGORY_REVISION_UNRESOLVED
    )

    all_targets = {
        _normalized(_value(link, "normalized_identifier"))
        for link in links
        if str(_value(link, "reference_type") or "") != REF_TITLE_BLOCK
        and _normalized(_value(link, "normalized_identifier"))
    }
    absent_targets = {
        _normalized(_value(link, "normalized_identifier"))
        for link in links
        if str(_value(link, "reference_type") or "") != REF_TITLE_BLOCK
        and str(_value(link, "page_resolution_status") or "") == TARGET_ABSENT
    }
    ambiguous_targets = {
        _normalized(_value(link, "normalized_identifier"))
        for link in links
        if str(_value(link, "reference_type") or "") != REF_TITLE_BLOCK
        and str(_value(link, "page_resolution_status") or "") == AMBIGUOUS
    }
    supplied_targets = all_targets & supplied
    counts["distinct_printed_target_identifiers"] = len(all_targets)
    counts["distinct_targets_supplied_exact"] = len(supplied_targets)
    counts["distinct_targets_not_supplied"] = len(absent_targets)
    counts["distinct_targets_ambiguous_identifier"] = len(ambiguous_targets)
    counts["callout_target_identifiers"] = len(
        {
            _normalized(_value(link, "normalized_identifier"))
            for link in links
            if str(_value(link, "reference_type") or "") == REF_CALLOUT
        }
    )
    counts["references_resolved_total"] = (
        counts["view_references_resolved"] + counts["document_references_resolved"]
    )
    counts["cross_drawing_view_links_admitted"] = sum(
        1
        for link in links
        if str(_value(link, "relationship_status") or "") == VIEW_LINK_ADMITTED
        and not _is_self_reference(link)
    )
    counts["same_drawing_view_links_admitted"] = (
        counts["view_links_admitted"] - counts["cross_drawing_view_links_admitted"]
    )
    counts["accounted_reference_records"] = (
        counts["title_block_identity_records"]
        + counts["self_reference_records"]
        + counts["references_needing_review"]
        + counts["view_references_resolved"]
        + counts["document_references_resolved"]
    )

    categories: list[dict[str, Any]] = []
    for category in CATEGORY_ORDER:
        members = [group for group in groups if group.category == category]
        source_names = {
            source
            for group in members
            for source in group.source_drawing_identifiers
        }
        target_names = {
            str(occ["target"].get("normalized_identifier") or "")
            for group in members
            for occ in group.occurrences
            if occ.get("target") and occ["target"].get("normalized_identifier")
        }
        target_names.update(
            group.normalized_target_identifier
            for group in members
            if group.normalized_target_identifier
        )
        categories.append(
            {
                "category": category,
                "title_is": CATEGORY_TITLES_IS[category],
                "description_is": CATEGORY_DESCRIPTIONS_IS[category],
                "evidence_state": CATEGORY_EVIDENCE_STATE[category],
                "review_status": "unreviewed",
                "priority": CATEGORY_PRIORITY[category],
                "group_count": len(members),
                "occurrence_count": sum(group.occurrence_count for group in members),
                "source_drawing_count": len(source_names),
                "distinct_target_count": len(target_names),
            }
        )

    limitations = (
        "Fjarvera teikningar í pakkanum er ekki sönnun um að henni vanti í "
        "skilaskrá eða að hönnun sé röng.",
        "Marksýn sem fannst ekki með núverandi sýnargreiningu er ekki sönnun "
        "um að sýnin sé ekki prentuð á blaðinu.",
        "Engin teikningalisti eða skilaskrá lá fyrir; því er hvorki staðfest að "
        "tilvísun sé skilyrt fylgiskjal né að hún sé óskylt.",
        "Greiningin byggir á vistuðum prentuðum auðkennum og sýnarsönnunargögnum; "
        "hún les ekki efnisinnihald teikninga og býr ekki til samanburð.",
        "Niðurstöður eru órýndar af verkfræðingi; review_status er unreviewed.",
        f"Greiningin nær yfir {counts['supplied_drawings']} skráðar teikningar "
        "í þessum pakka; aðrar faggreinar eru óstaðfestar.",
    )

    return DrawingSetReview(
        run_id=projection.run_id,
        counts=dict(counts),
        categories=tuple(categories),
        groups=tuple(groups),
        limitations=limitations,
        stale_evidence=bool(projection.stale_evidence),
        stale_reasons=tuple(projection.stale_reasons),
    )


def load_view_reference_context(db, run_id: str) -> dict:
    """Load the persisted inputs shared by the UI and PDF package review.

    Both consumers previously assembled the same page-map SQL and the same
    view-reference graph independently, with divergent error handling. This is
    the single read-side projection they now share; it never opens a PDF and
    never writes. A pre-v13 database is reported explicitly rather than being
    presented as an empty package.
    """
    from .index_store import IndexStore
    from .structural_notes import collect_view_size_notes
    from .view_references import build_view_reference_graph

    try:
        row = db.conn.execute("PRAGMA user_version").fetchone()
        schema_version = int(row[0]) if row is not None else 0
    except Exception as exc:  # noqa: BLE001 - report the real read failure
        # A locked, corrupt or permission-denied database is not "pre-v13".
        # Masking it as an old schema would hide an operational defect from both
        # the inspector and the exported report.
        return {
            "schema_version": 0,
            "available": False,
            "reason": (
                "Gat ekki lesið schema-upplýsingar gagnagrunnsins "
                f"({exc.__class__.__name__}: {exc})."
            ),
            "page_map": {},
            "projection": None,
            "store": None,
        }
    if schema_version < 13:
        return {
            "schema_version": schema_version,
            "available": False,
            "reason": (
                "Gagnagrunnurinn er eldri en v13; teikningasafnsyfirferð "
                "(tilvísanir og pakkaþekja) liggur ekki fyrir."
            ),
            "page_map": {},
            "projection": None,
            "store": None,
        }
    page_rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.rel_path, rf.sha256, rf.size_bytes,
               p.width_pt, p.height_pt,
               p.media_x0, p.media_y0, p.media_x1, p.media_y1,
               p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1,
               p.rect_x0, p.rect_y0, p.rect_x1, p.rect_y1,
               p.rotation
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        """,
        (run_id,),
    ).fetchall()
    page_map = {
        str(row["page_uid"]): {
            "page_index": int(row["page_index"]),
            "rel_path": str(row["rel_path"]),
            "sha256": row["sha256"],
            "size_bytes": row["size_bytes"],
            "width_pt": row["width_pt"],
            "height_pt": row["height_pt"],
            "frame": {
                "cropbox": [row["crop_x0"], row["crop_y0"], row["crop_x1"], row["crop_y1"]],
                "mediabox": [row["media_x0"], row["media_y0"], row["media_x1"], row["media_y1"]],
                "page_rect": [row["rect_x0"], row["rect_y0"], row["rect_x1"], row["rect_y1"]],
                "rotation": row["rotation"],
                "coordinate_origin": "top-left",
                "coordinate_unit": "pt",
            },
        }
        for row in page_rows
    }
    store = IndexStore(db)
    projection = build_view_reference_graph(
        db, store, run_id, note_provider=collect_view_size_notes
    )
    return {
        "schema_version": schema_version,
        "available": True,
        "reason": None,
        "page_map": page_map,
        "projection": projection,
        "store": store,
    }


def build_review_from_context(context: dict) -> dict:
    """Build the package-review payload from a shared context (one graph)."""
    projection = context.get("projection")
    if projection is None:
        return {"available": False, "reason": context.get("reason") or "unavailable"}
    if projection.stale_evidence:
        return {
            "available": False,
            "stale_evidence": True,
            "reason": (
                "Tilvísanasögnun var framleidd með eldri reglum ("
                + "; ".join(projection.stale_reasons)
                + "). Endurskoða þarf verkefnið með núverandi greiningarvél."
            ),
        }
    store = context["store"]
    review = build_drawing_set_review(
        projection=projection,
        identities=list(store.iter_effective_identities(projection.run_id)),
        page_context=context["page_map"],
        reference_rows=list(store.iter_references(projection.run_id)),
    )
    payload = review.to_dict()
    payload["available"] = True
    return payload


def load_drawing_set_review(db, run_id: str) -> dict:
    """One shared loader used by both the Results inspector and the PDF report."""
    return build_review_from_context(load_view_reference_context(db, run_id))


__all__ = [
    "DRAWING_SET_REVIEW_VERSION",
    "CATEGORY_ORDER",
    "DrawingSetReview",
    "DrawingSetReviewGroup",
    "build_drawing_set_review",
    "load_view_reference_context",
    "build_review_from_context",
    "load_drawing_set_review",
]
