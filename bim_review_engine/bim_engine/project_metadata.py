"""Local, evidence-backed project-metadata extraction.

This module exists for *project creation* (Phase 5B). It reads a small,
representative sample of the drawing folder and extracts the title-block fields
that are needed to pre-fill an Icelandic project form. It deliberately does NOT
run the full extraction/indexing pipeline and does NOT call any model.

Design rules:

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

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

import fitz

from .profiles import detect_profile, get_profile, norm_identifier
from .textgroups import SpanRef, group_text_runs
from .drawing_identity import extract_titleblock, filename_identifier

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

# Human labels (Icelandic) for the fields we surface. The engine owns these so
# the frontend does not have to guess.
FIELD_LABELS_IS: dict[str, str] = {
    "project": "Heiti verkefnis",
    "project_number": "Verknúmer",
    "discipline": "Fagsvið / AD",
    "project_stage": "Verkefnastig",
    "drawing_type": "Tegund teikningar (fagsvið | svæði | tegund)",
    "company": "Fyrirtæki",
    "designer": "Hönnuður",
    "owner": "Eigandi",
    "issue": "Útgáfa",
}

_MAX_SOURCE_TEXT = 160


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
    # Where the value came from: ``pdf_text`` (deterministic text layer) or
    # ``visual`` (a model reading a rendered crop). A visual source is never
    # treated as verified text evidence.
    source_kind: str = "pdf_text"
    # How the value behind this reference was established (Phase 5B.3):
    #   ``exact_text``      – deterministic PDF text layer (default pdf_text)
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

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "confidence": round(self.confidence, 3),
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

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "label_is": self.label_is,
            "value": self.value,
            "confidence": round(self.confidence, 3),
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
            "ai_used": self.ai_used,
            "ai_note": self.ai_note,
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


def extract_titleblock_fields(
    pdf_path: Path, *, page_index: int = 0, profile_name: str = "auto"
) -> tuple[dict[str, FieldValue], str | None]:
    """Extract title-block fields from one page.

    Returns ``(fields, rel_path)``. Never raises for a single unreadable file;
    callers treat an empty mapping as "nothing readable here".
    """
    profile = get_profile(profile_name)
    doc = fitz.open(str(pdf_path))
    try:
        if page_index >= doc.page_count:
            return {}, None
        page = doc[page_index]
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
        frame_w = float(crop.width) or float(page.rect.width)
        frame_h = float(crop.height) or float(page.rect.height)
        tb = extract_titleblock(runs, profile, frame_w, frame_h)
        out: dict[str, FieldValue] = {}
        for key, fv in tb.fields.items():
            if key not in INTERESTING_FIELDS:
                continue
            value = fv.value.strip()
            if not value:
                continue
            src = SourceRef(
                rel_path=pdf_path.name,
                page_index=page_index,
                text=value,
                x0=fv.x0,
                y0=fv.y0,
                x1=fv.x1,
                y1=fv.y1,
            )
            out[key] = FieldValue(value=value, sources=[src], confidence=fv.confidence)
        return out, str(pdf_path)
    finally:
        doc.close()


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
        # Most common value wins; ties broken by first-seen order.
        best_key = max(order, key=lambda k: (len(grouped[k]), -order.index(k)))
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
        fields.append(
            DraftField(
                key=key,
                label_is=FIELD_LABELS_IS.get(key, key),
                value=raw_values[0],
                confidence=confidence,
                sources=sources,
                conflicts=conflicts,
                complete=complete,
            )
        )
    return fields


def build_project_draft(
    source_root: Path,
    *,
    limit: int = 8,
    profile_name: str = "auto",
    pages: int = 1,
) -> ProjectMetadataDraft:
    """Build a source-grounded project-metadata draft from a drawing folder."""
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

    for pdf_path in sample:
        entry = {
            "rel_path": pdf_path.name,
            "readable": False,
            "drawing_number": None,
            "fields": [],
        }
        try:
            fields, _ = extract_titleblock_fields(
                pdf_path, page_index=0, profile_name=profile_name
            )
            entry["readable"] = True
            entry["fields"] = sorted(fields)
            for key, fv in fields.items():
                field_samples.setdefault(key, []).append(fv)
            # The drawing number comes from the filename (deterministic,
            # adaptive grammar) and the title-block field if present.
            profile = get_profile(profile_name)
            found_number = filename_identifier(pdf_path.name, profile)
            if found_number:
                drawing_numbers[found_number] = drawing_numbers.get(found_number, 0) + 1
                entry["drawing_number"] = found_number
        except Exception as exc:  # noqa: BLE001 - a single bad file must not abort
            entry["error"] = f"{type(exc).__name__}: {exc}"
            warnings.append(f"gat ekki lesið {pdf_path.name}: {type(exc).__name__}")
        sampled.append(entry)

    fields = _aggregate(field_samples)
    for f in fields:
        if f.value is None:
            warnings.append(f"reitur „{f.label_is}“ fannst ekki í úrtakinu")
        elif f.conflicts:
            warnings.append(
                f"reitur „{f.label_is}“ er misvísandi: {f.value} vs "
                + ", ".join(f.conflicts)
            )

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
    )


__all__ = [
    "ProjectMetadataError",
    "ProjectMetadataDraft",
    "DraftField",
    "FieldValue",
    "SourceRef",
    "INTERESTING_FIELDS",
    "FIELD_LABELS_IS",
    "discover_pdfs",
    "sample_pdfs",
    "extract_titleblock_fields",
    "build_project_draft",
]
