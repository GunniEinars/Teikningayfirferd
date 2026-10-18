"""Structural printed-note specialization for local cast-element sizes.

The common annotation/view/unit layer must not assume that every dimensioned
rectangle is a structural column or wall. This module owns the (currently only)
structural note semantics: "Steypt súla 1000x1000mm" and the equivalent wall
column wording. The common layer treats the parsed result as an optional
type-level property candidate and preserves the discipline and specialization in
evidence.

Future architectural, mechanical, plumbing or electrical notes belong in their
own specialization modules and must not be added here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

DISCIPLINE = "structural"
SPECIALIZATION = "cast_element_size_note"

_SIZE_NOTE_RE = re.compile(
    r"steypt\s+(?:vegg)?s[uúý]la[^\d]{0,50}?(\d{3,4})\s*[xX\u00d7]\s*(\d{3,4})\s*mm",
    re.IGNORECASE,
)

_STRUCTURAL_CATEGORY_MARKERS = (
    "burðarvirki",
    "burdarvirki",
    "snið",
    "snid",
    "deili",
)


@dataclass(frozen=True)
class StructuralSizeNote:
    width_mm: int
    height_mm: int
    element_type: str
    discipline: str = DISCIPLINE
    specialization: str = SPECIALIZATION


def parse_size_note(text: str) -> StructuralSizeNote | None:
    """Parse only the explicit structural cast-element size-note form.

    A bare ``1000x300mm`` is not enough: the note must say ``steypt`` (cast) so
    a generic equipment/component size is not silently promoted to a structural
    member. The printed unit is explicit in the note.
    """
    normalized = " ".join((text or "").split())
    lowered = normalized.casefold()
    if "mm" not in lowered or "steypt" not in lowered:
        return None
    match = _SIZE_NOTE_RE.search(normalized)
    if not match:
        return None
    element_type = "wall_column" if "vegg" in lowered else "column"
    return StructuralSizeNote(
        width_mm=int(match.group(1)),
        height_mm=int(match.group(2)),
        element_type=element_type,
    )


def _is_structural_identity(identity: Any) -> bool:
    if identity is None:
        return False
    try:
        drawing_type = str(identity["drawing_type"] or "").casefold()
        category = str(identity["drawing_category"] or "").casefold()
        discipline = str(identity["discipline"] or "")
    except (KeyError, IndexError, TypeError):
        return False
    return (
        discipline == "90200"
        or "burðarvirki" in drawing_type
        or "burdarvirki" in drawing_type
        or any(marker in category for marker in _STRUCTURAL_CATEGORY_MARKERS)
    )


def _center_y(box: Sequence[float]) -> float:
    return (float(box[1]) + float(box[3])) / 2.0


def collect_view_size_notes(
    *,
    page_uid: str,
    identity: Any,
    spans: Sequence[Any],
    views: Sequence[Any],
    band_tolerance_pt: float = 18.0,
    max_right_gap_pt: float = 600.0,
    max_left_gap_pt: float = 140.0,
) -> list[dict[str, Any]]:
    """Associate explicit structural size notes with a printed view heading.

    This is deliberately a *printed-band* association, not a geometric
    footprint binding. It is used only to expose an explicit type-level subject
    in the referenced view; it never creates an engineering comparison.

    A note is attached only when exactly one view heading shares its printed
    band and is horizontally adjacent. Otherwise the alternatives are preserved
    and no view is chosen.
    """

    if not _is_structural_identity(identity):
        return []
    candidates: list[dict[str, Any]] = []
    for span in spans:
        try:
            text = str(span["text"] or "")
            box = (
                float(span["x0"]),
                float(span["y0"]),
                float(span["x1"]),
                float(span["y1"]),
            )
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        parsed = parse_size_note(text)
        if parsed is None:
            continue
        normalized_text = " ".join(text.split()).casefold()
        own_headings = [
            view
            for view in views
            if getattr(view, "heading", None)
            and " ".join(str(view.heading).split()).casefold() == normalized_text
        ]
        if own_headings:
            matches = [
                {
                    "view_key": view.view_key,
                    "view_index": view.view_index,
                    "heading": view.heading,
                    "heading_bbox": list(view.heading_bbox or ()),
                    "side": "heading_text",
                    "horizontal_gap_pt": 0.0,
                    "vertical_center_gap_pt": 0.0,
                }
                for view in own_headings
            ]
            all_matches = matches
            resolved = all_matches if len(all_matches) == 1 else []
            record = {
                "page_uid": page_uid,
                "view_key": resolved[0]["view_key"] if len(resolved) == 1 else None,
                "text": " ".join(text.split()),
                "bbox": list(box),
                "width_mm": parsed.width_mm,
                "height_mm": parsed.height_mm,
                "element_type": parsed.element_type,
                "discipline": parsed.discipline,
                "specialization": parsed.specialization,
                "unit": "mm",
                "unit_status": "explicit_note_notation",
                "basis": "printed_size_note_is_the_view_heading",
                "candidates": all_matches,
                "uncertainty": [] if len(resolved) == 1 else ["printed view-heading association is not unique"],
            }
            candidates.append(record)
            continue
        matches: list[dict[str, Any]] = []
        for view in views:
            heading_bbox = getattr(view, "heading_bbox", None)
            if not heading_bbox:
                continue
            y_gap = abs(_center_y(box) - _center_y(heading_bbox))
            if y_gap > band_tolerance_pt:
                continue
            if box[0] >= float(heading_bbox[2]) - 2.0:
                gap = box[0] - float(heading_bbox[2])
                side = "right"
            elif box[2] <= float(heading_bbox[0]) + 2.0:
                gap = float(heading_bbox[0]) - box[2]
                side = "left"
            else:
                continue
            if (side == "right" and gap > max_right_gap_pt) or (
                side == "left" and gap > max_left_gap_pt
            ):
                continue
            matches.append(
                {
                    "view_key": view.view_key,
                    "view_index": view.view_index,
                    "heading": view.heading,
                    "heading_bbox": list(heading_bbox),
                    "side": side,
                    "horizontal_gap_pt": round(gap, 3),
                    "vertical_center_gap_pt": round(y_gap, 3),
                }
            )
        # A printed note belongs to the *nearest* same-band view heading. A note
        # that is itself another view's heading (a common printed-layout shape)
        # must not be attached to a neighbouring view merely because the 900 pt
        # search window reaches it.
        matches.sort(key=lambda item: (item["horizontal_gap_pt"], item["vertical_center_gap_pt"]))
        all_matches = list(matches)
        resolved = all_matches
        if len(all_matches) > 1:
            nearest_gap = float(all_matches[0]["horizontal_gap_pt"])
            second_gap = float(all_matches[1]["horizontal_gap_pt"])
            if second_gap <= max(nearest_gap * 2.0, nearest_gap + 40.0):
                resolved = []
            else:
                resolved = all_matches[:1]
        record: dict[str, Any] = {
            "page_uid": page_uid,
            "view_key": resolved[0]["view_key"] if len(resolved) == 1 else None,
            "text": " ".join(text.split()),
            "bbox": list(box),
            "width_mm": parsed.width_mm,
            "height_mm": parsed.height_mm,
            "element_type": parsed.element_type,
            "discipline": parsed.discipline,
            "specialization": parsed.specialization,
            "unit": "mm",
            "unit_status": "explicit_note_notation",
            "basis": "printed_size_note_same_band_as_view_heading",
            "candidates": all_matches,
            "uncertainty": [] if len(resolved) == 1 else ["printed view-band association is not unique"],
        }
        candidates.append(record)
    return candidates
