"""Truthful analysis-coverage reporting, separate from task completion.

The existing ``complete`` fields on indexing and detection outcomes mean *task
execution finished*. They do not mean the drawings were actually read, and they
must never be presented as engineering completeness. This module derives a
separate coverage summary from the persisted run-scoped
``analysis_run_completeness`` rows and the real page/index states. A later run
can never be reported through an earlier run's rows.

It is deliberately free of OCR-engine imports so the default V1/V2 pipeline and
detection controller can import it without pulling in the experimental OCR
runtime.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from .constants import (
    INDEX_FAILED,
    INDEX_INDEXED,
    INDEX_PENDING,
    INDEX_PROCESSING,
    MEASUREMENT_SUBJECT_VERSION,
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
)

# These values mirror the OCR evidence contract's page-status strings. They are
# duplicated here deliberately so the default native pipeline can import this
# coverage module without importing the experimental OCR package or runtime.
ENGINEERING_NOT_EVALUATED = "not_evaluated"
PAGE_FULLY_ANALYZED = "fully_analyzed"
PAGE_PARTIALLY_ANALYZED = "partially_analyzed"
PAGE_UNREAD = "unread"

# Interpretation / identity coverage states (mirrored from the OCR evidence
# contract so this module stays importable without the experimental runtime).
IDENTITY_NOT_EVALUATED = "not_evaluated"
IDENTITY_RESOLVED = "resolved"
IDENTITY_AMBIGUOUS = "ambiguous"
IDENTITY_UNRESOLVED = "unresolved"
IDENTITY_NOT_APPLICABLE = "not_applicable"
IDENTITY_INSUFFICIENT = "insufficient"

APPLICABILITY_NOT_EVALUATED = "not_evaluated"
APPLICABILITY_APPLICABLE = "applicable"
APPLICABILITY_NOT_APPLICABLE = "not_applicable"
APPLICABILITY_INSUFFICIENT = "insufficient"

#: 1.9.0 (Adaptive Engine-1) additively carries the persisted adaptive plan
#: limitations and the bounded duplicate-dimension check outcome in the coverage
#: projection. No existing count or status changes meaning.
#: 1.10.0 (ADAPTIVE ENGINE-2A) additively carries non-rectangular measurement
#: subject coverage (currently native grid-axis spans) and its comparison
#: authority gap. Existing counts and statuses are unchanged.
#: 1.10.2 (CONSTRUCTION REVIEW-2) keeps the same coverage fields but makes the
#: grid limitation truthful for the value-independent structural correspondence
#: (a printed-value difference is a comparison result, not an analysis gap).
#: 1.14.0 (CONSTRUCTION REVIEW-7) additively carries the completed consecutive
#: dimension-chain arithmetic check. It changes no existing count or status.
#: 1.21.0 (CONSTRUCTION REVIEW-26) makes raster/OCR engineering coverage
#: truthful: a page that required a raster/OCR read is not engineering-complete
#: when no scale-corroborated annotation or qualified geometric measurement was
#: established on it. Read coverage, findings, comparisons and admissions are
#: unchanged; only the engineering completeness claim and its limitation change.
#: 1.27.0 (EV-9A) reports the OCR documentary-confirmation check (R-D2) as
#: "could not check" instead of clean when it examined no evidence; the coverage
#: limitation is additive and changes no read, finding or comparison count.
#: 1.28.0 (EV-9A-F) restricts that statement to runs that actually have
#: raster/scanned pages; a native-only run persists `not_applicable` (no scanned
#: pages) and emits no limitation.
#: 1.29.0 (EV-11A) adds the identity-coverage honesty block: drawing-page and
#: extracted-sheet-number counts, the cross-sheet `identity_low` state and its
#: limitation. It changes no read, finding or comparison count.
#: 1.30.0 (EV-9F) honours the file-level identity guard: a rejected sheet number
#: does not count as an extracted number, `guard_rejected_pages` is reported and
#: a limitation says so. It changes no read, finding or comparison count.
COVERAGE_VERSION = "1.30.0"

NOT_EVALUATED = "not_evaluated"
NOT_ANALYZED = "not_analyzed"
PARTIALLY_ANALYZED = "partially_analyzed"
FULLY_ANALYZED = "fully_analyzed"
ANALYZED_WITH_FINDINGS = "analyzed_with_findings"
ANALYZED_NO_REPORTABLE_FINDINGS = "analyzed_with_no_reportable_findings"


@dataclass(frozen=True)
class CoverageSummary:
    """One run pass's read coverage and execution status, with explicit limits."""

    run_id: str
    status: str
    task_complete: bool | None
    pages_total: int
    extraction: dict[str, int]
    ocr_required_pages: int
    ocr_completed_pages: int
    ocr_regions_total: int
    ocr_regions_completed: int
    ocr_regions_unread: int
    indexing_eligible_pages: int
    indexing_states: dict[str, int]
    reference_extraction: dict[str, Any]
    engineering_rules: str
    engineering_analysis_status: str
    findings_total: int | None
    # Three independent dimensions are exposed to diagnostics. ``status`` is the
    # read+identity coverage; ``overall_status`` additionally requires the
    # applicable engineering rule evaluation to be complete. Neither is
    # inferred from task completion alone.
    identity_coverage: dict[str, Any] = None  # type: ignore[assignment]
    overall_status: str = NOT_EVALUATED
    limitations: tuple[str, ...] = ()
    coverage_version: str = COVERAGE_VERSION
    pass_id: str | None = None
    pass_status: str | None = None
    pages_evaluated: int = 0
    ocr_regions_inspected_no_text: int = 0
    ocr_regions_no_text: int = 0
    # Offline Core 1: what engineering evidence was actually available, and how
    # much of it came from local OCR. Native and OCR annotations are counted
    # separately; an OCR-derived value is only "corroborated" when independent
    # native vector geometry and scale agreement supported it.
    engineering_evidence: dict[str, int] = None  # type: ignore[assignment]
    ocr_engineering_evidence: dict[str, int] = None  # type: ignore[assignment]
    # ADAPTIVE ENGINE-2A: additive, non-rectangular measurement-subject coverage.
    measurement_subject_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CONSTRUCTION REVIEW-5: advisory OCR drawing-body documentary candidates.
    # They are evidence visibility, not admitted references or findings, and do
    # not change the coverage status.
    ocr_documentary_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CONSTRUCTION REVIEW-6: repeat-observation qualification of the advisory
    # documentary candidates. Also advisory; the actionable reviewer item is the
    # R-D2 finding. This nested record never changes the coverage status.
    ocr_documentary_qualification: dict[str, Any] = None  # type: ignore[assignment]
    # CONSTRUCTION REVIEW-7: completed consecutive dimension-chain arithmetic
    # integrity. It is a completed deterministic check, not a coverage claim.
    dimension_chain_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # EV-3C: advisory chain-member contradiction coverage. It counts the
    # members and chains the check could not examine, so zero findings with a
    # non-empty skipped block is never presented as a clean result.
    dimension_chain_member_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CONSTRUCTION REVIEW-8: foundation type vs plan occurrence geometry. A
    # completed type-level coordination check, never a physical-instance claim.
    foundation_pad_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CONSTRUCTION REVIEW-10: door/window type schedule coverage. A completed
    # documentary coordination check, never a physical-instance claim.
    opening_schedule_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CR11: same-basis door/window opening property consistency. A completed
    # type-level geometry check; incompatible fabrication/hole readings are
    # refused, never treated as a numeric discrepancy.
    opening_property_coverage: dict[str, Any] = None  # type: ignore[assignment]
    # CR30: cross-drawing storey-level consistency. A completed type-level
    # coordination check, never a physical-instance or revision claim.
    level_consistency_coverage: dict[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.identity_coverage is None:
            object.__setattr__(self, "identity_coverage", {})
        if self.engineering_evidence is None:
            object.__setattr__(self, "engineering_evidence", {})
        if self.ocr_engineering_evidence is None:
            object.__setattr__(self, "ocr_engineering_evidence", {})
        if self.measurement_subject_coverage is None:
            object.__setattr__(self, "measurement_subject_coverage", {})
        if self.ocr_documentary_coverage is None:
            object.__setattr__(self, "ocr_documentary_coverage", {})
        if self.ocr_documentary_qualification is None:
            object.__setattr__(self, "ocr_documentary_qualification", {})
        if self.dimension_chain_coverage is None:
            object.__setattr__(self, "dimension_chain_coverage", {})
        if self.dimension_chain_member_coverage is None:
            object.__setattr__(self, "dimension_chain_member_coverage", {})
        if self.foundation_pad_coverage is None:
            object.__setattr__(self, "foundation_pad_coverage", {})
        if self.opening_schedule_coverage is None:
            object.__setattr__(self, "opening_schedule_coverage", {})
        if self.opening_property_coverage is None:
            object.__setattr__(self, "opening_property_coverage", {})
        if self.level_consistency_coverage is None:
            object.__setattr__(self, "level_consistency_coverage", {})

    @property
    def fully_read(self) -> bool:
        return self.status in (
            FULLY_ANALYZED,
            ANALYZED_WITH_FINDINGS,
            ANALYZED_NO_REPORTABLE_FINDINGS,
        )

    def to_dict(self) -> dict:
        return {
            "coverage_version": self.coverage_version,
            "run_id": self.run_id,
            "pass_id": self.pass_id,
            "pass_status": self.pass_status,
            "pages_evaluated": self.pages_evaluated,
            "status": self.status,
            # ``task_complete`` is execution completion, not engineering truth.
            "task_complete": self.task_complete,
            "pages_total": self.pages_total,
            "extraction": dict(self.extraction),
            "ocr_required_pages": self.ocr_required_pages,
            "ocr_completed_pages": self.ocr_completed_pages,
            "ocr_regions_total": self.ocr_regions_total,
            "ocr_regions_completed": self.ocr_regions_completed,
            "ocr_regions_unread": self.ocr_regions_unread,
            "ocr_regions_inspected_no_text": self.ocr_regions_inspected_no_text,
            "ocr_regions_no_text": self.ocr_regions_no_text,
            "indexing_eligible_pages": self.indexing_eligible_pages,
            "indexing_states": dict(self.indexing_states),
            "reference_extraction": dict(self.reference_extraction),
            "engineering_rules": self.engineering_rules,
            "engineering_analysis_status": self.engineering_analysis_status,
            "findings_total": self.findings_total,
            "identity_coverage": dict(self.identity_coverage),
            "engineering_evidence": dict(self.engineering_evidence),
            "ocr_engineering_evidence": dict(self.ocr_engineering_evidence),
            "measurement_subject_coverage": dict(self.measurement_subject_coverage),
            "ocr_documentary_coverage": dict(self.ocr_documentary_coverage),
            "ocr_documentary_qualification": dict(self.ocr_documentary_qualification),
            "dimension_chain_coverage": dict(self.dimension_chain_coverage),
            "dimension_chain_member_coverage": dict(
                self.dimension_chain_member_coverage
            ),
            "foundation_pad_coverage": dict(self.foundation_pad_coverage),
            "opening_schedule_coverage": dict(self.opening_schedule_coverage),
            "opening_property_coverage": dict(self.opening_property_coverage),
            "level_consistency_coverage": dict(self.level_consistency_coverage),
            "overall_status": self.overall_status,
            "limitations": list(self.limitations),
        }


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _rows(db: Any, sql: str, args: tuple = ()) -> list:
    try:
        return list(db.conn.execute(sql, args).fetchall())
    except Exception:
        return []


def _latest_pass(db: Any, run_id: str):
    if not _table_exists(db, "analysis_run_passes"):
        return None
    rows = _rows(
        db,
        "SELECT * FROM analysis_run_passes WHERE analysis_run_id = ? "
        "ORDER BY started_at DESC, rowid DESC LIMIT 1",
        (run_id,),
    )
    return rows[0] if rows else None


def _merged_current_completeness_rows(
    db: Any,
    run_id: str,
    selected_pass: Any,
    page_sha_by_uid: dict[str, str],
    current_page_uids: set[str],
) -> list:
    """Newest completed same-policy coverage row for every page.

    A deliberate Full Review can revalidate only the pages whose persisted
    geometry is stale. That incremental pass is authoritative for the pages it
    touched, but it must not hide the still-current coverage of unchanged pages
    from the preceding completed pass. Selecting only the latest pass would
    report "4 of 44 pages assessed" after a four-page geometry cleanup even
    though all 44 pages carry a completed read-coverage result.

    The merge is deliberately narrow and fail-closed:

    * only completed, enabled passes under the selected pass's exact index
      policy are considered;
    * the newest row per page wins, so a newer partial/unread result can never
      be replaced by an older full one;
    * a row whose source SHA-256 no longer matches the current page is dropped;
    * a page that is no longer extracted or is blocked by a pending/failed
      index state is dropped;
    * a carried-forward row with no v17 identity snapshot is dropped unless its
      identity was explicitly not applicable, so a legacy row can never borrow
      a live identity it did not interpret.

    The caller only uses this for the default run-level projection. An explicit
    ``pass_id`` request keeps the strict single-pass history.
    """

    if selected_pass is None:
        return []
    policy = str(_row_value(selected_pass, "policy_version") or "")
    if not policy:
        return []
    blocked_index_pages = {
        str(row["page_uid"])
        for row in _rows(
            db,
            "SELECT page_uid FROM index_states WHERE run_id = ? AND status IN (?, ?, ?)",
            (run_id, INDEX_PENDING, INDEX_PROCESSING, INDEX_FAILED),
        )
    }
    pass_rows = _rows(
        db,
        "SELECT pass_id FROM analysis_run_passes WHERE analysis_run_id = ? "
        "AND status = 'completed' AND feature_enabled = 1 "
        "AND policy_version = ? ORDER BY started_at, rowid",
        (run_id, policy),
    )
    by_page: dict[str, Any] = {}
    for pass_row in pass_rows:
        for row in _rows(
            db,
            "SELECT * FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? AND pass_id = ? ORDER BY page_uid",
            (run_id, str(pass_row["pass_id"])),
        ):
            page_uid = str(row["page_uid"])
            if page_uid not in current_page_uids or page_uid in blocked_index_pages:
                by_page.pop(page_uid, None)
                continue
            current_sha = str(page_sha_by_uid.get(page_uid) or "").upper()
            row_sha = str(_row_value(row, "source_file_sha256") or "").upper()
            if current_sha and row_sha and current_sha != row_sha:
                # The source changed after this pass; its row is not current.
                by_page.pop(page_uid, None)
                continue
            if str(pass_row["pass_id"]) != str(selected_pass["pass_id"]):
                snapshot = _row_value(row, "identity_snapshot_json")
                applicability = str(
                    _row_value(row, "identity_applicability") or ""
                )
                if (
                    (snapshot is None or str(snapshot) == "")
                    and applicability not in ("not_applicable", "not_evaluated")
                ):
                    # A pre-v17 row cannot prove the identity it interpreted.
                    by_page.pop(page_uid, None)
                    continue
            by_page[page_uid] = row
    return [by_page[page_uid] for page_uid in sorted(by_page)]


def _row_value(row: Any, key: str, default: Any = None) -> Any:
    """Read one column from a sqlite row without assuming a concrete row type."""

    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def _identity_evidence(identity_row: Any) -> dict[str, Any]:
    if identity_row is None:
        return {}
    raw = _row_value(identity_row, "evidence_json")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _normalized_identifier(value: Any) -> str:
    """Mirror the drawing-identifier normalization without importing identity code.

    The coverage module deliberately stays importable in the default native
    pipeline, which must not pull in the experimental OCR runtime. Identifier
    evidence uses case folding plus whitespace removal; using the same minimal
    normalization here keeps competing-candidate comparison faithful.
    """

    return "".join(str(value or "").casefold().split())


def _titleblock_candidate_evidence(
    evidence: dict[str, Any],
) -> tuple[bool, bool, bool]:
    """Classify competing title-block observations from persisted evidence.

    Returns ``(competing, cross_source, reported_ambiguity)`` where:

    * ``competing`` is true when two or more distinct admitted title-block
      identifiers were observed;
    * ``cross_source`` is true when those observations come from genuinely
      different evidence origins (for example one native and one OCR title
      block). That is a material conflict, not merely a duplicate;
    * ``reported_ambiguity`` is true when the persisted evidence already carries
      an explicit ambiguity note.
    """

    reported_ambiguity = bool(evidence.get("ambiguity"))
    candidates = evidence.get("identifier_hypotheses")
    if not isinstance(candidates, list):
        return (False, False, reported_ambiguity)

    origins_by_identifier: dict[str, set[str]] = {}
    for hypothesis in candidates:
        if not isinstance(hypothesis, dict) or not hypothesis.get("admitted"):
            continue
        source = str(hypothesis.get("source") or "")
        if source not in ("titleblock_label", "titleblock_spatial"):
            continue
        normalized = _normalized_identifier(
            hypothesis.get("normalized") or hypothesis.get("value")
        )
        if not normalized:
            continue
        origin = str(hypothesis.get("evidence_origin") or "native")
        origins_by_identifier.setdefault(normalized, set()).add(origin)

    competing = len(origins_by_identifier) >= 2
    union_origins: set[str] = set()
    for origins in origins_by_identifier.values():
        union_origins.update(origins)
    cross_source = competing and len(union_origins) >= 2
    return (competing, cross_source, reported_ambiguity)


def identity_status_from_evidence(
    *,
    full_identifier: str | None,
    ambiguity: str | None,
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
    evidence: Mapping[str, Any] | None = None,
) -> str:
    """Classify one page's identity interpretation consistently.

    A selected identifier is not, on its own, proof that the identity is
    resolved. An admitted competing title-block observation (or an explicit
    persisted ambiguity) is evaluated first and yields ``ambiguous`` even when
    the page also carries a selected/authoritative identifier. Unadmitted OCR
    noise never reaches this decision because only admitted title-block
    hypotheses are considered.

    This is the single shared decision used by the native, fused and OCR
    indexing paths and by the coverage projection's status semantics.
    """

    competing, _cross_source, reported_ambiguity = _titleblock_candidate_evidence(
        dict(evidence or {})
    )
    if ambiguity or reported_ambiguity or competing:
        return IDENTITY_AMBIGUOUS
    if full_identifier:
        return IDENTITY_RESOLVED
    if identity_applicability == APPLICABILITY_NOT_APPLICABLE:
        return IDENTITY_NOT_APPLICABLE
    if identity_applicability == APPLICABILITY_INSUFFICIENT:
        return IDENTITY_INSUFFICIENT
    return IDENTITY_UNRESOLVED


def _parse_timestamp(value: Any) -> datetime | None:
    """Parse a persisted UTC timestamp, failing closed on ambiguous input."""

    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _identity_is_current_pass(
    identity_row: Any,
    evidence: dict[str, Any],
    *,
    db: Any,
    run_id: str,
    selected_pass: Any,
    pass_id: str | None,
    completeness_row: Any,
) -> bool:
    """Return whether a persisted identity is provably attributed to the pass.

    The v17 snapshot path is authoritative and is handled by the caller. This is
    the compatibility fallback for a v16 pass row that predates pass-scoped
    identity snapshots.

    A legacy row has no pass marker, so a live ``drawing_identities`` row can
    only be credited when the available evidence proves attribution:

    * the pass completed and its recorded window contains the identity's
      creation time;
    * no other pass for the same run has a window that also contains that time;
    * the current pass actually recorded a resolved interpretation and the
      source SHA-256 agrees.

    Missing, unparseable or overlapping timestamps are treated as unproven and
    are never resolved by borrowing a later live identity.
    """

    if identity_row is None or not _row_value(identity_row, "full_identifier"):
        return False
    if _row_value(identity_row, "agreement") == "none":
        return False

    row_source = str(_row_value(completeness_row, "source_file_sha256") or "").upper()
    evidence_source = str(evidence.get("source_sha256") or "").upper()
    if row_source and evidence_source and row_source != evidence_source:
        return False

    status = str(_row_value(completeness_row, "identity_status") or IDENTITY_NOT_EVALUATED)
    if selected_pass is None:
        # Compatibility path without pass history: the run-scoped completeness
        # row is the only current result and is never read from another run.
        return status in (IDENTITY_RESOLVED, IDENTITY_NOT_EVALUATED)

    identity_pass = str(evidence.get("coverage_pass_id") or "")
    if identity_pass:
        # A v17 marker is explicit provenance. It is authoritative even when
        # the pass row itself predates the snapshot column.
        return identity_pass == str(pass_id or "")
    if status != IDENTITY_RESOLVED:
        return False

    created_at = _parse_timestamp(_row_value(identity_row, "created_at"))
    started_at = _parse_timestamp(_row_value(selected_pass, "started_at"))
    completed_at = _parse_timestamp(_row_value(selected_pass, "completed_at"))
    if created_at is None or started_at is None or completed_at is None:
        return False
    if not (started_at <= created_at <= completed_at):
        return False

    # A concurrent/interleaved pass whose window also contains the identity's
    # creation time means the live row cannot be attributed to this pass.
    other_passes = _rows(
        db,
        "SELECT pass_id, started_at, completed_at FROM analysis_run_passes "
        "WHERE analysis_run_id = ? AND pass_id != ?",
        (run_id, str(pass_id or "")),
    )
    for other in other_passes:
        other_start = _parse_timestamp(_row_value(other, "started_at"))
        if other_start is None:
            # Without a provable boundary, overlap cannot be excluded.
            return False
        if other_start > created_at:
            continue
        other_end = _parse_timestamp(_row_value(other, "completed_at"))
        if other_end is None or other_end >= created_at:
            return False
    return True


def build_coverage_summary(
    db: Any,
    run_id: str,
    *,
    pass_id: str | None = None,
    task_complete: bool | None = None,
    engineering_rules: str = "not_run",
    findings_total: int | None = None,
    feature_enabled: bool | None = None,
    additional_reportable_findings: int = 0,
    extra_limitations: Sequence[str] = (),
) -> CoverageSummary:
    """Derive the real coverage summary for one run pass.

    ``status`` is never inferred from ``task_complete``. A full task execution
    over unread raster pages is reported as ``not_analyzed``. When pass history
    exists, the latest pass (or the explicitly requested pass) is authoritative;
    an earlier pass can never be presented as the current pass's result.
    """

    selected_pass = None
    if pass_id is not None and _table_exists(db, "analysis_run_passes"):
        rows = _rows(
            db,
            "SELECT * FROM analysis_run_passes WHERE analysis_run_id = ? "
            "AND pass_id = ?",
            (run_id, str(pass_id)),
        )
        selected_pass = rows[0] if rows else None
    elif pass_id is None:
        selected_pass = _latest_pass(db, run_id)

    page_rows = _rows(
        db,
        """
        SELECT rp.page_uid, p.extraction_status, p.requires_alternative,
               p.char_count, p.sha256 AS source_sha256
        FROM run_pages rp
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        """,
        (run_id,),
    )
    pages_total = len(page_rows)
    page_sha_by_uid = {
        str(row["page_uid"]): str(row["source_sha256"] or "")
        for row in page_rows
    }
    current_page_uids = {
        str(row["page_uid"])
        for row in page_rows
        if str(row["extraction_status"])
        in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)
    }
    extraction = {
        PAGE_EXTRACTED: 0,
        PAGE_ALTERNATIVE_REQUIRED: 0,
        PAGE_FAILED: 0,
        PAGE_PENDING: 0,
        PAGE_PROCESSING: 0,
    }
    for row in page_rows:
        status = str(row["extraction_status"])
        extraction[status] = extraction.get(status, 0) + 1

    index_rows = _rows(
        db, "SELECT status, COUNT(*) AS n FROM index_states WHERE run_id = ? GROUP BY status", (run_id,)
    )
    indexing_states = {str(row["status"]): int(row["n"]) for row in index_rows}
    indexed_pages = int(indexing_states.get(INDEX_INDEXED, 0))
    pending_index = int(indexing_states.get(INDEX_PENDING, 0)) + int(
        indexing_states.get(INDEX_PROCESSING, 0)
    )
    failed_index = int(indexing_states.get(INDEX_FAILED, 0))

    reference_rows = _rows(
        db,
        """
        SELECT COUNT(*) AS total,
               COUNT(DISTINCT page_uid) AS pages
        FROM "references" WHERE run_id = ?
        """,
        (run_id,),
    )
    references_total = int(reference_rows[0]["total"]) if reference_rows else 0
    reference_pages = int(reference_rows[0]["pages"]) if reference_rows else 0
    resolution_rows = _rows(
        db,
        'SELECT resolution_status, COUNT(*) AS n FROM "references" WHERE run_id = ? GROUP BY resolution_status',
        (run_id,),
    )
    resolution = {str(row["resolution_status"]): int(row["n"]) for row in resolution_rows}

    completeness_rows: list = []
    merged_current = False
    if selected_pass is not None:
        # Strict single-pass scope for an explicit pass request. For the default
        # run-level projection, a completed incremental pass is merged with the
        # preceding completed same-policy pass so unchanged pages keep their
        # current read coverage (see _merged_current_completeness_rows).
        completeness_rows = _rows(
            db,
            """
            SELECT ac.* FROM analysis_run_pass_completeness ac
            WHERE ac.analysis_run_id = ? AND ac.pass_id = ?
            ORDER BY ac.page_uid
            """,
            (run_id, str(selected_pass["pass_id"])),
        )
        feature_enabled = bool(int(selected_pass["feature_enabled"]))
        if (
            pass_id is None
            and str(selected_pass["status"]) == "completed"
            and feature_enabled
            and str(_row_value(selected_pass, "policy_version") or "")
        ):
            merged = _merged_current_completeness_rows(
                db,
                run_id,
                selected_pass,
                page_sha_by_uid,
                current_page_uids,
            )
            if merged:
                completeness_rows = merged
                merged_current = True
    elif _table_exists(db, "analysis_run_completeness"):
        # Compatibility path for a database written by the v15 remediation
        # before pass history existed. The row is still run-scoped; it is never
        # read from a different analysis run.
        completeness_rows = _rows(
            db,
            """
            SELECT ac.* FROM analysis_run_completeness ac
            WHERE ac.analysis_run_id = ?
            ORDER BY ac.page_uid
            """,
            (run_id,),
        )

    identity_rows = _rows(
        db,
        """
        SELECT page_uid, full_identifier, titleblock_identifier,
               filename_identifier, identifier_source, agreement,
               confidence, evidence_json, drawing_title, created_at
        FROM drawing_identities WHERE run_id = ?
        """,
        (run_id,),
    )
    identity_by_page: dict[str, Any] = {}
    for row in identity_rows:
        existing = identity_by_page.get(str(row["page_uid"]))
        if existing is None or (row["full_identifier"] and not existing["full_identifier"]):
            identity_by_page[str(row["page_uid"])] = row

    limitations: list[str] = []
    if feature_enabled is False:
        limitations.append("experimental OCR fusion is disabled for this run")
    if extraction.get(PAGE_FAILED, 0):
        limitations.append(f"{extraction[PAGE_FAILED]} page(s) failed native extraction")
    if extraction.get(PAGE_ALTERNATIVE_REQUIRED, 0):
        limitations.append(
            f"{extraction[PAGE_ALTERNATIVE_REQUIRED]} page(s) required an alternative read"
        )
    if pending_index:
        limitations.append(f"{pending_index} page(s) were not indexed")
    if failed_index:
        limitations.append(f"{failed_index} page(s) failed indexing")
    if selected_pass is not None and str(selected_pass["status"]) != "completed":
        limitations.append(
            f"the current coverage pass is {selected_pass['status']}; coverage is not final"
        )

    fully = partial = unread = 0
    ocr_required_pages = 0
    ocr_completed_pages = 0
    regions_total = regions_completed = regions_unread = 0
    regions_inspected_no_text = regions_no_text = 0
    identity_required_pages = 0
    identity_selected_pages = 0
    identity_resolved_pages = 0
    identity_ambiguous_pages = 0
    identity_unresolved_pages = 0
    identity_not_applicable_pages = 0
    identity_insufficient_pages = 0
    identity_stale_pages = 0
    identity_not_applicable_uids: set[str] = set()
    provenance = {
        "title_block_confirmed_pages": 0,
        "native_supported_pages": 0,
        "ocr_supported_pages": 0,
        "filename_only_pages": 0,
        "conflicting_pages": 0,
        "competing_titleblock_pages": 0,
    }
    authority_counts = {
        "native_printed": 0,
        "ocr_supported": 0,
        "filename_suggestion": 0,
        "ambiguous": 0,
        "unresolved": 0,
    }
    for row in completeness_rows:
        page_status = str(row["page_status"])
        if page_status == PAGE_FULLY_ANALYZED:
            fully += 1
        elif page_status == PAGE_PARTIALLY_ANALYZED:
            partial += 1
        elif page_status == PAGE_UNREAD:
            unread += 1
        if int(row["ocr_required"]):
            ocr_required_pages += 1
        if int(row["ocr_complete"]):
            ocr_completed_pages += 1
        regions_total += int(row["regions_total"])
        regions_completed += int(row["regions_completed"])
        regions_unread += int(row["regions_unread"])
        regions_inspected_no_text += (
            int(row["regions_inspected_no_text"])
            if "regions_inspected_no_text" in row.keys()
            else 0
        )
        regions_no_text += (
            int(row["regions_no_text"]) if "regions_no_text" in row.keys() else 0
        )

        page_uid = str(row["page_uid"])
        identity_status = str(
            row["identity_status"]
            if "identity_status" in row.keys() and row["identity_status"]
            else IDENTITY_NOT_EVALUATED
        )
        applicability = str(
            row["identity_applicability"]
            if "identity_applicability" in row.keys()
            and row["identity_applicability"]
            else APPLICABILITY_NOT_EVALUATED
        )
        live_identity = identity_by_page.get(page_uid)
        # A merged run-level row is attributed to the pass that wrote it, not
        # necessarily the latest incremental pass. Its own snapshot proves that
        # attribution; the latest pass is only the display's pass metadata.
        row_pass_id = str(_row_value(row, "pass_id") or "")
        identity_pass_id = (
            row_pass_id
            or (
                str(selected_pass["pass_id"])
                if selected_pass is not None
                else pass_id
            )
        )
        snapshot_raw = (
            _row_value(row, "identity_snapshot_json")
            if selected_pass is not None
            else None
        )
        has_pass_snapshot = snapshot_raw is not None and str(snapshot_raw) != ""
        pass_snapshot: Any = None
        if has_pass_snapshot:
            try:
                parsed = json.loads(str(snapshot_raw))
            except (TypeError, ValueError):
                parsed = None
            pass_snapshot = parsed if isinstance(parsed, dict) else None

        if has_pass_snapshot:
            # v17: the pass row carries the identity this pass interpreted. An
            # empty snapshot is an explicit "this pass did not resolve one", so
            # the live row from a later/earlier pass is never substituted.
            identity = pass_snapshot if pass_snapshot else None
            evidence = _identity_evidence(identity)
            row_source = str(
                _row_value(row, "source_file_sha256") or ""
            ).upper()
            snapshot_source = str(
                (pass_snapshot or {}).get("source_sha256")
                or evidence.get("source_sha256")
                or ""
            ).upper()
            source_matches = not (
                row_source and snapshot_source and row_source != snapshot_source
            )
            identity_current = bool(
                pass_snapshot
                and source_matches
                and pass_snapshot.get("full_identifier")
                and str(pass_snapshot.get("coverage_pass_id") or "")
                == str(identity_pass_id or "")
            )
        else:
            # Compatibility path for a v16 pass row written before identity
            # snapshots existed. It still requires a current-pass marker or the
            # explicit current-pass interpretation status.
            identity = live_identity
            evidence = _identity_evidence(identity)
            identity_current = _identity_is_current_pass(
                identity,
                evidence,
                db=db,
                run_id=run_id,
                selected_pass=selected_pass,
                pass_id=identity_pass_id,
                completeness_row=row,
            )
        selected = bool(
            identity_current
            and identity is not None
            and _row_value(identity, "full_identifier")
        )
        if identity is not None:
            authority = str(evidence.get("identifier_authority") or "")
            if authority in authority_counts:
                authority_counts[authority] += 1
        (
            competing_titleblock,
            cross_source_conflict,
            reported_ambiguity,
        ) = _titleblock_candidate_evidence(evidence)
        agreement = (
            str(_row_value(identity, "agreement") or "none")
            if identity is not None
            else "none"
        )
        material_conflict = bool(selected and cross_source_conflict)
        material_ambiguity = bool(
            selected
            and (
                competing_titleblock
                or reported_ambiguity
                or identity_status == IDENTITY_AMBIGUOUS
            )
        )

        if applicability == APPLICABILITY_NOT_APPLICABLE or identity_status == IDENTITY_NOT_APPLICABLE:
            identity_not_applicable_pages += 1
            identity_not_applicable_uids.add(page_uid)
        elif applicability == APPLICABILITY_INSUFFICIENT or identity_status == IDENTITY_INSUFFICIENT:
            identity_required_pages += 1
            identity_insufficient_pages += 1
        elif selected:
            identity_required_pages += 1
            identity_selected_pages += 1
            if cross_source_conflict or agreement == "disagree":
                provenance["conflicting_pages"] += 1
            if material_conflict or material_ambiguity:
                # An identifier was selected (native authority is preserved) but
                # the title block / filename evidence is not independently
                # confirmed. It is exposed as ambiguous, never as a clean
                # resolution.
                identity_ambiguous_pages += 1
                if competing_titleblock:
                    provenance["competing_titleblock_pages"] += 1
            else:
                identity_resolved_pages += 1
        elif identity_status == IDENTITY_AMBIGUOUS:
            identity_required_pages += 1
            identity_ambiguous_pages += 1
        elif (
            live_identity is not None
            and _row_value(live_identity, "full_identifier")
            and applicability != APPLICABILITY_NOT_APPLICABLE
        ):
            # The run still has an identity row, but it was not written or
            # revalidated by this pass. Counting it as this pass's resolution is
            # exactly the same-run inheritance defect this projection must not
            # repeat.
            identity_required_pages += 1
            identity_unresolved_pages += 1
            identity_stale_pages += 1
        elif identity_status == IDENTITY_RESOLVED:
            # The current pass claims a resolution but no current-pass identity
            # row backs it. Fail closed rather than promoting incomplete state.
            identity_required_pages += 1
            identity_unresolved_pages += 1
        elif int(row["ocr_required"]) or identity_status == IDENTITY_UNRESOLVED:
            identity_required_pages += 1
            identity_unresolved_pages += 1
        else:
            # No identifier was needed for this page (native read, no OCR
            # requirement) and nothing was explicitly classified. It is not an
            # unresolved drawing identity.
            pass

        if selected:
            tb_origin = str(evidence.get("titleblock_evidence_origin") or "none")
            ocr_only_tb = bool(evidence.get("ocr_only_titleblock_identity"))
            if agreement == "filename_only":
                provenance["filename_only_pages"] += 1
            if identity["titleblock_identifier"]:
                if (
                    not material_conflict
                    and not material_ambiguity
                    and tb_origin in ("native", "fused")
                    and not ocr_only_tb
                ):
                    provenance["title_block_confirmed_pages"] += 1
                if tb_origin == "native":
                    provenance["native_supported_pages"] += 1
                elif tb_origin == "ocr" or ocr_only_tb:
                    provenance["ocr_supported_pages"] += 1
                elif tb_origin == "fused":
                    # Fused evidence includes native support by definition.
                    provenance["native_supported_pages"] += 1
        try:
            for reason in json.loads(row["reasons_json"] or "[]"):
                text = str(reason)
                if (
                    text
                    and text not in limitations
                    and not text.startswith("all required OCR regions were read")
                    and not text.startswith("drawing identity resolved")
                    and not text.startswith("drawing identity is not applicable")
                ):
                    limitations.append(text)
        except (TypeError, ValueError):
            if row["reasons_json"]:
                limitations.append(str(row["reasons_json"]))

    # EV-11A: identity-coverage honesty. The cross-sheet checks (R-E1 duplicate
    # number, R-H1 convention, R-D1 unresolved reference, R-E2 conflicting
    # target) can only say something about sheets that carry an extracted sheet
    # number. When fewer than half of the drawing pages do, a run must not read
    # as clean: it gets an explicit coverage limitation and the contract state
    # ``identity_low``. "Drawing page" is the existing production page-role rule
    # (``classify_page_role`` on the persisted drawing title); a page already
    # classified non-applicable by the identity layer is excluded.
    from .dimension_annotations import classify_page_role
    from .identity_guard import guard_reason

    # EV-9F (1.30.0): a sheet number rejected by the file-level identity guard
    # (a per-file constant or the project number) is not an extracted sheet
    # number for this purpose, and the run says so in a limitation.
    drawing_pages = 0
    drawing_pages_with_identifier = 0
    identity_guard_rejected_pages = 0
    for page_row in page_rows:
        page_uid = str(page_row["page_uid"])
        if page_uid in identity_not_applicable_uids:
            continue
        identity_row = identity_by_page.get(page_uid)
        title = (
            _row_value(identity_row, "drawing_title")
            if identity_row is not None
            else None
        )
        if classify_page_role(title) != "drawing":
            continue
        drawing_pages += 1
        if identity_row is not None and str(
            _row_value(identity_row, "full_identifier") or ""
        ).strip():
            if guard_reason(identity_row) is not None:
                identity_guard_rejected_pages += 1
            else:
                drawing_pages_with_identifier += 1
    identity_coverage_state = "not_applicable"
    identity_coverage_limitation: str | None = None
    identity_pages_without_number = drawing_pages - drawing_pages_with_identifier
    if drawing_pages >= 5:
        if drawing_pages_with_identifier * 2 < drawing_pages:
            identity_coverage_state = "identity_low"
            if identity_guard_rejected_pages:
                # One truthful sentence: some pages had no number, on others a
                # number was read but is not the sheet number.
                identity_coverage_limitation = (
                    f"Á {identity_pages_without_number} af {drawing_pages} blöðum "
                    "er ekkert nothæft teikninganúmer (þar af "
                    f"{identity_guard_rejected_pages} þar sem lesið númer "
                    "endurtekur sig á blöðum skrárinnar eða er verknúmerið), því "
                    "var ekki hægt að meta afrit, auðkennavenju og tilvísanir "
                    "milli blaða."
                )
            else:
                identity_coverage_limitation = (
                    f"Á {identity_pages_without_number} af {drawing_pages} blöðum "
                    "fannst ekkert teikninganúmer, því var ekki hægt að meta afrit, "
                    "auðkennavenju og tilvísanir milli blaða."
                )
            limitations.append(identity_coverage_limitation)
        else:
            identity_coverage_state = "ok"
    if identity_guard_rejected_pages and identity_coverage_state != "identity_low":
        limitations.append(
            f"Á {identity_guard_rejected_pages} blöðum var lesið númer ekki notað "
            "sem teikninganúmer því það endurtekur sig á blöðum skrárinnar eða er "
            "verknúmerið; þau blöð eru ekki metin í afritum, auðkennavenju og "
            "tilvísunum milli blaða."
        )

    if identity_unresolved_pages:
        limitations.append(
            f"{identity_unresolved_pages} page(s) have no resolved or explicitly "
            "ambiguous drawing identity"
        )
    if identity_ambiguous_pages:
        limitations.append(
            f"{identity_ambiguous_pages} page(s) retain an explicitly ambiguous "
            "drawing identity"
        )
    if provenance["competing_titleblock_pages"]:
        limitations.append(
            f"{provenance['competing_titleblock_pages']} page(s) have competing "
            "title-block identifiers; the selected identity is retained but is "
            "not independently confirmed"
        )
    if identity_stale_pages:
        limitations.append(
            f"{identity_stale_pages} page(s) retain a historical identity that the "
            "current coverage pass did not resolve or revalidate"
        )
    if identity_insufficient_pages:
        limitations.append(
            f"{identity_insufficient_pages} page(s) have insufficient evidence to "
            "classify as drawing-like or non-drawing"
        )
    unresolved_references = sum(
        count
        for state, count in resolution.items()
        if state not in ("resolved_unique", "resolved_in_collection", "resolved_self")
    )
    if unresolved_references:
        limitations.append(
            f"{unresolved_references} reference(s) are unresolved or ambiguous"
        )
    # CR31 reference completeness.  A target drawing that is simply not in the
    # supplied subset is document-completeness information, not an engineering
    # defect.  Counts come from the persisted R-D1 disposition, never from
    # message text.
    reference_dispositions: dict[str, int] = {}
    try:
        for row in db.conn.execute(
            "SELECT comparison_json FROM findings "
            "WHERE run_id = ? AND rule_id = 'R-D1'",
            (run_id,),
        ):
            payload = json.loads(row["comparison_json"] or "{}")
            disposition = str(payload.get("disposition") or "").strip()
            if disposition:
                reference_dispositions[disposition] = (
                    reference_dispositions.get(disposition, 0) + 1
                )
    except Exception:
        reference_dispositions = {}
    document_completeness_references = int(
        reference_dispositions.get("document_completeness", 0)
    )
    reference_quality_questions = int(
        reference_dispositions.get("reference_quality", 0)
    )
    if document_completeness_references:
        limitations.append(
            f"{document_completeness_references} reference(s) point to drawings "
            "that are not present in the supplied collection. That is recorded as "
            "document completeness information, not as an engineering defect and "
            "not as proof that the reference is wrong"
        )

    # Offline Core 1 engineering-evidence accounting. This reports what evidence
    # existed and its origin; it does not reinterpret an annotation or compare it.
    engineering_evidence = {
        "annotations_total": 0,
        "annotations_native": 0,
        "annotations_ocr": 0,
        "annotations_supported": 0,
        "annotations_ambiguous": 0,
        "annotations_observed": 0,
        "annotations_refused": 0,
        "annotations_partial": 0,
        "annotations_with_subject_scope": 0,
        "annotations_geometry_first_qualified": 0,
        "annotations_geometry_first_applied": 0,
        "annotations_scale_contradicted": 0,
        # CONSTRUCTION REVIEW-27: advisory raster apparatus evidence. These are
        # OCR-only annotation rows, never supported native dimensions.
        "annotations_raster_apparatus_corroborated": 0,
        "annotations_raster_apparatus_withheld": 0,
        "annotations_raster_apparatus_ambiguous": 0,
        "qualified_geometric_spans": 0,
        "qualified_semantic_subjects": 0,
        "cross_view_correspondences": 0,
        "comparison_admitted_subjects": 0,
        "pages_with_annotations": 0,
        "pages_with_qualified_geometric_span": 0,
    }
    measurement_subject_coverage: dict[str, Any] = {
        "measurement_subject_version": MEASUREMENT_SUBJECT_VERSION,
        "authority": "subject_evidence_not_comparison",
        "subject_class_counts": {},
        "qualified_observations": 0,
        "qualified_distinct_identities": 0,
        "withheld_observations": 0,
        "withheld_by_reason": {},
        "comparison_admitted_subjects": 0,
        "comparison_authority": "not_established",
        "note": (
            "A qualified non-rectangular measurement subject is evidence, not a "
            "comparison. A page-scoped grid-axis identity cannot be compared "
            "across drawings until a cross-page grid-system correspondence and a "
            "comparison-partner authority are independently established. A "
            "feature-line span is a generic geometric spacing: it asserts no "
            "building-element class and has no cross-page identity."
        ),
    }
    measurement_identities: set[str] = set()
    # CONSTRUCTION REVIEW-26: a page that required a raster/OCR read is not an
    # engineering measurement merely because OCR completed. It has engineering
    # coverage only when a scale-corroborated annotation or a qualified geometric
    # measurement was established on that page. These sets are populated from the
    # current pass and from the persisted annotation rows below.
    annotation_pages: set[str] = set()
    supported_annotation_pages: set[str] = set()
    geometric_subject_pages: set[str] = set()
    ocr_pages: set[str] = set()
    ocr_required_page_set: set[str] = set()
    for completeness_row in completeness_rows:
        if int(_row_value(completeness_row, "ocr_required") or 0):
            page_uid = str(_row_value(completeness_row, "page_uid") or "")
            if page_uid:
                ocr_required_page_set.add(page_uid)
    unqualified_ocr_pages: set[str] = set()
    # OCR engineering evidence is counted in two explicit populations:
    #
    # * ``annotations_total`` — every persisted OCR annotation ever derived for
    #   this run (historical observation count);
    # * ``annotations_current`` / ``annotations_stale`` — whether the persisted
    #   row still carries the current OCR engineering-admission contract. Only a
    #   current row may be counted as geometry-corroborated or comparison-admitted.
    #
    # A stale row is preserved as history and is never deleted (its raw OCR cache
    # stays reusable), but it cannot make engineering coverage look complete.
    ocr_engineering_evidence = {
        "annotations_total": 0,
        "annotations_current": 0,
        "annotations_stale": 0,
        "geometry_corroborated": 0,
        "geometry_corroborated_stale": 0,
        "comparison_admitted": 0,
        "comparison_admitted_stale": 0,
        "observed_advisory": 0,
        "ambiguous_advisory": 0,
        "other_advisory": 0,
        "advisory_stale": 0,
        "pages": 0,
        "pages_current": 0,
        "pages_stale": 0,
        "deferred_comparison_candidates": 0,
    }
    if _table_exists(db, "dimension_annotations"):
        # Imported lazily so the default native pipeline still imports this
        # module without pulling in the OCR runtime (the helper itself only
        # interprets already-persisted evidence).
        from .ocr_engineering_evidence import ocr_annotation_evidence_is_current

        annotation_rows = _rows(
            db,
            "SELECT page_uid, status, identity_scope, evidence_json "
            "FROM dimension_annotations WHERE run_id = ?",
            (run_id,),
        )
        current_pages: set[str] = set()
        stale_pages: set[str] = set()
        for row in annotation_rows:
            engineering_evidence["annotations_total"] += 1
            page_uid = str(_row_value(row, "page_uid") or "")
            if page_uid:
                annotation_pages.add(page_uid)
            raw = _row_value(row, "evidence_json")
            evidence: dict[str, Any] = {}
            if raw:
                try:
                    parsed = json.loads(str(raw))
                except (TypeError, ValueError):
                    parsed = None
                if isinstance(parsed, dict):
                    evidence = parsed
            # GENERALIZATION-4H: report the persisted dimension-evidence status
            # and the highest admitted subject stage. These are annotation-row
            # counts, not verified physical components; a later stage implies
            # that the earlier evidence exists for that row.
            status_key = str(_row_value(row, "status") or "").strip().lower()
            if status_key in (
                "supported",
                "ambiguous",
                "observed",
                "refused",
                "partial",
            ):
                engineering_evidence[f"annotations_{status_key}"] += 1
                if status_key == "supported" and page_uid:
                    supported_annotation_pages.add(page_uid)
            raster = evidence.get("raster_apparatus")
            if isinstance(raster, Mapping):
                raster_status = str(raster.get("status") or "")
                if raster_status == "corroborated_advisory":
                    engineering_evidence[
                        "annotations_raster_apparatus_corroborated"
                    ] += 1
                elif raster_status == "ambiguous":
                    engineering_evidence[
                        "annotations_raster_apparatus_ambiguous"
                    ] += 1
                else:
                    engineering_evidence["annotations_raster_apparatus_withheld"] += 1
            geometric = evidence.get("geometric_subject")
            stage = (
                str(geometric.get("stage") or "").strip().upper()
                if isinstance(geometric, dict)
                else ""
            )
            if stage in ("D", "E", "F", "G"):
                engineering_evidence["qualified_geometric_spans"] += 1
                if page_uid:
                    geometric_subject_pages.add(page_uid)
            if stage in ("E", "F", "G"):
                engineering_evidence["qualified_semantic_subjects"] += 1
            if stage in ("F", "G"):
                engineering_evidence["cross_view_correspondences"] += 1
            if stage == "G":
                engineering_evidence["comparison_admitted_subjects"] += 1
            if _row_value(row, "identity_scope") not in (None, ""):
                engineering_evidence["annotations_with_subject_scope"] += 1
            # CONSTRUCTION REVIEW-19: report the independent geometry-first cue
            # and any printed-value contradiction separately from the status
            # totals. A contradiction is evidence, never a confirmed defect.
            candidate_selection = evidence.get("candidate_selection")
            candidate_selection = (
                candidate_selection
                if isinstance(candidate_selection, Mapping)
                else {}
            )
            geometry_first = candidate_selection.get("geometry_first")
            geometry_first = (
                geometry_first if isinstance(geometry_first, Mapping) else {}
            )
            if str(geometry_first.get("status") or "") == "qualified":
                engineering_evidence["annotations_geometry_first_qualified"] += 1
            corroboration = evidence.get("measurement_corroboration")
            corroboration = (
                corroboration if isinstance(corroboration, Mapping) else {}
            )
            if candidate_selection.get("geometry_first_applied") is True:
                engineering_evidence["annotations_geometry_first_applied"] += 1
                if str(corroboration.get("status") or "") == "contradicted":
                    engineering_evidence["annotations_scale_contradicted"] += 1
            semantic_subject = (
                geometric.get("semantic_subject")
                if isinstance(geometric, dict)
                else None
            )
            semantic_category = (
                str(semantic_subject.get("category") or "")
                if isinstance(semantic_subject, dict)
                else ""
            )
            if stage in ("E", "F", "G") and semantic_category:
                key = f"qualified_semantic_subjects_{semantic_category}"
                engineering_evidence[key] = engineering_evidence.get(key, 0) + 1
            measurement = (
                geometric.get("measurement_subject")
                if isinstance(geometric, dict)
                else None
            )
            competing_measurements = (
                geometric.get("competing_measurement_subjects")
                if isinstance(geometric, dict)
                else None
            )
            for measurement_payload in (
                ([measurement] if isinstance(measurement, Mapping) else [])
                + [
                    item
                    for item in (competing_measurements or [])
                    if isinstance(item, Mapping)
                ]
            ):
                admission = str(measurement_payload.get("admission") or "")
                subject_class = str(
                    measurement_payload.get("subject_class") or "unknown"
                )
                if admission == "admitted" and stage in ("E", "F", "G"):
                    measurement_subject_coverage["qualified_observations"] += 1
                    class_counts = measurement_subject_coverage[
                        "subject_class_counts"
                    ]
                    class_counts[subject_class] = class_counts.get(subject_class, 0) + 1
                    identity = str(measurement_payload.get("identity_key") or "")
                    if identity:
                        measurement_identities.add(identity)
                    comparison = measurement_payload.get("comparison")
                    if isinstance(comparison, Mapping) and comparison.get("admitted"):
                        measurement_subject_coverage[
                            "comparison_admitted_subjects"
                        ] += 1
                else:
                    measurement_subject_coverage["withheld_observations"] += 1
                    reason = str(
                        measurement_payload.get("admission_reason")
                        or measurement_payload.get("refusal_reason")
                        or measurement_payload.get("status")
                        or "unknown"
                    )
                    reasons = measurement_subject_coverage["withheld_by_reason"]
                    reasons[reason] = reasons.get(reason, 0) + 1
            if str(evidence.get("evidence_origin") or "") != "ocr":
                engineering_evidence["annotations_native"] += 1
                continue
            engineering_evidence["annotations_ocr"] += 1
            ocr_engineering_evidence["annotations_total"] += 1
            if page_uid:
                ocr_pages.add(page_uid)
            current = ocr_annotation_evidence_is_current(evidence)
            if current:
                ocr_engineering_evidence["annotations_current"] += 1
                if page_uid:
                    current_pages.add(page_uid)
            else:
                ocr_engineering_evidence["annotations_stale"] += 1
                if page_uid:
                    stale_pages.add(page_uid)
                ocr_engineering_evidence["advisory_stale"] += 1
            admission = str(evidence.get("engineering_admission") or "")
            status = str(_row_value(row, "status") or "")
            if admission == "geometry_corroborated":
                if current:
                    ocr_engineering_evidence["geometry_corroborated"] += 1
                    if bool(evidence.get("ocr_comparison_eligible")):
                        ocr_engineering_evidence["comparison_admitted"] += 1
                else:
                    # Preserve the stronger historical classification, but label
                    # it stale; it is never counted as currently admitted.
                    ocr_engineering_evidence["geometry_corroborated_stale"] += 1
                    if bool(evidence.get("ocr_comparison_eligible")):
                        ocr_engineering_evidence["comparison_admitted_stale"] += 1
                        ocr_engineering_evidence["deferred_comparison_candidates"] += 1
                continue
            if not current:
                continue
            if status == "observed":
                ocr_engineering_evidence["observed_advisory"] += 1
            elif status == "ambiguous":
                ocr_engineering_evidence["ambiguous_advisory"] += 1
            else:
                ocr_engineering_evidence["other_advisory"] += 1
        engineering_evidence["pages_with_annotations"] = len(annotation_pages)
        engineering_evidence["pages_with_qualified_geometric_span"] = len(
            geometric_subject_pages
        )
        ocr_engineering_evidence["pages"] = len(ocr_pages)
        ocr_engineering_evidence["pages_current"] = len(current_pages)
        ocr_engineering_evidence["pages_stale"] = len(stale_pages - current_pages)
        measurement_subject_coverage["qualified_distinct_identities"] = len(
            measurement_identities
        )

    # CR26: a page has engineering coverage only when some annotation is
    # scale-corroborated or a geometric/subject stage was qualified. An OCR-only
    # observed value on a page with neither remains located text, not a
    # measurement. This is computed even when the annotation table is absent so a
    # legacy database cannot be presented as engineering-complete merely because
    # no annotation row exists.
    unqualified_ocr_pages = (
        ocr_required_page_set - supported_annotation_pages - geometric_subject_pages
    )

    subject_classes = measurement_subject_coverage["subject_class_counts"] or {}
    if measurement_subject_coverage["qualified_observations"]:
        grid_count = int(subject_classes.get("grid_axis_span", 0))
        feature_count = int(subject_classes.get("feature_span", 0))
        parts: list[str] = []
        if grid_count:
            parts.append(f"{grid_count} native grid-axis span subject(s)")
        if feature_count:
            parts.append(f"{feature_count} native feature-line span subject(s)")
        described = " and ".join(parts) or (
            f"{measurement_subject_coverage['qualified_observations']} native "
            "measurement subject(s)"
        )
        limitations.append(
            f"{described} "
            f"({measurement_subject_coverage['qualified_distinct_identities']} "
            "distinct identities) were qualified as value-independent subject "
            "evidence. A subject is not a comparison: a grid subject requires a "
            "confirmed cross-page grid-system correspondence, and a feature-span "
            "subject is a generic geometric spacing that asserts no "
            "building-element class and has no cross-page identity"
        )
    if measurement_subject_coverage["withheld_observations"]:
        limitations.append(
            f"{measurement_subject_coverage['withheld_observations']} measurement-"
            "subject candidate(s) were withheld from admission; their exact "
            "refusal reasons are preserved in the annotation evidence"
        )
    geometry_first_qualified = int(
        engineering_evidence["annotations_geometry_first_applied"]
    )
    if geometry_first_qualified:
        limitations.append(
            f"{geometry_first_qualified} annotation(s) used a geometry-first "
            "correspondence: the printed text centre and reading-side placement "
            "fixed the dimension line and measured extent independently of the "
            "printed value. The value was used only to corroborate the measured "
            "span"
        )
    scale_contradicted = int(engineering_evidence["annotations_scale_contradicted"])
    if scale_contradicted:
        limitations.append(
            f"{scale_contradicted} printed value(s) disagree with an independently "
            "measured extent at the declared scale. The disagreement is recorded "
            "with both values and is not a confirmed construction defect"
        )

    if ocr_engineering_evidence["annotations_total"]:
        limitations.append(
            f"{ocr_engineering_evidence['annotations_total']} printed dimension "
            "annotation(s) were recovered by local OCR; an OCR value is advisory "
            "unless independent native vector geometry and scale corroborate it"
        )
    if ocr_engineering_evidence["geometry_corroborated"]:
        limitations.append(
            f"{ocr_engineering_evidence['geometry_corroborated']} OCR-derived "
            "annotation(s) have independent native geometry and scale agreement; "
            "they remain candidates for human review, not confirmed defects"
        )
    if ocr_engineering_evidence["comparison_admitted"]:
        limitations.append(
            f"{ocr_engineering_evidence['comparison_admitted']} OCR-derived "
            "value(s) were also corroborated by an existing admitted element-bound "
            "chain and entered the existing deterministic V1 type-level comparison; "
            "each remains an advisory candidate, not a confirmed native text reading "
            "or a confirmed defect"
        )
    if ocr_engineering_evidence["annotations_stale"]:
        limitations.append(
            f"{ocr_engineering_evidence['annotations_stale']} OCR-derived "
            "annotation(s) carry an older engineering-admission contract and are "
            "excluded from current engineering coverage; their derived comparison is "
            "deferred until the page is revalidated. Raw OCR observations remain "
            "reusable and are not re-inferred merely because this interpretation "
            "changed"
        )
    if ocr_engineering_evidence["comparison_admitted_stale"]:
        limitations.append(
            f"{ocr_engineering_evidence['comparison_admitted_stale']} stale OCR "
            "value(s) were historically comparison-eligible but are NOT currently "
            "admitted to a valid engineering comparison; they are awaiting "
            "revalidation, not a current result"
        )
    if regions_no_text:
        limitations.append(
            f"{regions_no_text} required OCR region(s) contained visible content "
            "but OCR recognized no text; they remain unread (inspection status "
            "content_no_text), not confidently blank"
        )
    if regions_inspected_no_text:
        limitations.append(
            f"{regions_inspected_no_text} required OCR region(s) were confidently "
            "blank and inspected without inference (inspection status "
            "inspected_no_text); that is an accounted-for inspection, not a text read"
        )

    # CONSTRUCTION REVIEW-5: advisory OCR drawing-body documentary candidates.
    # This is a read-only projection over the current coverage pass's persisted
    # OCR observations. Advisory evidence is NOT a coverage gap: its counts and
    # its own advisory limitations stay in this nested record (rendered by
    # Results, both reports and the assistant) and must never downgrade the
    # top-level coverage status or be appended to the engineering-gap list.
    ocr_documentary_coverage: dict[str, Any] = {}
    try:
        from .ocr_documentary_evidence import summarise_for_coverage

        ocr_documentary_coverage = summarise_for_coverage(db, run_id)
    except Exception:
        ocr_documentary_coverage = {}

    # CONSTRUCTION REVIEW-6: stricter qualification of the advisory candidates.
    # It remains nested and advisory; it never enters the engineering-gap list.
    # EV-9A adds only the explicit R-D2 "could not check" statement below when
    # the rule examined nothing; no candidate/advisory count is promoted.
    ocr_documentary_qualification: dict[str, Any] = {}
    try:
        from .ocr_documentary_qualification import summarise_for_coverage

        ocr_documentary_qualification = summarise_for_coverage(db, run_id)
    except Exception:
        ocr_documentary_qualification = {}
    # EV-9A: the OCR documentary-confirmation check (R-D2) is reported as
    # "could not check", never as a clean result, when it examined no evidence.
    # This is a coverage limitation, not an engineering-gap claim and not a
    # finding; it keeps a rule that examined nothing from reading as clean.
    if ocr_documentary_qualification.get("state") == "could_not_check":
        limitation = str(
            ocr_documentary_qualification.get("limitation") or ""
        ).strip()
        if limitation:
            limitations.append(limitation)

    # CONSTRUCTION REVIEW-7: consecutive dimension-chain arithmetic integrity.
    # This is a completed deterministic check over persisted native evidence, not
    # a new coverage claim. Its counts are nested; a disagreement is an advisory
    # inquiry and never a confirmed design defect. The scope boundary is stated
    # explicitly so a completed chain check is not over-read.
    dimension_chain_coverage: dict[str, Any] = {}
    try:
        from .dimension_chain import summarise_for_coverage

        dimension_chain_coverage = summarise_for_coverage(db, run_id)
    except Exception:
        dimension_chain_coverage = {}
    if dimension_chain_coverage.get("qualified_chains"):
        limitations.append(
            f"{int(dimension_chain_coverage['qualified_chains'])} samfelld "
            "víddarkeðja var athuguð með tilliti til samlagningar við samsíða "
            "heildarmál; þetta staðfestir ekki stærðir einstakra byggingarhluta, "
            "opnunarskrá eða samsvörun milli teikninga"
        )
    if dimension_chain_coverage.get("arithmetic_disagreements"):
        limitations.append(
            f"{int(dimension_chain_coverage['arithmetic_disagreements'])} "
            "samfelld víddarkeðja ber samlagningarmun sem er vélræn ábending, "
            "ekki staðfest hönnunarvilla"
        )
    if dimension_chain_coverage.get("refused_candidates"):
        refined = sum(int(v or 0) for v in dimension_chain_coverage["refused_candidates"].values())
        if refined:
            limitations.append(
                f"{refined} hugsanleg víddarkeðja var ekki samþykkt vegna "
                "ófullnægjandi eða misvísandi rúmfræðilegra sannana"
            )

    # CONSTRUCTION REVIEW-8: foundation type vs plan occurrence geometry. The
    # comparison is type-level and value-independent; a difference is an
    # advisory inquiry, not a confirmed design defect and not a physical-instance
    # identity. Refused candidates are an explicit limitation, not a clean pass.
    foundation_pad_coverage: dict[str, Any] = {}
    try:
        from .foundation_pads import summarise_for_coverage as foundation_coverage

        foundation_pad_coverage = foundation_coverage(db, run_id)
    except Exception:
        foundation_pad_coverage = {}
    if foundation_pad_coverage.get("completed_checks"):
        limitations.append(
            f"{int(foundation_pad_coverage['completed_checks'])} "
            "undirstöðugerð var borin saman við grunnmynd; samanburðurinn er "
            "gerðarstigs-rúmfræði, staðfestir ekki hönnun og fullyrðir ekki að um "
            "sama líkamlega undirstöðu sé að ræða"
        )
    if foundation_pad_coverage.get("inconsistent"):
        limitations.append(
            f"{int(foundation_pad_coverage['inconsistent'])} undirstaða á "
            "grunnmynd passar ekki við gerðarteikningu; það er vélræn ábending, "
            "ekki staðfest hönnunarvilla"
        )
    if foundation_pad_coverage.get("refused_candidates"):
        refined = sum(
            int(v or 0)
            for v in foundation_pad_coverage["refused_candidates"].values()
        )
        if refined:
            limitations.append(
                f"{refined} hugsanleg undirstöðugerð var ekki samþykkt vegna "
                "ófullnægjandi eða misvísandi rúmfræðilegra sannana"
            )

    # CONSTRUCTION REVIEW-10: door/window type schedule coverage. The comparison
    # is type-level and value-independent; an undefined mark is an advisory
    # documentary inquiry, not a confirmed design defect and not a physical
    # opening instance. Excluded/discipline-mismatched pages are limitations.
    opening_schedule_coverage: dict[str, Any] = {}
    try:
        from .opening_schedule import summarise_for_coverage as opening_coverage

        opening_schedule_coverage = opening_coverage(db, run_id)
    except Exception:
        opening_schedule_coverage = {}
    if opening_schedule_coverage.get("completed_checks"):
        limitations.append(
            f"{int(opening_schedule_coverage['completed_checks'])} "
            "prentuð opnunartákn voru borin saman við hurða- og "
            "gluggateikningu; samanburðurinn er gerðarstigs-skráningarvottun, "
            "staðfestir ekki hönnun og fullyrðir ekki að um eina líkamlega hurð "
            "eða glugga sé að ræða"
        )
    if opening_schedule_coverage.get("inconsistent"):
        limitations.append(
            f"{int(opening_schedule_coverage['inconsistent'])} opnunartákn á "
            "arkitektúrteikningu passar ekki við skráðar tegundir í hurða- og "
            "gluggateikningu; það er vélræn ábending um skráningarvöntun, ekki "
            "staðfest hönnunarvilla"
        )
    if opening_schedule_coverage.get("excluded_pages"):
        limitations.append(
            f"{int(opening_schedule_coverage['excluded_pages'])} blaðsíða með "
            "H/G-merkjum var ekki metin í opnunarskráningu vegna hlutverks, "
            "teikningaseríu eða fags (til dæmis lagna-/raflagnateikningar)"
        )

    # CR11: same-basis opening property consistency. Fabrication and hole
    # readings are different engineering quantities; the refusal is explicit
    # and is never presented as a numeric discrepancy or a finding.
    opening_property_coverage: dict[str, Any] = {}
    try:
        from .opening_property_consistency import (
            summarise_for_coverage as opening_property_coverage_summary,
        )

        opening_property_coverage = opening_property_coverage_summary(db, run_id)
    except Exception:
        opening_property_coverage = {}
    if opening_property_coverage.get("completed_checks"):
        limitations.append(
            f"{int(opening_property_coverage['completed_checks'])} "
            "hurða-/gluggaeiginleikar voru bornir saman á sama mæligrunni "
            f"({int(opening_property_coverage.get('distinct_claims') or 0)} ólík "
            "tegund/eiginleiki; "
            f"{int(opening_property_coverage.get('consistent') or 0)} samræmast, "
            f"{int(opening_property_coverage.get('inconsistent') or 0)} víkja frá); "
            "samanburðurinn er gerðarstigs-rúmfræði og vélræn ábending, ekki "
            "staðfest hönnunarvilla og ekki fullyrðing um eina líkamlega opnun"
        )
    if opening_property_coverage.get("incompatible_basis_pairs"):
        limitations.append(
            f"{int(opening_property_coverage['incompatible_basis_pairs'])} pör "
            "smíðamála og gatmála voru ekki borin saman "
            f"({int(opening_property_coverage.get('incompatible_basis_claims') or 0)} "
            "ólík tegund/eiginleiki) vegna þess að um ólíkan "
            "mæligrunn er að ræða; engin skjalfest umreikningsheimild fannst og "
            "tölulegur munur (til dæmis 20 mm) er ekki túlkaður sem leyfilegur "
            "munur eða staðfest ósamræmi"
        )
    if opening_property_coverage.get("refused_counts"):
        limitations.append(
            "Sumar hurða-/gluggaopnanir voru ekki metnar vegna ófullnægjandi "
            "eða misvísandi rúmfræði, mælikvarða eða mæligrunns; það er hlutlæg "
            "þekjutakmörkun, ekki hrein niðurstaða"
        )

    # CR30: cross-drawing storey-level consistency. The correspondence is the
    # ascending GK level rank corroborated by all-but-one agreeing levels; the
    # printed value is the property under comparison, never the identity. A
    # difference is an advisory cross-drawing inquiry, not a confirmed defect,
    # not a revision chronology and not a physical-instance identity.
    level_consistency_coverage: dict[str, Any] = {}
    try:
        from .level_consistency import (
            summarise_for_coverage as level_consistency_coverage_summary,
        )

        level_consistency_coverage = level_consistency_coverage_summary(db, run_id)
    except Exception:
        level_consistency_coverage = {}
    if level_consistency_coverage.get("completed_checks"):
        limitations.append(
            f"{int(level_consistency_coverage['completed_checks'])} "
            "GK-hæðarsett var borin saman milli teikninga í sama staðfesta "
            "verkefni og sömu teikningaseríu "
            f"({int(level_consistency_coverage.get('consistent') or 0)} samræmast, "
            f"{int(level_consistency_coverage.get('inconsistent') or 0)} víkja frá); "
            "hæðirnar eru paraðar eftir hækkandi röð innan hæðarsettsins, þannig "
            "að samanburðurinn er töluleg röðunartenging en ekki sjálfstætt "
            "auðkennd hæð. Hann er gerðarstigs-hæðarsamræmi milli teikninga og "
            "vélræn ábending, ekki staðfest hönnunarvilla, ekki útgáfuröð og ekki "
            "fullyrðing um sama líkamlega ástand"
        )
    if level_consistency_coverage.get("refused_counts"):
        refined = sum(
            int(v or 0)
            for v in level_consistency_coverage["refused_counts"].values()
        )
        if refined:
            limitations.append(
                f"{refined} hugsanlegt GK-hæðarsett var ekki borið saman vegna "
                "ófullnægjandi eða misvísandi röðunar, fjölda hæða eða "
                "teikningasafns; það er hlutlæg þekjutakmörkun, ekki hrein "
                "niðurstaða"
            )

    # EV-3C: advisory chain-member contradiction. The check counts what it could
    # not examine; a zero-finding result with a non-empty skipped block is a
    # limitation, never a clean chain review.
    dimension_chain_member_coverage: dict[str, Any] = {}
    try:
        from .dimension_chain_member import (
            summarise_for_coverage as chain_member_coverage_summary,
        )

        dimension_chain_member_coverage = chain_member_coverage_summary(db, run_id)
    except Exception:
        dimension_chain_member_coverage = {}
    if dimension_chain_member_coverage.get("qualified_chains"):
        limitations.append(
            f"{int(dimension_chain_member_coverage['qualified_chains'])} "
            "endurbyggð víddarkeðja var athuguð með tilliti til eins hlutmáls "
            "sem stemmir ekki við teiknaða lengd sína; niðurstaðan er vélræn "
            "ábending fyrir yfirferðarmann, ekki staðfest hönnunarvilla og ekki "
            "fullyrðing um hvort gildið er rétt"
        )
    if dimension_chain_member_coverage.get("advisory_inquiries"):
        limitations.append(
            f"{int(dimension_chain_member_coverage['advisory_inquiries'])} "
            "hlutmál í víddarkeðju víkur frá teiknaðri lengd sinni á meðan önnur "
            "hlutmál og heildarmálið stemma; það er ábending, ekki staðfest "
            "hönnunarvilla"
        )
    skipped_members = int(
        dimension_chain_member_coverage.get("members_skipped_by_gate") or 0
    ) + int(
        dimension_chain_member_coverage.get("members_without_usable_ends") or 0
    ) + int(
        dimension_chain_member_coverage.get("members_lost_millimetre_qualification")
        or 0
    ) + int(
        dimension_chain_member_coverage.get("gated_out") or 0
    )
    if skipped_members:
        limitations.append(
            f"{skipped_members} víddarmerking eða keðja var ekki metin í "
            "keðjuathuguninni vegna ófullnægjandi endamarka, valskilyrða eða "
            "einingar; núll ábendingar þýða því ekki hreina niðurstöðu fyrir þau"
        )

    # Stale OCR engineering evidence is an explicit engineering gap: the run
    # cannot be described as engineering-complete merely because the *task*
    # finished and the source PDF hash is unchanged.
    effective_engineering_rules = engineering_rules
    if (
        effective_engineering_rules == "complete"
        and ocr_engineering_evidence["annotations_stale"]
    ):
        effective_engineering_rules = "partial"
    # CONSTRUCTION REVIEW-26: reading a raster/OCR page is not an engineering
    # measurement. When a page required OCR and no scale-corroborated annotation
    # or qualified geometric measurement was established on it, the rule set may
    # have completed, but raster engineering coverage is partial. This never
    # changes a finding, comparison or admission; it only prevents a text-only or
    # OCR-without-apparatus page from being presented as an engineering-complete
    # review.
    if effective_engineering_rules == "complete" and unqualified_ocr_pages:
        effective_engineering_rules = "partial"
        limitations.append(
            f"{len(unqualified_ocr_pages)} page(s) required a raster/OCR read but "
            "no scale-corroborated dimension annotation or qualified geometric "
            "measurement was established on those pages. Raster engineering "
            "coverage is partial and the absence of findings is not a clean result"
        )

    engineering_status = ENGINEERING_NOT_EVALUATED
    if effective_engineering_rules == "complete":
        engineering_status = "complete"
    elif effective_engineering_rules == "partial":
        engineering_status = "partial"

    pages_evaluated = len(completeness_rows)
    if selected_pass is not None and pages_evaluated < pages_total:
        missing = pages_total - pages_evaluated
        if merged_current:
            limitations.append(
                f"{missing} page(s) have no completed read-coverage result "
                "under the current index policy"
            )
        else:
            limitations.append(
                f"{missing} page(s) were not evaluated in the "
                "current coverage pass"
            )

    if pages_total == 0:
        status = NOT_EVALUATED
    elif not completeness_rows:
        status = NOT_EVALUATED
        if feature_enabled:
            limitations.append(
                "no page has a recorded read-coverage result; coverage is not evaluated"
            )
    elif (
        fully == pages_total
        and pages_evaluated == pages_total
        and not identity_unresolved_pages
        and not identity_ambiguous_pages
        and not identity_insufficient_pages
        and (selected_pass is None or str(selected_pass["status"]) == "completed")
    ):
        status = FULLY_ANALYZED
    elif fully > 0 or partial > 0:
        status = PARTIALLY_ANALYZED
    else:
        status = NOT_ANALYZED

    # Findings are only meaningful once engineering rules ran to completion.
    if findings_total is not None and additional_reportable_findings:
        findings_total = int(findings_total) + max(0, int(additional_reportable_findings))
    if effective_engineering_rules == "complete" and status == FULLY_ANALYZED:
        if findings_total is None:
            status = FULLY_ANALYZED
        elif findings_total > 0:
            status = ANALYZED_WITH_FINDINGS
        else:
            status = ANALYZED_NO_REPORTABLE_FINDINGS

    # Overall analysis requires all three dimensions: read, interpreted identity
    # and the applicable engineering rule set. ``status`` remains the
    # read+identity coverage value for compatibility with existing consumers.
    overall_status = status
    if status in (FULLY_ANALYZED, ANALYZED_WITH_FINDINGS, ANALYZED_NO_REPORTABLE_FINDINGS):
        if identity_unresolved_pages or identity_ambiguous_pages or identity_insufficient_pages:
            overall_status = PARTIALLY_ANALYZED
        if effective_engineering_rules != "complete":
            overall_status = PARTIALLY_ANALYZED
    elif status in (PARTIALLY_ANALYZED, NOT_ANALYZED):
        overall_status = status

    for text in extra_limitations:
        limitation = str(text).strip()
        if limitation:
            limitations.append(limitation)
    if extra_limitations and overall_status in (
        FULLY_ANALYZED,
        ANALYZED_WITH_FINDINGS,
        ANALYZED_NO_REPORTABLE_FINDINGS,
    ):
        overall_status = PARTIALLY_ANALYZED

    if overall_status in (NOT_ANALYZED, PARTIALLY_ANALYZED):
        limitations.append(
            "overall analysis coverage is incomplete; absence of findings is not evidence of a clean drawing"
        )
    if overall_status == NOT_EVALUATED:
        limitations.append(
            "task completion does not establish that the drawings were read or engineering-assessed"
        )

    return CoverageSummary(
        run_id=run_id,
        status=status,
        task_complete=task_complete,
        pages_total=pages_total,
        extraction=extraction,
        ocr_required_pages=ocr_required_pages,
        ocr_completed_pages=ocr_completed_pages,
        ocr_regions_total=regions_total,
        ocr_regions_completed=regions_completed,
        ocr_regions_unread=regions_unread,
        indexing_eligible_pages=indexed_pages,
        indexing_states=dict(sorted(indexing_states.items())),
        reference_extraction={
            "references": references_total,
            "pages_with_references": reference_pages,
            "resolution_states": dict(sorted(resolution.items())),
            "finding_dispositions": dict(sorted(reference_dispositions.items())),
            "document_completeness_references": document_completeness_references,
            "reference_quality_questions": reference_quality_questions,
        },
        engineering_rules=effective_engineering_rules,
        engineering_analysis_status=engineering_status,
        findings_total=findings_total,
        identity_coverage={
            "required_pages": identity_required_pages,
            "selected_pages": identity_selected_pages,
            "resolved_pages": identity_resolved_pages,
            "ambiguous_pages": identity_ambiguous_pages,
            "unresolved_pages": identity_unresolved_pages,
            "not_applicable_pages": identity_not_applicable_pages,
            "insufficient_pages": identity_insufficient_pages,
            "stale_identity_pages": identity_stale_pages,
            "authority_counts": dict(authority_counts),
            "drawing_pages": drawing_pages,
            "drawing_pages_with_identifier": drawing_pages_with_identifier,
            "pages_without_drawing_number": identity_pages_without_number,
            "guard_rejected_pages": identity_guard_rejected_pages,
            # ``state`` is the contract state for the cross-sheet rules. It is
            # ``identity_low`` only when at least five drawing pages exist and
            # fewer than half carry an extracted sheet number.
            "state": identity_coverage_state,
            "limitation": identity_coverage_limitation,
            **provenance,
        },
        overall_status=overall_status,
        limitations=tuple(dict.fromkeys(limitations)),
        pass_id=str(selected_pass["pass_id"]) if selected_pass is not None else None,
        pass_status=str(selected_pass["status"]) if selected_pass is not None else None,
        pages_evaluated=pages_evaluated,
        ocr_regions_inspected_no_text=regions_inspected_no_text,
        ocr_regions_no_text=regions_no_text,
        engineering_evidence=dict(engineering_evidence),
        ocr_engineering_evidence=dict(ocr_engineering_evidence),
        measurement_subject_coverage=dict(measurement_subject_coverage),
        ocr_documentary_coverage=dict(ocr_documentary_coverage),
        ocr_documentary_qualification=dict(ocr_documentary_qualification),
        dimension_chain_coverage=dict(dimension_chain_coverage),
        dimension_chain_member_coverage=dict(dimension_chain_member_coverage),
        foundation_pad_coverage=dict(foundation_pad_coverage),
        opening_schedule_coverage=dict(opening_schedule_coverage),
        opening_property_coverage=dict(opening_property_coverage),
        level_consistency_coverage=dict(level_consistency_coverage),
    )

__all__ = [
    "ANALYZED_NO_REPORTABLE_FINDINGS",
    "ANALYZED_WITH_FINDINGS",
    "COVERAGE_VERSION",
    "CoverageSummary",
    "FULLY_ANALYZED",
    "NOT_ANALYZED",
    "NOT_EVALUATED",
    "PARTIALLY_ANALYZED",
    "build_coverage_summary",
    "identity_status_from_evidence",
]

