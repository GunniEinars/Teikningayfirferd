"""EV-1A feasibility: change one printed native number in place, counts only.

The EV-1A phase asks whether a printed number can be changed inside a real PDF
copy without disturbing anything else, and whether the engine's own extractor
still reads the changed number as native text at the same place. This module
answers exactly that.

Privacy: stdout and the summary file carry counts, booleans and failure classes
only. The mutated value, the original value, page indices, file names and
bounding boxes go to a ledger file under ``%TEMP%`` that is never read back into
a report. Nothing here reads drawing text into a printed message.

This is a snapshot measurement tool, not production code. It reuses the
production extractor (:func:`bim_engine.extraction.extract_page`) for the final
check and PyMuPDF (the engine's own PDF library) for editing and rendering.

Usage:
    python snapshots/ev1/tools/mutate_pdf.py feasibility \
        --inventory snapshots/ev0/inventory.json \
        --work-root %TEMP%\\kilo\\ev1 \
        --per-family 40
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sqlite3
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

DB_FILENAME = "bim_review.sqlite3"

# Printed linear values the EV-0B census counted: dimensions, levels, cover and
# other explicit numeric property values, optionally with a millimetre/metre
# unit. Bare integers, decimals and signed levels all match.
_NUMERIC_VALUE_RE = re.compile(
    r"^\s*[+\-]?\d{1,6}(?:[.,]\d{1,4})?\s*(?:mm|cm|m|m2|m²)?\s*$",
    re.IGNORECASE,
)

_BASE14_EXACT = {
    "helvetica": "helv",
    "times": "tiro",
    "courier": "cour",
    "symbol": "symb",
    "zapfdingbats": "zadb",
}

# Not the original font: a standard font with the same metrics. Reported as a
# replacement, separately from a blind fallback.
_BASE14_METRIC = {
    "arial": "helv",
    "arialmt": "helv",
    "liberationsans": "helv",
    "timesnewroman": "tiro",
    "liberationserif": "tiro",
    "couriernew": "cour",
}


@dataclass
class MutationResult:
    """Records one mutation attempt. Contains no drawing text except in the ledger."""

    success: bool = False
    edit_saved: bool = False
    font_kept: bool = False
    font_source: str | None = None
    font_name: str | None = None
    font_original: str | None = None
    bbox_before: list[float] | None = None
    bbox_after: list[float] | None = None
    bbox_close: bool = False
    bbox_edges_within_2pt: bool = False
    bbox_origin_within_2pt: bool = False
    bbox_overlap_ratio: float | None = None
    native_text_found: bool = False
    engine_text_found: bool = False
    pixels_only_in_region: bool | None = None
    outside_diff_pixels: int | None = None
    outside_max_delta: int | None = None
    page_rotation: int = 0
    failure_reason: str | None = None

    def as_record(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _SpanMatch:
    text: str
    bbox: fitz.Rect
    origin: tuple[float, float]
    size: float
    font: str | None
    color: tuple[float, float, float]
    descender: float | None = None
    rotate: int = 0


def _clean_font_name(name: str | None) -> str:
    value = (name or "").strip().lower()
    # Strip a six-letter subset prefix such as ``ABCDEF+Arial``.
    if re.match(r"^[a-z]{6}\+", value):
        value = value.split("+", 1)[1]
    return value


def _font_family(name: str | None) -> str:
    value = _clean_font_name(name)
    for separator in ("-", ",", " "):
        if separator in value:
            value = value.split(separator, 1)[0]
    return value.strip()


def _has_style(name: str | None) -> bool:
    value = _clean_font_name(name)
    return any(token in value for token in ("bold", "italic", "oblique", "black", "heavy"))


def _find_span(page: "fitz.Page", bbox: Any, old_text: str, tol: float = 3.0) -> _SpanMatch | None:
    """Locate the native span whose text and box match the caller's evidence."""
    target = fitz.Rect(bbox)
    wanted = (old_text or "").strip()
    data = page.get_text("dict")
    best: tuple[float, _SpanMatch] | None = None
    for block in data.get("blocks", []):
        if int(block.get("type", -1)) != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = (span.get("text") or "").strip()
                if text != wanted:
                    continue
                rect = fitz.Rect(span.get("bbox", target))
                if (
                    abs(rect.x0 - target.x0) > tol
                    or abs(rect.y0 - target.y0) > tol
                    or abs(rect.x1 - target.x1) > tol
                    or abs(rect.y1 - target.y1) > tol
                ):
                    continue
                origin = span.get("origin") or (rect.x0, rect.y1)
                direction = line.get("dir", (1.0, 0.0)) or (1.0, 0.0)
                dx, dy = float(direction[0]), float(direction[1])
                rotate = 0
                if max(abs(dx), abs(dy)) > 0.9:
                    if abs(dx) >= abs(dy):
                        rotate = 0 if dx >= 0 else 180
                    else:
                        rotate = 90 if dy < 0 else 270
                match = _SpanMatch(
                    text=text,
                    bbox=rect,
                    origin=(float(origin[0]), float(origin[1])),
                    size=float(span.get("size") or 10.0),
                    font=span.get("font"),
                    color=_color_tuple(span.get("color")),
                    descender=float(span["descender"]) if span.get("descender") is not None else None,
                    rotate=rotate,
                )
                distance = abs(rect.x0 - target.x0) + abs(rect.y0 - target.y0)
                if best is None or distance < best[0]:
                    best = (distance, match)
    return best[1] if best else None


def _color_tuple(value: Any) -> tuple[float, float, float]:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return (0.0, 0.0, 0.0)
    return (
        ((number >> 16) & 0xFF) / 255.0,
        ((number >> 8) & 0xFF) / 255.0,
        (number & 0xFF) / 255.0,
    )


def _bbox_close(a: Any, b: Any, tol: float = 2.0) -> bool:
    if a is None or b is None:
        return False
    ra, rb = fitz.Rect(a), fitz.Rect(b)
    return all(abs(left - right) <= tol for left, right in ((ra.x0, rb.x0), (ra.y0, rb.y0), (ra.x1, rb.x1), (ra.y1, rb.y1)))


def _overlap_ratio(a: Any, b: Any) -> float:
    ra, rb = fitz.Rect(a), fitz.Rect(b)
    smaller = min(ra.get_area(), rb.get_area())
    if smaller <= 0:
        return 0.0
    intersection = ra & rb
    return float(intersection.get_area() / smaller) if not intersection.is_empty else 0.0


def _prepare_font(
    doc: "fitz.Document",
    page: "fitz.Page",
    span: _SpanMatch,
    font_dir: Path,
) -> tuple[str, bool, str | None, str | None, str | None]:
    """Return ``(font_name, font_kept, font_source, failure_class, font_file)``.

    The original embedded font is reused when PyMuPDF can extract it
    (TrueType/OpenType); the caller must insert it *after* redaction because
    ``apply_redactions`` rebuilds the page resources. A matching standard
    base-14 font is reused by name. Otherwise Helvetica is the same-size
    fallback and the font is replaced.
    """
    original = _clean_font_name(span.font)
    family = _font_family(span.font)
    if family in _BASE14_EXACT and not _has_style(span.font):
        return _BASE14_EXACT[family], True, "base14_same_family", None, None
    if family in _BASE14_EXACT:
        # A base-14 family, but the bold/italic weight is not reproduced by the
        # regular standard font: recorded as a replacement.
        return _BASE14_EXACT[family], False, "base14_style_dropped", None, None
    if family in _BASE14_METRIC:
        # Same-size standard substitute with matching metrics, but not the
        # original font: recorded as a replacement.
        return _BASE14_METRIC[family], False, "metric_compatible_substitute", None, None

    chosen: tuple | None = None
    if original:
        for font in page.get_fonts(full=True) or []:
            basefont = _clean_font_name(font[3] if len(font) > 3 else None)
            if not basefont:
                continue
            if basefont == original or basefont.endswith(original) or original.endswith(basefont):
                chosen = font
                break

    identity_hint = False
    if chosen is not None:
        font_type = str(chosen[2] or "").lower()
        basefont = str(chosen[3] or "").lower()
        identity_hint = "type0" in font_type or "identity" in basefont
        try:
            _name, ext, _ftype, buffer = doc.extract_font(int(chosen[0]))
        except Exception:  # noqa: BLE001 - a non-extractable font is a measured outcome
            ext, buffer = "", None
        if buffer and ext in {"ttf", "otf"}:
            try:
                font_dir.mkdir(parents=True, exist_ok=True)
                path = font_dir / f"font_{int(chosen[0])}.{ext}"
                path.write_bytes(buffer)
                return "EV1ORIG", True, "embedded", None, str(path)
            except Exception:  # noqa: BLE001 - fall back to a standard font
                pass

    return "helv", False, "base14_fallback", ("identity_h" if identity_hint else "subset_font"), None


def _render_page(pdf_path: Path, page_index: int, zoom: float) -> tuple["fitz.Pixmap", "fitz.Rect"]:
    """Render a page in the stored (unrotated) coordinate space."""
    with fitz.open(str(pdf_path)) as doc:
        page = doc[page_index]
        page.set_rotation(0)
        rect = page.rect
        pixmap = page.get_pixmap(
            matrix=fitz.Matrix(zoom, zoom),
            colorspace=fitz.csGRAY,
            alpha=False,
        )
    return pixmap, rect


def _outside_region_diff(
    before: "fitz.Pixmap",
    after: "fitz.Pixmap",
    rect: "fitz.Rect",
    bbox: Any,
    zoom: float,
    margin_pt: float,
) -> tuple[bool, int, int]:
    """Return ``(identical, differing_pixels, max_delta)`` outside bbox + margin."""
    if before.width != after.width or before.height != after.height:
        return False, -1, -1
    region = fitz.Rect(bbox)
    x0 = int(math.floor((region.x0 - rect.x0 - margin_pt) * zoom))
    y0 = int(math.floor((region.y0 - rect.y0 - margin_pt) * zoom))
    x1 = int(math.ceil((region.x1 - rect.x0 + margin_pt) * zoom))
    y1 = int(math.ceil((region.y1 - rect.y0 + margin_pt) * zoom))
    x0 = max(0, min(before.width, x0))
    x1 = max(0, min(before.width, x1))
    y0 = max(0, min(before.height, y0))
    y1 = max(0, min(before.height, y1))

    components = before.n
    row_bytes = before.width * components
    a_samples = before.samples
    b_samples = after.samples
    stride_a = before.stride
    stride_b = after.stride
    left = x0 * components
    right = x1 * components
    differing = 0
    max_delta = 0

    for y in range(before.height):
        a_row = a_samples[y * stride_a : y * stride_a + row_bytes]
        b_row = b_samples[y * stride_b : y * stride_b + row_bytes]
        if a_row == b_row:
            continue
        if y < y0 or y >= y1:
            segments = ((a_row, b_row),)
        else:
            segments = ((a_row[:left], b_row[:left]), (a_row[right:], b_row[right:]))
        for segment_a, segment_b in segments:
            if segment_a == segment_b:
                continue
            for index, value in enumerate(segment_a):
                other = segment_b[index]
                if value != other:
                    differing += 1
                    delta = abs(int(value) - int(other))
                    if delta > max_delta:
                        max_delta = delta
    return differing == 0, differing, max_delta


def _outside_region_identical(
    before: "fitz.Pixmap",
    after: "fitz.Pixmap",
    rect: "fitz.Rect",
    bbox: Any,
    zoom: float,
    margin_pt: float,
) -> bool:
    """True when every pixel outside ``bbox`` + margin is byte-identical."""
    identical, _differing, _max_delta = _outside_region_diff(
        before, after, rect, bbox, zoom, margin_pt
    )
    return identical


def replace_native_text(
    pdf_in: str | Path,
    pdf_out: str | Path,
    page_index: int,
    bbox: Any,
    old_text: str,
    new_text: str,
    *,
    zoom: float = 2.0,
    margin_pt: float = 8.0,
    font_dir: str | Path | None = None,
    verify_engine: bool = True,
) -> MutationResult:
    """Change one printed native number in place and measure the outcome.

    The span is redacted (text only; line art and images are preserved), the new
    text is inserted at the original baseline and size, and the result is
    re-extracted with PyMuPDF and with the production extractor. Records only;
    no drawing text is printed or returned outside the ledger record.
    """
    pdf_in = Path(pdf_in)
    pdf_out = Path(pdf_out)
    if pdf_in.resolve() == pdf_out.resolve():
        result = MutationResult(failure_reason="same_path_refused")
        return result
    font_dir = Path(font_dir) if font_dir is not None else pdf_out.parent / "fonts"
    result = MutationResult(bbox_before=[float(v) for v in fitz.Rect(bbox)])
    pdf_out.parent.mkdir(parents=True, exist_ok=True)

    try:
        before_pixmap, render_rect = _render_page(pdf_in, page_index, zoom)
    except Exception:  # noqa: BLE001 - render failure is a measured outcome
        result.failure_reason = "render_failed"
        return result

    doc = fitz.open(str(pdf_in))
    try:
        if page_index < 0 or page_index >= doc.page_count:
            result.failure_reason = "page_out_of_range"
            return result
        page = doc[page_index]
        result.page_rotation = int(page.rotation)
        span = _find_span(page, bbox, old_text)
        if span is None:
            result.failure_reason = "target_span_not_found"
            return result
        result.bbox_before = [float(v) for v in span.bbox]
        result.font_original = span.font

        font_name, font_kept, font_source, font_failure, font_file = _prepare_font(
            doc, page, span, font_dir
        )
        result.font_kept = font_kept
        result.font_source = font_source
        result.font_name = font_name

        point = fitz.Point(span.origin)
        size = max(1.0, span.size)
        page.add_redact_annot(span.bbox, fill=False)
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
            text=fitz.PDF_REDACT_TEXT_REMOVE,
        )
        if font_file:
            # The embedded font must be inserted after redaction: applying
            # redactions rebuilds the page resources and drops a font that was
            # added before it.
            try:
                inserted = page.insert_font(fontname="EV1ORIG", fontfile=font_file)
                if inserted:
                    font_name = str(inserted)
                else:
                    raise RuntimeError("font not inserted")
            except Exception:  # noqa: BLE001 - fall back to a standard font
                font_name = "helv"
                font_kept = False
                font_source = "base14_fallback"
                font_failure = font_failure or "subset_font"
        try:
            page.insert_text(
                point,
                new_text,
                fontsize=size,
                fontname=font_name,
                color=span.color,
                rotate=span.rotate,
            )
        except Exception:  # noqa: BLE001 - retry once with a standard font
            if font_source != "base14_fallback":
                font_name = "helv"
                font_kept = False
                font_source = "base14_fallback"
                font_failure = font_failure or "subset_font"
                page.insert_text(
                    point,
                    new_text,
                    fontsize=size,
                    fontname=font_name,
                    color=span.color,
                    rotate=span.rotate,
                )
            else:
                raise
        doc.save(str(pdf_out), garbage=1, deflate=True)
        result.edit_saved = pdf_out.exists() and pdf_out.stat().st_size > 0
        result.font_kept = font_kept
        result.font_source = font_source
        result.font_name = font_name
    except Exception:  # noqa: BLE001 - a broken edit is a measured outcome
        result.failure_reason = result.failure_reason or "edit_failed"
        return result
    finally:
        doc.close()

    if not result.edit_saved:
        result.failure_reason = result.failure_reason or "edit_not_saved"
        return result

    # Verify rendering and the changed text in the saved output.
    try:
        after_pixmap, _ = _render_page(pdf_out, page_index, zoom)
        (
            result.pixels_only_in_region,
            result.outside_diff_pixels,
            result.outside_max_delta,
        ) = _outside_region_diff(
            before_pixmap, after_pixmap, render_rect, result.bbox_before, zoom, margin_pt
        )
    except Exception:  # noqa: BLE001 - render verification failure is recorded
        result.pixels_only_in_region = None

    with fitz.open(str(pdf_out)) as out_doc:
        out_page = out_doc[page_index]
        wanted = (new_text or "").strip()
        candidates: list[tuple[fitz.Rect, tuple[float, float]]] = []
        for block in out_page.get_text("dict").get("blocks", []):
            if int(block.get("type", -1)) != 0:
                continue
            for line in block.get("lines", []):
                for candidate in line.get("spans", []):
                    if (candidate.get("text") or "").strip() == wanted:
                        origin = candidate.get("origin") or (0.0, 0.0)
                        candidates.append(
                            (
                                fitz.Rect(candidate.get("bbox")),
                                (float(origin[0]), float(origin[1])),
                            )
                        )
        result.native_text_found = bool(candidates)
        if candidates:
            closest_bbox, closest_origin = min(
                candidates,
                key=lambda item: math.hypot(
                    item[1][0] - span.origin[0], item[1][1] - span.origin[1]
                ),
            )
            result.bbox_after = [float(v) for v in closest_bbox]
            result.bbox_edges_within_2pt = _bbox_close(result.bbox_before, result.bbox_after)
            result.bbox_origin_within_2pt = (
                math.hypot(
                    closest_origin[0] - span.origin[0],
                    closest_origin[1] - span.origin[1],
                )
                <= 2.0
            )
            result.bbox_overlap_ratio = round(_overlap_ratio(span.bbox, closest_bbox), 3)
            # "At the same place within 2 pt": the printed baseline is within
            # 2 pt of the original and the boxes still overlap by at least half
            # of the smaller box. The strict edge test is recorded separately
            # because a fallback font can change the box height by a few points.
            result.bbox_close = bool(
                result.bbox_origin_within_2pt and (result.bbox_overlap_ratio or 0.0) >= 0.5
            )
        if verify_engine:
            try:
                from bim_engine.extraction import extract_page  # production extractor

                extraction = extract_page(out_doc, page_index)
                result.engine_text_found = any(
                    (item.text or "").strip() == wanted for item in extraction.spans
                ) or any(wanted and wanted in (item.text or "") for item in extraction.spans)
            except Exception:  # noqa: BLE001 - extractor failure is a measured outcome
                result.engine_text_found = False

    result.success = bool(
        result.edit_saved
        and result.native_text_found
        and result.bbox_close
        and result.pixels_only_in_region is True
        and result.engine_text_found
    )
    if not result.success:
        result.failure_reason = _classify_failure(result, font_failure)
    return result


def _classify_failure(result: MutationResult, font_failure: str | None) -> str:
    if not result.edit_saved:
        return "edit_failed"
    if not result.native_text_found or not result.engine_text_found:
        return "glyph_missing"
    if not result.bbox_close:
        return "bbox_moved"
    if result.pixels_only_in_region is not True:
        return "pixels_changed_outside_region"
    return font_failure or "other"


def _mutate_numeric(text: str) -> str | None:
    """Return a same-length numeric variant (last digit + 1, no carry)."""
    digits = [index for index, ch in enumerate(text) if ch.isdigit()]
    if not digits:
        return None
    index = digits[-1]
    replacement = str((int(text[index]) + 1) % 10)
    output = text[:index] + replacement + text[index + 1 :]
    return output if output != text else None


def _is_numeric_value(text: str) -> bool:
    return bool(_NUMERIC_VALUE_RE.match(text or ""))


# ---------------------------------------------------------------------------
# Feasibility measurement over the EV-0A disposable families
# ---------------------------------------------------------------------------


@dataclass
class FamilyFeasibility:
    family: str
    attempts: int = 0
    successes: int = 0
    edit_saved: int = 0
    native_text_found: int = 0
    bbox_close: int = 0
    pixels_clean: int = 0
    pixel_failures: int = 0
    pixel_failure_max_pixels: int = 0
    pixel_failure_max_delta: int = 0
    engine_text_found: int = 0
    font_kept: int = 0
    font_source_counts: dict[str, int] = field(default_factory=dict)
    failure_reason_counts: dict[str, int] = field(default_factory=dict)
    rotation_counts: dict[str, int] = field(default_factory=dict)
    skipped_reason: str | None = None

    def rate(self) -> float | None:
        return (self.successes / self.attempts) if self.attempts else None


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def _family_candidates(db_path: Path, limit: int) -> list[dict[str, Any]]:
    """Read up to ``limit`` annotation-backed numeric spans, spread over pages."""
    if not db_path.exists():
        return []
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        run_id = _latest_run(conn)
        if not run_id:
            return []
        rows = conn.execute(
            "SELECT da.page_uid, da.printed_text, da.text_bbox_json, rp.page_index, rf.rel_path "
            "FROM dimension_annotations da "
            "JOIN run_pages rp ON rp.page_uid = da.page_uid AND rp.run_id = da.run_id "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE da.run_id = ? AND da.printed_text IS NOT NULL "
            "AND TRIM(da.printed_text) <> '' AND da.text_bbox_json IS NOT NULL",
            (run_id,),
        ).fetchall()
    finally:
        conn.close()

    groups: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for row in rows:
        text = str(row["printed_text"]).strip()
        if not _is_numeric_value(text):
            continue
        try:
            bbox = [float(v) for v in json.loads(row["text_bbox_json"])]
        except Exception:  # noqa: BLE001 - an unparsable box is skipped
            continue
        if len(bbox) != 4 or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            continue
        key = (str(row["rel_path"]), int(row["page_index"]))
        groups.setdefault(key, []).append(
            {"rel_path": key[0], "page_index": key[1], "text": text, "bbox": bbox}
        )

    for items in groups.values():
        items.sort(key=lambda item: (item["bbox"][1], item["bbox"][0], item["text"]))

    ordered_keys = sorted(groups, key=lambda key: (key[1], key[0]))
    picked: list[dict[str, Any]] = []
    cursor = 0
    while len(picked) < limit and cursor < limit * 4:
        added = False
        for key in ordered_keys:
            if len(picked) >= limit:
                break
            items = groups.get(key) or []
            if cursor < len(items):
                picked.append(items[cursor])
                added = True
        if not added:
            break
        cursor += 1
    return picked


def _copy_document(source_root: Path, rel_path: str, work_src: Path, index: int) -> Path | None:
    source = source_root / rel_path
    if not source.is_file():
        return None
    work_src.mkdir(parents=True, exist_ok=True)
    target = work_src / f"doc_{index:05d}.pdf"
    if not target.exists():
        shutil.copy2(source, target)
    return target


def run_feasibility(inventory_path: Path, work_root: Path, per_family: int, out_path: Path) -> dict[str, Any]:
    inventory = json.loads(inventory_path.read_text(encoding="utf-8-sig"))
    summary: dict[str, Any] = {
        "phase": "EV-1A",
        "note": "Counts and failure classes only; mutated values are in the %TEMP% ledger.",
        "per_family_limit": per_family,
        "families": [],
    }
    ledger_path = work_root / "ledger.json"
    ledger: list[dict[str, Any]] = []
    work_root.mkdir(parents=True, exist_ok=True)

    for entry in inventory.get("families", []):
        family = str(entry.get("family"))
        stats = FamilyFeasibility(family=family)
        if not entry.get("indexed"):
            stats.skipped_reason = "not_indexed"
            summary["families"].append(stats.__dict__ | {"rate": None})
            continue
        pdf = entry.get("pdf") or {}
        if int(pdf.get("native_pages") or 0) == 0:
            stats.skipped_reason = "no_native_text_pages"
            summary["families"].append(stats.__dict__ | {"rate": None})
            continue
        data_root = entry.get("data_root")
        if not data_root:
            stats.skipped_reason = "no_disposable_data_root"
            summary["families"].append(stats.__dict__ | {"rate": None})
            continue
        data_dir = Path(data_root)
        source_root = data_dir.parent / "src"
        if not source_root.is_dir():
            stats.skipped_reason = "source_copy_missing"
            summary["families"].append(stats.__dict__ | {"rate": None})
            continue

        candidates = _family_candidates(data_dir / DB_FILENAME, per_family)
        if not candidates:
            stats.skipped_reason = "no_numeric_candidates"
            summary["families"].append(stats.__dict__ | {"rate": None})
            continue

        work_src = work_root / family / "src"
        work_mut = work_root / family / "mutated"
        font_dir = work_root / family / "fonts"
        copied: dict[str, Path] = {}
        attempt_index = 0
        for candidate in candidates:
            new_text = _mutate_numeric(candidate["text"])
            if new_text is None:
                continue
            rel_path = candidate["rel_path"]
            if rel_path not in copied:
                document = _copy_document(
                    source_root, rel_path, work_src, attempt_index
                )
                if document is None:
                    continue
                copied[rel_path] = document
            attempt_index += 1
            output = work_mut / f"mut_{attempt_index:04d}.pdf"
            result = replace_native_text(
                copied[rel_path],
                output,
                candidate["page_index"],
                candidate["bbox"],
                candidate["text"],
                new_text,
                font_dir=font_dir,
            )
            stats.attempts += 1
            stats.successes += int(result.success)
            stats.edit_saved += int(result.edit_saved)
            stats.native_text_found += int(result.native_text_found)
            stats.bbox_close += int(result.bbox_close)
            stats.pixels_clean += int(result.pixels_only_in_region is True)
            if result.pixels_only_in_region is not True:
                stats.pixel_failures += 1
                stats.pixel_failure_max_pixels = max(
                    stats.pixel_failure_max_pixels, int(result.outside_diff_pixels or 0)
                )
                stats.pixel_failure_max_delta = max(
                    stats.pixel_failure_max_delta, int(result.outside_max_delta or 0)
                )
            stats.engine_text_found += int(result.engine_text_found)
            stats.font_kept += int(result.font_kept)
            source_key = result.font_source or "unknown"
            stats.font_source_counts[source_key] = stats.font_source_counts.get(source_key, 0) + 1
            rotation_key = str(result.page_rotation)
            stats.rotation_counts[rotation_key] = stats.rotation_counts.get(rotation_key, 0) + 1
            if result.failure_reason:
                stats.failure_reason_counts[result.failure_reason] = (
                    stats.failure_reason_counts.get(result.failure_reason, 0) + 1
                )
            ledger.append(
                {
                    "family": family,
                    "source_rel_path": rel_path,
                    "page_index": candidate["page_index"],
                    "old_text": candidate["text"],
                    "new_text": new_text,
                    "result": result.as_record(),
                }
            )
            print(
                f"{family}: attempt {stats.attempts} "
                f"success={result.success} font_kept={result.font_kept} "
                f"pixels={'ok' if result.pixels_only_in_region is True else result.pixels_only_in_region} "
                f"engine={'ok' if result.engine_text_found else 'no'} "
                f"failure={result.failure_reason or '-'}",
                flush=True,
            )

        summary["families"].append(stats.__dict__ | {"rate": stats.rate()})

    ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    summary["ledger_written"] = True
    summary["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("feasibility", help="Measure mutation feasibility over the EV-0A families.")
    p.add_argument("--inventory", required=True)
    p.add_argument("--work-root", required=True)
    p.add_argument("--per-family", type=int, default=40)
    p.add_argument("--out", default=None)

    args = parser.parse_args(argv)
    if args.command == "feasibility":
        work_root = Path(args.work_root)
        out_path = Path(args.out) if args.out else work_root / "feasibility-summary.json"
        summary = run_feasibility(Path(args.inventory), work_root, args.per_family, out_path)
        totals = {
            "families_with_attempts": sum(1 for f in summary["families"] if f["attempts"]),
            "attempts": sum(f["attempts"] for f in summary["families"]),
            "successes": sum(f["successes"] for f in summary["families"]),
        }
        print(json.dumps(totals, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
