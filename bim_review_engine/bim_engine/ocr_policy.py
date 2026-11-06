"""Deterministic OCR policy for engineering drawing analysis.

This module answers *whether* and *where* OCR should run. It is deliberately a
pure decision layer: it performs no I/O, never imports an OCR runtime, and never
changes the production extraction/index/detection pipeline.

Stage 1 uses it only from isolated tests and the synthetic qualification tool.
Stage 3 will consume the same decisions when OCR evidence is fused with native
evidence.

Design rules
------------
* Native text is preferred. OCR is selective, not universal.
* A character count alone never proves that a relevant region was read. Region
  coverage, span geometry, image dominance and text direction all participate.
* Native/OCR disagreement and OCR uncertainty are explicit outputs, not silent
  fallbacks.
* Ambiguity hypotheses (``0``/``O``, ``1``/``I``, ``5``/``S`` ...) are proposed
  for later verification. They are never auto-promoted to a fact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from itertools import product
from typing import Iterable, Sequence

POLICY_VERSION = "1.1.0"


class PageContentClass(str, Enum):
    """Coarse, deterministic classification of a page's readable content."""

    NATIVE_TEXT = "native_text"
    MIXED = "mixed"
    RASTER_DOMINANT = "raster_dominant"
    RASTER_ONLY = "raster_only"
    EMPTY = "empty"
    UNKNOWN = "unknown"


class OcrMode(str, Enum):
    """How OCR should be applied to a page."""

    NONE = "none"
    REGION = "region"
    FULL_PAGE = "full_page"
    TILED = "tiled"


class RegionRole(str, Enum):
    """Why a region is relevant to engineering analysis."""

    TITLE_BLOCK = "title_block"
    NOTES = "notes"
    REFERENCES = "references"
    CALLOUTS = "callouts"
    DIMENSIONS = "dimensions"
    BODY = "body"
    UNKNOWN = "unknown"


class UncertaintyClass(str, Enum):
    """Explicit reasons an observation is not fully trustworthy."""

    NATIVE_ABSENT = "native_absent"
    NATIVE_SPARSE = "native_sparse"
    NATIVE_GEOMETRY_UNRELIABLE = "native_geometry_unreliable"
    NATIVE_TEXT_UNRELIABLE = "native_text_unreliable"
    IMAGE_DOMINANT = "image_dominant"
    RASTER_ONLY = "raster_only"
    SCAN_METADATA = "scan_metadata"
    ROTATED_TEXT = "rotated_text"
    LOW_CONTRAST = "low_contrast"
    AMBIGUOUS_IDENTIFIER = "ambiguous_identifier"
    REGION_UNREAD = "region_unread"
    OCR_FAILED = "ocr_failed"
    OCR_EMPTY = "ocr_empty"
    NATIVE_OCR_CONFLICT = "native_ocr_conflict"
    TRUNCATED = "truncated"


@dataclass(frozen=True)
class OcrPolicyThresholds:
    """Explicit, reviewable thresholds for OCR triggering.

    The values are starting points derived from the accepted architecture gate.
    They are not production-completeness claims and must be re-evaluated against
    an authorized real-drawing corpus before Stage 7.
    """

    min_native_chars_page: int = 20
    min_native_chars_region: int = 4
    min_native_spans_region: int = 1
    image_dominant_ratio: float = 0.35
    raster_only_char_limit: int = 20
    full_page_fallback_below_chars: int = 20
    preferred_dpi: int = 200
    fallback_dpi: int = 300
    max_region_pixels: int = 12_000_000
    max_page_pixels: int = 40_000_000
    tile_max_side_px: int = 2000
    tile_max_pixels: int = 4_000_000
    tile_overlap_px: int = 100
    ambiguity_min_chars: int = 3


@dataclass(frozen=True)
class RegionSignals:
    """Observed signals for one candidate region on a page."""

    region_id: str
    role: RegionRole | str
    bbox: tuple[float, float, float, float]
    native_char_count: int = 0
    native_span_count: int = 0
    image_coverage_ratio: float = 0.0
    low_contrast: bool = False
    rotation: float = 0.0
    native_direction: tuple[float, float] | None = None
    text_ambiguity: tuple[str, ...] = ()
    # Additive reliability signal for a decoded native string. A corrupt font
    # mapping can return plenty of characters while every identifier value is
    # wrong, so character count alone must not make an identifier region
    # trustworthy.
    native_text_reliable: bool = True
    native_text_quality: float = 1.0

    def __post_init__(self) -> None:
        if len(self.bbox) != 4:
            raise ValueError("region bbox must contain four points")
        x0, y0, x1, y1 = self.bbox
        if x1 < x0 or y1 < y0:
            raise ValueError("region bbox must be ordered x0<=x1, y0<=y1")

    @property
    def resolved_role(self) -> RegionRole:
        try:
            return RegionRole(self.role)
        except ValueError:
            return RegionRole.UNKNOWN

    @property
    def area_pt2(self) -> float:
        return max(0.0, self.bbox[2] - self.bbox[0]) * max(
            0.0, self.bbox[3] - self.bbox[1]
        )


@dataclass(frozen=True)
class PageSignals:
    """Observed signals for one page.

    ``regions`` carries the candidate regions discovered by earlier (native)
    inspection. A page with substantial body text can still require OCR of a
    title-block region that has no native spans; this is why region signals are
    evaluated independently from page-level character counts.
    """

    page_uid: str
    page_width_pt: float | None = None
    page_height_pt: float | None = None
    native_char_count: int = 0
    native_span_count: int = 0
    text_block_count: int = 0
    image_block_count: int = 0
    vector_path_count: int = 0
    image_coverage_ratio: float = 0.0
    rotation: float = 0.0
    has_text_layer: bool | None = None
    scan_metadata: bool = False
    warnings: tuple[str, ...] = ()
    regions: tuple[RegionSignals, ...] = field(default_factory=tuple)

    @property
    def text_layer_present(self) -> bool:
        if self.has_text_layer is not None:
            return bool(self.has_text_layer)
        return self.native_span_count > 0 or self.native_char_count > 0


@dataclass(frozen=True)
class RegionOcrNeed:
    region_id: str
    role: RegionRole
    required: bool
    reasons: tuple[str, ...]
    uncertainties: tuple[UncertaintyClass, ...]
    preferred_preprocessing: str
    preprocessing_version: str
    rotation_candidates: tuple[int, ...]
    priority: int
    preferred_dpi: int


@dataclass(frozen=True)
class PageAssessment:
    page_uid: str
    content_class: PageContentClass
    native_sufficient: bool
    ocr_required: bool
    reasons: tuple[str, ...]
    uncertainties: tuple[UncertaintyClass, ...]
    required_roles: tuple[RegionRole, ...]
    region_needs: tuple[RegionOcrNeed, ...]
    policy_version: str = POLICY_VERSION

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "content_class": self.content_class.value,
            "native_sufficient": self.native_sufficient,
            "ocr_required": self.ocr_required,
            "reasons": list(self.reasons),
            "uncertainties": [u.value for u in self.uncertainties],
            "required_roles": [r.value for r in self.required_roles],
            "region_needs": [
                {
                    "region_id": n.region_id,
                    "role": n.role.value,
                    "required": n.required,
                    "reasons": list(n.reasons),
                    "uncertainties": [u.value for u in n.uncertainties],
                    "preferred_preprocessing": n.preferred_preprocessing,
                    "preprocessing_version": n.preprocessing_version,
                    "rotation_candidates": list(n.rotation_candidates),
                    "priority": n.priority,
                    "preferred_dpi": n.preferred_dpi,
                }
                for n in self.region_needs
            ],
            "policy_version": self.policy_version,
        }


@dataclass(frozen=True)
class RegionPlan:
    region_id: str
    role: RegionRole
    bbox: tuple[float, float, float, float]
    reason: str
    priority: int
    preprocessing: str
    preprocessing_version: str
    rotation_candidates: tuple[int, ...]
    dpi: int
    uncertainty: tuple[UncertaintyClass, ...] = ()


@dataclass(frozen=True)
class TileSpec:
    index: int
    row: int
    column: int
    bbox: tuple[float, float, float, float]
    overlap_px: int


@dataclass(frozen=True)
class OcrPlan:
    page_uid: str
    mode: OcrMode
    required: bool
    regions: tuple[RegionPlan, ...] = ()
    tiles: tuple[TileSpec, ...] = ()
    # True when the deterministic tile grid exceeded the caller's max_tiles.
    # Coverage must not call a page fully analyzed in this case.
    truncated: bool = False
    tiles_requested: int = 0
    full_page_bbox: tuple[float, float, float, float] | None = None
    reasons: tuple[str, ...] = ()
    uncertainties: tuple[UncertaintyClass, ...] = ()
    policy_version: str = POLICY_VERSION

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "mode": self.mode.value,
            "required": self.required,
            "regions": [
                {
                    "region_id": r.region_id,
                    "role": r.role.value,
                    "bbox": list(r.bbox),
                    "reason": r.reason,
                    "priority": r.priority,
                    "preprocessing": r.preprocessing,
                    "preprocessing_version": r.preprocessing_version,
                    "rotation_candidates": list(r.rotation_candidates),
                    "dpi": r.dpi,
                    "uncertainty": [u.value for u in r.uncertainty],
                }
                for r in self.regions
            ],
            "tiles": [
                {
                    "index": t.index,
                    "row": t.row,
                    "column": t.column,
                    "bbox": list(t.bbox),
                    "overlap_px": t.overlap_px,
                }
                for t in self.tiles
            ],
            "truncated": self.truncated,
            "tiles_requested": self.tiles_requested,
            "full_page_bbox": list(self.full_page_bbox) if self.full_page_bbox else None,
            "reasons": list(self.reasons),
            "uncertainties": [u.value for u in self.uncertainties],
            "policy_version": self.policy_version,
        }


@dataclass(frozen=True)
class AmbiguityClass:
    """Characters at explicit positions that are visually confusable."""

    code: str
    characters: str
    alternatives: tuple[str, ...]
    positions: tuple[int, ...]


# Ordered confusable groups. Order is part of the deterministic API.
_CONFUSABLE_GROUPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("zero_oh", "0Oo", ("0", "O", "o")),
    ("one_eye_ell", "1Iil|", ("1", "I", "i", "l", "|")),
    ("five_ess", "5Ss", ("5", "S", "s")),
    ("two_zed", "2Zz", ("2", "Z", "z")),
    ("eight_bee", "8B", ("8", "B")),
    ("six_gee", "6G", ("6", "G")),
)

_CONFUSABLE_INDEX: dict[str, tuple[str, str, tuple[str, ...]]] = {
    ch: (code, characters, alternatives)
    for code, characters, alternatives in _CONFUSABLE_GROUPS
    for ch in characters
}

_ROLE_PRIORITY: dict[RegionRole, int] = {
    RegionRole.TITLE_BLOCK: 0,
    RegionRole.REFERENCES: 1,
    RegionRole.NOTES: 2,
    RegionRole.DIMENSIONS: 3,
    RegionRole.CALLOUTS: 4,
    RegionRole.BODY: 5,
    RegionRole.UNKNOWN: 6,
}


def normalize_observation_text(raw: str) -> str:
    """Conservative whitespace normalisation only.

    Case, punctuation and engineering separators are preserved. Identifier
    normalisation is a Stage 2-4 concern and must not be introduced here.
    """

    if not raw:
        return ""
    return " ".join(raw.replace("\u00a0", " ").split())


def comparison_key(text: str) -> str:
    """Case-insensitive comparison key that preserves punctuation and digits."""

    return normalize_observation_text(text).casefold()


def _is_vertical_direction(direction: tuple[float, float] | None) -> bool:
    if direction is None:
        return False
    dx, dy = float(direction[0]), float(direction[1])
    return abs(dx) < 0.5 and abs(dy) >= 0.5


def _is_diagonal_direction(direction: tuple[float, float] | None) -> bool:
    if direction is None:
        return False
    dx, dy = float(direction[0]), float(direction[1])
    return abs(dx) >= 0.5 and abs(dy) >= 0.5


def _rotation_candidates(region: RegionSignals) -> tuple[int, ...]:
    # The existing renderer neutralises page /Rotate before rendering, so a
    # page-rotation value alone does not require rotating the crop again.
    if _is_vertical_direction(region.native_direction):
        return (90, 270)
    if _is_diagonal_direction(region.native_direction):
        return (0, 90, 180, 270)
    # A raster-only crop has no native direction to infer orientation from. If
    # its content is image-dominant (a scanned title block or reference area),
    # all four quarter turns are legitimate bounded candidates; the engine
    # selects the best read and records the actual orientation.
    if region.native_span_count == 0 and region.image_coverage_ratio >= 0.05:
        return (0, 90, 180, 270)
    rotation = float(region.rotation) % 360.0
    if abs(rotation - round(rotation / 90.0) * 90.0) > 0.5:
        # Skewed text: let the engine-oriented pass attempt the canonical
        # quadrants rather than assuming horizontal.
        return (0, 90, 180, 270)
    return (0,)


def region_need(
    region: RegionSignals,
    thresholds: OcrPolicyThresholds | None = None,
) -> RegionOcrNeed:
    """Decide whether one candidate region needs OCR, with explicit reasons."""

    t = thresholds or OcrPolicyThresholds()
    role = region.resolved_role
    reasons: list[str] = []
    uncertainties: list[UncertaintyClass] = []

    absent = region.native_span_count < t.min_native_spans_region or (
        region.native_char_count < t.min_native_chars_region
    )
    if region.native_span_count == 0:
        reasons.append("no native spans in region")
        uncertainties.append(UncertaintyClass.NATIVE_ABSENT)
    elif absent:
        reasons.append("native text in region is sparse")
        uncertainties.append(UncertaintyClass.NATIVE_SPARSE)

    image_dominant = region.image_coverage_ratio >= t.image_dominant_ratio
    if image_dominant:
        reasons.append("region is image-dominant")
        uncertainties.append(UncertaintyClass.IMAGE_DOMINANT)

    rotated = _is_vertical_direction(region.native_direction) or _is_diagonal_direction(
        region.native_direction
    )
    if rotated:
        reasons.append("region text is not horizontal")
        uncertainties.append(UncertaintyClass.ROTATED_TEXT)

    if region.low_contrast:
        reasons.append("region is low contrast")
        uncertainties.append(UncertaintyClass.LOW_CONTRAST)

    ambiguity = any(region.text_ambiguity)
    if ambiguity:
        reasons.append("region contains confusable identifier characters")
        uncertainties.append(UncertaintyClass.AMBIGUOUS_IDENTIFIER)

    identifier_role = role in (
        RegionRole.TITLE_BLOCK,
        RegionRole.REFERENCES,
        RegionRole.NOTES,
    )
    native_text_unreliable = (
        identifier_role
        and region.native_span_count > 0
        and not region.native_text_reliable
    )
    if native_text_unreliable:
        reasons.append(
            "native text in region is corrupt or uses an unmapped font encoding"
        )
        uncertainties.append(UncertaintyClass.NATIVE_TEXT_UNRELIABLE)

    # A well-read body region with horizontal native text does not need OCR.
    # A title/reference/notes/dimension region with absent, corrupt or
    # conflicting evidence does. Ambiguity alone is enough for identifier roles.
    # Ambiguity in a *well-read native* region is not a reason to OCR a whole
    # sheet. Native text is authoritative; targeted verification is reserved for
    # absent/image-dominant evidence or a single isolated native token with no
    # surrounding field context.
    ambiguous_native_needs_verification = (
        ambiguity
        and identifier_role
        and (absent or image_dominant or region.native_span_count <= 1)
    )
    required = (
        absent
        or image_dominant
        or native_text_unreliable
        or (rotated and identifier_role)
        or ambiguous_native_needs_verification
        or (role == RegionRole.UNKNOWN and absent)
    )

    preprocessing = "adaptive_contrast" if region.low_contrast else "none"
    if image_dominant and not region.low_contrast:
        preprocessing = "adaptive_contrast"

    return RegionOcrNeed(
        region_id=region.region_id,
        role=role,
        required=required,
        reasons=tuple(reasons),
        uncertainties=tuple(dict.fromkeys(uncertainties)),
        preferred_preprocessing=preprocessing,
        preprocessing_version="ocr-preprocess-1",
        rotation_candidates=_rotation_candidates(region),
        priority=_ROLE_PRIORITY[role],
        preferred_dpi=t.fallback_dpi if (image_dominant or region.low_contrast) else t.preferred_dpi,
    )


def native_sufficiency(
    page: PageSignals,
    thresholds: OcrPolicyThresholds | None = None,
) -> tuple[bool, tuple[str, ...], tuple[UncertaintyClass, ...], tuple[RegionOcrNeed, ...]]:
    """Report whether native evidence is sufficient and why it may not be.

    The page-level character count is only one signal. A page with abundant body
    text still fails this check when a required region has no native spans, when
    the page is image-dominant, or when scan metadata contradicts a text layer.
    """

    t = thresholds or OcrPolicyThresholds()
    reasons: list[str] = []
    uncertainties: list[UncertaintyClass] = []

    has_enough_text = (
        page.native_char_count >= t.min_native_chars_page
        and page.native_span_count > 0
        and page.text_block_count > 0
    )
    if not has_enough_text:
        if page.native_span_count == 0:
            reasons.append("page has no native text spans")
            uncertainties.append(UncertaintyClass.NATIVE_ABSENT)
        elif not page.text_layer_present:
            reasons.append("page has no native text layer")
            uncertainties.append(UncertaintyClass.NATIVE_ABSENT)
        else:
            reasons.append("native text layer is sparse")
            uncertainties.append(UncertaintyClass.NATIVE_SPARSE)

    image_dominant = page.image_coverage_ratio >= t.image_dominant_ratio
    if image_dominant:
        reasons.append("page is image-dominant")
        uncertainties.append(UncertaintyClass.IMAGE_DOMINANT)

    if page.scan_metadata:
        reasons.append("page metadata indicates a scan")
        uncertainties.append(UncertaintyClass.SCAN_METADATA)

    if page.warnings:
        # Warnings from extraction are preserved as explicit uncertainty rather
        # than silently discarded.
        reasons.extend(f"extraction warning: {w}" for w in page.warnings)
        uncertainties.append(UncertaintyClass.NATIVE_GEOMETRY_UNRELIABLE)

    needs = tuple(region_need(r, t) for r in page.regions)
    required_needs = tuple(n for n in needs if n.required)
    for need in required_needs:
        reasons.append(f"region {need.region_id} requires OCR: {', '.join(need.reasons)}")
        uncertainties.extend(need.uncertainties)

    sufficient = has_enough_text and not image_dominant and not page.scan_metadata
    sufficient = sufficient and not required_needs and not page.warnings
    return (
        sufficient,
        tuple(dict.fromkeys(reasons)),
        tuple(dict.fromkeys(uncertainties)),
        needs,
    )


def _content_class(
    page: PageSignals,
    thresholds: OcrPolicyThresholds,
    has_enough_text: bool,
) -> PageContentClass:
    image_present = page.image_block_count > 0 or page.image_coverage_ratio > 0
    if not page.text_layer_present and not has_enough_text:
        if page.image_block_count == 0 and page.image_coverage_ratio <= 0:
            return PageContentClass.EMPTY
        if page.vector_path_count <= 0 and page.native_char_count < thresholds.raster_only_char_limit:
            return PageContentClass.RASTER_ONLY
        return PageContentClass.RASTER_DOMINANT
    if image_present and page.image_coverage_ratio >= thresholds.image_dominant_ratio:
        return PageContentClass.RASTER_DOMINANT
    if image_present:
        return PageContentClass.MIXED
    if page.text_layer_present:
        return PageContentClass.NATIVE_TEXT
    return PageContentClass.UNKNOWN


def assess_page(
    page: PageSignals,
    thresholds: OcrPolicyThresholds | None = None,
) -> PageAssessment:
    """Classify a page and decide whether OCR is required."""

    t = thresholds or OcrPolicyThresholds()
    sufficient, reasons, uncertainties, needs = native_sufficiency(page, t)
    content_class = _content_class(
        page,
        t,
        has_enough_text=(
            page.native_char_count >= t.min_native_chars_page
            and page.native_span_count > 0
            and page.text_block_count > 0
        ),
    )

    if content_class is PageContentClass.RASTER_ONLY:
        uncertainties = tuple(
            dict.fromkeys((*uncertainties, UncertaintyClass.RASTER_ONLY))
        )

    required_needs = tuple(n for n in needs if n.required)
    required_roles = tuple(dict.fromkeys(n.role for n in required_needs))
    ocr_required = not sufficient
    if ocr_required and not required_needs:
        # A sparse/raster page with no candidate regions still needs a full-page
        # or tiled fallback. A genuinely empty page has nothing to read, so OCR
        # is not applicable and the page remains explicitly unread.
        if content_class is PageContentClass.EMPTY:
            ocr_required = False
            reasons = (*reasons, "page is empty; OCR is not applicable")
            required_roles = ()
        else:
            required_roles = (RegionRole.BODY,)

    return PageAssessment(
        page_uid=page.page_uid,
        content_class=content_class,
        native_sufficient=sufficient,
        ocr_required=ocr_required,
        reasons=reasons,
        uncertainties=uncertainties,
        required_roles=required_roles,
        region_needs=needs,
    )


def _page_bbox(page: PageSignals) -> tuple[float, float, float, float]:
    return (
        0.0,
        0.0,
        float(page.page_width_pt or 0.0),
        float(page.page_height_pt or 0.0),
    )


def plan_tiles_with_status(
    bbox: tuple[float, float, float, float],
    *,
    dpi: int = 200,
    max_side_px: int = 2000,
    max_tile_pixels: int = 4_000_000,
    overlap_px: int = 100,
    max_tiles: int = 512,
) -> tuple[tuple[TileSpec, ...], bool, int]:
    """Plan bounded overlapping tiles and report whether the plan was cut.

    Returns ``(tiles, truncated, requested_count)``. The grid shape is computed
    arithmetically; only the bounded tile objects are materialised, so a
    maliciously large MediaBox cannot allocate millions of objects.
    """

    if max_side_px <= 0 or dpi <= 0:
        raise ValueError("max_side_px and dpi must be positive")
    if max_tiles < 1:
        raise ValueError("max_tiles must be >= 1")
    x0, y0, x1, y1 = bbox
    width_pt = max(0.0, x1 - x0)
    height_pt = max(0.0, y1 - y0)
    if width_pt <= 0 or height_pt <= 0:
        return (), False, 0

    width_px = max(1, int(round(width_pt / 72.0 * dpi)))
    height_px = max(1, int(round(height_pt / 72.0 * dpi)))
    tile_w = min(max_side_px, width_px)
    tile_h = min(max_side_px, height_px)

    # Respect a total-pixel cap in addition to the per-side cap.
    if tile_w * tile_h > max_tile_pixels and max_tile_pixels > 0:
        scale = math.sqrt(max_tile_pixels / float(tile_w * tile_h))
        tile_w = max(1, int(tile_w * scale))
        tile_h = max(1, int(tile_h * scale))

    overlap = max(0, min(overlap_px, tile_w - 1, tile_h - 1))
    step_w = max(1, tile_w - overlap)
    step_h = max(1, tile_h - overlap)
    cols = max(1, math.ceil((width_px - overlap) / step_w))
    rows = max(1, math.ceil((height_px - overlap) / step_h))
    requested = cols * rows
    truncated = requested > max_tiles

    tiles: list[TileSpec] = []
    index = 0
    for row in range(rows):
        if len(tiles) >= max_tiles:
            break
        for col in range(cols):
            if len(tiles) >= max_tiles:
                break
            px0 = col * step_w
            py0 = row * step_h
            px1 = min(px0 + tile_w, width_px)
            py1 = min(py0 + tile_h, height_px)
            if px1 <= px0 or py1 <= py0:
                continue
            tile = (
                x0 + (px0 / width_px) * width_pt,
                y0 + (py0 / height_px) * height_pt,
                x0 + (px1 / width_px) * width_pt,
                y0 + (py1 / height_px) * height_pt,
            )
            tiles.append(TileSpec(index=index, row=row, column=col, bbox=tile, overlap_px=overlap))
            index += 1
    return tuple(tiles), truncated, requested


def plan_tiles(
    bbox: tuple[float, float, float, float],
    *,
    dpi: int = 200,
    max_side_px: int = 2000,
    max_tile_pixels: int = 4_000_000,
    overlap_px: int = 100,
    max_tiles: int = 512,
) -> tuple[TileSpec, ...]:
    """Plan deterministic bounded tiles for a full-page OCR fallback."""

    tiles, _truncated, _requested = plan_tiles_with_status(
        bbox,
        dpi=dpi,
        max_side_px=max_side_px,
        max_tile_pixels=max_tile_pixels,
        overlap_px=overlap_px,
        max_tiles=max_tiles,
    )
    return tiles


def plan_ocr(
    page: PageSignals,
    thresholds: OcrPolicyThresholds | None = None,
    *,
    max_tiles: int = 512,
) -> OcrPlan:
    """Produce the deterministic OCR plan for a page.

    Region-first is the default. Full-page OCR is a fallback only for pages with
    little or no native text. Large full-page fallbacks are tiled.
    """

    t = thresholds or OcrPolicyThresholds()
    assessment = assess_page(page, t)
    if not assessment.ocr_required:
        return OcrPlan(
            page_uid=page.page_uid,
            mode=OcrMode.NONE,
            required=False,
            reasons=("native evidence is sufficient",),
            uncertainties=(),
        )

    required_needs = tuple(n for n in assessment.region_needs if n.required)
    region_by_id = {r.region_id: r for r in page.regions}

    if required_needs:
        plans: list[RegionPlan] = []
        for need in sorted(
            required_needs,
            key=lambda n: (n.priority, n.region_id),
        ):
            region = region_by_id[need.region_id]
            plans.append(
                RegionPlan(
                    region_id=need.region_id,
                    role=need.role,
                    bbox=region.bbox,
                    reason="; ".join(need.reasons) or "region requires OCR",
                    priority=need.priority,
                    preprocessing=need.preferred_preprocessing,
                    preprocessing_version=need.preprocessing_version,
                    rotation_candidates=need.rotation_candidates,
                    dpi=need.preferred_dpi,
                    uncertainty=need.uncertainties,
                )
            )
        return OcrPlan(
            page_uid=page.page_uid,
            mode=OcrMode.REGION,
            required=True,
            regions=tuple(plans),
            reasons=assessment.reasons,
            uncertainties=assessment.uncertainties,
        )

    bbox = _page_bbox(page)
    if bbox[2] <= 0 or bbox[3] <= 0:
        return OcrPlan(
            page_uid=page.page_uid,
            mode=OcrMode.FULL_PAGE,
            required=True,
            reasons=(*assessment.reasons, "page dimensions unavailable; full-page fallback"),
            uncertainties=assessment.uncertainties,
        )

    width_px = bbox[2] / 72.0 * t.preferred_dpi
    height_px = bbox[3] / 72.0 * t.preferred_dpi
    needs_tiling = (
        width_px * height_px > t.max_page_pixels
        or width_px > t.tile_max_side_px
        or height_px > t.tile_max_side_px
    )
    if needs_tiling:
        tiles, truncated, requested = plan_tiles_with_status(
            bbox,
            dpi=t.preferred_dpi,
            max_side_px=t.tile_max_side_px,
                max_tile_pixels=t.tile_max_pixels,
            overlap_px=t.tile_overlap_px,
            max_tiles=max_tiles,
        )
        return OcrPlan(
            page_uid=page.page_uid,
            mode=OcrMode.TILED,
            required=True,
            tiles=tiles,
            truncated=truncated,
            tiles_requested=requested,
            full_page_bbox=bbox,
            reasons=(
                *assessment.reasons,
                "full-page fallback is tiled to bound memory",
                *(
                    (
                        f"tile plan truncated at {max_tiles} of {requested} requested "
                        "tiles; unprocessed page area must remain unread",
                    )
                    if truncated
                    else ()
                ),
            ),
            uncertainties=assessment.uncertainties,
        )

    return OcrPlan(
        page_uid=page.page_uid,
        mode=OcrMode.FULL_PAGE,
        required=True,
        full_page_bbox=bbox,
        reasons=assessment.reasons,
        uncertainties=assessment.uncertainties,
    )


def ambiguity_classes(text: str) -> tuple[AmbiguityClass, ...]:
    """Return explicit confusable-character groups found in ``text``."""

    positions: dict[str, list[int]] = {}
    for index, ch in enumerate(text):
        entry = _CONFUSABLE_INDEX.get(ch)
        if entry is None:
            continue
        code, _characters, _alternatives = entry
        positions.setdefault(code, []).append(index)

    out: list[AmbiguityClass] = []
    for code, characters, alternatives in _CONFUSABLE_GROUPS:
        found = positions.get(code)
        if found:
            out.append(
                AmbiguityClass(
                    code=code,
                    characters=characters,
                    alternatives=alternatives,
                    positions=tuple(found),
                )
            )
    return tuple(out)


def ambiguity_variants(text: str, *, max_variants: int = 32) -> tuple[str, ...]:
    """Generate bounded, deterministic alternative readings.

    These are hypotheses for later matching against a collection lexicon. They
    must never be inserted into drawing identities or findings directly.
    """

    if max_variants <= 0:
        return ()
    classes = ambiguity_classes(text)
    if not classes:
        return (text,)

    # Only substitute characters that actually occur in the observed text.
    choices: list[tuple[str, ...]] = []
    for index, ch in enumerate(text):
        entry = _CONFUSABLE_INDEX.get(ch)
        if entry is None:
            choices.append((ch,))
            continue
        _code, _characters, alternatives = entry
        ordered = (ch, *[a for a in alternatives if a != ch])
        choices.append(ordered)

    variants: list[str] = []
    seen: set[str] = set()
    for combo in product(*choices):
        candidate = "".join(combo)
        if candidate in seen:
            continue
        seen.add(candidate)
        variants.append(candidate)
        if len(variants) >= max_variants:
            break
    return tuple(variants)


def _looks_like_identifier_token(text: str) -> bool:
    """A token that could plausibly be an engineering identifier.

    Ordinary label/body words contain confusable characters too ("SCALE",
    "REVISION", "NOTES"). Generating ambiguity variants for every such word is
    noise, not evidence. An identifier-like token contains at least one digit and
    at least one letter. Pure words and pure numbers are not identifier
    ambiguity candidates.
    """

    value = normalize_observation_text(text)
    if len(value) < 3 or len(value) > 80:
        return False
    if not any(ch.isdigit() for ch in value):
        return False
    if not any(ch.isalpha() for ch in value):
        return False
    return True


def contains_ambiguous_identifier(
    text: str, *, min_length: int = 3, require_identifier: bool = True
) -> bool:
    """Whether ``text`` is long enough and contains a confusable identifier.

    With ``require_identifier`` (the default) ordinary unrelated words are not
    treated as ambiguous identifiers. Callers that want raw character classes
    can pass ``require_identifier=False``.
    """

    if len(text) < min_length:
        return False
    if require_identifier and not _looks_like_identifier_token(text):
        return False
    return bool(ambiguity_classes(text))


def identifier_like_text(text: str, *, min_length: int = 3) -> bool:
    """Public predicate used by fusion to suppress label-word hypotheses."""

    return len(normalize_observation_text(text)) >= min_length and _looks_like_identifier_token(text)


def summarize_plan(plan: OcrPlan) -> dict:
    """Compact machine-readable summary for diagnostics and qualification."""

    return {
        "page_uid": plan.page_uid,
        "mode": plan.mode.value,
        "required": plan.required,
        "regions": len(plan.regions),
        "tiles": len(plan.tiles),
        "reasons": list(plan.reasons),
        "uncertainties": [u.value for u in plan.uncertainties],
        "policy_version": plan.policy_version,
    }


def iter_required_regions(needs: Iterable[RegionOcrNeed]) -> tuple[RegionOcrNeed, ...]:
    """Convenience helper for callers that only want required region needs."""

    return tuple(n for n in needs if n.required)


def regions_for_roles(
    needs: Sequence[RegionOcrNeed], roles: Iterable[RegionRole]
) -> tuple[RegionOcrNeed, ...]:
    """Filter needs by role without changing their order."""

    wanted = set(roles)
    return tuple(n for n in needs if n.role in wanted)
