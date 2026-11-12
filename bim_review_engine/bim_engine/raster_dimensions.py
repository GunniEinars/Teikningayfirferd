"""CONSTRUCTION REVIEW-27: advisory raster dimension-apparatus evidence.

Raster-only drawings currently produce OCR text but no qualified geometric
dimension subject. This module adds one bounded, *advisory* evidence class:

  * it runs only for an OCR-required page (the OCR pipeline already rendered the
    page for text); it never changes native vector detection;
  * it identifies a dimension line and segments it at real perpendicular
    tick/extension marks, without using the printed number to choose an extent;
  * it associates the known OCR text bbox to exactly one segment by projection,
    not by value;
  * it records the candidate in the existing ``dimension_annotations.evidence_json``
    layer with full provenance.

It deliberately does **not**:

  * set ``dimension_line``/``boundaries``/``span_pt`` on the annotation;
  * change the annotation ``status`` from ``observed``;
  * mark the annotation ``comparison_eligible``;
  * create a subject, comparison or finding;
  * treat raster geometry as native PDF vector geometry.

A numerical corroboration against a declared view/page scale is required before
the candidate is labelled ``corroborated_advisory``; otherwise the earliest
missing authority is recorded. Every downstream engineering gate remains
authoritative.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Mapping, Sequence

RASTER_APPARATUS_VERSION = "1.1.0"
RASTER_APPARATUS_METHOD = "segment_ticks_v1"

#: CONSTRUCTION REVIEW-28: the narrow read-side authority used by an existing
#: engineering rule. It never changes the persisted annotation status and never
#: turns ``corroborated_advisory`` into comparison eligibility by itself: the
#: rule must still re-qualify every scope/scale/unit/geometry fact below.
RASTER_QUALIFIED_READING_VERSION = "1.0.0"
RASTER_QUALIFIED_AUTHORITY = "raster_qualified_linear_dimension"

STATUS_CORROBORATED = "corroborated_advisory"
STATUS_WITHHELD = "withheld"
STATUS_AMBIGUOUS = "ambiguous"

AUTHORITY = "raster_evidence_not_native_geometry"

#: Unit statuses that establish a printed linear measurement as millimetres.
#: Kept identical to the existing rule vocabulary; a bare OCR number with no
#: page unit authority is never qualified.
_MM_UNIT_STATUSES = frozenset(
    {
        "inferred_construction_mm_convention",
        "explicit_drawing_declaration",
        "explicit_note_notation",
        "explicit_imperial_value_notation",
    }
)
_UNRESOLVED_VIEW_ASSIGNMENTS = frozenset({"unknown", "ambiguous", ""})

_SIDE_MARGIN_PT = 80.0
_MAX_TEXT_TO_LINE_PT = 40.0
_NEAR_TIE_PT = 2.5
_SCALE_TOLERANCE = 0.02
_MIN_SEGMENT_PT = 20.0

_ROLES = frozenset({"dimensions", "callouts", "body", "unknown", ""})


def _lazy_cv():
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception:  # pragma: no cover - raster stack absent
        return None, None
    return cv2, np


def _binary(cv2, np, image):
    _, result = cv2.threshold(
        image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    return result


def _runs(mask, minimum: int):
    import numpy as np

    if not mask.any():
        return []
    padded = np.concatenate(([0], mask.astype(np.int8), [0]))
    diff = np.diff(padded)
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends) if b - a >= minimum]


def segment_proposals(
    image,
    dpi: float,
    *,
    mask_bbox_pt: tuple[float, float, float, float] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return axis-aligned candidate dimension segments in the image frame.

    ``image`` is a grayscale band; every returned coordinate is in the band's
    own PDF-point frame (the caller adds the render clip origin).
    """

    cv2, np = _lazy_cv()
    if cv2 is None or np is None:
        return [], {"error": "raster stack unavailable"}
    scale = 72.0 / float(dpi)
    binary = _binary(cv2, np, image)
    min_line_px = max(10, int(round(dpi * 0.10)))
    kernel_px = max(9, int(round(dpi * 0.16)))
    min_cross_px = max(4, int(round(3.0 / scale)))
    min_segment_px = max(8, int(round(_MIN_SEGMENT_PT / scale)))

    line_source = binary
    crossing_source = binary
    if mask_bbox_pt is not None:
        # Text printed on the dimension line interrupts the stroke. Mask only
        # the known text bbox (never its value). The same mask is removed from
        # the crossing source so glyph edges are not mistaken for termination
        # ticks; the horizontal line is then closed across the text gap.
        mx0 = max(0, int(round(mask_bbox_pt[0] / scale)))
        my0 = max(0, int(round(mask_bbox_pt[1] / scale)))
        mx1 = min(binary.shape[1], int(round(mask_bbox_pt[2] / scale)))
        my1 = min(binary.shape[0], int(round(mask_bbox_pt[3] / scale)))
        if mx1 > mx0 and my1 > my0:
            line_source = binary.copy()
            line_source[my0:my1, mx0:mx1] = 0
            crossing_source = line_source.copy()
            gap_px = max(8, int(round((mask_bbox_pt[2] - mask_bbox_pt[0]) / scale)) + 6)
            line_source = cv2.morphologyEx(
                line_source,
                cv2.MORPH_CLOSE,
                cv2.getStructuringElement(cv2.MORPH_RECT, (gap_px, 1)),
            )

    horizontal = cv2.morphologyEx(
        line_source,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_px, 1)),
    )
    vertical = cv2.morphologyEx(
        binary,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (1, kernel_px)),
    )
    cross_h = cv2.morphologyEx(
        crossing_source,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (1, min_cross_px)),
    )
    cross_v = cv2.morphologyEx(
        crossing_source,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (min_cross_px, 1)),
    )

    def line_spans(mask, horizontal_: bool):
        spans = []
        if horizontal_:
            for y in range(mask.shape[0]):
                for a, b in _runs(mask[y] > 0, min_line_px):
                    spans.append((y, a, b))
        else:
            for x in range(mask.shape[1]):
                for a, b in _runs(mask[:, x] > 0, min_line_px):
                    spans.append((x, a, b))
        merged: list[tuple[int, int, int]] = []
        for coord, low, high in sorted(spans):
            if merged and abs(merged[-1][0] - coord) <= 2 and not (
                high < merged[-1][1] - 2 or low > merged[-1][2] + 2
            ):
                pc, pl, ph = merged[-1]
                merged[-1] = ((pc + coord) // 2, min(pl, low), max(ph, high))
            else:
                merged.append((coord, low, high))
        return merged

    def marks(mask, fixed: int, low: int, high: int, horizontal_: bool) -> list[int]:
        # A terminal tick can sit at the very end of the opened line (or a pixel
        # outside it after morphological opening). Allow a small tolerance so a
        # real end tick is not silently dropped.
        margin = max(3, int(round(6.0 / scale)))
        if horizontal_:
            lo, hi = max(0, low - margin), min(mask.shape[1] - 1, high + margin)
            values = np.flatnonzero(mask[fixed, lo : hi + 1] > 0)
        else:
            lo, hi = max(0, low - margin), min(mask.shape[0] - 1, high + margin)
            values = np.flatnonzero(mask[lo : hi + 1, fixed] > 0)
        groups: list[list[int]] = []
        for value in (lo + values).tolist():
            if groups and value <= groups[-1][-1] + 2:
                groups[-1].append(value)
            else:
                groups.append([value])
        return [int(round((g[0] + g[-1]) / 2)) for g in groups]

    proposals: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for coord, low, high in line_spans(horizontal, True):
        ticks = marks(cross_h, coord, low, high, True)
        for a, b in zip(ticks, ticks[1:]):
            if b - a < min_segment_px:
                continue
            key = ("H", round(a * scale, 1), round(coord * scale, 1), round(b * scale, 1))
            if key in seen:
                continue
            seen.add(key)
            proposals.append(
                {
                    "orientation": "H",
                    "line": (a * scale, coord * scale, b * scale, coord * scale),
                    "boundaries": (a * scale, b * scale),
                    "tick_count": len(ticks),
                }
            )
    for coord, low, high in line_spans(vertical, False):
        ticks = marks(cross_v, coord, low, high, False)
        for a, b in zip(ticks, ticks[1:]):
            if b - a < min_segment_px:
                continue
            key = ("V", round(coord * scale, 1), round(a * scale, 1), round(b * scale, 1))
            if key in seen:
                continue
            seen.add(key)
            proposals.append(
                {
                    "orientation": "V",
                    "line": (coord * scale, a * scale, coord * scale, b * scale),
                    "boundaries": (a * scale, b * scale),
                    "tick_count": len(ticks),
                }
            )
    return proposals, {
        "lines_horizontal": len(line_spans(horizontal, True)),
        "lines_vertical": len(line_spans(vertical, False)),
        "segments": len(proposals),
    }


def _axis_gap(
    text_bbox: Sequence[float], proposal: Mapping[str, Any]
) -> float:
    x0, y0, x1, y1 = (float(v) for v in text_bbox)
    lx0, ly0, lx1, ly1 = (float(v) for v in proposal["line"])
    if proposal["orientation"] == "H":
        if lx1 < x0 - 6 or lx0 > x1 + 6:
            return math.inf
        return min(abs(y0 - ly0), abs(y1 - ly0))
    if ly1 < y0 - 6 or ly0 > y1 + 6:
        return math.inf
    return min(abs(x0 - lx0), abs(x1 - lx0))


def _associate(
    text_bbox: Sequence[float], orientation: str, proposals: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    x0, y0, x1, y1 = (float(v) for v in text_bbox)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    matches: list[tuple[float, float, Mapping[str, Any]]] = []
    for proposal in proposals:
        if proposal.get("orientation") != orientation:
            continue
        gap = _axis_gap(text_bbox, proposal)
        if not math.isfinite(gap) or gap > _MAX_TEXT_TO_LINE_PT:
            continue
        lx0, ly0, lx1, ly1 = (float(v) for v in proposal["line"])
        if orientation == "H":
            if not (lx0 - 6 <= cx <= lx1 + 6):
                continue
            containment = min(x1, lx1) - max(x0, lx0)
            if containment < 0.5 * (x1 - x0):
                continue
            span = lx1 - lx0
        else:
            if not (ly0 - 6 <= cy <= ly1 + 6):
                continue
            containment = min(y1, ly1) - max(y0, ly0)
            if containment < 0.5 * (y1 - y0):
                continue
            span = ly1 - ly0
        if span < _MIN_SEGMENT_PT:
            continue
        matches.append((gap, span, proposal))
    matches.sort(key=lambda item: item[0])
    if not matches:
        return {"status": "no_apparatus", "competing": 0}
    best_gap, best_span, best = matches[0]
    near = [
        item
        for item in matches[1:]
        if item[0] <= best_gap + _NEAR_TIE_PT
        and abs(item[1] - best_span) / best_span > 0.02
    ]
    result = {
        "status": "ambiguous" if near else "apparatus",
        "competing": len(near),
        "gap_pt": round(best_gap, 3),
        "span_pt": round(best_span, 3),
        "line": [round(float(v), 3) for v in best["line"]],
        "boundaries": [round(float(v), 3) for v in best["boundaries"]],
        "tick_count": int(best.get("tick_count") or 0),
    }
    return result


def detect_page_raster_apparatus(
    *,
    doc: Any,
    page_index: int,
    page_uid: str,
    observations: Sequence[Any],
    config: Any,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Detect advisory raster apparatus candidates for one OCR page.

    Never raises: a failure is returned as a bounded summary so OCR evidence is
    never lost because an optional raster pass failed.
    """

    summary: dict[str, Any] = {
        "version": RASTER_APPARATUS_VERSION,
        "method": RASTER_APPARATUS_METHOD,
        "enabled": bool(getattr(config, "raster_apparatus_enabled", False)),
        "page_uid": page_uid,
        "seeds": 0,
        "candidates": 0,
        "apparatus": 0,
        "no_apparatus": 0,
        "ambiguous": 0,
        "errors": 0,
        "reason": "",
    }
    if not summary["enabled"]:
        summary["reason"] = "disabled"
        return [], summary
    cv2, np = _lazy_cv()
    if cv2 is None or np is None:
        summary["reason"] = "raster_stack_unavailable"
        return [], summary
    try:
        page = doc[page_index]
        if int(getattr(page, "rotation", 0) or 0) % 360 != 0:
            summary["reason"] = "rotated_page_refused"
            return [], summary
        from .engineering_quantity import parse_linear_quantity

        max_seeds = max(0, int(getattr(config, "raster_apparatus_max_candidates", 12)))
        min_confidence = float(getattr(config, "ocr_engineering_min_confidence", 0.80))
        dpi = float(getattr(config, "raster_apparatus_dpi", 200))
        max_pixels = int(
            getattr(config, "raster_apparatus_max_roi_pixels", 6_000_000)
        )
        from .visual_rendering import RenderError, render_region

        seeds = []
        for observation in observations:
            if len(seeds) >= max_seeds:
                break
            role = str(getattr(observation, "role", "") or "").strip().lower()
            if role not in _ROLES:
                continue
            if float(getattr(observation, "confidence", 0.0) or 0.0) < min_confidence:
                continue
            text = str(getattr(observation, "normalized_text", "") or "")
            if parse_linear_quantity(text) is None:
                continue
            orientation_value = int(getattr(observation, "orientation", 0) or 0) % 360
            orientation = "V" if orientation_value in (90, 270) else "H"
            bbox = tuple(float(v) for v in getattr(observation, "bbox", ()))
            if len(bbox) != 4 or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
                continue
            seeds.append((observation, bbox, orientation))
        summary["seeds"] = len(seeds)
        if not seeds:
            summary["reason"] = "no_admitted_numeric_seeds"
            return [], summary

        page_rect = page.rect
        page_w, page_h = float(page_rect.width), float(page_rect.height)
        candidates: list[dict[str, Any]] = []
        for observation, bbox, orientation in seeds:
            try:
                if orientation == "H":
                    clip = (
                        0.0,
                        max(0.0, bbox[1] - _SIDE_MARGIN_PT),
                        page_w,
                        min(page_h, bbox[3] + _SIDE_MARGIN_PT),
                    )
                else:
                    clip = (
                        max(0.0, bbox[0] - _SIDE_MARGIN_PT),
                        0.0,
                        min(page_w, bbox[2] + _SIDE_MARGIN_PT),
                        page_h,
                    )
                if clip[2] <= clip[0] or clip[3] <= clip[1]:
                    continue
                rendered = render_region(
                    doc,
                    page_index,
                    page_uid,
                    clip,
                    dpi=dpi,
                    render_kind="raster_apparatus",
                    max_pixels=max_pixels,
                )
                image = cv2.imdecode(
                    np.frombuffer(rendered.image_bytes, dtype=np.uint8),
                    cv2.IMREAD_GRAYSCALE,
                )
                if image is None or image.size == 0:
                    summary["errors"] += 1
                    continue
                local_bbox = (
                    bbox[0] - clip[0],
                    bbox[1] - clip[1],
                    bbox[2] - clip[0],
                    bbox[3] - clip[1],
                )
                proposals, _ = segment_proposals(image, float(rendered.dpi))
                # Only when the printed text actually overlaps a candidate line
                # is the mask/close pass needed (the common "text on the line"
                # drafting style). The plain pass is authoritative otherwise:
                # masking a text that sits above its line must not alter the
                # line geometry.
                overlaps = False
                for proposal in proposals:
                    if proposal["orientation"] != orientation:
                        continue
                    ly = float(proposal["line"][1 if orientation == "H" else 0])
                    low, high = (
                        (bbox[1], bbox[3]) if orientation == "H" else (bbox[0], bbox[2])
                    )
                    if low - 2.0 <= ly <= high + 2.0:
                        overlaps = True
                        break
                if overlaps:
                    masked, _ = segment_proposals(
                        image, float(rendered.dpi), mask_bbox_pt=local_bbox
                    )
                    if masked:
                        proposals = masked
                moved = []
                for proposal in proposals:
                    line = list(proposal["line"])
                    line[0] += clip[0]
                    line[1] += clip[1]
                    line[2] += clip[0]
                    line[3] += clip[1]
                    boundaries = list(proposal["boundaries"])
                    boundaries[0] += clip[0] if orientation == "H" else clip[1]
                    boundaries[1] += clip[0] if orientation == "H" else clip[1]
                    moved.append({**proposal, "line": line, "boundaries": boundaries})
                association = _associate(bbox, orientation, moved)
                candidates.append(
                    {
                        "seed_text": str(observation.normalized_text),
                        "seed_bbox": [round(v, 3) for v in bbox],
                        "orientation": orientation,
                        "clip": [round(v, 3) for v in rendered.clip],
                        "dpi": round(float(rendered.dpi), 3),
                        "render_sha256": rendered.image_sha256,
                        "method": RASTER_APPARATUS_METHOD,
                        "version": RASTER_APPARATUS_VERSION,
                        **association,
                    }
                )
            except Exception:  # noqa: BLE001 - optional pass must never abort OCR
                summary["errors"] += 1
        summary["candidates"] = len(candidates)
        summary["apparatus"] = sum(
            1 for item in candidates if item.get("status") == "apparatus"
        )
        summary["no_apparatus"] = sum(
            1 for item in candidates if item.get("status") == "no_apparatus"
        )
        summary["ambiguous"] = sum(
            1 for item in candidates if item.get("status") == "ambiguous"
        )
        if candidates:
            summary["reason"] = "candidates_recorded"
        else:
            summary["reason"] = "no_candidates"
        return candidates, summary
    except Exception as exc:  # pragma: no cover - defensive boundary
        summary["errors"] += 1
        summary["reason"] = f"detector_error:{exc.__class__.__name__}"
        return [], summary


def _ann_value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _finite(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out or abs(out) == float("inf"):
        return None
    return out


def qualify_raster_reading(annotation: Any, block: Any) -> dict[str, Any]:
    """Apply the narrow read-side raster evidence authority for R-J1.

    This is deliberately stricter than the CR27 advisory label. The relation
    is admitted only when the persisted apparatus is corroborated, the text was
    associated by projection (never by value), the segment and both
    terminations are real, exactly one declared scale agrees with the span, the
    page/view scale is explicit and resolved, and the printed unit is an
    established millimetre measurement. The annotation itself is never mutated;
    the returned reading is a rule-level qualification only.
    """

    version = RASTER_QUALIFIED_READING_VERSION
    if not isinstance(block, Mapping):
        return {"qualified": False, "reason": "no_raster_apparatus", "version": version}
    status = str(block.get("status") or "")
    if status != STATUS_CORROBORATED:
        return {
            "qualified": False,
            "reason": f"raster_status_{status or 'missing'}",
            "block_reason": str(block.get("reason") or ""),
            "version": version,
        }
    if str(block.get("authority") or "") != AUTHORITY:
        return {"qualified": False, "reason": "raster_authority_unproven", "version": version}
    if block.get("creates_subject") not in (False, 0, None):
        return {"qualified": False, "reason": "raster_claims_subject", "version": version}
    if block.get("creates_comparison") not in (False, 0, None):
        return {"qualified": False, "reason": "raster_claims_comparison", "version": version}
    independence = str(block.get("value_independence") or "")
    if not independence.startswith("printed_value_not_used"):
        return {"qualified": False, "reason": "value_independence_unproven", "version": version}

    origin = _ann_value(annotation, "evidence_origin", None)
    if origin is None:
        evidence = _ann_value(annotation, "evidence", None)
        if isinstance(evidence, Mapping):
            origin = evidence.get("evidence_origin")
    if str(origin or "native") != "ocr":
        return {"qualified": False, "reason": "not_ocr_evidence", "version": version}
    status_ann = str(_ann_value(annotation, "status", "") or "")
    if status_ann not in ("observed", "ambiguous"):
        return {"qualified": False, "reason": "annotation_status_not_raster", "version": version}

    if int(_ann_value(annotation, "competing", 0) or 0) or int(block.get("competing") or 0):
        return {"qualified": False, "reason": "competing_raster_segments", "version": version}

    orientation = str(block.get("orientation") or "")
    if orientation not in ("H", "V"):
        return {"qualified": False, "reason": "orientation_unsupported", "version": version}
    if str(_ann_value(annotation, "orientation", "") or "") not in ("", orientation):
        return {"qualified": False, "reason": "orientation_conflict", "version": version}

    line = block.get("line")
    boundaries = block.get("boundaries")
    span = _finite(block.get("span_pt"))
    if not isinstance(line, (list, tuple)) or len(line) != 4:
        return {"qualified": False, "reason": "raster_line_missing", "version": version}
    if not isinstance(boundaries, (list, tuple)) or len(boundaries) != 2:
        return {"qualified": False, "reason": "raster_boundaries_missing", "version": version}
    line_values = [_finite(v) for v in line]
    boundary_values = [_finite(v) for v in boundaries]
    if any(v is None for v in line_values) or any(v is None for v in boundary_values):
        return {"qualified": False, "reason": "raster_geometry_invalid", "version": version}
    if span is None or span < _MIN_SEGMENT_PT:
        return {"qualified": False, "reason": "raster_span_too_short", "version": version}
    numeric_boundaries = sorted(float(v) for v in boundary_values)  # type: ignore[arg-type]
    low, high = numeric_boundaries[0], numeric_boundaries[1]
    if high - low <= 0:
        return {"qualified": False, "reason": "raster_span_zero", "version": version}
    if abs((high - low) - span) > 0.5:
        return {"qualified": False, "reason": "raster_span_inconsistent", "version": version}

    if str(_ann_value(annotation, "view_scale_status", "") or "") != "explicit":
        return {"qualified": False, "reason": "view_scale_not_explicit", "version": version}
    assignment = str(_ann_value(annotation, "view_assignment", "") or "")
    if assignment in _UNRESOLVED_VIEW_ASSIGNMENTS:
        return {"qualified": False, "reason": "view_membership_unresolved", "version": version}
    view_key = str(_ann_value(annotation, "view_key", "") or "")
    if not view_key:
        return {"qualified": False, "reason": "view_key_missing", "version": version}

    denominator = block.get("scale_denominator")
    try:
        denominator = int(denominator)
    except (TypeError, ValueError):
        return {"qualified": False, "reason": "scale_not_corroborated", "version": version}
    if denominator <= 0:
        return {"qualified": False, "reason": "scale_not_corroborated", "version": version}
    scale_error = _finite(block.get("scale_error"))
    if scale_error is None or scale_error > _SCALE_TOLERANCE:
        return {"qualified": False, "reason": "scale_not_corroborated", "version": version}
    declared = _ann_value(annotation, "declared_scale_denominator", None)
    if declared is not None:
        try:
            if int(declared) != denominator:
                return {
                    "qualified": False,
                    "reason": "declared_scale_conflict",
                    "version": version,
                }
        except (TypeError, ValueError):
            return {"qualified": False, "reason": "declared_scale_conflict", "version": version}

    unit_status = str(_ann_value(annotation, "unit_status", "") or "")
    if unit_status not in _MM_UNIT_STATUSES:
        return {"qualified": False, "reason": "unit_not_established_mm", "version": version}
    printed_unit = str(_ann_value(annotation, "printed_unit", "") or "")
    if printed_unit not in ("", "mm"):
        return {"qualified": False, "reason": "unit_not_established_mm", "version": version}

    value = _finite(_ann_value(annotation, "printed_value", None))
    if value is None or value <= 0:
        return {"qualified": False, "reason": "printed_value_invalid", "version": version}

    text_bbox = _ann_value(annotation, "text_bbox", None)
    if not isinstance(text_bbox, (list, tuple)) or len(text_bbox) != 4:
        return {"qualified": False, "reason": "text_bbox_missing", "version": version}
    bbox_values = [_finite(v) for v in text_bbox]
    if any(v is None for v in bbox_values):
        return {"qualified": False, "reason": "text_bbox_invalid", "version": version}

    return {
        "qualified": True,
        "reason": "raster_qualified_scope_scale_unit_and_apparatus",
        "version": version,
        "authority": RASTER_QUALIFIED_AUTHORITY,
        "orientation": orientation,
        "line": tuple(float(v) for v in line_values),  # type: ignore[arg-type]
        "boundaries": (low, high),
        "span_pt": float(span),
        "scale_denominator": denominator,
        "scale_error": float(scale_error),
        "view_key": view_key,
        "view_assignment": assignment,
        "printed_text": str(_ann_value(annotation, "printed_text", "") or ""),
        "printed_value": float(value),
        "text_bbox": tuple(float(v) for v in bbox_values),  # type: ignore[arg-type]
        "raster_provenance": {
            "version": version,
            "apparatus_version": str(block.get("version") or RASTER_APPARATUS_VERSION),
            "method": str(block.get("method") or RASTER_APPARATUS_METHOD),
            "authority": RASTER_QUALIFIED_AUTHORITY,
            "admission": "qualified_read_only_rule_evidence",
            "comparison_eligible": False,
            "value_independence": independence,
            "clip": block.get("clip"),
            "dpi": block.get("dpi"),
            "render_sha256": block.get("render_sha256"),
            "seed_text": block.get("seed_text"),
            "seed_bbox": block.get("seed_bbox"),
            "tick_count": block.get("tick_count"),
            "gap_pt": block.get("gap_pt"),
            "scale_checks": block.get("scale_checks"),
            "competing": int(block.get("competing") or 0),
        },
    }


def _candidate_key(text: str, bbox: Sequence[float]) -> tuple[str, tuple[float, ...]]:
    normalized = " ".join(str(text or "").split())
    return normalized, tuple(round(float(v), 2) for v in bbox)


def _bbox_agreement(a: Sequence[float], b: Sequence[float]) -> tuple[float, float]:
    """Return ``(centre_distance_pt, iou)`` for two text boxes.

    OCR fusion may move or slightly resize the final span relative to the raw
    observation used to seed the apparatus pass. The association remains the
    same real text; a strict equality on rounded coordinates needlessly drops a
    valid candidate. The value is never part of this test.
    """

    ax0, ay0, ax1, ay1 = (float(v) for v in a)
    bx0, by0, bx1, by1 = (float(v) for v in b)
    acx, acy = (ax0 + ax1) / 2.0, (ay0 + ay1) / 2.0
    bcx, bcy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    distance = math.hypot(acx - bcx, acy - bcy)
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return distance, 0.0
    intersection = (ix1 - ix0) * (iy1 - iy0)
    area_a = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
    area_b = max(0.0, bx1 - bx0) * max(0.0, by1 - by0)
    union = area_a + area_b - intersection
    return distance, (intersection / union if union > 0 else 0.0)


def _match_candidates(
    annotation: Any, candidates_by_text: Mapping[str, Sequence[Mapping[str, Any]]]
) -> Mapping[str, Any] | None:
    text = " ".join(str(getattr(annotation, "printed_text", "") or "").split())
    options = candidates_by_text.get(text) or ()
    if not options:
        return None
    bbox = getattr(annotation, "text_bbox", None)
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    best: tuple[float, Mapping[str, Any]] | None = None
    for candidate in options:
        seed_bbox = candidate.get("seed_bbox")
        if not isinstance(seed_bbox, (list, tuple)) or len(seed_bbox) != 4:
            continue
        distance, iou = _bbox_agreement(bbox, seed_bbox)
        scale = max(
            float(bbox[2]) - float(bbox[0]),
            float(bbox[3]) - float(bbox[1]),
            1.0,
        )
        if iou < 0.5 and distance > max(3.0, 0.5 * scale):
            continue
        if best is None or distance < best[0]:
            best = (distance, candidate)
    return best[1] if best is not None else None


def attach_raster_apparatus(
    annotations: Sequence[Any],
    candidates: Sequence[Mapping[str, Any]],
    *,
    scale_tolerance: float = _SCALE_TOLERANCE,
) -> tuple[list[Any], dict[str, Any]]:
    """Attach advisory raster apparatus evidence to OCR-only annotations.

    The annotation's status, geometry fields, comparison eligibility and subject
    fields are never changed. Only ``evidence`` and the explanatory ``reason``
    are updated for OCR annotations that have no native geometry.
    """

    summary = {
        "version": RASTER_APPARATUS_VERSION,
        "examined": 0,
        "matched": 0,
        "corroborated": 0,
        "withheld": 0,
        "ambiguous": 0,
    }
    if not candidates:
        return list(annotations), summary
    from .dimension_annotations import _scale_error

    by_text: dict[str, list[Mapping[str, Any]]] = {}
    for candidate in candidates:
        try:
            text = " ".join(str(candidate["seed_text"] or "").split())
            seed_bbox = candidate["seed_bbox"]
        except (KeyError, TypeError, ValueError):
            continue
        if not isinstance(seed_bbox, (list, tuple)) or len(seed_bbox) != 4:
            continue
        by_text.setdefault(text, []).append(candidate)
    out: list[Any] = []
    for annotation in annotations:
        evidence = annotation.evidence if isinstance(annotation.evidence, Mapping) else {}
        if str(evidence.get("evidence_origin") or "") != "ocr":
            out.append(annotation)
            continue
        if annotation.dimension_line is not None or annotation.boundaries is not None:
            out.append(annotation)
            continue
        if str(annotation.status or "") != "observed":
            out.append(annotation)
            continue
        candidate = _match_candidates(annotation, by_text)
        if candidate is None:
            out.append(annotation)
            continue
        summary["examined"] += 1
        summary["matched"] += 1
        block: dict[str, Any] = {
            "version": RASTER_APPARATUS_VERSION,
            "method": str(candidate.get("method") or RASTER_APPARATUS_METHOD),
            "authority": AUTHORITY,
            "admission": "advisory_candidate",
            "comparison_eligible": False,
            "creates_subject": False,
            "creates_comparison": False,
            "creates_finding": False,
            "value_independence": "printed_value_not_used_to_select_segment",
            "orientation": candidate.get("orientation"),
            "seed_text": candidate.get("seed_text"),
            "seed_bbox": candidate.get("seed_bbox"),
            "clip": candidate.get("clip"),
            "dpi": candidate.get("dpi"),
            "render_sha256": candidate.get("render_sha256"),
            "line": candidate.get("line"),
            "boundaries": candidate.get("boundaries"),
            "span_pt": candidate.get("span_pt"),
            "gap_pt": candidate.get("gap_pt"),
            "tick_count": candidate.get("tick_count"),
            "competing": candidate.get("competing", 0),
        }
        status = str(candidate.get("status") or "")
        if status == "ambiguous":
            block["status"] = STATUS_AMBIGUOUS
            block["reason"] = "competing_raster_segments"
            summary["ambiguous"] += 1
            summary["withheld"] += 1
            new_evidence = dict(evidence)
            new_evidence["raster_apparatus"] = block
            out.append(
                replace(
                    annotation,
                    evidence=new_evidence,
                    reason=(
                        "OCR-only printed value; competing raster dimension "
                        "segments were found, so no single apparatus is asserted"
                    ),
                )
            )
            continue
        if status != "apparatus":
            block["status"] = STATUS_WITHHELD
            block["reason"] = "no_dimension_segment"
            summary["withheld"] += 1
            new_evidence = dict(evidence)
            new_evidence["raster_apparatus"] = block
            out.append(
                replace(
                    annotation,
                    evidence=new_evidence,
                    reason=(
                        "OCR-only printed value; no corroborated raster "
                        "dimension segment was found"
                    ),
                )
            )
            continue
        scales = tuple(int(v) for v in (annotation.applicable_scales or ()))
        if not scales:
            scales = tuple(
                int(v)
                for v in (evidence.get("declared_scales") or ())
                if isinstance(v, (int, float))
            )
        block["declared_scales"] = list(scales)
        if not scales:
            block["status"] = STATUS_WITHHELD
            block["reason"] = "no_scale_authority"
            summary["withheld"] += 1
        else:
            span_pt = float(candidate.get("span_pt") or 0.0)
            printed_value = float(annotation.printed_value or 0.0)
            per_scale = []
            for denominator in scales:
                error, _ = _scale_error(span_pt, printed_value, (denominator,))
                per_scale.append((error, denominator))
            per_scale.sort()
            admitted = [item for item in per_scale if item[0] <= scale_tolerance]
            block["scale_checks"] = [
                {"denominator": d, "relative_error": round(e, 6)}
                for e, d in per_scale
            ]
            if len(admitted) == 1:
                block["status"] = STATUS_CORROBORATED
                block["scale_denominator"] = admitted[0][1]
                block["scale_error"] = round(admitted[0][0], 6)
                block["reason"] = "span_matches_declared_scale"
                summary["corroborated"] += 1
            elif len(admitted) > 1:
                block["status"] = STATUS_WITHHELD
                block["reason"] = "ambiguous_scale"
                summary["withheld"] += 1
            else:
                block["status"] = STATUS_WITHHELD
                block["reason"] = "span_does_not_match_declared_scale"
                summary["withheld"] += 1
        new_evidence = dict(evidence)
        new_evidence["raster_apparatus"] = block
        out.append(
            replace(
                annotation,
                evidence=new_evidence,
                reason=(
                    "OCR-only printed value; a raster dimension segment was "
                    "identified, but raster geometry is advisory evidence, not "
                    "native comparison authority"
                ),
            )
        )
    return out, summary


__all__ = [
    "RASTER_APPARATUS_VERSION",
    "RASTER_APPARATUS_METHOD",
    "RASTER_QUALIFIED_AUTHORITY",
    "RASTER_QUALIFIED_READING_VERSION",
    "STATUS_CORROBORATED",
    "STATUS_WITHHELD",
    "STATUS_AMBIGUOUS",
    "segment_proposals",
    "detect_page_raster_apparatus",
    "attach_raster_apparatus",
    "qualify_raster_reading",
]
