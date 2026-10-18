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
    blocks: list[TextBlock] = field(default_factory=list)
    lines: list[TextLine] = field(default_factory=list)
    spans: list[TextSpan] = field(default_factory=list)
    # A compact, deterministic subset of native vector primitives. It is stored
    # with the page so the tagged-dimension binder can associate printed chains
    # with dimension lines, extension ticks, footprints and leaders without
    # reopening the PDF. Only primitives that can carry dimension geometry are
    # kept (dashed strokes and short diagonal extension ticks).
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
    """Preserve only vector primitives that can carry dimension geometry.

    The binder needs two distinct primitives:

    * dashed strokes (``k="d"``), including diagonal leaders and the sides of a
      dashed element footprint;
    * short diagonal extension-line ticks (``k="t"``).

    Curves, hatch fills, axis-aligned solid strokes, text backgrounds and other
    decorative geometry are not preserved. Coordinates are verbatim PDF points;
    nothing is inferred here.
    """
    out: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    def add(kind: str, a, b) -> None:
        x0, y0, x1, y1 = float(a.x), float(a.y), float(b.x), float(b.y)
        key = (kind, round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))
        if key in seen:
            return
        seen.add(key)
        out.append({"k": kind, "x0": x0, "y0": y0, "x1": x1, "y1": y1})

    for path in page.get_drawings():
        dashed = path.get("dashes") not in (None, "", "[] 0")
        for item in path.get("items", ()):
            if item[0] == "re" and dashed:
                rect = item[1]
                corners = (
                    (fitz.Point(rect.x0, rect.y0), fitz.Point(rect.x1, rect.y0)),
                    (fitz.Point(rect.x1, rect.y0), fitz.Point(rect.x1, rect.y1)),
                    (fitz.Point(rect.x1, rect.y1), fitz.Point(rect.x0, rect.y1)),
                    (fitz.Point(rect.x0, rect.y1), fitz.Point(rect.x0, rect.y0)),
                )
                for a, b in corners:
                    add("d", a, b)
                continue
            if item[0] != "l":
                continue
            a, b = item[1], item[2]
            dx, dy = b.x - a.x, b.y - a.y
            length = math.hypot(dx, dy)
            if dashed:
                if length >= 8.0:
                    add("d", a, b)
                continue
            if 2.0 <= length <= 12.0 and abs(abs(dx) - abs(dy)) <= 0.9:
                add("t", a, b)
        if len(out) >= 120_000:  # defensive bound on pathological vector pages
            break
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
        if getattr(page, "rotation", 0):
            # The text and vector coordinates are stored in the page's native
            # space. A rotated page is preserved but not used for geometric
            # dimension binding, so a transform mistake can never fabricate an
            # association.
            pe.warnings.append(
                "rotated page; vector dimension binding is disabled for this page"
            )
        else:
            pe.vector_geometry = _extract_vector_geometry(page)
    except Exception as exc:  # geometry is supporting evidence, never fatal
        pe.warnings.append(
            f"vector geometry unavailable ({exc.__class__.__name__}: {exc})"
        )
    return pe


__all__ = [
    "PdfOpenError",
    "PdfInfo",
    "TextBlock",
    "TextLine",
    "TextSpan",
    "PageExtraction",
    "open_document",
    "read_document_info",
    "extract_page",
]
