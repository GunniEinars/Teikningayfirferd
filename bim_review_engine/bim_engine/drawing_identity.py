"""Drawing identity extraction: filename patterns and title-block content.

Two independent sources are extracted and *both* preserved. If they disagree the
competing values and their evidence are stored; nothing is silently preferred.
Title-block labels are read from the profile, never hard-coded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Sequence

from .constants import (
    IDENT_AGREE,
    IDENT_DISAGREE,
    IDENT_FILENAME_ONLY,
    IDENT_NONE,
    IDENT_TITLEBLOCK_ONLY,
)
from .profiles import (
    ExtractionProfile,
    identifier_parts,
    norm_identifier,
    validate_identifier,
)
from .textgroups import SpanRef, TextRun, titleblock_region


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


@dataclass
class TitleBlock:
    region: tuple[float, float, float, float]
    fields: dict[str, FieldValue] = field(default_factory=dict)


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


def filename_identifier(rel_path: str, profile: ExtractionProfile) -> str | None:
    """Extract a drawing identifier from the file name (stem)."""
    stem = os.path.splitext(os.path.basename(rel_path))[0]
    matches = profile.drawing_re.findall(stem)
    if matches:
        # findall returns the named group when present
        for m in profile.drawing_re.finditer(stem):
            value = m.group("id")
            if validate_identifier(profile, value):
                return value
    # Fall back: a bare identical token that validate_identifier rejects is not
    # a drawing identifier; return None rather than inventing one.
    return None


def _label_lookup(profile: ExtractionProfile) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for key, variants in profile.titleblock_labels.items():
        for v in variants:
            lookup[norm_identifier(v)] = key
    return lookup


def _run_is_label(run: TextRun, lookup: dict[str, str]) -> str | None:
    text = run.text.strip()
    return lookup.get(norm_identifier(text))


def extract_titleblock(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    page_width: float,
    page_height: float,
) -> TitleBlock:
    lookup = _label_lookup(profile)
    label_runs: list[tuple[TextRun, str]] = []
    for run in runs:
        key = _run_is_label(run, lookup)
        if key:
            label_runs.append((run, key))
    if not label_runs:
        return TitleBlock(region=titleblock_region([], page_width, page_height, profile))

    label_boxes = [(r.x0, r.y0, r.x1, r.y1) for r, _ in label_runs]
    region = titleblock_region(label_boxes, page_width, page_height, profile)

    fields: dict[str, FieldValue] = {}
    for label_run, key in label_runs:
        # Lower bound: the next label in the same column (values never cross it).
        next_y = None
        for other, _ok in label_runs:
            if other is label_run:
                continue
            if abs(other.x0 - label_run.x0) <= profile.label_value_dx and other.y0 > label_run.y1:
                if next_y is None or other.y0 < next_y:
                    next_y = other.y0
        lower = (next_y - 1.0) if next_y is not None else (label_run.y1 + profile.label_value_dy)
        # Right bound: the next label on the same visual row.
        right_bound = None
        for other, _ok in label_runs:
            if other is label_run:
                continue
            if abs(other.cy - label_run.cy) <= profile.baseline_tol_pt + 2.0 and other.x0 > label_run.x1:
                if right_bound is None or other.x0 < right_bound:
                    right_bound = other.x0
        if right_bound is None:
            right_bound = label_run.x0 + profile.label_value_dx

        cands: list[TextRun] = []
        for run in runs:
            if run is label_run:
                continue
            if _run_is_label(run, lookup):
                continue
            # value must start below the label and at/after its left edge
            if run.y0 < label_run.y1 - 2.0 or run.y0 > lower:
                continue
            if run.x0 < label_run.x0 - 5.0 or run.x0 >= right_bound:
                continue
            cands.append(run)
        if not cands:
            continue
        cands.sort(key=lambda r: (round(r.y0, 1), r.x0))
        # Group into visual lines.
        lines: list[list[TextRun]] = []
        for run in cands:
            if lines and abs(run.cy - lines[-1][0].cy) <= profile.baseline_tol_pt + 2:
                lines[-1].append(run)
            else:
                lines.append([run])
        value_lines = [" ".join(r.text.strip() for r in sorted(line, key=lambda r: r.x0)).strip() for line in lines]
        value_lines = [v for v in value_lines if v]
        if not value_lines:
            continue
        x0 = min(r.x0 for r in cands)
        y0 = min(r.y0 for r in cands)
        x1 = max(r.x1 for r in cands)
        y1 = max(r.y1 for r in cands)
        anchors: list[tuple[str, SpanRef]] = [("label", s) for s in label_run.members]
        for run in cands:
            anchors.extend(("value", s) for s in run.members)
        fields[key] = FieldValue(
            key=key,
            value=" | ".join(value_lines),
            lines=value_lines,
            label_text=label_run.text.strip(),
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            method="titleblock_label_slot",
            confidence=0.9,
            anchors=anchors,
        )
    return TitleBlock(region=region, fields=fields)


def _identifier_from_field(fv: FieldValue | None, profile: ExtractionProfile) -> str | None:
    if fv is None:
        return None
    for line in fv.lines:
        for _s, _e, value in _find_in_text(profile, line):
            return value
    # also try the joined value
    for _s, _e, value in _find_in_text(profile, fv.value):
        return value
    return None


def _find_in_text(profile: ExtractionProfile, text: str):
    from .profiles import find_identifiers

    return find_identifiers(profile, text)


def build_identity(
    page_uid: str,
    rel_path: str,
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    page_width: float,
    page_height: float,
) -> DrawingIdentity:
    fn_id = filename_identifier(rel_path, profile)
    tb = extract_titleblock(runs, profile, page_width, page_height)
    tb_id = _identifier_from_field(tb.fields.get("drawing_number"), profile)

    if fn_id and tb_id:
        agreement = IDENT_AGREE if norm_identifier(fn_id) == norm_identifier(tb_id) else IDENT_DISAGREE
        primary = tb_id  # content is authoritative for meaning, but disagreement is preserved
        source = "titleblock" if agreement != IDENT_DISAGREE else "titleblock_filename_disagree"
    elif tb_id:
        agreement = IDENT_TITLEBLOCK_ONLY
        primary = tb_id
        source = "titleblock"
    elif fn_id:
        agreement = IDENT_FILENAME_ONLY
        primary = fn_id
        source = "filename"
    else:
        agreement = IDENT_NONE
        primary = None
        source = "none"

    def field_lines(key: str) -> list[str]:
        fv = tb.fields.get(key)
        return list(fv.lines) if fv else []

    type_lines = field_lines("drawing_type")
    drawing_type = type_lines[0] if type_lines else None
    drawing_title = type_lines[1] if len(type_lines) > 1 else None
    drawing_category = type_lines[2] if len(type_lines) > 2 else None

    discipline_fv = tb.fields.get("discipline")
    scale_fv = tb.fields.get("scale")
    issue_fv = tb.fields.get("issue")

    confidence = 1.0 if agreement == IDENT_AGREE else (0.7 if agreement in (IDENT_FILENAME_ONLY, IDENT_TITLEBLOCK_ONLY) else 0.5)

    evidence = {
        "filename_identifier": fn_id,
        "titleblock_identifier": tb_id,
        "agreement": agreement,
        "titleblock_region": list(tb.region),
        "field_keys": sorted(tb.fields),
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
    )


def identity_match_keys(identity: DrawingIdentity) -> list[str]:
    """All normalized identifiers that should resolve a reference to this sheet."""
    keys = []
    for value in (identity.full_identifier, identity.filename_identifier, identity.titleblock_identifier):
        n = norm_identifier(value)
        if n and n not in keys:
            keys.append(n)
    return keys


def identity_parts(identity: DrawingIdentity) -> list[tuple[str, ...]]:
    parts = []
    for value in (identity.full_identifier, identity.filename_identifier, identity.titleblock_identifier):
        p = identifier_parts(value)
        if p and p not in parts:
            parts.append(p)
    return parts
