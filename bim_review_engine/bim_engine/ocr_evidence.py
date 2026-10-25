"""OCR evidence contract shared with the canonical drawing evidence model.

OCR output is an *observation*, not an engineering fact. This module defines:

* :class:`OcrObservation` — one raw OCR line with complete provenance;
* :class:`AnalysisCompleteness` — whether a page was actually read, kept
  separate from finding count and from engineering-fact completeness.

Stage 1 persists these observations in dedicated ``ocr_*`` tables. It does not
write ``text_spans``, ``drawing_identities``, relationship edges, findings or
verified facts. Stage 3 will fuse native and OCR observations through the same
contract.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .ocr_engine import OcrLine, OcrResult

OCR_OBSERVATION_SCHEMA_VERSION = "1.0.0"

OBSERVED = "observed"
RECONCILED = "reconciled"
AMBIGUOUS = "ambiguous"
REJECTED = "rejected"
UNREAD = "unread"

OBSERVATION_STATUSES = (OBSERVED, RECONCILED, AMBIGUOUS, REJECTED, UNREAD)

PAGE_FULLY_ANALYZED = "fully_analyzed"
PAGE_PARTIALLY_ANALYZED = "partially_analyzed"
PAGE_UNREAD = "unread"
PAGE_STATUSES = (PAGE_FULLY_ANALYZED, PAGE_PARTIALLY_ANALYZED, PAGE_UNREAD)

ENGINEERING_NOT_EVALUATED = "not_evaluated"
ENGINEERING_COMPLETE = "complete"
ENGINEERING_PARTIAL = "partial"

# Interpretation / identity coverage. A complete OCR read does not prove that a
# drawing identity was extracted. These states are deliberately separate from
# the read-coverage page status.
IDENTITY_NOT_EVALUATED = "not_evaluated"
IDENTITY_RESOLVED = "resolved"
IDENTITY_AMBIGUOUS = "ambiguous"
IDENTITY_UNRESOLVED = "unresolved"
IDENTITY_NOT_APPLICABLE = "not_applicable"
IDENTITY_INSUFFICIENT = "insufficient"
IDENTITY_STATUSES = (
    IDENTITY_NOT_EVALUATED,
    IDENTITY_RESOLVED,
    IDENTITY_AMBIGUOUS,
    IDENTITY_UNRESOLVED,
    IDENTITY_NOT_APPLICABLE,
    IDENTITY_INSUFFICIENT,
)

# Whether a drawing identity is applicable to the page at all. This is a
# separate dimension from the identity result: a fully readable cover/notes/
# index page has no drawing number to resolve, and that is not an unresolved
# drawing identity.
APPLICABILITY_NOT_EVALUATED = "not_evaluated"
APPLICABILITY_APPLICABLE = "applicable"
APPLICABILITY_NOT_APPLICABLE = "not_applicable"
APPLICABILITY_INSUFFICIENT = "insufficient"
APPLICABILITY_STATUSES = (
    APPLICABILITY_NOT_EVALUATED,
    APPLICABILITY_APPLICABLE,
    APPLICABILITY_NOT_APPLICABLE,
    APPLICABILITY_INSUFFICIENT,
)

REGION_COMPLETED = "completed"
REGION_FAILED = "failed"
REGION_UNREAD = "unread"
REGION_PENDING = "pending"
REGION_RUNNING = "running"
REGION_SKIPPED = "skipped"
# A bounded local pre-check inspected the rendered region and found no useful
# ink at all. This is a completed inspection, not an unread region.
REGION_INSPECTED_NO_TEXT = "inspected_no_text"
# The region was inspected (possibly with visible line work) and OCR ran but
# recognized no text. Read coverage remains unread; the inspection is recorded
# so diagnostics can distinguish this from "not inspected".
REGION_NO_TEXT = "no_text"


def _stable_digest(*parts: Any) -> str:
    payload = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_observation_id(
    *,
    source_file_sha256: str,
    page_uid: str,
    region_id: str,
    line_index: int,
    raw_text: str,
    model_sha256: str,
    render_id: str,
) -> str:
    """Content-addressed identity for one raw OCR observation."""

    return "ocr-" + _stable_digest(
        "ocr-observation",
        source_file_sha256,
        page_uid,
        region_id,
        line_index,
        raw_text,
        model_sha256,
        render_id,
    )[:40]


@dataclass(frozen=True)
class OcrObservation:
    """One raw OCR line with exact source, model and coordinate provenance.

    The polygon and bbox are in the stored PDF coordinate space (top-left
    origin, points), matching the native evidence convention. ``pixel_polygon``
    is retained for audit and re-projection.
    """

    observation_id: str
    source_file_sha256: str
    page_uid: str
    page_index: int | None
    region_id: str
    region_key: str
    role: str
    raw_text: str
    normalized_text: str
    polygon: tuple[tuple[float, float], ...]
    bbox: tuple[float, float, float, float]
    pixel_polygon: tuple[tuple[float, float], ...]
    confidence: float
    engine: str
    engine_version: str
    model_id: str
    model_sha256: str
    manifest_id: str
    preprocessing: str
    preprocessing_version: str
    render_id: str
    line_index: int
    orientation: int
    status: str = OBSERVED
    parent_observation_id: str | None = None
    schema_version: str = OCR_OBSERVATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.status not in OBSERVATION_STATUSES:
            raise ValueError(f"unknown OCR observation status {self.status!r}")
        if len(self.bbox) != 4:
            raise ValueError("OCR observation bbox must contain four values")

    @property
    def anchor_key(self) -> str:
        """Stable address compatible with the canonical evidence ``SourceRef``."""

        return self.observation_id

    def to_source_ref(self, evidence_kind: str = "ocr_line"):
        """Project to the existing canonical source-reference contract."""

        from .evidence_envelope import SourceRef

        return SourceRef(
            evidence_kind=evidence_kind,
            page_uid=self.page_uid,
            source_file_sha256=self.source_file_sha256,
            anchor_key=self.anchor_key,
            text=self.raw_text,
            x0=self.bbox[0],
            y0=self.bbox[1],
            x1=self.bbox[2],
            y1=self.bbox[3],
            role=self.role,
        )

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "observation_id": self.observation_id,
            "source_file_sha256": self.source_file_sha256,
            "page_uid": self.page_uid,
            "page_index": self.page_index,
            "region_id": self.region_id,
            "region_key": self.region_key,
            "role": self.role,
            "raw_text": self.raw_text,
            "normalized_text": self.normalized_text,
            "polygon": [list(p) for p in self.polygon],
            "bbox": list(self.bbox),
            "pixel_polygon": [list(p) for p in self.pixel_polygon],
            "confidence": self.confidence,
            "engine": self.engine,
            "engine_version": self.engine_version,
            "model_id": self.model_id,
            "model_sha256": self.model_sha256,
            "manifest_id": self.manifest_id,
            "preprocessing": self.preprocessing,
            "preprocessing_version": self.preprocessing_version,
            "render_id": self.render_id,
            "line_index": self.line_index,
            "orientation": self.orientation,
            "status": self.status,
            "parent_observation_id": self.parent_observation_id,
        }

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "OcrObservation":
        return cls(
            observation_id=str(row["observation_id"]),
            source_file_sha256=str(row["source_file_sha256"]),
            page_uid=str(row["page_uid"]),
            page_index=row.get("page_index"),
            region_id=str(row["region_id"]),
            region_key=str(row["region_key"]),
            role=str(row["role"]),
            raw_text=str(row["raw_text"]),
            normalized_text=str(row.get("normalized_text", "")),
            polygon=tuple(tuple(float(v) for v in p) for p in row.get("polygon", [])),
            bbox=tuple(float(v) for v in row["bbox"]),  # type: ignore[arg-type]
            pixel_polygon=tuple(
                tuple(float(v) for v in p) for p in row.get("pixel_polygon", [])
            ),
            confidence=float(row.get("confidence", 0.0)),
            engine=str(row["engine"]),
            engine_version=str(row["engine_version"]),
            model_id=str(row.get("model_id", "")),
            model_sha256=str(row["model_sha256"]),
            manifest_id=str(row.get("manifest_id", "")),
            preprocessing=str(row.get("preprocessing", "none")),
            preprocessing_version=str(row.get("preprocessing_version", "")),
            render_id=str(row.get("render_id", "")),
            line_index=int(row.get("line_index", 0)),
            orientation=int(row.get("orientation", 0)),
            status=str(row.get("status", OBSERVED)),
            parent_observation_id=row.get("parent_observation_id"),
            schema_version=str(row.get("schema_version", OCR_OBSERVATION_SCHEMA_VERSION)),
        )

    @classmethod
    def from_result(
        cls,
        result: OcrResult,
        line: OcrLine,
        *,
        role: str,
        page_index: int | None = None,
        region_key: str = "",
        status: str = OBSERVED,
        parent_observation_id: str | None = None,
    ) -> "OcrObservation":
        """Build the shared contract from one engine result line."""

        observation_id = make_observation_id(
            source_file_sha256=result.source_file_sha256,
            page_uid=result.page_uid,
            region_id=result.region_id,
            line_index=line.line_index,
            raw_text=line.raw_text,
            model_sha256=result.model_sha256,
            render_id=result.render_id,
        )
        return cls(
            observation_id=observation_id,
            source_file_sha256=result.source_file_sha256,
            page_uid=result.page_uid,
            page_index=page_index,
            region_id=result.region_id,
            region_key=region_key or result.region_id,
            role=role,
            raw_text=line.raw_text,
            normalized_text=line.normalized_text,
            polygon=line.polygon,
            bbox=line.bbox,
            pixel_polygon=line.pixel_polygon,
            confidence=line.confidence,
            engine=result.engine,
            engine_version=result.engine_version,
            model_id=result.model_id,
            model_sha256=result.model_sha256,
            manifest_id=result.manifest_id,
            preprocessing=result.preprocessing,
            preprocessing_version=result.preprocessing_version,
            render_id=result.render_id,
            line_index=line.line_index,
            orientation=line.orientation,
            status=status,
            parent_observation_id=parent_observation_id,
        )


@dataclass(frozen=True)
class RegionReadStatus:
    """Minimal per-region input to the isolated completeness calculation."""

    region_id: str
    role: str
    status: str
    required: bool = True
    line_count: int = 0
    error: str | None = None
    inspection_status: str = "not_inspected"

    @property
    def read(self) -> bool:
        """A region is read only when it completed *and* produced text.

        ``inspected_no_text`` is a completed inspection of a confidently blank
        region: coverage is accounted for, but it is not a text read.
        """

        return self.status == REGION_COMPLETED and self.line_count > 0

    @property
    def inspected_no_text(self) -> bool:
        return self.status == REGION_INSPECTED_NO_TEXT

    @property
    def covered(self) -> bool:
        """Whether the region has a final, accounted-for inspection result."""

        return self.read or self.inspected_no_text


@dataclass(frozen=True)
class AnalysisCompleteness:
    """Whether a page was actually read, independent of finding count.

    ``engineering_analysis_status`` is deliberately separate. In Stage 1 it is
    always ``not_evaluated``: a successful OCR read does not imply that
    engineering interpretation, rules or verification ran.

    ``identity_applicability`` is a third dimension. A non-drawing page has no
    drawing identity to resolve; that must not be reported as an unresolved
    drawing identity.
    """

    page_uid: str
    source_file_sha256: str
    native_complete: bool
    ocr_required: bool
    ocr_complete: bool
    regions_total: int
    regions_completed: int
    regions_unread: int
    page_status: str
    engineering_analysis_status: str
    reasons: tuple[str, ...] = ()
    identity_status: str = IDENTITY_NOT_EVALUATED
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED
    regions_inspected_no_text: int = 0
    regions_no_text: int = 0
    schema_version: str = OCR_OBSERVATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.page_status not in PAGE_STATUSES:
            raise ValueError(f"unknown page status {self.page_status!r}")
        if self.engineering_analysis_status not in (
            ENGINEERING_NOT_EVALUATED,
            ENGINEERING_COMPLETE,
            ENGINEERING_PARTIAL,
        ):
            raise ValueError(
                f"unknown engineering status {self.engineering_analysis_status!r}"
            )
        if self.identity_status not in IDENTITY_STATUSES:
            raise ValueError(f"unknown identity status {self.identity_status!r}")
        if self.identity_applicability not in APPLICABILITY_STATUSES:
            raise ValueError(
                "unknown identity applicability "
                f"{self.identity_applicability!r}"
            )

    @property
    def fully_analyzed(self) -> bool:
        return self.page_status == PAGE_FULLY_ANALYZED

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "native_complete": self.native_complete,
            "ocr_required": self.ocr_required,
            "ocr_complete": self.ocr_complete,
            "regions_total": self.regions_total,
            "regions_completed": self.regions_completed,
            "regions_unread": self.regions_unread,
            "regions_inspected_no_text": self.regions_inspected_no_text,
            "regions_no_text": self.regions_no_text,
            "page_status": self.page_status,
            "engineering_analysis_status": self.engineering_analysis_status,
            "identity_status": self.identity_status,
            "identity_applicability": self.identity_applicability,
            "reasons": list(self.reasons),
        }

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "AnalysisCompleteness":
        return cls(
            page_uid=str(row["page_uid"]),
            source_file_sha256=str(row["source_file_sha256"]),
            native_complete=bool(row["native_complete"]),
            ocr_required=bool(row["ocr_required"]),
            ocr_complete=bool(row["ocr_complete"]),
            regions_total=int(row.get("regions_total", 0)),
            regions_completed=int(row.get("regions_completed", 0)),
            regions_unread=int(row.get("regions_unread", 0)),
            page_status=str(row["page_status"]),
            engineering_analysis_status=str(
                row.get("engineering_analysis_status", ENGINEERING_NOT_EVALUATED)
            ),
            reasons=tuple(str(r) for r in row.get("reasons", [])),
            identity_status=str(row.get("identity_status", IDENTITY_NOT_EVALUATED)),
            identity_applicability=str(
                row.get("identity_applicability", APPLICABILITY_NOT_EVALUATED)
            ),
            regions_inspected_no_text=int(row.get("regions_inspected_no_text", 0)),
            regions_no_text=int(row.get("regions_no_text", 0)),
            schema_version=str(row.get("schema_version", OCR_OBSERVATION_SCHEMA_VERSION)),
        )


def compute_completeness(
    *,
    page_uid: str,
    source_file_sha256: str,
    native_complete: bool,
    ocr_required: bool,
    regions: Sequence[RegionReadStatus],
    engineering_analysis_status: str = ENGINEERING_NOT_EVALUATED,
    extra_reasons: Sequence[str] = (),
    identity_required: bool = False,
    identity_status: str = IDENTITY_NOT_EVALUATED,
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
) -> AnalysisCompleteness:
    """Compute read completeness from committed region rows.

    Status is recomputed from rows, never trusted from a counter. A completed
    region with zero recognized lines is *unread*: a blank OCR result is not a
    verified clean drawing. A region the local pre-check confidently measured as
    containing no useful ink is ``inspected_no_text``: it is accounted for as
    inspected, not silently dropped.

    ``identity_status`` is a separate interpretation dimension. When identity is
    required but nothing was resolved or explicitly retained as ambiguous, the
    page read is not allowed to claim full analysis: reading pixels is not the
    same as establishing a drawing reference. ``identity_applicability``
    suppresses that downgrade for an explicitly classified non-drawing page.
    """

    reasons: list[str] = list(extra_reasons)
    required = [r for r in regions if r.required]
    total = len(required)
    completed = sum(1 for r in required if r.read)
    inspected_no_text = sum(1 for r in required if r.inspected_no_text)
    no_text = sum(1 for r in required if r.status == REGION_NO_TEXT)
    covered = completed + inspected_no_text
    unread = total - covered

    for region in required:
        if region.covered:
            continue
        if region.status == REGION_COMPLETED and region.line_count == 0:
            reasons.append(f"region {region.region_id}: OCR completed with no text")
        elif region.status == REGION_NO_TEXT:
            reasons.append(
                f"region {region.region_id}: inspected with visible content but "
                "OCR recognized no text"
            )
        elif region.status == REGION_FAILED:
            detail = f": {region.error}" if region.error else ""
            reasons.append(f"region {region.region_id}: OCR failed{detail}")
        elif region.status in (REGION_PENDING, REGION_RUNNING):
            reasons.append(f"region {region.region_id}: OCR {region.status}")
        elif region.status == REGION_SKIPPED:
            reasons.append(f"region {region.region_id}: OCR skipped")
        elif region.status == REGION_UNREAD:
            detail = f": {region.error}" if region.error else ""
            reasons.append(f"region {region.region_id}: region unread{detail}")

    if inspected_no_text:
        reasons.append(
            f"{inspected_no_text} region(s) were inspected and confidently "
            "contain no useful text/ink"
        )

    if not native_complete:
        reasons.append("native extraction is incomplete")

    if not ocr_required:
        ocr_complete = False
        if native_complete:
            page_status = PAGE_FULLY_ANALYZED
            reasons.append("native evidence is complete; OCR not required")
            if (
                identity_required
                and identity_status == IDENTITY_UNRESOLVED
                and identity_applicability != APPLICABILITY_NOT_APPLICABLE
            ):
                # The same truthfulness rule applies whether or not OCR ran. A
                # native-complete page whose applicable drawing identity is not
                # resolved must not be reported as fully analyzed.
                page_status = PAGE_PARTIALLY_ANALYZED
                reasons.append(
                    "native evidence was read but the drawing identity was not "
                    "resolved or explicitly retained as ambiguous"
                )
        else:
            page_status = PAGE_UNREAD
    elif total == 0:
        ocr_complete = False
        page_status = PAGE_UNREAD
        reasons.append("OCR is required but no OCR region was planned")
    elif covered == total:
        ocr_complete = True
        page_status = PAGE_FULLY_ANALYZED
        if completed:
            reasons.append("all required OCR regions were read")
        if inspected_no_text:
            reasons.append(
                "all remaining required regions were inspected and contain no "
                "useful text/ink"
            )
        if completed == 0 and inspected_no_text == total:
            # Whitespace is not evidence that engineering analysis is complete.
            # A page with no recognized text anywhere remains unread.
            ocr_complete = False
            page_status = PAGE_UNREAD
            reasons.append(
                "the page was inspected and contains no recognizable text; "
                "it is not treated as analyzed"
            )
        elif (
            identity_required
            and identity_status == IDENTITY_UNRESOLVED
            and identity_applicability != APPLICABILITY_NOT_APPLICABLE
        ):
            page_status = PAGE_PARTIALLY_ANALYZED
            reasons.append(
                "OCR regions were read but the drawing identity was not "
                "resolved or explicitly retained as ambiguous"
            )
        elif identity_applicability == APPLICABILITY_NOT_APPLICABLE:
            reasons.append(
                "drawing identity is not applicable to this non-drawing page"
            )
    elif covered > 0:
        ocr_complete = False
        page_status = PAGE_PARTIALLY_ANALYZED
    elif native_complete:
        # The native text layer was read even though required OCR regions were
        # not. Calling the whole page "unread" would discard real evidence; it
        # is partially analyzed, and the unread regions are listed in reasons.
        ocr_complete = False
        page_status = PAGE_PARTIALLY_ANALYZED
        reasons.append("native evidence was read but required OCR regions were not")
    else:
        ocr_complete = False
        page_status = PAGE_UNREAD

    return AnalysisCompleteness(
        page_uid=page_uid,
        source_file_sha256=source_file_sha256,
        native_complete=native_complete,
        ocr_required=ocr_required,
        ocr_complete=ocr_complete,
        regions_total=total,
        regions_completed=completed,
        regions_unread=unread,
        page_status=page_status,
        engineering_analysis_status=engineering_analysis_status,
        identity_status=identity_status,
        identity_applicability=identity_applicability,
        regions_inspected_no_text=inspected_no_text,
        regions_no_text=no_text,
        reasons=tuple(dict.fromkeys(reasons)),
    )


def observations_from_result(
    result: OcrResult,
    *,
    role: str,
    region_key: str,
    page_index: int | None = None,
    status: str = OBSERVED,
) -> tuple[OcrObservation, ...]:
    """Project every recognized line of one result into the shared contract."""

    return tuple(
        OcrObservation.from_result(
            result,
            line,
            role=role,
            region_key=region_key,
            page_index=page_index,
            status=status,
        )
        for line in result.lines
    )
