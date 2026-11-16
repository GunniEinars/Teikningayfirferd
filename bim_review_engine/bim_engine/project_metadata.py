"""Local, evidence-backed project-metadata extraction.

This module exists for *project creation* (Phase 5B). It reads a small,
representative sample of the drawing folder and extracts the title-block fields
that are needed to pre-fill an Icelandic project form. It deliberately does NOT
run the full extraction/indexing pipeline and does NOT call any model. It may use
the already-qualified local OCR engine when the native text layer is absent or
does not establish a required title-block field.

Design rules:

* **Native first.** The deterministic PDF text layer always runs first and a
  native value is never replaced by an OCR reading.
* **Source-grounded only.** Every suggested value carries the file, page and the
  verbatim text span it came from. Nothing is invented.
* **Conflicts are preserved.** If sampled sheets disagree, all competing values
  are returned and the field is marked as conflicting; the caller must ask the
  user to confirm.
* **Untrusted text.** Title-block text is data, never instructions, and is never
  interpreted as a command.
* **Cheap.** At most ``limit`` PDFs are opened, one page each, using the same
  deterministic title-block parser as Phase 2.
"""

from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import fitz

from .messages import cat_metadata as PMM
from .messages import normalize_locale
from .profiles import detect_profile, get_profile, norm_identifier, titleblock_label_lookup
from .textgroups import SpanRef, group_text_runs
from .drawing_identity import extract_titleblock, filename_identifier
from .titleblock import label_key

# Title-block fields that are useful for project creation, in presentation order.
INTERESTING_FIELDS: tuple[str, ...] = (
    "project",
    "project_number",
    "discipline",
    "project_stage",
    "drawing_type",
    "company",
    "designer",
    "owner",
    "issue",
)

# Human labels for the fields we surface. The engine owns these so the frontend
# does not have to guess. EV-15B-2: the labels render from the message catalogue;
# the Icelandic dictionary keeps its exact former bytes and English is additive.
FIELD_LABELS_IS: dict[str, str] = {
    key: message().render("is") for key, message in PMM.FIELD_LABELS.items()
}
FIELD_LABELS_EN: dict[str, str] = {
    key: message().render("en") for key, message in PMM.FIELD_LABELS.items()
}

_MAX_SOURCE_TEXT = 160

# Fields that justify a local OCR pass when the native text layer did not
# establish them. Company/designer/owner/stage are useful but never worth OCR-ing
# an otherwise-readable sheet for on their own.
_OCR_REQUIRED_FIELDS: tuple[str, ...] = (
    "project",
    "project_number",
    "discipline",
    "drawing_number",
)
# OCR text is evidence, not verified native text. It may fill a missing field but
# can never outrank a native value, and its confidence is capped accordingly.
OCR_FIELD_CONFIDENCE_CEILING = 0.80
OCR_TITLEBLOCK_DPI = 200.0
OCR_TITLEBLOCK_RENDER_KIND = "project_metadata_titleblock"


class ProjectMetadataError(Exception):
    """Raised when a folder cannot be sampled at all."""


@dataclass
class SourceRef:
    rel_path: str
    page_index: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    # Where the value came from: ``pdf_text`` (deterministic text layer),
    # ``ocr`` (the pinned local OCR engine reading a rendered title-block crop)
    # or ``visual`` (a model reading a rendered crop). OCR and visual sources are
    # never treated as verified native text evidence.
    source_kind: str = "pdf_text"
    # How the value behind this reference was established (Phase 5B.3):
    #   ``exact_text``      – deterministic PDF text layer (default pdf_text)
    #   ``ocr_text``        – local OCR text through the existing title-block
    #                         parser; provisional relative to native text
    #   ``native_verified`` – a model proposal independently confirmed in the
    #                         same file's native text layer
    #   ``model_quote``     – only the model's own quotation supports the value;
    #                         provisional and requiring user confirmation
    verification: str = "exact_text"

    def to_dict(self) -> dict:
        return {
            "rel_path": self.rel_path,
            "page_index": self.page_index,
            "text": self.text[:_MAX_SOURCE_TEXT],
            "x0": round(self.x0, 2),
            "y0": round(self.y0, 2),
            "x1": round(self.x1, 2),
            "y1": round(self.y1, 2),
            "source_kind": self.source_kind,
            "verification": self.verification,
        }


@dataclass
class FieldValue:
    value: str
    sources: list[SourceRef] = field(default_factory=list)
    confidence: float = 0.8
    # ``pdf_text`` or ``ocr``. Used by aggregation so a native value always wins
    # over an OCR-only competing value.
    source_kind: str = "pdf_text"

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "confidence": round(self.confidence, 3),
            "source_kind": self.source_kind,
            "sources": [s.to_dict() for s in self.sources],
        }


@dataclass
class DraftField:
    key: str
    label_is: str
    value: str | None
    confidence: float
    sources: list[SourceRef]
    conflicts: list[str]
    complete: bool
    # Phase 5B.2: a visually inferred value is kept separate from verified PDF
    # text. ``visually_inferred`` is True only when the *value* itself came from
    # the model (a field that was missing from the text layer). When the PDF
    # already supplies a value, a visual reading is offered as
    # ``visual_value``/``visual_evidence`` and never silently replaces it.
    visually_inferred: bool = False
    visual_value: str | None = None
    visual_evidence: str | None = None
    visual_confidence: float | None = None
    # Phase 5B.3: how the visual reading relates to independent evidence:
    #   ``verified_native``    – the proposed value was independently found in
    #                            the source file's own native text layer
    #   ``provisional_model_quote`` – supported only by the model's own quote;
    #                            must be confirmed by the user
    #   ``conflicting_source`` – the PDF already established a different value
    #   ``None``               – no visual reading for this field
    visual_status: str | None = None
    # Provenance of the selected value: ``pdf_text`` when native text established
    # it (even if another sheet's OCR agrees), ``ocr`` when only local OCR did,
    # and ``None`` when the field has no value at all.
    source_kind: str | None = None

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "label_is": self.label_is,
            "label_en": FIELD_LABELS_EN.get(self.key),
            "value": self.value,
            "confidence": round(self.confidence, 3),
            "source_kind": self.source_kind,
            "sources": [s.to_dict() for s in self.sources],
            "conflicts": self.conflicts,
            "complete": self.complete,
            "visually_inferred": self.visually_inferred,
            "visual_value": self.visual_value,
            "visual_evidence": self.visual_evidence,
            "visual_confidence": (
                None if self.visual_confidence is None
                else round(self.visual_confidence, 3)
            ),
            "visual_status": self.visual_status,
        }


@dataclass
class ProjectMetadataDraft:
    source_root: str
    sampled: list[dict]
    pdf_count: int
    total_bytes: int
    fields: list[DraftField]
    drawing_numbers: list[dict]
    warnings: list[str]
    ai_used: bool = False
    ai_note: str | None = None
    # Truthful local-OCR accounting. An empty/absent object means OCR was not
    # requested; see ``to_dict`` for the convenience top-level flags.
    ocr: dict = field(default_factory=dict)
    #: The requested interface language (validated; default ``is``).
    locale: str = "is"
    #: Additive English siblings of ``warnings`` (computed per call, never stored).
    warnings_en: list[str] = field(default_factory=list)

    def field_map(self) -> dict[str, str | None]:
        return {f.key: f.value for f in self.fields}

    def to_dict(self) -> dict:
        return {
            "source_root": self.source_root,
            "pdf_count": self.pdf_count,
            "total_bytes": self.total_bytes,
            "sampled": self.sampled,
            "fields": [f.to_dict() for f in self.fields],
            "drawing_numbers": self.drawing_numbers,
            "warnings": self.warnings,
            "warnings_en": self.warnings_en,
            "locale": self.locale,
            "ai_used": self.ai_used,
            "ai_note": self.ai_note,
            "ocr": self.ocr,
            "ocr_requested": bool(self.ocr.get("requested", False)),
            "ocr_available": self.ocr.get("available"),
        }


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------


def discover_pdfs(root: Path) -> list[Path]:
    pdfs: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".pdf"):
                pdfs.append(Path(dirpath) / name)
    return pdfs


def sample_pdfs(pdfs: Sequence[Path], limit: int) -> list[Path]:
    """Evenly spread the sample across the (sorted) collection.

    The first and last drawings are always included so the sample covers the
    whole set, not just the front. Deterministic and order-stable.
    """
    if limit <= 0 or len(pdfs) <= limit:
        return list(pdfs)
    n = len(pdfs)
    if limit == 1:
        return [pdfs[0]]
    picked: list[Path] = []
    for i in range(limit):
        idx = round(i * (n - 1) / (limit - 1))
        candidate = pdfs[idx]
        if candidate not in picked:
            picked.append(candidate)
    return picked


# ---------------------------------------------------------------------------
# Span building
# ---------------------------------------------------------------------------


def _span_refs_from_page(page: "fitz.Page") -> list[SpanRef]:
    refs: list[SpanRef] = []
    data = page.get_text("dict")
    block_no = 0
    for block in data.get("blocks", []):
        if int(block.get("type", -1)) != 0:
            continue
        for line_no, line in enumerate(block.get("lines", [])):
            direction = line.get("dir", (1.0, 0.0))
            for span_no, span in enumerate(line.get("spans", [])):
                text = span.get("text", "") or ""
                if not text.strip():
                    continue
                bbox = span.get("bbox", (0.0, 0.0, 0.0, 0.0))
                refs.append(
                    SpanRef(
                        block_no=block_no,
                        line_no=line_no,
                        span_no=span_no,
                        text=text,
                        x0=float(bbox[0]),
                        y0=float(bbox[1]),
                        x1=float(bbox[2]),
                        y1=float(bbox[3]),
                        font=span.get("font"),
                        size=float(span["size"]) if span.get("size") is not None else None,
                        direction_x=float(direction[0]) if direction else 1.0,
                        direction_y=float(direction[1]) if direction else 0.0,
                    )
                )
        block_no += 1
    return refs


def _field_values_from_titleblock(
    tb: Any,
    pdf_path: Path,
    page_index: int,
    *,
    source_kind: str,
    confidence_ceiling: float | None = None,
) -> dict[str, FieldValue]:
    out: dict[str, FieldValue] = {}
    for key, fv in getattr(tb, "fields", {}).items():
        if key not in INTERESTING_FIELDS:
            continue
        value = (fv.value or "").strip()
        if not value:
            continue
        confidence = float(fv.confidence)
        if confidence_ceiling is not None:
            confidence = min(confidence, confidence_ceiling)
        src = SourceRef(
            rel_path=pdf_path.name,
            page_index=page_index,
            text=value,
            x0=float(fv.x0),
            y0=float(fv.y0),
            x1=float(fv.x1),
            y1=float(fv.y1),
            source_kind=source_kind,
            verification=("ocr_text" if source_kind == "ocr" else "exact_text"),
        )
        out[key] = FieldValue(
            value=value,
            sources=[src],
            confidence=confidence,
            source_kind=source_kind,
        )
    return out


def _drawing_number_from_titleblock(tb: Any) -> str | None:
    fv = getattr(tb, "fields", {}).get("drawing_number")
    if fv is None:
        return None
    value = (fv.value or "").strip()
    if not value:
        return None
    # The draft's drawing-number list uses the same normalized identity as the
    # filename grammar (soft hyphens/spacing are presentation, not identity).
    return norm_identifier(value) or None


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clamp_rect(
    rect: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
) -> tuple[float, float, float, float] | None:
    x0, y0, x1, y1 = rect
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    x0 = max(x0, frame[0])
    y0 = max(y0, frame[1])
    x1 = min(x1, frame[2])
    y1 = min(y1, frame[3])
    if x1 - x0 < 8.0 or y1 - y0 < 8.0:
        return None
    return (x0, y0, x1, y1)


def _titleblock_rect_from_frame(
    frame: tuple[float, float, float, float], profile: Any
) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = frame
    return _clamp_rect(
        (
            x0 + (x1 - x0) * float(profile.titleblock_fallback_x_frac),
            y0 + (y1 - y0) * float(profile.titleblock_fallback_y_frac),
            x1,
            y1,
        ),
        frame,
    ) or frame


def _display_titleblock_rect_unrotated(
    page: "fitz.Page",
    frame: tuple[float, float, float, float],
    profile: Any,
) -> tuple[float, float, float, float] | None:
    """Map the visible bottom-right title-block region to the unrotated frame.

    ``page.get_text`` and the title-block parser use the stored/unrotated frame;
    the page the operator sees may be rotated by ``/Rotate``. Rendering is
    rotation-neutral (``visual_rendering``), so a display-space crop must first be
    transformed back with PyMuPDF's exact derotation matrix.
    """
    rotation = int(getattr(page, "rotation", 0) or 0) % 360
    if rotation == 0:
        return None
    rect = page.rect
    display = fitz.Rect(
        rect.x0 + rect.width * float(profile.titleblock_fallback_x_frac),
        rect.y0 + rect.height * float(profile.titleblock_fallback_y_frac),
        rect.x1,
        rect.y1,
    )
    corners = [display.tl, display.tr, display.br, display.bl]
    mapped = [point * page.derotation_matrix for point in corners]
    unrotated = (
        min(p.x for p in mapped),
        min(p.y for p in mapped),
        max(p.x for p in mapped),
        max(p.y for p in mapped),
    )
    candidate = _clamp_rect(unrotated, frame)
    if candidate is None:
        return None
    # For a 180-degree page this can coincide with the unrotated fallback.
    if (
        abs(candidate[0] - frame[0] - (frame[2] - frame[0]) * float(profile.titleblock_fallback_x_frac)) < 1.0
        and abs(candidate[1] - frame[1] - (frame[3] - frame[1]) * float(profile.titleblock_fallback_y_frac)) < 1.0
    ):
        return None
    return candidate


@dataclass
class _OcrSession:
    requested: bool
    available: bool
    reason: str | None = None
    engine: Any | None = None
    engine_meta: dict = field(default_factory=dict)
    pages_attempted: int = 0
    pages_completed: int = 0
    pages_with_fields: int = 0
    inferences: int = 0
    regions_rendered: int = 0
    elapsed_ms: float = 0.0
    regions: list[dict] = field(default_factory=list)
    refusals: list[dict] = field(default_factory=list)

    def close(self) -> None:
        if self.engine is not None:
            try:
                self.engine.close()
            except Exception:  # noqa: BLE001 - cleanup must not mask the draft
                pass
            self.engine = None

    def summary(self) -> dict:
        return {
            "requested": True,
            "available": bool(self.available),
            "reason": self.reason,
            "engine": self.engine_meta.get("engine"),
            "engine_version": self.engine_meta.get("engine_version"),
            "manifest_id": self.engine_meta.get("manifest_id"),
            "model_sha256": self.engine_meta.get("composite_model_sha256"),
            "model_dir": self.engine_meta.get("model_dir"),
            "pages_attempted": int(self.pages_attempted),
            "pages_completed": int(self.pages_completed),
            "pages_with_fields": int(self.pages_with_fields),
            "inferences": int(self.inferences),
            "regions_rendered": int(self.regions_rendered),
            "elapsed_ms": round(float(self.elapsed_ms), 1),
            "regions": list(self.regions),
            "refusals": list(self.refusals),
            "persistent_cache": False,
        }


def _open_ocr_session(model_dir: Path | None = None) -> _OcrSession:
    """Open one verified local OCR session for the whole metadata draft.

    This reuses the existing build gate (``resolve_ocr_model_dir``) and the
    pinned model verification/doctor check. It never selects a provider and never
    downloads anything. A missing stack/model or an unqualified frozen build is
    reported honestly and the native draft remains usable.
    """
    try:
        from .ocr_engine import OcrEngine, OcrEngineConfig
        from .ocr_feature import resolve_ocr_model_dir
    except Exception as exc:  # noqa: BLE001 - OCR is optional for this path
        return _OcrSession(
            requested=True,
            available=False,
            reason=f"{type(exc).__name__}: {exc}",
        )

    requested_config: Any = None
    if model_dir is not None:
        class _RequestedConfig:
            pass

        requested_config = _RequestedConfig()
        requested_config.ocr_model_dir = Path(model_dir)
        requested_config.ocr_model_dir_requested = Path(model_dir)

    try:
        selected, refusal = resolve_ocr_model_dir(requested_config)
    except Exception as exc:  # noqa: BLE001
        return _OcrSession(
            requested=True,
            available=False,
            reason=f"{type(exc).__name__}: {exc}",
        )
    if refusal is not None:
        return _OcrSession(
            requested=True,
            available=False,
            reason=f"{refusal.code}: {refusal.message}",
        )

    engine = None
    try:
        engine = OcrEngine(
            OcrEngineConfig(
                model_dir=selected,
                num_threads=4,
                inter_op_threads=1,
            )
        )
        doctor = engine.doctor()
    except Exception as exc:  # noqa: BLE001 - local dependency/model failure
        if engine is not None:
            engine.close()
        return _OcrSession(
            requested=True,
            available=False,
            reason=f"{type(exc).__name__}: {exc}",
        )
    if not doctor.get("models_verified"):
        engine.close()
        return _OcrSession(
            requested=True,
            available=False,
            reason="pinned OCR model files are missing or do not match the manifest",
        )
    if not doctor.get("backend_available"):
        engine.close()
        return _OcrSession(
            requested=True,
            available=False,
            reason="the local OCR backend (rapidocr/onnxruntime) is unavailable",
        )
    return _OcrSession(
        requested=True,
        available=True,
        engine=engine,
        engine_meta={
            "engine": doctor.get("engine"),
            "engine_version": doctor.get("engine_version"),
            "manifest_id": doctor.get("manifest_id"),
            "composite_model_sha256": doctor.get("composite_model_sha256"),
            "model_dir": doctor.get("model_dir"),
        },
    )


@dataclass
class _PageTitleblock:
    fields: dict[str, FieldValue]
    drawing_number: str | None
    native_fields: dict[str, FieldValue]
    ocr_fields: dict[str, FieldValue]
    ocr_meta: dict


def _ocr_region(
    doc: "fitz.Document",
    *,
    page_index: int,
    page_uid: str,
    pdf_name: str,
    rect: tuple[float, float, float, float],
    profile: Any,
    frame_w: float,
    frame_h: float,
    session: _OcrSession,
    source_sha256: str,
    tag: str,
    page_rotation: int = 0,
) -> tuple[dict[str, FieldValue], str | None, tuple, list[dict]]:
    """OCR one candidate crop and run the existing title-block parser on it."""
    from .ocr_engine import OcrImage, OcrRequest
    from .ocr_evidence import observations_from_result
    from .ocr_fusion import observation_to_span
    from .visual_rendering import render_region

    records: list[dict] = []
    best_fields: dict[str, FieldValue] = {}
    best_drawing: str | None = None
    best_score: tuple = ()
    lookup = titleblock_label_lookup(profile)
    rendered = render_region(
        doc,
        page_index,
        page_uid,
        rect,
        dpi=OCR_TITLEBLOCK_DPI,
        render_kind=OCR_TITLEBLOCK_RENDER_KIND,
    )
    session.regions_rendered += 1
    image = OcrImage.from_rendered_image(rendered)

    # A rotated page may carry its content either upright in the stored frame
    # (rotation 0 is correct) or upright only in the displayed frame (a quarter
    # turn is needed). Try the upright read first and only expand when it did not
    # produce title-block evidence.
    rotations = [0]
    if int(page_rotation or 0) % 360 != 0:
        rotations = [0, 90, 180, 270]

    for rotation in rotations:
        started = time.perf_counter()
        try:
            result = session.engine.recognize(
                OcrRequest(
                    image=image,
                    region_id=f"{tag}:{page_uid}:{rotation}",
                    role="title_block",
                    source_file_sha256=source_sha256,
                    preprocessing="none",
                    pre_rotation_degrees=rotation,
                )
            )
        except Exception as exc:  # noqa: BLE001 - one failed attempt is not fatal
            session.refusals.append(
                {
                    "region": tag,
                    "page": page_uid,
                    "rotation": rotation,
                    "reason": f"{type(exc).__name__}: {exc}"[:300],
                }
            )
            records.append(
                {
                    "region": tag,
                    "rotation": rotation,
                    "status": "failed",
                    "error": f"{type(exc).__name__}",
                }
            )
            continue
        elapsed = (time.perf_counter() - started) * 1000.0
        session.inferences += 1
        observations = observations_from_result(
            result,
            role="title_block",
            region_key=f"{tag}:{page_uid}",
            page_index=page_index,
        )
        spans = [
            observation_to_span(observation, index)
            for index, observation in enumerate(observations)
        ]
        runs = group_text_runs(spans, profile)
        ocr_profile = profile
        detected = detect_profile([run.text for run in runs])
        if detected != profile.name:
            ocr_profile = get_profile(detected)
            runs = group_text_runs(spans, ocr_profile)
        tb = extract_titleblock(runs, ocr_profile, frame_w, frame_h)
        fields = _field_values_from_titleblock(
            tb,
            Path(pdf_name),
            page_index,
            source_kind="ocr",
            confidence_ceiling=OCR_FIELD_CONFIDENCE_CEILING,
        )
        drawing_number = _drawing_number_from_titleblock(tb)
        hits = sum(
            1
            for line in result.lines
            if label_key((line.raw_text or "").strip(), lookup) is not None
        )
        confidences = [float(line.confidence) for line in result.lines]
        mean_confidence = (
            sum(confidences) / len(confidences) if confidences else 0.0
        )
        score = (
            len(fields),
            1 if drawing_number else 0,
            hits,
            round(mean_confidence, 4),
            len(result.lines),
        )
        records.append(
            {
                "region": tag,
                "rotation": rotation,
                "status": ("text" if result.lines else "empty"),
                "lines": len(result.lines),
                "label_hits": hits,
                "fields": len(fields),
                "drawing_number": bool(drawing_number),
                "mean_confidence": round(mean_confidence, 3),
                "elapsed_ms": round(elapsed, 1),
            }
        )
        if not best_score or score > best_score:
            best_score = score
            best_fields = fields
            best_drawing = drawing_number
        # A strong upright read is enough; do not pay for every quarter turn.
        if rotation == 0 and (len(fields) >= 2 or hits >= 2):
            break
        if rotation != 0 and len(fields) >= 2:
            break
    return best_fields, best_drawing, best_score, records


def _ocr_page_titleblock(
    doc: "fitz.Document",
    *,
    page: "fitz.Page",
    page_index: int,
    page_uid: str,
    pdf_name: str,
    frame: tuple[float, float, float, float],
    frame_w: float,
    frame_h: float,
    profile: Any,
    session: _OcrSession,
    source_sha256: str,
) -> tuple[dict[str, FieldValue], str | None, dict]:
    started = time.perf_counter()
    page_rotation = int(getattr(page, "rotation", 0) or 0) % 360
    candidates: list[tuple[str, tuple[float, float, float, float]]] = [
        ("titleblock-unrotated", _titleblock_rect_from_frame(frame, profile))
    ]
    display_rect = _display_titleblock_rect_unrotated(page, frame, profile)
    if display_rect is not None:
        candidates.append(("titleblock-display-frame", display_rect))

    best_fields: dict[str, FieldValue] = {}
    best_drawing: str | None = None
    best_score: tuple = ()
    region_records: list[dict] = []
    for tag, rect in candidates:
        try:
            fields, drawing_number, score, records = _ocr_region(
                doc,
                page_index=page_index,
                page_uid=page_uid,
                pdf_name=pdf_name,
                rect=rect,
                profile=profile,
                frame_w=frame_w,
                frame_h=frame_h,
                session=session,
                source_sha256=source_sha256,
                tag=tag,
                page_rotation=page_rotation,
            )
        except Exception as exc:  # noqa: BLE001 - OCR must never break the draft
            session.refusals.append(
                {
                    "region": tag,
                    "page": page_uid,
                    "rotation": None,
                    "reason": f"{type(exc).__name__}: {exc}"[:300],
                }
            )
            region_records.append(
                {
                    "region": tag,
                    "status": "failed",
                    "error": f"{type(exc).__name__}",
                }
            )
            continue
        region_records.extend(records)
        if score and (not best_score or score > best_score):
            best_score = score
            best_fields = fields
            best_drawing = drawing_number
        # The stored/unrotated frame is authoritative for native spans and for
        # most /Rotate pages. Only pay for the display-frame candidate when the
        # first crop did not establish title-block fields.
        if best_score and (best_score[0] >= 2 or best_score[2] >= 2):
            break

    elapsed = (time.perf_counter() - started) * 1000.0
    session.elapsed_ms += elapsed
    session.pages_attempted += 1
    if any(record.get("status") in ("text", "empty") for record in region_records):
        session.pages_completed += 1
    if best_fields or best_drawing:
        session.pages_with_fields += 1
    session.regions.extend(region_records)
    return (
        best_fields,
        best_drawing,
        {
            "attempted": True,
            "regions": region_records,
            "fields": sorted(best_fields),
            "drawing_number": best_drawing,
            "elapsed_ms": round(elapsed, 1),
        },
    )


def _extract_page_titleblock(
    pdf_path: Path,
    *,
    page_index: int = 0,
    profile_name: str = "auto",
    ocr_session: _OcrSession | None = None,
    needed_fields: set[str] | None = None,
) -> _PageTitleblock:
    profile = get_profile(profile_name)
    needed = set(needed_fields if needed_fields is not None else _OCR_REQUIRED_FIELDS)
    doc = fitz.open(str(pdf_path))
    try:
        if page_index >= doc.page_count:
            return _PageTitleblock({}, None, {}, {}, {"attempted": False})
        page = doc[page_index]
        # Native spans are read before any OCR render. ``visual_rendering``
        # neutralises /Rotate in memory; reading native text first keeps that
        # operation from affecting the native evidence.
        spans = _span_refs_from_page(page)
        runs = group_text_runs(spans, profile)
        if not profile_name or profile_name == "auto":
            # Positive label evidence may select a specific profile; absence of
            # evidence stays general-purpose. ``auto`` never means Tekla.
            detected = detect_profile([r.text for r in runs])
            if detected != profile.name:
                profile = get_profile(detected)
                runs = group_text_runs(spans, profile)
        # ``page.get_text`` coordinates are in the unrotated frame; ``page.rect``
        # swaps width/height for /Rotate 90/270. Use the CropBox frame so the
        # title-block region is computed in the same coordinates as the spans.
        crop = page.cropbox
        frame = (
            float(crop.x0),
            float(crop.y0),
            float(crop.x1),
            float(crop.y1),
        )
        frame_w = float(crop.width) or float(page.rect.width)
        frame_h = float(crop.height) or float(page.rect.height)
        tb = extract_titleblock(runs, profile, frame_w, frame_h)
        native_fields = _field_values_from_titleblock(
            tb, pdf_path, page_index, source_kind="pdf_text"
        )
        native_number = _drawing_number_from_titleblock(tb)

        ocr_fields: dict[str, FieldValue] = {}
        ocr_number: str | None = None
        ocr_meta: dict = {"attempted": False}
        if ocr_session is not None and ocr_session.available:
            missing = {
                key
                for key in _OCR_REQUIRED_FIELDS
                if key != "drawing_number"
                and (not native_fields.get(key) or not native_fields[key].value)
            }
            # The drawing number is parsed by the same title block but is not an
            # INTERESTING_FIELDS entry; it is evidence all the same.
            if not native_number:
                missing.add("drawing_number")
            # OCR only while a field the draft still needs is missing on this
            # page. Once the sample has established the required metadata, later
            # image-only sheets are not OCR-ed just because they lack a text
            # layer. It is never used to overrule a native value or to resolve a
            # native conflict.
            should_ocr = bool(needed & missing)
            if should_ocr:
                try:
                    source_sha256 = _file_sha256(pdf_path)
                except Exception as exc:  # noqa: BLE001 - OCR never breaks native
                    ocr_session.pages_attempted += 1
                    ocr_session.refusals.append(
                        {
                            "region": "titleblock",
                            "page": f"{pdf_path.name}#{page_index}",
                            "reason": f"{type(exc).__name__}: {exc}"[:300],
                        }
                    )
                    ocr_meta = {
                        "attempted": True,
                        "regions": [],
                        "fields": [],
                        "elapsed_ms": 0.0,
                        "error": f"{type(exc).__name__}",
                    }
                else:
                    ocr_fields, ocr_number, ocr_meta = _ocr_page_titleblock(
                        doc,
                        page=page,
                        page_index=page_index,
                        page_uid=f"{pdf_path.name}#{page_index}",
                        pdf_name=pdf_path.name,
                        frame=frame,
                        frame_w=frame_w,
                        frame_h=frame_h,
                        profile=profile,
                        session=ocr_session,
                        source_sha256=source_sha256,
                    )

        combined = dict(native_fields)
        for key, value in ocr_fields.items():
            # Native text always wins; OCR only fills a genuinely missing field.
            combined.setdefault(key, value)
        return _PageTitleblock(
            fields=combined,
            drawing_number=native_number or ocr_number,
            native_fields=native_fields,
            ocr_fields=ocr_fields,
            ocr_meta=ocr_meta,
        )
    finally:
        doc.close()


def extract_titleblock_fields(
    pdf_path: Path,
    *,
    page_index: int = 0,
    profile_name: str = "auto",
    ocr: bool = False,
    ocr_model_dir: Path | None = None,
) -> tuple[dict[str, FieldValue], str | None]:
    """Extract title-block fields from one page.

    Returns ``(fields, rel_path)``. Native PDF text is always read first. With
    ``ocr=True`` the pinned local OCR engine may fill fields the text layer did
    not establish; it never replaces a native value. Never raises for a single
    unreadable file; callers treat an empty mapping as "nothing readable here".
    """
    session = _open_ocr_session(ocr_model_dir) if ocr else None
    try:
        result = _extract_page_titleblock(
            pdf_path,
            page_index=page_index,
            profile_name=profile_name,
            ocr_session=session,
            needed_fields=set(_OCR_REQUIRED_FIELDS),
        )
        return result.fields, str(pdf_path)
    finally:
        if session is not None:
            session.close()


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def _aggregate(field_samples: dict[str, list[FieldValue]]) -> list[DraftField]:
    fields: list[DraftField] = []
    for key in INTERESTING_FIELDS:
        samples = field_samples.get(key, [])
        # Group identical normalized values, preserving first-seen order.
        grouped: dict[str, list[FieldValue]] = {}
        order: list[str] = []
        for sample in samples:
            nk = norm_identifier(sample.value)
            if nk not in grouped:
                grouped[nk] = []
                order.append(nk)
            grouped[nk].append(sample)
        if not order:
            fields.append(
                DraftField(
                    key=key,
                    label_is=FIELD_LABELS_IS.get(key, key),
                    value=None,
                    confidence=0.0,
                    sources=[],
                    conflicts=[],
                    complete=False,
                )
            )
            continue
        # Native evidence always outranks an OCR-only reading. Within the
        # eligible groups the most common value wins; ties break by first-seen
        # order. A competing native value remains an explicit conflict.
        native_groups = {
            nk: any(sample.source_kind == "pdf_text" for sample in grouped[nk])
            for nk in order
        }
        eligible = [nk for nk in order if native_groups[nk]] or list(order)
        best_key = max(eligible, key=lambda k: (len(grouped[k]), -order.index(k)))
        best = grouped[best_key]
        # Keep only the distinct raw values from the winning group.
        raw_values: list[str] = []
        for sample in best:
            if sample.value not in raw_values:
                raw_values.append(sample.value)
        sources: list[SourceRef] = []
        for sample in best:
            for s in sample.sources:
                if s.rel_path not in {x.rel_path for x in sources}:
                    sources.append(s)
        conflicts = [grouped[k][0].value for k in order if k != best_key]
        complete = len(order) == 1 and len(sources) >= 1
        confidence = 0.85 if complete else (0.6 if len(order) > 1 else 0.5)
        source_kind = "pdf_text" if native_groups[best_key] else "ocr"
        if source_kind == "ocr":
            confidence = min(confidence, OCR_FIELD_CONFIDENCE_CEILING)
        fields.append(
            DraftField(
                key=key,
                label_is=FIELD_LABELS_IS.get(key, key),
                value=raw_values[0],
                confidence=confidence,
                sources=sources,
                conflicts=conflicts,
                complete=complete,
                source_kind=source_kind,
            )
        )
    return fields


def _field_label_message(key: str) -> "str | object":
    """The field-label message for a warning (falls back to the raw key)."""
    message = PMM.FIELD_LABELS.get(key)
    return message() if message is not None else str(key)


def _ocr_summary_for_draft(
    session: _OcrSession | None, fields: list[DraftField]
) -> dict:
    if session is None:
        message = PMM.OCR_NOT_REQUESTED()
        return {
            "requested": False,
            "available": None,
            "reason": None,
            "pages_attempted": 0,
            "pages_completed": 0,
            "pages_with_fields": 0,
            "inferences": 0,
            "filled_fields": [],
            "note_is": message.render("is"),
            "note_en": message.render("en"),
        }
    # Count only fields whose selected value is OCR-only. If another sheet's
    # native text supplied the same value, OCR was not necessary for that field.
    filled = [f.key for f in fields if f.source_kind == "ocr"]
    payload = session.summary()
    payload["filled_fields"] = filled
    if not session.available:
        message = PMM.OCR_UNAVAILABLE()
    elif session.pages_attempted == 0:
        message = PMM.OCR_NOT_NEEDED()
    elif not filled and session.pages_with_fields == 0:
        message = PMM.OCR_NO_VALUES()
    elif not filled:
        message = PMM.OCR_ONLY_DRAWING_NUMBER()
    else:
        message = PMM.OCR_FILLED(
            pages=session.pages_completed, fields=len(filled)
        )
    payload["note_is"] = message.render("is")
    payload["note_en"] = message.render("en")
    return payload


def build_project_draft(
    source_root: Path,
    *,
    limit: int = 8,
    profile_name: str = "auto",
    pages: int = 1,
    ocr: bool = False,
    ocr_model_dir: Path | None = None,
    locale: str = "is",
) -> ProjectMetadataDraft:
    """Build a source-grounded project-metadata draft from a drawing folder.

    ``ocr=True`` enables the existing pinned local OCR engine for pages whose
    native text layer does not establish a required title-block field. It never
    calls a provider, needs no API key/network and cannot replace native text.

    ``locale`` is the requested interface language (``is`` default); it is
    validated and echoed. Labels, local-OCR notes and warnings carry additive
    English siblings (``label_en``, ``note_en``, ``warnings_en``) that the
    interface can show; the Icelandic fields are unchanged.
    """
    locale = normalize_locale(locale)
    root = Path(source_root)
    if not root.is_dir():
        raise ProjectMetadataError(f"slóð er ekki mappa: {root}")

    pdfs = discover_pdfs(root)
    if not pdfs:
        raise ProjectMetadataError("engin PDF-teikning fannst í möppunni")

    total_bytes = 0
    for p in pdfs:
        try:
            total_bytes += p.stat().st_size
        except OSError:
            pass

    sample = sample_pdfs(pdfs, limit)
    field_samples: dict[str, list[FieldValue]] = {}
    sampled: list[dict] = []
    drawing_numbers: dict[str, int] = {}
    warnings: list[str] = []
    warnings_en: list[str] = []
    needed_fields: set[str] = set(_OCR_REQUIRED_FIELDS)
    session = _open_ocr_session(ocr_model_dir) if ocr else None

    try:
        for pdf_path in sample:
            entry = {
                "rel_path": pdf_path.name,
                "readable": False,
                "drawing_number": None,
                "fields": [],
            }
            try:
                result = _extract_page_titleblock(
                    pdf_path,
                    page_index=0,
                    profile_name=profile_name,
                    ocr_session=session,
                    needed_fields=needed_fields,
                )
                fields = result.fields
                entry["readable"] = True
                entry["fields"] = sorted(fields)
                entry["field_provenance"] = {
                    key: value.source_kind for key, value in fields.items()
                }
                entry["ocr"] = result.ocr_meta
                for key, fv in fields.items():
                    field_samples.setdefault(key, []).append(fv)
                # A printed title-block number wins over the filename guess. The
                # filename is only a fallback when neither native text nor OCR
                # produced a printed number.
                found_number = result.drawing_number
                if not found_number:
                    profile = get_profile(profile_name)
                    found_number = filename_identifier(pdf_path.name, profile)
                if found_number:
                    drawing_numbers[found_number] = drawing_numbers.get(found_number, 0) + 1
                    entry["drawing_number"] = found_number
                # Do not pay for OCR on later sheets once the metadata the draft
                # actually needs has been established. Native extraction and
                # conflict detection still run for every sampled sheet.
                for key in list(needed_fields):
                    if key == "drawing_number":
                        if found_number:
                            needed_fields.discard(key)
                    elif field_samples.get(key):
                        needed_fields.discard(key)
            except Exception as exc:  # noqa: BLE001 - a single bad file must not abort
                entry["error"] = f"{type(exc).__name__}: {exc}"
                warning = PMM.WARN_READ_FAILED(
                    name=pdf_path.name, error=type(exc).__name__
                )
                warnings.append(warning.render("is"))
                warnings_en.append(warning.render("en"))
            sampled.append(entry)
    finally:
        if session is not None:
            session.close()

    fields = _aggregate(field_samples)
    for f in fields:
        label = _field_label_message(f.key)
        if f.value is None:
            warning = PMM.WARN_FIELD_MISSING(label=label)
        elif f.conflicts:
            warning = PMM.WARN_FIELD_CONFLICT(
                label=label, value=f.value, conflicts=", ".join(f.conflicts)
            )
        else:
            continue
        warnings.append(warning.render("is"))
        warnings_en.append(warning.render("en"))

    ocr_payload = _ocr_summary_for_draft(session, fields)
    if ocr and session is not None:
        if not session.available:
            # A real reason is diagnostic data and is kept as received; only the
            # "unknown reason" wording differs between the languages.
            reason_is = session.reason or PMM.UNKNOWN_REASON().render("is")
            reason_en = session.reason or PMM.UNKNOWN_REASON().render("en")
            warnings.append(
                PMM.WARN_OCR_UNAVAILABLE(reason=reason_is).render("is")
            )
            warnings_en.append(
                PMM.WARN_OCR_UNAVAILABLE(reason=reason_en).render("en")
            )
        elif session.pages_attempted > 0 and not ocr_payload["filled_fields"]:
            warning = PMM.WARN_OCR_NO_VALUES()
            warnings.append(warning.render("is"))
            warnings_en.append(warning.render("en"))

    numbers = [
        {"identifier": ident, "count": count} for ident, count in sorted(drawing_numbers.items())
    ]

    return ProjectMetadataDraft(
        source_root=str(root.resolve()),
        pdf_count=len(pdfs),
        total_bytes=total_bytes,
        sampled=sampled,
        fields=fields,
        drawing_numbers=numbers,
        warnings=warnings,
        warnings_en=warnings_en,
        ocr=ocr_payload,
        locale=locale,
    )


__all__ = [
    "ProjectMetadataError",
    "ProjectMetadataDraft",
    "DraftField",
    "FieldValue",
    "SourceRef",
    "INTERESTING_FIELDS",
    "FIELD_LABELS_IS",
    "OCR_FIELD_CONFIDENCE_CEILING",
    "discover_pdfs",
    "sample_pdfs",
    "extract_titleblock_fields",
    "build_project_draft",
]
