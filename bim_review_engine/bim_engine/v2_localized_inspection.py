"""V2 Phase 9 — genuinely localized visual inspection (off by default).

A whole-page overview is for orientation only: small measurements, grid labels and
annotations cannot be read reliably from it, and the shipped validator quarantines
small text read from an overview (``overview_only_small_text``). This module adds a
**genuine bounded crop** regime so a justified follow-up can be read from a real
part of the source page:

* a deterministic, page-bound **region identity** derived from the source page and
  the crop geometry (so two different crops, or two pages, are never equivalent);
* a bounded, **padded and clamped** crop rendered through the shipped PyMuPDF
  renderer (:mod:`bim_engine.visual_rendering`), which already neutralises page
  rotation in memory and records the full coordinate transform;
* a **containment check** that a claimed reading actually falls inside the
  requested source region (the model's pixel coordinates are mapped back to PDF
  points through the render's transform; a reading outside the crop is not a
  localized reading of that region);
* an explicit distinction between an **overview** and a **localized-crop**
  acquisition, so the canonical materializer treats them as separate acquisitions
  and never mistakes an enlarged whole page for localized proof.

This module is **pure/read-only bar rendering**: it performs no network call,
imports no provider, and is only reached from the opt-in V2 DEV runtime. It
introduces no second renderer, no second scheduler and no second evidence model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from .index_store import stable_hash

LOCALIZED_INSPECTION_VERSION = "2.1.0"

#: The render regime of a genuine localized crop. This is an *existing* regime
#: already recognised by the shipped (frozen) short-label validator as
#: high-resolution/localized, so defining it here does not modify a frozen
#: artifact — a bounded crop rendered under it is trusted where a whole-page
#: overview is not.
LOCALIZED_RENDER_KIND = "region"
#: The render regime of a whole-page orientation render.
OVERVIEW_RENDER_KIND = "page_overview"

#: Default context bleed around a target element (~12.7 mm at 72 dpi), matching the
#: shipped tile overlap so adjacent annotation context is included.
DEFAULT_CONTEXT_PT = 36.0
#: The smallest crop the renderer will accept, kept above the renderer's own floor.
MIN_CROP_PT = 8.0

#: Wider context bleed for a *dimension* reading. Binding a value to the element it
#: measures needs the dimension line, its extension lines, the arrowheads and — most
#: importantly — the two bounding grid-axis labels, which sit at the ends of the
#: dimension geometry, not beside the number. A ~36 pt crop around a value contains
#: only the number (the exact live failure at revision ``e663f5c``: a correct value
#: with no binding evidence). ``150 pt`` (≈53 mm at 72 dpi) contains an entire
#: realistic grid bay — the fixture's 240 pt span has each endpoint ~120 pt from the
#: value — while remaining a bounded crop that is refused as whole-page when the
#: page is small (``is_whole_page``). The value is a bounded choice, not tuned to one
#: fixture: the geometric binding rule itself supports wider spans
#: (``v2_element_binding`` is crop-independent), but a span much wider than
#: ``2 x DIMENSION_CONTEXT_PT`` cannot fit in one crop and stays an unresolved
#: observation (a documented limitation, never a guess). Widening this constant
#: further is a policy decision to be measured live, not assumed here.
DIMENSION_CONTEXT_PT = 150.0


def context_pt_for_observation_type(observation_type: str | None) -> float:
    """The context bleed a localized crop of ``observation_type`` should carry.

    A dimension/value reading needs the surrounding grid geometry to be bindable;
    every other reading keeps the shipped default. Deterministic and pure.
    """
    if str(observation_type or "").strip().lower() == "dimension":
        return DIMENSION_CONTEXT_PT
    return DEFAULT_CONTEXT_PT

#: Corrective action (§2): the live qualification rendered a 72 pt crop at only
#: 120 dpi, i.e. ~121x121 px. That is too coarse for small dimension annotations and
#: is small enough that the model's own image-independent coordinate frame (its
#: observed ~512/1000 grid) completely swamps the supplied frame. Localized crops
#: are now rendered at a legible resolution so small engineering text is actually
#: readable, and the pixel dimensions stated to the model are large enough to be a
#: meaningful coordinate frame. Chosen from legibility, not from the smallest
#: possible payload; the total pixel count stays far below the provider's resize
#: budget, so the model receives exactly these pixels.
LOCALIZED_CROP_DPI = 300.0
#: A localized crop whose shorter side is below this is reported as marginal for
#: legibility (advisory; the crop is still rendered, but the plan records it).
MIN_LEGIBLE_CROP_PX = 220


def is_localized_kind(render_kind: str | None) -> bool:
    return str(render_kind or "").lower() == LOCALIZED_RENDER_KIND


def is_overview_kind(render_kind: str | None) -> bool:
    return str(render_kind or "").lower() in {OVERVIEW_RENDER_KIND, "overview"}


def _round4(bbox: Sequence[float]) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = (float(v) for v in bbox)
    return (round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))


@dataclass(frozen=True)
class LocalizedRegion:
    """A page-bound localized crop request (the source region of one inspection)."""

    page_uid: str
    region_key: str
    source_bbox: tuple[float, float, float, float]
    crop_bbox: tuple[float, float, float, float]
    reason: str
    subject_key: str | None = None
    page_bounds: tuple[float, float, float, float] | None = None

    @property
    def render_kind(self) -> str:
        return LOCALIZED_RENDER_KIND

    def contains_pdf(self, x: float | None, y: float | None, *, tol: float = 1.0) -> bool:
        """True when a *source* PDF coordinate lies inside the requested crop.

        This is the containment proof: a reading claimed at a coordinate outside
        the crop the model actually saw is not localized evidence of this region.
        """
        if x is None or y is None:
            return False
        x0, y0, x1, y1 = self.crop_bbox
        return (x0 - tol) <= float(x) <= (x1 + tol) and (y0 - tol) <= float(y) <= (y1 + tol)

    @property
    def area_pt2(self) -> float:
        x0, y0, x1, y1 = self.crop_bbox
        return max(0.0, x1 - x0) * max(0.0, y1 - y0)

    @property
    def is_whole_page(self) -> bool:
        """True when the crop covers the whole page frame, so it is NOT localized.

        A "crop" equal to the page is a whole-page render under a localized label;
        it must never be treated as localized proof (a stricter check than "higher
        resolution").
        """
        if self.page_bounds is None:
            return False
        return all(
            abs(self.crop_bbox[i] - self.page_bounds[i]) <= 0.5 for i in range(4)
        )

    def digest(self) -> str:
        return stable_hash(
            "v2-localized-region",
            LOCALIZED_INSPECTION_VERSION,
            self.page_uid,
            self.reason,
            *self.crop_bbox,
        )

    def to_dict(self) -> dict:
        return {
            "inspection_version": LOCALIZED_INSPECTION_VERSION,
            "page_uid": self.page_uid,
            "region_key": self.region_key,
            "source_bbox": list(self.source_bbox),
            "crop_bbox": list(self.crop_bbox),
            "reason": self.reason,
            "subject_key": self.subject_key,
            "render_kind": self.render_kind,
            "region_digest": self.digest(),
        }


def _clamp_bbox(
    bbox: tuple[float, float, float, float],
    bounds: tuple[float, float, float, float] | None,
) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = bbox
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    if bounds is not None:
        bx0, by0, bx1, by1 = bounds
        x0 = max(bx0, x0)
        y0 = max(by0, y0)
        x1 = min(bx1, x1)
        y1 = min(by1, y1)
    return (x0, y0, x1, y1)


def plan_localized_region(
    page_uid: str,
    *,
    reason: str,
    centre_pt: tuple[float, float] | None = None,
    source_bbox: Sequence[float] | None = None,
    context_pt: float = DEFAULT_CONTEXT_PT,
    min_pt: float = MIN_CROP_PT,
    bounds: Sequence[float] | None = None,
    subject_key: str | None = None,
) -> LocalizedRegion:
    """Plan a deterministic, page-bound, padded and clamped localized crop.

    Either an explicit ``source_bbox`` (the element's own region) or a ``centre_pt``
    (a point, e.g. a low-trust observation's coordinate) must be supplied. The crop
    is padded by ``context_pt`` on every side so adjacent annotation context is
    included (a crop is not trusted merely because it is higher-resolution), then
    clamped into ``bounds`` (the page frame) and grown to at least ``min_pt``.
    """
    if source_bbox is not None:
        x0, y0, x1, y1 = (float(v) for v in source_bbox)
    elif centre_pt is not None:
        cx, cy = (float(v) for v in centre_pt)
        x0 = y0 = 0.0
        x1 = y1 = 0.0
        x0 = cx - context_pt
        y0 = cy - context_pt
        x1 = cx + context_pt
        y1 = cy + context_pt
    else:
        raise ValueError("plan_localized_region requires source_bbox or centre_pt")

    # Pad an explicit source bbox by the context bleed on every side.
    if source_bbox is not None:
        x0 -= context_pt
        y0 -= context_pt
        x1 += context_pt
        y1 += context_pt

    x0, y0, x1, y1 = _clamp_bbox((x0, y0, x1, y1), tuple(bounds) if bounds else None)

    # Enforce a minimum size about the centre (never below the renderer's floor).
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if (x1 - x0) < min_pt:
        x0, x1 = cx - min_pt / 2.0, cx + min_pt / 2.0
    if (y1 - y0) < min_pt:
        y0, y1 = cy - min_pt / 2.0, cy + min_pt / 2.0
    x0, y0, x1, y1 = _clamp_bbox((x0, y0, x1, y1), tuple(bounds) if bounds else None)

    crop = _round4((x0, y0, x1, y1))
    src = _round4(tuple(source_bbox)) if source_bbox is not None else crop
    region_key = stable_hash(
        "v2-localized-region-key", str(page_uid or ""), LOCALIZED_INSPECTION_VERSION, *crop
    )
    return LocalizedRegion(
        page_uid=str(page_uid or ""),
        region_key=region_key,
        source_bbox=src,
        crop_bbox=crop,
        reason=str(reason or ""),
        subject_key=subject_key,
        page_bounds=_round4(tuple(bounds)) if bounds is not None else None,
    )


def render_localized_region(
    doc: Any,
    page_index: int,
    region: LocalizedRegion,
    *,
    dpi: float = LOCALIZED_CROP_DPI,
    max_pixels: int = 6_000_000,
):
    """Render the crop through the shipped renderer (real PyMuPDF, no network).

    The default dpi is :data:`LOCALIZED_CROP_DPI` (legibility-driven, §2 corrective
    action); callers may override it but the resolution is recorded in the render's
    transform and hence in the request identity.
    """
    from .visual_rendering import render_region

    return render_region(
        doc, page_index, region.page_uid, list(region.crop_bbox),
        dpi=dpi, max_pixels=max_pixels, render_kind=LOCALIZED_RENDER_KIND,
    )


def localized_crop_legibility(image: Any) -> dict:
    """A deterministic legibility record for one localized crop render."""
    try:
        width = int(getattr(image, "img_width"))
        height = int(getattr(image, "img_height"))
    except (TypeError, ValueError):
        return {"legible": False, "reason": "no render geometry"}
    short = min(width, height)
    return {
        "dpi": float(getattr(image, "dpi", 0.0) or 0.0),
        "img_width": width,
        "img_height": height,
        "short_side_px": short,
        "min_legible_px": MIN_LEGIBLE_CROP_PX,
        "legible": short >= MIN_LEGIBLE_CROP_PX,
        "inspection_version": LOCALIZED_INSPECTION_VERSION,
    }


def dispatch_acquisition(region: LocalizedRegion, image: Any) -> dict:
    """The acquisition provenance of a localized render (for the evidence identity)."""
    return {
        "image_sha256": str(getattr(image, "image_sha256", "") or ""),
        "render_kind": str(getattr(image, "render_kind", LOCALIZED_RENDER_KIND) or ""),
        "clip": list(getattr(image, "clip", region.crop_bbox) or region.crop_bbox),
    }


__all__ = [
    "LOCALIZED_INSPECTION_VERSION",
    "LOCALIZED_RENDER_KIND",
    "OVERVIEW_RENDER_KIND",
    "DEFAULT_CONTEXT_PT",
    "DIMENSION_CONTEXT_PT",
    "context_pt_for_observation_type",
    "MIN_CROP_PT",
    "LOCALIZED_CROP_DPI",
    "MIN_LEGIBLE_CROP_PX",
    "is_localized_kind",
    "is_overview_kind",
    "LocalizedRegion",
    "plan_localized_region",
    "render_localized_region",
    "localized_crop_legibility",
    "dispatch_acquisition",
]
