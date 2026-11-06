"""Phase 4 PDF rendering and region extraction (PyMuPDF).

This module turns a stored source page into a pixel image that a visual model
can inspect, and — critically — keeps an exact mapping back to source PDF
coordinates so every model claim can be traced to the drawing.

Coordinate model
----------------
Stored Phase 1 text coordinates come from ``page.get_text("dict")`` and live in
the page's *unrotated* coordinate space. PyMuPDF's ``Page.get_pixmap(clip=...)``
however interprets ``clip`` in the *rotated* space whenever ``/Rotate`` is set.
To remove that ambiguity entirely, rendering here neutralises the page rotation
in memory (``page.set_rotation(0)``) before rendering. After that:

* the page frame is ``page.rect`` (the CropBox in unrotated space),
* ``clip`` and stored span coordinates share one coordinate system,
* a pixel maps back to PDF points by ``pdf = clip.origin + pixel / zoom``.

The source PDF is never modified: rotation is changed on an in-memory page
object only, and the document is closed without saving.

The renderer is deterministic and offline. It never uploads anything; it only
returns image bytes and metadata.
"""

from __future__ import annotations

import base64
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

from .constants import (
    DEFAULT_LABEL_HEIGHT_PT,
    DEFAULT_TILE_OVERLAP_PT,
    MIN_EFFECTIVE_LABEL_PX,
    PROVIDER_NORMALIZE_MAX_PIXELS,
    VTASK_PAGE_OVERVIEW,
)

DEFAULT_DPI = 144.0
MIN_RENDER_DPI = 36.0
# A1 at 150 dpi is ~4960x3508; cap total pixels so a single request never sends
# a needlessly huge sheet (the model API and cost both care).
DEFAULT_MAX_PIXELS = 8_000_000
IMAGE_FORMAT = "png"

# Hard cap on the number of tiles a single page is split into. Beyond this the
# plan is reported as incomplete rather than growing without bound.
MAX_PAGE_TILES = 64


class RenderError(Exception):
    """Raised when a page cannot be rendered."""


@dataclass
class RenderedImage:
    """One rendered bitmap plus the metadata needed to map it back to source."""

    page_uid: str
    page_index: int
    render_kind: str
    dpi: float
    zoom: float
    clip: tuple[float, float, float, float]
    page_rect: tuple[float, float, float, float]
    page_width: float
    page_height: float
    rotation: int
    cropbox: tuple[float, float, float, float]
    mediabox: tuple[float, float, float, float]
    img_width: int
    img_height: int
    image_bytes: bytes
    image_sha256: str
    approximate: bool = False

    # -- coordinate transforms ---------------------------------------------
    def pdf_to_pixel(self, x: float, y: float) -> tuple[float, float]:
        """Map a stored PDF point to a pixel in this image."""
        return ((x - self.clip[0]) * self.zoom, (y - self.clip[1]) * self.zoom)

    def pixel_to_pdf(self, px: float, py: float) -> tuple[float, float]:
        """Map a pixel in this image back to a stored PDF point."""
        return (self.clip[0] + px / self.zoom, self.clip[1] + py / self.zoom)

    def contains_pdf(self, x: float, y: float, tol: float = 0.5) -> bool:
        return (
            self.clip[0] - tol <= x <= self.clip[2] + tol
            and self.clip[1] - tol <= y <= self.clip[3] + tol
        )

    def within_page(self, x: float, y: float, tol: float = 0.5) -> bool:
        return (
            self.page_rect[0] - tol <= x <= self.page_rect[2] + tol
            and self.page_rect[1] - tol <= y <= self.page_rect[3] + tol
        )

    def pixel_within_image(self, px: float, py: float, tol: float = 1.0) -> bool:
        return -tol <= px <= self.img_width + tol and -tol <= py <= self.img_height + tol

    # -- provider-normalized coordinate transforms (Phase 4E.3) -------------
    #
    # A cloud vision provider downscales any submitted image whose total pixel
    # count exceeds its own budget (DeepSeek: ~1300x1300 = 1.69 Mpx, preserving
    # aspect ratio) *before* inference. The model therefore reports pixel
    # coordinates in the provider-normalized image, not in the PNG we rendered.
    # Mapping those pixels with the render zoom alone under-scales every
    # coordinate by the provider factor. These helpers expose the exact
    # provider-normalized transform so a model pixel maps to the right PDF point.
    @property
    def provider_scale(self) -> float:
        """The provider's downscale factor for this image (<= 1.0)."""
        total = float(self.img_width) * float(self.img_height)
        if total <= 0:
            return 1.0
        budget = float(PROVIDER_NORMALIZE_MAX_PIXELS)
        if budget <= 0 or total <= budget:
            return 1.0
        return math.sqrt(budget / total)

    @property
    def provider_zoom(self) -> float:
        """Effective zoom between model pixels and PDF points (render * provider)."""
        return self.zoom * self.provider_scale

    @property
    def provider_img_width(self) -> int:
        return int(round(self.img_width * self.provider_scale))

    @property
    def provider_img_height(self) -> int:
        return int(round(self.img_height * self.provider_scale))

    def provider_pixel_to_pdf(self, px: float, py: float) -> tuple[float, float]:
        """Map a provider-normalized model pixel back to a stored PDF point."""
        scale = self.provider_zoom
        if scale <= 0:
            return self.clip[0], self.clip[1]
        return (self.clip[0] + px / scale, self.clip[1] + py / scale)

    def pdf_to_provider_pixel(self, x: float, y: float) -> tuple[float, float]:
        scale = self.provider_zoom
        return ((x - self.clip[0]) * scale, (y - self.clip[1]) * scale)

    def pixel_within_provider_image(self, px: float, py: float, tol: float = 1.0) -> bool:
        return (
            -tol <= px <= self.provider_img_width + tol
            and -tol <= py <= self.provider_img_height + tol
        )

    def transform_metadata(self) -> dict:
        return {
            "clip": list(self.clip),
            "page_rect": list(self.page_rect),
            "zoom": self.zoom,
            "dpi": self.dpi,
            "img_width": self.img_width,
            "img_height": self.img_height,
            "rotation": self.rotation,
            "coord_origin": "top-left",
            "coord_unit": "pt",
            "image_sha256": self.image_sha256,
            "provider_scale": round(self.provider_scale, 6),
            "provider_img_width": self.provider_img_width,
            "provider_img_height": self.provider_img_height,
            "provider_zoom": round(self.provider_zoom, 6),
        }

    def image_data_uri(self) -> str:
        b64 = base64.b64encode(self.image_bytes).decode("ascii")
        return f"data:image/{IMAGE_FORMAT};base64,{b64}"


@dataclass
class PageFrame:
    """The renderable frame of one page after rotation neutralisation."""

    page_index: int
    rect: tuple[float, float, float, float]
    width: float
    height: float
    rotation: int
    cropbox: tuple[float, float, float, float]
    mediabox: tuple[float, float, float, float]
    _page: object = field(repr=False, default=None)


def _rect_tuple(rect) -> tuple[float, float, float, float]:
    return (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))


def open_document(path: str | Path) -> "fitz.Document":
    try:
        return fitz.open(str(path))
    except Exception as exc:  # fitz raises several file-type-specific errors
        raise RenderError(f"{exc.__class__.__name__}: {exc}") from exc


def open_page_frame(doc: "fitz.Document", page_index: int) -> PageFrame:
    """Load one page and report its *unrotated* coordinate frame.

    Stored text/vector coordinates always live in the page's unrotated CropBox
    frame, while ``Page.rect`` changes shape with ``/Rotate``. Reading that
    unrotated rectangle requires a rotation-neutralised page, so the rotation is
    suspended only for the read and restored before returning. The document is
    never left mutated: every render and every frame therefore reports the true
    source rotation even when several regions are rendered successively (or in
    reverse order) from one open document.
    """
    if page_index < 0 or page_index >= doc.page_count:
        raise RenderError(f"page index {page_index} out of range (0..{doc.page_count - 1})")
    page = doc[page_index]
    rotation = int(page.rotation)
    cropbox = _rect_tuple(page.cropbox)
    mediabox = _rect_tuple(page.mediabox)
    if rotation:
        # In-memory only; the document is never saved and the rotation is
        # restored in ``finally`` so the shared page object is not left mutated.
        page.set_rotation(0)
        try:
            rect = _rect_tuple(page.rect)
        finally:
            page.set_rotation(rotation)
    else:
        rect = _rect_tuple(page.rect)
    return PageFrame(
        page_index=page_index,
        rect=rect,
        width=float(rect[2] - rect[0]),
        height=float(rect[3] - rect[1]),
        rotation=rotation,
        cropbox=cropbox,
        mediabox=mediabox,
        _page=page,
    )


def clamp_rect(
    rect: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
    min_size: float = 4.0,
) -> tuple[float, float, float, float]:
    """Clamp a requested rect into the page frame, enforcing a minimum size."""
    x0, y0, x1, y1 = rect
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    fx0, fy0, fx1, fy1 = frame
    x0 = max(x0, fx0)
    y0 = max(y0, fy0)
    x1 = min(x1, fx1)
    y1 = min(y1, fy1)
    if x1 - x0 < min_size:
        cx = (x0 + x1) / 2.0
        x0 = max(fx0, cx - min_size / 2)
        x1 = min(fx1, x0 + min_size)
    if y1 - y0 < min_size:
        cy = (y0 + y1) / 2.0
        y0 = max(fy0, cy - min_size / 2)
        y1 = min(fy1, y0 + min_size)
    return (x0, y0, x1, y1)


def adaptive_zoom(
    width_pt: float, height_pt: float, dpi: float, max_pixels: int | None
) -> float:
    """Public wrapper for the render zoom chosen for a given region budget."""
    return _adaptive_zoom(width_pt, height_pt, dpi, max_pixels)


def _adaptive_zoom(
    width_pt: float, height_pt: float, dpi: float, max_pixels: int | None
) -> float:
    """Choose a render zoom, treating ``max_pixels`` as a hard cap.

    The pixel budget wins over the legibility floor: a page that is too large to
    render at the requested dpi within budget is tiled by :func:`plan_tiles`
    rather than rendered below the floor. A tiny absolute zoom floor only guards
    against a degenerate zero-size render.
    """
    zoom = dpi / 72.0
    if max_pixels and max_pixels > 0 and width_pt > 0 and height_pt > 0:
        max_zoom = math.sqrt(max_pixels / (width_pt * height_pt))
        zoom = min(zoom, max_zoom)
    if not max_pixels:
        zoom = max(zoom, MIN_RENDER_DPI / 72.0)
    return max(zoom, 4.0 / 72.0)


def render_clip(
    doc: "fitz.Document",
    page_index: int,
    page_uid: str,
    clip: tuple[float, float, float, float] | None = None,
    *,
    dpi: float = DEFAULT_DPI,
    render_kind: str = VTASK_PAGE_OVERVIEW,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
    approximate: bool = False,
) -> RenderedImage:
    """Render one page or one region to PNG bytes with a verified transform."""
    frame = open_page_frame(doc, page_index)
    clip = frame.rect if clip is None else clamp_rect(clip, frame.rect)
    width_pt = clip[2] - clip[0]
    height_pt = clip[3] - clip[1]
    if width_pt <= 0 or height_pt <= 0:
        raise RenderError(f"empty clip {clip}")
    zoom = _adaptive_zoom(width_pt, height_pt, dpi, max_pixels)
    page = frame._page
    # ``clip`` and stored coordinates share the unrotated CropBox frame, so the
    # page rotation is suspended for the duration of this one render only. The
    # shared document page is restored immediately afterwards, which keeps the
    # next region's rotation metadata and coordinates correct.
    neutralised = bool(frame.rotation)
    if neutralised:
        page.set_rotation(0)
    try:
        pix = page.get_pixmap(
            matrix=fitz.Matrix(zoom, zoom), clip=fitz.Rect(clip), alpha=False
        )
    except Exception as exc:  # pragma: no cover - fitz render failure
        raise RenderError(f"render failed: {exc.__class__.__name__}: {exc}") from exc
    finally:
        if neutralised:
            page.set_rotation(frame.rotation)
    data = pix.tobytes(IMAGE_FORMAT)
    sha = hashlib.sha256(data).hexdigest()
    return RenderedImage(
        page_uid=page_uid,
        page_index=page_index,
        render_kind=render_kind,
        dpi=round(zoom * 72.0, 3),
        zoom=zoom,
        clip=(float(clip[0]), float(clip[1]), float(clip[2]), float(clip[3])),
        page_rect=frame.rect,
        page_width=frame.width,
        page_height=frame.height,
        rotation=frame.rotation,
        cropbox=frame.cropbox,
        mediabox=frame.mediabox,
        img_width=int(pix.width),
        img_height=int(pix.height),
        image_bytes=data,
        image_sha256=sha,
        approximate=approximate,
    )


def render_page(
    doc: "fitz.Document",
    page_index: int,
    page_uid: str,
    *,
    dpi: float = DEFAULT_DPI,
    render_kind: str = VTASK_PAGE_OVERVIEW,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
) -> RenderedImage:
    return render_clip(
        doc, page_index, page_uid, None,
        dpi=dpi, render_kind=render_kind, max_pixels=max_pixels,
    )


def render_region(
    doc: "fitz.Document",
    page_index: int,
    page_uid: str,
    rect: tuple[float, float, float, float],
    *,
    dpi: float = DEFAULT_DPI,
    render_kind: str = VTASK_PAGE_OVERVIEW,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
    approximate: bool = False,
) -> RenderedImage:
    return render_clip(
        doc, page_index, page_uid, rect,
        dpi=dpi, render_kind=render_kind, max_pixels=max_pixels, approximate=approximate,
    )


def context_rect_around(
    frame_rect: tuple[float, float, float, float],
    cx: float,
    cy: float,
    *,
    context_pt: float = 260.0,
    min_pt: float = 220.0,
    aspect: float = 1.0,
) -> tuple[float, float, float, float]:
    """Build a contextual crop centred on an anchor without cutting context off.

    ``context_pt`` is the half-width supplied around the anchor; ``min_pt``
    guarantees a minimum window so small callouts still carry surrounding views.
    """
    half = max(context_pt, min_pt / 2.0)
    half_y = half / max(aspect, 0.05)
    rect = (cx - half, cy - half_y, cx + half, cy + half_y)
    return clamp_rect(rect, frame_rect, min_size=min_pt)


def render_around_anchor(
    doc: "fitz.Document",
    page_index: int,
    page_uid: str,
    cx: float,
    cy: float,
    *,
    context_pt: float = 260.0,
    dpi: float = DEFAULT_DPI,
    render_kind: str = VTASK_PAGE_OVERVIEW,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
    approximate: bool = False,
) -> RenderedImage:
    frame = open_page_frame(doc, page_index)
    rect = context_rect_around(frame.rect, cx, cy, context_pt=context_pt)
    return render_clip(
        doc, page_index, page_uid, rect,
        dpi=dpi, render_kind=render_kind, max_pixels=max_pixels, approximate=approximate,
    )


def plan_tiles(
    frame_rect: tuple[float, float, float, float],
    *,
    dpi: float = DEFAULT_DPI,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
    overlap_pt: float = 40.0,
) -> list[tuple[float, float, float, float]]:
    """Split a page into tiles when a single render would exceed ``max_pixels``.

    Returns the full page as a single tile when no split is needed. Tiles
    overlap slightly so an element on a tile boundary is not lost.
    """
    x0, y0, x1, y1 = frame_rect
    width = x1 - x0
    height = y1 - y0
    if not max_pixels or max_pixels <= 0 or width <= 0 or height <= 0:
        return [frame_rect]
    zoom = dpi / 72.0
    if width * zoom * height * zoom <= max_pixels:
        return [frame_rect]
    # Choose a grid whose per-tile pixel count fits the budget.
    tiles = 1
    while tiles < 64:
        tiles += 1
        tw = width / tiles
        th = height / tiles
        if tw * zoom * th * zoom <= max_pixels:
            break
    rects: list[tuple[float, float, float, float]] = []
    for r in range(tiles):
        for c in range(tiles):
            tx0 = x0 + c * width / tiles
            ty0 = y0 + r * height / tiles
            tx1 = x0 + (c + 1) * width / tiles
            ty1 = y0 + (r + 1) * height / tiles
            rects.append(
                clamp_rect(
                    (tx0 - overlap_pt, ty0 - overlap_pt, tx1 + overlap_pt, ty1 + overlap_pt),
                    frame_rect,
                )
            )
    return rects


# ---------------------------------------------------------------------------
# Adaptive, readability-driven render planning
# ---------------------------------------------------------------------------


def effective_label_height_px(
    label_height_pt: float,
    region_width_pt: float,
    region_height_pt: float,
    dpi: float,
    *,
    provider_max_pixels: int = PROVIDER_NORMALIZE_MAX_PIXELS,
) -> float:
    """Effective label height (px) *after* the provider's own image resize.

    The provider downscales any image whose total pixel count exceeds roughly a
    1300x1300 budget, preserving aspect ratio. Rendering at a higher dpi alone
    therefore does not help once a region is large: the provider simply throws
    the extra pixels away. This returns the label height the model actually sees,
    which is the only meaningful legibility measure for small engineering text.
    """
    if label_height_pt <= 0 or region_width_pt <= 0 or region_height_pt <= 0:
        return 0.0
    zoom = max(dpi, 0.001) / 72.0
    px = label_height_pt * zoom
    total = (region_width_pt * zoom) * (region_height_pt * zoom)
    if provider_max_pixels and provider_max_pixels > 0 and total > provider_max_pixels:
        px *= math.sqrt(provider_max_pixels / total)
    return px


@dataclass
class TilePlan:
    """One planned tile: its PDF rect and the label height it sustains."""

    rect: tuple[float, float, float, float]
    effective_label_px: float
    row: int = 0
    col: int = 0

    def to_dict(self) -> dict:
        return {
            "pdf_rect": list(self.rect),
            "effective_label_px": round(self.effective_label_px, 2),
            "row": self.row,
            "col": self.col,
        }


@dataclass
class RenderPlan:
    """Integrated rendering plan for one page.

    Selects an overview (context) and, when the overview is not legible enough
    for the smallest label on the page, a set of overlapping tiles that together
    give complete visual coverage at a readable label height.
    """

    frame: tuple[float, float, float, float]
    dpi: float
    overview: tuple[float, float, float, float]
    overview_zoom: float
    overview_effective_label_px: float
    overview_readable: bool
    label_height_pt: float
    target_effective_px: float
    tiles: list[TilePlan] = field(default_factory=list)
    complete: bool = True
    reason: str = ""

    @property
    def needs_tiling(self) -> bool:
        return len(self.tiles) > 1

    def to_dict(self) -> dict:
        return {
            "frame": list(self.frame),
            "dpi": self.dpi,
            "overview": list(self.overview),
            "overview_zoom": round(self.overview_zoom, 4),
            "overview_effective_label_px": round(self.overview_effective_label_px, 2),
            "overview_readable": self.overview_readable,
            "label_height_pt": self.label_height_pt,
            "target_effective_px": self.target_effective_px,
            "tile_count": len(self.tiles),
            "tiles": [t.to_dict() for t in self.tiles],
            "complete": self.complete,
            "reason": self.reason,
        }


def plan_render_regions(
    frame_rect: tuple[float, float, float, float],
    *,
    label_height_pt: float = DEFAULT_LABEL_HEIGHT_PT,
    target_effective_px: float = MIN_EFFECTIVE_LABEL_PX,
    dpi: float = DEFAULT_DPI,
    max_pixels: int | None = DEFAULT_MAX_PIXELS,
    overlap_pt: float = DEFAULT_TILE_OVERLAP_PT,
    provider_max_pixels: int = PROVIDER_NORMALIZE_MAX_PIXELS,
    max_tiles: int = MAX_PAGE_TILES,
) -> RenderPlan:
    """Plan a readable overview plus (if required) adaptive overlapping tiles.

    The tile grid is derived from the *effective* label readability after the
    provider's resize, the smallest label height measured on the page, and the
    render pixel budget — never from a hard-coded 3x3 grid.
    """
    x0, y0, x1, y1 = frame_rect
    width = max(0.0, x1 - x0)
    height = max(0.0, y1 - y0)
    label = label_height_pt if label_height_pt > 0 else DEFAULT_LABEL_HEIGHT_PT
    target = target_effective_px if target_effective_px > 0 else MIN_EFFECTIVE_LABEL_PX

    overview_zoom = _adaptive_zoom(width, height, dpi, max_pixels)
    overview_eff = effective_label_height_px(
        label, width, height, overview_zoom * 72.0, provider_max_pixels=provider_max_pixels
    )
    plan = RenderPlan(
        frame=(x0, y0, x1, y1),
        dpi=round(overview_zoom * 72.0, 3),
        overview=(x0, y0, x1, y1),
        overview_zoom=overview_zoom,
        overview_effective_label_px=overview_eff,
        overview_readable=overview_eff >= target,
        label_height_pt=label,
        target_effective_px=target,
    )
    if width <= 0 or height <= 0:
        plan.complete = False
        plan.reason = "empty page frame"
        return plan
    if plan.overview_readable:
        plan.tiles = [TilePlan(rect=(x0, y0, x1, y1), effective_label_px=overview_eff, row=0, col=0)]
        plan.reason = "overview sustains target effective label height"
        return plan

    # Derive the grid by searching for the smallest overlapping tile set whose
    # tiles each sustain the target effective label height. This accounts for
    # BOTH the provider's downscale budget AND the render max-pixels budget, so
    # it is never a hard-coded 3x3 grid.
    def _candidate_rects(cols: int, rows: int) -> list[tuple[float, float, float, float]]:
        rects: list[tuple[float, float, float, float]] = []
        for r in range(rows):
            for c in range(cols):
                tx0 = x0 + c * width / cols
                ty0 = y0 + r * height / rows
                tx1 = x0 + (c + 1) * width / cols
                ty1 = y0 + (r + 1) * height / rows
                rects.append(
                    clamp_rect(
                        (tx0 - overlap_pt, ty0 - overlap_pt, tx1 + overlap_pt, ty1 + overlap_pt),
                        plan.frame,
                    )
                )
        return rects

    def _tile_effective(rect) -> float:
        z = _adaptive_zoom(rect[2] - rect[0], rect[3] - rect[1], dpi, max_pixels)
        return effective_label_height_px(
            label, rect[2] - rect[0], rect[3] - rect[1], z * 72.0,
            provider_max_pixels=provider_max_pixels,
        )

    aspect_ratio = width / height if height else 1.0

    def _ordered_factor_pairs(n: int) -> list[tuple[int, int]]:
        pairs = set()
        for cols in range(1, n + 1):
            if n % cols == 0:
                pairs.add((cols, n // cols))
        return sorted(
            pairs,
            key=lambda cr: (
                abs((cr[0] / cr[1]) / aspect_ratio - 1.0) if aspect_ratio else 0.0,
                cr[0] * cr[1],
            ),
        )

    chosen: tuple[int, int] | None = None
    best_effort: tuple[int, int] | None = None
    best_min_eff = -1.0
    for n in range(1, max_tiles + 1):
        for cols, rows in _ordered_factor_pairs(n):
            rects = _candidate_rects(cols, rows)
            effs = [_tile_effective(r) for r in rects]
            min_eff = min(effs) if effs else 0.0
            if min_eff > best_min_eff:
                best_min_eff = min_eff
                best_effort = (cols, rows)
            if min_eff >= target:
                chosen = (cols, rows)
                break
        if chosen is not None:
            break

    if chosen is None:
        chosen = best_effort or (1, 1)
        plan.complete = False
        plan.reason = (
            f"no grid up to {max_tiles} tiles reaches the {target:.1f}px effective "
            f"label target (best {best_min_eff:.1f}px); coverage may be incomplete"
        )
    cols, rows = chosen
    rects = _candidate_rects(cols, rows)
    plan.tiles = [
        TilePlan(rect=rect, effective_label_px=_tile_effective(rect), row=i // cols, col=i % cols)
        for i, rect in enumerate(rects)
    ]
    if not plan.reason:
        plan.reason = (
            f"overview label height {overview_eff:.1f}px < target {target:.1f}px; "
            f"split into {cols}x{rows} overlapping tiles "
            f"(min tile label height {min(t.effective_label_px for t in plan.tiles):.1f}px)"
        )
    return plan


def tiles_cover_frame(
    tiles: list[tuple[float, float, float, float]],
    frame: tuple[float, float, float, float],
    *,
    tol: float = 0.5,
) -> bool:
    """True when the union of ``tiles`` covers the whole page frame.

    A coarse grid check: every grid cell centre of a 5x5 probe over the frame
    must fall inside at least one tile. This catches a dropped or missing tile.
    """
    x0, y0, x1, y1 = frame
    if x1 <= x0 or y1 <= y0:
        return False
    steps = 5
    for i in range(steps):
        for j in range(steps):
            cx = x0 + (x1 - x0) * (i + 0.5) / steps
            cy = y0 + (y1 - y0) * (j + 0.5) / steps
            inside = any(
                t[0] - tol <= cx <= t[2] + tol and t[1] - tol <= cy <= t[3] + tol
                for t in tiles
            )
            if not inside:
                return False
    return True


# ---------------------------------------------------------------------------
# Overlapping-observation merge (duplicate suppression across tile boundaries)
# ---------------------------------------------------------------------------


def _norm_label(value) -> str:
    if value is None:
        return ""
    import re

    return re.sub(r"[^0-9A-Za-z]", "", str(value)).upper()


def merge_region_observations(records: list[dict]) -> tuple[list[dict], int]:
    """Merge observations collected from overlapping tiles.

    Two records are treated as the same observation when they share a
    normalized ``text_seen`` / ``target_identifier`` and their PDF coordinates
    fall within ``spatial_tol_pt`` of each other (the overlap band). The first
    record wins; a merged count is returned so callers can report how many
    duplicates were suppressed. No source evidence is lost: the retained record
    keeps its original coordinates and the merge only removes redundant copies.
    """
    kept: list[dict] = []
    seen: list[tuple[str, str, float | None, float | None]] = []
    merged = 0
    spatial_tol_pt = 24.0
    for rec in records:
        key_text = _norm_label(rec.get("text_seen") or rec.get("target_identifier"))
        key_type = str(rec.get("observation_type") or "")
        px = rec.get("pdf_x")
        py = rec.get("pdf_y")
        duplicate = False
        for (t, k, ox, oy) in seen:
            if k != key_type or not key_text or t != key_text:
                continue
            if px is None or py is None or ox is None or oy is None:
                duplicate = True
                break
            if abs(px - ox) <= spatial_tol_pt and abs(py - oy) <= spatial_tol_pt:
                duplicate = True
                break
        if duplicate:
            merged += 1
            continue
        kept.append(rec)
        seen.append((key_text, key_type, px, py))
    return kept, merged


# ---------------------------------------------------------------------------
# Image persistence (controlled local storage)
# ---------------------------------------------------------------------------


def persist_render(image: RenderedImage, visual_dir: str | Path, visual_run_id: str) -> str:
    """Write a render to local engine storage; return a data-dir-relative path.

    Identical image bytes are written once (content-addressed by SHA-256), so a
    repeated pass does not duplicate confidential source material.
    """
    base = Path(visual_dir) / visual_run_id
    base.mkdir(parents=True, exist_ok=True)
    name = f"{image.image_sha256[:24]}_{image.render_kind}.{IMAGE_FORMAT}"
    path = base / name
    if not path.exists():
        path.write_bytes(image.image_bytes)
    return str(path)


def resolve_render_path(stored_path: str, data_dir: str | Path) -> Path:
    p = Path(stored_path)
    if p.is_absolute():
        return p
    return Path(data_dir) / p


__all__ = [
    "DEFAULT_DPI",
    "DEFAULT_MAX_PIXELS",
    "MAX_PAGE_TILES",
    "RenderError",
    "RenderedImage",
    "PageFrame",
    "TilePlan",
    "RenderPlan",
    "open_document",
    "open_page_frame",
    "adaptive_zoom",
    "clamp_rect",
    "render_clip",
    "render_page",
    "render_region",
    "render_around_anchor",
    "context_rect_around",
    "plan_tiles",
    "plan_render_regions",
    "effective_label_height_px",
    "tiles_cover_frame",
    "merge_region_observations",
    "persist_render",
    "resolve_render_path",
]
