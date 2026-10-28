"""Section/detail marker and drawing-reference extraction.

Everything here is derived from positioned text: no vision, no AI, no guessing.
A reference is always stored, even when it cannot be interpreted confidently.
Marker labels are only attached to a reference when the geometry supports it
(a larger marker glyph directly above a standalone drawing number).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence

from .constants import (
    MARKER_DETAIL,
    MARKER_SECTION,
    MARKER_UNKNOWN,
    REF_BODY,
    REF_CALLOUT,
    REF_NOTE,
    REF_TITLE_BLOCK,
)
from .drawing_identity import DrawingIdentity
from .profiles import (
    CollectionIdentityHints,
    ExtractionProfile,
    find_identifier_candidates,
    in_concrete_grade,
    norm_identifier,
)
from .textgroups import SpanRef, TextRun, in_bbox

# A short sheet number in body text is admitted only with an explicit drawing
# reference cue (or collection membership / a callout marker). This keeps room
# labels and detail callouts from becoming drawing references by shape alone.
_REFERENCE_CUE_RE = re.compile(
    r"\b(?:see|refer|reference|ref\.?|drawing|dwg|sheet|sj[áa]|teikning|vísa|visa)\b",
    re.IGNORECASE,
)


@dataclass
class Anchor:
    role: str
    span: SpanRef


@dataclass
class Marker:
    marker_kind: str
    marker_label: str
    raw_text: str
    x0: float
    y0: float
    x1: float
    y1: float
    method: str
    confidence: float
    anchors: list[Anchor] = field(default_factory=list)
    source_reference: bool = False


@dataclass
class Reference:
    reference_type: str
    raw_identifier: str
    normalized_identifier: str
    x0: float
    y0: float
    x1: float
    y1: float
    context_text: str
    method: str
    confidence: float
    is_self_reference: bool
    marker_index: int | None
    anchors: list[Anchor] = field(default_factory=list)
    # Additive Stage 3 provenance: native | fused | ocr.
    evidence_origin: str = "native"
    ocr_confidence: float | None = None


def _union(bboxes: Sequence[tuple[float, float, float, float]]):
    return (
        min(b[0] for b in bboxes),
        min(b[1] for b in bboxes),
        max(b[2] for b in bboxes),
        max(b[3] for b in bboxes),
    )


def _standalone(run: TextRun, start: int, end: int) -> bool:
    remainder = (run.text[:start] + run.text[end:]).strip().strip(".,;:()[]")
    return remainder == ""


def _glyph_kind(text: str, profile: ExtractionProfile) -> str | None:
    upper = text.upper()
    for g in profile.section_glyphs:
        if g.upper() in upper:
            return MARKER_SECTION
    for g in profile.detail_glyphs:
        if g.upper() in upper:
            return MARKER_DETAIL
    return None


def _in_border(run: TextRun, page_width: float, page_height: float, margin: float) -> bool:
    """True when a run sits in the sheet border/margin (grid bubbles, frames)."""
    if margin <= 0:
        return False
    return (
        run.x0 < margin
        or run.y0 < margin
        or run.x1 > page_width - margin
        or run.y1 > page_height - margin
    )


def _find_marker_above(
    target: tuple[float, float, float, float],
    target_size: float | None,
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    exclude: set[tuple[int, int, int]],
    page_width: float,
    page_height: float,
) -> TextRun | None:
    tx0, ty0, tx1, ty1 = target
    best: tuple[float, TextRun] | None = None
    for run in runs:
        if run.members and run.members[0].address in exclude:
            continue
        if _in_border(run, page_width, page_height, profile.border_margin_pt):
            continue
        if run.size is None or target_size is None:
            continue
        if run.size < target_size + profile.marker_min_size_delta:
            continue
        if run.size > 30:  # implausible marker height
            continue
        text = run.text.strip()
        if not text or not profile.marker_re.match(text):
            continue
        # A glyph is never the marker identifier (only the number that labels it).
        if _glyph_kind(text, profile):
            continue
        gap = ty0 - run.y1
        if gap < -1.0 or gap > profile.marker_dy:
            continue
        dx = run.x0 - tx0
        if dx < -20.0 or dx > profile.marker_dx:
            continue
        if run.x0 > tx1 + 5.0:
            continue
        score = gap + abs(dx) * 0.01
        if best is None or score < best[0]:
            best = (score, run)
    return best[1] if best else None


def _nearby_glyph_kind(
    target: tuple[float, float, float, float],
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
) -> str | None:
    tx0, ty0, tx1, ty1 = target
    for run in runs:
        kind = _glyph_kind(run.text, profile)
        if not kind:
            continue
        # glyph on the same visual band as the marker (slightly above the target)
        if run.y1 < ty0 - profile.marker_dy * 2.5 or run.y0 > ty1 + profile.marker_dy:
            continue
        if run.x1 < tx0 - 400.0 or run.x0 > tx1 + 400.0:
            continue
        return kind
    return None


def _notes_region(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    tb_region: tuple[float, float, float, float],
    page_width: float,
    page_height: float,
) -> tuple[float, float, float, float] | None:
    """Region occupied by a general-notes block, anchored by its heading.

    The notes column starts at the heading and runs to the title block. Only
    used to *label the context* of a reference; it never changes the target.
    """
    if not profile.notes_glyphs:
        return None
    anchor = None
    for run in runs:
        text = run.text.lower()
        if any(g.lower() in text for g in profile.notes_glyphs):
            if anchor is None or (run.y0, run.x0) < (anchor.y0, anchor.x0):
                anchor = run
    if anchor is None:
        return None
    x0 = max(0.0, anchor.x0 - 15.0)
    y0 = max(0.0, anchor.y0 - 15.0)
    x1 = tb_region[0] if tb_region[0] > x0 else page_width
    y1 = page_height
    return (x0, y0, x1, y1)


def extract_markers_and_references(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    identity: DrawingIdentity,
    page_width: float,
    page_height: float,
    *,
    collection_hints: CollectionIdentityHints | None = None,
    known_identifiers: set[str] | frozenset[str] | None = None,
) -> tuple[list[Reference], list[Marker]]:
    tb_region = identity.titleblock.region
    notes_region = _notes_region(runs, profile, tb_region, page_width, page_height)
    references: list[Reference] = []
    markers: list[Marker] = []
    used_marker_addr: set[tuple[int, int, int]] = set()
    known = {
        norm_identifier(value)
        for value in (known_identifiers or ())
        if norm_identifier(value)
    }

    for run in runs:
        for candidate in find_identifier_candidates(profile, run.text):
            start, end = candidate.start, candidate.end
            value = candidate.value
            if in_concrete_grade(run.text, start, end):
                # ``C30/37-25-XC3`` is a concrete specification, not a sheet
                # reference; the exposure-class suffix is identifier-shaped.
                continue
            spans = run.spans_for_range(start, end)
            if not spans:
                continue
            bbox = _union([(s.x0, s.y0, s.x1, s.y1) for s in spans])
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0

            is_self = norm_identifier(value) == identity.normalized_identifier and identity.normalized_identifier != ""
            marker_index: int | None = None
            origin = str(getattr(run, "evidence_origin", "native") or "native")
            method = (
                "run_regex_ocr"
                if origin == "ocr"
                else ("run_regex_fused" if origin == "fused" else "run_regex")
            )

            if in_bbox(cx, cy, tb_region):
                ref_type = REF_TITLE_BLOCK
                confidence = 1.0
            elif _standalone(run, start, end):
                marker_run = _find_marker_above(
                    bbox, run.size, runs, profile, used_marker_addr, page_width, page_height
                )
                if marker_run is not None:
                    ref_type = REF_CALLOUT
                    confidence = 0.85
                    kind = _nearby_glyph_kind(bbox, runs, profile) or MARKER_UNKNOWN
                    marker = Marker(
                        marker_kind=kind,
                        marker_label=marker_run.text.strip(),
                        raw_text=marker_run.text.strip(),
                        x0=marker_run.x0,
                        y0=marker_run.y0,
                        x1=marker_run.x1,
                        y1=marker_run.y1,
                        method="callout_marker_above",
                        confidence=0.8,
                        anchors=[Anchor("marker", s) for s in marker_run.members],
                        source_reference=True,
                    )
                    markers.append(marker)
                    marker_index = len(markers) - 1
                    for s in marker_run.members:
                        used_marker_addr.add(s.address)
                elif notes_region is not None and in_bbox(cx, cy, notes_region):
                    ref_type = REF_NOTE
                    confidence = 0.65
                else:
                    ref_type = REF_BODY
                    confidence = 0.5
            else:
                ref_type = REF_NOTE
                confidence = 0.7

            # Short identifiers need positive context. A title-block occurrence
            # is contextual by construction; a callout marker is positive
            # geometry; body/note text needs a collection match or a drawing
            # reference cue. Shape alone is never enough.
            if candidate.short and ref_type != REF_TITLE_BLOCK:
                collection_support = bool(
                    collection_hints and collection_hints.supports(value)
                ) or (candidate.normalized in known)
                cue = bool(_REFERENCE_CUE_RE.search(run.text))
                if not (
                    collection_support
                    or cue
                    or ref_type == REF_CALLOUT
                ):
                    continue

            anchors = [Anchor("target", s) for s in spans]
            references.append(
                Reference(
                    reference_type=ref_type,
                    raw_identifier=value,
                    normalized_identifier=norm_identifier(value),
                    x0=bbox[0],
                    y0=bbox[1],
                    x1=bbox[2],
                    y1=bbox[3],
                    context_text=run.text.strip()[:200],
                    method=method,
                    confidence=confidence,
                    is_self_reference=is_self,
                    marker_index=marker_index,
                    anchors=anchors,
                    evidence_origin=getattr(run, "evidence_origin", "native"),
                    ocr_confidence=getattr(run, "ocr_confidence", None),
                )
            )

    # Local section/detail markers (views located on the current drawing) that
    # have no cross-sheet drawing-number target. Only produced when a
    # section/detail glyph gives positive evidence.
    for glyph_run in runs:
        kind = _glyph_kind(glyph_run.text, profile)
        if not kind:
            continue
        if _in_border(glyph_run, page_width, page_height, profile.border_margin_pt):
            continue
        best: tuple[float, TextRun] | None = None
        for run in runs:
            if run.members and run.members[0].address in used_marker_addr:
                continue
            if _in_border(run, page_width, page_height, profile.border_margin_pt):
                continue
            if run.size is None or glyph_run.size is None:
                continue
            if abs(run.size - glyph_run.size) > 3.0:
                continue
            text = run.text.strip()
            if not text or not profile.marker_re.match(text):
                continue
            if _glyph_kind(text, profile):
                continue
            same_band = abs(run.cy - glyph_run.cy) <= profile.baseline_tol_pt + 3.0
            if same_band:
                # The identifier sits immediately to the left of the glyph.
                gap = glyph_run.x0 - run.x1
                if gap < -5.0 or gap > 60.0:
                    continue
                score = gap
            else:
                dy = run.y0 - glyph_run.y1
                if not (-2.0 <= dy <= 25.0):
                    continue
                if run.x1 < glyph_run.x0 - 20.0 or run.x0 > glyph_run.x1 + 20.0:
                    continue
                score = 100.0 + dy
            if best is None or score < best[0]:
                best = (score, run)
        if best is None:
            continue
        marker_run = best[1]
        markers.append(
            Marker(
                marker_kind=kind,
                marker_label=marker_run.text.strip(),
                raw_text=marker_run.text.strip(),
                x0=marker_run.x0,
                y0=marker_run.y0,
                x1=marker_run.x1,
                y1=marker_run.y1,
                method="local_glyph_marker",
                confidence=0.6,
                anchors=[Anchor("marker", s) for s in marker_run.members]
                + [Anchor("glyph", s) for s in glyph_run.members],
                source_reference=False,
            )
        )
        for s in marker_run.members:
            used_marker_addr.add(s.address)

    return references, markers
