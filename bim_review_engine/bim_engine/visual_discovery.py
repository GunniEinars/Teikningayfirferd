"""Phase 4 independent visual discovery → new candidate findings.

This module turns validated visual observations into *new* candidate findings
that are independent of the deterministic Phase 3 rules. It:

* gives each new candidate a stable, content-derived fingerprint;
* detects duplicates against the existing Phase 3 findings (without deleting or
  overwriting them — the visual candidate simply records the link);
* records graph extension links so a visual cross-reference becomes queryable
  without mutating the deterministic relationship graph;
* generates Icelandic technical text that separates observation, interpretation
  and open questions, and never invents a corrective action.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .constants import (
    CAT_DUPLICATE,
    CAT_MARKER_TARGET,
    CAT_NUMBERING,
    CAT_RELATIONSHIP,
    CAT_SECTION_DETAIL,
    CAT_UNRESOLVED,
    SEV_INQUIRY,
    SEV_WARNING,
    VCONF_HIGH,
    VCONF_MEDIUM,
)
from .index_store import stable_hash
from .profiles import norm_identifier
from .visual_schema import looks_like_drawing_number

# Visual category vocabulary → canonical category used for dedupe against the
# deterministic findings.
CATEGORY_MAP = {
    "conflicting_marker_target": CAT_MARKER_TARGET,
    "inconsistent_section_detail_identity": CAT_SECTION_DETAIL,
    "missing_or_unresolved_target": CAT_UNRESOLVED,
    "unexpected_duplicate_identifier": CAT_DUPLICATE,
    "broken_or_conflicting_relationship": CAT_RELATIONSHIP,
    "numbering_reference_consistency": CAT_NUMBERING,
    "conflicting_dimension": "conflicting_dimension",
    "conflicting_note": "conflicting_technical_note",
    "inconsistent_representation": "inconsistent_representation",
    "other": "visual_other",
}

SEVERITY_BY_CATEGORY = {
    CAT_MARKER_TARGET: SEV_WARNING,
    CAT_SECTION_DETAIL: SEV_INQUIRY,
    CAT_UNRESOLVED: SEV_INQUIRY,
    CAT_DUPLICATE: SEV_WARNING,
    CAT_RELATIONSHIP: SEV_INQUIRY,
    CAT_NUMBERING: SEV_INQUIRY,
    "conflicting_dimension": SEV_WARNING,
    "conflicting_technical_note": SEV_INQUIRY,
    "inconsistent_representation": SEV_INQUIRY,
    "visual_other": SEV_INQUIRY,
}

# Phase 4E.1 evidence gating. Only a canonical category that states a specific,
# checkable inconsistency *hypothesis* may become a finding. Vague categories
# ("other", generic "inconsistent_representation") stay observations.
CONCRETE_CATEGORIES = frozenset({
    CAT_MARKER_TARGET,
    CAT_SECTION_DETAIL,
    CAT_UNRESOLVED,
    CAT_DUPLICATE,
    CAT_RELATIONSHIP,
    CAT_NUMBERING,
    "conflicting_dimension",
    "conflicting_technical_note",
})

# An inconsistency hypothesis needs a real evidence statement, not a one-word
# label ("looks wrong").
_MIN_EVIDENCE_CHARS = 8

# Phase 5H: categories whose concrete claim is a *cross-drawing relationship* —
# a reference target is missing/unresolved, or a relationship is broken. Such a
# claim needs a defensibly grounded target reference. A standalone section marker
# or an arbitrary printed number is not a missing drawing, so a bare short label
# must never promote one of these categories to a finding.
_GROUNDED_TARGET_CATEGORIES = frozenset({CAT_UNRESOLVED, CAT_RELATIONSHIP})

# Phase 4E.3: a value-conflict hypothesis ("conflicting_dimension" /
# "conflicting_note") claims that two *measured values* for the same subject
# disagree. Such a claim must be grounded in at least two distinct measurements
# in the quoted evidence. A concatenation of unrelated annotations (the Phase
# 4E.2 `conflicting_technical_note` false positive) is retained as a raw
# observation but never promoted to a finding.
_VALUE_CONFLICT_CATEGORIES = frozenset({"conflicting_dimension", "conflicting_technical_note"})
_MEASUREMENT_RE = re.compile(
    r"[+-]?\d+(?:[.,]\d+)?\s*(?:mm|cm|m|km|ft|in)\b", re.IGNORECASE
)


def _distinct_measurements(text: str | None) -> set[str]:
    found: set[str] = set()
    for m in _MEASUREMENT_RE.finditer(text or ""):
        found.add(re.sub(r"\s+", "", m.group(0)).lower().replace(",", "."))
    return found


@dataclass
class Qualification:
    """The result of the discovery evidence gate (never a severity by wording)."""

    materialize: bool
    severity: str
    confidence: str
    reason: str
    consolidation_key: str


def consolidate_key(canonical_category: str, source_identifier: str | None,
                    target_identifier: str | None, evidence_text: str | None) -> str:
    """A stable key under which equivalent candidates about one issue collapse.

    When the candidate names a specific target, the same category + target is the
    same underlying issue even when reported from several pages/tiles/responses,
    so it collapses to one candidate. Without a target the source drawing and the
    quoted evidence keep distinct issues apart.
    """
    target = norm_identifier(target_identifier or "")
    if target:
        return stable_hash("vcons", canonical_category, target)
    return stable_hash(
        "vcons",
        canonical_category,
        norm_identifier(source_identifier or ""),
        norm_identifier(evidence_text or "")[:80],
    )


def qualify_potential(
    potential,
    *,
    validation_status: str | None = None,
    source_identifier: str | None = None,
    target_known: bool = False,
    source_corroborated: bool = False,
    has_coordinates: bool = False,
) -> Qualification:
    """Decide whether a model potential inconsistency may become a finding.

    An observation is never automatically promoted. A candidate is admitted only
    when it states a concrete, checkable inconsistency category, carries a real
    evidence statement, and is attributed to a target or a localized coordinate.
    Severity stays advisory: an AI-only assertion is an ``inquiry``; only evidence
    the model could not have invented (native source text corroboration) raises it
    to ``warning``. Nothing is ever ``critical`` without human confirmation.

    Phase 5H: for a *relationship* claim (a missing/unresolved target or a broken
    relationship) the named target must be independently grounded — drawing-
    number-shaped, present in the run manifest/references (``target_known``), or
    corroborated by native source text (``source_corroborated``). A bare marker
    number or arbitrary printed digit with no such grounding is retained as a raw
    observation only.
    """
    canonical = CATEGORY_MAP.get(potential.category, "visual_other")
    evidence = (potential.evidence_text or "").strip()
    key = consolidate_key(
        canonical, source_identifier, potential.target_identifier, evidence
    )
    if validation_status in ("rejected", "schema_error", "quarantined_unverified_identifier",
                             "overview_only_small_text", "incomplete_output",
                             "contextual_label_not_reference"):
        return Qualification(False, SEV_INQUIRY, "possible_inconsistency",
                             f"untrusted validation status {validation_status!r}", key)
    if canonical not in CONCRETE_CATEGORIES:
        return Qualification(False, SEV_INQUIRY, "possible_inconsistency",
                             f"vague category {canonical!r}; retained as an observation", key)
    if len(evidence) < _MIN_EVIDENCE_CHARS:
        return Qualification(False, SEV_INQUIRY, "possible_inconsistency",
                             "insufficient source attribution (evidence text too short)", key)
    if canonical in _VALUE_CONFLICT_CATEGORIES and len(_distinct_measurements(evidence)) < 2:
        # The evidence does not actually show two comparable measured values for
        # one subject; it is a restatement/concatenation, not a conflict.
        return Qualification(
            False, SEV_INQUIRY, "possible_inconsistency",
            "value-conflict hypothesis lacks two distinct measured values in its evidence; "
            "retained as a raw observation",
            key,
        )
    if not (potential.target_identifier or has_coordinates):
        return Qualification(False, SEV_INQUIRY, "possible_inconsistency",
                             "no target identifier or localized coordinate", key)
    if canonical in _GROUNDED_TARGET_CATEGORIES:
        target = potential.target_identifier
        grounded = bool(target) and (
            looks_like_drawing_number(target)
            or target_known
            or source_corroborated
        )
        if not grounded:
            return Qualification(
                False, SEV_INQUIRY, "possible_inconsistency",
                "relationship/missing-target hypothesis has no independently "
                "grounded target (drawing-number-shaped, present in the run "
                "references, or corroborated by native source text); a bare "
                "marker number is not a missing drawing — retained as a raw "
                "observation",
                key,
            )
    if getattr(potential, "requires_further_inspection", False):
        # The model asked for a closer look. The hypothesis may still be a real
        # candidate, but it is advisory only: never a warning, never critical, and
        # a follow-up region is expected from the bounded follow-up path.
        return Qualification(True, SEV_INQUIRY, "possible_inconsistency",
                             "hypothesis flagged for closer inspection; advisory only", key)
    if source_corroborated and potential.target_identifier:
        return Qualification(True, SEV_WARNING, "strong_candidate",
                             "concrete hypothesis corroborated by native source text", key)
    return Qualification(True, SEV_INQUIRY, _confidence_band(potential.confidence),
                         "qualified inconsistency hypothesis (advisory; AI-only)", key)


# ---------------------------------------------------------------------------
# Phase 4E.4 — legitimate repeated-marker discrimination.
#
# A repeated section/elevation marker number is a genuine cross-drawing
# ambiguity only when it resolves to *more than one distinct target drawing*.
# The authoritative source for that is the Phase 2 reference/marker graph, not
# the model's prose. When a repeated-marker hypothesis names only marker numbers
# that resolve to a single target on the page (and at least one of them truly
# repeats), the hypothesis is a demonstratably legitimate repeat and must not be
# promoted to a target-conflict finding. Genuinely ambiguous numbers (one number
# resolving to two drawings) are preserved, and an uncertain hypothesis — one
# that names no verifiable marker number — is always kept (fail-closed).
# ---------------------------------------------------------------------------

# Categories whose concrete claim is "one marker/reference number points at more
# than one target drawing". Only these may be refuted by the Phase 2 graph.
_MARKER_TARGET_CONFLICT_CATEGORIES = frozenset({CAT_MARKER_TARGET, CAT_DUPLICATE, CAT_NUMBERING})

# Strip full drawing numbers and scale ratios before looking for marker numbers,
# so "99999-TC-902-20000-3-ZZ-003" or "1:50" never injects a false marker token.
_DRAWING_NO_RE = re.compile(r"\b[0-9A-Za-z]{2,}(?:-[0-9A-Za-z]+)+\b")
_SCALE_RE = re.compile(r"\b\d{1,3}\s*[:/]\s*\d{1,4}\b")


def marker_target_conflict_categories() -> frozenset[str]:
    """Return the categories eligible for repeated-marker refutation."""
    return _MARKER_TARGET_CONFLICT_CATEGORIES


def page_marker_target_map(
    db, run_id: str, page_uid: str
) -> tuple[dict[str, int], dict[str, set[str]]]:
    """Repeated-marker evidence from the persisted Phase 2 graph.

    Returns ``(label_counts, label_targets)``: how often each marker number
    label occurs on the page, and the set of distinct resolved targets that
    number maps to. A reference with no resolved target contributes to the
    count but not the target set, so an unresolved number can never be treated
    as "single target".
    """
    labels: dict[str, int] = {}
    targets: dict[str, set[str]] = {}
    for row in db.conn.execute(
        'SELECT m.marker_label AS label, r.normalized_identifier AS tgt, '
        'r.resolved_target_page_uid AS tpage '
        'FROM markers m LEFT JOIN "references" r ON r.marker_id = m.marker_id '
        'WHERE m.run_id = ? AND m.page_uid = ?',
        (run_id, page_uid),
    ):
        label = (row["label"] or "").strip()
        if not label.isdigit():
            continue
        labels[label] = labels.get(label, 0) + 1
        target = row["tgt"] or row["tpage"]
        if target:
            targets.setdefault(label, set()).add(target)
    return labels, targets


def repeated_marker_conflict_refuted(
    labels: dict[str, int],
    targets: dict[str, set[str]],
    evidence_text: str | None,
) -> bool:
    """True when the page's own persisted references refute the hypothesis.

    The hypothesis is refuted only when it names at least one marker number that
    genuinely repeats on the page **and** every named marker number resolves to a
    single target. A number resolving to two or more targets keeps the
    hypothesis; so does missing persisted evidence or a hypothesis that names no
    verifiable marker number (uncertain → kept).

    The model's declared ``target_identifier`` is deliberately **not** an input:
    it is untrusted model output, and a target relationship must never be inferred
    from an unverified identifier. The Phase 2 reference graph above is the only
    authority.
    """
    if not labels or not targets:
        return False
    cleaned = _DRAWING_NO_RE.sub(" ", _SCALE_RE.sub(" ", evidence_text or ""))
    named = [t for t in re.findall(r"\d+", cleaned) if len(t) <= 2 and t in targets]
    repeated = [t for t in named if labels.get(t, 0) > 1]
    if not repeated:
        return False
    return all(len(targets.get(t, ())) <= 1 for t in repeated)


@dataclass
class DiscoveredCandidate:
    category: str
    canonical_category: str
    severity: str
    confidence: str
    title_is: str
    summary_is: str
    detail_is: str
    reviewer_action_is: str
    uncertainty_is: str
    source_identifier: str | None
    source_page_uid: str | None
    target_identifiers: list[str]
    target_page_uids: list[str]
    comparison: dict
    fingerprint: str
    duplicate_of_finding_id: int | None = None
    duplicate_group_key: str | None = None


def _confidence_band(value: str | None) -> str:
    if value == VCONF_HIGH:
        return "strong_candidate"
    if value == VCONF_MEDIUM:
        return "possible_inconsistency"
    return "possible_inconsistency"


def build_phase3_dedupe_index(findings: list) -> dict:
    """Index Phase 3 findings for duplicate detection.

    Keyed by (category, normalized identifier) so a visual candidate that points
    at the same category and the same drawing/target is recognised as a duplicate.
    """
    by_cat_source: dict[tuple[str, str], int] = {}
    by_cat_target: dict[tuple[str, str], int] = {}
    import json

    for f in findings:
        fid = int(f["finding_id"])
        cat = f["category"]
        if f["source_identifier"]:
            by_cat_source.setdefault((cat, norm_identifier(f["source_identifier"])), fid)
        targets = []
        if f["target_identifiers_json"]:
            try:
                targets = json.loads(f["target_identifiers_json"]) or []
            except Exception:
                targets = []
        for t in targets:
            by_cat_target.setdefault((cat, norm_identifier(t)), fid)
    return {"source": by_cat_source, "target": by_cat_target}


def find_duplicate(index: dict, canonical_category: str, source_identifier: str | None,
                   target_identifiers: list[str]) -> int | None:
    if source_identifier:
        hit = index["source"].get((canonical_category, norm_identifier(source_identifier)))
        if hit:
            return hit
    for t in target_identifiers:
        hit = index["target"].get((canonical_category, norm_identifier(t)))
        if hit:
            return hit
    return None


def fingerprint_for(potential, source_page_uid: str, canonical_category: str) -> str:
    return stable_hash(
        "vfind",
        canonical_category,
        source_page_uid,
        norm_identifier(potential.target_identifier or ""),
        norm_identifier(potential.evidence_text or ""),
        norm_identifier(potential.explanation_is or "")[:200],
    )


def build_candidate(
    potential,
    *,
    run_id: str,
    source_page_uid: str,
    source_identifier: str | None,
    rel_path: str | None,
    page_index: int | None,
    target_page_uids: list[str] | None,
    dedupe_index: dict,
    severity: str | None = None,
    confidence: str | None = None,
    consolidation_key_override: str | None = None,
) -> DiscoveredCandidate:
    canonical = CATEGORY_MAP.get(potential.category, "visual_other")
    sev = severity or SEVERITY_BY_CATEGORY.get(canonical, SEV_INQUIRY)
    conf = confidence or _confidence_band(potential.confidence)
    targets = [potential.target_identifier] if potential.target_identifier else []
    fp = fingerprint_for(potential, source_page_uid, canonical)
    dup = find_duplicate(dedupe_index, canonical, source_identifier, targets)
    loc = ""
    if potential.pdf_x is not None and potential.pdf_y is not None:
        loc = (
            f" um það bil ({potential.pdf_x:.0f}, {potential.pdf_y:.0f}) "
            f"í PDF-punktum (nálgun)"
        )
    drawing = source_identifier or source_page_uid
    page_txt = f"{rel_path}" if rel_path else source_page_uid
    if page_index is not None:
        page_txt += f" (blað {page_index + 1})"
    title = _title_for(canonical, potential.category)
    summary = (
        f"Sjónræn greining fann mögulegt ósamræmi á teikningunni {drawing}: "
        f"{(potential.explanation_is or '').strip()[:300]}"
    )
    detail = (
        f"Hvað fannst: {potential.explanation_is or '—'}\n"
        f"Hvaða teikningar eiga í hlut: {drawing} ({page_txt})"
        + (f"; tilvísun í {potential.target_identifier}" if potential.target_identifier else "")
        + ".\n"
        f"Hvar upplýsingarnar eru staðsettar: á blaðinu {page_txt}{loc}.\n"
        f"Heimild: myndræn rannsókn á hráu teikningunni"
        + (f"; texti sem sást: „{potential.evidence_text}“" if potential.evidence_text else "")
        + ".\n"
        f"Öryggi greiningar: {potential.confidence or 'ótilgreint'} "
        f"(vélræn túlkun, ekki staðfest af manni)."
    )
    reviewer_action = (
        "Opnaðu teikninguna, berðu saman viðkomandi merkingar/tilvísanir og "
        "staðfestu hvort um raunverulegt ósamræmi er að ræða."
    )
    uncertainty = (
        "Þetta er vélræn sjónræn ályktun byggð á myndrænni rannsókn; hún er ekki "
        "staðfesting á villu og segir ekki til um hvaða gildi er rétt."
    )
    comparison = {
        "visual_category": potential.category,
        "canonical_category": canonical,
        "evidence_text": potential.evidence_text,
        "confidence": potential.confidence,
        "coordinate_approximate": True,
        "pdf_x": potential.pdf_x,
        "pdf_y": potential.pdf_y,
        "requires_further_inspection": potential.requires_further_inspection,
        "origin": "visual_discovery",
    }
    return DiscoveredCandidate(
        category=canonical,
        canonical_category=canonical,
        severity=sev,
        confidence=conf,
        title_is=title,
        summary_is=summary,
        detail_is=detail,
        reviewer_action_is=reviewer_action,
        uncertainty_is=uncertainty,
        source_identifier=source_identifier,
        source_page_uid=source_page_uid,
        target_identifiers=targets,
        target_page_uids=target_page_uids or [],
        comparison=comparison,
        fingerprint=fp,
        duplicate_of_finding_id=dup,
        duplicate_group_key=(
            consolidation_key_override
            or stable_hash("vgroup", canonical, norm_identifier(source_identifier or source_page_uid))
        ),
    )


def _title_for(canonical: str, raw_category: str) -> str:
    return {
        CAT_MARKER_TARGET: "Sjónrænt: sama merki vísar á fleiri en eina markteikningu",
        CAT_SECTION_DETAIL: "Sjónrænt: ósamræmi í snið-/deilimerkingum",
        CAT_UNRESOLVED: "Sjónrænt: tilvísun sem ekki er staðfest",
        CAT_DUPLICATE: "Sjónrænt: endurtekið auðkenni",
        CAT_RELATIONSHIP: "Sjónrænt: brostin eða misvísandi tenging",
        CAT_NUMBERING: "Sjónrænt: ósamræmi í númerum/tilvísunum",
        "conflicting_dimension": "Sjónrænt: mögulega misvísandi málsetning",
        "conflicting_technical_note": "Sjónrænt: mögulega misvísandi tækniskýring",
        "inconsistent_representation": "Sjónrænt: ólík framsetning sama byggingarhluta",
    }.get(canonical, f"Sjónrænt: mögulegt ósamræmi ({raw_category})")


__all__ = [
    "CATEGORY_MAP",
    "CONCRETE_CATEGORIES",
    "DiscoveredCandidate",
    "Qualification",
    "build_phase3_dedupe_index",
    "find_duplicate",
    "fingerprint_for",
    "build_candidate",
    "qualify_potential",
    "consolidate_key",
    "marker_target_conflict_categories",
    "page_marker_target_map",
    "repeated_marker_conflict_refuted",
]
