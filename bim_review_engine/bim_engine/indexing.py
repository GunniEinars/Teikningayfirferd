"""Phase 2 indexing controller: page-by-page drawing intelligence.

The controller is independent of any AI/chat session. All state lives in
SQLite, so indexing can be interrupted and resumed by a fresh process, and the
per-page results are idempotent and rule-version aware.
"""

from __future__ import annotations

import json
import time
import traceback
from dataclasses import dataclass, field, replace as dataclass_replace
from typing import Any, Callable, Mapping

from .analysis_coverage import build_coverage_summary, identity_status_from_evidence
from .config import Config
from .ocr_feature import ocr_build_refusal as ocr_build_refusal_status, ocr_fusion_enabled
from .constants import (
    INDEX_FAILED,
    INDEX_INDEXED,
    INDEX_PENDING,
    INDEX_PROCESSING,
    INDEX_RULE_VERSION,
    PAGE_EXTRACTED,
    STAGE_PAGE,
    VALID_OK,
)
from .drawing_identity import (
    APPLICABLE,
    INSUFFICIENT,
    NOT_APPLICABLE,
    IDENTITY_AUTHORITY_OCR,
    build_identity,
    classify_identity_applicability,
)
from .extraction import page_frame_size
from .index_store import IndexStore, stable_hash
from .titleblock import label_key
from .profiles import (
    CollectionIdentityHints,
    collection_hints_from_paths,
    detect_profile,
    find_identifier_candidates,
    get_profile,
    titleblock_label_lookup,
)
from .reconcile import graph_signature, reconcile
from .references import extract_markers_and_references
from .spatial_geometry import SpatialIndex
from .storage import Database, utcnow
from .dimension_annotations import (
    attach_measurement_subjects,
    detect_dimension_annotations,
    store_dimension_annotations,
    store_drawing_views,
)
from .grid_axes import classify_page_grid_axes
from .measurement_subject import (
    subjects_from_feature_page,
    subjects_from_grid_page,
)
from .tagged_dimensions import (
    CHAIN_EVIDENCE_ADMISSION_VERSION,
    detect_tagged_dimension_evidence,
    store_dimension_candidates,
    store_tagged_dimension_chains,
)
from .textgroups import group_text_runs, spans_from_rows


class IndexRunNotFoundError(Exception):
    pass


@dataclass
class IndexOutcome:
    run_id: str
    status: str
    indexed_now: int = 0
    pages_total: int = 0
    indexed: int = 0
    failed: int = 0
    pending: int = 0
    markers: int = 0
    references: int = 0
    identities: int = 0
    edges: int = 0
    duration_s: float = 0.0
    complete: bool = False
    digest: str | None = None
    counts: dict[str, int] = field(default_factory=dict)
    # Stage 3 additive: truthful read coverage, independent of task completion.
    analysis_coverage: dict | None = None
    coverage_status: str | None = None
    coverage_pass_id: str | None = None


def _identity_coverage_snapshot(identity, pass_id: str | None) -> dict:
    """Compact, pass-scoped identity/provenance snapshot.

    The live ``drawing_identities`` row is replaced whenever a page is
    re-indexed. Coverage history therefore needs its own immutable record of the
    identity that *this pass* interpreted. The snapshot keeps only the fields
    coverage and conflict projection need; the full evidence remains in
    ``drawing_identities``.
    """

    evidence = dict(getattr(identity, "evidence", {}) or {})
    admitted_titleblock: list[dict] = []
    for hypothesis in evidence.get("identifier_hypotheses") or []:
        if not isinstance(hypothesis, dict) or not hypothesis.get("admitted"):
            continue
        source = str(hypothesis.get("source") or "")
        if not source.startswith("titleblock"):
            continue
        admitted_titleblock.append(
            {
                "admitted": True,
                "normalized": hypothesis.get("normalized"),
                "value": hypothesis.get("value"),
                "source": source,
                "evidence_origin": str(
                    hypothesis.get("evidence_origin") or "native"
                ),
            }
        )
    source_sha256 = (
        getattr(identity, "source_sha256", None) or evidence.get("source_sha256")
    )
    compact = {
        "ambiguity": evidence.get("ambiguity"),
        "titleblock_evidence_origin": evidence.get("titleblock_evidence_origin"),
        "ocr_only_titleblock_identity": bool(
            evidence.get("ocr_only_titleblock_identity")
        ),
        "identifier_authority": evidence.get("identifier_authority"),
        "identifier_authority_reason": evidence.get("identifier_authority_reason"),
        "ocr_identity_qualification": (
            {
                "status": (
                    evidence.get("ocr_identity_qualification") or {}
                ).get("status"),
                "reason": (
                    evidence.get("ocr_identity_qualification") or {}
                ).get("reason"),
            }
            if evidence.get("ocr_identity_qualification")
            else None
        ),
        "source_sha256": source_sha256,
        "coverage_pass_id": str(pass_id or ""),
        "identifier_hypotheses": admitted_titleblock,
    }
    return {
        "full_identifier": getattr(identity, "full_identifier", None),
        "normalized_identifier": getattr(identity, "normalized_identifier", None),
        "filename_identifier": getattr(identity, "filename_identifier", None),
        "titleblock_identifier": getattr(identity, "titleblock_identifier", None),
        "identifier_source": getattr(identity, "identifier_source", None),
        "agreement": getattr(identity, "agreement", None),
        "confidence": getattr(identity, "confidence", None),
        "source_sha256": source_sha256,
        "coverage_pass_id": str(pass_id or ""),
        "created_at": utcnow(),
        "evidence_json": json.dumps(
            compact, ensure_ascii=False, sort_keys=True
        ),
    }


def _field_evidence_origin(field) -> str:
    """Best-effort true origin of one title-block field.

    The field's own evidence is preferred, then its anchors. ``fused`` means the
    native reading is present and an OCR duplicate agreed; it is native-backed.
    ``missing``/``unknown`` never assert native authority.
    """

    if field is None:
        return "missing"
    evidence = getattr(field, "evidence", None)
    explicit = (
        str(evidence.get("evidence_origin") or "").strip().lower()
        if isinstance(evidence, dict)
        else ""
    )
    if explicit == "ocr":
        return "ocr"
    anchors = getattr(field, "anchors", ()) or ()
    origins = {
        str(getattr(span, "evidence_origin", "native") or "native").lower()
        for _role, span in anchors
    }
    if origins:
        if origins == {"ocr"}:
            return "ocr"
        if "ocr" in origins:
            return "fused"
        if origins <= {"native", "fused"}:
            return "native"
    if explicit in {"native", "fused"}:
        return explicit
    return "unknown"


def _scale_evidence_origin(identity) -> str:
    """Origin of the declared sheet scale used by the chain detector."""

    if getattr(identity, "scale", None) in (None, ""):
        return "missing"
    fields = getattr(getattr(identity, "titleblock", None), "fields", None) or {}
    return _field_evidence_origin(fields.get("scale"))



#: EV-15B-8F: three distinct field labels, and the revision label does not count. EV-15B-8A (F1)
#: showed that two labels let a notes block ("DRAWING NO." + "REV"), a one-row register, a mini
#: title block, a foreign stamp or a legend become the sheet identity; each of those has at most
#: two non-revision labels.
FALLBACK_MIN_DISTINCT_LABELS = 3
FALLBACK_NOT_COUNTED_LABELS = frozenset({"issue"})
#: A title block's labels sit close together; this is the neighbourhood, as a share of
#: the page's longer side, around the drawing-number label in which other labels count.
FALLBACK_LABEL_NEIGHBOURHOOD = 0.20


def fallback_block_is_title_block(evidence: dict, runs, profile, page_width: float, page_height: float) -> bool:
    """Whether the labelled number of a body-tile identity fallback sits in a real title block.

    A title block carries several different field labels (drawing number, revision,
    scale ...) close together; a notes line that happens to print "Drawing no."
    carries one. The fallback therefore requires, within a neighbourhood of the
    drawing-number label (not anywhere on the sheet), at least two distinct field
    labels including the drawing-number label itself (a partly read, degraded block
    may show only two), so a single labelled number is never promoted to the sheet
    identity.
    """

    region = evidence.get("titleblock_region") or ()
    if len(region) != 4:
        return False
    lookup = titleblock_label_lookup(profile)
    x0, y0, x1, y1 = (float(v) for v in region)
    labels = []
    for run in runs:
        if not (x0 <= run.cx <= x1 and y0 <= run.cy <= y1):
            continue
        key = label_key(run.text.strip(), lookup)
        if key:
            labels.append((run, key))
    reach = FALLBACK_LABEL_NEIGHBOURHOOD * max(float(page_width), float(page_height))
    for anchor, key in labels:
        if key not in ("drawing_number", "drawing_label"):
            continue
        near = {
            other_key
            for run, other_key in labels
            if other_key not in FALLBACK_NOT_COUNTED_LABELS
            and abs(run.cx - anchor.cx) <= reach
            and abs(run.cy - anchor.cy) <= reach
        }
        if len(near) >= FALLBACK_MIN_DISTINCT_LABELS:
            return True
    return False


class IndexingController:
    def __init__(self, db: Database, config: Config):
        self.db = db
        self.config = config
        self.store = IndexStore(db)
        self._ocr_runtime = None
        self._ocr_runtime_failed = False
        self._last_ocr_outcome = None
        self._last_ocr_failure = None
        self._active_coverage_pass_id: str | None = None

    # ------------------------------------------------------------------
    def _profile_for_runs(self, runs) -> tuple:
        if self.config.profile and self.config.profile != "auto":
            return (get_profile(self.config.profile), "explicit_profile")
        name = detect_profile([r.text for r in runs])
        if name == "default":
            return (get_profile(name), "general_adaptive")
        return (get_profile(name), "label_evidence")

    def _collection_hints(self, run_id: str) -> CollectionIdentityHints:
        rows = self.db.conn.execute(
            "SELECT rel_path FROM run_files WHERE run_id = ? ORDER BY rel_path",
            (run_id,),
        ).fetchall()
        return collection_hints_from_paths(
            [row["rel_path"] for row in rows],
            self.config.profile or "auto",
        )

    def index_page(
        self,
        run_id: str,
        page_uid: str,
        *,
        collection_hints: CollectionIdentityHints | None = None,
        cancel_check: Callable[[], bool] | None = None,
        coverage_pass_id: str | None = None,
    ) -> dict[str, int]:
        """Extract identity, groups, markers and references for one page and persist them.

        Raises on failure; the caller records the failure against the page.
        """
        page = self.db.get_page(page_uid)
        if page is None:
            raise LookupError(f"page not found: {page_uid}")
        self._last_ocr_outcome = None
        self._last_ocr_failure = None
        pass_id = coverage_pass_id or getattr(self, "_active_coverage_pass_id", None)
        rows = self.db.get_spans(page_uid)
        spans = spans_from_rows(rows)
        native_runs = group_text_runs(spans)
        runs = native_runs
        page_w, page_h = page_frame_size(page)
        rel_path = self.store.page_rel_path(run_id, page_uid) or page_uid
        if collection_hints is None:
            cached = getattr(self, "_active_collection_hints", None)
            if cached is not None and cached[0] == run_id:
                collection_hints = cached[1]
        if collection_hints is None:
            collection_hints = self._collection_hints(run_id)
        source_sha256 = page["sha256"] if "sha256" in page.keys() else None
        page_index = page["page_index"] if "page_index" in page.keys() else None
        # Decode the preserved vector geometry once for OCR signals and both
        # dimension-evidence passes; do not re-decompress it per consumer.
        geometry = self.db.get_page_geometry(page_uid)
        geometry_version = self.db.get_page_geometry_version(page_uid)

        # Stage 3 experimental fusion. This branch is the only place the native
        # indexing path reaches OCR, and it is guarded by a separate flag that
        # defaults OFF. Any OCR failure leaves the native runs intact and is
        # recorded; it never turns an unread page into a successful read.
        ocr_outcome = None
        ocr_failure = None
        if ocr_fusion_enabled(self.config) and not self._ocr_runtime_failed:
            created_runtime = False
            try:
                from .ocr_integration import integrate_page_ocr

                runtime = self._ocr_runtime
                if runtime is None:
                    from .ocr_integration import build_ocr_runtime

                    runtime = build_ocr_runtime(
                        self.db, self.config, analysis_run_id=run_id
                    )
                    created_runtime = True
                ocr_outcome = integrate_page_ocr(
                    self.db,
                    self.config,
                    run_id,
                    page_uid,
                    native_spans=spans,
                    native_runs=native_runs,
                    runtime=runtime,
                    collection_hints=collection_hints,
                    cancel_check=cancel_check,
                    vector_geometry=geometry,
                    pass_id=pass_id,
                )
                if ocr_outcome is not None:
                    runs = ocr_outcome.runs
                self._last_ocr_outcome = ocr_outcome
            except Exception as exc:  # OCR must never abort native indexing
                # The native page remains usable, but an unrecoverable OCR
                # operation is *not* a successful OCR-assisted analysis. Record
                # an explicit failed disposition and keep the page out of the
                # fully-analyzed class. No retry loop is introduced here.
                ocr_failure = {
                    "error_type": exc.__class__.__name__,
                    "message": str(exc) or exc.__class__.__name__,
                    "stage": "integrate_page_ocr",
                }
                self.db.add_error(
                    run_id,
                    STAGE_PAGE,
                    f"ocr_{exc.__class__.__name__}",
                    ocr_failure["message"],
                    page_uid=page_uid,
                    traceback_text=traceback.format_exc(limit=5),
                )
                self._last_ocr_failure = dict(ocr_failure)
                ocr_outcome = None
                runs = native_runs
            finally:
                if created_runtime:
                    runtime.close()

        profile, profile_selection = self._profile_for_runs(runs)

        # Identity authority is explicit: only title-block-area OCR evidence
        # (plus native text) may set the printed drawing identity. Body-tile OCR
        # is engineering evidence and may not compete for identity. When OCR did
        # not execute, the native runs are the only available identity text.
        if ocr_outcome is not None and ocr_outcome.executed:
            identity_runs = ocr_outcome.identity_runs
        else:
            identity_runs = runs
        identity = build_identity(
            page_uid,
            rel_path,
            identity_runs,
            profile,
            page_w,
            page_h,
            source_sha256=source_sha256,
            page_index=page_index,
            collection_hints=collection_hints,
            profile_selection=profile_selection,
        )
        # EV-13C: bounded body-tile fallback. The fixed title-block priors can miss or
        # clip a title block that sits elsewhere on a scanned sheet, while the body
        # tiles read the same text. When the title-block-role reading did not produce
        # a qualified identity, the whole fused page text is offered to the SAME
        # authority policy (labelled field, single admitted candidate, field context,
        # standalone value, OCR confidence). A body read can only win by passing every
        # one of those checks; a stray number without its label never does.
        if (
            ocr_outcome is not None
            and ocr_outcome.executed
            and ocr_outcome.observations
            and identity.identifier_authority != IDENTITY_AUTHORITY_OCR
            and identity.identifier_authority != "native_printed"
        ):
            fallback = build_identity(
                page_uid,
                rel_path,
                runs,
                profile,
                page_w,
                page_h,
                source_sha256=source_sha256,
                page_index=page_index,
                collection_hints=collection_hints,
                profile_selection=profile_selection,
            )
            real_block = fallback_block_is_title_block(fallback.evidence, runs, profile, page_w, page_h)
            if (
                fallback.identifier_authority == IDENTITY_AUTHORITY_OCR
                and fallback.full_identifier
                and real_block
            ):
                fallback.evidence["identity_text_scope"] = "body_tile_fallback"
                identity = fallback
        # EV-15B-8F: the same block test gates EVERY OCR-sourced identity (title-block scope
        # too): a number that does not sit in a block with enough field labels is kept in the
        # columns but marked, and the effective view (identity_guard) reads it as no number.
        if (
            ocr_outcome is not None
            and ocr_outcome.executed
            and identity.identifier_authority == IDENTITY_AUTHORITY_OCR
            and identity.full_identifier
        ):
            identity.evidence["ocr_identity_gate"] = {
                "version": 1,
                "passed": bool(fallback_block_is_title_block(identity.evidence, runs, profile, page_w, page_h)),
            }
        ocr_qualification_refusal = ocr_build_refusal_status(self.config)
        ocr_feature_on = ocr_fusion_enabled(self.config)
        ocr_required = bool(
            ocr_outcome is not None
            and ocr_outcome.plan is not None
            and ocr_outcome.plan.required
        )
        if ocr_outcome is None and (ocr_feature_on or ocr_qualification_refusal is not None):
            ocr_required = True
        identity_applicability = classify_identity_applicability(
            full_identifier=identity.full_identifier,
            ambiguity=identity.ambiguity,
            titleblock_fields=identity.titleblock.fields,
            titleblock_methods=identity.titleblock.methods,
            texts=[run.text for run in runs],
            readable_char_count=sum(len(run.text) for run in runs),
            ocr_required=ocr_required,
            engineering_geometry_count=len(geometry or ()),
        )
        identity.evidence["identity_applicability"] = identity_applicability
        if pass_id:
            # Record which coverage pass wrote this identity. The pass-scoped
            # coverage projection uses this marker to distinguish a current-pass
            # revalidation from a historical row that a failed pass must not
            # inherit. This reuses the existing evidence JSON.
            identity.evidence["coverage_pass_id"] = str(pass_id)
        if ocr_failure is not None:
            identity.evidence["ocr_execution_status"] = "failed"
            identity.evidence["ocr_failure"] = dict(ocr_failure)
        elif ocr_qualification_refusal is not None:
            # OCR was requested but the frozen build refused it before any
            # inference. This is not a successful OCR pass and not a silent
            # "OCR disabled" run: it is an explicit qualification limitation.
            identity.evidence["ocr_execution_status"] = "unavailable"
            identity.evidence["ocr_failure"] = {
                "stage": "qualification",
                "error_type": ocr_qualification_refusal.code,
                "message": ocr_qualification_refusal.message,
                "detail": dict(ocr_qualification_refusal.detail),
            }
        elif ocr_outcome is not None:
            # A region/engine failure is carried inside the OCR outcome (the
            # integration fails closed and keeps native evidence). It must not be
            # presented as a clean OCR completion.
            if ocr_outcome.errors:
                identity.evidence["ocr_execution_status"] = "limited"
                identity.evidence["ocr_failure"] = {
                    "stage": "region_inference",
                    "errors": list(ocr_outcome.errors)[:8],
                    "errors_truncated": len(ocr_outcome.errors) > 8,
                }
            else:
                identity.evidence["ocr_execution_status"] = "completed"
        identity_snapshot = _identity_coverage_snapshot(identity, pass_id)
        if ocr_outcome is not None:
            identity.evidence["text_evidence_origin"] = (
                "fused" if ocr_outcome.observations else "native"
            )
            ocr_outcome.identity_applicability = identity_applicability
            # Interpretation is a separate dimension from read coverage. The
            # fused runs and the shared title-block parser decide whether an
            # identity was resolved, explicitly ambiguous, explicitly
            # non-applicable, or unresolved; the current pass's completeness row
            # records that truth.
            from .ocr_integration import record_page_interpretation

            interpreted = record_page_interpretation(
                self.db,
                run_id,
                page_uid,
                full_identifier=identity.full_identifier,
                ambiguity=identity.ambiguity,
                identity_applicability=identity_applicability,
                pass_id=pass_id,
                identity_snapshot=identity_snapshot,
                evidence=identity.evidence,
            )
            if interpreted is not None:
                ocr_outcome.completeness = interpreted
                ocr_outcome.identity_status = interpreted.identity_status
            identity.evidence["ocr_fusion"] = ocr_outcome.summary()
        elif pass_id is not None:
            # OCR-disabled (or OCR-runtime-failed) passes must still record an
            # explicit current-pass result. Otherwise an earlier pass's
            # fully_analyzed row would be mistaken for this pass.
            native_identity_status = identity_status_from_evidence(
                full_identifier=identity.full_identifier,
                ambiguity=identity.ambiguity,
                identity_applicability=identity_applicability,
                evidence=identity.evidence,
            )
            native_complete = (
                str(page["extraction_status"] or "") == PAGE_EXTRACTED
                and int(page["char_count"] or 0) >= int(self.config.min_native_text_chars)
            )
            if native_complete and not ocr_required:
                native_page_status = "fully_analyzed"
            elif native_complete:
                native_page_status = "partially_analyzed"
            else:
                native_page_status = "unread"
            native_reasons: list[str] = []
            if (
                native_page_status == "fully_analyzed"
                and native_identity_status
                in ("ambiguous", "unresolved", "insufficient")
                and identity_applicability != NOT_APPLICABLE
            ):
                # Consistent with the OCR path: a page whose applicable
                # identity is not resolved must not persist as fully analyzed.
                native_page_status = "partially_analyzed"
                native_reasons.append(
                    f"drawing identity is {native_identity_status}; the page is "
                    "not reported as fully analyzed"
                )
            if ocr_qualification_refusal is not None:
                native_page_status = (
                    "partially_analyzed" if native_complete else "unread"
                )
                native_reasons.append(
                    "OCR is unavailable: "
                    f"{ocr_qualification_refusal.code}: {ocr_qualification_refusal.message}"
                )
            elif ocr_feature_on and ocr_outcome is None:
                native_reasons.append(
                    "OCR fusion is enabled but produced no coverage result for "
                    "this page; the page is not reported as fully analyzed"
                )
            if ocr_failure is not None:
                native_page_status = (
                    "partially_analyzed" if native_complete else "unread"
                )
                native_reasons.append(
                    "OCR processing failed "
                    f"({ocr_failure['error_type']}); the page retains native "
                    "evidence only and is not reported as OCR-analyzed"
                )
            if not native_complete:
                native_reasons.append("page has no readable native text")
            elif not ocr_required:
                native_reasons.append("native evidence is complete; OCR not required")
            self.store.record_page_coverage(
                run_id=run_id,
                pass_id=pass_id,
                page_uid=page_uid,
                source_sha256=str(source_sha256 or ""),
                native_complete=native_complete,
                ocr_required=ocr_required,
                ocr_complete=False,
                page_status=native_page_status,
                reasons=tuple(native_reasons),
                identity_status=native_identity_status,
                identity_applicability=identity_applicability,
                identity_snapshot=identity_snapshot,
            )
        references, markers = extract_markers_and_references(
            runs,
            profile,
            identity,
            page_w,
            page_h,
            collection_hints=collection_hints,
        )
        if ocr_outcome is not None and ocr_outcome.observations:
            from .ocr_fusion import dedupe_references

            references, reference_duplicates = dedupe_references(references)
            ocr_outcome.reference_duplicates = reference_duplicates
            identity.evidence["ocr_fusion"]["reference_duplicates"] = list(
                reference_duplicates
            )

        # Offline Core 1: admit OCR-only (and explicitly conflicting) numeric
        # observations into the *existing* printed-dimension-annotation detector.
        # Agreement observations are not duplicated: native text is authoritative
        # and already present in ``rows``. Admitted OCR evidence is never treated
        # as a confirmed physical dimension; the annotation evidence records
        # whether native vector geometry and scale independently corroborate it.
        dimension_span_rows = rows
        ocr_span_rows: list[dict] = []
        ocr_chain_span_rows: list[dict] = []
        if ocr_outcome is not None and ocr_outcome.observations:
            from .ocr_engineering_evidence import (
                admitted_dimension_spans,
                comparison_candidate_spans,
                unit_declaration_spans,
            )

            ocr_span_rows, ocr_engineering_summary = admitted_dimension_spans(
                ocr_outcome.observations,
                fusion=ocr_outcome.fusion,
                page_uid=page_uid,
                min_confidence=self.config.ocr_engineering_min_confidence,
                max_spans=self.config.ocr_engineering_max_spans,
            )
            if ocr_span_rows:
                dimension_span_rows = [*rows, *ocr_span_rows]
                # Offline Core 1R: only an unambiguous OCR-only numeric reading
                # may be tested by the existing tagged-chain detector. A native/
                # OCR conflict is not promoted: native text stays authoritative.
                # The chain detector applies every independent geometric gate.
                ocr_chain_span_rows = comparison_candidate_spans(ocr_span_rows)
            # CONSTRUCTION REVIEW-28: a printed page-level unit declaration is
            # context, not a dimension value. It is added to the span set the
            # annotation/view detector reads so a scanned sheet can establish
            # millimetre authority; it cannot create an annotation.
            unit_spans = unit_declaration_spans(
                ocr_outcome.observations, page_uid=page_uid
            )
            if unit_spans:
                dimension_span_rows = [*dimension_span_rows, *unit_spans]
            identity.evidence["ocr_engineering"] = ocr_engineering_summary
            identity.evidence["ocr_unit_declaration_spans"] = len(unit_spans)

        # Persist only evidence-bearing reconstructed groups.
        marker_addrs = {a.span.address for m in markers for a in m.anchors}
        group_runs = []
        for run in runs:
            has_id = bool(find_identifier_candidates(profile, run.text))
            is_marker = any(m.address in marker_addrs for m in run.members)
            if has_id or is_marker:
                group_runs.append(run)

        counts = self.store.write_page_index(
            run_id, page_uid, identity, group_runs, markers, references, profile.rule_version
        )
        if ocr_outcome is not None:
            counts["ocr_observations"] = len(ocr_outcome.observations)
            counts["ocr_regions_total"] = ocr_outcome.completeness.regions_total
            counts["ocr_regions_completed"] = ocr_outcome.completeness.regions_completed
            counts["ocr_cache_hits"] = ocr_outcome.cache_hits
        # Element-bound dimension chains are native evidence. They are derived
        # only from the page's preserved text spans and vector primitives; a page
        # extracted before geometry persistence simply yields no chains. Every
        # mark/footprint/chain attempt is also preserved as candidate audit
        # evidence, including refusals and ambiguous nested footprints.
        chain_span_rows = rows
        if ocr_chain_span_rows:
            chain_span_rows = [*rows, *ocr_chain_span_rows]
        scale_evidence_origin = _scale_evidence_origin(identity)
        page_rotation = int(page["rotation"] or 0)
        detection = detect_tagged_dimension_evidence(
            page_uid=page_uid,
            spans=chain_span_rows,
            geometry=geometry,
            page_width=page_w,
            page_height=page_h,
            scale=getattr(identity, "scale", None),
            geometry_version=geometry_version,
            scale_evidence_origin=scale_evidence_origin,
            rotation=page_rotation,
        )
        if ocr_chain_span_rows:
            counts["ocr_chain_spans"] = len(ocr_chain_span_rows)
            counts["ocr_chain_admitted"] = sum(
                1
                for chain in detection.chains
                if str(getattr(chain, "evidence_origin", "native")) == "ocr"
                and str(getattr(chain, "validation_status", "")) == VALID_OK
            )
            counts["ocr_chain_context_limited"] = sum(
                1
                for chain in detection.chains
                if str(getattr(chain, "evidence_origin", "native")) == "ocr"
                and str(getattr(chain, "validation_status", "")) != VALID_OK
            )
        counts["dimension_chains"] = store_tagged_dimension_chains(
            self.db, run_id, page_uid, detection.chains
        )
        counts["dimension_candidates"] = store_dimension_candidates(
            self.db, run_id, page_uid, detection.candidates
        )
        # General printed-dimension annotations are a separate evidence layer.
        # They never require an explicit mark, a leader, a closed footprint or a
        # second axis, and they never write a comparison. A Stage-C footprint
        # association is linked to an already admitted chain as provenance only.
        # Offline Core 1 additionally supplies conservative OCR-only/conflict
        # spans here; native spans remain authoritative and are never replaced.
        annotation_detection = detect_dimension_annotations(
            page_uid=page_uid,
            spans=dimension_span_rows,
            geometry=geometry,
            page_width=page_w,
            page_height=page_h,
            scale=getattr(identity, "scale", None),
            geometry_version=geometry_version,
            admitted_chains=detection.chains,
            drawing_title=getattr(identity, "drawing_title", None),
            drawing_identifier=getattr(identity, "full_identifier", None),
            drawing_identity_authority=getattr(
                identity, "identifier_authority", None
            ),
            drawing_identity_source=getattr(identity, "identifier_source", None),
            drawing_identity_agreement=getattr(identity, "agreement", None),
            rotation=page_rotation,
        )
        if ocr_span_rows:
            from .ocr_engineering_evidence import (
                count_ocr_annotations,
                enrich_annotation_provenance,
            )

            annotation_detection, ocr_annotation_matches = enrich_annotation_provenance(
                annotation_detection,
                ocr_span_rows,
                admitted_chains=detection.chains,
            )
            counts["ocr_dimension_spans"] = len(ocr_span_rows)
            counts["ocr_dimension_annotations"] = ocr_annotation_matches
            counts.update(count_ocr_annotations(annotation_detection.annotations))
            # CONSTRUCTION REVIEW-27: bounded advisory raster apparatus evidence.
            # It only annotates OCR-only rows; it never changes status, native
            # geometry, comparison eligibility or subject fields.
            raster_candidates = tuple(getattr(ocr_outcome, "raster_apparatus", ()) or ())
            if raster_candidates:
                from .raster_dimensions import attach_raster_apparatus

                attached, raster_summary = attach_raster_apparatus(
                    annotation_detection.annotations, raster_candidates
                )
                annotation_detection = dataclass_replace(
                    annotation_detection, annotations=tuple(attached)
                )
                counts["raster_apparatus_candidates"] = int(
                    raster_summary.get("matched", 0)
                )
                counts["raster_apparatus_corroborated"] = int(
                    raster_summary.get("corroborated", 0)
                )
                counts["raster_apparatus_withheld"] = int(
                    raster_summary.get("withheld", 0)
                )
                counts["raster_apparatus_ambiguous"] = int(
                    raster_summary.get("ambiguous", 0)
                )
        elif ocr_outcome is not None and ocr_outcome.observations:
            counts["ocr_dimension_spans"] = 0
            counts["ocr_dimension_annotations"] = 0
        counts["dimension_annotations"] = store_dimension_annotations(
            self.db, run_id, page_uid, annotation_detection.annotations
        )
        # ADAPTIVE ENGINE-2A / CONSTRUCTION REVIEW-17: a native grid-axis span and
        # a native feature-line span are non-rectangular engineering subjects. Both
        # classifiers are read-only and run over the settled annotation rows and
        # the already-decoded native geometry; the resulting subject evidence is
        # additive and never changes an annotation status, association or
        # comparison. A classifier failure withholds the additive subject and is
        # recorded; it never fails extraction/indexing or fabricates a subject.
        subject_candidates: dict[str, dict[str, Any]] = {}
        # One spatial index per page is shared by the feature-span and grid-axis
        # subject passes. Building it twice was measurable and unnecessary.
        page_index = None
        if geometry:
            try:
                page_index = SpatialIndex(geometry)
            except Exception:  # additive evidence must not break indexing
                page_index = None
        try:
            subject_candidates.update(
                subjects_from_feature_page(
                    annotation_detection.annotations,
                    geometry,
                    page_uid,
                    spatial_index=page_index,
                )
            )
        except Exception:  # additive evidence must not break indexing
            counts["measurement_subject_error"] = (
                counts.get("measurement_subject_error", 0) + 1
            )
        try:
            grid_classification = classify_page_grid_axes(
                self.db,
                run_id,
                page_uid,
                page_row=page,
                geometry_items=geometry,
                spatial_index=page_index,
            )
            # A named grid-axis pair is a stronger subject than a generic feature
            # span; it takes precedence for the same annotation.
            subject_candidates.update(
                subjects_from_grid_page(grid_classification)
            )
        except Exception:  # additive evidence must not break indexing
            counts["measurement_subject_error"] = (
                counts.get("measurement_subject_error", 0) + 1
            )
        if subject_candidates:
            enriched = attach_measurement_subjects(
                annotation_detection.annotations, subject_candidates
            )
            admitted_by_class: dict[str, int] = {}
            withheld_by_class: dict[str, int] = {}
            for annotation in enriched:
                subject = (
                    annotation.evidence.get("geometric_subject")
                    if isinstance(annotation.evidence, Mapping)
                    else None
                )
                semantic = (
                    subject.get("semantic_subject")
                    if isinstance(subject, Mapping)
                    else None
                )
                measurement = (
                    subject.get("measurement_subject")
                    if isinstance(subject, Mapping)
                    else None
                )
                if isinstance(semantic, Mapping) and str(
                    semantic.get("category") or ""
                ) in {"grid_axis_span", "feature_span"}:
                    klass = str(semantic.get("category") or "")
                    admitted_by_class[klass] = admitted_by_class.get(klass, 0) + 1
                elif (
                    isinstance(measurement, Mapping)
                    and str(measurement.get("admission") or "") != "admitted"
                ):
                    klass = str(measurement.get("subject_class") or "unknown")
                    withheld_by_class[klass] = withheld_by_class.get(klass, 0) + 1
                competing = (
                    subject.get("competing_measurement_subjects")
                    if isinstance(subject, Mapping)
                    else None
                )
                for item in competing or []:
                    if isinstance(item, Mapping):
                        klass = str(item.get("subject_class") or "unknown")
                        withheld_by_class[klass] = (
                            withheld_by_class.get(klass, 0) + 1
                        )
            # The candidate is always persisted (admitted, withheld or
            # competing); otherwise a competing subject would disappear.
            counts["dimension_annotations"] = store_dimension_annotations(
                self.db, run_id, page_uid, enriched
            )
            counts["measurement_subject_candidates"] = len(subject_candidates)
            counts["measurement_subjects_admitted"] = sum(
                admitted_by_class.values()
            )
            counts["measurement_subjects_withheld"] = sum(
                withheld_by_class.values()
            )
            for klass, value in admitted_by_class.items():
                counts[f"measurement_subjects_admitted_{klass}"] = value
            for klass, value in withheld_by_class.items():
                counts[f"measurement_subjects_withheld_{klass}"] = value
        counts["drawing_views"] = store_drawing_views(
            self.db, run_id, page_uid, annotation_detection.views
        )
        # GENERALIZATION-4E: an admitted printed local detail callout is stored
        # as an explicit self-resolved reference (and its balloon as a marker) so
        # the existing view-reference projection and UI can display the
        # relationship. It is not a cross-sheet drawing number and it never
        # creates a comparison.
        local_callouts = self.store.write_local_callout_references(
            run_id,
            page_uid,
            annotation_detection.printed_callouts,
            profile.rule_version,
        )
        counts["local_callout_markers"] = local_callouts["markers"]
        counts["local_callout_references"] = local_callouts["references"]
        return counts

    # ------------------------------------------------------------------
    def index_run(
        self, run_id: str, limit: int | None = None, force: bool = False,
        do_reconcile: bool = True,
        cancel_check: Callable[[], bool] | None = None,
    ) -> IndexOutcome:
        """Run one index pass and always release any controller-owned runtime.

        Snapshot cleanup must not depend on the happy path or on ``atexit``: a
        database, rendering or page-loop exception can otherwise leave a
        verified source snapshot behind until the next bounded startup sweep.
        """

        try:
            return self._run_index(
                run_id,
                limit=limit,
                force=force,
                do_reconcile=do_reconcile,
                cancel_check=cancel_check,
            )
        finally:
            self._active_coverage_pass_id = None
            runtime = self._ocr_runtime
            self._ocr_runtime = None
            if runtime is not None:
                runtime.close()

    def _run_index(
        self, run_id: str, limit: int | None = None, force: bool = False,
        do_reconcile: bool = True,
        cancel_check: Callable[[], bool] | None = None,
    ) -> IndexOutcome:
        run = self.db.get_run(run_id)
        if run is None:
            raise IndexRunNotFoundError(run_id)
        started = time.perf_counter()
        coverage_enabled = ocr_fusion_enabled(self.config)
        self._ocr_runtime_failed = False
        if coverage_enabled:
            try:
                if self._ocr_runtime is None:
                    from .ocr_integration import build_ocr_runtime

                    self._ocr_runtime = build_ocr_runtime(
                        self.db, self.config, analysis_run_id=run_id
                    )
                elif getattr(self._ocr_runtime, "analysis_run_id", None) is None:
                    self._ocr_runtime.analysis_run_id = run_id
                recovered = self._ocr_runtime.store.recover_interrupted(
                    analysis_run_id=run_id
                )
                if recovered.get("runs") or recovered.get("regions"):
                    self.db.add_event(
                        run_id,
                        "ocr_recovery",
                        f"recovered {recovered.get('runs', 0)} OCR run(s), "
                        f"{recovered.get('regions', 0)} region(s); no work was marked complete",
                    )
            except Exception as exc:
                # A missing/broken OCR runtime must not weaken native indexing.
                self.db.add_error(
                    run_id,
                    STAGE_PAGE,
                    f"ocr_runtime_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )
                coverage_enabled = False
                self._ocr_runtime = None
                self._ocr_runtime_failed = True
        collection_hints = self._collection_hints(run_id)
        # Kept as controller state so a monkeypatched/overridden two-argument
        # ``index_page`` (including test seams) keeps working unchanged.
        self._active_collection_hints = (run_id, collection_hints)
        self.store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        self.store.ensure_index_meta(run_id, INDEX_RULE_VERSION, self.config.profile or "auto")
        # Keep the run-level rule version/profile honest across re-index runs.
        self.store.set_index_meta(
            run_id, rule_version=INDEX_RULE_VERSION, profile=self.config.profile or "auto"
        )
        self.store.set_index_meta(run_id, status="running", started_at=utcnow())

        reverted = self.store.reset_processing(run_id)
        if reverted:
            self.db.add_event(run_id, "index_recovery", f"reverted {reverted} in-flight index page(s)")

        # Offline Core 1R-D: a changed *derived* engineering interpretation must
        # invalidate previously persisted chains/OCR annotations even when the
        # source PDF hash and index rule version are unchanged. Only pages that
        # actually carry such evidence are queued; native-only pages without
        # chain/OCR-annotation evidence keep their completed index and are not
        # re-extracted. Raw OCR observations/cache remain reusable.
        revalidated = self.store.queue_evidence_revalidation(run_id)
        if revalidated:
            self.db.add_event(
                run_id,
                "evidence_revalidation",
                f"queued {len(revalidated)} page(s) whose persisted engineering "
                f"evidence predates admission version "
                f"{CHAIN_EVIDENCE_ADMISSION_VERSION}",
            )

        pending = self.store.pending_pages(run_id, INDEX_RULE_VERSION, force=force)
        coverage_pass_id: str | None = None
        if pending and not (limit is not None and limit <= 0):
            # Every processing invocation that has work gets its own coverage
            # pass. Coverage rows from an earlier pass remain in history and can
            # never be presented as this pass's result.
            coverage_pass_id = self.store.start_coverage_pass(
                run_id,
                feature_enabled=coverage_enabled,
                policy_version=f"index:{INDEX_RULE_VERSION}",
            )
        self._active_coverage_pass_id = coverage_pass_id
        indexed_now = 0
        cancelled_run = False
        for state in pending:
            if limit is not None and indexed_now >= limit:
                break
            if cancel_check is not None and cancel_check():
                self.db.add_event(
                    run_id, "index_cancelled", "cancelled at a safe page boundary"
                )
                cancelled_run = True
                break
            puid = state["page_uid"]
            self.store.claim_page(run_id, puid)
            try:
                if cancel_check is None:
                    # Preserve the pre-Stage-3 two-argument call contract for
                    # callers/tests that monkeypatch index_page.
                    self.index_page(run_id, puid)
                else:
                    self.index_page(run_id, puid, cancel_check=cancel_check)
                ocr_outcome = self._last_ocr_outcome
                if ocr_outcome is not None and (
                    ocr_outcome.cancelled
                    or ocr_outcome.interrupted
                    or getattr(ocr_outcome, "timed_out", False)
                ):
                    # The page index rows are partial; keep the page pending so
                    # the durable OCR regions are resumed, not silently skipped.
                    self.store.mark_pending(
                        run_id, puid, "OCR cancelled with unprocessed regions"
                    )
                    self.db.add_event(
                        run_id,
                        "index_interrupted",
                        f"page {puid} interrupted at an OCR region boundary; "
                        "page left pending",
                    )
                    cancelled_run = True
                    break
                self.store.mark_indexed(run_id, puid, INDEX_RULE_VERSION, {})
                indexed_now += 1
            except Exception as exc:  # per-page failure is recoverable
                error_text = f"{exc.__class__.__name__}: {exc}"
                self.store.mark_failed(run_id, puid, error_text)
                if coverage_pass_id is not None:
                    # A failed page must not inherit its earlier pass's success
                    # row. Record the failure explicitly in the current pass.
                    page = self.db.get_page(puid)
                    feature_on = ocr_fusion_enabled(self.config)
                    native_complete = bool(
                        page is not None
                        and str(page["extraction_status"] or "") == PAGE_EXTRACTED
                        and int(page["char_count"] or 0)
                        >= int(self.config.min_native_text_chars)
                    )
                    self.store.record_page_failure(
                        run_id=run_id,
                        pass_id=coverage_pass_id,
                        page_uid=puid,
                        source_sha256=str(page["sha256"] or "") if page is not None else "",
                        native_complete=native_complete,
                        feature_enabled=feature_on,
                        error=error_text,
                    )
                self.db.add_error(
                    run_id, STAGE_PAGE, f"index_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    page_uid=puid, traceback_text=traceback.format_exc(limit=5),
                )
                indexed_now += 1

        # Refresh per-page counts stored in index_states.
        self._refresh_counts(run_id)

        counts = self.store.count_index_states(run_id)
        total = self.db.total_pages_for_run(run_id)
        remaining = counts.get(INDEX_PENDING, 0) + counts.get(INDEX_PROCESSING, 0)

        # Once the whole set is indexed, reconcile repeated printed drawing
        # numbers against secondary sheet codes. This is additive evidence and
        # never changes an identity.
        set_complete = (
            remaining == 0
            and counts.get(INDEX_FAILED, 0) == 0
            and not cancelled_run
        )
        if set_complete:
            # EV-9F: the file-level sheet-number guard needs every page of a
            # file, so it runs once the whole set is indexed. It records
            # evidence only; a failure must not weaken the index itself.
            try:
                guarded = self.store.annotate_identity_guard(run_id)
                if guarded:
                    self.db.add_event(
                        run_id,
                        "identity_guard",
                        f"{guarded} page(s) carry a sheet number that repeats as a "
                        "per-file constant or equals the project number; it is not "
                        "used as a sheet number",
                    )
            except Exception as exc:  # noqa: BLE001 - evidence only
                self.db.add_error(
                    run_id,
                    STAGE_PAGE,
                    f"identity_guard_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )
            self.store.annotate_set_identity_scope(run_id)
        elif remaining > 0 or counts.get(INDEX_FAILED, 0) > 0:
            # EV-9F: an incomplete set (pending or failed pages) must not keep a
            # guard decision that was computed on an earlier complete set.
            # Withdraw it until every page is indexed again; the identifier
            # columns are unchanged.
            try:
                cleared = self.store.clear_identity_guard(run_id)
                if cleared:
                    self.db.add_event(
                        run_id,
                        "identity_guard_withdrawn",
                        f"{cleared} page(s) kept a sheet-number decision from an "
                        "earlier complete set; it is withdrawn until the set is "
                        "fully indexed",
                    )
            except Exception as exc:  # noqa: BLE001 - evidence only
                self.db.add_error(
                    run_id,
                    STAGE_PAGE,
                    f"identity_guard_withdrawn_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )

        digest = None
        if do_reconcile and not cancelled_run:
            rec = reconcile(self.db, self.store, run_id)
            digest = self._digest(run_id)
            self.store.set_index_meta(run_id, digest=digest)
        status = "completed" if remaining == 0 and counts.get(INDEX_FAILED, 0) == 0 else (
            "completed_with_failures" if remaining == 0 else "running"
        )
        if coverage_pass_id is not None:
            self.store.finish_coverage_pass(
                coverage_pass_id,
                status=(
                    "interrupted"
                    if cancelled_run or remaining
                    else "completed"
                ),
            )
        self.store.set_index_meta(
            run_id,
            status=status,
            completed_at=utcnow() if remaining == 0 else None,
        )
        derived = self.store.count_derived(run_id)
        outcome = IndexOutcome(
            run_id=run_id,
            status=status,
            indexed_now=indexed_now,
            pages_total=total,
            indexed=counts.get(INDEX_INDEXED, 0),
            failed=counts.get(INDEX_FAILED, 0),
            pending=remaining,
            markers=derived["markers"],
            references=derived["references"],
            identities=derived["identities"],
            edges=derived["edges"],
            duration_s=round(time.perf_counter() - started, 3),
            complete=(remaining == 0 and counts.get(INDEX_FAILED, 0) == 0),
            digest=digest,
            counts=counts,
        )
        # Stage 3 additive: task completion and read coverage are separate
        # contracts. The legacy ``complete`` field above keeps its original
        # meaning; ``analysis_coverage`` tells the truth about what was read.
        coverage = build_coverage_summary(
            self.db,
            run_id,
            pass_id=coverage_pass_id,
            task_complete=outcome.complete,
            engineering_rules="not_run",
            feature_enabled=coverage_enabled,
        )
        outcome.analysis_coverage = coverage.to_dict()
        outcome.coverage_status = coverage.status
        outcome.coverage_pass_id = coverage.pass_id
        self._active_coverage_pass_id = None
        return outcome

    def reindex(self, run_id: str, limit: int | None = None, do_reconcile: bool = True) -> IndexOutcome:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        self.store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        self.store.reset_all(run_id)
        return self.index_run(run_id, limit=limit, force=True, do_reconcile=do_reconcile)

    def reconcile(self, run_id: str) -> dict:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        rec = reconcile(self.db, self.store, run_id)
        self.store.set_index_meta(run_id, digest=self._digest(run_id))
        return rec

    def _refresh_counts(self, run_id: str) -> None:
        rows = self.store.db.conn.execute(
            """
            SELECT i.page_uid,
              (SELECT COUNT(*) FROM drawing_identities d WHERE d.run_id = i.run_id AND d.page_uid = i.page_uid) ident,
              (SELECT COUNT(*) FROM text_groups g WHERE g.run_id = i.run_id AND g.page_uid = i.page_uid) grp,
              (SELECT COUNT(*) FROM markers m WHERE m.run_id = i.run_id AND m.page_uid = i.page_uid) mkr,
              (SELECT COUNT(*) FROM "references" r WHERE r.run_id = i.run_id AND r.page_uid = i.page_uid) ref
            FROM index_states i WHERE i.run_id = ?
            """,
            (run_id,),
        ).fetchall()
        with self.store.db.transaction() as cur:
            for r in rows:
                cur.execute(
                    "UPDATE index_states SET identity_count=?, group_count=?, marker_count=?, reference_count=? "
                    "WHERE run_id=? AND page_uid=?",
                    (r["ident"], r["grp"], r["mkr"], r["ref"], run_id, r["page_uid"]),
                )

    def _digest(self, run_id: str) -> str:
        sig = graph_signature(self.store, run_id)
        return stable_hash("digest", run_id, INDEX_RULE_VERSION, sig)

    # ------------------------------------------------------------------
    def status(self, run_id: str) -> dict:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        meta = self.store.get_index_meta(run_id)
        counts = self.store.count_index_states(run_id)
        result = {
            "run_id": run_id,
            "profile": meta["profile"] if meta else None,
            "rule_version": meta["rule_version"] if meta else INDEX_RULE_VERSION,
            "index_status": meta["status"] if meta else "not_started",
            "digest": meta["digest"] if meta else None,
            "pages_total": self.db.total_pages_for_run(run_id),
            "page_states": counts,
            "derived": self.store.count_derived(run_id),
            "reference_types": self.store.reference_type_counts(run_id),
            "resolution_states": self.store.resolution_counts(run_id),
        }
        coverage = build_coverage_summary(
            self.db,
            run_id,
            task_complete=None,
            engineering_rules="not_run",
            feature_enabled=ocr_fusion_enabled(self.config),
        )
        result["analysis_coverage"] = coverage.to_dict()
        return result

