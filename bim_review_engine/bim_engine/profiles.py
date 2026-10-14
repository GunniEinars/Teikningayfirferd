"""Configurable, data-driven extraction profiles for drawing intelligence.

Phase 2 must stay a *general-purpose* engineering-drawing engine, so all
project-specific knowledge (drawing-number grammar, title-block labels, marker
vocabulary) lives in data here rather than being hard-coded into the algorithms.

A profile is selected per run. ``auto`` picks the first profile whose
title-block labels are actually observed on the page; otherwise the generic
profile is used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Mapping, Sequence

from .constants import INDEX_RULE_VERSION

# ---------------------------------------------------------------------------
# Identifier handling (profile-independent helpers)
# ---------------------------------------------------------------------------


def norm_identifier(value: str | None) -> str:
    """Case/space-insensitive canonical form used for matching.

    Only safe, reversible normalisation is performed: whitespace is collapsed
    and removed inside the token, and case is folded. No digits or separators
    are ever invented or dropped, so ``1-00`` can never be confused with
    ``1-50`` or with a revision code.
    """
    if not value:
        return ""
    return re.sub(r"\s+", "", value).upper()


def identifier_parts(value: str | None) -> tuple[str, ...]:
    """Split a drawing identifier into its ``-``-separated components."""
    if not value:
        return ()
    return tuple(p for p in norm_identifier(value).split("-") if p != "")


# ---------------------------------------------------------------------------
# Profile definition
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExtractionProfile:
    name: str
    # Regex with a named group ``id`` matching a full drawing identifier.
    drawing_number_pattern: str
    # Regex matching a marker/callout identifier token (a section/detail id).
    marker_pattern: str
    # Labels for title-block fields, with the anchor text variants observed.
    titleblock_labels: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Glyphs that, adjacent to a marker, prove a section / detail view.
    section_glyphs: tuple[str, ...] = ()
    detail_glyphs: tuple[str, ...] = ()
    # Headings that mark a general-notes region (case-insensitive substring).
    notes_glyphs: tuple[str, ...] = ()
    scale_pattern: str = r"\b1\s*:\s*\d{1,4}\b"
    # Fallback title-block region as fractions of the page (used only when no
    # label anchors were found). (x_frac, y_frac) = start of the strip.
    titleblock_fallback_x_frac: float = 0.80
    titleblock_fallback_y_frac: float = 0.55
    # Value slot tolerances for label->value association (PDF points).
    label_value_dx: float = 80.0
    label_value_dy: float = 60.0
    # Spatial tolerances for marker/target and callout grouping.
    marker_dx: float = 175.0
    marker_dy: float = 32.0
    marker_min_size_delta: float = 1.0
    # Markers are never drawn inside the sheet border/grid margin.
    border_margin_pt: float = 60.0
    line_merge_gap_pt: float = 2.5
    baseline_tol_pt: float = 3.0
    rule_version: str = INDEX_RULE_VERSION

    @property
    def drawing_re(self) -> re.Pattern[str]:
        return re.compile(self.drawing_number_pattern)

    @property
    def marker_re(self) -> re.Pattern[str]:
        return re.compile(self.marker_pattern)

    @property
    def scale_re(self) -> re.Pattern[str]:
        return re.compile(self.scale_pattern)


# Icelandic / Tekla Structures title-block profile observed in the current
# collection. Kept fully data-driven so a new project only needs a new profile.
TEKLA_IS = ExtractionProfile(
    name="tekla_is",
    # e.g. 77031-TC-902-20000-1-00-A41  and  77031-TC-902-20100-3-001
    drawing_number_pattern=(
        r"(?<![0-9A-Za-z\-])"
        r"(?P<id>[0-9]{5}-[A-Z]{2}-[0-9]{3}-[0-9]{5}(?:-[A-Z0-9]{1,6}){1,4})"
        r"(?![0-9A-Za-z\-])"
    ),
    marker_pattern=r"^(?:SNI[ÐD]|DEILI|DEIL|SECT(?:ION)?|DETAIL|ELEV(?:ATION)?|S?[A-Z]?\d{1,3}(?:-\d{1,3})?)$",
    titleblock_labels={
        "drawing_number": ("Nr. teikningar:", "Nr. teikningar", "Drawing number:"),
        "drawing_type": ("Tegund teikningar:", "Tegund teikningar", "Drawing type:"),
        "company": ("Fyrirtæki:", "Company:"),
        "discipline": ("Fagsvið/AD:", "Fagsvið", "Discipline:"),
        "scale": ("Mælikvarði@A1:", "Mælikvarði", "Scale:"),
        "milestone": ("Tímamót:", "Milestone:"),
        "status": ("Staða:", "Status:"),
        "project_stage": ("Verkefnastig:", "Project stage:"),
        "project_number": ("Verknúmer:", "Project number:"),
        "land_number": ("Landnúmer:", "Land number:"),
        "place_ref": ("Staðgreinir:", "Location ref:"),
        "project": ("Verkefni:", "Project:"),
        "designer": ("Hönnuður:", "Designer:"),
        "checked_by": ("Skoðað af:", "Checked by:"),
        "approved_by": ("Samþykkt af:", "Approved by:"),
        "drawn_by": ("Teiknað af:", "Drawn by:"),
        "issue": ("Útgáfa:", "Issue:"),
    },
    section_glyphs=("SNIÐ", "SNID", "SNI\u00d0", "SECTION", "SECT"),
    detail_glyphs=("DEILI", "DEIL", "DETAIL"),
    notes_glyphs=("skýringar", "skýring", "skyr", "general note", "notes:"),
    scale_pattern=r"\b1\s*:\s*\d{1,4}\b",
)

# Generic fallback: any >=4 dash-separated alphanumeric groups, validated in
# code by requiring at least one 5-digit group. Deliberately conservative.
DEFAULT = ExtractionProfile(
    name="default",
    drawing_number_pattern=r"(?<![0-9A-Za-z\-])(?P<id>[A-Z0-9]{2,8}(?:-[A-Z0-9]{1,8}){3,8})(?![0-9A-Za-z\-])",
    marker_pattern=r"^(?:S?[A-Z]?\d{1,3}(?:[-.]\d{1,3})?)$",
    titleblock_labels={},
    section_glyphs=(),
    detail_glyphs=(),
)

PROFILES: dict[str, ExtractionProfile] = {
    TEKLA_IS.name: TEKLA_IS,
    DEFAULT.name: DEFAULT,
}


def get_profile(name: str | None) -> ExtractionProfile:
    if not name or name == "auto":
        return TEKLA_IS
    profile = PROFILES.get(name)
    if profile is None:
        raise KeyError(f"Unknown extraction profile: {name}")
    return profile


def detect_profile(label_texts: Sequence[str]) -> str:
    """Choose a profile name from the label vocabulary actually present."""
    observed = {re.sub(r"\s+", "", t).lower() for t in label_texts}
    best_name = DEFAULT.name
    best_hits = 0
    for profile in PROFILES.values():
        if not profile.titleblock_labels:
            continue
        variants = {
            re.sub(r"\s+", "", v).lower()
            for vs in profile.titleblock_labels.values()
            for v in vs
        }
        hits = len(observed & variants)
        if hits > best_hits:
            best_hits = hits
            best_name = profile.name
    return best_name if best_hits else DEFAULT.name


def validate_identifier(profile: ExtractionProfile, value: str) -> bool:
    """Profile-level structural validation of a candidate identifier.

    The generic profile requires at least one 5-digit component so ordinary
    hyphenated text is not mistaken for a drawing number.
    """
    parts = identifier_parts(value)
    if len(parts) < 4:
        return False
    if profile.name == DEFAULT.name:
        return any(p.isdigit() and len(p) >= 5 for p in parts)
    return True


def find_identifiers(profile: ExtractionProfile, text: str) -> list[tuple[int, int, str]]:
    """Return ``(start, end, identifier)`` matches in ``text``.

    Matching happens on reconstructed text, but the character offsets let the
    caller map a match back to the exact member spans that produced it, so no
    source evidence is lost when an identifier spans several PDF spans.
    """
    out: list[tuple[int, int, str]] = []
    for m in profile.drawing_re.finditer(text or ""):
        value = m.group("id")
        if validate_identifier(profile, value):
            out.append((m.start("id"), m.end("id"), value))
    return out
