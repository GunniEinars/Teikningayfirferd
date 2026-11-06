"""Drawing identity extraction: filename patterns and title-block content.

Two independent sources are extracted and *both* preserved. If they disagree the
competing values and their evidence are stored; nothing is silently preferred.
Labels are read from a shared multilingual lexicon, and an unlabeled structured
title block is eligible for spatial candidate extraction.

Stage 2 semantics:

* raw identifier observations and admitted identities are separate;
* every candidate carries raw text, page identity, bbox, grammar, parsed parts,
  normalisation steps, evidence origin, score and any rejection reason;
* short identifiers require contextual evidence (title-block field, filename
  correlation or collection membership) before they can become a sheet identity;
* all title-block region hypotheses are retained, not just the selected one.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, replace
from typing import Mapping, Sequence

from .constants import (
    IDENT_AGREE,
    IDENT_DISAGREE,
    IDENT_FILENAME_ONLY,
    IDENT_NONE,
    IDENT_TITLEBLOCK_ONLY,
)
from .profiles import (
    CollectionIdentityHints,
    ExtractionProfile,
    IdentifierCandidate,
    filename_candidates,
    find_identifier_candidates,
    in_concrete_grade,
    norm_identifier,
    norm_label,
    normalize_for_matching,
    titleblock_label_lookup,
)
from .textgroups import (
    SpanRef,
    TextRun,
    native_text_reliability,
    oriented_bounds,
    orientation_key,
    text_reliability,
)
from .titleblock import (
    RegionHypothesis,
    discover_titleblock_hypotheses,
    label_key,
    region_contains,
    select_region,
)


@dataclass
class FieldValue:
    key: str
    value: str
    lines: list[str]
    label_text: str | None
    x0: float
    y0: float
    x1: float
    y1: float
    method: str
    confidence: float
    anchors: list[tuple[str, SpanRef]] = field(default_factory=list)
    raw_text: str | None = None
    evidence: dict = field(default_factory=dict)


@dataclass
class TitleBlock:
    region: tuple[float, float, float, float]
    fields: dict[str, FieldValue] = field(default_factory=dict)
    methods: dict[str, str] = field(default_factory=dict)
    hypotheses: list[dict] = field(default_factory=list)
    spatial_candidates: list[dict] = field(default_factory=list)
    # The exact spatial hypothesis selected into fields["drawing_number"]. The
    # identity must reuse this winner rather than re-ranking the pool.
    selected_spatial: dict | None = None
    rejected_candidates: list[dict] = field(default_factory=list)
    ambiguity: str | None = None
    # Every field observation, including duplicates for the same key. The
    # selected ``fields`` mapping keeps the best one; this list lets identity
    # assembly resolve competing observations against filename/collection
    # evidence instead of silently discarding them.
    field_observations: list[FieldValue] = field(default_factory=list)


@dataclass
class DrawingIdentity:
    page_uid: str
    rel_path: str
    filename_identifier: str | None
    titleblock_identifier: str | None
    full_identifier: str | None
    normalized_identifier: str
    identifier_source: str
    agreement: str
    drawing_title: str | None
    drawing_type: str | None
    drawing_category: str | None
    discipline: str | None
    revision_issue: str | None
    scale: str | None
    confidence: float
    method: str
    evidence: dict
    titleblock: TitleBlock
    # Stage 2 additive fields. Defaults keep older constructors/tests valid.
    project: str | None = None
    project_number: str | None = None
    date: str | None = None
    profile_name: str = "default"
    profile_selection: str = "general"
    ambiguity: str | None = None
    identifier_hypotheses: list[dict] = field(default_factory=list)
    rejected_candidates: list[dict] = field(default_factory=list)
    source_sha256: str | None = None
    page_index: int | None = None
    # Additive GENERALIZATION-3 authority classification. The persisted string
    # is one of native_printed | ocr_supported | filename_suggestion |
    # ambiguous | unresolved.
    identifier_authority: str = "unresolved"
    identifier_authority_reason: str | None = None


# ---------------------------------------------------------------------------
# Filename source
# ---------------------------------------------------------------------------


def filename_identifier(rel_path: str, profile: ExtractionProfile) -> str | None:
    """Extract the strongest drawing identifier from a file name (stem).

    Profile-specific conventions remain available. The adaptive grammar also
    recognises short (``A-101``) and long structured identifiers, but only when
    the token dominates the stem; a random substring in a descriptive filename
    is not promoted to an identity.
    """
    candidates = filename_candidates(rel_path, profile)
    return candidates[0].value if candidates else None


# ---------------------------------------------------------------------------
# Title-block field association (direction-aware)
# ---------------------------------------------------------------------------


def _lookup(profile: ExtractionProfile) -> dict[str, str]:
    return titleblock_label_lookup(profile)


def _run_is_label(run: TextRun, lookup: dict[str, str]) -> str | None:
    return label_key(run.text.strip(), lookup)


def _field_label_reliability(run: TextRun) -> dict:
    """Whether the label itself is trustworthy evidence for its field.

    A native label with replacement/control characters or an unexpected script
    can still be matched by a wildcard, but it must not outrank a clean OCR label
    for the same field. OCR labels are allowed to carry OCR damage because the
    bounded wildcard lookup and OCR confidence govern them.
    """

    origin = str(getattr(run, "evidence_origin", "native") or "native")
    if origin in ("ocr", "fused"):
        return {
            "reliable": True,
            "origin": origin,
            "reason": "ocr_label_wildcard_eligible",
            "bad_chars": 0,
        }
    report = text_reliability(run.text)
    return {
        "reliable": bool(report["reliable"]),
        "origin": origin,
        "reason": str(report["reason"]),
        "bad_chars": int(report["bad_chars"]),
        "non_latin_letters": int(report["non_latin_letters"]),
        "lexical_ratio": float(report["lexical_ratio"]),
    }


def _same_orientation(a: TextRun, b: TextRun) -> bool:
    return orientation_key(a.direction_x, a.direction_y) == orientation_key(
        b.direction_x, b.direction_y
    )


def _label_field(
    label_run: TextRun,
    key: str,
    runs: Sequence[TextRun],
    label_runs: Sequence[tuple[TextRun, str]],
    lookup: dict[str, str],
    profile: ExtractionProfile,
    *,
    start_tolerance: float | None = None,
    require_center_below: bool = False,
) -> FieldValue | None:
    """Associate value runs with one label in the label's reading frame."""
    if tuple(profile.label_value_slots) != ("below",):
        return _label_field_profiled(
            label_run, key, runs, label_runs, lookup, profile
        )
    orientation = orientation_key(label_run.direction_x, label_run.direction_y)
    lu0, lu1, ld0, ld1 = oriented_bounds(
        (label_run.x0, label_run.y0, label_run.x1, label_run.y1), orientation
    )
    # The next label in the same column terminates the value slot.
    next_d: float | None = None
    for other, _other_key in label_runs:
        if other is label_run or not _same_orientation(label_run, other):
            continue
        ou0, _ou1, od0, _od1 = oriented_bounds(
            (other.x0, other.y0, other.x1, other.y1), orientation
        )
        if abs(ou0 - lu0) <= profile.label_value_dx and od0 > ld1:
            if next_d is None or od0 < next_d:
                next_d = od0
    lower = (next_d - 1.0) if next_d is not None else (ld1 + profile.label_value_dy)
    # The next label on the same visual row bounds the value along reading.
    right_bound: float | None = None
    for other, _other_key in label_runs:
        if other is label_run or not _same_orientation(label_run, other):
            continue
        _ou0, _ou1, od0, od1 = oriented_bounds(
            (other.x0, other.y0, other.x1, other.y1), orientation
        )
        other_dc = (od0 + od1) / 2.0
        label_dc = (ld0 + ld1) / 2.0
        if abs(other_dc - label_dc) <= profile.baseline_tol_pt + 2.0:
            other_u0, _other_u1, _a, _b = oriented_bounds(
                (other.x0, other.y0, other.x1, other.y1), orientation
            )
            if other_u0 > lu1:
                if right_bound is None or other_u0 < right_bound:
                    right_bound = other_u0
    if right_bound is None:
        right_bound = lu0 + profile.label_value_dx

    candidates: list[TextRun] = []
    # OCR line boxes include ascender/descender pixels and commonly overlap the
    # label box by a couple of points. Native PDF boxes are tighter. Allow a
    # small OCR-only tolerance; the value must still start below the label's
    # reading-frame top and before the next label's slot.
    row_overlap_tolerance = (
        start_tolerance
        if start_tolerance is not None
        else (
            6.0
            if str(getattr(label_run, "evidence_origin", "native"))
            in ("ocr", "fused")
            else 2.0
        )
    )
    label_dc = (ld0 + ld1) / 2.0
    for run in runs:
        if run is label_run or not _same_orientation(label_run, run):
            continue
        if _run_is_label(run, lookup):
            continue
        ou0, _ou1, od0, od1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        if od0 < ld1 - row_overlap_tolerance or od0 > lower:
            continue
        if require_center_below and ((od0 + od1) / 2.0) <= label_dc:
            continue
        if ou0 < lu0 - 5.0 or ou0 >= right_bound:
            continue
        candidates.append(run)
    if not candidates:
        return None

    def row_key(run: TextRun):
        return oriented_bounds((run.x0, run.y0, run.x1, run.y1), orientation)

    candidates.sort(key=lambda run: row_key(run)[0])
    rows: list[list[TextRun]] = []
    row_centres: list[float] = []
    for run in candidates:
        u0, _u1, d0, d1 = row_key(run)
        dc = (d0 + d1) / 2.0
        if rows and abs(dc - row_centres[-1]) <= profile.baseline_tol_pt + 2.0:
            rows[-1].append(run)
        else:
            rows.append([run])
            row_centres.append(dc)
    lines: list[str] = []
    for row in rows:
        ordered = sorted(row, key=lambda run: row_key(run)[0])
        line = " ".join(run.text.strip() for run in ordered).strip()
        if line:
            lines.append(line)
    if not lines:
        return None
    x0 = min(run.x0 for run in candidates)
    y0 = min(run.y0 for run in candidates)
    x1 = max(run.x1 for run in candidates)
    y1 = max(run.y1 for run in candidates)
    anchors: list[tuple[str, SpanRef]] = [("label", s) for s in label_run.members]
    for run in candidates:
        anchors.extend(("value", s) for s in run.members)
    origins = {getattr(run, "evidence_origin", "native") for run in (label_run, *candidates)}
    if origins == {"ocr"}:
        evidence_origin = "ocr"
    elif "ocr" in origins:
        evidence_origin = "fused"
    else:
        evidence_origin = "native"
    ocr_confidences = [
        run.ocr_confidence
        for run in (label_run, *candidates)
        if getattr(run, "ocr_confidence", None) is not None
    ]
    mean_ocr = (
        sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else None
    )
    confidence = 0.9
    if evidence_origin == "ocr":
        confidence = min(0.80, 0.55 + (mean_ocr or 0.0) * 0.30)
    elif evidence_origin == "fused":
        confidence = 0.9
    label_reliability = _field_label_reliability(label_run)
    return FieldValue(
        key=key,
        value=" | ".join(lines),
        lines=lines,
        label_text=label_run.text.strip(),
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        method="titleblock_label_slot",
        confidence=round(confidence, 3),
        anchors=anchors,
        raw_text=" | ".join(lines),
        evidence={
            "orientation": orientation,
            "label_bounds": [round(v, 2) for v in (lu0, lu1, ld0, ld1)],
            "value_run_count": len(candidates),
            "value_slot": "below",
            "evidence_origin": evidence_origin,
            "ocr_confidence": mean_ocr,
            "label_text_reliable": bool(label_reliability["reliable"]),
            "label_text_quality": label_reliability,
        },
    )


def _label_field_above(
    label_run: TextRun,
    key: str,
    runs: Sequence[TextRun],
    label_runs: Sequence[tuple[TextRun, str]],
    lookup: dict[str, str],
    profile: ExtractionProfile,
    *,
    start_tolerance: float | None = None,
) -> FieldValue | None:
    """Associate a value printed immediately above the label.

    This is the mirror of the historical ``below`` slot. It exists because a
    rotated or vertically stacked OCR title block can place the drawing number
    on the other side of its label; the whole field must be evaluated in the
    label's reading frame instead of assuming a page-bottom layout.
    """

    orientation = orientation_key(label_run.direction_x, label_run.direction_y)
    lu0, lu1, ld0, ld1 = oriented_bounds(
        (label_run.x0, label_run.y0, label_run.x1, label_run.y1), orientation
    )
    prev_d: float | None = None
    for other, _other_key in label_runs:
        if other is label_run or not _same_orientation(label_run, other):
            continue
        ou0, _ou1, od0, od1 = oriented_bounds(
            (other.x0, other.y0, other.x1, other.y1), orientation
        )
        if abs(ou0 - lu0) <= profile.label_value_dx and od1 < ld0:
            if prev_d is None or od1 > prev_d:
                prev_d = od1
    upper = (prev_d + 1.0) if prev_d is not None else (ld0 - profile.label_value_dy)
    right_bound: float | None = None
    for other, _other_key in label_runs:
        if other is label_run or not _same_orientation(label_run, other):
            continue
        _ou0, _ou1, od0, od1 = oriented_bounds(
            (other.x0, other.y0, other.x1, other.y1), orientation
        )
        label_dc = (ld0 + ld1) / 2.0
        if abs((od0 + od1) / 2.0 - label_dc) <= profile.baseline_tol_pt + 2.0:
            other_u0, _other_u1, _a, _b = oriented_bounds(
                (other.x0, other.y0, other.x1, other.y1), orientation
            )
            if other_u0 > lu1:
                if right_bound is None or other_u0 < right_bound:
                    right_bound = other_u0
    if right_bound is None:
        right_bound = lu0 + profile.label_value_dx

    tolerance = (
        start_tolerance
        if start_tolerance is not None
        else (
            6.0
            if str(getattr(label_run, "evidence_origin", "native"))
            in ("ocr", "fused")
            else 2.0
        )
    )
    candidates: list[TextRun] = []
    for run in runs:
        if run is label_run or not _same_orientation(label_run, run):
            continue
        if _run_is_label(run, lookup):
            continue
        ou0, _ou1, od0, od1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        if od1 > ld0 + tolerance or od0 < upper:
            continue
        if ou0 < lu0 - 5.0 or ou0 >= right_bound:
            continue
        candidates.append(run)
    if not candidates:
        return None

    def row_key(run: TextRun):
        return oriented_bounds((run.x0, run.y0, run.x1, run.y1), orientation)

    candidates.sort(key=lambda run: row_key(run)[0])
    rows: list[list[TextRun]] = []
    row_centres: list[float] = []
    for run in candidates:
        _u0, _u1, d0, d1 = row_key(run)
        dc = (d0 + d1) / 2.0
        if rows and abs(dc - row_centres[-1]) <= profile.baseline_tol_pt + 2.0:
            rows[-1].append(run)
        else:
            rows.append([run])
            row_centres.append(dc)
    lines: list[str] = []
    for row in rows:
        ordered = sorted(row, key=lambda run: row_key(run)[0])
        line = " ".join(run.text.strip() for run in ordered).strip()
        if line:
            lines.append(line)
    if not lines:
        return None
    x0 = min(run.x0 for run in candidates)
    y0 = min(run.y0 for run in candidates)
    x1 = max(run.x1 for run in candidates)
    y1 = max(run.y1 for run in candidates)
    anchors: list[tuple[str, SpanRef]] = [("label", s) for s in label_run.members]
    for run in candidates:
        anchors.extend(("value", s) for s in run.members)
    origins = {getattr(run, "evidence_origin", "native") for run in (label_run, *candidates)}
    if origins == {"ocr"}:
        evidence_origin = "ocr"
    elif "ocr" in origins:
        evidence_origin = "fused"
    else:
        evidence_origin = "native"
    ocr_confidences = [
        run.ocr_confidence
        for run in (label_run, *candidates)
        if getattr(run, "ocr_confidence", None) is not None
    ]
    mean_ocr = (
        sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else None
    )
    confidence = 0.9
    if evidence_origin == "ocr":
        confidence = min(0.80, 0.55 + (mean_ocr or 0.0) * 0.30)
    elif evidence_origin == "fused":
        confidence = 0.9
    label_reliability = _field_label_reliability(label_run)
    return FieldValue(
        key=key,
        value=" | ".join(lines),
        lines=lines,
        label_text=label_run.text.strip(),
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        method="titleblock_label_slot",
        confidence=round(confidence, 3),
        anchors=anchors,
        raw_text=" | ".join(lines),
        evidence={
            "orientation": orientation,
            "label_bounds": [round(v, 2) for v in (lu0, lu1, ld0, ld1)],
            "value_run_count": len(candidates),
            "value_slot": "above",
            "evidence_origin": evidence_origin,
            "ocr_confidence": mean_ocr,
            "label_text_reliable": bool(label_reliability["reliable"]),
            "label_text_quality": label_reliability,
        },
    )


def _label_field_profiled(
    label_run: TextRun,
    key: str,
    runs: Sequence[TextRun],
    label_runs: Sequence[tuple[TextRun, str]],
    lookup: dict[str, str],
    profile: ExtractionProfile,
) -> FieldValue | None:
    """Profile-declared value slots (inline-right / newest-row-above).

    The historical ``below`` slot stays byte-for-byte in :func:`_label_field`.
    This path is used only by profiles that explicitly declare a different
    layout, so a general-purpose page is never reinterpreted.
    """
    orientation = orientation_key(label_run.direction_x, label_run.direction_y)
    lu0, lu1, ld0, ld1 = oriented_bounds(
        (label_run.x0, label_run.y0, label_run.x1, label_run.y1), orientation
    )
    label_dc = (ld0 + ld1) / 2.0
    slots = tuple(profile.label_value_slots)

    # The next label on the same visual row bounds an inline value column.
    next_u0: float | None = None
    for other, _other_key in label_runs:
        if other is label_run or not _same_orientation(label_run, other):
            continue
        ou0, _ou1, od0, od1 = oriented_bounds(
            (other.x0, other.y0, other.x1, other.y1), orientation
        )
        if abs((od0 + od1) / 2.0 - label_dc) <= profile.baseline_tol_pt + 2.0:
            if ou0 > lu1 and (next_u0 is None or ou0 < next_u0):
                next_u0 = ou0
    column_end = (
        next_u0 - 20.0 if next_u0 is not None else (lu0 + profile.label_value_dx)
    )

    def usable(run: TextRun) -> bool:
        return (
            run is not label_run
            and _same_orientation(label_run, run)
            and not _run_is_label(run, lookup)
        )

    candidates: list[TextRun] = []
    mode = None
    if "inline_right" in slots:
        # Same visual row, immediately after the label, before the next label.
        inline = []
        for run in runs:
            if not usable(run):
                continue
            ou0, _ou1, od0, od1 = oriented_bounds(
                (run.x0, run.y0, run.x1, run.y1), orientation
            )
            if abs((od0 + od1) / 2.0 - label_dc) > profile.baseline_tol_pt + 2.0:
                continue
            if ou0 < lu1 - 2.0 or ou0 >= column_end:
                continue
            inline.append(run)
        if inline:
            candidates = inline
            mode = "inline_right"
    if not candidates and "inline_left" in slots:
        # A rotated reading frame can place the value immediately before the
        # label on the same visual row. This is the mirror of inline_right.
        column_start = lu0 - profile.label_value_dx
        inline_left: list[TextRun] = []
        for run in runs:
            if not usable(run):
                continue
            ou0, ou1, od0, od1 = oriented_bounds(
                (run.x0, run.y0, run.x1, run.y1), orientation
            )
            if abs((od0 + od1) / 2.0 - label_dc) > profile.baseline_tol_pt + 2.0:
                continue
            if ou1 > lu0 + 2.0 or ou1 < column_start:
                continue
            inline_left.append(run)
        if inline_left:
            candidates = inline_left
            mode = "inline_left"
    if not candidates and "above_top" in slots:
        # Revision histories place the newest issue in the topmost row above
        # the label row. Collect the label's column and keep only its top row.
        column_start = lu0 - 30.0
        above: list[TextRun] = []
        for run in runs:
            if not usable(run):
                continue
            ou0, ou1, od0, od1 = oriented_bounds(
                (run.x0, run.y0, run.x1, run.y1), orientation
            )
            if od1 > ld0 + 1.0 or od0 < ld0 - profile.label_value_dy:
                continue
            centre = (ou0 + ou1) / 2.0
            if centre < column_start or centre >= column_end:
                continue
            above.append(run)
        if above:
            rows: dict[float, list[TextRun]] = {}
            for run in above:
                _u0, _u1, rd0, rd1 = oriented_bounds(
                    (run.x0, run.y0, run.x1, run.y1), orientation
                )
                rc = (rd0 + rd1) / 2.0
                key_row = None
                for existing in rows:
                    if abs(rc - existing) <= profile.baseline_tol_pt + 2.0:
                        key_row = existing
                        break
                rows.setdefault(key_row if key_row is not None else rc, []).append(run)
            top_row = min(rows, key=lambda value: value)
            candidates = rows[top_row]
            mode = "above_top"
    if not candidates:
        return None

    def row_key(run: TextRun):
        return oriented_bounds((run.x0, run.y0, run.x1, run.y1), orientation)

    lines: list[str] = []
    rows: list[list[TextRun]] = []
    row_centres: list[float] = []
    for run in sorted(candidates, key=lambda r: row_key(r)[0]):
        _u0, _u1, d0, d1 = row_key(run)
        dc = (d0 + d1) / 2.0
        if rows and abs(dc - row_centres[-1]) <= profile.baseline_tol_pt + 2.0:
            rows[-1].append(run)
        else:
            rows.append([run])
            row_centres.append(dc)
    for row in rows:
        ordered = sorted(row, key=lambda run: row_key(run)[0])
        line = " ".join(run.text.strip() for run in ordered).strip()
        if line:
            lines.append(line)
    if not lines:
        return None
    x0 = min(run.x0 for run in candidates)
    y0 = min(run.y0 for run in candidates)
    x1 = max(run.x1 for run in candidates)
    y1 = max(run.y1 for run in candidates)
    anchors: list[tuple[str, SpanRef]] = [("label", s) for s in label_run.members]
    for run in candidates:
        anchors.extend(("value", s) for s in run.members)
    origins = {getattr(run, "evidence_origin", "native") for run in (label_run, *candidates)}
    if origins == {"ocr"}:
        evidence_origin = "ocr"
    elif "ocr" in origins:
        evidence_origin = "fused"
    else:
        evidence_origin = "native"
    ocr_confidences = [
        run.ocr_confidence
        for run in (label_run, *candidates)
        if getattr(run, "ocr_confidence", None) is not None
    ]
    mean_ocr = sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else None
    confidence = 0.9
    if evidence_origin == "ocr":
        confidence = min(0.80, 0.55 + (mean_ocr or 0.0) * 0.30)
    elif evidence_origin == "fused":
        confidence = 0.9
    label_reliability = _field_label_reliability(label_run)
    return FieldValue(
        key=key,
        value=" | ".join(lines),
        lines=lines,
        label_text=label_run.text.strip(),
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        method=f"titleblock_label_slot_{mode}",
        confidence=round(confidence, 3),
        anchors=anchors,
        raw_text=" | ".join(lines),
        evidence={
            "orientation": orientation,
            "label_bounds": [round(v, 2) for v in (lu0, lu1, ld0, ld1)],
            "value_run_count": len(candidates),
            "value_slot": mode,
            "evidence_origin": evidence_origin,
            "ocr_confidence": mean_ocr,
            "label_text_reliable": bool(label_reliability["reliable"]),
            "label_text_quality": label_reliability,
        },
    )


_FIELD_DATE_RE = re.compile(
    r"^(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})$"
)
_FIELD_ISSUE_RE = re.compile(r"^(?:REV\.?|R)?\s*[A-Z0-9]{1,3}$", re.IGNORECASE)
_FIELD_PROJECT_NO_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{1,15}$")
_FIELD_KENNITALA_RE = re.compile(r"^\d{6}-\d{4}$")
# Words that legitimately occur inside an identifier cell (units, sheet sizes,
# field abbreviations). Everything else of three or more letters is prose.
_NON_PROSE_TOKENS = {
    "REV",
    "NR",
    "NO",
    "DWG",
    "DRG",
    "SHEET",
    "DRAWING",
    "TEIKNING",
    "VERK",
    "DAG",
    "DAGS",
    "KVAR",
    "MAE",
    "MAL",
    "UTG",
    "BLA",
    "SID",
    "PP",
    "DN",
}


def _line_is_prose(line: str) -> bool:
    long_words = []
    for token in (line or "").split():
        cleaned = token.strip(".,;:()[]{}\"'")
        if not cleaned:
            continue
        # A token that carries a digit or an identifier separator is a
        # code/number, not a prose word (``PRJ-2026-STR-DWG-1042``).
        if any(ch.isdigit() for ch in cleaned) or any(
            sep in cleaned for sep in "-._/"
        ):
            continue
        if not cleaned.isalpha():
            continue
        if len(cleaned) >= 3 and cleaned.upper() not in _NON_PROSE_TOKENS:
            long_words.append(cleaned)
    return len(long_words) >= 2


def _line_starts_with_known_label(line: str, lookup: dict[str, str]) -> bool:
    tokens = (line or "").split()
    for count in (1, 2, 3, 4):
        if count > len(tokens):
            break
        if norm_label(" ".join(tokens[:count])) in lookup:
            return True
    return False


def _field_value_contains_prose(
    field_value: FieldValue, profile: ExtractionProfile | None = None
) -> bool:
    """True when the value is prose or a title, not an identifier cell.

    A value slot can swallow the next cell when its label is missing from the
    lexicon. If the first non-empty line is prose, the slot is title/revision
    text. If the value starts with an identifier but a later prose line begins
    with a *recognised* label, that later cell is the boundary and the
    identifier is valid. Otherwise the prose belongs to the same cell and the
    whole observation is refused.
    """
    lookup = titleblock_label_lookup(profile) if profile is not None else {}
    seen_value = False
    for line in field_value.lines:
        if not (line or "").strip():
            continue
        if _line_is_prose(line):
            if seen_value and lookup and _line_starts_with_known_label(line, lookup):
                return False
            return True
        seen_value = True
    return False


def _field_value_has_identifier(
    field_value: FieldValue, profile: ExtractionProfile
) -> bool:
    """True when a field's value is itself an identifier-shaped token.

    Used only to disambiguate the bare ``Teikning``/``Drawing`` label. A prose
    title never becomes a drawing number merely because the label is ambiguous.
    """
    if _field_value_contains_prose(field_value, profile):
        return False
    for line in field_value.lines:
        stripped = line.strip()
        if not stripped:
            continue
        normalized_line = norm_identifier(stripped)
        for candidate in find_identifier_candidates(
            profile, stripped, include_field_grammars=True
        ):
            if candidate.normalized == normalized_line:
                return True
            if (
                (candidate.end - candidate.start) / max(len(stripped), 1) >= 0.5
                and len(stripped.split()) <= 3
            ):
                return True
    return False


def _field_value_fits(
    key: str, field_value: FieldValue | None, profile: ExtractionProfile
) -> bool:
    """Whether a candidate value slot has the expected shape for ``key``.

    This is deliberately permissive. It is used only to decide whether the
    historical ``below`` slot should be *replaced* by an inline slot; a value
    that already fits is never reinterpreted. Unknown fields always fit.
    """
    if field_value is None:
        return False
    text = " ".join(line for line in field_value.lines if line.strip()).strip()
    if not text:
        return False
    if key == "drawing_label":
        # The ambiguous label is resolved after association; never move its
        # value slot based on a guessed meaning.
        return True
    if key == "drawing_number":
        return _field_value_has_identifier(field_value, profile)
    if key in ("date", "date_drawn"):
        return bool(_FIELD_DATE_RE.match(norm_identifier(text)))
    if key == "scale":
        return bool(profile.scale_re.search(text))
    if key in ("issue", "issue_number", "revision_issue", "revision"):
        return bool(_FIELD_ISSUE_RE.match(text.strip()))
    if key in ("project_number", "project_no"):
        normalized = norm_identifier(text)
        if _FIELD_KENNITALA_RE.match(normalized):
            # A company/legal identifier is not a project number.
            return False
        return bool(_FIELD_PROJECT_NO_RE.match(normalized))
    return True


def _label_field_page_frame(
    label_run: TextRun,
    key: str,
    runs: Sequence[TextRun],
    label_runs: Sequence[tuple[TextRun, str]],
    lookup: dict[str, str],
    profile: ExtractionProfile,
    *,
    side: str,
) -> FieldValue | None:
    """Associate the next page-frame row for an upside-down title block.

    A scanned title block can be printed upside down (OCR reading orientation
    180). Its cells still form an ordinary page-frame grid, but the text-frame
    ``above``/``below`` axes are reversed. For the drawing-number field only,
    this bounded fallback looks at the row immediately below/above in page
    coordinates and requires the value column to be centred under/over the
    label. Rotated (90/270) title blocks keep the reading-frame model.
    """

    if key != "drawing_number":
        return None
    lx0, ly0, lx1, ly1 = (
        float(label_run.x0),
        float(label_run.y0),
        float(label_run.x1),
        float(label_run.y1),
    )
    label_width = max(1.0, lx1 - lx0)
    label_height = max(1.0, ly1 - ly0)
    max_gap = max(profile.label_value_dy, label_height * 2.0)
    candidates: list[TextRun] = []
    for run in runs:
        if run is label_run or _run_is_label(run, lookup):
            continue
        rx0, ry0, rx1, ry1 = (
            float(run.x0),
            float(run.y0),
            float(run.x1),
            float(run.y1),
        )
        centre_x = (rx0 + rx1) / 2.0
        if abs(centre_x - (lx0 + lx1) / 2.0) > label_width * 0.75:
            continue
        if side == "below":
            gap = ry0 - ly1
        else:
            gap = ly0 - ry1
        if gap < -2.0 or gap > max_gap:
            continue
        candidates.append(run)
    if not candidates:
        return None

    # Keep the nearest page-frame row; a neighbouring cell in the same row is
    # deliberately outside the column test above.
    def row_gap(run: TextRun) -> float:
        if side == "below":
            return max(0.0, float(run.y0) - ly1)
        return max(0.0, ly0 - float(run.y1))

    nearest = min(row_gap(run) for run in candidates)
    row = [run for run in candidates if row_gap(run) <= nearest + 2.0]
    row.sort(key=lambda run: run.x0)
    line = " ".join(run.text.strip() for run in row).strip()
    if not line:
        return None
    x0 = min(run.x0 for run in row)
    y0 = min(run.y0 for run in row)
    x1 = max(run.x1 for run in row)
    y1 = max(run.y1 for run in row)
    anchors: list[tuple[str, SpanRef]] = [("label", s) for s in label_run.members]
    for run in row:
        anchors.extend(("value", s) for s in run.members)
    origins = {
        getattr(run, "evidence_origin", "native")
        for run in (label_run, *row)
    }
    if origins == {"ocr"}:
        evidence_origin = "ocr"
    elif "ocr" in origins:
        evidence_origin = "fused"
    else:
        evidence_origin = "native"
    ocr_confidences = [
        run.ocr_confidence
        for run in (label_run, *row)
        if getattr(run, "ocr_confidence", None) is not None
    ]
    mean_ocr = (
        sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else None
    )
    confidence = 0.9
    if evidence_origin == "ocr":
        confidence = min(0.80, 0.55 + (mean_ocr or 0.0) * 0.30)
    label_reliability = _field_label_reliability(label_run)
    return FieldValue(
        key=key,
        value=line,
        lines=[line],
        label_text=label_run.text.strip(),
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        method="titleblock_label_slot",
        confidence=round(confidence, 3),
        anchors=anchors,
        raw_text=line,
        evidence={
            "orientation": orientation_key(
                label_run.direction_x, label_run.direction_y
            ),
            "value_slot": f"page_frame_{side}",
            "page_frame_fallback": True,
            "value_run_count": len(row),
            "evidence_origin": evidence_origin,
            "ocr_confidence": mean_ocr,
            "label_text_reliable": bool(label_reliability["reliable"]),
            "label_text_quality": label_reliability,
        },
    )


def _narrow_identifier_field(
    field_value: FieldValue | None,
    key: str,
    profile: ExtractionProfile,
) -> FieldValue | None:
    """Keep the identifier-bearing row of a slot that swallowed a neighbour.

    A rotated title-block column can contain the drawing number together with a
    title or a second cell. The value slot is still useful evidence, but the
    identity parser must not reject the whole slot merely because a prose line
    was included. Only a row that is itself an admitted field identifier is kept.
    """

    if field_value is None or key != "drawing_number":
        return field_value
    if not _field_value_contains_prose(field_value, profile):
        return field_value
    fitting: list[tuple[int, str]] = []
    for line in field_value.lines:
        stripped = line.strip()
        if not stripped or _line_is_prose(stripped):
            continue
        candidates = find_identifier_candidates(
            profile, stripped, include_field_grammars=True
        )
        if not candidates:
            continue
        fitting.append(
            (
                max(len(candidate.normalized) for candidate in candidates),
                stripped,
            )
        )
    if not fitting:
        return field_value
    _length, line = max(fitting, key=lambda item: (item[0], item[1]))
    narrowed = replace(
        field_value,
        value=line,
        lines=[line],
        raw_text=line,
        evidence={
            **(field_value.evidence or {}),
            "narrowed_identifier_row": True,
            "original_value_slot": field_value.value,
            "original_value_slot_lines": list(field_value.lines),
        },
    )
    return narrowed


def _label_field_adaptive(
    label_run: TextRun,
    key: str,
    runs: Sequence[TextRun],
    label_runs: Sequence[tuple[TextRun, str]],
    lookup: dict[str, str],
    profile: ExtractionProfile,
) -> FieldValue | None:
    """Associate a value using the layout observed on the page.

    The historical ``below`` slot is tried first. Only when its value does not
    fit the field's expected shape is the same-row ``inline_right`` slot
    considered. Profiles that declare their own slots are never reinterpreted.
    """
    primary = _label_field(label_run, key, runs, label_runs, lookup, profile)
    if tuple(profile.label_value_slots) != ("below",):
        return primary
    primary = _narrow_identifier_field(primary, key, profile)
    if primary is not None and _field_value_fits(key, primary, profile):
        return primary

    # Tight title blocks often place the value baseline so close to the label
    # that their boxes overlap by a few points. Re-run the below slot with a
    # bounded overlap and require the value's centre to be below the label's
    # centre, so a same-row neighbour is never captured.
    orientation = orientation_key(label_run.direction_x, label_run.direction_y)
    _lu0, _lu1, ld0, ld1 = oriented_bounds(
        (label_run.x0, label_run.y0, label_run.x1, label_run.y1), orientation
    )
    overlap_tolerance = max(4.0, (ld1 - ld0) * 0.5)
    overlap = _label_field(
        label_run,
        key,
        runs,
        label_runs,
        lookup,
        profile,
        start_tolerance=overlap_tolerance,
        require_center_below=True,
    )
    overlap = _narrow_identifier_field(overlap, key, profile)
    if overlap is not None and _field_value_fits(key, overlap, profile):
        overlap.evidence["value_slot"] = "below_overlap"
        overlap.evidence["adaptive_slot_fallback"] = True
        overlap.evidence["rejected_primary_value"] = (
            None if primary is None else primary.value
        )
        return overlap

    # A rotated/vertical title block may place the value on the other side of
    # the label. Try the mirrored slot before changing the reading row.
    above = _label_field_above(
        label_run,
        key,
        runs,
        label_runs,
        lookup,
        profile,
        start_tolerance=overlap_tolerance,
    )
    above = _narrow_identifier_field(above, key, profile)
    if above is not None and _field_value_fits(key, above, profile):
        above.evidence["adaptive_slot_fallback"] = True
        above.evidence["rejected_primary_value"] = (
            None if primary is None else primary.value
        )
        return above

    # Upside-down scanned title blocks reverse the text-frame row axis. Use the
    # page-frame row for the drawing-number field only.
    if orientation_key(label_run.direction_x, label_run.direction_y) == 180:
        for side in ("below", "above"):
            page_row = _label_field_page_frame(
                label_run,
                key,
                runs,
                label_runs,
                lookup,
                profile,
                side=side,
            )
            page_row = _narrow_identifier_field(page_row, key, profile)
            if page_row is not None and _field_value_fits(key, page_row, profile):
                page_row.evidence["adaptive_slot_fallback"] = True
                page_row.evidence["rejected_primary_value"] = (
                    None if primary is None else primary.value
                )
                return page_row

    inline_profile = replace(profile, label_value_slots=("inline_right",))
    inline = _label_field_profiled(
        label_run, key, runs, label_runs, lookup, inline_profile
    )
    inline = _narrow_identifier_field(inline, key, profile)
    if inline is not None and _field_value_fits(key, inline, profile):
        inline.evidence["adaptive_slot_fallback"] = True
        inline.evidence["rejected_primary_value"] = (
            None if primary is None else primary.value
        )
        return inline

    inline_left_profile = replace(profile, label_value_slots=("inline_left",))
    inline_left = _label_field_profiled(
        label_run, key, runs, label_runs, lookup, inline_left_profile
    )
    inline_left = _narrow_identifier_field(inline_left, key, profile)
    if inline_left is not None and _field_value_fits(key, inline_left, profile):
        inline_left.evidence["adaptive_slot_fallback"] = True
        inline_left.evidence["rejected_primary_value"] = (
            None if primary is None else primary.value
        )
        return inline_left
    return primary


# ---------------------------------------------------------------------------
# Candidate scoring / admission
# ---------------------------------------------------------------------------

def _standalone(run: TextRun, candidate: IdentifierCandidate) -> bool:
    remainder = (
        run.text[: candidate.start] + run.text[candidate.end :]
    ).strip().strip(".,;:()[]{}")
    if remainder == "":
        return True
    # A title-block value commonly carries its issue/revision on the same OCR
    # or text line: ``C50.101 A``. That suffix does not make the identifier a
    # reference embedded in prose. This tolerance is limited to OCR/fused
    # evidence: native drawing stamps (``C50.090 A``) elsewhere in the sheet
    # must not compete with the labelled title-block identity.
    origin = str(getattr(run, "evidence_origin", "native") or "native")
    return origin in ("ocr", "fused") and bool(
        re.fullmatch(r"[A-Z]{1,2}|[0-9]{1,2}", remainder.upper())
    )


def _near_detail_glyph(
    run: TextRun, runs: Sequence[TextRun], profile: ExtractionProfile
) -> bool:
    glyphs = tuple(g.upper() for g in profile.section_glyphs + profile.detail_glyphs)
    if not glyphs:
        return False
    for other in runs:
        if other is run:
            continue
        if abs(other.cx - run.cx) > 180.0 or abs(other.cy - run.cy) > 90.0:
            continue
        text = other.text.upper()
        if any(glyph in text for glyph in glyphs):
            return True
    return False


def _score_candidate(
    run: TextRun,
    candidate: IdentifierCandidate,
    *,
    region_kind: str,
    filename_hint: str | None,
    collection_hints: CollectionIdentityHints | None,
    profile: ExtractionProfile,
    runs: Sequence[TextRun],
    page_width: float,
    page_height: float,
) -> tuple[float, bool, str | None, dict]:
    """Score one candidate and decide whether it is admissible.

    Returns ``(score, admitted, rejection_reason, evidence)``.
    """
    base = {
        "tekla": 0.62,
        "structured": 0.55,
        "dotted": 0.40,
        "short": 0.28,
        "prefixed_pair": 0.26,
        "numeric_pair": 0.24,
        "numeric_dotted": 0.24,
        "numeric_single": 0.20,
        "compact_sheet": 0.20,
    }.get(candidate.grammar, 0.30)
    standalone = _standalone(run, candidate)
    score = base
    if standalone:
        score += 0.15
    score += 0.30 if region_kind == "labeled" else 0.22
    # Weak spatial prior: the sheet number generally sits in the lower-right
    # part of the title block, but this never decides admission on its own.
    score += 0.10 * (run.x1 / max(page_width, 1.0))
    score += 0.06 * (run.y1 / max(page_height, 1.0))
    collection_support = bool(collection_hints and collection_hints.supports(candidate.value))
    filename_support = bool(
        filename_hint
        and norm_identifier(filename_hint) == candidate.normalized
    )
    if collection_support:
        score += 0.30
    if filename_support:
        score += 0.45
    if _near_detail_glyph(run, runs, profile):
        score -= 0.25
    if not standalone:
        score -= 0.20
    evidence_origin = str(getattr(run, "evidence_origin", "native") or "native")
    if evidence_origin == "ocr":
        # OCR confidence alone must not be stronger than the same native
        # observation. Context and geometry still decide admission.
        score -= 0.05
    reason: str | None = None
    if in_concrete_grade(run.text, candidate.start, candidate.end):
        reason = "concrete strength/exposure class, not a drawing identifier"
    if reason is None and not standalone and not filename_support:
        # A sheet number embedded in a note ("sjá teikningu C50.101") is a
        # reference, not the page's own title-block identity. It must never
        # compete with a labelled drawing-number value.
        reason = "identifier is embedded in surrounding text, not a standalone title-block value"
    if candidate.short:
        if not (collection_support or filename_support or region_kind == "labeled"):
            reason = (
                "short identifier without a title-block field, filename "
                "correlation or collection membership"
            )
    if reason is None and score < 0.55:
        reason = "insufficient contextual evidence"
    admitted = reason is None
    evidence = {
        "grammar": candidate.grammar,
        "standalone": standalone,
        "region_kind": region_kind,
        "collection_support": collection_support,
        "filename_support": filename_support,
        "near_detail_glyph": _near_detail_glyph(run, runs, profile),
        "evidence_origin": evidence_origin,
        "ocr_confidence": getattr(run, "ocr_confidence", None),
        "score": round(score, 3),
    }
    return (round(score, 3), admitted, reason, evidence)


def _candidate_hypothesis(
    run: TextRun,
    candidate: IdentifierCandidate,
    *,
    source: str,
    method: str,
    score: float,
    admitted: bool,
    rejection_reason: str | None,
    evidence: dict,
    page_uid: str,
    source_sha256: str | None,
    page_index: int | None,
    label_text: str | None = None,
) -> dict:
    return {
        "raw_text": candidate.raw_value or candidate.value,
        "value": candidate.value,
        "normalized": candidate.normalized,
        "page_uid": page_uid,
        "page_index": page_index,
        "source_sha256": source_sha256,
        "bbox": [round(run.x0, 2), round(run.y0, 2), round(run.x1, 2), round(run.y1, 2)],
        "source": source,
        "method": method,
        "label_text": label_text,
        "grammar": candidate.grammar,
        "parts": list(candidate.parts),
        "revision_suffix": candidate.revision_suffix,
        "normalization": ["case_folded", "whitespace_removed"],
        "score": round(score, 3),
        "admitted": admitted,
        "rejection_reason": rejection_reason,
        "evidence_origin": getattr(run, "evidence_origin", "native"),
        "ocr_confidence": getattr(run, "ocr_confidence", None),
        "evidence": evidence,
        "anchors": [
            {
                "block_no": span.block_no,
                "line_no": span.line_no,
                "span_no": span.span_no,
                "text": span.text,
            }
            for span in run.members
        ],
    }


# A secondary sheet/drawing code printed in the same title-block cell as the
# authoritative drawing number (e.g. EFLA ``02_2_23_01`` beside ``101481``).
# This is evidence for set-level reconciliation only; it never becomes the
# drawing identity.
_SECONDARY_CODE_RE = re.compile(
    r"(?<![A-Z0-9_])(?P<code>[A-Z0-9]{1,4}(?:_[A-Z0-9]{1,4}){2,})(?![A-Z0-9_])",
    re.IGNORECASE,
)


def _secondary_sheet_codes(
    field: FieldValue, drawing_number_normalized: str
) -> list[dict]:
    codes: list[dict] = []
    seen: set[str] = set()
    for line in field.lines:
        for match in _SECONDARY_CODE_RE.finditer(line or ""):
            raw = match.group("code")
            normalized = norm_identifier(raw)
            if not normalized or normalized == drawing_number_normalized:
                continue
            if not (6 <= len(normalized) <= 32):
                continue
            if sum(ch.isdigit() for ch in normalized) < 2:
                continue
            if normalized in seen:
                continue
            seen.add(normalized)
            codes.append(
                {
                    "value": raw,
                    "normalized": normalized,
                    "source": "drawing_number_field",
                    "field_key": field.key,
                    "label_text": field.label_text,
                    "bbox": [
                        round(field.x0, 2),
                        round(field.y0, 2),
                        round(field.x1, 2),
                        round(field.y1, 2),
                    ],
                    "authority": "secondary_unlabelled_not_identity",
                }
            )
    return codes


def _field_candidates(
    field: FieldValue,
    profile: ExtractionProfile,
) -> list[tuple[IdentifierCandidate, SpanRef | None]]:
    if _field_value_contains_prose(field, profile):
        # A drawing-number label that swallowed a title, revision note or path
        # must not contribute an identifier embedded in that prose. The field
        # remains recorded as an observation with its original text.
        return []
    lookup = titleblock_label_lookup(profile)
    out: list[tuple[IdentifierCandidate, SpanRef | None]] = []
    seen_value = False
    for line in field.lines:
        if _line_is_prose(line):
            # A prose line is either an unrelated neighbour (skip it) or the
            # start of the next labelled cell (stop; later values belong to
            # that cell, not to the drawing-number field).
            if seen_value and _line_starts_with_known_label(line, lookup):
                break
            continue
        seen_value = True
        # This function is reached only for a recognised drawing-number label
        # field. Field context is what makes the ambiguous numeric/compact
        # grammars admissible; filename and spatial discovery never see them.
        for candidate in find_identifier_candidates(
            profile, line, include_field_grammars=True
        ):
            values = [
                member
                for role, member in field.anchors
                if role == "value"
            ]
            # Exact member text wins. This matters when one candidate is a
            # substring of another (``1031-…`` inside ``21031-…``); a substring
            # match must not borrow the other value's native origin.
            exact = [
                member
                for member in values
                if member.text.strip().casefold()
                == candidate.value.strip().casefold()
            ]
            if exact:
                span = sorted(
                    exact,
                    key=lambda member: (
                        0
                        if str(
                            getattr(member, "evidence_origin", "native")
                            or "native"
                        )
                        != "ocr"
                        else 1
                    ),
                )[0]
            else:
                containing = [
                    member for member in values if candidate.value in member.text
                ]
                span = (
                    min(
                        containing,
                        key=lambda member: (
                            len(member.text),
                            0
                            if str(
                                getattr(member, "evidence_origin", "native")
                                or "native"
                            )
                            != "ocr"
                            else 1,
                        ),
                    )
                    if containing
                    else None
                )
            out.append((candidate, span))
    return out


_SPATIAL_REVISION_RE = re.compile(
    r"^(?:REV(?:ISION)?\.?\s*)(?P<value>[A-Z0-9]{1,3})$", re.IGNORECASE
)
_SPATIAL_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}[./]\d{2}[./]\d{4})\b"
)


def _spatial_pattern_fields(
    runs: Sequence[TextRun],
    region: RegionHypothesis,
    profile: ExtractionProfile,
) -> dict[str, FieldValue]:
    """Unlabeled structural patterns that remain trustworthy without a label.

    Only an explicit ``REV x`` token, a scale ratio and a date-shaped token are
    admitted. Arbitrary text is never assigned a semantic field.
    """
    out: dict[str, FieldValue] = {}
    for run in runs:
        if not region_contains(region.region, run.cx, run.cy):
            continue
        text = run.text.strip()
        if not text:
            continue
        match_text = normalize_for_matching(text)
        span_anchors = [("value", span) for span in run.members]
        if "issue" not in out:
            match = _SPATIAL_REVISION_RE.match(match_text)
            if match:
                out["issue"] = FieldValue(
                    key="issue",
                    value=match.group("value"),
                    lines=[match.group("value")],
                    label_text=match.group(0)[: match.start("value")].strip() or None,
                    x0=run.x0,
                    y0=run.y0,
                    x1=run.x1,
                    y1=run.y1,
                    method="titleblock_spatial_pattern",
                    confidence=0.65,
                    anchors=span_anchors,
                    raw_text=text,
                    evidence={
                        "pattern": "explicit_revision_token",
                        # Persisted per-field evidence authority. Without this a
                        # downstream consumer could not tell a native structural
                        # revision token from one supplied only by OCR.
                        "evidence_origin": str(
                            getattr(run, "evidence_origin", "native") or "native"
                        ),
                    },
                )
        if "scale" not in out:
            scale = profile.scale_re.search(match_text)
            if scale:
                out["scale"] = FieldValue(
                    key="scale",
                    value=scale.group(0),
                    lines=[scale.group(0)],
                    label_text=None,
                    x0=run.x0,
                    y0=run.y0,
                    x1=run.x1,
                    y1=run.y1,
                    method="titleblock_spatial_pattern",
                    confidence=0.6,
                    anchors=span_anchors,
                    raw_text=text,
                    evidence={
                        "pattern": "scale_ratio",
                        "evidence_origin": str(
                            getattr(run, "evidence_origin", "native") or "native"
                        ),
                    },
                )
        if "date" not in out:
            date = _SPATIAL_DATE_RE.search(match_text)
            if date:
                out["date"] = FieldValue(
                    key="date",
                    value=date.group(0),
                    lines=[date.group(0)],
                    label_text=None,
                    x0=run.x0,
                    y0=run.y0,
                    x1=run.x1,
                    y1=run.y1,
                    method="titleblock_spatial_pattern",
                    confidence=0.6,
                    anchors=span_anchors,
                    raw_text=text,
                    evidence={
                        "pattern": "date_shape",
                        "evidence_origin": str(
                            getattr(run, "evidence_origin", "native") or "native"
                        ),
                    },
                )
    return out


def _spatial_identity_field(
    runs: Sequence[TextRun],
    region: RegionHypothesis,
    profile: ExtractionProfile,
    *,
    filename_hint: str | None,
    collection_hints: CollectionIdentityHints | None,
    page_width: float,
    page_height: float,
    page_uid: str,
    source_sha256: str | None,
    page_index: int | None,
    excluded_addresses: set[tuple[int, int, int]] | None = None,
    labeled_drawing_number: bool = False,
) -> tuple[FieldValue | None, list[dict], list[dict], str | None]:
    hypotheses: list[dict] = []
    rejected: list[dict] = []
    admitted: list[dict] = []
    lookup = titleblock_label_lookup(profile)
    excluded = excluded_addresses or set()
    for run in runs:
        if not region_contains(region.region, run.cx, run.cy):
            continue
        if label_key(run.text.strip(), lookup):
            continue
        if any(span.address in excluded for span in run.members):
            # The run is the value of a different labelled field (for example
            # ``Staðgreinir: A-41``). It is observed evidence, but it is not a
            # competing drawing-number candidate.
            continue
        for candidate in find_identifier_candidates(profile, run.text):
            score, ok, reason, evidence = _score_candidate(
                run,
                candidate,
                region_kind=region.kind,
                filename_hint=filename_hint,
                collection_hints=collection_hints,
                profile=profile,
                runs=runs,
                page_width=page_width,
                page_height=page_height,
            )
            if (
                ok
                and labeled_drawing_number
                and str(getattr(run, "evidence_origin", "native") or "native") == "ocr"
            ):
                # A labelled native drawing-number slot is authoritative. An
                # OCR-only value inside the same block is preserved as raw
                # competing observation (for coverage/provenance) but does not
                # become a second admitted identity or a conflict counter.
                ok = False
                reason = (
                    "OCR-only observation inside a labelled title block; "
                    "the native labelled drawing number is authoritative"
                )
            hypothesis = _candidate_hypothesis(
                run,
                candidate,
                source="titleblock_spatial",
                method=f"titleblock_{region.kind}_candidate",
                score=score,
                admitted=ok,
                rejection_reason=reason,
                evidence=evidence,
                page_uid=page_uid,
                source_sha256=source_sha256,
                page_index=page_index,
            )
            hypotheses.append(hypothesis)
            if ok:
                admitted.append(hypothesis)
            else:
                rejected.append(hypothesis)
    if not admitted:
        return (None, hypotheses, rejected, None)
    # A truncated fragment of a complete value is one visual stamp read twice,
    # not a competing identity. Suppress it only when the boxes overlap enough
    # to describe the same token; a complete but different identifier at
    # another position (a genuine conflict) is preserved.
    def _overlap_ratio(a: Sequence[float], b: Sequence[float]) -> float:
        ix = max(0.0, min(float(a[2]), float(b[2])) - max(float(a[0]), float(b[0])))
        iy = max(0.0, min(float(a[3]), float(b[3])) - max(float(a[1]), float(b[1])))
        intersection = ix * iy
        if intersection <= 0.0:
            return 0.0
        smaller = min(
            max(0.0, float(a[2]) - float(a[0]))
            * max(0.0, float(a[3]) - float(a[1])),
            max(0.0, float(b[2]) - float(b[0]))
            * max(0.0, float(b[3]) - float(b[1])),
        )
        return intersection / smaller if smaller > 0 else 0.0

    if len(admitted) > 1:
        complete = list(admitted)
        kept_admitted: list[dict] = []
        for hypothesis in admitted:
            value = hypothesis["normalized"]
            fragment = False
            for other in complete:
                if other is hypothesis:
                    continue
                other_value = other["normalized"]
                if len(other_value) <= len(value):
                    continue
                if not (
                    other_value.startswith(value) or other_value.endswith(value)
                ):
                    continue
                if _overlap_ratio(hypothesis["bbox"], other["bbox"]) >= 0.50:
                    fragment = True
                    break
            if fragment:
                hypothesis["admitted"] = False
                hypothesis["rejection_reason"] = (
                    "truncated fragment of a complete title-block identifier"
                )
                rejected.append(hypothesis)
            else:
                kept_admitted.append(hypothesis)
        admitted = kept_admitted
    if not admitted:
        return (None, hypotheses, rejected, None)
    # Prefer exact filename correlation, then score, then lower-right position.
    admitted.sort(
        key=lambda h: (
            not h["evidence"].get("filename_support"),
            -h["score"],
            -h["bbox"][1],
            h["normalized"],
        )
    )
    best = admitted[0]
    ambiguity = None
    distinct = {h["normalized"] for h in admitted}
    if len(distinct) > 1:
        ambiguity = (
            "multiple competing title-block identifiers: "
            + ", ".join(sorted(distinct))
        )
    span_anchor: list[tuple[str, SpanRef]] = []
    # Reconstruct the exact spans for the selected hypothesis.
    for run in runs:
        if not region_contains(region.region, run.cx, run.cy):
            continue
        if best["raw_text"] in run.text:
            span_anchor.extend(("value", span) for span in run.members)
    confidence = min(0.85, 0.45 + best["score"] * 0.35)
    if best.get("evidence_origin") == "ocr":
        confidence = min(0.78, confidence * 0.90)
    field = FieldValue(
        key="drawing_number",
        value=best.get("value") or best["raw_text"],
        lines=[best.get("value") or best["raw_text"]],
        label_text=None,
        x0=best["bbox"][0],
        y0=best["bbox"][1],
        x1=best["bbox"][2],
        y1=best["bbox"][3],
        method="titleblock_spatial_candidate",
        confidence=round(confidence, 3),
        anchors=span_anchor,
        raw_text=best["raw_text"],
        evidence={
            "selected_hypothesis": best,
            "candidate_count": len(admitted),
            "ambiguity": ambiguity,
            "region": region.to_dict(),
            "evidence_origin": best.get("evidence_origin", "native"),
        },
    )
    return (field, hypotheses, rejected, ambiguity)


def _verkis_normalize_date(
    fields: dict[str, FieldValue],
    observations: list[FieldValue],
) -> None:
    """Keep only the date-shaped token from a merged revision row."""
    field = fields.get("date")
    if field is None:
        return
    match = _SPATIAL_DATE_RE.search(normalize_for_matching(field.value))
    if match is None:
        fields.pop("date", None)
        return
    value = match.group(0)
    field.value = value
    field.lines = [value]
    field.raw_text = value
    field.evidence = dict(field.evidence or {})
    field.evidence["date_token_only"] = True
    for observation in observations:
        if observation is field:
            continue
        if observation.key == "date":
            _match = _SPATIAL_DATE_RE.search(
                normalize_for_matching(observation.value)
            )
            if _match:
                observation.value = _match.group(0)
                observation.lines = [_match.group(0)]
                observation.raw_text = _match.group(0)


def _verkis_label_text(lookup: dict[str, str], key: str) -> str | None:
    return next((label for label, value in lookup.items() if value == key), None)


def _verkis_label_regex(label: str) -> str:
    """Match a label token tolerantly across OCR spacing/punctuation."""
    return r"[\s\W_]*".join(re.escape(character) for character in label)


def _verkis_merged_label_run(
    runs: Sequence[TextRun], lookup: dict[str, str], key: str
) -> TextRun | None:
    """Find an OCR line that merged a known label and its inline value.

    Example real OCR lines are ``VERKFANG 17184`` and
    ``VERKFANG17184TEIKNING``. ``label_key`` deliberately requires the whole
    run to be a label, so these runs are not label runs; the merge is still
    explicit title-block evidence and must not hide the project block.
    """
    label = _verkis_label_text(lookup, key)
    if not label:
        return None
    for run in runs:
        if _run_is_label(run, lookup):
            continue
        text = run.text.strip()
        if not text or len(text) > 80:
            continue
        normalized = norm_label(text)
        if not normalized.startswith(label) or len(normalized) <= len(label):
            continue
        remainder = normalized[len(label) :]
        # A merged label is only credible when the rest of the same token looks
        # like the field value. ``TEIKNINGUM ...`` is prose, not ``TEIKNING``
        # plus a drawing number.
        if not remainder[0].isdigit():
            continue
        return run
    return None


def _verkis_inline_project_number(
    verf: TextRun | None,
    label_box: tuple[float, float, float, float] | None,
    orientation: int,
    runs: Sequence[TextRun],
    lookup: dict[str, str],
) -> tuple[str, TextRun] | None:
    """Read the project number from the label row without guessing.

    OCR frequently merges ``VERKFANG 17184`` into one line, or merges the value
    with the next label (``03076 TEIKNING``). Only a short digit token that is
    textually attached to the project label, or on the same visual row, is
    admitted.
    """
    label = _verkis_label_text(lookup, "project_number")
    if verf is None or not label:
        return None
    label_pattern = re.compile(
        r"(?i)" + _verkis_label_regex(label) + r"[\s\W_]*(\d{2,10})"
    )
    match = label_pattern.search(verf.text)
    if match:
        return match.group(1), verf
    if label_box is None:
        return None
    lu0, lu1, ld0, ld1 = label_box
    label_dc = (ld0 + ld1) / 2.0
    best: tuple[float, str, TextRun] | None = None
    for run in runs:
        if run is verf or not _same_orientation(verf, run):
            continue
        if _run_is_label(run, lookup):
            continue
        if norm_label(run.text).startswith(label):
            continue
        ou0, ou1, od0, od1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        if abs((od0 + od1) / 2.0 - label_dc) > 6.0:
            continue
        value = re.match(r"^\s*(\d{2,10})", run.text)
        if not value:
            continue
        gap = max(0.0, ou0 - lu1) if ou0 >= lu1 else max(0.0, lu0 - ou1)
        if best is None or gap < best[0]:
            best = (gap, value.group(1), run)
    if best is None:
        return None
    return best[1], best[2]


def _collapse_row_runs(runs: Sequence[TextRun]) -> list[TextRun]:
    """Drop OCR tile fragments that duplicate a longer run on the same row."""

    def overlaps(a: TextRun, b: TextRun) -> float:
        overlap = max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))
        return overlap / max(min(a.x1 - a.x0, b.x1 - b.x0), 1.0)

    def fragment_of(short: str, long: str) -> bool:
        if len(short) < 3 or len(long) <= len(short):
            return False
        common = os.path.commonprefix([short, long])
        # OCR tile crops often lose or misread the tail of one word
        # (``VERSI`` for ``VERSLUNAR``). Require most of the short token to
        # agree before treating it as the same visual text.
        return len(common) >= max(3, int(len(short) * 0.75))

    out: list[TextRun] = []
    for run in runs:
        key = norm_label(run.text)
        if not key:
            continue
        duplicate = False
        for other in runs:
            if other is run:
                continue
            other_key = norm_label(other.text)
            if len(other_key) <= len(key):
                continue
            if not (fragment_of(key, other_key) or fragment_of(key[::-1], other_key[::-1])):
                continue
            if overlaps(run, other) >= 0.5:
                duplicate = True
                break
        if not duplicate:
            out.append(run)
    return out


def _verkis_layout_fields(
    label_runs: Sequence[tuple[TextRun, str]],
    runs: Sequence[TextRun],
    lookup: dict[str, str],
    fields: dict[str, FieldValue],
    methods: dict[str, str],
    observations: list[FieldValue],
    *,
    page_width: float,
    page_height: float = 0.0,
) -> None:
    """Read the unlabeled Verkis project/discipline/title block.

    Only invoked for ``titleblock_layout="verkis_standard"``. The block sits in
    one contiguous run of rows directly above the ``VERKFANG … TEIKNING`` row;
    row order is positional evidence, not a guess about arbitrary text. No field
    is produced when the expected contiguous block is not present.

    Native title-block runs take precedence over OCR duplicates. A rotated OCR
    title block can report the opposite reading direction from the native
    drawing; for OCR-only anchors the mirrored row frame is tried without
    changing the underlying observations.
    """

    def origin(run: TextRun) -> str:
        return str(getattr(run, "evidence_origin", "native") or "native")

    def native_first(
        items: Sequence[tuple[TextRun, str]]
    ) -> list[tuple[TextRun, str]]:
        return sorted(
            items,
            key=lambda item: (0 if origin(item[0]) in ("native", "fused") else 1),
        )

    project_labels = native_first(
        [(run, key) for run, key in label_runs if key == "project_number"]
    )
    drawing_labels = native_first(
        [(run, key) for run, key in label_runs if key == "drawing_number"]
    )
    verf = (
        project_labels[0][0]
        if project_labels
        else _verkis_merged_label_run(runs, lookup, "project_number")
    )
    teik = drawing_labels[0][0] if drawing_labels else None
    anchor = teik or verf
    if anchor is None:
        return
    frame_orientation = orientation_key(anchor.direction_x, anchor.direction_y)
    orientations = [frame_orientation]
    if origin(anchor) == "ocr" and frame_orientation in (90, 270):
        mirrored = (frame_orientation + 180) % 360
        if mirrored not in orientations:
            orientations.append(mirrored)
    native_runs = [run for run in runs if origin(run) in ("native", "fused")]

    def build_cluster(
        orientation: int, candidate_runs: Sequence[TextRun]
    ) -> dict | None:
        # The physical rows keep their actual reading direction; only the row
        # coordinate frame can be mirrored for a rotated OCR read.
        frame_labels = [
            (run, key)
            for run, key in label_runs
            if key in ("project_number", "drawing_number")
            and orientation_key(run.direction_x, run.direction_y) == frame_orientation
        ]
        if verf is not None and orientation_key(verf.direction_x, verf.direction_y) == frame_orientation:
            frame_labels.append((verf, "project_number"))
        if teik is not None and orientation_key(teik.direction_x, teik.direction_y) == frame_orientation:
            frame_labels.append((teik, "drawing_number"))
        label_bounds = [
            oriented_bounds((run.x0, run.y0, run.x1, run.y1), orientation)
            for run, _key in frame_labels
        ]
        if not label_bounds:
            return None
        label_u0 = min(b[0] for b in label_bounds)
        label_u1 = max(b[1] for b in label_bounds)
        label_d0 = min(b[2] for b in label_bounds)

        # The current issue sits at the right end of the number row; it is
        # stronger evidence than a revision-column top row.
        number_field = fields.get("drawing_number")
        issue_field: FieldValue | None = None
        if number_field is not None:
            number_run = None
            number_best = None
            for run in candidate_runs:
                if (
                    orientation_key(run.direction_x, run.direction_y)
                    != frame_orientation
                    or _run_is_label(run, lookup)
                ):
                    continue
                if number_field.value not in run.text:
                    continue
                ou0, ou1, od0, od1 = oriented_bounds(
                    (run.x0, run.y0, run.x1, run.y1), orientation
                )
                distance = abs((od0 + od1) / 2.0 - (label_d0 + 8.0))
                if number_best is None or distance < number_best:
                    number_best = distance
                    number_run = (run, ou0, ou1, od0, od1)
            if number_run is not None:
                run, _nu0, nu1, _nd0, nd1 = number_run
                suffix_best = None
                for other in candidate_runs:
                    if other is run or orientation_key(
                        other.direction_x, other.direction_y
                    ) != frame_orientation:
                        continue
                    if _run_is_label(other, lookup):
                        continue
                    _ou0, _ou1, od0, od1 = oriented_bounds(
                        (other.x0, other.y0, other.x1, other.y1), orientation
                    )
                    # Same visual row: vertical ranges must overlap.
                    if od0 > nd1 + 4.0 or od1 < _nd0 - 4.0:
                        continue
                    ou0, _ou1b, _od0, _od1 = oriented_bounds(
                        (other.x0, other.y0, other.x1, other.y1), orientation
                    )
                    if ou0 < nu1 - 2.0 or ou0 > nu1 + 60.0:
                        continue
                    if not re.fullmatch(
                        r"[A-Z0-9]{1,3}", other.text.strip().upper()
                    ):
                        continue
                    if suffix_best is None or ou0 < suffix_best[1]:
                        suffix_best = (other, ou0)
                if suffix_best is not None:
                    suffix_run = suffix_best[0]
                    issue_field = FieldValue(
                        key="issue",
                        value=suffix_run.text.strip().upper(),
                        lines=[suffix_run.text.strip().upper()],
                        label_text="TEIKNING",
                        x0=suffix_run.x0,
                        y0=suffix_run.y0,
                        x1=suffix_run.x1,
                        y1=suffix_run.y1,
                        method="titleblock_issue_suffix",
                        confidence=0.9,
                        anchors=[("value", s) for s in suffix_run.members],
                        raw_text=suffix_run.text.strip(),
                        evidence={
                            "pattern": "issue_suffix_after_drawing_number",
                            "evidence_origin": origin(suffix_run),
                        },
                    )

        # Rows above the revision-label band belong to the revision history.
        revision_keys = {
            "issue_number",
            "date",
            "revision_note",
            "designer",
            "approved_by",
        }
        revision_floor: float | None = None
        for run, key in label_runs:
            if key not in revision_keys or orientation_key(
                run.direction_x, run.direction_y
            ) != frame_orientation:
                continue
            _u0, _u1, _d0, d1 = oriented_bounds(
                (run.x0, run.y0, run.x1, run.y1), orientation
            )
            if revision_floor is None or d1 > revision_floor:
                revision_floor = d1

        candidates: list[tuple[float, float, float, TextRun]] = []
        for run in candidate_runs:
            if orientation_key(
                run.direction_x, run.direction_y
            ) != frame_orientation or _run_is_label(run, lookup):
                continue
            text = run.text.strip()
            # Sheet-zone letters/numbers sit in the border strip, not in the
            # title block. They are single characters near a page edge; the
            # edge can be on either axis for a rotated page.
            if (
                re.fullmatch(r"[A-H]|\d{1,2}", text)
                and (
                    (page_width > 0 and (run.x0 >= page_width - 60.0 or run.x1 <= 60.0))
                    or (page_height > 0 and (run.y0 >= page_height - 60.0 or run.y1 <= 60.0))
                )
            ):
                continue
            ou0, ou1, od0, od1 = oriented_bounds(
                (run.x0, run.y0, run.x1, run.y1), orientation
            )
            if od1 > label_d0 - 4.0 or od0 < label_d0 - 320.0:
                continue
            if revision_floor is not None and od0 <= revision_floor + 2.0:
                continue
            if ou0 < label_u0 - 45.0:
                continue
            candidates.append((od0, od1, ou0, run))
        if not candidates:
            return None
        rows: list[dict] = []
        for od0, od1, ou0, run in sorted(
            candidates, key=lambda item: (item[0], item[2])
        ):
            placed = None
            for row in rows:
                if abs(od0 - row["d0"]) <= 4.0:
                    placed = row
                    break
            if placed is None:
                placed = {"d0": od0, "d1": od1, "runs": []}
                rows.append(placed)
            placed["runs"].append((ou0, run))
            placed["d0"] = min(placed["d0"], od0)
            placed["d1"] = max(placed["d1"], od1)
        rows.sort(key=lambda row: row["d0"])
        cluster: list[dict] = []
        cursor = label_d0
        for row in reversed(rows):
            if cursor - row["d1"] > 60.0:
                break
            cluster.append(row)
            cursor = row["d0"]
        cluster.reverse()
        if len(cluster) < 3:
            return None
        lines: list[str] = []
        boxes: list[tuple[float, float, float, float]] = []
        row_anchors: list[list[tuple[str, SpanRef]]] = []
        for row in cluster:
            ordered = _collapse_row_runs(
                [run for _u, run in sorted(row["runs"], key=lambda item: item[0])]
            )
            text = " ".join(run.text.strip() for run in ordered).strip()
            if not text:
                continue
            lines.append(text)
            boxes.extend((run.x0, run.y0, run.x1, run.y1) for run in ordered)
            row_anchors.append(
                [("value", span) for run in ordered for span in run.members]
            )
        if len(lines) < 3:
            return None
        return {
            "lines": lines,
            "boxes": boxes,
            "row_anchors": row_anchors,
            "issue": issue_field,
            "label_box": (label_u0, label_u1, label_d0, label_d0),
        }

    result = None
    used_orientation = frame_orientation
    for orientation in orientations:
        pools: list[Sequence[TextRun]] = []
        if native_runs:
            pools.append(native_runs)
        pools.append(runs)
        for pool in pools:
            result = build_cluster(orientation, pool)
            if result is not None:
                used_orientation = orientation
                break
        if result is not None:
            break
    if result is None:
        return

    labels = result["lines"]
    boxes = result["boxes"]
    row_anchors = result["row_anchors"]
    project_text = f"{labels[0]} — {labels[1]}" if len(labels) >= 2 else labels[0]
    discipline_text = labels[2]
    title_text = " ".join(labels[3:]) if len(labels) > 3 else None
    x0 = min(box[0] for box in boxes)
    y0 = min(box[1] for box in boxes)
    x1 = max(box[2] for box in boxes)
    y1 = max(box[3] for box in boxes)
    row_origins = {
        str(getattr(span, "evidence_origin", "native") or "native")
        for row in row_anchors
        for _role, span in row
    }
    evidence_origin = "native"
    if "ocr" in row_origins:
        evidence_origin = "ocr"
    elif "fused" in row_origins:
        evidence_origin = "fused"

    if result["issue"] is not None:
        issue = result["issue"]
        observations.append(issue)
        # The inline suffix is authoritative over a revision-column label value
        # for the current issue.
        fields["issue"] = issue
        methods["issue"] = issue.method

    # The project number can still be read from the label row even when a
    # contiguous three-row project block is not available.
    label_box = (
        oriented_bounds((verf.x0, verf.y0, verf.x1, verf.y1), used_orientation)
        if verf is not None
        else None
    )
    inline_project = _verkis_inline_project_number(
        verf, label_box, used_orientation, runs, lookup
    )
    if inline_project is not None:
        value, source_run = inline_project
        current = fields.get("project_number")
        if current is None or current.value.strip() != value:
            project_number_field = FieldValue(
                key="project_number",
                value=value,
                lines=[value],
                label_text=_verkis_label_text(lookup, "project_number"),
                x0=source_run.x0,
                y0=source_run.y0,
                x1=source_run.x1,
                y1=source_run.y1,
                method="verkis_inline_project_number",
                confidence=0.85,
                anchors=[("value", span) for span in source_run.members],
                raw_text=source_run.text.strip(),
                evidence={
                    "layout": "verkis_standard",
                    "pattern": "project_number_on_label_row",
                    "evidence_origin": origin(source_run),
                },
            )
            observations.append(project_number_field)
            fields["project_number"] = project_number_field
            methods["project_number"] = project_number_field.method

    for key, value, anchors in (
        ("project", project_text, row_anchors[0] + row_anchors[1]),
        ("discipline", discipline_text, row_anchors[2]),
        ("drawing_title", title_text, [a for group in row_anchors[3:] for a in group]),
    ):
        if not value:
            continue
        existing = fields.get(key)
        if existing is not None and existing.method != "verkis_block_positional":
            continue
        field_lines = (
            [labels[0], labels[1]]
            if key == "project" and len(labels) >= 2
            else [value]
        )
        field = FieldValue(
            key=key,
            value=value,
            lines=field_lines,
            label_text=None,
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            method="verkis_block_positional",
            confidence=0.75,
            anchors=list(anchors),
            raw_text=value,
            evidence={
                "layout": "verkis_standard",
                "row_index": 0 if key == "project" else (2 if key == "discipline" else 3),
                "row_count": len(labels),
                "evidence_origin": evidence_origin,
            },
        )
        fields[key] = field
        methods[key] = field.method
        observations.append(field)


# ---------------------------------------------------------------------------
# Title block extraction
# ---------------------------------------------------------------------------


def extract_titleblock(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    page_width: float,
    page_height: float,
    *,
    filename_hint: str | None = None,
    collection_hints: CollectionIdentityHints | None = None,
    page_uid: str = "",
    source_sha256: str | None = None,
    page_index: int | None = None,
) -> TitleBlock:
    lookup = _lookup(profile)
    label_runs = [(run, key) for run in runs if (key := _run_is_label(run, lookup))]
    regions = discover_titleblock_hypotheses(
        runs, page_width, page_height, profile, lookup
    )
    selected = select_region(regions, page_width, page_height, profile)

    fields: dict[str, FieldValue] = {}
    methods: dict[str, str] = {}
    field_observations: list[FieldValue] = []
    for label_run, key in label_runs:
        field_value = _label_field_adaptive(
            label_run, key, runs, label_runs, lookup, profile
        )
        if field_value is None:
            continue
        if key == "drawing_label":
            # A bare "Teikning"/"Drawing" label is resolved from the value, not
            # from the label word. An identifier-shaped value is a drawing
            # number; prose is a drawing title. The original label remains in
            # the evidence for review.
            resolved = (
                "drawing_number"
                if _field_value_has_identifier(field_value, profile)
                else "drawing_title"
            )
            field_value.key = resolved
            field_value.evidence["ambiguous_label"] = key
            field_value.evidence["label_disambiguation"] = (
                "identifier_value" if resolved == "drawing_number" else "prose_value"
            )
            key = resolved
        field_observations.append(field_value)
        # Prefer the first/highest-confidence observation for the selected
        # mapping; every observation remains in ``field_observations``. For a
        # drawing number, an observation that actually contains an admitted
        # identifier outranks a higher-confidence legend/notes cell that does
        # not.
        if key in fields:
            existing = fields[key]
            if key == "drawing_number":
                existing_has = bool(_field_candidates(existing, profile))
                candidate_has = bool(_field_candidates(field_value, profile))
                if existing_has and not candidate_has:
                    continue
                if candidate_has and not existing_has:
                    fields[key] = field_value
                    methods[key] = field_value.method
                    continue
            if existing.confidence >= field_value.confidence:
                continue
        fields[key] = field_value
        methods[key] = field_value.method

    filename_id = (
        filename_identifier(filename_hint, profile) if filename_hint else None
    )
    native_supports_filename = bool(filename_id) and any(
        str(getattr(run, "evidence_origin", "native") or "native") == "native"
        and filename_id.upper() in run.text.upper()
        for run in runs
    )
    def _field_has_native_evidence(field_value: FieldValue) -> bool:
        anchor_origins = [
            str(getattr(span, "evidence_origin", "native") or "native")
            for role, span in field_value.anchors
            if role == "value"
        ]
        if anchor_origins:
            return any(origin != "ocr" for origin in anchor_origins)
        return (
            str((field_value.evidence or {}).get("evidence_origin", "native"))
            != "ocr"
        )

    native_drawing_number = any(
        key == "drawing_number" and _field_has_native_evidence(field_value)
        for key, field_value in fields.items()
    )
    excluded_addresses = {
        span.address
        for key, field_value in fields.items()
        if key != "drawing_number"
        for role, span in field_value.anchors
        if role == "value"
    }
    # A labeled region whose drawing-number values are prose is not a title
    # block for identity purposes (typically a revision-history table that
    # repeats document titles). Its spatial runs must not be re-read as a sheet
    # identity after the label evidence has just been refused.
    labelled_number_fields = [
        observation
        for observation in field_observations
        if observation.key == "drawing_number"
        and observation.method.startswith("titleblock_label_slot")
    ]
    clean_labelled_number = False
    for observation in labelled_number_fields:
        if _field_candidates(observation, profile):
            clean_labelled_number = True
            continue
        if _field_value_contains_prose(observation, profile):
            observation.evidence["rejected_as_identity_source"] = "prose_value"
    prose_only_labelled_region = bool(labelled_number_fields) and not clean_labelled_number
    if prose_only_labelled_region:
        spatial_field, spatial_hypotheses, rejected, ambiguity = (
            None,
            [],
            [
                {
                    "value": None,
                    "source": "titleblock_spatial",
                    "reason": "drawing_number_label_value_is_prose",
                }
            ],
            None,
        )
    else:
        spatial_field, spatial_hypotheses, rejected, ambiguity = _spatial_identity_field(
            runs,
            selected,
            profile,
            filename_hint=filename_hint,
            collection_hints=collection_hints,
            page_width=page_width,
            page_height=page_height,
            page_uid=page_uid,
            source_sha256=source_sha256,
            page_index=page_index,
            excluded_addresses=excluded_addresses,
            labeled_drawing_number=(
                native_drawing_number or native_supports_filename
            ),
        )
    if "drawing_number" not in fields and spatial_field is not None:
        fields["drawing_number"] = spatial_field
        methods["drawing_number"] = spatial_field.method
        field_observations.append(spatial_field)
    if selected.kind != "labeled":
        for key, pattern_field in _spatial_pattern_fields(
            runs, selected, profile
        ).items():
            if key in fields:
                continue
            fields[key] = pattern_field
            methods[key] = pattern_field.method
            field_observations.append(pattern_field)
    if profile.titleblock_layout == "verkis_standard":
        _verkis_normalize_date(fields, field_observations)
        _verkis_layout_fields(
            label_runs,
            runs,
            lookup,
            fields,
            methods,
            field_observations,
            page_width=page_width,
            page_height=page_height,
        )

    return TitleBlock(
        region=selected.region,
        fields=fields,
        methods=methods,
        hypotheses=[hypothesis.to_dict() for hypothesis in regions],
        spatial_candidates=spatial_hypotheses,
        selected_spatial=(
            spatial_field.evidence.get("selected_hypothesis")
            if spatial_field is not None
            else None
        ),
        rejected_candidates=rejected,
        ambiguity=ambiguity,
        field_observations=field_observations,
    )


# ---------------------------------------------------------------------------
# Identity assembly
# ---------------------------------------------------------------------------


IDENTITY_AUTHORITY_NATIVE = "native_printed"
IDENTITY_AUTHORITY_OCR = "ocr_supported"
IDENTITY_AUTHORITY_FILENAME = "filename_suggestion"
IDENTITY_AUTHORITY_AMBIGUOUS = "ambiguous"
IDENTITY_AUTHORITY_UNRESOLVED = "unresolved"
IDENTITY_AUTHORITY_CONTRACT_VERSION = "1.0.0"


def _native_reliability_for_region(
    runs: Sequence[TextRun],
    region: tuple[float, float, float, float],
    page_width: float,
    page_height: float,
) -> dict:
    """Native-text reliability inside the selected title-block region.

    A corrupt special glyph elsewhere on a large sheet must not make a clean
    title block look untrustworthy. The region is a sub-rectangle of the page;
    when no native run falls inside it, fall back to the whole page so an empty
    region cannot silently claim reliability.
    """

    # ``select_region`` returns page-point coordinates on the current pipeline;
    # a 0..1 tuple is still accepted for older callers.
    if max(abs(float(v)) for v in region) <= 1.5:
        x0 = float(region[0]) * page_width
        y0 = float(region[1]) * page_height
        x1 = float(region[2]) * page_width
        y1 = float(region[3]) * page_height
    else:
        x0, y0, x1, y1 = (float(v) for v in region)
    subset = [
        run
        for run in runs
        if str(getattr(run, "evidence_origin", "native") or "native") != "ocr"
        and x0 <= run.cx <= x1
        and y0 <= run.cy <= y1
    ]
    return native_text_reliability(subset or runs)

# A qualified OCR-only identity must be a labelled drawing-number value with a
# single coherent reading, no competing admitted candidate and enough OCR
# confidence. This is documentary identity evidence, never engineering geometry
# authority.
OCR_IDENTITY_MIN_CONFIDENCE = 0.80


def _qualify_ocr_identity(
    *,
    tb_best: dict | None,
    label_candidates: Sequence[dict],
    prepared_label_fields: Sequence[
        tuple[FieldValue, list[tuple[IdentifierCandidate, SpanRef | None, str]]]
    ],
    ambiguity: str | None,
    native_reliability: dict,
) -> tuple[str, str, dict]:
    """Return ``(authority, reason, qualification)`` for one identity.

    Only OCR-only title-block candidates reach the qualification checks. A
    native/fused value is handled by the native authority path. The qualification
    record is persisted verbatim so a reviewer can see why an OCR reading was or
    was not admitted.
    """

    qualification: dict = {
        "contract_version": IDENTITY_AUTHORITY_CONTRACT_VERSION,
        "status": "not_applicable",
        "reason": "identity is not OCR-only",
        "checks": {},
    }
    if tb_best is None:
        return IDENTITY_AUTHORITY_UNRESOLVED, "no title-block or filename identity", qualification
    origin = str(tb_best.get("evidence_origin", "native") or "native")
    evidence = tb_best.get("evidence") or {}
    label_reliable = bool(evidence.get("label_text_reliable", True))
    if origin != "ocr":
        qualification["checks"] = {
            "label_text_reliable": label_reliable,
            "reported_ambiguity": bool(ambiguity),
        }
        if not label_reliable:
            qualification["status"] = "ambiguous"
            qualification["reason"] = "native label text is corrupt or unmapped"
            return (
                IDENTITY_AUTHORITY_AMBIGUOUS,
                "native title-block value is supported only by a corrupt label",
                qualification,
            )
        if ambiguity:
            qualification["status"] = "ambiguous"
            qualification["reason"] = "competing title-block identifiers"
            return (
                IDENTITY_AUTHORITY_AMBIGUOUS,
                "native title-block value has competing admitted identifiers",
                qualification,
            )
        qualification["status"] = "qualified"
        qualification["reason"] = "native or fused printed title-block evidence"
        return (
            IDENTITY_AUTHORITY_NATIVE,
            "native or fused printed title-block evidence",
            qualification,
        )

    source = str(tb_best.get("source") or "")
    confidence = float(tb_best.get("ocr_confidence") or 0.0)
    evidence = tb_best.get("evidence") or {}
    label_reliable = bool(evidence.get("label_text_reliable", True))
    distinct = {str(h.get("normalized") or "") for h in label_candidates}
    distinct.discard("")
    checks = {
        "labelled_field": source == "titleblock_label",
        "single_admitted_candidate": len(distinct) == 1,
        "no_reported_ambiguity": not ambiguity,
        "ocr_confidence": round(confidence, 4),
        "ocr_confidence_ok": confidence >= OCR_IDENTITY_MIN_CONFIDENCE,
        "field_context": bool(evidence.get("field_context")),
        "standalone_value": bool(evidence.get("standalone")),
        "label_text_reliable": label_reliable,
        "label_value_slot": evidence.get("value_slot"),
        "native_text_reliable": bool(native_reliability.get("reliable", True)),
    }
    qualification["checks"] = checks
    failures = [
        name
        for name, ok in (
            ("labelled_field", checks["labelled_field"]),
            ("single_admitted_candidate", checks["single_admitted_candidate"]),
            ("no_reported_ambiguity", checks["no_reported_ambiguity"]),
            ("ocr_confidence_ok", checks["ocr_confidence_ok"]),
            ("field_context", checks["field_context"]),
            ("standalone_value", checks["standalone_value"]),
        )
        if not ok
    ]
    if failures:
        qualification["status"] = "ambiguous"
        qualification["reason"] = "failed checks: " + ", ".join(failures)
        return (
            IDENTITY_AUTHORITY_AMBIGUOUS,
            "OCR title-block identity did not meet the authority policy: "
            + ", ".join(failures),
            qualification,
        )
    if not label_reliable:
        qualification["status"] = "ambiguous"
        qualification["reason"] = "the native label supporting the field is corrupt"
        return (
            IDENTITY_AUTHORITY_AMBIGUOUS,
            "OCR title-block identity is supported only by a corrupt native label",
            qualification,
        )
    qualification["status"] = "qualified"
    qualification["reason"] = "labelled, unique, standalone OCR drawing-number value"
    return (
        IDENTITY_AUTHORITY_OCR,
        "labelled title-block OCR value with unique admitted field context",
        qualification,
    )


def build_identity(
    page_uid: str,
    rel_path: str,
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    page_width: float,
    page_height: float,
    *,
    source_sha256: str | None = None,
    page_index: int | None = None,
    collection_hints: CollectionIdentityHints | None = None,
    profile_selection: str = "general",
) -> DrawingIdentity:
    fn_candidates = filename_candidates(rel_path, profile)
    fn_id = fn_candidates[0].value if fn_candidates else None
    tb = extract_titleblock(
        runs,
        profile,
        page_width,
        page_height,
        filename_hint=fn_id,
        collection_hints=collection_hints,
        page_uid=page_uid,
        source_sha256=source_sha256,
        page_index=page_index,
    )
    native_reliability = _native_reliability_for_region(
        runs, tb.region, page_width, page_height
    )

    identifier_hypotheses: list[dict] = []
    for candidate in fn_candidates:
        score = {"tekla": 0.85, "structured": 0.78, "dotted": 0.72, "short": 0.55}.get(
            candidate.grammar, 0.55
        )
        identifier_hypotheses.append(
            {
                "raw_text": candidate.raw_value or candidate.value,
                "value": candidate.value,
                "normalized": candidate.normalized,
                "page_uid": page_uid,
                "page_index": page_index,
                "source_sha256": source_sha256,
                "bbox": None,
                "source": "filename",
                "method": "filename_candidate",
                "label_text": None,
                "grammar": candidate.grammar,
                "parts": list(candidate.parts),
                "revision_suffix": candidate.revision_suffix,
                "normalization": ["case_folded", "whitespace_removed"],
                "score": score,
                "admitted": True,
                "rejection_reason": None,
                "evidence": {
                    "stem": os.path.splitext(os.path.basename(rel_path))[0],
                    "coverage": round(
                        (candidate.end - candidate.start)
                        / max(len(os.path.splitext(os.path.basename(rel_path))[0]), 1),
                        3,
                    ),
                },
                "anchors": [],
            }
        )

    label_fields = [
        observation
        for observation in tb.field_observations
        if observation.key == "drawing_number"
        and observation.method.startswith("titleblock_label_slot")
    ]

    def _member_origin(member: SpanRef | None) -> str | None:
        if member is None:
            return None
        return str(getattr(member, "evidence_origin", "native") or "native")

    prepared_label_fields: list[
        tuple[FieldValue, list[tuple[IdentifierCandidate, SpanRef | None, str]]]
    ] = []
    for label_field in label_fields:
        field_origin = str(
            label_field.evidence.get("evidence_origin", "native") or "native"
        )
        entries: list[tuple[IdentifierCandidate, SpanRef | None, str]] = []
        for candidate, member in _field_candidates(label_field, profile):
            candidate_origin = _member_origin(member) or field_origin
            entries.append((candidate, member, candidate_origin))
        prepared_label_fields.append((label_field, entries))

    all_label_values = {
        candidate.normalized
        for _label_field, entries in prepared_label_fields
        for candidate, _member, _candidate_origin in entries
    }

    def _truncated_label_value(value: str, complete_value: str) -> bool:
        """True only for a fragment of a complete title-block value.

        A complete but different identifier is a real conflict and stays
        admitted; a shorter prefix/suffix of another value is the truncated
        body/tile artifact this correction exists to suppress. This applies to
        native and OCR observations alike: the same visual stamp read twice is
        one identity, not two.
        """
        if len(value) >= len(complete_value):
            return False
        return complete_value.startswith(value) or complete_value.endswith(value)

    label_candidates: list[dict] = []
    label_rejected: list[dict] = []
    seen_label_candidates: set[tuple[str, float, float]] = set()
    ocr_candidate_present = any(
        origin == "ocr"
        for _label_field, entries in prepared_label_fields
        for _candidate, _member, origin in entries
    )
    for label_field, entries in prepared_label_fields:
        for candidate, member, candidate_origin in entries:
            dedupe_key = (
                candidate.normalized,
                round(label_field.x0, 1),
                round(label_field.y0, 1),
            )
            if dedupe_key in seen_label_candidates:
                continue
            seen_label_candidates.add(dedupe_key)
            # A truncated fragment of a complete value (for example ``1031-…``
            # beside ``21031-…``) remains recorded evidence but must not become
            # a competing admitted identity. A complete but different
            # identifier is preserved as an explicit conflict.
            suppressed = any(
                _truncated_label_value(candidate.normalized, complete_value)
                for complete_value in all_label_values
                if complete_value != candidate.normalized
            )
            # When the page's native text is demonstrably corrupt and OCR has
            # produced a labelled candidate, a native candidate must not outrank
            # or compete with the OCR reading. Keep it as rejected audit
            # evidence. Fused (native+OCR agreement) evidence is never demoted.
            native_corrupt_alternative = (
                ocr_candidate_present
                and not bool(native_reliability.get("reliable", True))
                and candidate_origin == "native"
            )
            evidence = {
                "field_key": "drawing_number",
                "label_text": label_field.label_text,
                "field_method": label_field.method,
                "grammar": candidate.grammar,
                "standalone": True,
                "field_context": True,
                "value_slot": label_field.evidence.get("value_slot"),
                "label_text_reliable": bool(
                    label_field.evidence.get("label_text_reliable", True)
                ),
                "label_text_quality": label_field.evidence.get("label_text_quality"),
                "field_bbox": [
                    round(label_field.x0, 2),
                    round(label_field.y0, 2),
                    round(label_field.x1, 2),
                    round(label_field.y1, 2),
                ],
                "field_confidence": label_field.confidence,
            }
            hypothesis = _candidate_hypothesis(
                TextRun(
                    run_id=0,
                    text=label_field.value,
                    x0=label_field.x0,
                    y0=label_field.y0,
                    x1=label_field.x1,
                    y1=label_field.y1,
                    size=None,
                    font=None,
                    direction_x=1.0,
                    direction_y=0.0,
                    members=[member] if member is not None else [],
                    char_map=[],
                    evidence_origin=candidate_origin,
                    ocr_confidence=label_field.evidence.get("ocr_confidence"),
                ),
                candidate,
                source="titleblock_label",
                method="titleblock_label_candidate",
                score=0.95 if not candidate.short else 0.92,
                admitted=not suppressed and not native_corrupt_alternative,
                rejection_reason=(
                    "truncated fragment of a complete title-block drawing number"
                    if suppressed
                    else (
                        "native title-block text is unreliable; OCR alternative "
                        "is preferred"
                        if native_corrupt_alternative
                        else None
                    )
                ),
                evidence=evidence,
                page_uid=page_uid,
                source_sha256=source_sha256,
                page_index=page_index,
                label_text=label_field.label_text,
            )
            identifier_hypotheses.append(hypothesis)
            if native_corrupt_alternative:
                label_rejected.append(hypothesis)
            elif not suppressed:
                label_candidates.append(hypothesis)

    spatial_candidates = [
        h for h in tb.spatial_candidates if h.get("admitted")
    ]
    identifier_hypotheses.extend(spatial_candidates)

    # Resolve candidate pools. A labelled drawing-number field is authoritative
    # for the title-block source; a spatial candidate is used only when no
    # labelled field exists.
    if label_candidates:
        tb_candidates = label_candidates
    elif tb.selected_spatial:
        # Reuse the exact spatial winner already persisted in
        # fields["drawing_number"]; do not re-rank the pool with a second key.
        tb_candidates = [tb.selected_spatial]
    else:
        tb_candidates = spatial_candidates
    tb_best: dict | None = None
    if tb_candidates:
        # An exact filename match resolves an otherwise ambiguous pool.
        tb_candidates = sorted(
            tb_candidates,
            key=lambda h: (
                not (
                    fn_id
                    and norm_identifier(fn_id) == h["normalized"]
                ),
                # A clean label field outranks one whose native label text was
                # itself corrupt. This is still field evidence, not a value
                # heuristic.
                0
                if bool((h.get("evidence") or {}).get("label_text_reliable", True))
                else 1,
                # Native-backed evidence outranks an OCR-only alternative when
                # the two conflict. A filename match above still resolves the
                # pool first.
                {"native": 0, "fused": 0}.get(
                    str(h.get("evidence_origin", "native")), 1
                ),
                -h["score"],
                # On a score tie, a complete line is more trustworthy than a
                # truncated fragment of the same field.
                -len(h["normalized"]),
                -(h.get("ocr_confidence") or 0.0),
                h["raw_text"],
            ),
        )
        tb_best = tb_candidates[0]
    tb_id = (tb_best.get("value") or tb_best["raw_text"]) if tb_best else None

    # Secondary, unlabelled sheet/drawing code printed in the same cell. It is
    # reconciliation evidence only (never the drawing identity) and is used by
    # the set-level pass to distinguish a repeated set-wide drawing number from
    # a genuine duplicate sheet.
    sheet_codes: list[dict] = []
    if tb_best and label_fields:
        for label_field in label_fields:
            entries = _field_candidates(label_field, profile)
            if any(
                candidate.normalized == tb_best["normalized"]
                for candidate, _member in entries
            ):
                sheet_codes = _secondary_sheet_codes(
                    label_field, tb_best["normalized"]
                )
                break

    ambiguity = None
    distinct_tb = {h["normalized"] for h in tb_candidates}
    if len(distinct_tb) > 1:
        ambiguity = (
            "multiple competing title-block identifiers: "
            + ", ".join(sorted(distinct_tb))
        )
    if tb.ambiguity and ambiguity is None:
        ambiguity = tb.ambiguity

    authority, authority_reason, ocr_qualification = _qualify_ocr_identity(
        tb_best=tb_best,
        label_candidates=label_candidates,
        prepared_label_fields=prepared_label_fields,
        ambiguity=ambiguity,
        native_reliability=native_reliability,
    )
    selected_label_reliable = bool(
        ((tb_best or {}).get("evidence") or {}).get(
            "label_text_reliable", True
        )
    )
    # An unqualified OCR reading and a native value whose own label is corrupt
    # both fail closed: the candidate remains in evidence, but it is not exposed
    # as an authoritative identity. Native ambiguous values retain their existing
    # behaviour (selected identity plus explicit ambiguity) for compatibility.
    fail_closed_primary = authority == IDENTITY_AUTHORITY_AMBIGUOUS and (
        str((tb_best or {}).get("evidence_origin", "native")) == "ocr"
        or not selected_label_reliable
    )
    if fail_closed_primary and not ambiguity:
        ambiguity = authority_reason or "identity evidence is ambiguous"

    if fail_closed_primary:
        agreement = IDENT_NONE
        primary = None
        source = "none"
    elif fn_id and tb_id:
        agreement = (
            IDENT_AGREE
            if norm_identifier(fn_id) == norm_identifier(tb_id)
            else IDENT_DISAGREE
        )
        primary = tb_id
        source = "titleblock" if agreement != IDENT_DISAGREE else "titleblock_filename_disagree"
    elif tb_id:
        agreement = IDENT_TITLEBLOCK_ONLY
        primary = tb_id
        source = "titleblock"
    elif fn_id:
        agreement = IDENT_FILENAME_ONLY
        primary = fn_id
        source = "filename"
        if authority == IDENTITY_AUTHORITY_UNRESOLVED:
            authority = IDENTITY_AUTHORITY_FILENAME
            authority_reason = "filename-only identity suggestion"
    else:
        agreement = IDENT_NONE
        primary = None
        source = "none"

    def field_lines(key: str) -> list[str]:
        fv = tb.fields.get(key)
        return list(fv.lines) if fv else []

    type_lines = field_lines("drawing_type")
    drawing_type = type_lines[0] if type_lines else None
    drawing_title = None
    title_field = tb.fields.get("drawing_title")
    if title_field and title_field.lines:
        drawing_title = title_field.lines[0]
    if drawing_title is None:
        drawing_title = type_lines[1] if len(type_lines) > 1 else None
    drawing_category = type_lines[2] if len(type_lines) > 2 else None

    discipline_fv = tb.fields.get("discipline")
    scale_fv = tb.fields.get("scale")
    issue_fv = tb.fields.get("issue") or tb.fields.get("revision")
    project_fv = tb.fields.get("project")
    project_no_fv = tb.fields.get("project_number")
    date_fv = tb.fields.get("date")

    tb_origin = (
        str((tb_best or {}).get("evidence_origin", "native"))
        if (tb_best or tb_id)
        else "none"
    )
    if authority == IDENTITY_AUTHORITY_OCR:
        # OCR-supported printed identity is documentary evidence, not native or
        # engineering geometry authority. It is deliberately capped below a
        # clean native title-block reading and below the native/filename
        # agreement confidence.
        ocr_conf = float(
            (ocr_qualification.get("checks") or {}).get("ocr_confidence") or 0.0
        )
        confidence = min(0.84, 0.55 + ocr_conf * 0.30)
        if agreement == IDENT_DISAGREE:
            confidence = min(confidence, 0.5)
    elif agreement == IDENT_AGREE:
        confidence = 1.0
    elif agreement == IDENT_DISAGREE:
        confidence = 0.5
    elif agreement == IDENT_TITLEBLOCK_ONLY:
        if tb_origin == "ocr":
            # Unqualified OCR-only title-block evidence is reviewable evidence,
            # never a native-equivalent fact.
            confidence = 0.65
        else:
            confidence = 0.85 if label_candidates else 0.70
    elif agreement == IDENT_FILENAME_ONLY:
        confidence = 0.70
    else:
        confidence = 0.0
    if ambiguity and primary:
        confidence = round(confidence * 0.8, 3)

    # A spatial observation that duplicates an admitted field/label observation
    # is supporting evidence, not a rejection. Only genuinely unadmitted,
    # non-duplicate observations are retained as rejections.
    admitted_norms = {
        h["normalized"]
        for h in identifier_hypotheses
        if h.get("admitted")
    }
    rejected = [
        h
        for h in tb.rejected_candidates
        if h.get("normalized") not in admitted_norms
    ]
    rejected.extend(
        h for h in label_rejected if h.get("normalized") not in admitted_norms
    )
    for hypothesis in identifier_hypotheses:
        if (
            hypothesis.get("source") == "titleblock_spatial"
            and not hypothesis.get("admitted")
            and hypothesis["normalized"] not in admitted_norms
        ):
            rejected.append(hypothesis)

    origins = {getattr(run, "evidence_origin", "native") for run in runs}
    if origins == {"ocr"}:
        text_evidence_origin = "ocr"
    elif "ocr" in origins:
        text_evidence_origin = "fused"
    else:
        text_evidence_origin = "native"
    evidence = {
        "text_evidence_origin": text_evidence_origin,
        "filename_identifier": fn_id,
        "titleblock_identifier": tb_id,
        "agreement": agreement,
        "titleblock_region": list(tb.region),
        "titleblock_methods": dict(tb.methods),
        # Per-field evidence authority (native / fused / ocr). This is additive
        # evidence, not a schema change. A consumer that needs to prove a
        # revision/project field is native cannot rely on the *drawing-number*
        # origin alone, and a field whose origin was not recorded is reported as
        # ``unknown`` so it fails closed instead of being assumed native.
        "titleblock_field_origins": {
            key: (
                str((field_value.evidence or {}).get("evidence_origin") or "")
                .strip()
                .lower()
                or "unknown"
            )
            for key, field_value in tb.fields.items()
        },
        "field_keys": sorted(tb.fields),
        "titleblock_hypotheses": [
            hypothesis.to_dict() if hasattr(hypothesis, "to_dict") else hypothesis
            for hypothesis in tb.hypotheses
        ],
        # One canonical hypothesis array. Spatial/rejected subsets are available
        # to Python callers on the identity object and are derivable here by
        # ``source``/``admitted``; serialising them a second time only inflated
        # evidence_json on dense pages.
        "identifier_hypotheses": identifier_hypotheses,
        "sheet_codes": sheet_codes,
        "ambiguity": ambiguity,
        "titleblock_evidence_origin": tb_origin,
        "ocr_only_titleblock_identity": tb_origin == "ocr",
        "identifier_authority": authority,
        "identifier_authority_reason": authority_reason,
        "identity_authority_contract_version": IDENTITY_AUTHORITY_CONTRACT_VERSION,
        "native_text_reliability": native_reliability,
        "ocr_identity_qualification": ocr_qualification,
        "profile": profile.name,
        "profile_selection": profile_selection,
        "page_index": page_index,
        "source_sha256": source_sha256,
        "page_uid": page_uid,
        "normalization": ["case_folded", "whitespace_removed"],
    }

    return DrawingIdentity(
        page_uid=page_uid,
        rel_path=rel_path,
        filename_identifier=fn_id,
        titleblock_identifier=tb_id,
        full_identifier=primary,
        normalized_identifier=norm_identifier(primary),
        identifier_source=source,
        agreement=agreement,
        drawing_title=drawing_title,
        drawing_type=drawing_type,
        drawing_category=drawing_category,
        discipline=discipline_fv.value if discipline_fv else None,
        revision_issue=issue_fv.value if issue_fv else None,
        scale=scale_fv.value if scale_fv else None,
        confidence=confidence,
        method="filename+titleblock",
        evidence=evidence,
        titleblock=tb,
        project=project_fv.value if project_fv else None,
        project_number=project_no_fv.value if project_no_fv else None,
        date=date_fv.value if date_fv else None,
        profile_name=profile.name,
        profile_selection=profile_selection,
        ambiguity=ambiguity,
        identifier_hypotheses=identifier_hypotheses,
        rejected_candidates=rejected,
        source_sha256=source_sha256,
        page_index=page_index,
        identifier_authority=authority,
        identifier_authority_reason=authority_reason,
    )


def identity_match_keys(identity: DrawingIdentity) -> list[str]:
    """All normalized identifiers that should resolve a reference to this sheet."""
    keys = []
    values = [identity.full_identifier, identity.filename_identifier]
    # An unqualified OCR/ambiguous title-block candidate is evidence, not an
    # authoritative sheet identity; it must not resolve another page's reference.
    if identity.identifier_authority in (
        IDENTITY_AUTHORITY_NATIVE,
        IDENTITY_AUTHORITY_OCR,
    ):
        values.append(identity.titleblock_identifier)
    for value in values:
        n = norm_identifier(value)
        if n and n not in keys:
            keys.append(n)
    return keys


def identity_parts(identity: DrawingIdentity) -> list[tuple[str, ...]]:
    parts = []
    values = [identity.full_identifier, identity.filename_identifier]
    if identity.identifier_authority in (
        IDENTITY_AUTHORITY_NATIVE,
        IDENTITY_AUTHORITY_OCR,
    ):
        values.append(identity.titleblock_identifier)
    for value in values:
        from .profiles import identifier_parts

        p = identifier_parts(value)
        if p and p not in parts:
            parts.append(p)
    return parts


# ---------------------------------------------------------------------------
# Page identity applicability
# ---------------------------------------------------------------------------

NOT_APPLICABLE = "not_applicable"
APPLICABLE = "applicable"
INSUFFICIENT = "insufficient"
NOT_EVALUATED = "not_evaluated"

# Positive evidence that a page is a cover/index/legend/notes/supporting page
# rather than a drawing sheet. These are headings, not an inference from the
# mere absence of a drawing number. Both English and Icelandic forms are used
# because the collection profile is multilingual.
_NON_DRAWING_HEADINGS: tuple[str, ...] = (
    "cover sheet",
    "cover page",
    "title page",
    "drawing index",
    "drawing list",
    "drawing register",
    "table of contents",
    "contents",
    "index",
    "general notes",
    "notes",
    "legend",
    "symbols",
    "revision history",
    "revision list",
    "document list",
    "efnisyfirlit",
    "yfirlit",
    "forsida",
    "forsíða",
    "skyrangar",
    "skýringar",
    "taknlykill",
    "táknlykill",
    "teikningaskra",
    "teikningaskrá",
    "athugasemdir",
    "almennar athugasemdir",
    "breytingaskra",
    "breytingaskrá",
    "skjalaskra",
    "skjalaskrá",
)


def _heading_tokens(text: str) -> set[str]:
    value = re.sub(r"[^\w\s]", " ", text.casefold())
    return {token for token in value.split() if token}


def non_drawing_heading(texts: Sequence[str]) -> str | None:
    """Return the positive non-drawing heading found, if any.

    Only an explicit heading token/phrase qualifies. An ordinary word such as
    ``NOTES`` on a drawing sheet with a labelled title block is not treated as
    a cover page because the caller also requires the absence of title-block
    field structure.
    """

    for text in texts:
        normalized = " ".join(text.casefold().split())
        if not normalized:
            continue
        tokens = _heading_tokens(normalized)
        if not tokens:
            continue
        # Multi-word headings are matched as a contiguous phrase; single-word
        # headings must be an exact token (not a substring of another word).
        for heading in _NON_DRAWING_HEADINGS:
            if " " in heading:
                if heading in normalized:
                    return heading
            elif heading in tokens:
                return heading
    return None


def classify_identity_applicability(
    *,
    full_identifier: str | None,
    ambiguity: str | None,
    titleblock_fields: Mapping[str, object] | None,
    titleblock_methods: Mapping[str, str] | None,
    texts: Sequence[str],
    readable_char_count: int,
    ocr_required: bool,
    engineering_geometry_count: int = 0,
) -> str:
    """Classify whether a drawing identity is applicable to this page.

    The four outcomes are deliberately distinct:

    * ``applicable`` — drawing-like, including a page whose identity is still
      ambiguous/unresolved;
    * ``not_applicable`` — positively identified non-drawing page (cover,
      notes, index, legend, supporting document);
    * ``insufficient`` — not enough evidence to decide;
    * ``not_evaluated`` — the caller did not run the classification.

    A page is never classified as non-drawing merely because it has no drawing
    number.
    """

    if full_identifier or ambiguity:
        return APPLICABLE
    fields = titleblock_fields or {}
    methods = titleblock_methods or {}
    structural_methods = {
        str(value) for value in methods.values() if value not in ("fallback", "")
    }
    if fields or structural_methods:
        return APPLICABLE
    heading = non_drawing_heading(texts)
    if heading is not None and readable_char_count >= 8:
        return NOT_APPLICABLE
    if (
        not ocr_required
        and readable_char_count >= 20
        and engineering_geometry_count <= 0
    ):
        # A fully readable text-only page with no title-block structure and no
        # engineering geometry is a supporting document, not an unread drawing.
        return NOT_APPLICABLE
    if readable_char_count < 20:
        return INSUFFICIENT
    return INSUFFICIENT


def identity_provenance(
    *,
    full_identifier: str | None,
    titleblock_identifier: str | None,
    filename_identifier: str | None,
    agreement: str,
    ambiguity: str | None,
    titleblock_evidence_origin: str,
    ocr_only_titleblock_identity: bool,
) -> dict[str, object]:
    """Expose identity provenance without promoting filename-only evidence.

    ``filename_only`` is useful but is not equivalent to a printed title-block
    confirmation. The counts/booleans here keep that distinction explicit for
    coverage diagnostics and downstream eligibility decisions.
    """

    if agreement == IDENT_FILENAME_ONLY:
        source = "filename_only"
    elif agreement == IDENT_DISAGREE:
        source = "conflicting"
    elif titleblock_identifier:
        if ocr_only_titleblock_identity or titleblock_evidence_origin == "ocr":
            source = "ocr_supported"
        elif titleblock_evidence_origin in ("native", "fused"):
            source = "title_block_confirmed"
        else:
            source = "title_block_unverified"
    elif full_identifier:
        source = "unclassified"
    elif ambiguity:
        source = "ambiguous"
    else:
        source = "unresolved"
    return {
        "identity_provenance": source,
        "title_block_confirmed": source == "title_block_confirmed",
        "native_supported": source == "title_block_confirmed"
        and titleblock_evidence_origin == "native",
        "ocr_supported": source == "ocr_supported",
        "filename_only": source == "filename_only",
        "conflicting": source == "conflicting",
        "ambiguous": bool(ambiguity),
        "unresolved": source == "unresolved",
    }
