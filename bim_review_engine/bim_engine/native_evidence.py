"""V2 Phase 2 — native PDF evidence adapters (PDF -> canonical evidence).

This module is the additive Phase 2 bridge between the deterministic native-PDF
evidence the engine already extracts and the canonical V2 evidence model. It
adds **no table, no migration, no scheduler and no provider call**: every
function is a pure, read-only adapter over the *existing* production outputs
(``extraction``, ``indexing``, the :mod:`bim_engine.drawing_model` projection).

What it contributes over the Phase 1 foundation:

* a **live-extraction adapter** — :func:`text_evidence_from_extraction` and
  :func:`page_frame_from_extraction` project a raw ``PageExtraction`` (what
  ``fitz`` actually returned) into the same canonical value objects the database
  projection produces, sharing :func:`drawing_model.native_span_anchor_key` so the
  two paths derive identical identities. This lets a test prove that native PDF
  evidence reaches the canonical model with no loss and no second algorithm;
* **explicit incompleteness / uncertainty** — :class:`ExtractionCompleteness`
  surfaces ``requires_alternative``, warnings, and projection truncation, which
  the Phase 1 model only partly carried (``native_text_truncated``);
* **relevant source regions** — :class:`NativeSourceRegion` records the source
  bbox and provenance of each evidence-bearing region (markers, references and
  deterministically read dimensions), reusing the production parsers rather than
  re-deriving anything;
* a composed :class:`NativeEvidenceBundle` that a specialist consumer or the
  semantic verifier can inspect without re-perceiving the page.

Nothing here writes, and nothing here fabricates evidence: a missing identity,
an unresolved reference or a truncated projection stays explicitly visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .constants import PAGE_ALTERNATIVE_REQUIRED, PAGE_EXTRACTED
from .drawing_model import (
    DrawingModel,
    PageFrame,
    TextEvidence,
    build_drawing_model,
    drawing_envelopes,
    native_span_anchor_key,
)
from .evidence_envelope import EvidenceEnvelope, SourceRef
from .extraction import PageExtraction
from .index_store import IndexStore, stable_hash
from .skill_dimension import detect_default_unit, extract_native_dimensions
from .storage import Database

# Version of the native-evidence adapter contract. A behavioural change is a new
# version (the repository's "a new behaviour is a new version" rule).
# ``1.1.0`` makes the canonical projection budget **sheet-size aware** (see
# :func:`native_span_budget`): a fixed per-page span cap silently truncated the
# native representation of physically large, densely annotated sheets (the real
# five-drawing trial truncated two A1 sheets), so the budget now scales with the
# sheet's own area. It is never reduced below the configured bound and never
# becomes unbounded.
# 1.2.0 (EV-15B-8J): the native dimension ``source_identifier`` comes from the
# identity guard's effective view.
NATIVE_EVIDENCE_ADAPTER_VERSION = "1.2.0"

#: The reference drawing-sheet area (A3 landscape, pt²) that a configured
#: ``max_native_spans`` budget is calibrated for. Sheets of this area keep the
#: configured budget exactly; a physically larger sheet holds proportionally more
#: annotation at the same print density, so its budget scales with its area.
NATIVE_SPAN_REFERENCE_AREA_PT2 = 1191.0 * 842.0
#: Hard upper multiplier on the area-scaled budget, so a proportional budget can
#: never become effectively unlimited for an exceptionally large sheet.
NATIVE_SPAN_BUDGET_MAX_MULTIPLIER = 8

__all__ = [
    "NATIVE_EVIDENCE_ADAPTER_VERSION",
    "NATIVE_SPAN_REFERENCE_AREA_PT2",
    "NATIVE_SPAN_BUDGET_MAX_MULTIPLIER",
    "native_span_budget",
    "ExtractionCompleteness",
    "NativeSourceRegion",
    "NativeEvidenceBundle",
    "text_evidence_from_extraction",
    "page_frame_from_extraction",
    "extraction_completeness",
    "native_source_regions",
    "build_native_evidence_bundle",
]


def native_span_budget(
    base: int | None, width_pt: float | None, height_pt: float | None
) -> int | None:
    """The effective native-projection span budget for a sheet of this size.

    ``base`` is the configured budget for a reference-area sheet (A3 landscape).
    A physically larger sheet receives a proportionally larger budget so its
    greater annotation capacity is not silently truncated, ``base`` is a *floor*
    (a smaller sheet is never given less than the configured bound), and the
    result is capped at :data:`NATIVE_SPAN_BUDGET_MAX_MULTIPLIER` × ``base`` so the
    projection always stays bounded. A ``None`` base (no bound requested) or an
    unknown page size is returned unchanged.
    """
    if base is None or base <= 0:
        return base
    if not width_pt or not height_pt or float(width_pt) <= 0 or float(height_pt) <= 0:
        return int(base)
    area = float(width_pt) * float(height_pt)
    scaled = int(round(float(base) * area / NATIVE_SPAN_REFERENCE_AREA_PT2))
    return max(int(base), min(scaled, int(base) * NATIVE_SPAN_BUDGET_MAX_MULTIPLIER))


@dataclass(frozen=True)
class ExtractionCompleteness:
    """Whether a page's native extraction is complete, and why it is not.

    ``complete`` is never inferred from "no error": it holds only when the page
    was extracted and did not require an alternative (visual) read. A truncated
    canonical projection is reported separately from an incomplete extraction so
    "the page has more spans than we projected" is not confused with "the page
    could not be read".
    """

    page_uid: str
    source_file_sha256: str
    extraction_status: str
    requires_alternative: bool
    char_count: int
    text_block_count: int
    span_count: int
    image_block_count: int
    warnings: tuple[str, ...]
    projection_truncated: bool
    complete: bool
    uncertainty: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "extraction_status": self.extraction_status,
            "requires_alternative": self.requires_alternative,
            "char_count": self.char_count,
            "text_block_count": self.text_block_count,
            "span_count": self.span_count,
            "image_block_count": self.image_block_count,
            "warnings": list(self.warnings),
            "projection_truncated": self.projection_truncated,
            "complete": self.complete,
            "uncertainty": list(self.uncertainty),
        }


def _page_row(db: Database, page_uid: str):
    return db.conn.execute("SELECT * FROM pages WHERE page_uid = ?", (page_uid,)).fetchone()


@dataclass(frozen=True)
class NativeSourceRegion:
    """One evidence-bearing source region on a page, with its provenance.

    ``role`` names *why* the region is relevant (a marker glyph, a reference
    target, or a deterministically read dimension), mirroring the canonical
    region vocabulary used elsewhere in V2.
    """

    page_uid: str
    source_file_sha256: str
    role: str
    anchor_key: str
    text: str | None
    x0: float
    y0: float
    x1: float
    y1: float
    source: str

    def width(self) -> float:
        return self.x1 - self.x0

    def height(self) -> float:
        return self.y1 - self.y0

    def to_source_ref(self, evidence_kind: str) -> SourceRef:
        return SourceRef(
            evidence_kind=evidence_kind,
            page_uid=self.page_uid,
            source_file_sha256=self.source_file_sha256,
            anchor_key=self.anchor_key,
            text=self.text,
            x0=self.x0,
            y0=self.y0,
            x1=self.x1,
            y1=self.y1,
            role=self.role,
        )

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "role": self.role,
            "anchor_key": self.anchor_key,
            "text": self.text,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "source": self.source,
        }


def text_evidence_from_extraction(
    page_uid: str, extraction: PageExtraction, *, max_spans: int | None = None
) -> tuple[tuple[TextEvidence, ...], bool]:
    """Project a live ``PageExtraction`` into canonical :class:`TextEvidence`.

    The anchor key is derived with the *same* helper the database projection uses
    (:func:`drawing_model.native_span_anchor_key`), so an extracted span and its
    persisted twin have identical canonical identity. Returns
    ``(evidence, truncated)``.
    """
    ordered = sorted(
        extraction.spans, key=lambda s: (s.block_no, s.line_no, s.span_no)
    )
    effective = native_span_budget(max_spans, extraction.width_pt, extraction.height_pt)
    truncated = effective is not None and len(ordered) > effective
    if effective is not None:
        ordered = ordered[:effective]
    out = [
        TextEvidence(
            anchor_key=native_span_anchor_key(
                page_uid, s.block_no, s.line_no, s.span_no
            ),
            text=s.text,
            x0=s.x0, y0=s.y0, x1=s.x1, y1=s.y1,
            font=s.font, size=s.size,
        )
        for s in ordered
    ]
    return tuple(out), truncated


def page_frame_from_extraction(
    page_uid: str, source_file_sha256: str, extraction: PageExtraction
) -> PageFrame:
    """Project a live ``PageExtraction`` into the canonical :class:`PageFrame`."""
    return PageFrame(
        page_uid=page_uid,
        source_file_sha256=source_file_sha256,
        page_index=int(extraction.page_index),
        width_pt=float(extraction.width_pt),
        height_pt=float(extraction.height_pt),
        crop_x0=float(extraction.cropbox[0]),
        crop_y0=float(extraction.cropbox[1]),
        crop_x1=float(extraction.cropbox[2]),
        crop_y1=float(extraction.cropbox[3]),
        rotation=int(extraction.rotation),
        coord_origin="top-left",
        coord_unit="pt",
    )


def extraction_completeness(
    db: Database, page_uid: str, *, max_native_spans: int | None = None
) -> ExtractionCompleteness:
    """Report whether a page's native extraction is complete, and if not, why."""
    row = _page_row(db, page_uid)
    if row is None:
        return ExtractionCompleteness(
            page_uid=page_uid, source_file_sha256="", extraction_status="missing",
            requires_alternative=False, char_count=0, text_block_count=0,
            span_count=0, image_block_count=0, warnings=(),
            projection_truncated=False, complete=False,
            uncertainty=("page has not been extracted",),
        )
    warnings = _json_list(row["warnings"])
    span_count = int(row["span_count"] or 0)
    effective_budget = native_span_budget(
        max_native_spans, row["width_pt"], row["height_pt"]
    )
    truncated = effective_budget is not None and span_count > effective_budget
    requires_alternative = bool(row["requires_alternative"])
    status = str(row["extraction_status"] or "")
    complete = status == PAGE_EXTRACTED and not requires_alternative
    uncertainty: list[str] = []
    if status == PAGE_ALTERNATIVE_REQUIRED or requires_alternative:
        uncertainty.append(
            "native extraction was insufficient; the page requires an alternative read"
        )
    if status != PAGE_EXTRACTED:
        uncertainty.append(f"page extraction status is {status!r}, not extracted")
    if truncated:
        uncertainty.append(
            f"canonical projection is truncated ({span_count} spans > {effective_budget})"
        )
    if int(row["image_block_count"] or 0):
        uncertainty.append(
            "page contains image block(s); native text may not cover all content"
        )
    uncertainty.extend(warnings)
    return ExtractionCompleteness(
        page_uid=page_uid,
        source_file_sha256=str(row["sha256"] or ""),
        extraction_status=status,
        requires_alternative=requires_alternative,
        char_count=int(row["char_count"] or 0),
        text_block_count=int(row["text_block_count"] or 0),
        span_count=span_count,
        image_block_count=int(row["image_block_count"] or 0),
        warnings=warnings,
        projection_truncated=truncated,
        complete=complete,
        uncertainty=tuple(uncertainty),
    )


def _json_list(raw: Any) -> tuple[str, ...]:
    if not raw:
        return ()
    import json

    try:
        loaded = json.loads(raw)
    except (ValueError, TypeError):
        return ()
    if not isinstance(loaded, list):
        return ()
    return tuple(str(x) for x in loaded)


def _native_span_rows(db: Database, page_uid: str):
    return db.conn.execute(
        "SELECT block_no, line_no, span_no, text, x0, y0, x1, y1 "
        "FROM text_spans WHERE page_uid = ? ORDER BY block_no, line_no, span_no",
        (page_uid,),
    ).fetchall()


def _box(row, keys=("x0", "y0", "x1", "y1")):
    """A row's bounding box, or ``None`` when any coordinate is absent.

    A coordinate-less evidence row cannot be bound to a location and is therefore
    never turned into a source region (fail closed, no invented geometry).
    """
    try:
        vals = [row[k] for k in keys]
    except (KeyError, IndexError, TypeError):
        return None
    if any(v is None for v in vals):
        return None
    try:
        return tuple(float(v) for v in vals)
    except (TypeError, ValueError):
        return None


def native_source_regions(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    index_store: IndexStore | None = None,
    max_regions: int = 200,
) -> tuple[NativeSourceRegion, ...]:
    """The evidence-bearing source regions of a page, with provenance.

    Regions come only from persisted native evidence: the bbox of each marker,
    of each reference, and of each deterministically read dimension (located by
    matching the dimension's printed text and centre back to its source span).
    A page with no such evidence yields an empty tuple — never a guessed region.
    """
    row = _page_row(db, page_uid)
    if row is None:
        return ()
    sha = str(row["sha256"] or "")
    store = index_store or IndexStore(db)
    out: list[NativeSourceRegion] = []

    for m in store.iter_markers(run_id, page_uid):
        box = _box(m)
        if box is None:
            continue
        out.append(
            NativeSourceRegion(
                page_uid=page_uid, source_file_sha256=sha, role="marker",
                anchor_key=stable_hash("region", page_uid, "marker", m["marker_key"]),
                text=m["marker_label"] or m["raw_text"],
                x0=box[0], y0=box[1], x1=box[2], y1=box[3],
                source=m["method"] or "markers",
            )
        )
    for r in store.iter_references(run_id, page_uid):
        box = _box(r)
        if box is None:
            continue
        out.append(
            NativeSourceRegion(
                page_uid=page_uid, source_file_sha256=sha, role="reference",
                anchor_key=stable_hash("region", page_uid, "reference", r["reference_key"]),
                text=r["raw_identifier"],
                x0=box[0], y0=box[1], x1=box[2], y1=box[3],
                source=r["method"] or '"references"',
            )
        )

    from .identity_guard import effective_identity

    identity_row = store.get_identity_for_page(run_id, page_uid)
    source_identifier = (
        effective_identity(identity_row)["full_identifier"]
        if identity_row is not None
        else None
    )
    default_unit = detect_default_unit(db, run_id)
    spans = _native_span_rows(db, page_uid)
    for d in extract_native_dimensions(
        db, run_id, page_uid, source_identifier, default_unit=default_unit
    ):
        span = _match_span_row(spans, d.raw_value, d.pdf_x, d.pdf_y)
        if span is None:
            continue
        box = _box(span)
        if box is None:
            continue
        out.append(
            NativeSourceRegion(
                page_uid=page_uid, source_file_sha256=sha, role="dimension",
                anchor_key=native_span_anchor_key(
                    page_uid, span["block_no"], span["line_no"], span["span_no"]
                ),
                text=d.raw_value,
                x0=box[0], y0=box[1], x1=box[2], y1=box[3],
                source=d.basis,
            )
        )

    out.sort(key=lambda r: (r.role, r.anchor_key))
    return tuple(out[:max_regions])


def _match_span_row(spans, text: str, cx: float, cy: float, tol: float = 2.0):
    for s in spans:
        if (s["text"] or "").strip() != (text or "").strip():
            continue
        scx = (float(s["x0"]) + float(s["x1"])) / 2.0
        scy = (float(s["y0"]) + float(s["y1"])) / 2.0
        if abs(scx - cx) <= tol and abs(scy - cy) <= tol:
            return s
    return None


@dataclass(frozen=True)
class NativeEvidenceBundle:
    """A page's native PDF evidence, projected onto the canonical model.

    Composed from the production projection: ``model`` is the canonical
    :class:`DrawingModel`, ``completeness`` makes incomplete extraction explicit,
    and ``source_regions`` lists the evidence-bearing source regions. The bundle
    is read-only and deterministic; it carries no conclusion.
    """

    adapter_version: str
    model: DrawingModel
    completeness: ExtractionCompleteness
    source_regions: tuple[NativeSourceRegion, ...]

    @property
    def page_uid(self) -> str:
        return self.model.page_uid

    @property
    def source_file_sha256(self) -> str:
        return self.model.source_file_sha256

    @property
    def is_fully_extracted(self) -> bool:
        """True only when extraction is complete *and* the projection is not truncated."""
        return self.completeness.complete and not self.completeness.projection_truncated

    def uncertainty(self) -> tuple[str, ...]:
        """All explicit reasons the native evidence is less than complete."""
        reasons = list(self.completeness.uncertainty)
        if self.model.identity is None:
            reasons.append("no drawing identity was derived from the page")
        for ref in self.model.unresolved_references():
            reasons.append(
                f"reference {ref.raw_identifier!r} is unresolved "
                f"({ref.resolution_status!r})"
            )
        if self.model.questions_truncated:
            reasons.append("the unresolved-question ledger is truncated")
        return tuple(reasons)

    def native_envelopes(self) -> tuple[EvidenceEnvelope, ...]:
        """The page's provenance-complete canonical evidence envelopes."""
        return drawing_envelopes(self.model)

    def regions_for(self, role: str) -> tuple[NativeSourceRegion, ...]:
        return tuple(r for r in self.source_regions if r.role == role)

    def to_dict(self) -> dict:
        return {
            "adapter_version": self.adapter_version,
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "is_fully_extracted": self.is_fully_extracted,
            "uncertainty": list(self.uncertainty()),
            "completeness": self.completeness.to_dict(),
            "source_regions": [r.to_dict() for r in self.source_regions],
            "model": self.model.to_dict(),
        }


def build_native_evidence_bundle(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    index_store: IndexStore | None = None,
    visual_store=None,
    default_unit: str | None = None,
    max_native_spans: int = 500,
    max_questions: int = 200,
    max_regions: int = 200,
) -> NativeEvidenceBundle:
    """Build a page's native-evidence bundle from the production projections."""
    if default_unit is None:
        # Match the collection projection: a single-page projection must not
        # silently drop the drawing set's declared default unit.
        default_unit = detect_default_unit(db, run_id)
    model = build_drawing_model(
        db, run_id, page_uid,
        index_store=index_store, visual_store=visual_store,
        default_unit=default_unit,
        max_native_spans=max_native_spans, max_questions=max_questions,
    )
    return NativeEvidenceBundle(
        adapter_version=NATIVE_EVIDENCE_ADAPTER_VERSION,
        model=model,
        completeness=extraction_completeness(
            db, page_uid, max_native_spans=max_native_spans
        ),
        source_regions=native_source_regions(
            db, run_id, page_uid, index_store=index_store, max_regions=max_regions
        ),
    )
