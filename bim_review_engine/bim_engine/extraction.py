"""Deterministic PDF text and geometry extraction using PyMuPDF (fitz).

No OCR and no AI/vision processing happens here. Whatever native text and
geometry the PDF contains is preserved verbatim, including exact bounding
boxes and the page coordinate system metadata needed to interpret them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import fitz  # PyMuPDF

from .constants import (
    COORD_ORIGIN_TOPLEFT,
    COORD_UNIT_PT,
    MIN_NATIVE_TEXT_CHARS,
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
)


#: Smallest non-zero stroke width retained as an axis-aligned drawing line.
#: Real production sheets draw their dimension chains at exactly 0.283 pt
#: (0.1 mm); the former 0.3 pt cut-off silently discarded those chains and left
#: only the heavier element edges as candidates. Zero-width ``hair`` strokes are
#: still excluded because PDF producers use them for invisible text boxes.
MIN_SOLID_STROKE_WIDTH = 0.2

#: Coordinate-frame contract for every persisted detection coordinate (text
#: spans, vector primitives, chain footprints, annotation boxes). PyMuPDF's
#: ``get_text`` and ``get_cdrawings`` both report in the unrotated CropBox frame
#: with its origin at (0, 0); the desktop viewer applies CropBox and ``/Rotate``
#: when it renders. Detectors may *interpret* layout (title-block corner,
#: printed H/V orientation) in the displayed frame, but they must persist the
#: stored frame so evidence anchors keep resolving to the correct PDF location.
COORD_FRAME_CROPBOX_UNROTATED = "cropbox_unrotated"

_SUPPORTED_ROTATIONS = (0, 90, 180, 270)


class PdfOpenError(Exception):
    """Raised when a PDF cannot be opened or is not a usable PDF."""


@dataclass
class TextSpan:
    block_no: int
    line_no: int
    span_no: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    origin_x: float | None
    origin_y: float | None
    font: str | None
    size: float | None
    flags: int | None
    color: int | None
    ascender: float | None
    descender: float | None
    direction_x: float | None
    direction_y: float | None
    bidi: int | None
    char_count: int


@dataclass
class TextLine:
    block_no: int
    line_no: int
    x0: float
    y0: float
    x1: float
    y1: float
    span_count: int
    wmode: int | None
    direction_x: float | None
    direction_y: float | None


@dataclass
class TextBlock:
    block_no: int
    block_type: int
    x0: float
    y0: float
    x1: float
    y1: float
    image_width: int | None = None
    image_height: int | None = None


@dataclass
class PageExtraction:
    page_index: int
    width_pt: float
    height_pt: float
    mediabox: tuple[float, float, float, float]
    cropbox: tuple[float, float, float, float]
    rect: tuple[float, float, float, float]
    rotation: int
    #: Frame of ``vector_geometry`` and every stored text/evidence coordinate.
    vector_geometry_frame: str = COORD_FRAME_CROPBOX_UNROTATED
    blocks: list[TextBlock] = field(default_factory=list)
    lines: list[TextLine] = field(default_factory=list)
    spans: list[TextSpan] = field(default_factory=list)
    # A compact, deterministic subset of native vector primitives. It is stored
    # with the page so the tagged-dimension binder can associate printed values
    # with dimension lines, extension ticks, footprints and leaders without
    # reopening the PDF. Dashed strokes, non-zero solid axis-aligned strokes,
    # solid callout leaders, short diagonal extension ticks and small curves are
    # kept with exact path/item/seqno provenance. Zero-width hair strokes are
    # never footprint edges; curves are never straight edges.
    vector_geometry: list[dict[str, Any]] = field(default_factory=list)
    char_count: int = 0
    text_block_count: int = 0
    image_block_count: int = 0
    warnings: list[str] = field(default_factory=list)
    requires_alternative: bool = False

    @property
    def status(self) -> str:
        return (
            PAGE_ALTERNATIVE_REQUIRED
            if self.requires_alternative
            else PAGE_EXTRACTED
        )


@dataclass
class PdfInfo:
    """File-level information gathered when opening a PDF."""

    valid: bool
    page_count: int | None
    metadata: dict[str, Any]
    is_pdf: bool
    is_encrypted: bool
    needs_pass: bool
    error: str | None = None
    error_type: str | None = None


def _rect_tuple(rect: "fitz.Rect") -> tuple[float, float, float, float]:
    return (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))


def page_frame_size(page_row: object) -> tuple[float, float]:
    """Return the unrotated page frame used by stored text coordinates.

    ``page.get_text`` reports coordinates in the page's *unrotated* frame while
    ``page.rect`` swaps width/height when ``/Rotate`` is 90 or 270. Stored
    ``width_pt``/``height_pt`` are the display frame (needed by the viewer), so
    geometry consumers that compare against stored spans must use the CropBox
    frame instead. Falls back to the stored rect size when no CropBox is
    recorded.
    """
    def value(key: str) -> float | None:
        try:
            raw = page_row[key]
        except Exception:
            return None
        return float(raw) if raw is not None else None

    cx0, cy0 = value("crop_x0"), value("crop_y0")
    cx1, cy1 = value("crop_x1"), value("crop_y1")
    if None not in (cx0, cy0, cx1, cy1) and cx1 > cx0 and cy1 > cy0:
        return (float(cx1 - cx0), float(cy1 - cy0))
    width, height = value("width_pt"), value("height_pt")
    if width and height:
        return (float(width), float(height))
    return (0.0, 0.0)


@dataclass(frozen=True)
class PageCoordinateFrame:
    """Rigid mapping between the stored PDF frame and the displayed page.

    ``width``/``height`` are the unrotated CropBox dimensions. Stored coordinates
    (the frame of ``page.get_text`` and ``page.get_cdrawings``) have their origin
    at the CropBox top-left. Display coordinates apply the page's intrinsic
    ``/Rotate`` so that they describe the sheet as the reviewer sees it.

    The mapping is used only to interpret layout and orientation. Persisted
    evidence remains in the stored frame, which is the frame the viewer expects.
    """

    width: float
    height: float
    rotation: int = 0

    def __post_init__(self) -> None:
        try:
            rotation = int(self.rotation or 0) % 360
            width = float(self.width)
            height = float(self.height)
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid page frame") from exc
        if rotation not in _SUPPORTED_ROTATIONS:
            raise ValueError(f"unsupported page rotation: {rotation}")
        if not (width > 0.0 and height > 0.0):
            raise ValueError("page frame must have a positive size")
        object.__setattr__(self, "rotation", rotation)
        object.__setattr__(self, "width", width)
        object.__setattr__(self, "height", height)

    @property
    def display_width(self) -> float:
        return self.height if self.rotation in (90, 270) else self.width

    @property
    def display_height(self) -> float:
        return self.width if self.rotation in (90, 270) else self.height

    def to_display_point(self, x: float, y: float) -> tuple[float, float]:
        x = float(x)
        y = float(y)
        if self.rotation == 90:
            return (self.height - y, x)
        if self.rotation == 180:
            return (self.width - x, self.height - y)
        if self.rotation == 270:
            return (y, self.width - x)
        return (x, y)

    def to_stored_point(self, x: float, y: float) -> tuple[float, float]:
        x = float(x)
        y = float(y)
        if self.rotation == 90:
            return (y, self.height - x)
        if self.rotation == 180:
            return (self.width - x, self.height - y)
        if self.rotation == 270:
            return (self.width - y, x)
        return (x, y)

    def to_display_box(
        self, box: tuple[float, float, float, float]
    ) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = (float(value) for value in box)
        ax, ay = self.to_display_point(x0, y0)
        bx, by = self.to_display_point(x1, y1)
        return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))

    def to_stored_box(
        self, box: tuple[float, float, float, float]
    ) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = (float(value) for value in box)
        ax, ay = self.to_stored_point(x0, y0)
        bx, by = self.to_stored_point(x1, y1)
        return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))

    def to_display_direction(self, dx: float, dy: float) -> tuple[float, float]:
        dx = float(dx)
        dy = float(dy)
        if self.rotation == 90:
            return (-dy, dx)
        if self.rotation == 180:
            return (-dx, -dy)
        if self.rotation == 270:
            return (dy, -dx)
        return (dx, dy)

    def to_stored_direction(self, dx: float, dy: float) -> tuple[float, float]:
        dx = float(dx)
        dy = float(dy)
        if self.rotation == 90:
            return (dy, -dx)
        if self.rotation == 180:
            return (-dx, -dy)
        if self.rotation == 270:
            return (-dy, dx)
        return (dx, dy)

    def display_orientation(self, stored_orientation: str) -> str:
        """Map a stored-frame H/V label to the displayed page's H/V label."""
        orientation = str(stored_orientation or "").upper()
        if self.rotation in (90, 270):
            return "V" if orientation == "H" else "H" if orientation == "V" else orientation
        return orientation

    def stored_orientation(self, display_orientation: str) -> str:
        """Map a displayed H/V label back to the stored frame (same swap)."""
        return self.display_orientation(display_orientation)


def try_page_frame(
    width: float, height: float, rotation: int | None
) -> PageCoordinateFrame | None:
    """Build a frame, or ``None`` for malformed/unsupported geometry.

    Callers fail closed on ``None``: an unknown rotation never becomes rotation 0.
    """
    try:
        return PageCoordinateFrame(width=width, height=height, rotation=rotation or 0)
    except (TypeError, ValueError):
        return None


def open_document(path: str) -> "fitz.Document":
    """Open a PDF or raise :class:`PdfOpenError` with a precise reason."""
    try:
        doc = fitz.open(path)
    except Exception as exc:  # fitz raises several file-type specific errors
        raise PdfOpenError(
            f"{exc.__class__.__name__}: {exc}"
        ) from exc
    return doc


def read_document_info(path: str) -> PdfInfo:
    """Open a PDF just far enough to record identity-level metadata.

    Returns a :class:`PdfInfo` describing the document, or a failed one with a
    reason. This never raises for unreadable/corrupt/encrypted files.
    """
    try:
        doc = open_document(path)
    except PdfOpenError as exc:
        return PdfInfo(
            valid=False,
            page_count=None,
            metadata={},
            is_pdf=False,
            is_encrypted=False,
            needs_pass=False,
            error=str(exc),
            error_type="open_failed",
        )
    try:
        is_pdf = bool(doc.is_pdf)
        if not is_pdf:
            return PdfInfo(
                valid=False,
                page_count=None,
                metadata=dict(doc.metadata or {}),
                is_pdf=False,
                is_encrypted=bool(doc.is_encrypted),
                needs_pass=bool(doc.needs_pass),
                error="File is not a PDF",
                error_type="not_pdf",
            )
        try:
            page_count = int(doc.page_count)
        except Exception as exc:  # pragma: no cover - corrupt page tree
            return PdfInfo(
                valid=False,
                page_count=None,
                metadata=dict(doc.metadata or {}),
                is_pdf=True,
                is_encrypted=bool(doc.is_encrypted),
                needs_pass=bool(doc.needs_pass),
                error=f"page count failed: {exc.__class__.__name__}: {exc}",
                error_type="page_count_failed",
            )
        is_encrypted = bool(doc.is_encrypted)
        needs_pass = bool(doc.needs_pass)
        metadata = dict(doc.metadata or {})
        if needs_pass:
            return PdfInfo(
                valid=False,
                page_count=page_count,
                metadata=metadata,
                is_pdf=True,
                is_encrypted=is_encrypted,
                needs_pass=True,
                error="PDF is password protected (encrypted)",
                error_type="password_protected",
            )
        return PdfInfo(
            valid=True,
            page_count=page_count,
            metadata=metadata,
            is_pdf=True,
            is_encrypted=is_encrypted,
            needs_pass=False,
        )
    finally:
        doc.close()


def _extract_vector_geometry(page: "fitz.Page") -> list[dict[str, Any]]:
    """Preserve the compact native vector subset needed for dimension geometry.

    The subset is deliberately bounded and deterministic:

    * dashed strokes (dimension leaders, dashed element footprints);
    * short diagonal extension ticks;
    * solid axis-aligned strokes of non-zero width (dimension and extension
      lines), which real structural drawings use for most dimension chains;
    * rectangle/quad edges from native path items when they are dashed or are
      non-zero solid strokes of a plausible element size;
    * small curves, retained with their exact path/item provenance but never
      treated as straight footprint edges.

    Zero-width ``hair`` strokes are not persisted as footprint edges because
    text bounding boxes and other invisible artifacts are emitted that way.
    Curves, hatch fills, large decorative geometry and every other stroke are
    not persisted. Coordinates are verbatim PDF points; nothing is inferred.

    ``get_cdrawings()`` returns the same path/item content as
    ``get_drawings()`` but avoids constructing Python wrapper objects for every
    point, so it is materially faster on dense sheets. ``get_drawings()`` is a
    deterministic fallback.
    """
    out: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    bounded = False

    def point(value: Any) -> tuple[float, float]:
        if hasattr(value, "x"):
            return float(value.x), float(value.y)
        return float(value[0]), float(value[1])

    def add(
        kind: str,
        a: tuple[float, float],
        b: tuple[float, float],
        *,
        path_index: int,
        item_index: int,
        style: str,
        width: float,
        seqno: int | None,
        layer: str,
    ) -> None:
        nonlocal bounded
        x0, y0 = a
        x1, y1 = b
        key = (kind, round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))
        if key in seen:
            return
        seen.add(key)
        out.append(
            {
                "k": kind,
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "style": style,
                "w": width,
                "path": path_index,
                "item": item_index,
                "seqno": seqno,
                "layer": layer,
            }
        )
        if len(out) >= 150_000:  # defensive bound on pathological vector pages
            bounded = True

    def expand(kind: str, a, b, **kwargs) -> None:
        if bounded:
            return
        aa, bb = point(a), point(b)
        dx, dy = bb[0] - aa[0], bb[1] - aa[1]
        length = math.hypot(dx, dy)
        dashed = kwargs["style"] == "dashed"
        width = kwargs["width"]
        if kind == "line":
            if dashed:
                if length >= 4.0:
                    add("d", aa, bb, **kwargs)
            elif width >= MIN_SOLID_STROKE_WIDTH and length >= 4.0 and (
                abs(dy) < 0.6 or abs(dx) < 0.6
            ):
                add("s", aa, bb, **kwargs)
            elif width >= MIN_SOLID_STROKE_WIDTH and 8.0 <= length <= 240.0:
                # A solid callout/leader stroke. It is never a footprint edge
                # (only axis-aligned solid strokes are), but it may connect a
                # mark to a footprint when the drawing uses solid leaders.
                add("s", aa, bb, **kwargs)
            elif 2.0 <= length <= 14.0 and abs(abs(dx) - abs(dy)) <= 1.2:
                # A real extension tick may be zero-width; it can never be a
                # footprint edge, but it can still support a chain boundary.
                add("t", aa, bb, **kwargs)
            return
        if not (dashed or width >= MIN_SOLID_STROKE_WIDTH):
            return
        if 2.0 <= length <= 1600.0:
            add(kind, aa, bb, **kwargs)

    try:
        raw_drawings = page.get_cdrawings()
    except Exception:
        raw_drawings = page.get_drawings()

    for path_index, path in enumerate(raw_drawings):
        dashes = path.get("dashes")
        dashed = dashes not in (None, "", "[] 0")
        width = float(path.get("width") or 0.0)
        style = "dashed" if dashed else ("hair" if width <= 0.0 else "solid")
        seqno = path.get("seqno")
        try:
            seqno = int(seqno) if seqno is not None else None
        except (TypeError, ValueError):
            seqno = None
        layer = str(path.get("layer") or "")
        for item_index, item in enumerate(path.get("items", ())):
            if bounded:
                break
            kind = item[0]
            common = dict(
                path_index=path_index,
                item_index=item_index,
                style=style,
                width=width,
                seqno=seqno,
                layer=layer,
            )
            if kind == "l":
                expand("line", item[1], item[2], **common)
            elif kind == "re":
                rect = item[1]
                if hasattr(rect, "x0"):
                    x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
                else:
                    x0, y0, x1, y1 = (float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))
                if not (dashed or width >= MIN_SOLID_STROKE_WIDTH):
                    continue
                if not (2.0 <= (x1 - x0) <= 1600.0 and 2.0 <= (y1 - y0) <= 1600.0):
                    continue
                for a, b in (
                    ((x0, y0), (x1, y0)),
                    ((x1, y0), (x1, y1)),
                    ((x1, y1), (x0, y1)),
                    ((x0, y1), (x0, y0)),
                ):
                    add("d" if dashed else "s", a, b, **common)
            elif kind == "qu":
                quad = item[1]
                if hasattr(quad, "ul"):
                    points = [point(quad.ul), point(quad.ll), point(quad.lr), point(quad.ur)]
                else:
                    points = [point(p) for p in quad]
                    if len(points) == 4:
                        # cdrawings order is (ul, ll, ur, lr).
                        points = [points[0], points[1], points[3], points[2]]
                if len(points) != 4:
                    continue
                if not (dashed or width >= MIN_SOLID_STROKE_WIDTH):
                    continue
                for a, b in zip(points, points[1:] + points[:1]):
                    expand("line", a, b, **common)
            elif kind == "c":
                if width < MIN_SOLID_STROKE_WIDTH:
                    continue
                start, end = point(item[1]), point(item[4]) if len(item) > 4 else point(item[1])
                length = math.hypot(end[0] - start[0], end[1] - start[1])
                if 2.0 <= length <= 1600.0:
                    add("c", start, end, **common)
    out.sort(key=lambda g: (g["path"], g["item"], g["k"], g["x0"], g["y0"], g["x1"], g["y1"]))
    return out



def extract_page(
    doc: "fitz.Document",
    page_index: int,
    min_native_text_chars: int = MIN_NATIVE_TEXT_CHARS,
) -> PageExtraction:
    """Extract native text, geometry and diagnostics for one page.

    Raises whatever fitz raises for a corrupt page; the controller records that
    as an explicit per-page failure.
    """
    page = doc[page_index]
    rect = page.rect
    mediabox = _rect_tuple(page.mediabox)
    cropbox = _rect_tuple(page.cropbox)

    pe = PageExtraction(
        page_index=page_index,
        width_pt=float(rect.width),
        height_pt=float(rect.height),
        mediabox=mediabox,
        cropbox=cropbox,
        rect=_rect_tuple(rect),
        rotation=int(page.rotation),
    )

    data = page.get_text("dict")
    for block in data.get("blocks", []):
        btype = int(block.get("type", -1))
        bb = block.get("bbox", (0.0, 0.0, 0.0, 0.0))
        if btype == 0:
            pe.text_block_count += 1
            pe.blocks.append(
                TextBlock(
                    block_no=len(pe.blocks),
                    block_type=0,
                    x0=float(bb[0]),
                    y0=float(bb[1]),
                    x1=float(bb[2]),
                    y1=float(bb[3]),
                )
            )
            block_no = pe.blocks[-1].block_no
            for line_no, line in enumerate(block.get("lines", [])):
                lb = line.get("bbox", (0.0, 0.0, 0.0, 0.0))
                direction = line.get("dir", (1.0, 0.0))
                spans = line.get("spans", [])
                pe.lines.append(
                    TextLine(
                        block_no=block_no,
                        line_no=line_no,
                        x0=float(lb[0]),
                        y0=float(lb[1]),
                        x1=float(lb[2]),
                        y1=float(lb[3]),
                        span_count=len(spans),
                        wmode=int(line.get("wmode", 0)),
                        direction_x=float(direction[0]) if direction else None,
                        direction_y=float(direction[1]) if direction else None,
                    )
                )
                for span_no, span in enumerate(spans):
                    sb = span.get("bbox", (0.0, 0.0, 0.0, 0.0))
                    origin = span.get("origin", (None, None))
                    text = span.get("text", "") or ""
                    pe.spans.append(
                        TextSpan(
                            block_no=block_no,
                            line_no=line_no,
                            span_no=span_no,
                            text=text,
                            x0=float(sb[0]),
                            y0=float(sb[1]),
                            x1=float(sb[2]),
                            y1=float(sb[3]),
                            origin_x=float(origin[0]) if origin and origin[0] is not None else None,
                            origin_y=float(origin[1]) if origin and origin[1] is not None else None,
                            font=span.get("font"),
                            size=float(span["size"]) if span.get("size") is not None else None,
                            flags=int(span["flags"]) if span.get("flags") is not None else None,
                            color=int(span["color"]) if span.get("color") is not None else None,
                            ascender=float(span["ascender"]) if span.get("ascender") is not None else None,
                            descender=float(span["descender"]) if span.get("descender") is not None else None,
                            direction_x=float(direction[0]) if direction else None,
                            direction_y=float(direction[1]) if direction else None,
                            bidi=int(span["bidi"]) if span.get("bidi") is not None else None,
                            char_count=len(text),
                        )
                    )
                    pe.char_count += len(text)
        elif btype == 1:
            pe.image_block_count += 1
            pe.blocks.append(
                TextBlock(
                    block_no=len(pe.blocks),
                    block_type=1,
                    x0=float(bb[0]),
                    y0=float(bb[1]),
                    x1=float(bb[2]),
                    y1=float(bb[3]),
                    image_width=int(block.get("width", 0)) or None,
                    image_height=int(block.get("height", 0)) or None,
                )
            )

    if pe.char_count < min_native_text_chars:
        pe.requires_alternative = True
        if pe.char_count == 0:
            pe.warnings.append("no native text extracted")
        else:
            pe.warnings.append(
                f"insufficient native text ({pe.char_count} < {min_native_text_chars} chars)"
            )
        if pe.image_block_count:
            pe.warnings.append(
                f"page contains {pe.image_block_count} image block(s); visual processing may be required"
            )
    try:
        # ``get_cdrawings`` reports in the same unrotated CropBox frame as
        # ``get_text`` (verified for /Rotate 0/90/180/270 and non-zero CropBox
        # origins). No transform is applied here: the stored frame is the only
        # frame in which text and vector evidence can be associated safely.
        # Detectors interpret displayed orientation separately through
        # ``PageCoordinateFrame`` and persist these stored coordinates.
        pe.vector_geometry = _extract_vector_geometry(page)
        if pe.rotation:
            pe.warnings.append(
                "rotated page; native vector geometry preserved in the stored "
                "CropBox frame"
            )
    except Exception as exc:  # geometry is supporting evidence, never fatal
        pe.warnings.append(
            f"vector geometry unavailable ({exc.__class__.__name__}: {exc})"
        )
    return pe


__all__ = [
    "COORD_FRAME_CROPBOX_UNROTATED",
    "MIN_SOLID_STROKE_WIDTH",
    "PageCoordinateFrame",
    "PdfOpenError",
    "PdfInfo",
    "TextBlock",
    "TextLine",
    "TextSpan",
    "PageExtraction",
    "open_document",
    "page_frame_size",
    "read_document_info",
    "extract_page",
    "try_page_frame",
]
